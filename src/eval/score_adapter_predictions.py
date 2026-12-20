"""Score adapter-generated SQL against the held-out PostgreSQL benchmark.

Run after `predict_adapter` on a machine connected to the seeded Pagila database:
    python -m src.eval.score_adapter_predictions --run-name qwen_lora_kaggle
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description="Score saved adapter SQL predictions against PostgreSQL.")
    parser.add_argument("--eval-file", default="data/eval/demo_eval.jsonl")
    parser.add_argument("--predictions-file", default="outputs/fine_tuned_predictions.jsonl")
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--conn-url", default=None)
    args = parser.parse_args()

    from dotenv import load_dotenv

    load_dotenv()
    from src.app.database import execute_query, get_readonly_conn_url
    from src.app.schema import get_known_tables
    from src.app.sql_guard import guard
    from src.eval.metrics import compute_metrics, result_sets_equal

    eval_path = Path(args.eval_file)
    prediction_path = Path(args.predictions_file)
    questions = [json.loads(line) for line in eval_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    prediction_rows = [
        json.loads(line) for line in prediction_path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]
    predictions = {}
    for row in prediction_rows:
        row_id = row["id"]
        if row_id in predictions:
            raise ValueError(f"Duplicate prediction id: {row_id}")
        predictions[row_id] = row

    expected_ids = {row["id"] for row in questions}
    missing_ids = expected_ids - predictions.keys()
    extra_ids = predictions.keys() - expected_ids
    if missing_ids or extra_ids:
        raise ValueError(
            f"Prediction IDs do not match evaluation set. Missing: {sorted(missing_ids)}; "
            f"unexpected: {sorted(extra_ids)}"
        )

    conn_url = args.conn_url or get_readonly_conn_url()
    known_tables = get_known_tables(conn_url)  # Fail early if PostgreSQL is unavailable.
    results = []
    for question in questions:
        prediction = predictions[question["id"]]
        sql = prediction.get("predicted_sql", "")
        result = {
            "id": question["id"],
            "question": question["question"],
            "gold_sql": question["gold_sql"],
            "predicted_sql": sql,
            "difficulty": question.get("difficulty"),
            "tags": question.get("tags", []),
            "latency_ms": prediction.get("latency_ms", 0),
        }
        guard_result = guard(sql, known_tables)
        result["blocked"] = guard_result.blocked
        if guard_result.blocked:
            result.update(valid_sql=False, correct=False, error=f"blocked: {guard_result.reason}")
        else:
            try:
                _, predicted_rows = execute_query(guard_result.sql, conn_url)
                _, gold_rows = execute_query(question["gold_sql"], conn_url)
                ordered = "order by" in question["gold_sql"].lower()
                result.update(
                    valid_sql=True,
                    correct=result_sets_equal(predicted_rows, gold_rows, ordered=ordered),
                )
            except Exception as exc:
                result.update(valid_sql=False, correct=False, error=str(exc))
        results.append(result)

    metrics = compute_metrics(results)
    output_dir = Path("results") / args.run_name
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "predictions.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in results), encoding="utf-8"
    )
    (output_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(json.dumps(metrics, indent=2))
    print(f"Saved scored predictions and metrics to {output_dir}")


if __name__ == "__main__":
    main()
