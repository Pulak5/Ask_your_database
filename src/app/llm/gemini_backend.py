"""Google Gemini API backend implementation using google-genai with bounded failover."""
from __future__ import annotations

import os
import time

from .base import LLMBackend, LLMResponse

DEFAULT_PRIMARY_MODEL = "gemini-4-hydrogen"
DEFAULT_FALLBACK_MODELS = (
    "gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemini-3.8-flash"
)


def normalize_model_id(model_id: str) -> str:
    """Strip whitespace and any accidental leading 'models/' prefix."""
    cleaned = model_id.strip()
    if cleaned.startswith("models/"):
        cleaned = cleaned[len("models/") :]
    return cleaned.strip()


def build_candidate_models(
    primary_model: str,
    fallback_models: str | list[str] | None = None,
) -> list[str]:
    """Return deduplicated ordered model list: [primary, ...fallbacks]."""
    raw_items: list[str] = [primary_model]
    if isinstance(fallback_models, str):
        raw_items.extend(fallback_models.split(","))
    elif fallback_models is not None:
        raw_items.extend(fallback_models)

    candidates: list[str] = []
    seen: set[str] = set()
    for item in raw_items:
        norm = normalize_model_id(item)
        if norm and norm not in seen:
            seen.add(norm)
            candidates.append(norm)
    return candidates


def _extract_sql(raw_text: str) -> str:
    """Strip markdown code fences if present."""
    sql_text = raw_text.strip()
    if "```sql" in sql_text:
        sql_text = sql_text.split("```sql", 1)[1].split("```", 1)[0].strip()
    elif "```" in sql_text:
        sql_text = sql_text.split("```", 1)[1].split("```", 1)[0].strip()
    return sql_text


def _classify_error(exc: Exception) -> tuple[str, bool, bool]:
    """Classify a Gemini SDK exception.

    Returns (category, should_failover, should_retry_primary).
    """
    msg = str(exc).lower()

    # Auth / API key errors — never retry or failover
    if any(
        tok in msg
        for tok in (
            "401",
            "403",
            "api_key_invalid",
            "invalid api key",
            "permission_denied",
            "unauthenticated",
        )
    ):
        return ("auth error", False, False)

    # Rate limit / quota (including Free Tier limit: 0) — fail over immediately
    if any(tok in msg for tok in ("429", "resource_exhausted", "limit: 0", "quota")):
        return ("quota/rate limit (429)", True, False)

    # Missing / unsupported model — fail over immediately
    if any(tok in msg for tok in ("404", "not found", "does not exist")):
        return ("model not found (404)", True, False)

    # Transient overload — 1 quick retry on primary, then fail over
    if any(tok in msg for tok in ("503", "unavailable", "high demand", "overloaded")):
        return ("high demand/unavailable (503)", True, True)

    # Timeout — 1 quick retry on primary, then fail over
    if any(tok in msg for tok in ("timeout", "timed out", "deadline")):
        return ("timeout", True, True)

    return ("error", False, False)


