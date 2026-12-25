# QueryIQ

Natural-language to read-only PostgreSQL analytics workbench with multi-LLM failover, AST-based SQL safety, interactive Plotly charts, and QLoRA fine-tuning/evaluation tooling.

**Live Demo:** [https://ask-your-database-q9k1.onrender.com](https://ask-your-database-q9k1.onrender.com)

[![CI](https://github.com/Pulak5/Ask_your_database/actions/workflows/ci.yml/badge.svg)](https://github.com/Pulak5/Ask_your_database/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.0%2B-000000?logo=flask&logoColor=white)
![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

---

## Overview & Key Features

- **Natural-language → PostgreSQL**: Ask questions in plain English and inspect the generated SQL, tabular results, and chart in one workspace.
- **Multi-LLM Backend Abstraction**: Pluggable `LLMBackend` factory supporting:
  - **Gemini** (`gemini-4-hydrogen` primary) with automatic failover across `gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemini-3.8-flash` on `503`/high demand, `429`/quota, `404`, and timeouts (auth errors fail fast), bounded total deadline, and optional `GEMINI_THINKING_LEVEL`.
  - **OpenAI-compatible** endpoint (`vLLM`, Ollama, LM Studio) for serving the fine-tuned Qwen LoRA adapter.
  - **AWS Bedrock** (optional `boto3` import guarded cleanly).
  - **Mock backend** (`LLM_BACKEND=mock`) for offline dev, tests, and CI.
- **Defense-in-Depth SQL Guard (`src/app/sql_guard.py`)**: `sqlglot` AST parsing, single-statement `SELECT`/`UNION` enforcement, CTE validation, dangerous function blocklist, schema table allowlist, top-level `LIMIT 1000` injection/capping, 5s `statement_timeout`, and read-only DB role (`app_readonly`).
- **Modern Dark SQL Workbench UI (`src/app/templates/index.html`)**: Collapsible sidebar with 8 sample questions, schema table chips, and query history; `Ctrl/Cmd + Enter` composer; sliding **5-Shot** and **Show SQL** toggles; sortable/filterable sticky-header table with row numbers and CSV export; **Table** / **Chart** tabs rendering server-side Plotly figures; live **Connect** modal (with separate **Test Connection** and **Connect** actions) and **Schema Explorer** modal; skeleton loading; inline error banner with **Retry**.
- **Schema Caching**: In-memory 60s TTL cache (`src/app/schema.py`) keyed by connection URL.
- **QLoRA Fine-Tuning & Eval Pipeline**: End-to-end training script, Kaggle notebook, prediction generator, and execution-accuracy scorer against PostgreSQL.

---

## Architecture

![QueryIQ System Architecture](docs/images/queryiq-system-architecture.png)

A single **Flask** application (port `5000`) serves both the web UI and JSON API (`/api/*`). Each question flows through: schema introspection (cached) → prompt builder (`src/app/prompts.py`) → LLM backend (with failover) → SQL guard (`src/app/sql_guard.py`) → read-only PostgreSQL execution → chart spec + Plotly figure generation (`src/app/charts.py`).

---

## Tech Stack

| Layer | Technologies |
| --- | --- |
| **App & UI** | Flask, Gunicorn, Jinja2, Plotly.js, Prism.js |
| **Database** | PostgreSQL 16 (Pagila demo schema), `psycopg` v3, SQLAlchemy |
| **LLM Backends** | `google-genai` (Gemini 4 Hydrogen + failover), `httpx` (OpenAI-compat/vLLM), `boto3` (optional Bedrock), Mock |
| **Security & Viz** | `sqlglot` AST guard, read-only DB role, Plotly (`plotly`) |
| **ML & Eval** | PyTorch, `transformers`, `peft`, `trl`, `bitsandbytes`, `datasets`, vLLM |
| **Infra & CI** | Docker, Docker Compose, GitHub Actions (`ruff`, `pytest`, Docker build) |

---

## Quickstart

### Prerequisites
- Python **3.11+**
- **Docker** (for PostgreSQL or full Compose stack)

### 1. Clone & Configure

```bash
git clone https://github.com/Pulak5/Ask_your_database.git
cd Ask_your_database
cp .env.example .env
```

### Option A: Hybrid Local Dev (Docker Postgres + Local Flask)

```bash
# Start only PostgreSQL (pre-seeded with Pagila + app_readonly role)
docker compose up -d db

# Install dependencies in a virtual environment
python -m venv .venv
source .venv/bin/activate   # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"

# Run Flask on http://localhost:5000
python -m src.app.flask_app
```

### Option B: Full Docker Compose

`docker-compose.yml` automatically overrides `DATABASE_URL` inside the app container to target `db:5432`, so your `.env` can keep `localhost:5432` for Option A.

```bash
docker compose up -d --build
# Open http://localhost:5000
```

Stop services with `docker compose down`.

### Demo / Mock Mode (No API Key Required)

Set `LLM_BACKEND=mock` in `.env` (or pass it in the shell):

```bash
LLM_BACKEND=mock python -m src.app.flask_app
```

---

## How to Connect Your Own Database

- **Option 1 — Local PostgreSQL (Recommended for private DBs):** Run QueryIQ locally with Docker Compose (`docker compose up -d --build`) or hybrid dev (Docker Postgres on `localhost:5432` + `python -m src.app.flask_app` on `http://localhost:5000`). A cloud-hosted server cannot reach `localhost:5432` on your laptop.
- **Option 2 — Cloud PostgreSQL (Neon, Supabase, RDS, Railway):** Open the **Connect** modal in the UI, enter the public host, port, database name, and **read-only** credentials (SSL enabled). For Neon, update `data/demo_db/roles.sql` to grant `CONNECT ON DATABASE neondb TO app_readonly;` (or your actual Neon database name) instead of `ask_your_db`.
- **Option 3 — Local Postgres from the Hosted Site (TCP Tunnel):** Forward local port `5432` through a TCP tunnel (e.g., `ngrok tcp 5432`), then paste the generated tunnel host and port into the **Connect** modal using a read-only user with a strong password.

---

## 1 Free Question + Bring Your Own Gemini API Key (BYOK)

The hosted demo gives each visitor **1 free question** on the server's `GEMINI_API_KEY` (controlled by `FREE_QUESTIONS_LIMIT`, tracked via signed HTTP-only cookie + per-IP counter; transient errors never burn your free question). To keep querying after that:

1. Open [Google AI Studio](https://aistudio.google.com/apikey) and sign in with a Google account.
2. Go to **Dashboard → API Keys** and click **Create API key** (no credit card required for the free tier).
3. Copy the key and click the **API Key** pill in the QueryIQ top navbar.
4. Paste your key, optionally click **Test Key**, then click **Save & Use Key**. Your key stays in your browser and is only sent in the `X-Gemini-Api-Key` request header—QueryIQ never saves or logs it.

---

## Configuration

All runtime settings are configured via environment variables (see [.env.example](.env.example)):

| Variable | Default | Description |
| --- | --- | --- |
| `LLM_BACKEND` | `gemini` | One of `gemini`, `mock`, `openai_compat`, `bedrock` |
| `GEMINI_API_KEY` | — | Google AI Studio / Gemini API key |
| `GEMINI_MODEL_ID` | `gemini-4-hydrogen` | Primary Gemini model (`models/` prefix stripped automatically) |
| `GEMINI_FALLBACK_MODELS` | `gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemini-3.8-flash` | Comma-separated failover order (`""` disables fallbacks) |
| `GEMINI_TIMEOUT_SECONDS` | `20` | Per-request Gemini SDK timeout (seconds) |
| `GEMINI_TOTAL_TIMEOUT_SECONDS` | `45` | Overall failover deadline across candidates (seconds) |
| `GEMINI_THINKING_LEVEL` | *(unset)* | Optional `low` \| `medium` \| `high` \| `xhigh` when supported by SDK |
| `DATABASE_URL` | `postgresql://app:app_password@localhost:5432/ask_your_db` | PostgreSQL connection URL |
| `APP_READONLY_USER` | `app_readonly` | Read-only PostgreSQL role for executing generated SQL |
| `APP_READONLY_PASSWORD` | `app_readonly_password` | Read-only role password |
| `APP_PORT` | `5000` | Exposed application port |
| `QUERY_TIMEOUT_SECONDS` | `5` | Per-query `SET LOCAL statement_timeout` |
| `FREE_QUESTIONS_LIMIT` | `1` | Host-key free questions per visitor (`0` = BYOK only, `-1` = unlimited) |
| `FLASK_SECRET_KEY` | *(random at startup)* | Fixed secret for signed session cookies in production |
| `DB_CONNECT_TIMEOUT_SECONDS` | `12` | PostgreSQL connect timeout (covers Neon scale-to-zero wake-up) |
| `ALLOW_CUSTOM_DB` | `true` | Enable or disable custom DB connections via `/api/connect` |
| `OPENAI_COMPAT_BASE_URL` | `http://host.docker.internal:8080/v1` | OpenAI-compatible/vLLM endpoint |
| `OPENAI_COMPAT_MODEL` | `queryiq-sql` | Served model name |
| `AWS_REGION` / `BEDROCK_MODEL_ID` | `us-east-1` / — | Optional AWS Bedrock configuration |

---

## API Reference

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/` | Renders the QueryIQ SQL Workbench UI |
| `GET` | `/api/health` | Returns `{"status": "ok", "backend": ..., "model": ...}` (no secrets) |
| `GET` | `/api/schema` | Returns introspected `tables` and formatted `schema_text` (cached) |
| `POST` | `/api/connect` | Body: `{"conn_url": "postgresql://..."}`. Validates connection & returns `success`, `tables`, `schema_text` |
| `POST` | `/api/verify-key` | Header: `X-Gemini-Api-Key`. Validates a visitor's Gemini key without storing or logging it |
| `POST` | `/api/ask` | Body: `{"question": "...", "few_shot": false, "conn_url": null}`. Returns `sql`, `columns`, `rows`, `chart`, `plotly_fig`, `latency_ms`, `backend`, `model_used`, `fallback_used`, `free_questions_limit`, `free_questions_remaining`, `using_custom_key` |

All `/api/*` errors return structured JSON (`{"detail": "..."}` or `{"success": false, "reason": "..."}`).

---

## Fine-Tuning, Evaluation & Serving

### Training (Kaggle QLoRA)
- Notebook: [notebooks/queryiq_kaggle_lora.ipynb](notebooks/queryiq_kaggle_lora.ipynb)
- Guide: [notebooks/KAGGLE_TRAINING.md](notebooks/KAGGLE_TRAINING.md)
- Config: [src/training/configs/lora_config.yaml](src/training/configs/lora_config.yaml) (`Qwen/Qwen2.5-Coder-7B-Instruct`, 4-bit NF4, LoRA `r=16`, `alpha=32`)

```bash
python -m src.training.prepare_data --help
python -m src.training.train_lora --config src/training/configs/lora_config.yaml
```

### Evaluation (Execution Accuracy on 100 Held-Out Queries)

```bash
# Direct backend evaluation
python -m src.eval.run_eval --backend mock --run-name baseline_mock

# Score saved adapter predictions against seeded PostgreSQL
python -m src.eval.score_adapter_predictions --predictions-file outputs/fine_tuned_predictions.jsonl --run-name qwen_lora_kaggle
```

Recorded results (from checked-in artifacts):
- **MockBackend (control):** `0.0%` exec. accuracy, `100.0%` valid SQL, `0.1 ms` p95 latency.
- **Bedrock connector (zero-shot, historical artifact):** `40.0%` exec. accuracy, `88.0%` valid SQL, `3.0%` guard-blocked, `8,956.5 ms` p95 latency.
- **Bedrock connector (few-shot, historical artifact):** `13.0%` exec. accuracy, `51.0%` valid SQL, `0.0%` guard-blocked, `6,471.9 ms` p95 latency.
- **Qwen2.5-Coder-7B-Instruct (Kaggle LoRA SFT, initial 78-train/9-val run):** `57/100` (`57%`) exec. accuracy, `84%` valid SQL, `3%` guard-blocked.

Full breakdown and failure taxonomy: [docs/RESULTS.md](docs/RESULTS.md) and [docs/ADAPTER_ERROR_ANALYSIS.md](docs/ADAPTER_ERROR_ANALYSIS.md).

### Serving (vLLM OpenAI-Compatible)

```bash
bash src/serving/serve_vllm.sh
python -m src.serving.bench_serving --help
```

---

## Project Structure

```text
.
├── .env.example
├── .github/workflows/ci.yml
├── Dockerfile
├── Makefile
├── docker-compose.yml
├── pyproject.toml
├── requirements.txt
├── data/
│   ├── demo_db/          # Pagila init.sql, seed.sql, roles.sql, schema_description.txt
│   ├── eval/             # 100-query held-out benchmark (demo_eval.jsonl)
│   └── train/            # train.jsonl, val.jsonl
├── docs/
│   ├── ADAPTER_ERROR_ANALYSIS.md
│   ├── ARCHITECTURE.md
│   ├── PROGRESS.md
│   ├── RESULTS.md
│   └── images/queryiq-system-architecture.svg
├── notebooks/
│   ├── KAGGLE_TRAINING.md
│   └── queryiq_kaggle_lora.ipynb
├── scripts/
│   └── pg_local.sh       # Local PostgreSQL helper (init/start/stop/seed)
├── src/
│   ├── app/
│   │   ├── flask_app.py
│   │   ├── charts.py
│   │   ├── database.py
│   │   ├── prompts.py
│   │   ├── schema.py
│   │   ├── sql_guard.py
│   │   ├── llm/          # base, factory, gemini, openai_compat, bedrock, mock
│   │   └── templates/index.html
│   ├── eval/             # run_eval, predict_adapter, score_adapter_predictions, metrics
│   ├── serving/          # serve_vllm.sh, bench_serving.py
│   └── training/         # train_lora, prepare_data, merge_adapter, pagila_generator, configs
└── tests/                # unit & integration tests (charts, flask, gemini, mock, prompts, sql_guard, metrics)
```

---

## CI/CD Workflow (GitHub Actions → Render)

```bash
python -m ruff check src tests
python -m pytest tests -q --tb=short
```

`.github/workflows/ci.yml` runs on pushes to `main`/`develop` and pull requests to `main`:
1. **`lint-test` job:** Starts PostgreSQL 16, installs `.[dev]`, runs `ruff check src tests`, seeds the demo database, runs `pytest tests -q --tb=short`, and builds the Docker image.
2. **`deploy` job (`main` pushes only):** Calls `POST $RENDER_DEPLOY_HOOK_URL` (GitHub Actions secret) to automatically redeploy on Render after green CI. If the secret is unset (e.g., forks/PRs), the step skips cleanly.

---

## Security Notes

- Generated queries execute under the **`app_readonly`** PostgreSQL role (`SELECT` only).
- `sql_guard.py` enforces single-statement `SELECT`/`UNION`, blocks dangerous functions and DDL/DML, validates table names against the active schema, and caps top-level rows at `1000`.
- Per-query `SET LOCAL statement_timeout` bounds database execution time.
- `.env` is gitignored; never commit API keys or database passwords.

---

## Troubleshooting

- **Gemini 503 "high demand" or 429 quota:** Automatic failover moves from `GEMINI_MODEL_ID` through `GEMINI_FALLBACK_MODELS`. Check the navbar `Fallback` badge or `model_used` in `/api/ask`.
- **Gemini 404 model not found:** Verify enabled model IDs for your key with `python -c "from google import genai; print([m.name for m in genai.Client().models.list()])"`.
- **`localhost:5432` vs `db:5432`:** Use `localhost:5432` when running Flask locally (Option A). Option B (`docker compose up`) automatically overrides `DATABASE_URL` to `db:5432`.
- **Connect modal:** Use **Test Connection** to verify credentials and table count before clicking **Connect** to switch databases. Close anytime via `×`, **Cancel**, backdrop click, or `Escape`.

---

## License

MIT — see [LICENSE](LICENSE).
