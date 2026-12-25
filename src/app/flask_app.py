"""Flask Web UI Application for Ask Your Database."""
from __future__ import annotations

import os
import secrets
import threading
import time

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, session
from werkzeug.exceptions import HTTPException

from .charts import generate_plotly_fig, pick_chart
from .database import execute_query, get_admin_conn_url, get_readonly_conn_url
from .llm.factory import get_backend
from .llm.gemini_backend import GeminiBackend
from .prompts import FEW_SHOT_EXAMPLES, build_prompt
from .schema import get_known_tables, get_schema_text
from .sql_guard import guard

load_dotenv()

app = Flask(__name__, template_folder="templates")
app.secret_key = os.getenv("FLASK_SECRET_KEY") or secrets.token_hex(32)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

# Thread-safe in-memory IP counter for free host-key usage
_ip_usage_lock = threading.Lock()
_ip_free_usage: dict[str, int] = {}

FALLBACK_TABLES = [
    "country", "city", "address", "customer", "language",
    "category", "film", "film_category", "actor", "film_actor",
    "store", "staff", "inventory", "rental", "payment",
]


def _get_free_questions_limit() -> int:
    raw = os.getenv("FREE_QUESTIONS_LIMIT", "1").strip()
    try:
        return int(raw)
    except ValueError:
        return 1


def _allow_custom_db() -> bool:
    raw = os.getenv("ALLOW_CUSTOM_DB", "true").strip().lower()
    return raw not in ("0", "false", "no", "off")


def _get_client_ip() -> str:
    forwarded = (request.headers.get("X-Forwarded-For") or "").strip()
    if forwarded:
        return forwarded.split(",", 1)[0].strip()
    return request.remote_addr or "unknown"


def _get_free_usage_state() -> tuple[int, int | None]:
    """Return (limit, remaining). remaining is None when unlimited (< 0)."""
    limit = _get_free_questions_limit()
    if limit < 0:
        return limit, None

    cookie_used = int(session.get("queryiq_free_used", 0) or 0)
    ip = _get_client_ip()
    with _ip_usage_lock:
        ip_used = _ip_free_usage.get(ip, 0)

    used = max(cookie_used, ip_used)
    return limit, max(0, limit - used)


def _consume_free_question() -> tuple[int, int | None]:
    """Increment both signed session cookie and per-IP counter."""
    limit = _get_free_questions_limit()
    if limit < 0:
        return limit, None

    cookie_used = int(session.get("queryiq_free_used", 0) or 0) + 1
    session["queryiq_free_used"] = cookie_used

    ip = _get_client_ip()
    with _ip_usage_lock:
        ip_used = _ip_free_usage.get(ip, 0) + 1
        _ip_free_usage[ip] = ip_used

    used = max(cookie_used, ip_used)
    return limit, max(0, limit - used)


def _get_backend_model(backend: object) -> str:
    """Return the configured primary model name without exposing secrets."""
    primary = getattr(backend, "primary_model", None)
    if isinstance(primary, str) and primary:
        return primary
    model_id = getattr(backend, "model_id", None) or getattr(backend, "_model_id", None)
    if isinstance(model_id, str) and model_id:
        return model_id
    return getattr(backend, "name", "unknown")


def _get_user_api_key() -> str:
    """Read optional BYOK header without logging or echoing it."""
    return (request.headers.get("X-Gemini-Api-Key") or "").strip()


@app.errorhandler(HTTPException)
def handle_http_exception(exc: HTTPException):
    if request.path.startswith("/api/"):
        return jsonify({"detail": exc.description or exc.name}), exc.code or 500
    return exc


@app.errorhandler(Exception)
def handle_unexpected_exception(exc: Exception):
    if request.path.startswith("/api/"):
        return jsonify({"detail": f"Internal server error: {exc}"}), 500
    raise exc


def _parse_json_body() -> dict | None:
    """Safely parse a JSON request body, returning None if malformed."""
    data = request.get_json(silent=True)
    if data is None or not isinstance(data, dict):
        return None
    return data


@app.route("/")
def index():
    try:
        backend = get_backend()
        backend_name = backend.name
        model_name = _get_backend_model(backend)
    except Exception as exc:
        backend_name = f"Offline / Error: {exc}"
        model_name = "offline"
    return render_template("index.html", backend_name=backend_name, model_name=model_name)


@app.route("/api/health")
def health():
    try:
        backend = get_backend()
        backend_name = backend.name
        model_name = _get_backend_model(backend)
    except Exception as exc:
        backend_name = f"error: {exc}"
        model_name = None

    limit, remaining = _get_free_usage_state()
    using_custom_key = bool(_get_user_api_key())
    return jsonify({
        "status": "ok",
        "backend": backend_name,
        "model": model_name,
        "free_questions_limit": limit,
        "free_questions_remaining": remaining,
        "using_custom_key": using_custom_key,
        "allow_custom_db": _allow_custom_db(),
    })


@app.route("/api/verify-key", methods=["POST"])
def verify_key():
    """Verify a visitor-supplied Gemini API key without storing or logging it."""
    user_key = _get_user_api_key()
    if not user_key:
        return jsonify({"valid": False, "detail": "No API key provided."}), 400

    try:
        temp_backend = GeminiBackend(api_key=user_key)
        resp = temp_backend.generate_sql("Output only: SELECT 1;")
        return jsonify({
            "valid": True,
            "model": resp.model_id or temp_backend.primary_model,
        })
    except Exception as exc:
        msg = str(exc)
        low = msg.lower()
        if "authentication failed" in low or "401" in low or "403" in low or "api_key_invalid" in low:
            return jsonify({"valid": False, "detail": "Invalid Gemini API key. Check the key and try again."}), 401
        if "429" in low or "quota" in low or "rate limit" in low:
            return jsonify({"valid": False, "detail": "Key is valid but quota/rate limit is exceeded (HTTP 429)."}), 429
        if "503" in low or "high demand" in low or "unavailable" in low:
            return jsonify({"valid": False, "detail": "Gemini is temporarily under high demand (HTTP 503). Try again shortly."}), 503
        return jsonify({"valid": False, "detail": f"Key verification failed: {msg}"}), 400


