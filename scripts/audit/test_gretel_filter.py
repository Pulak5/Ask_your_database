from datasets import load_dataset
import sqlglot
from sqlglot import exp

print("Loading gretelai/synthetic_text_to_sql train split...")
ds = load_dataset('gretelai/synthetic_text_to_sql', split='train')
print(f"Total Gretel train: {len(ds)}")

target_sample = 3000
kept = []
checked = 0

for item in ds:
    checked += 1
    sql = item.get("sql", "").strip()
    q = item.get("sql_prompt", "").strip()
    schema = item.get("sql_context", "").strip()
    
    if not sql or not q:
        continue
        
    try:
        ast = sqlglot.parse_one(sql, read="postgres")
        if isinstance(ast, (exp.Select, exp.Union)):
            kept.append({
                "question": q,
                "sql": sql,
                "schema": schema,
                "source": "gretelai/synthetic_text_to_sql"
            })
            if len(kept) >= target_sample:
                break
    except Exception:
        continue

print(f"Checked: {checked}, Sampled: {len(kept)}")

