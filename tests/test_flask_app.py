"""Unit tests for Flask app."""
from unittest.mock import MagicMock, patch

import pytest

from src.app.flask_app import app


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


def test_flask_index(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"QueryIQ" in response.data
    assert b"showSql" in response.data


def test_flask_health(client, monkeypatch):
    monkeypatch.setenv("LLM_BACKEND", "mock")
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "ok"
    assert data["backend"] == "mock"
    assert data["model"] == "mock"


def test_flask_health_invalid_backend(client, monkeypatch):
    monkeypatch.setenv("LLM_BACKEND", "does_not_exist")
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "ok"
    assert "error:" in data["backend"]
    assert data["model"] is None


def test_flask_schema_fallback(client):
    with patch("src.app.flask_app.get_schema_text", side_effect=RuntimeError("db offline")):
        response = client.get("/api/schema")
    assert response.status_code == 200
    data = response.get_json()
    assert "tables" in data
    assert "film" in data["tables"]
    assert "unavailable" in data["schema_text"].lower()


def test_flask_connect_missing_url(client):
    response = client.post("/api/connect", json={})
    assert response.status_code == 400
    data = response.get_json()
    assert data["success"] is False
    assert "No connection URL" in data["reason"]


def test_flask_connect_invalid_json(client):
    response = client.post(
        "/api/connect",
        data="{not valid json",
        content_type="application/json",
    )
    assert response.status_code == 400
    data = response.get_json()
    assert data["success"] is False
    assert "Invalid JSON" in data["reason"]


def test_flask_connect_success(client):
    mock_cursor = MagicMock()
    mock_cursor.fetchall.return_value = [
        ("film", "film_id"),
        ("film", "title"),
        ("actor", "actor_id"),
    ]
    mock_conn = MagicMock()
    mock_conn.__enter__.return_value = mock_conn
    mock_conn.cursor.return_value.__enter__.return_value = mock_cursor

    with patch("psycopg.connect", return_value=mock_conn):
        response = client.post(
            "/api/connect",
            json={"conn_url": "postgresql://user:pass@localhost:5432/testdb"},
        )

    assert response.status_code == 200
    data = response.get_json()
    assert data["success"] is True
    assert data["tables"] == ["actor", "film"]
    assert "Table: film" in data["schema_text"]
    assert "Columns: film_id, title" in data["schema_text"]


def test_flask_ask_missing_question(client):
    response = client.post("/api/ask", json={})
    assert response.status_code == 400
    data = response.get_json()
    assert "Question is required" in data["detail"]


def test_flask_ask_invalid_json(client):
    response = client.post(
        "/api/ask",
        data="{broken",
        content_type="application/json",
    )
    assert response.status_code == 400
    data = response.get_json()
    assert "Invalid JSON" in data["detail"]


def test_flask_ask_invalid_backend_returns_json(client, monkeypatch):
    monkeypatch.setenv("LLM_BACKEND", "invalid_backend_name")
    response = client.post("/api/ask", json={"question": "List films"})
    assert response.status_code == 500
    assert response.is_json
    assert "configuration error" in response.get_json()["detail"].lower()


def test_flask_ask_empty_result_set(client, monkeypatch):
    monkeypatch.setenv("LLM_BACKEND", "mock")
    with patch("src.app.flask_app.get_schema_text", return_value="Table: film\n  Columns: title"), \
         patch("src.app.flask_app.get_known_tables", return_value={"film"}), \
         patch("src.app.flask_app.execute_query", return_value=(["title"], [])):
        response = client.post("/api/ask", json={"question": "List films"})

    assert response.status_code == 200
    data = response.get_json()
    assert data["rows"] == []
    assert data["columns"] == ["title"]
    assert "plotly_fig" in data


def test_flask_ask_pie_chart_generates_plotly_fig(client, monkeypatch):
    monkeypatch.setenv("LLM_BACKEND", "mock")
    rows = [{"rating": "PG", "count": 10}, {"rating": "R", "count": 5}]
    with patch("src.app.flask_app.get_schema_text", return_value="Table: film\n  Columns: rating"), \
         patch("src.app.flask_app.get_known_tables", return_value={"film"}), \
         patch("src.app.flask_app.execute_query", return_value=(["rating", "count"], rows)):
        response = client.post("/api/ask", json={"question": "What is the distribution by rating?"})

    assert response.status_code == 200
    data = response.get_json()
    assert data["chart"]["type"] == "pie"
    assert data["plotly_fig"] is not None
    assert data["plotly_fig"]["data"][0]["type"] == "pie"
    assert data["model_used"] == "mock"
    assert data["fallback_used"] is False


def test_flask_ask_reports_fallback_used(client):
    fake_backend = MagicMock()
    fake_backend.name = "GeminiBackend(gemini-3.8-flash)"
    fake_backend.primary_model = "gemini-3.8-flash"
    fake_resp = MagicMock(sql="SELECT title FROM film LIMIT 5", model_id="gemini-3.7-flash")
    fake_backend.generate_sql.return_value = fake_resp

    with patch("src.app.flask_app.get_backend", return_value=fake_backend), \
         patch("src.app.flask_app.get_schema_text", return_value="Table: film\n  Columns: title"), \
         patch("src.app.flask_app.get_known_tables", return_value={"film"}), \
         patch("src.app.flask_app.execute_query", return_value=(["title"], [{"title": "A"}])):
        response = client.post("/api/ask", json={"question": "List 5 films"})

    assert response.status_code == 200
    data = response.get_json()
    assert data["model_used"] == "gemini-3.7-flash"
    assert data["fallback_used"] is True


def _reset_ip_usage():
    from src.app import flask_app

    with flask_app._ip_usage_lock:
        flask_app._ip_free_usage.clear()


def test_free_question_limit_enforced_then_402(client, monkeypatch):
    _reset_ip_usage()
    monkeypatch.setenv("LLM_BACKEND", "gemini")
    monkeypatch.setenv("FREE_QUESTIONS_LIMIT", "1")

    fake_backend = MagicMock()
    fake_backend.name = "GeminiBackend(gemini-4-hydrogen)"
    fake_backend.primary_model = "gemini-4-hydrogen"
    fake_backend.generate_sql.return_value = MagicMock(
        sql="SELECT title FROM film LIMIT 5", model_id="gemini-4-hydrogen"
    )

    with patch("src.app.flask_app.get_backend", return_value=fake_backend), \
         patch("src.app.flask_app.get_schema_text", return_value="Table: film\n  Columns: title"), \
         patch("src.app.flask_app.get_known_tables", return_value={"film"}), \
         patch("src.app.flask_app.execute_query", return_value=(["title"], [{"title": "A"}])):
        r1 = client.post("/api/ask", json={"question": "List films"})
        assert r1.status_code == 200
        d1 = r1.get_json()
        assert d1["free_questions_remaining"] == 0
        assert d1["using_custom_key"] is False

        r2 = client.post("/api/ask", json={"question": "List more films"})
        assert r2.status_code == 402
        d2 = r2.get_json()
        assert d2["code"] == "API_KEY_REQUIRED"
        assert d2["free_questions_remaining"] == 0


def test_byok_header_bypasses_limit_with_request_scoped_backend(client, monkeypatch):
    _reset_ip_usage()
    monkeypatch.setenv("LLM_BACKEND", "gemini")
    monkeypatch.setenv("FREE_QUESTIONS_LIMIT", "0")

    mock_instance = MagicMock()
    mock_instance.name = "GeminiBackend(gemini-4-hydrogen)"
    mock_instance.primary_model = "gemini-4-hydrogen"
    mock_instance.generate_sql.return_value = MagicMock(
        sql="SELECT title FROM film LIMIT 5", model_id="gemini-4-hydrogen"
    )

    with patch("src.app.flask_app.GeminiBackend", return_value=mock_instance) as mock_cls, \
         patch("src.app.flask_app.get_schema_text", return_value="Table: film\n  Columns: title"), \
         patch("src.app.flask_app.get_known_tables", return_value={"film"}), \
         patch("src.app.flask_app.execute_query", return_value=(["title"], [{"title": "A"}])):
        resp = client.post(
            "/api/ask",
            json={"question": "List films"},
            headers={"X-Gemini-Api-Key": "user-test-key"},
        )

    assert resp.status_code == 200
    data = resp.get_json()
    assert data["using_custom_key"] is True
    assert "user-test-key" not in str(data)
    mock_cls.assert_called_once_with(api_key="user-test-key")


def test_failed_llm_does_not_consume_free_question(client, monkeypatch):
    _reset_ip_usage()
    monkeypatch.setenv("LLM_BACKEND", "gemini")
    monkeypatch.setenv("FREE_QUESTIONS_LIMIT", "1")

    failing_backend = MagicMock()
    failing_backend.name = "GeminiBackend(gemini-4-hydrogen)"
    failing_backend.primary_model = "gemini-4-hydrogen"
    failing_backend.generate_sql.side_effect = RuntimeError("503 high demand")

    with patch("src.app.flask_app.get_backend", return_value=failing_backend), \
         patch("src.app.flask_app.get_schema_text", return_value="Table: film\n  Columns: title"), \
         patch("src.app.flask_app.get_known_tables", return_value={"film"}):
        r1 = client.post("/api/ask", json={"question": "List films"})
        assert r1.status_code == 500

    health = client.get("/api/health").get_json()
    assert health["free_questions_remaining"] == 1


def test_verify_key_success_and_invalid(client):
    ok_backend = MagicMock()
    ok_backend.primary_model = "gemini-4-hydrogen"
    ok_backend.generate_sql.return_value = MagicMock(model_id="gemini-4-hydrogen")
    with patch("src.app.flask_app.GeminiBackend", return_value=ok_backend):
        r_ok = client.post("/api/verify-key", headers={"X-Gemini-Api-Key": "good-key"})
    assert r_ok.status_code == 200
    assert r_ok.get_json() == {"valid": True, "model": "gemini-4-hydrogen"}

    bad_backend = MagicMock()
    bad_backend.generate_sql.side_effect = RuntimeError("Gemini authentication failed (403 API_KEY_INVALID)")
    with patch("src.app.flask_app.GeminiBackend", return_value=bad_backend):
        r_bad = client.post("/api/verify-key", headers={"X-Gemini-Api-Key": "bad-key"})
    assert r_bad.status_code == 401
    assert r_bad.get_json()["valid"] is False


def test_allow_custom_db_false_blocks_connect(client, monkeypatch):
    monkeypatch.setenv("ALLOW_CUSTOM_DB", "false")
    resp = client.post("/api/connect", json={"conn_url": "postgresql://u:p@localhost:5432/db"})
    assert resp.status_code == 403
    assert resp.get_json()["success"] is False

    health = client.get("/api/health").get_json()
    assert health["allow_custom_db"] is False


def test_mock_backend_bypasses_free_limit(client, monkeypatch):
    _reset_ip_usage()
    monkeypatch.setenv("LLM_BACKEND", "mock")
    monkeypatch.setenv("FREE_QUESTIONS_LIMIT", "0")

    with patch("src.app.flask_app.get_schema_text", return_value="Table: film\n  Columns: title"), \
         patch("src.app.flask_app.get_known_tables", return_value={"film"}), \
         patch("src.app.flask_app.execute_query", return_value=(["title"], [{"title": "A"}])):
        resp = client.post("/api/ask", json={"question": "List films"})
    assert resp.status_code == 200
