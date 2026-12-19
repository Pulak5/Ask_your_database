"""Generate held-out SQL predictions with a saved PEFT adapter.

Run this on a CUDA machine (for example, the Kaggle GPU session):
    python -m src.eval.predict_adapter --adapter-path outputs/final_adapter
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate SQL predictions with a fine-tuned adapter.")
    parser.add_argument("--eval-file", default="data/eval/demo_eval.jsonl")
    parser.add_argument("--adapter-path", default="outputs/final_adapter")
    parser.add_argument("--base-model", default=None)
    parser.add_argument("--schema-file", default="data/demo_db/schema_description.txt")
    parser.add_argument("--output-file", default="outputs/fine_tuned_predictions.jsonl")
    parser.add_argument("--max-input-tokens", type=int, default=1024)
    parser.add_argument("--max-new-tokens", type=int, default=256)
    args = parser.parse_args()

    import torch
    from peft import PeftModel
    from tqdm import tqdm
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    adapter_path = Path(args.adapter_path)
    if not (adapter_path / "adapter_config.json").exists():
        raise FileNotFoundError(f"LoRA adapter not found at {adapter_path.resolve()}")
    if not torch.cuda.is_available():
        raise RuntimeError("Adapter prediction requires a CUDA GPU. Run this command in Kaggle with GPU enabled.")

    metadata_path = adapter_path.parent / "run_metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.exists() else {}
    base_model = args.base_model or metadata.get("base_model") or "Qwen/Qwen2.5-Coder-7B-Instruct"

    schema_path = Path(args.schema_file)
    if not schema_path.exists():
        raise FileNotFoundError(f"Schema description not found at {schema_path.resolve()}")
    schema_text = schema_path.read_text(encoding="utf-8")

    eval_path = Path(args.eval_file)
    examples = [
        json.loads(line)
        for line in eval_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not examples:
        raise ValueError(f"Evaluation file is empty: {eval_path}")

    from src.app.prompts import build_prompt

    print(f"Loading base model {base_model} with adapter {adapter_path}...")
    tokenizer = AutoTokenizer.from_pretrained(adapter_path, trust_remote_code=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = "left"
    tokenizer.truncation_side = "left"

    quantization_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=torch.float16,
    )
    model = AutoModelForCausalLM.from_pretrained(
        base_model,
        dtype=torch.float16,
        device_map={"": torch.cuda.current_device()},
        quantization_config=quantization_config,
        trust_remote_code=True,
    )
    model = PeftModel.from_pretrained(model, adapter_path)
    model.eval()

    output_path = Path(args.output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f_out:
        for example in tqdm(examples, desc="Generating held-out predictions"):
            prompt = build_prompt(schema_text, example["question"])
            inputs = tokenizer(
                prompt,
                return_tensors="pt",
                truncation=True,
                max_length=args.max_input_tokens,
            ).to(torch.device("cuda", torch.cuda.current_device()))
            started = time.perf_counter()
            with torch.inference_mode():
                generated = model.generate(
                    **inputs,
                    max_new_tokens=args.max_new_tokens,
                    do_sample=False,
                    pad_token_id=tokenizer.pad_token_id,
                    eos_token_id=tokenizer.eos_token_id,
                )
            latency_ms = (time.perf_counter() - started) * 1000
            new_tokens = generated[0, inputs["input_ids"].shape[1] :]
            predicted_sql = tokenizer.decode(new_tokens, skip_special_tokens=True).strip()
            row = {
                "id": example["id"],
                "question": example["question"],
                "predicted_sql": predicted_sql,
                "latency_ms": round(latency_ms, 2),
            }
            f_out.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(f"Saved {len(examples)} predictions to {output_path.resolve()}")


if __name__ == "__main__":
    main()
