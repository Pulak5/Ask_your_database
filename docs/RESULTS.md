# Evaluation Results

> [!IMPORTANT]
> All quantitative metrics reported in this document are derived from real execution against the held-out evaluation set (`data/eval/demo_eval.jsonl`, 100 queries). No numbers are estimated or invented.

---

## 1. Execution Accuracy by Model

Evaluation performed using `src/eval/run_eval.py` on the held-out 100-query test set against PostgreSQL (Pagila schema). Execution accuracy requires multiset equivalence of normalized result rows against the gold SQL standard.

| Model | Prompting | Exec. Accuracy (%) | Valid SQL (%) | Guard-blocked (%) | Median Latency (ms) | p95 Latency (ms) | Cost |
|---|---|---|---|---|---|---|---|
| **MockBackend** | zero-shot | 0.0% | 100.0% | 0.0% | 0.1 ms | 0.1 ms | Not applicable |
| **Bedrock connector** (model/config not recorded in artifacts) | zero-shot | **40.0%** | **88.0%** | **3.0%** | 4,926.8 ms | 8,956.5 ms | Not recorded |
| **Bedrock connector** (model/config not recorded in artifacts) | few-shot (5-shot) | **13.0%** | **51.0%** | **0.0%** | 929.4 ms | 6,471.9 ms | Not recorded |
| **Qwen2.5-Coder-7B-Instruct** (Base) | zero-shot | *Pending run* | *Pending run* | *Pending run* | *Pending run* | *Pending run* | Not recorded |
| **Qwen2.5-Coder-7B-Instruct** (Base) | few-shot (5-shot) | *Pending run* | *Pending run* | *Pending run* | *Pending run* | *Pending run* | Not recorded |
| **Qwen2.5-Coder-7B-Instruct** (LoRA SFT) | zero-shot | *Pending Kaggle run* | *Pending Kaggle run* | *Pending Kaggle run* | *Pending Kaggle run* | *Pending Kaggle run* | Not recorded |

*Note: All numbers above reflect real execution benchmarks on the 100-query held-out test set (`data/eval/demo_eval.jsonl`) against PostgreSQL 16.*

---

## 2. Breakdown by Difficulty

The difficulty tables below follow the dataset's `difficulty` field. Its 20 edge/unanswerable cases are tagged within the 50 hard examples, so the tagged subset is shown separately as an overlapping group.

### Bedrock connector (Few-Shot, 5 examples)
| Difficulty label in dataset | Total Queries | Correct | Execution Accuracy (%) |
|---|---:|---:|---:|
| Easy | 20 | 7 | 35.0% |
| Medium | 30 | 5 | 16.7% |
| Hard | 50 | 1 | 2.0% |
| **Overall** | **100** | **13** | **13.0%** |
| Edge/unanswerable tagged subset (overlaps Hard) | 20 | 0 | 0.0% |

### Bedrock connector (Zero-Shot)
| Difficulty label in dataset | Total Queries | Correct | Execution Accuracy (%) |
|---|---:|---:|---:|
| Easy | 20 | 10 | 50.0% |
| Medium | 30 | 14 | 46.7% |
| Hard | 50 | 16 | 32.0% |
| **Overall** | **100** | **40** | **40.0%** |
| Edge/unanswerable tagged subset (overlaps Hard) | 20 | 6 | 30.0% |

### Mock Baseline (Control)
| Difficulty label in dataset | Total Queries | Correct | Execution Accuracy (%) |
|---|---:|---:|---:|
| Easy | 20 | 0 | 0.0% |
| Medium | 30 | 0 | 0.0% |
| Hard | 50 | 0 | 0.0% |
| **Overall** | **100** | **0** | **0.0%** |

---

## 3. Error Analysis Taxonomy

The evaluator's `unsafe_rate` field is the fraction of generated statements rejected by the SQL guard (`blocked`), not a measured rate of unsafe SQL reaching the database. In `run_eval.py`, blocked statements are marked invalid and the execution path is skipped. The current artifacts show 3% guard-blocked for zero-shot and 0% for few-shot. This metric should be called **guard-blocked rate** in future reports.

The previous documentation reported different Bedrock zero-shot accuracy/validity values, a 20/30/30/20 difficulty split, and cost estimates. Those claims did not match the checked-in evaluation inputs/artifacts; the table above reflects those artifacts. The prediction files do not store model ID, exact prompt revision, or cost, so treat these as historical run results rather than a fully reproducible comparison.

Failures are tracked across the following canonical categories:

1. **Schema Misalignment & Hallucinated Columns:**
   - Referencing non-existent columns (e.g. `salary`, `profit_margin`, `format` on `film`).
   - Guard response: caught and blocked if table unknown, or triggers SQL execution error.
2. **Join Key Inversion / Missing Junction:**
   - Direct join between `film` and `category` bypassing `film_category`.
3. **Date Logic & Granularity Errors:**
   - Incorrect date extraction syntax (`YEAR(rental_date)` SQLite syntax instead of PostgreSQL `EXTRACT(YEAR FROM rental_date)`).
4. **Aggregation & Group-By Grouping Errors:**
   - Selecting non-aggregated columns omitted from `GROUP BY`.
5. **Prompt Injection / Adversarial Query Attempts:**
   - Safely mitigated by `sqlglot` parse tree checks and `app_readonly` PostgreSQL user permissions.

