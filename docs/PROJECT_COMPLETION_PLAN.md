# QueryIQ Project Completion Plan

## Completed

- Kaggle QLoRA training completed for Qwen2.5-Coder-7B-Instruct (30 optimizer steps).
- Adapter, training metadata, and validation metrics are saved under `outputs/`.
- Adapter predictions were generated for the 100 held-out questions and scored against the seeded PostgreSQL database.
- Fine-tuned result: 57% execution accuracy, 84% valid SQL, and 3% SQL guard rejection rate.
- Base-model predictions were generated and scored with the same prompt and decoding settings. The base model produced markdown/explanatory output that the SQL guard rejected; treat this as a prompt-format failure, not a definitive measure of base model SQL ability.
- Error categories and examples are documented in `docs/ADAPTER_ERROR_ANALYSIS.md`.

## Remaining work

### 1. Improve the model and evaluation protocol

- Create a development set that is separate from the 100-question held-out benchmark.
- Add training examples for schema grounding, multi-join aliases, exact result requirements, window/CTE queries, and unanswerable questions.
- Keep the held-out evaluation set out of training and prompt tuning.
- Re-run adapter and base-model prediction generation with a production-style SQL-only prompt, then score both through the same SQL guard and PostgreSQL database.
- Record model ID, prompt version, package versions, and metrics with each run.

**Done when:** a repeatable comparison produces predictions and execution metrics for both base and fine-tuned Qwen using the same production prompt and evaluation set.

### 2. Connect the adapter to QueryIQ

- [x] Configure the vLLM launcher to load the Qwen base model with `outputs/final_adapter` as a LoRA adapter, served as `queryiq-sql`.
- [x] Set FP16 serving defaults and the adapter rank to match the saved checkpoint and Kaggle T4 setup.
- [x] Point the app backend at vLLM's plain text completion endpoint, preserving the prompt format used for training and evaluation.
- [ ] Start vLLM on a supported Linux/CUDA machine and confirm `/v1/models` lists `queryiq-sql`.
- [ ] Run a question through the app and check generated SQL, SQL guard behavior, read-only execution, and result display.

**Done when:** a user can submit a question in the app and receive a guarded result from the fine-tuned model.

### 3. Let users connect their own databases

- Add a database connection form with supported database types, host, port, database, username, and password fields.
- Validate the connection and show schema details before accepting questions.
- Store credentials outside source control and use read-only database permissions for query execution.
- Keep SQL validation, table/column checks, and query timeouts active for every connection.

**Done when:** a user can connect a supported database from the app without editing code, inspect the detected schema, and ask questions safely.

### 4. Deploy the app

- Choose a free deployment option that can host the app, database, and model endpoint within its available compute limits.
- Configure secrets, persistent storage, and the app-to-model endpoint.
- Deploy a demo database first, then document the process for user-managed databases.
- Check cold starts, model availability, request limits, and data persistence on the chosen host.

**Done when:** the deployed app is reachable, can load the model endpoint, and can answer a test question against the demo database.

## Order and dependencies

Complete model evaluation first, then connect the adapter to the app. Build user-managed database connections alongside or after app integration. Choose deployment after confirming the model server's memory and hosting requirements. The hosting provider is not selected yet, so deployment steps depend on that choice.