class GeminiBackend(LLMBackend):
    """LLM Backend using Google Gemini (via google-genai SDK) with failover."""

    def __init__(
        self,
        api_key: str | None = None,
        model_id: str | None = None,
        fallback_models: str | list[str] | None = None,
        timeout_seconds: float | None = None,
        total_timeout_seconds: float | None = None,
        retry_backoff_seconds: float = 1.0,
        thinking_level: str | None = None,
    ) -> None:
        self.api_key = api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        raw_primary = model_id or os.getenv("GEMINI_MODEL_ID") or DEFAULT_PRIMARY_MODEL
        self._model_id = normalize_model_id(raw_primary) or DEFAULT_PRIMARY_MODEL
        self._thinking_level = (
            thinking_level if thinking_level is not None else os.getenv("GEMINI_THINKING_LEVEL", "")
        ).strip().lower() or None

        if fallback_models is None:
            env_fallbacks = os.getenv("GEMINI_FALLBACK_MODELS")
            if env_fallbacks is None:
                fallback_models = DEFAULT_FALLBACK_MODELS
            else:
                fallback_models = env_fallbacks  # "" explicitly disables fallbacks

        self._candidate_models = build_candidate_models(self._model_id, fallback_models)
        self._timeout_seconds = (
            timeout_seconds
            if timeout_seconds is not None
            else float(os.getenv("GEMINI_TIMEOUT_SECONDS", "20"))
        )
        self._total_timeout_seconds = (
            total_timeout_seconds
            if total_timeout_seconds is not None
            else float(os.getenv("GEMINI_TOTAL_TIMEOUT_SECONDS", "45"))
        )
        self._retry_backoff_seconds = retry_backoff_seconds
        self.last_model_used: str | None = None
        self._init_error: str | None = None

        try:
            from google import genai
            from google.genai import types

            http_options = types.HttpOptions(timeout=int(self._timeout_seconds * 1000))
            if self.api_key:
                self._client = genai.Client(api_key=self.api_key, http_options=http_options)
            else:
                self._client = genai.Client(http_options=http_options)
        except Exception as exc:
            self._client = None
            self._init_error = str(exc)

    @property
    def primary_model(self) -> str:
        return self._model_id

    @property
    def candidate_models(self) -> list[str]:
        return list(self._candidate_models)

    @property
    def name(self) -> str:
        return f"GeminiBackend({self._model_id})"

    def generate_sql(self, prompt: str) -> LLMResponse:
        if self._client is None:
            detail = f" ({self._init_error})" if self._init_error else ""
            raise RuntimeError(
                "Gemini client is not initialized. Install 'google-genai' and configure "
                f"GEMINI_API_KEY{detail}."
            )

        start = time.perf_counter()
        deadline = start + self._total_timeout_seconds
        failures: list[str] = []

        for idx, model_name in enumerate(self._candidate_models):
            is_primary = idx == 0
            max_attempts = 2 if is_primary else 1

            for attempt in range(max_attempts):
                remaining = deadline - time.perf_counter()
                if remaining <= 0:
                    failures.append(f"{model_name}: total deadline ({self._total_timeout_seconds:.0f}s) reached")
                    summary = "; ".join(failures)
                    raise RuntimeError(
                        f"All Gemini models failed before deadline ({self._total_timeout_seconds:.0f}s): {summary}."
                    )

                try:
                    t0 = time.perf_counter()
                    call_kwargs: dict[str, object] = {
                        "model": model_name,
                        "contents": prompt,
                    }
                    # Pass optional thinking_level only when explicitly configured and supported
                    # by the installed google-genai SDK (and never set custom temperature/top_p/top_k).
                    if self._thinking_level:
                        try:
                            from google.genai import types

                            thinking_cls = getattr(types, "ThinkingConfig", None)
                            config_cls = getattr(types, "GenerateContentConfig", None)
                            if thinking_cls is not None and config_cls is not None:
                                call_kwargs["config"] = config_cls(
                                    thinking_config=thinking_cls(thinking_level=self._thinking_level)
                                )
                        except Exception:
                            pass

                    response = self._client.models.generate_content(**call_kwargs)
                    latency_ms = (time.perf_counter() - t0) * 1000.0
                    raw_text = response.text or ""
                    sql_text = _extract_sql(raw_text)

                    prompt_tokens = 0
                    completion_tokens = 0
                    if hasattr(response, "usage_metadata") and response.usage_metadata:
                        prompt_tokens = getattr(response.usage_metadata, "prompt_token_count", 0) or 0
                        completion_tokens = getattr(response.usage_metadata, "candidates_token_count", 0) or 0

                    self.last_model_used = model_name
                    return LLMResponse(
                        sql=sql_text,
                        raw_response=raw_text,
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        latency_ms=latency_ms,
                        model_id=model_name,
                    )
                except Exception as exc:
                    category, should_failover, should_retry_primary = _classify_error(exc)
                    if not should_failover:
                        if category == "auth error":
                            raise RuntimeError(
                                f"Gemini authentication failed for model '{model_name}'. "
                                "Check GEMINI_API_KEY in your .env file."
                            ) from exc
                        raise RuntimeError(f"Gemini API error ({model_name}): {exc}") from exc

                    if is_primary and should_retry_primary and attempt < max_attempts - 1:
                        wait_s = min(self._retry_backoff_seconds, max(0.0, deadline - time.perf_counter()))
                        if wait_s > 0:
                            time.sleep(wait_s)
                        continue

                    failures.append(f"{model_name}: {category}")
                    break

        summary = "; ".join(failures)
        raise RuntimeError(
            f"All Gemini models failed ({summary}). Try again shortly or adjust GEMINI_MODEL_ID / GEMINI_FALLBACK_MODELS."
        )
