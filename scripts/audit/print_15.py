import json

samples = json.load(open('fifteen_audited_samples.json'))
for i, s in enumerate(samples):
    print(f"#{i+1} [{s['classification']}] ID: {s['id']} (Difficulty: {s['difficulty']})")
    print(f"Question: {s['q']}")
    print(f"Predicted SQL: {s['pred_sql']}")
    print(f"Gold SQL:      {s['gold_sql']}")
    print(f"Predicted Rows (up to 5): {s['prows']}")
    print(f"Gold Rows (up to 5):      {s['grows']}")
    print(f"Reason/Error: {s['reason']}")
    print("=" * 60)

