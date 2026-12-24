# Kaggle Adapter Evaluation: Error Analysis

## Run summary

- Model: `Qwen/Qwen2.5-Coder-7B-Instruct` with the Kaggle LoRA adapter
- Evaluation set: 100 held-out questions
- Execution accuracy: 57/100 (57%)
- Valid SQL: 84/100 (84%)
- SQL guard rejections: 3/100 (3%)
- Training examples: 78 train and 9 validation

The adapter completed training and ran through the held-out benchmark. These results are an initial measurement from a small training set. The saved base-model comparison used the same prompt and decoding settings, but its outputs were mostly markdown or explanatory text and all were rejected by the guard; treat that as a prompt-format baseline, not a strong measure of base Qwen's SQL ability.

## Where the 43 misses came from

| Failure type | Count | What happened |
| --- | ---: | --- |
| Executed, wrong result | 27 | The query ran but missed part of the requested result, such as ordering, limits, selected columns, distinctness, or window calculations. |
| PostgreSQL execution error | 13 | The SQL referenced columns or functions that the Pagila schema does not have, or contained a join/alias error. |
| Blocked by the SQL guard | 3 | The output referenced unsupported tables (`review`, `director`, and `supplier`). The guard blocked these before execution. |

## Common patterns

1. **Schema hallucinations:** nonexistent columns such as `salary`, `resolution`, `payment_method`, `ssn`, and `height`; and unsupported tables such as `review`, `director`, and `supplier`.
2. **Complex query structure:** missed or malformed joins and aliases, especially in multi-join questions.
3. **Exact result requirements:** omitted `ORDER BY`, `LIMIT`, or `DISTINCT`, and sometimes selected fewer columns than requested.
4. **Advanced SQL:** weak results on CTEs, window functions, correlated subqueries, and set-difference tasks.
5. **Unanswerable requests:** all three tagged unanswerable/missing-column examples produced a plausible query instead of `SELECT 'unanswerable' AS answer`.

## Recommended next work

1. Keep `data/eval/demo_eval.jsonl` held out; do not add these 100 examples to training or use them to tune prompts.
2. Build a separate development set and add more training examples for schema grounding, multi-join aliases, exact ordering/limits, window queries, and unanswerable requests.
3. Re-evaluate after training changes using the same held-out benchmark and report execution accuracy, valid SQL, and guard rejections.
4. Once results are acceptable, connect the adapter to the QueryIQ app and verify the app uses the same prompt and schema format.
5. Finish user-managed database connection setup and deployment after the model path is stable.

Detailed per-question output is in `results/qwen_lora_kaggle/predictions.jsonl`; aggregate metrics are in `results/qwen_lora_kaggle/metrics.json`.
