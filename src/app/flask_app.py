"""Flask Web UI Application for Ask Your Database."""
from __future__ import annotations

import os
import time
from typing import Any

from dotenv import load_dotenv
load_dotenv()

from flask import Flask, jsonify, render_template, request

from .charts import generate_plotly_fig, pick_chart
from .database import execute_query, get_admin_conn_url, get_readonly_conn_url
from .llm.factory import get_backend
from .prompts import FEW_SHOT_EXAMPLES, build_prompt
from .schema import get_known_tables, get_schema_text
from .sql_guard import guard

app = Flask(__name__, template_folder="templates")

# Store user connection URLs per session (simple in-memory; use Redis/DB in production)
user_connections: dict[str, str] = {}


@app.route("/")
def index():
    try:
        backend = get_backend()
        backend_name = backend.name
    except Exception as exc:
        backend_name = f"Offline / Error: {exc}"
    return render_template("index.html", backend_name=backend_name)


@app.route("/api/health")
def health():
    try:
        backend = get_backend()
        backend_name = backend.name
    except Exception as exc:
        backend_name = f"error: {exc}"
    return jsonify({"status": "ok", "backend": backend_name})


@app.route("/api/schema")
def schema():
    try:
        admin_url = get_admin_conn_url()
        schema_text = get_schema_text(admin_url)
        tables = sorted(list(get_known_tables(admin_url)))
    except Exception:
        schema_text = "Schema introspection unavailable (database offline)"
        tables = [
            "country", "city", "address", "customer", "language",
            "category", "film", "film_category", "actor", "film_actor",
            "store", "staff", "inventory", "rental", "payment"
        ]
    return jsonify({"schema_text": schema_text, "tables": tables})


@app.route("/api/connect", methods=["POST"])
def connect():
    """Accept a PostgreSQL connection URL, test it, and introspect the schema.

    Expected JSON body: { conn_url: "postgresql://user:pass@host:port/db" }
    Returns: { success: bool, reason: str | None, tables: list[str] | None, schema_text: str | None }
    """
    data = request.get_json(force=True) or {}
    conn_url = data.get("conn_url")
    if not conn_url:
        return jsonify({"success": False, "reason": "No connection URL provided"}), 400

    try:
        import psycopg
        from psycopg.rows import dict_row

        # Test connection with a simple query
        with psycopg.connect(conn_url, connect_timeout=3) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                # Introspect tables
                cur.execute("""
                    SELECT table_name
                    FROM information_schema.columns
                    WHERE table_schema = 'public'
                    GROUP BY table_name
                    ORDER BY table_name
                """)
                tables = [row[0] for row in cur.fetchall()]

                # Get schema text
                cur.execute("""
                    SELECT table_name, column_name
                    FROM information_schema.columns
                    WHERE table_schema = 'public'
                    ORDER BY table_name, ordinal_position
                """)
                schema_lines: list[str] = []
                current_table = None
                for row in cur.fetchall():
                    table_name = row[0]
                    column_name = row[1]
                    if table_name != current_table:
                        if current_table is not None:
                            schema_lines.append("")  # separator
                        schema_lines.append(f"Table: {table_name}")
                        current_table = table_name
                    schema_lines.append(f"  Columns: {column_name}")

                schema_text = "\n".join(schema_lines) if schema_lines else ""

        return jsonify({
            "success": True,
            "reason": None,
            "tables": tables,
            "schema_text": schema_text
        })
    except Exception as e:
        return jsonify({"success": False, "reason": str(e)}), 400


@app.route("/api/ask", methods=["POST"])
def ask():
    start_time = time.perf_counter()
    data = request.get_json(force=True) or {}
    question = data.get("question", "").strip()
    few_shot = data.get("few_shot", False)

    if not question:
        return jsonify({"detail": "Question is required"}), 400

    backend = get_backend()

    # Determine which DB to use: user connection from query param or session, otherwise default
    conn_url = data.get("conn_url") or user_connections.get("current") if isinstance(user_connections.get("current"), str) else None

    # Introspect or use fallback tables
    try:
        if conn_url:
            schema_text = get_schema_text(conn_url)
            known_tables = get_known_tables(conn_url)
        else:
            admin_url = get_admin_conn_url()
            schema_text = get_schema_text(admin_url)
            known_tables = get_known_tables(admin_url)
    except Exception:
        schema_text = "DVD rental database schema"
        known_tables = {
            "country", "city", "address", "customer", "language",
            "category", "film", "film_category", "actor", "film_actor",
            "store", "staff", "inventory", "rental", "payment"
        }

    # 1. Build prompt
    examples = FEW_SHOT_EXAMPLES if few_shot else None
    prompt = build_prompt(schema_text, question, examples)

    # 2. Generate SQL via LLMBackend
    try:
        llm_response = backend.generate_sql(prompt)
        generated_sql = llm_response.sql
    except Exception as exc:
        return jsonify({"detail": f"LLM generation failed: {exc}"}), 500

    # 3. Safety Guard
    guard_result = guard(generated_sql, known_tables)
    if guard_result.blocked:
        return jsonify({"detail": f"Query blocked by SQL guard: {guard_result.reason}"}), 400

    safe_sql = guard_result.sql

    # 4. Execute query
    timeout_sec = int(os.getenv("QUERY_TIMEOUT_SECONDS", "5"))
    conn_url = conn_url or user_connections.get("current") or get_readonly_conn_url()

    try:
        columns, rows = execute_query(safe_sql, conn_url, timeout_seconds=timeout_sec)
    except Exception as exc:
        return jsonify({"detail": f"Database execution error: {exc}"}), 500

    # 5. Charts
    chart_spec = pick_chart(columns, rows, question)
    plotly_fig = None
    try:
        plotly_fig = generate_plotly_fig(chart_spec, rows)
    except Exception:
        pass

    latency_ms = (time.perf_counter() - start_time) * 1000.0

    return jsonify({
        "sql": safe_sql,
        "columns": columns,
        "rows": rows,
        "chart": chart_spec,
        "chart_spec": chart_spec,
        "plotly_fig": plotly_fig,
        "latency_ms": latency_ms,
        "backend": backend.name,
        "blocked": False,
        "block_reason": None,
    })


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=True)
