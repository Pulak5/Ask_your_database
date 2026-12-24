#!/usr/bin/env bash
# QueryIQ — serve the base model with the trained LoRA adapter.
set -euo pipefail

BASE_MODEL="${VLLM_BASE_MODEL:-Qwen/Qwen2.5-Coder-7B-Instruct}"
ADAPTER_PATH="${VLLM_ADAPTER_PATH:-./outputs/final_adapter}"
SERVED_MODEL_NAME="${VLLM_SERVED_MODEL_NAME:-queryiq-sql}"
PORT="${VLLM_PORT:-8080}"
HOST="${VLLM_HOST:-0.0.0.0}"
MAX_MODEL_LEN="${VLLM_MAX_MODEL_LEN:-2048}"
GPU_MEMORY_UTILIZATION="${VLLM_GPU_MEMORY_UTILIZATION:-0.90}"
DTYPE="${VLLM_DTYPE:-half}"

if [[ ! -f "${ADAPTER_PATH}/adapter_config.json" || ! -f "${ADAPTER_PATH}/adapter_model.safetensors" ]]; then
    echo "LoRA adapter files were not found in: ${ADAPTER_PATH}" >&2
    echo "Set VLLM_ADAPTER_PATH to the folder containing adapter_config.json and adapter_model.safetensors." >&2
    exit 1
fi

echo "=========================================================="
echo " Starting vLLM OpenAI-Compatible Server"
echo " Base model:              ${BASE_MODEL}"
echo " Adapter:                 ${ADAPTER_PATH}"
echo " Served model name:       ${SERVED_MODEL_NAME}"
echo " Endpoint:                http://${HOST}:${PORT}/v1"
echo " Dtype:                   ${DTYPE}"
echo " Max Context Length:      ${MAX_MODEL_LEN}"
echo " GPU Memory Utilization:  ${GPU_MEMORY_UTILIZATION}"
echo "=========================================================="

exec vllm serve "${BASE_MODEL}" \
    --host "${HOST}" \
    --port "${PORT}" \
    --dtype "${DTYPE}" \
    --max-model-len "${MAX_MODEL_LEN}" \
    --gpu-memory-utilization "${GPU_MEMORY_UTILIZATION}" \
    --trust-remote-code \
    --enable-lora \
    --lora-modules "${SERVED_MODEL_NAME}=${ADAPTER_PATH}" \
    --max-lora-rank 16

