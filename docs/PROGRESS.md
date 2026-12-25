# Progress Log — Ask Your Database

## Phase 1 — Application, Database, Evaluator, Baselines

### 2026-11-14 — Seed Data Verification & Baseline Execution

#### Seed Data Integrity
- **Found and fixed:** 9 of 100 gold-SQL queries returned empty results because the seed data did not contain the rows they referenced (e.g. "Penelope Guiness", "Alien Center", films never rented, customers who rented but never paid).
- **Fixes applied to `data/demo_db/seed.sql`:**
  - Renamed film 10 to "Alien Center" (matching rate/length for q063).
  - Added actors 31-35 (Penelope Guiness + 4 actors with no film credits for q056).
  - Added films 51-55 stocked only at store 1 (for q059 "available in store 1 but not store 2").
  - Added 10 extra copies at store 1 for films 1-5 (for q067 ">2 copies").
  - Added customers 31-33 with rentals but no payments (for q052).
  - Added 13 unpaid rentals (for q051 "never been rented").
- **Result:** 93/100 gold queries now return non-empty results; the 7 `empty_result` edge cases correctly return empty.

#### Local PostgreSQL (no Docker on this machine)
- Installed PostgreSQL 17.10 via Conda into `./.venv`.
- Created `scripts/pg_local.sh` — init/start/stop/seed helper for the local instance on port 5432.
- Database seeded and verified: 55 films, 35 actors, 33 customers, 216 rentals, 180 payments.

#### Baseline Execution
- **MockBackend:** 0.0% execution accuracy (canned SQL), 100% valid SQL rate. Expected — serves as a control.
- **Historical Bedrock connector evaluation:** The current checked-in prediction artifacts report 40/100 execution-correct and 88/100 executable SQL for zero-shot, with 3/100 blocked by the guard; few-shot reports 13/100 correct and 51/100 executable, with none blocked. Median/p95 latency are 4,926.8/8,956.5 ms (zero-shot) and 929.4/6,471.9 ms (few-shot). The saved run artifacts do not identify the model ID or prompt revision. Earlier numbers in this log (9%/47% zero-shot) conflict with the artifacts and are superseded pending provenance review.

---

### 2026-11-13 — Full Implementation & Verification

#### Acceptance Criteria Status
- [x] **Demo Database:** Realistic Pagila subset schema with `init.sql`, `seed.sql`, and `roles.sql` (`app_readonly` user).
- [x] **Schema Description:** Detailed column descriptions and join hints in `data/demo_db/schema_description.txt`.
- [x] **Evaluation Set:** 100 question/gold-SQL pairs in `data/eval/demo_eval.jsonl` categorized across Easy (20), Medium (30), Hard (30), and Edge (20).
- [x] **SQL Safety Guard:** `src/app/sql_guard.py` with 8 layers of defense (sqlglot parsing, SELECT-only, table allowlist, function blocklist, LIMIT injection/capping).
- [x] **Adversarial Tests:** 39 test cases in `tests/test_sql_guard.py` covering injections, syntax attacks, and edge cases.
- [x] **LLM Backends:** Pluggable `LLMBackend` interface with `MockBackend`, `OpenAICompatBackend`, and `BedrockBackend` via `get_backend()`.
- [x] **Flask Application:** Endpoints `/` (UI), `/api/health`, `/api/schema`, `/api/connect`, `/api/ask` with error handling and statement timeout enforcement.
- [x] **User Database Connection:** `/api/connect` endpoint allows connecting to arbitrary PostgreSQL databases; SQL guard validates against user-supplied schema.
- [x] **Web UI:** Consolidated on Flask (`src/app/flask_app.py` + `src/app/templates/index.html`); legacy Streamlit UI and duplicate FastAPI server removed.
- [x] **Evaluator:** Execution-accuracy benchmark in `src/eval/run_eval.py` and `metrics.py` reporting overall and difficulty breakdowns.
- [x] **Training Pipeline:** Data prep with leakage guard in `src/training/prepare_data.py`, LoRA trainer in `train_lora.py`, and adapter merge in `merge_adapter.py`.
- [x] **Serving & Benchmarking:** `src/serving/serve_vllm.sh` and async benchmarking tool `bench_serving.py`.
- [x] **CI & Containers:** GitHub Actions workflow in `.github/workflows/ci.yml`, `Dockerfile`, and `docker-compose.yml`.
- [x] **Documentation:** `README.md`, `docs/ARCHITECTURE.md`, `docs/RESULTS.md`, `data/README.md`.

---

## Phase 2 — Fine-Tuning & Serving (Ready for GPU Execution)

- [x] LoRA SFT training script (`src/training/train_lora.py`) using `trl`, `peft`, and completion-only loss.
- [x] Leakage guard script ensuring zero test-set overlap.
- [x] vLLM OpenAI-compatible server script (`src/serving/serve_vllm.sh`).
- [x] High-concurrency async benchmark suite (`src/serving/bench_serving.py`).
- [x] Kaggle LoRA training completed (30 optimizer steps on T4, 57% execution accuracy on held-out set).
- [ ] Deployment hosting to a free tier (Fly.io / Railway / Render) - AWS not in scope due to available credits.

---

## Phase 3 — Deployment Readiness

- [ ] Deploy to a free hosting provider.
- [ ] Test cold starts and model availability at scale.
- [ ] Document the deployment procedure for users.
