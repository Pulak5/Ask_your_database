import json
import psycopg
from psycopg.rows import dict_row
from src.app.database import execute_query

conn_url = "postgresql://app_readonly:app_readonly_password@localhost:5432/ask_your_db"

with open("results/bedrock_few_shot/predictions.jsonl", "r", encoding="utf-8") as f:
    preds = [json.loads(line) for line in f if line.strip()]

mismatches = [p for p in preds if not p.get("correct") and p.get("predicted_sql")]

print(f"Total with predicted_sql but incorrect: {len(mismatches)}")

audit_samples = []

for p in mismatches:
    pred_sql = p["predicted_sql"]
    gold_sql = p["gold_sql"]
    pred_cols, pred_rows = [], []
    gold_cols, gold_rows = [], []
    pred_err, gold_err = None, None
    try:
        pred_cols, pred_rows = execute_query(pred_sql, conn_url)
    except Exception as e:
        pred_err = str(e)
    try:
        gold_cols, gold_rows = execute_query(gold_sql, conn_url)
    except Exception as e:
        gold_err = str(e)
    
    audit_samples.append({
        "id": p["id"],
        "difficulty": p.get("difficulty"),
        "question": p["question"],
        "predicted_sql": pred_sql,
        "gold_sql": gold_sql,
        "pred_cols": pred_cols,
        "pred_rows_sample": pred_rows[:5],
        "gold_cols": gold_cols,
        "gold_rows_sample": gold_rows[:5],
        "pred_err": pred_err,
        "gold_err": gold_err,
        "tags": p.get("tags", []),
        "latency_ms": p.get("latency_ms")
    })

with open("audit_mismatches.json", "w", encoding="utf-8") as f:
    json.dump(audit_samples, f, indent=2, default=str)

print(f"Saved {len(audit_samples)} audited samples to audit_mismatches.json")

