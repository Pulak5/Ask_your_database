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
