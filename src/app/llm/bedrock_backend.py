"""AWS Bedrock LLM backend (Anthropic Claude models)."""
from __future__ import annotations

import json
import os
import re
import time
from typing import Any

from .base import LLMBackend, LLMResponse

try:
    import boto3
    import botocore.exceptions
    from botocore.config import Config as BotocoreConfig
except ImportError:
    boto3 = None  # type: ignore[assignment]
    botocore = None  # type: ignore[assignment]
    BotocoreConfig = None  # type: ignore[assignment]

_FENCE_RE = re.compile(r"```(?:sql)?\s*(.*?)\s*```", re.DOTALL | re.IGNORECASE)


def _strip_fences(text: str) -> str:
    """Remove ```sql ... ``` or ``` ... ``` markdown fences."""
    match = _FENCE_RE.search(text)
    if match:
        return match.group(1).strip()
    return text.strip()


class BedrockBackend(LLMBackend):
    """LLM backend that invokes Anthropic Claude models via AWS Bedrock."""

    def __init__(
        self,
        model_id: str | None = None,
        region: str | None = None,
    ) -> None:
        self._model_id = model_id or os.getenv(
            "BEDROCK_MODEL_ID", "us.anthropic.claude-sonnet-4-6"
        )
        self._region = region or os.getenv("AWS_REGION", "us-east-1")
        if boto3 is None or BotocoreConfig is None:
            raise RuntimeError(
                "AWS Bedrock dependencies are not installed. Install 'boto3' to use BedrockBackend."
            )
        retry_config = BotocoreConfig(
            retries={"max_attempts": 2, "mode": "standard"},
            connect_timeout=5,
            read_timeout=20,
        )
        self._client: Any = boto3.client(
            "bedrock-runtime",
            region_name=self._region,
            config=retry_config,
        )

    def generate_sql(self, prompt: str) -> LLMResponse:
        """Generate SQL using Bedrock.

        Tries the Converse API first with bounded backoff on throttling,
        then falls back to the legacy invokeModel API for older model versions.
        """
        t0 = time.perf_counter()
        raw_text = ""
        usage: dict[str, Any] = {}
        last_error: Exception | None = None
        client_error_cls = botocore.exceptions.ClientError if botocore is not None else Exception

        # --- Attempt 1: Converse API (newer models) with bounded backoff ---
        for attempt in range(2):
            try:
                response = self._client.converse(
                    modelId=self._model_id,
                    messages=[{"role": "user", "content": [{"text": prompt}]}],
                    inferenceConfig={"maxTokens": 512, "temperature": 0.0},
                )
                latency_ms = (time.perf_counter() - t0) * 1000.0
                raw_text = response["output"]["message"]["content"][0]["text"]
                usage = response.get("usage", {})
                last_error = None
                break
            except client_error_cls as exc:
                code = exc.response.get("Error", {}).get("Code", "")
                if code in ("ThrottlingException", "TooManyRequestsException", "ModelNotReadyException") and attempt < 1:
                    time.sleep(1.5)
                    continue
                last_error = exc
                break
            except Exception as exc:
                last_error = exc
                break

        # --- Attempt 2: Legacy invokeModel API ---
        if not raw_text:
            body = json.dumps(
                {
                    "anthropic_version": "bedrock-2023-05-31",
                    "max_tokens": 512,
                    "messages": [{"role": "user", "content": prompt}],
                }
            )
            try:
                response = self._client.invoke_model(
                    modelId=self._model_id,
                    contentType="application/json",
                    accept="application/json",
                    body=body,
                )
                latency_ms = (time.perf_counter() - t0) * 1000.0
                response_body = json.loads(response["body"].read())
                raw_text = response_body["content"][0]["text"]
                usage = response_body.get("usage", {})
            except client_error_cls as exc:
                last_error = exc

        if last_error is not None and not raw_text:
            raise RuntimeError(f"Bedrock ClientError: {last_error}") from last_error

        sql = _strip_fences(raw_text)
        return LLMResponse(
            sql=sql,
            raw_response=raw_text,
            prompt_tokens=usage.get("input_tokens", 0),
            completion_tokens=usage.get("output_tokens", 0),
            latency_ms=latency_ms,
            model_id=self._model_id,
        )

    @property
    def name(self) -> str:
        return "bedrock"

