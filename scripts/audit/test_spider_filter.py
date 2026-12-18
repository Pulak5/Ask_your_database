"""Filter Spider train split to queries compatible with PostgreSQL."""
from datasets import load_dataset
import sqlglot
from sqlglot import exp

ds = load_dataset('xlangai/spider', split='train')
total = len(ds)
print(f"Total Spider train queries: {total}")

kept = []
dropped = {
    "non_select": 0,
    "sqlite_internal": 0,
    "parse_error": 0,
    "transpile_error": 0,
    "empty_query": 0,
}

for item in ds:
    q = item.get("question", "").strip()
    sql = item.get("query", "").strip()
    if not sql:
        dropped["empty_query"] += 1
        continue
    
    # Check for sqlite internal tables
    if any(s in sql.lower() for s in ["sqlite_master", "sqlite_sequence", "sqlite_stat"]):
        dropped["sqlite_internal"] += 1
        continue
        
    try:
        # Parse with SQLite dialect
        ast = sqlglot.parse_one(sql, read="sqlite")
        if not isinstance(ast, (exp.Select, exp.Union)):
            dropped["non_select"] += 1
            continue
            
        # Transpile to Postgres
        pg_sqls = sqlglot.transpile(sql, read="sqlite", write="postgres")
        if not pg_sqls:
            dropped["transpile_error"] += 1
            continue
        pg_sql = pg_sqls[0]
        
        # Verify valid postgres AST
        pg_ast = sqlglot.parse_one(pg_sql, read="postgres")
        if not isinstance(pg_ast, (exp.Select, exp.Union)):
            dropped["non_select"] += 1
            continue
            
        kept.append({
            "question": q,
            "sql": pg_sql,
            "source": "spider_train",
            "db_id": item.get("db_id", "")
        })
    except Exception as e:
        dropped["parse_error"] += 1

print(f"Kept: {len(kept)}")
print(f"Dropped: {dropped}")

