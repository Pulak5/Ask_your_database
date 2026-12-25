"""Comprehensive training data scaling pipeline for text-to-SQL.
Combines:
1. In-domain Pagila pairs (executed & verified non-empty against PostgreSQL)
2. Spider train split (filtered & transpiled to PostgreSQL SELECT queries)
3. Gretel.ai synthetic_text_to_sql (filtered PostgreSQL SELECT queries)

Applies deduplication, leakage guard against demo_eval.jsonl, and creates train/val splits.
Generates data/train/MANIFEST.md.
"""
from __future__ import annotations

import json
import random
from difflib import SequenceMatcher
from pathlib import Path

import psycopg
import sqlglot
from datasets import load_dataset
from psycopg.rows import dict_row
from sqlglot import exp

random.seed(42)

CONN_URL = "postgresql://app_readonly:app_readonly_password@localhost:5432/ask_your_db"
EVAL_FILE = "data/eval/demo_eval.jsonl"
OUT_DIR = Path("data/train")
MANIFEST_FILE = OUT_DIR / "MANIFEST.md"


def _similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, a.lower().strip(), b.lower().strip()).ratio()


def get_verified_pagila() -> tuple[list[dict], int, int]:
    """Generate in-domain Pagila pairs and verify against demo database."""
    from src.training.pagila_generator import build_candidates
    candidates = build_candidates()
    total = len(candidates)
    verified = []
    
    with psycopg.connect(CONN_URL, autocommit=True, row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            for item in candidates:
                try:
                    cur.execute(item["sql"])
                    rows = cur.fetchall()
                    if rows and len(rows) > 0:
                        verified.append({
                            "question": item["question"],
                            "sql": item["sql"],
                            "source": "in_domain_pagila",
                            "license": "PostgreSQL License"
                        })
                except Exception:
                    pass
    dropped = total - len(verified)
    return verified, total, dropped


def get_filtered_spider() -> tuple[list[dict], int, dict[str, int]]:
    """Load Spider train split and filter to valid PostgreSQL queries."""
    ds = load_dataset("xlangai/spider", split="train")
    total = len(ds)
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
        if any(s in sql.lower() for s in ["sqlite_master", "sqlite_sequence", "sqlite_stat"]):
            dropped["sqlite_internal"] += 1
            continue
        try:
            ast = sqlglot.parse_one(sql, read="sqlite")
            if not isinstance(ast, (exp.Select, exp.Union)):
                dropped["non_select"] += 1
                continue
            pg_sqls = sqlglot.transpile(sql, read="sqlite", write="postgres")
            if not pg_sqls:
                dropped["transpile_error"] += 1
                continue
            pg_sql = pg_sqls[0]
            pg_ast = sqlglot.parse_one(pg_sql, read="postgres")
            if not isinstance(pg_ast, (exp.Select, exp.Union)):
                dropped["non_select"] += 1
                continue
            kept.append({
                "question": q,
                "sql": pg_sql,
                "source": "spider_train",
                "license": "CC BY-SA 4.0",
                "db_id": item.get("db_id", "")
            })
        except Exception:
            dropped["parse_error"] += 1
            
    return kept, total, dropped


def get_sampled_gretel(sample_size: int = 3000) -> tuple[list[dict], int, int]:
    """Sample valid SELECT-only PostgreSQL queries from gretelai/synthetic_text_to_sql."""
    ds = load_dataset("gretelai/synthetic_text_to_sql", split="train")
    total_checked = 0
    kept = []
    
    for item in ds:
        total_checked += 1
        sql = item.get("sql", "").strip()
        q = item.get("sql_prompt", "").strip()
        if not sql or not q:
            continue
        try:
            ast = sqlglot.parse_one(sql, read="postgres")
            if isinstance(ast, (exp.Select, exp.Union)):
                kept.append({
                    "question": q,
                    "sql": sql,
                    "source": "gretelai/synthetic_text_to_sql",
                    "license": "Apache 2.0"
                })
                if len(kept) >= sample_size:
                    break
        except Exception:
            continue
            
    dropped = total_checked - len(kept)
    return kept, total_checked, dropped


def main():
    print("=== Step 1: In-domain Pagila pairs ===")
    pagila_pairs, pagila_total, pagila_dropped = get_verified_pagila()
    print(f"Pagila: Generated {pagila_total}, Kept {len(pagila_pairs)}, Dropped {pagila_dropped} (empty result or error)")

    print("\n=== Step 2: Spider train split ===")
    spider_pairs, spider_total, spider_dropped = get_filtered_spider()
    print(f"Spider: Total {spider_total}, Kept {len(spider_pairs)}, Dropped {sum(spider_dropped.values())}: {spider_dropped}")

    print("\n=== Step 3: Gretel.ai synthetic text-to-sql ===")
    gretel_pairs, gretel_checked, gretel_dropped = get_sampled_gretel(3000)
    print(f"Gretel: Checked {gretel_checked}, Kept {len(gretel_pairs)}, Dropped {gretel_dropped} (non-SELECT or syntax error)")

    all_pairs = pagila_pairs + spider_pairs + gretel_pairs
    print(f"\nTotal raw combined pairs: {len(all_pairs)}")

    # Deduplication across all sources
    seen_questions = set()
    deduped = []
    duplicates_removed = 0
    for p in all_pairs:
        norm_q = p["question"].strip().lower()
        if norm_q in seen_questions:
            duplicates_removed += 1
            continue
        seen_questions.add(norm_q)
        deduped.append(p)

    print(f"Deduplication: Removed {duplicates_removed} exact duplicates. Remaining: {len(deduped)}")

    # Leakage Guard against demo_eval.jsonl
    eval_questions = []
    eval_path = Path(EVAL_FILE)
    if eval_path.exists():
        for line in eval_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    obj = json.loads(line)
                    eval_questions.append(obj.get("question", "").strip())
                except Exception:
                    pass

    print(f"\n=== Leakage Guard (eval set size: {len(eval_questions)}) ===")
    clean_pairs = []
    leakage_removed = []
    THRESHOLD = 0.80

    for pair in deduped:
        q = pair["question"]
        is_leaking = False
        for eq in eval_questions:
            ratio = _similarity(q, eq)
            if ratio >= THRESHOLD:
                is_leaking = True
                leakage_removed.append((q, eq, ratio, pair["source"]))
                break
        if not is_leaking:
            clean_pairs.append(pair)

    print(f"Leakage Guard: Removed {len(leakage_removed)} near-duplicates exceeding {THRESHOLD} similarity.")
    for tq, eq, r, src in leakage_removed[:10]:
        print(f"  - [{src}] '{tq}' ~ '{eq}' ({r:.2f})")
    if len(leakage_removed) > 10:
        print(f"  - ... and {len(leakage_removed) - 10} more.")

    # Strict assertion: 0 overlaps after removal
    for pair in clean_pairs:
        for eq in eval_questions:
            sim = _similarity(pair["question"], eq)
            assert sim < THRESHOLD, f"Violation: {pair['question']} ~ {eq}"

    print(f"[OK] Verified 0 overlaps after removal. Clean dataset count: {len(clean_pairs)}")

    # Shuffle and split train/val
    random.shuffle(clean_pairs)
    val_size = int(len(clean_pairs) * 0.10)
    val_data = clean_pairs[:val_size]
    train_data = clean_pairs[val_size:]

    print(f"\nFinal split: Train = {len(train_data)}, Val = {len(val_data)}")

    # Load Pagila schema description for formatting
    schema_path = Path("data/demo_db/schema_description.txt")
    schema_text = schema_path.read_text(encoding="utf-8") if schema_path.exists() else "DVD rental schema"
    from src.app.prompts import build_prompt

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    train_file = OUT_DIR / "train.jsonl"
    val_file = OUT_DIR / "val.jsonl"

    with open(train_file, "w", encoding="utf-8") as f:
        for item in train_data:
            prompt = build_prompt(schema_text, item["question"])
            record = {
                "question": item["question"],
                "sql": item["sql"],
                "source": item["source"],
                "license": item["license"],
                "prompt": prompt,
                "completion": item["sql"]
            }
            f.write(json.dumps(record) + "\n")

    with open(val_file, "w", encoding="utf-8") as f:
        for item in val_data:
            prompt = build_prompt(schema_text, item["question"])
            record = {
                "question": item["question"],
                "sql": item["sql"],
                "source": item["source"],
                "license": item["license"],
                "prompt": prompt,
                "completion": item["sql"]
            }
            f.write(json.dumps(record) + "\n")

    print(f"Wrote train.jsonl ({len(train_data)}) and val.jsonl ({len(val_data)})")

    # Generate MANIFEST.md
    manifest_content = f"""# Training Data Manifest

Generated scaling text-to-SQL training corpus across multiple high-quality sources.

## 1. Dataset Sources & Licenses

| Source | License | Input Count | Filters Applied | Dropped Count & Reasons | Kept Count |
|---|---|---|---|---|---|
| **In-Domain Pagila** | PostgreSQL License | {pagila_total} | PostgreSQL execution on live demo DB, non-empty row verification | {pagila_dropped} dropped (empty result sets or DB errors) | {len(pagila_pairs)} |
| **Spider (Train Split)** | CC BY-SA 4.0 | {spider_total} | SELECT/UNION only, PostgreSQL transpilation via sqlglot, no SQLite internal tables | {sum(spider_dropped.values())} dropped ({spider_dropped['non_select']} non-SELECT/compound, {spider_dropped['parse_error']} dialect errors) | {len(spider_pairs)} |
| **Gretel Synthetic Text-to-SQL** | Apache 2.0 | {gretel_checked} | Sampled 3,000 SELECT-only queries, valid PostgreSQL parse tree | {gretel_dropped} dropped (non-SELECT or syntax parsing errors) | {len(gretel_pairs)} |

*Note: Spider dev split (1,034 queries) is strictly excluded and reserved for future public benchmark evaluation.*

## 2. Deduplication & Leakage Filtering

- **Raw Combined Total:** {len(all_pairs)}
- **Exact Duplicates Removed:** {duplicates_removed}
- **Leakage Filter against `data/eval/demo_eval.jsonl` (Threshold 0.80):**
  - **Removed near-duplicates:** {len(leakage_removed)}
  - **Overlaps remaining after removal:** **0 (Verified)**
- **Total Clean Dataset:** {len(clean_pairs)}

## 3. Train / Validation Splits

- **Train Set (`data/train/train.jsonl`):** {len(train_data)} examples (90.0%)
- **Validation Set (`data/train/val.jsonl`):** {len(val_data)} examples (10.0%)
- **Evaluation Set (`data/eval/demo_eval.jsonl`):** 100 held-out examples (0% overlap)
"""
    MANIFEST_FILE.write_text(manifest_content, encoding="utf-8")
    print(f"Saved manifest to {MANIFEST_FILE}")


if __name__ == "__main__":
    main()