@app.route("/api/schema")
def schema():
    try:
        admin_url = get_admin_conn_url()
        schema_text = get_schema_text(admin_url)
        tables = sorted(list(get_known_tables(admin_url)))
    except Exception:
        schema_text = "Schema introspection unavailable (database offline)"
        tables = list(FALLBACK_TABLES)
    return jsonify({"schema_text": schema_text, "tables": tables})


@app.route("/api/connect", methods=["POST"])
def connect():
    """Accept a PostgreSQL connection URL, test it, and introspect the schema."""
    if not _allow_custom_db():
        return jsonify({
            "success": False,
            "reason": "Custom database connections are disabled on this hosted demo.",
        }), 403

    data = _parse_json_body()
    if data is None:
        return jsonify({"success": False, "reason": "Invalid JSON body"}), 400

    conn_url = (data.get("conn_url") or "").strip()
    if not conn_url:
        return jsonify({"success": False, "reason": "No connection URL provided"}), 400

    try:
        import psycopg

        connect_timeout = int(os.getenv("DB_CONNECT_TIMEOUT_SECONDS", "12"))
        with psycopg.connect(conn_url, connect_timeout=connect_timeout) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.execute("""
                    SELECT table_name, column_name
                    FROM information_schema.columns
                    WHERE table_schema = 'public'
                    ORDER BY table_name, ordinal_position
                """)
                schema_map: dict[str, list[str]] = {}
                for table_name, column_name in cur.fetchall():
                    schema_map.setdefault(table_name, []).append(column_name)

        tables = sorted(schema_map.keys())
        schema_lines: list[str] = []
        for table_name in tables:
            cols = ", ".join(schema_map[table_name])
            schema_lines.append(f"Table: {table_name}")
            schema_lines.append(f"  Columns: {cols}")
        schema_text = "\n".join(schema_lines)

        return jsonify({
            "success": True,
            "reason": None,
            "tables": tables,
            "schema_text": schema_text,
        })
    except Exception as exc:
        return jsonify({"success": False, "reason": str(exc)}), 400


@app.route("/api/ask", methods=["POST"])
def ask():
    start_time = time.perf_counter()
    data = _parse_json_body()
    if data is None:
        return jsonify({"detail": "Invalid JSON request body"}), 400

    question = (data.get("question") or "").strip()
    few_shot = bool(data.get("few_shot", False))

    if not question:
        return jsonify({"detail": "Question is required"}), 400

    user_key = _get_user_api_key()
    using_custom_key = bool(user_key)
    backend_env = os.getenv("LLM_BACKEND", "mock").lower().strip()
    limit, remaining = _get_free_usage_state()

    # Enforce host-key free limit only when NOT using BYOK, NOT mock, and limit >= 0
    enforce_limit = (not using_custom_key) and (backend_env != "mock") and (limit >= 0)
    if enforce_limit and remaining is not None and remaining <= 0:
        msg = (
            "You've used your 1 free question. Enter your own free Gemini API key to continue."
            if limit == 1
            else f"You've used your {limit} free questions. Enter your own free Gemini API key to continue."
        )
        return jsonify({
            "detail": msg,
            "code": "API_KEY_REQUIRED",
            "free_questions_limit": limit,
            "free_questions_remaining": 0,
            "using_custom_key": False,
        }), 402

    try:
        if using_custom_key:
            # Request-scoped GeminiBackend — never mutate a shared global backend
            backend = GeminiBackend(api_key=user_key)
        else:
            backend = get_backend()
    except Exception as exc:
        return jsonify({"detail": f"LLM backend configuration error: {exc}"}), 500

    configured_model = _get_backend_model(backend)

    # Determine which DB to use: user-supplied connection URL or default
    conn_url = (data.get("conn_url") or "").strip() or None
    if conn_url and not _allow_custom_db():
        return jsonify({"detail": "Custom database connections are disabled on this hosted demo."}), 403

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
        known_tables = set(FALLBACK_TABLES)

    # 1. Build prompt
    examples = FEW_SHOT_EXAMPLES if few_shot else None
    prompt = build_prompt(schema_text, question, examples)

    # 2. Generate SQL via LLMBackend
    try:
        llm_response = backend.generate_sql(prompt)
        generated_sql = llm_response.sql
        model_used = llm_response.model_id or configured_model
    except Exception as exc:
        return jsonify({"detail": f"LLM generation failed: {exc}"}), 500

    # Consume free question only AFTER successful LLM generation
    if enforce_limit:
        limit, remaining = _consume_free_question()

    fallback_used = bool(configured_model and model_used and model_used != configured_model)

    # 3. Safety Guard
    guard_result = guard(generated_sql, known_tables)
    if guard_result.blocked:
        return jsonify({"detail": f"Query blocked by SQL guard: {guard_result.reason}"}), 400

    safe_sql = guard_result.sql

    # 4. Execute query
    timeout_sec = int(os.getenv("QUERY_TIMEOUT_SECONDS", "5"))
    if not conn_url:
        conn_url = get_readonly_conn_url()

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
        "model_used": model_used,
        "fallback_used": fallback_used,
        "free_questions_limit": limit,
        "free_questions_remaining": remaining,
        "using_custom_key": using_custom_key,
        "blocked": False,
        "block_reason": None,
    })


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "0") == "1"
    app.run(host="0.0.0.0", port=port, debug=debug)
