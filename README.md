# QueryIQ (Natural-Language Database Assistant)

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python: 3.11](https://img.shields.io/badge/Python-3.11-green.svg)](https://www.python.org/)
[![PostgreSQL: 16](https://img.shields.io/badge/PostgreSQL-16-blue.svg)](https://www.postgresql.org/)

QueryIQ translates natural-language business questions into read-only PostgreSQL queries, then presents the results as tables and charts. The current application uses a configured database connection; user-managed connection setup is planned. It includes schema introspection, SQL safety checks, evaluation tooling, and a fine-tuning pipeline for open-weights models (`Qwen/Qwen2.5-Coder-7B-Instruct`).

---

## 1. Architecture Overview

```mermaid
flowchart TD
    User["👤 Non-Technical User"] -->|"plain English question"| UI["Flask Web App\n(Port 5000)"]
    UI -->|"POST /api/ask"| API["Flask Backend\n(Port 5000)"]
    
    subgraph Core Engine ["Flask Core Processing"]
        API -->|"build prompt"| PromptEngine["Prompt Builder\n(prompts.py)"]
        API -->|"generate SQL"| LLMDispatcher["LLMBackend Interface\n(factory.py)"]
        
        subgraph Backends ["Pluggable Backends"]
            MockB["MockBackend\n(CI / Testing)"]
            VLLMB["OpenAICompatBackend\n(vLLM Server)"]
            BedrockB["Optional BedrockBackend\n(AWS Bedrock)"]
        end
        
        LLMDispatcher --> MockB
        LLMDispatcher --> VLLMB
        LLMDispatcher --> BedrockB
        
        LLMDispatcher -->|"raw SQL"| Guard["SQL Safety Guard\n(sql_guard.py - sqlglot)"]
    end
    
    Guard -->|"AST Validation & Row Capping"| SafeSQL["Safe SELECT Query"]
    SafeSQL -->|"Execute with Timeout"| DB[("PostgreSQL\n(User DB or Demo)")]
    DB -->|"Result Set"| ChartGen["Chart Heuristic Engine\n(charts.py)"]
    ChartGen -->|"Dataframe + Plotly Spec"| UI
```

---

## 2. Quantitative Evaluation Results

Evaluation is measured on execution accuracy (result-set equivalence) against the 100-query set in `data/eval/demo_eval.jsonl` using the Pagila schema. Difficulty labels are 20 easy, 30 medium, and 50 hard; 20 edge/unanswerable cases are separately tagged within the hard group.

| Model | Prompting | Execution Accuracy (%) | Valid SQL (%) | Guard-blocked (%) | p95 Latency (ms) |
|---|---|---|---|---|---|
| **MockBackend** | zero-shot | 0.0% | 100.0% | 0.0% | 0.1 ms |
| **Bedrock connector** (historical run; model/config not recorded in result files) | zero-shot | **40.0%** | **88.0%** | **3.0%** | 8,956.5 ms |
| **Bedrock connector** (historical run; 5-shot) | few-shot | **13.0%** | **51.0%** | **0.0%** | 6,471.9 ms |
| **Qwen2.5-Coder-7B-Instruct** (Base) | zero-shot, same held-out prompts | 0.0% | 0.0% | 100.0% | 16,866.9 |
| **Qwen2.5-Coder-7B-Instruct** (Base) | few-shot (5-shot) | *Pending run* | *Pending run* | *Pending run* | *Pending run* |
| **Qwen2.5-Coder-7B-Instruct** (LoRA SFT) | zero-shot, 100 held-out questions | 57.0% | 84.0% | 3.0% | 11,478.8 |

### Analysis
*Source: `results/qwen_lora_kaggle/metrics.json` and `results/qwen_base_same_eval/metrics.json`; prediction files are in the same folders. Valid SQL means the evaluator successfully executed the query; guard-blocked means the SQL guard rejected a generated query before execution. The base and adapter runs used the same held-out prompts, but the base model emitted non-SQL responses that the guard rejected, so these results measure the complete app pipeline as configured. The adapter result is the current local checkpoint's recorded evaluation.*

---

## 3. SQL Safety & Defense in Depth

The application implements defense-in-depth security before any generated query touches the database:
1. **AST Parsing:** Parsed using `sqlglot` with PostgreSQL dialect; strictly rejects multi-statement payloads and syntax malformations.
2. **Statement Restriction:** Strictly allows `SELECT` and `UNION` queries. Blocks `INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `TRUNCATE`, `CREATE`, `GRANT`, `COPY`.
3. **Table & Column Allowlist:** Validates referenced tables against introspected database schema.
4. **Dangerous Function Blocklist:** Prohibits destructive or exfiltration functions (`pg_read_file`, `pg_sleep`, `lo_import`, `dblink`, etc.).
5. **Enforced Row Limits:** Injects `LIMIT 1000` if absent; clamps existing limits exceeding 1000.
6. **Database Sandbox:** Connects solely via `app_readonly` PostgreSQL role with explicit `REVOKE` on all mutation operations.
7. **Execution Timeout:** Enforces a strict statement timeout (5 seconds) at the session level.

---

## 4. Quick Start (Local Docker Compose)

```bash
# 1. From the project folder, configure environment
cp .env.example .env

# 2. Build and start services (PostgreSQL, Flask)
docker compose up -d --build

# 3. Access applications
# - Web UI:  http://localhost:5000
# - PostgreSQL:     localhost:5432 (app / app_password)
```

### Connect Your Own Database
You can connect your own PostgreSQL database through the UI:
1. Click the **Connect** button in the header.
2. Enter your host, port, database name, and credentials.
3. QueryIQ will introspect your schema and use it for SQL generation and safety validation.


---

## 5. Running Tests and Evaluation

### Run Test Suite
```bash
# Install local dev dependencies
pip install -e ".[dev]"

# Run unit and integration tests (35+ guard tests, metrics, prompts, backends)
pytest tests -v
```

### Run Execution Accuracy Benchmark
```bash
# Evaluate with MockBackend
python -m src.eval.run_eval --backend mock --run-name baseline_mock

# Evaluate with vLLM OpenAI-compatible endpoint
python -m src.eval.run_eval --backend openai_compat --run-name qwen_base_zeroshot

# Optional: evaluate with the Bedrock connector (requires AWS account access and may incur charges)
python -m src.eval.run_eval --backend bedrock --run-name bedrock_claude_zeroshot
```

---

## 6. Fine-Tuning & Serving (Phase 2)

### Prepare Training Data
```bash
python -m src.training.prepare_data --output-dir data/train --eval-file data/eval/demo_eval.jsonl
```

### Run LoRA Fine-Tuning (ROCm / CUDA)
```bash
python -m src.training.train_lora --config src/training/configs/lora_config.yaml
```

### Serve the Adapter with vLLM

The adapter folder is not a complete model. Keep `outputs/final_adapter` in the project and start vLLM with both the Qwen base model and that adapter. The launcher serves the adapter as `queryiq-sql` using FP16, which matches the Kaggle T4 training setup.

Install a vLLM build in a supported Linux/CUDA environment with access to the model files, then from the project root run:

```bash
bash src/serving/serve_vllm.sh
```

The server listens on port 8080. The app uses vLLM's plain text `/completions` endpoint so inference receives the same prompt format used in training and evaluation. In `.env`, set `LLM_BACKEND=openai_compat`, `OPENAI_COMPAT_BASE_URL=http://host.docker.internal:8080/v1`, and `OPENAI_COMPAT_MODEL=queryiq-sql`, then start the app services with `docker compose up -d --build`. Check `http://localhost:8080/v1/models` to confirm vLLM lists `queryiq-sql` before using the app. If the adapter is stored elsewhere, set `VLLM_ADAPTER_PATH` to its folder before launching.

---

## 7. Optional Bedrock Connector

The code includes an AWS Bedrock LLM connector for users who already have Bedrock access. It is optional; the app and database can be run locally without AWS. Configure credentials using the environment or AWS's standard local credential setup. Model access and inference may incur charges. No AWS hosting or infrastructure deployment workflow is included.

## 8. Limitations & Ethical Considerations

- **Read-Only Scope:** Designed solely for analytical read queries.
- **Dialect Specificity:** Tuned for PostgreSQL 16 syntax.
- **Base Model License:** `Qwen2.5-Coder-7B-Instruct` is licensed under Apache 2.0.
- **Dataset License:** Pagila schema is licensed under the PostgreSQL License. Spider dataset is licensed under CC BY-SA 4.0.

