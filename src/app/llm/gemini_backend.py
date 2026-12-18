"""Google Gemini API backend implementation using google-genai."""
from __future__ import annotations

import os
import time
from typing import Any

from .base import LLMBackend, LLMResponse


class GeminiBackend(LLMBackend):
    """LLM Backend using Google Gemini (via google-genai SDK)."""

    def __init__(
        self,
        api_key: str | None = None,
        model_id: str | None = None,
    ) -> None:
        self.api_key = api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        self._model_id = model_id or os.getenv("GEMINI_MODEL_ID", "gemini-3.8-flash")

        try:
            from google import genai
            self._client = genai.Client(api_key=self.api_key) if self.api_key else genai.Client()
        except Exception:
            self._client = None

    @property
    def name(self) -> str:
        return f"GeminiBackend({self._model_id})"

    def generate_sql(self, prompt: str) -> LLMResponse:
        t0 = time.perf_counter()
        
        response = self._client.models.generate_content(
            model=self._model_id,
            contents=prompt,
        )
        latency_ms = (time.perf_counter() - t0) * 1000.0

        raw_text = response.text or ""

        # Extract code block if markdown formatted
        sql_text = raw_text.strip()
        if "```sql" in sql_text:
            sql_text = sql_text.split("```sql")[1].split("```")[0].strip()
        elif "```" in sql_text:
            sql_text = sql_text.split("```")[1].split("```")[0].strip()

        # Token usage extraction if available
        prompt_tokens = 0
        completion_tokens = 0
        if hasattr(response, "usage_metadata") and response.usage_metadata:
            prompt_tokens = getattr(response.usage_metadata, "prompt_token_count", 0) or 0
            completion_tokens = getattr(response.usage_metadata, "candidates_token_count", 0) or 0

        return LLMResponse(
            sql=sql_text,
            raw_response=raw_text,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            latency_ms=latency_ms,
            model_id=self._model_id,
        )
