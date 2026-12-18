import json

with open("audit_mismatches.json", "r", encoding="utf-8") as f:
    samples = json.load(f)

for i, s in enumerate(samples[:15]):
    print(f"=== [{i+1}] ID: {s['id']} | Difficulty: {s['difficulty']} ===")
    print(f"Question: {s['question']}")
    print(f"Predicted SQL: {s['predicted_sql']}")
    print(f"Gold SQL:      {s['gold_sql']}")
    if s['pred_err']:
        print(f"Pred Error: {s['pred_err']}")
    else:
        print(f"Pred Cols: {s['pred_cols']}")
        print(f"Pred Rows (up to 5): {s['pred_rows_sample']}")
    print(f"Gold Cols: {s['gold_cols']}")
    print(f"Gold Rows (up to 5): {s['gold_rows_sample']}")
    print()

