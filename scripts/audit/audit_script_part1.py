import json
import os
import psycopg
from psycopg.rows import dict_row

conn_url = "postgresql://app_readonly:app_readonly_password@localhost:5432/ask_your_db"

with open("results/bedrock_few_shot/predictions.jsonl", "r", encoding="utf-8") as f:
    preds = [json.loads(line) for line in f if line.strip()]

print(f"Total predictions: {len(preds)}")
correct_count = sum(1 for p in preds if p.get("correct"))
print(f"Marked correct: {correct_count}")

# Check for API errors / retries / throttling in the error field
api_errors = []
for p in preds:
    err = p.get("error", "")
    if err and any(term in err.lower() for term in ["throttl", "timeout", "rate limit", "503", "connection", "retry", "bedrock clienterror"]):
        api_errors.append((p["id"], err))

print(f"\nAPI throttling / timeout / retry errors: {len(api_errors)}")
for qid, err in api_errors[:5]:
    print(f"  {qid}: {err}")

# Check latency distribution
latencies = [p["latency_ms"] for p in preds if p.get("latency_ms")]
latencies.sort()
print(f"\nLatency min: {latencies[0]:.1f}ms, p50: {latencies[len(latencies)//2]:.1f}ms, p95: {latencies[int(len(latencies)*0.95)]:.1f}ms, max: {latencies[-1]:.1f}ms")

# High latency entries (> 5000 ms)
high_lat = [p for p in preds if p.get("latency_ms", 0) > 5000]
print(f"Queries with latency > 5000ms: {len(high_lat)}")
for p in high_lat[:5]:
    print(f"  {p['id']} ({p['latency_ms']:.1f}ms): {p['question'][:60]}")

