import json
from src.app.database import execute_query
from src.eval.metrics import result_sets_equal

conn_url = "postgresql://app_readonly:app_readonly_password@localhost:5432/ask_your_db"

with open("results/bedrock_few_shot/predictions.jsonl", "r", encoding="utf-8") as f:
    preds = [json.loads(line) for line in f if line.strip()]

incorrect_preds = [p for p in preds if not p.get("correct")]

print(f"Total incorrect: {len(incorrect_preds)}")

# Analyze all incorrect predictions
categories = {
    "API_ERROR": [],
    "EXECUTION_ERROR": [],
    "BLOCKED_GUARD": [],
    "RESULT_MISMATCH": []
}

for p in incorrect_preds:
    err = p.get("error", "")
    pred_sql = p.get("predicted_sql")
    if err and "Bedrock ClientError" in err:
        categories["API_ERROR"].append(p)
    elif p.get("blocked"):
        categories["BLOCKED_GUARD"].append(p)
    elif err and not pred_sql:
        categories["API_ERROR"].append(p)
    elif err:
        categories["EXECUTION_ERROR"].append(p)
    else:
        categories["RESULT_MISMATCH"].append(p)

print(f"API_ERROR: {len(categories['API_ERROR'])}")
print(f"BLOCKED_GUARD: {len(categories['BLOCKED_GUARD'])}")
print(f"EXECUTION_ERROR: {len(categories['EXECUTION_ERROR'])}")
print(f"RESULT_MISMATCH: {len(categories['RESULT_MISMATCH'])}")

