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
- **AWS Bedrock (`us.anthropic.claude-sonnet-4-6` via Bedrock Converse API):**
  - **Zero-Shot (`bedrock_zero_shot`):** 9.0% execution accuracy, 47.0% valid SQL rate, 0.0% unsafe, 428.5 ms median latency, 6,564.6 ms p95 latency.
  - **Few-Shot (`bedrock_few_shot`, 5-shot):** 13.0% execution accuracy, 51.0% valid SQL rate, 0.0% unsafe, 929.4 ms median latency, 6,471.9 ms p95 latency. Easy query accuracy jumped from 5.0% to 35.0%.
  - **Fixes Applied:** Updated `src/app/llm/bedrock_backend.py` to support the **Converse API** with fallback to legacy `invoke_model`. Updated `BEDROCK_MODEL_ID` to use the cross-region inference profile `us.anthropic.claude-sonnet-4-6`. Added `load_dotenv()` to `run_eval.py` to seamlessly load `.env` credentials.

---

### 2026-11-13 — Full Implementation & Verification

#### Acceptance Criteria Status
- [x] **Demo Database:** Realistic Pagila subset schema with `init.sql`, `seed.sql`, and `roles.sql` (`app_readonly` user).
- [x] **Schema Description:** Detailed column descriptions and join hints in `data/demo_db/schema_description.txt`.
- [x] **Evaluation Set:** 100 question/gold-SQL pairs in `data/eval/demo_eval.jsonl` categorized across Easy (20), Medium (30), Hard (30), and Edge (20).
- [x] **SQL Safety Guard:** `src/app/sql_guard.py` with 8 layers of defense (sqlglot parsing, SELECT-only, table allowlist, function blocklist, LIMIT injection/capping).
- [x] **Adversarial Tests:** 39 test cases in `tests/test_sql_guard.py` covering injections, syntax attacks, and edge cases.
- [x] **LLM Backends:** Pluggable `LLMBackend` interface with `MockBackend`, `OpenAICompatBackend`, and `BedrockBackend` via `get_backend()`.
- [x] **FastAPI Application:** Endpoints `GET /health`, `GET /schema`, and `POST /ask` with error handling and statement timeout enforcement.
- [x] **Streamlit UI:** Responsive web app in `src/ui/streamlit_app.py` with example questions, SQL viewer, data table, and Plotly visualization.
- [x] **Evaluator:** Execution-accuracy benchmark in `src/eval/run_eval.py` and `metrics.py` reporting overall and difficulty breakdowns.
- [x] **Training Pipeline:** Data prep with leakage guard in `src/training/prepare_data.py`, LoRA trainer in `train_lora.py`, and adapter merge in `merge_adapter.py`.
- [x] **Serving & Benchmarking:** `src/serving/serve_vllm.sh` and async benchmarking tool `bench_serving.py`.
- [x] **Infrastructure:** Terraform AWS deployment for RDS and EC2 in `infra/terraform/`.
- [x] **CI & Containers:** GitHub Actions workflow in `.github/workflows/ci.yml`, `Dockerfile`, and `docker-compose.yml`.
- [x] **Documentation:** `README.md`, `docs/ARCHITECTURE.md`, `docs/RESULTS.md`, `data/README.md`.

---

## Phase 2 — Fine-Tuning & Serving (Ready for GPU Execution)

- [x] LoRA SFT training script (`src/training/train_lora.py`) using `trl`, `peft`, and completion-only loss.
- [x] Leakage guard script ensuring zero test-set overlap.
- [x] vLLM OpenAI-compatible server script (`src/serving/serve_vllm.sh`).
- [x] High-concurrency async benchmark suite (`src/serving/bench_serving.py`).
- [ ] Execution on physical ROCm/CUDA GPU cluster (Pending hardware access).
