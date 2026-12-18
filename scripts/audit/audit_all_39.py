import json

with open("audit_mismatches.json", "r", encoding="utf-8") as f:
    samples = json.load(f)

# Let's inspect each of the 39 samples
for i, s in enumerate(samples):
    qid = s['id']
    q = s['question']
    psql = s['predicted_sql']
    gsql = s['gold_sql']
    pcols = s['pred_cols']
    gcols = s['gold_cols']
    prows = s['pred_rows_sample']
    grows = s['gold_rows_sample']
    perr = s['pred_err']
    gerr = s['gold_err']

    print(f"[{i+1:02d}] {qid} ({s['difficulty']}): {q}")
    print(f"     Pred SQL: {psql}")
    print(f"     Gold SQL: {gsql}")
    if perr:
        print(f"     PRED ERROR: {perr}")
    else:
        print(f"     Pred cols: {pcols} | Gold cols: {gcols}")
        print(f"     Pred sample: {prows[:2]}")
        print(f"     Gold sample: {grows[:2]}")
    print("-" * 60)

