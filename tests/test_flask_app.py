"""Unit tests for Flask app."""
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


def test_flask_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "ok"


def test_flask_schema(client):
    response = client.get("/api/schema")
    assert response.status_code == 200
    data = response.get_json()
    assert "tables" in data
    assert "schema_text" in data


def test_flask_ask_missing_question(client):
    response = client.post("/api/ask", json={})
    assert response.status_code == 400
    data = response.get_json()
    assert "Question is required" in data["detail"]
