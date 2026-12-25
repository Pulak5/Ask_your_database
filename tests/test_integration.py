"""Integration tests for the Flask app using MockBackend and mocked DB."""
from unittest.mock import MagicMock, patch

import pytest

from src.app.flask_app import app


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("LLM_BACKEND", "mock")
    app.config["TESTING"] = True
    with patch("src.app.flask_app.execute_query") as mock_exec, \
         patch("src.app.flask_app.get_schema_text") as mock_schema, \
         patch("src.app.flask_app.get_known_tables") as mock_tables:
        mock_exec.return_value = (["title"], [{"title": "Test Film"}])
        mock_schema.return_value = "Table: film\n  Columns: film_id, title"
        mock_tables.return_value = {"film", "actor", "category", "rental", "payment", "customer"}

        with app.test_client() as test_client:
            yield test_client


def test_health(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["status"] == "ok"


def test_schema(client):
    resp = client.get("/api/schema")
    assert resp.status_code == 200
    assert "schema_text" in resp.get_json()


def test_ask_basic(client):
    resp = client.post("/api/ask", json={"question": "List all films"})
    assert resp.status_code == 200
    data = resp.get_json()
    assert "sql" in data
    assert "rows" in data
    assert isinstance(data["rows"], list)


def test_ask_blocked(client):
    with patch("src.app.flask_app.guard") as mock_guard:
        mock_guard.return_value = MagicMock(
            blocked=True,
            reason="INSERT not allowed",
            sql="INSERT INTO film VALUES (1)",
        )
        resp = client.post("/api/ask", json={"question": "insert a film"})
        assert resp.status_code == 400
        assert "blocked" in resp.get_json()["detail"].lower()


def test_ask_returns_chart_info(client):
    resp = client.post("/api/ask", json={"question": "List all films"})
    assert resp.status_code == 200
    data = resp.get_json()
    assert "chart" in data
    assert "type" in data["chart"]


def test_ask_missing_question_returns_error(client):
    resp = client.post("/api/ask", json={})
    assert resp.status_code == 400
