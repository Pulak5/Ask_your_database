<div align="center">

# QueryIQ 🔍
### Natural Language to Safe SQL Analytics Assistant

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python: 3.11](https://img.shields.io/badge/Python-3.11-green.svg)](https://www.python.org/)
[![PostgreSQL: 16](https://img.shields.io/badge/PostgreSQL-16-blue.svg)](https://www.postgresql.org/)

*QueryIQ translates plain English business questions into secure, read-only PostgreSQL queries, executes them safely, and instantly presents results with interactive data tables and Plotly visualizations.*

</div>

---

## 🏗️ System Architecture

![QueryIQ system architecture](docs/images/queryiq-architecture.png)

---

## ✨ Key Features

- **Natural Language Translation**: Ask complex analytical questions in plain English.
- **Enterprise-Grade SQL Guard**: 8 layers of defense-in-depth security (AST parsing via `sqlglot`, strict `SELECT` enforcement, table/column allowlists, dangerous function blocklisting, row clamping, and session timeouts).
- **Universal Database Connection**: Connect any PostgreSQL database directly through the UI — QueryIQ automatically introspects schemas and enforces safety rules.
- **Few-Shot Grounding**: Toggleable 5-shot in-context learning prompting to improve query accuracy on complex schema joins and aggregations.
- **Interactive Visualizations**: Automatic chart type detection (Bar, Line, Pie, Area, Table) rendered via Plotly.
- **Fine-Tuned Open-Weights Support**: Optimized for `Qwen/Qwen2.5-Coder-7B-Instruct` via QLoRA fine-tuning.

---

## 📋 Table of Contents

1. [Prerequisites](#-prerequisites)
2. [Installation & Setup](#-installation--setup)
   - [Method A: Local Docker Compose (Recommended for all OS)](#method-a-local-docker-compose-recommended-for-all-os)
   - [Method B: Manual Setup (Windows, macOS, Linux)](#method-b-manual-setup-windows-macos-linux)
3. [Running the Application](#-running-the-application)
4. [Connecting Your Own Database](#-connecting-your-own-database)
5. [Few-Shot Grounding & Prompt Design](#-few-shot-grounding--prompt-design)
6. [Running Tests & Benchmarks](#-running-tests--benchmarks)
7. [Quantitative Evaluation Results](#-quantitative-evaluation-results)
8. [License](#-license)

---

## ⚙️ Prerequisites

Before you begin, ensure you have installed:
- **Python 3.11+**
- **Docker & Docker Compose** (if using Docker method)
- **PostgreSQL 16+** (if running locally without Docker)

---

## 📦 Installation & Setup

### Clone the Repository
```bash
git clone https://github.com/Pulak5/ask_your_database.git
cd ask_your_database
```

### Configure Environment Variables
Copy the template and configure your keys/settings:
```bash
cp .env.example .env
```

---

### Method A: Local Docker Compose (Recommended)
Docker Compose spins up PostgreSQL (pre-seeded with the Pagila DVD rental dataset) and the Flask app container in one command. Works identically on **Windows (WSL2/Git Bash)**, **macOS**, and **Linux**.

```bash
# 1. Start all services in the background
docker compose up -d --build

# 2. Access the application in your browser:
#    http://localhost:5000
```

To stop the containers:
```bash
docker compose down
```

---

### Method B: Manual Setup (Windows, macOS, Linux)

If you prefer running natively without Docker:

#### 1. Set up Virtual Environment
- **macOS / Linux / Git Bash (Windows):**
  ```bash
  python3 -m venv .venv
  source .venv/bin/activate
  ```
- **Windows (Command Prompt / PowerShell):**
  ```cmd
  python -m venv .venv
  .venv\Scripts\activate
  ```

#### 2. Install Dependencies
```bash
pip install --upgrade pip
pip install -e ".[dev]"
```

#### 3. Start Local PostgreSQL Database
You can use the helper script (works on Linux/macOS/Git Bash):
```bash
bash scripts/pg_local.sh init
bash scripts/pg_local.sh start
bash scripts/pg_local.sh seed
```
*(On native Windows without bash, start PostgreSQL 16 locally, create database `ask_your_db`, and run `data/demo_db/init.sql`, `seed.sql`, and `roles.sql`)*.

---

## 🚀 Running the Application

Once dependencies and the database are running:

1. Set your backend in `.env` (default is `mock` for testing, or `openai_compat`/`gemini` for live LLM inference):
   ```env
   LLM_BACKEND=mock
   ```
2. Start the Flask server:
   ```bash
   python -m src.app.flask_app
   ```
3. Open your browser and navigate to:
   **`http://localhost:5000`**

---

## 🔌 Connecting Your Own Database

QueryIQ allows you to connect your own PostgreSQL database dynamically without modifying code:
1. Open the dashboard at `http://localhost:5000`.
2. Click the **Connect** button in the top-right navigation bar.
3. Enter your database **Host**, **Port**, **Database Name**, **Username**, and **Password**.
4. Click **Test Connection** — QueryIQ will test connectivity and automatically introspect your public schema tables and columns.
5. Click **Connect** to lock in the connection. All subsequent natural language questions will query your database with full AST guard protection.

---

## 🧠 Few-Shot Grounding & Prompt Design

QueryIQ includes an optional **5-Shot Grounding** toggle in the UI (configured via `src/app/prompts.py`). When enabled, the system prepends curated canonical examples to the prompt to instruct the LLM on join patterns, aliasing, and aggregations:

| Question Pattern | Grounded SQL Pattern |
|---|---|
| **Ordering & Limits** | `SELECT title, rental_rate FROM film ORDER BY rental_rate DESC LIMIT 5` |
| **Filtered Aggregation** | `SELECT COUNT(*) AS active_customers FROM customer WHERE active = true` |
| **Multi-Table Joins** | `SELECT c.name AS category, COUNT(fc.film_id) AS film_count FROM category c JOIN film_category fc ON c.category_id = fc.category_id GROUP BY c.name ORDER BY film_count DESC` |
| **String Concatenation & Joins** | `SELECT a.first_name || ' ' || a.last_name AS actor_name, COUNT(fa.film_id) AS film_count FROM actor a JOIN film_actor fa ON a.actor_id = fa.actor_id GROUP BY a.actor_id, a.first_name, a.last_name ORDER BY film_count DESC LIMIT 10` |
| **Simple Sums** | `SELECT SUM(amount) AS total_revenue FROM payment` |

---

## 🧪 Running Tests & Benchmarks

### Run Test Suite (Unit & AST Guard Tests)
```bash
pytest tests -v
```

### Run Execution Accuracy Benchmark (100 Held-Out Queries)
```bash
python -m src.eval.run_eval --backend mock --run-name baseline_mock
```

---

## 📊 Quantitative Evaluation Results

Evaluated on execution accuracy (result-set equivalence) against the 100-query test set (`data/eval/demo_eval.jsonl`) using the Pagila schema:

| Model | Prompting | Execution Accuracy (%) | Valid SQL (%) | Guard-Blocked (%) | p95 Latency (ms) |
|---|---|---|---|---|---|
| **MockBackend** (Control) | zero-shot | 0.0% | 100.0% | 0.0% | 0.1 ms |
| **Bedrock Claude 3.5 Sonnet** | zero-shot | **40.0%** | **88.0%** | **3.0%** | 8,956.5 ms |
| **Qwen2.5-Coder-7B-Instruct** (Base) | zero-shot | 0.0% | 0.0% | 100.0% | 16,866.9 ms |
| **Qwen2.5-Coder-7B-Instruct** (LoRA SFT) | zero-shot | **57.0%** | **84.0%** | **3.0%** | 11,478.8 ms |

---

## 🛡️ SQL Safety & Defense in Depth

Before any generated query touches your database, QueryIQ enforces:
1. **AST Parsing (`sqlglot`)**: Rejects multi-statement payloads and syntax malformations.
2. **Statement Restriction**: Strictly permits `SELECT` and `UNION`. Blocks `INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `TRUNCATE`, `CREATE`, `GRANT`.
3. **Table & Column Allowlist**: Validates referenced tables against the live introspected schema.
4. **Dangerous Function Blocklist**: Prohibits exfiltration or system functions (`pg_read_file`, `pg_sleep`, `dblink`, etc.).
5. **Enforced Row Limits**: Automatically injects or caps `LIMIT 1000`.
6. **Execution Timeout**: Enforces a strict 5-second statement timeout at the database session level.

---

## 📄 License

Distributed under the **MIT License**. See `LICENSE` for more information.
