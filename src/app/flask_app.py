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


@app.route("/api/ask", methods=["POST"])
def ask():
    start_time = time.perf_counter()
    data = request.get_json(force=True) or {}
    question = data.get("question", "").strip()
    few_shot = data.get("few_shot", False)

    if not question:
        return jsonify({"detail": "Question is required"}), 400

    backend = get_backend()

    # Introspect or use fallback tables
    try:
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
    readonly_url = get_readonly_conn_url()
    timeout_sec = int(os.getenv("QUERY_TIMEOUT_SECONDS", "5"))

    try:
        columns, rows = execute_query(safe_sql, readonly_url, timeout_seconds=timeout_sec)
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
