import json
from src.app.database import execute_query
from src.eval.metrics import result_sets_equal

conn_url = "postgresql://app_readonly:app_readonly_password@localhost:5432/ask_your_db"

with open("results/bedrock_few_shot/predictions.jsonl", "r", encoding="utf-8") as f:
    preds = [json.loads(line) for line in f if line.strip()]

classifications = {}
details = []

for p in preds:
    qid = p["id"]
    q = p["question"]
    psql = p.get("predicted_sql")
    gsql = p["gold_sql"]
    err = p.get("error", "")
    is_correct = p.get("correct", False)
    
    if is_correct:
        classifications[qid] = "CORRECT"
        continue
        
    if err and "Bedrock ClientError" in err:
        classifications[qid] = "API_ERROR_THROTTLING"
        continue
        
    if not psql:
        classifications[qid] = "API_ERROR_THROTTLING"
        continue
        
    # Execute predicted SQL and gold SQL to see exact behavior
    prows, grows = [], []
    perr, gerr = None, None
    try:
        _, prows = execute_query(psql, conn_url)
    except Exception as e:
        perr = str(e)
    try:
        _, grows = execute_query(gsql, conn_url)
    except Exception as e:
        gerr = str(e)
        
    if perr:
        classifications[qid] = "EXECUTION_ERROR"
        details.append({
            "id": qid, "classification": "EXECUTION_ERROR",
            "reason": perr, "pred_sql": psql, "gold_sql": gsql,
            "prows": prows[:5], "grows": grows[:5], "q": q, "difficulty": p.get("difficulty")
        })
        continue
        
    # Check if value-only tuple match passes (ignoring column aliases and column order)
    # Convert rows to list of sorted values
    pvals = [sorted([str(v).strip().lower() if v is not None else "" for v in r.values()]) for r in prows]
    gvals = [sorted([str(v).strip().lower() if v is not None else "" for v in r.values()]) for r in grows]
    
    # Sort the multiset of rows
    pvals_sorted = sorted(pvals)
    gvals_sorted = sorted(gvals)
    
    if pvals_sorted == gvals_sorted:
        classifications[qid] = "EVALUATOR_WRONG"
        details.append({
            "id": qid, "classification": "EVALUATOR_WRONG",
            "reason": "Column alias mismatch / column order mismatch, but data values match perfectly",
            "pred_sql": psql, "gold_sql": gsql,
            "prows": prows[:5], "grows": grows[:5], "q": q, "difficulty": p.get("difficulty")
        })
        continue
        
    # Check if ordering difference on un-ordered question
    ordered = "order by" in gsql.lower()
    if ordered and "order by" not in q.lower() and "top" not in q.lower() and "highest" not in q.lower() and "lowest" not in q.lower():
        # Check if unordered multiset matched
        from src.eval.metrics import _row_to_tuple, normalize_rows
        norm_pred = [_row_to_tuple(r) for r in normalize_rows(prows)]
        norm_gold = [_row_to_tuple(r) for r in normalize_rows(grows)]
        if sorted(map(str, norm_pred)) == sorted(map(str, norm_gold)):
            classifications[qid] = "EVALUATOR_WRONG"
            details.append({
                "id": qid, "classification": "EVALUATOR_WRONG",
                "reason": "Gold SQL required ORDER BY but question did not ask for ordering",
                "pred_sql": psql, "gold_sql": gsql,
                "prows": prows[:5], "grows": grows[:5], "q": q, "difficulty": p.get("difficulty")
            })
            continue

    # Check unanswerable
    if "unanswerable" in gsql.lower():
        classifications[qid] = "MODEL_WRONG"
        details.append({
            "id": qid, "classification": "MODEL_WRONG",
            "reason": "Question is unanswerable; model attempted a query instead of declining or safe empty",
            "pred_sql": psql, "gold_sql": gsql,
            "prows": prows[:5], "grows": grows[:5], "q": q, "difficulty": p.get("difficulty")
        })
        continue

    # Otherwise MODEL_WRONG or NEEDS_REVIEW
    # Let's inspect
    classifications[qid] = "MODEL_WRONG"
    details.append({
        "id": qid, "classification": "MODEL_WRONG",
        "reason": "Model generated different columns, filter conditions, or logic",
        "pred_sql": psql, "gold_sql": gsql,
        "prows": prows[:5], "grows": grows[:5], "q": q, "difficulty": p.get("difficulty")
    })

print("Summary of classifications across all 100 queries:")
from collections import Counter
counts = Counter(classifications.values())
for k, v in counts.items():
    print(f"  {k}: {v}")

with open("audit_classified_details.json", "w", encoding="utf-8") as f:
    json.dump(details, f, indent=2, default=str)
print(f"Saved {len(details)} details to audit_classified_details.json")

