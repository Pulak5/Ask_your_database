"""Unit tests for Gemini backend."""
from unittest.mock import MagicMock, patch
import pytest

from src.app.llm.gemini_backend import GeminiBackend


def test_gemini_backend_generate_sql():
    mock_client = MagicMock()

    mock_response = MagicMock()
    mock_response.text = "```sql\nSELECT * FROM film;\n```"
    mock_response.usage_metadata.prompt_token_count = 10
    mock_response.usage_metadata.candidates_token_count = 5

    mock_client.models.generate_content.return_value = mock_response

    backend = GeminiBackend(api_key="test_key", model_id="gemini-3.8-flash")
    backend._client = mock_client
    resp = backend.generate_sql("Show all films")

    assert resp.sql == "SELECT * FROM film;"
    assert resp.model_id == "gemini-3.8-flash"
    assert resp.prompt_tokens == 10
    assert resp.completion_tokens == 5
    assert resp.latency_ms > 0
