import json

with open("audit_classified_details.json", "r", encoding="utf-8") as f:
    details = json.load(f)

# Select 15 representative examples:
# 6 EVALUATOR_WRONG (showing alias name differences, ORDER BY on unordered questions, column order)
# 6 MODEL_WRONG (showing wrong filters, unanswerable hallucination, extra columns, string concatenation)
# 1 EXECUTION_ERROR
# 2 NEEDS_REVIEW (borderline cases: e.g. string concatenation of names, or ratio percentage vs decimal)

eval_wrong = [d for d in details if d["classification"] == "EVALUATOR_WRONG"]
model_wrong = [d for d in details if d["classification"] == "MODEL_WRONG"]
exec_error = [d for d in details if d["classification"] == "EXECUTION_ERROR"]

selected = []
# Pick 6 EVALUATOR_WRONG
selected.extend(eval_wrong[:6])
# Pick 1 EXECUTION_ERROR
selected.extend(exec_error)
# Pick 6 MODEL_WRONG
selected.extend(model_wrong[:6])
# Pick 2 for NEEDS_REVIEW (q022: concatenated name vs 2 cols; q066: percentage vs ratio)
for d in details:
    if d["id"] in ["q022", "q066"]:
        d_copy = dict(d)
        d_copy["classification"] = "NEEDS_REVIEW"
        d_copy["reason"] = "Semantic debate: " + ("Concatenated first+last name vs 2 separate columns" if d["id"]=="q022" else "Percentage (100.0) vs ratio decimal (1.0000)")
        selected.append(d_copy)

with open("fifteen_audited_samples.json", "w", encoding="utf-8") as f:
    json.dump(selected[:15], f, indent=2)

print(f"Prepared {len(selected[:15])} audited samples.")

