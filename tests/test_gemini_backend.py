"""Unit tests for Gemini backend failover, normalization, and error handling."""
from unittest.mock import MagicMock, patch

import pytest

from src.app.llm.gemini_backend import (
    GeminiBackend,
    build_candidate_models,
    normalize_model_id,
)


def _mock_response(sql: str = "```sql\nSELECT * FROM film;\n```", prompt_t: int = 10, comp_t: int = 5):
    resp = MagicMock()
    resp.text = sql
    resp.usage_metadata.prompt_token_count = prompt_t
    resp.usage_metadata.candidates_token_count = comp_t
    return resp


def test_normalize_and_deduplicate_models():
    assert normalize_model_id("models/gemini-4-hydrogen") == "gemini-4-hydrogen"
    assert normalize_model_id("  gemini-3.5-flash-lite  ") == "gemini-3.5-flash-lite"

    candidates = build_candidate_models(
        "models/gemini-4-hydrogen",
        "gemini-4-hydrogen, models/gemini-3.5-flash-lite, gemini-3.5-flash-lite, , gemini-3.1-flash-lite",
    )
    assert candidates == ["gemini-4-hydrogen", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]


def test_empty_fallback_models_disables_fallbacks(monkeypatch):
    monkeypatch.setenv("GEMINI_FALLBACK_MODELS", "")
    backend = GeminiBackend(api_key="test_key", model_id="gemini-4-hydrogen")
    assert backend.candidate_models == ["gemini-4-hydrogen"]


def test_gemini_backend_default_models(monkeypatch):
    monkeypatch.delenv("GEMINI_MODEL_ID", raising=False)
    monkeypatch.delenv("GEMINI_FALLBACK_MODELS", raising=False)
    backend = GeminiBackend(api_key="test_key")
    assert backend.primary_model == "gemini-4-hydrogen"
    assert backend.candidate_models == [
        "gemini-4-hydrogen",
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-3.8-flash",
    ]


def test_gemini_backend_generate_sql_no_sampling_params():
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = _mock_response()

    backend = GeminiBackend(api_key="test_key", model_id="gemini-4-hydrogen", fallback_models="")
    backend._client = mock_client
    resp = backend.generate_sql("Show all films")

    assert resp.sql == "SELECT * FROM film;"
    assert resp.model_id == "gemini-4-hydrogen"
    assert backend.last_model_used == "gemini-4-hydrogen"
    assert resp.prompt_tokens == 10
    assert resp.completion_tokens == 5
    assert resp.latency_ms > 0
    call_kwargs = mock_client.models.generate_content.call_args.kwargs
    assert "config" not in call_kwargs


def test_gemini_backend_missing_client_raises_clear_error():
    backend = GeminiBackend(api_key="test_key", model_id="gemini-4-hydrogen")
    backend._client = None
    backend._init_error = "No module named 'google'"

    with pytest.raises(RuntimeError, match="Gemini client is not initialized"):
        backend.generate_sql("Show all films")


def test_gemini_backend_503_retries_primary_then_failover():
    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = [
        RuntimeError("503 UNAVAILABLE: This model is currently experiencing high demand."),
        RuntimeError("503 UNAVAILABLE: Still overloaded"),
        _mock_response("SELECT COUNT(*) FROM film;"),
    ]

    backend = GeminiBackend(
        api_key="test_key",
        model_id="gemini-4-hydrogen",
        fallback_models="gemini-3.5-flash-lite,gemini-3.1-flash-lite",
        retry_backoff_seconds=0.0,
    )
    backend._client = mock_client

    resp = backend.generate_sql("Count films")
    assert resp.sql == "SELECT COUNT(*) FROM film;"
    assert resp.model_id == "gemini-3.5-flash-lite"
    assert backend.last_model_used == "gemini-3.5-flash-lite"
    called_models = [c.kwargs["model"] for c in mock_client.models.generate_content.call_args_list]
    assert called_models == ["gemini-4-hydrogen", "gemini-4-hydrogen", "gemini-3.5-flash-lite"]


def test_gemini_backend_429_and_404_failover_without_retry():
    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = [
        RuntimeError("429 RESOURCE_EXHAUSTED: limit: 0"),
        RuntimeError("404 NOT_FOUND: model not found"),
        _mock_response("SELECT title FROM film LIMIT 5;"),
    ]

    backend = GeminiBackend(
        api_key="test_key",
        model_id="gemini-4-hydrogen",
        fallback_models="gemini-3.5-flash-lite,gemini-3.1-flash-lite",
        retry_backoff_seconds=0.0,
    )
    backend._client = mock_client

    resp = backend.generate_sql("List 5 films")
    assert resp.model_id == "gemini-3.1-flash-lite"
    called_models = [c.kwargs["model"] for c in mock_client.models.generate_content.call_args_list]
    assert called_models == ["gemini-4-hydrogen", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]


def test_gemini_backend_auth_error_fails_fast():
    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = RuntimeError("403 API_KEY_INVALID")

    backend = GeminiBackend(
        api_key="bad_key",
        model_id="gemini-4-hydrogen",
        fallback_models="gemini-3.5-flash-lite,gemini-3.1-flash-lite",
        retry_backoff_seconds=0.0,
    )
    backend._client = mock_client

    with pytest.raises(RuntimeError, match="authentication failed"):
        backend.generate_sql("Show all films")
    assert mock_client.models.generate_content.call_count == 1


def test_gemini_backend_total_deadline_stops_failover():
    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = RuntimeError("503 high demand")

    backend = GeminiBackend(
        api_key="test_key",
        model_id="gemini-4-hydrogen",
        fallback_models="gemini-3.5-flash-lite,gemini-3.1-flash-lite",
        total_timeout_seconds=1.0,
        retry_backoff_seconds=0.0,
    )
    backend._client = mock_client

    # Calls: start(0.0), remaining(0.0), t0(0.1), wait_s(0.2), next remaining(2.0)
    with patch("src.app.llm.gemini_backend.time.perf_counter", side_effect=[0.0, 0.0, 0.1, 0.2, 2.0]):
        with pytest.raises(RuntimeError, match="total deadline"):
            backend.generate_sql("Show all films")
    assert mock_client.models.generate_content.call_count == 1
