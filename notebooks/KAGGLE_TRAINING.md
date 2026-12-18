# Running the QueryIQ Kaggle notebook

Open `queryiq_kaggle_lora.ipynb` in Kaggle (upload it or publish it from the repository). In Notebook Settings, enable Internet and select an available GPU. Run all cells from top to bottom.

The dependency cell pins NumPy 2.1.3 because the Kaggle Python 3.13 image and its preinstalled JAX stack require NumPy 2.x. It also disables optional TensorFlow/Flax imports because this trainer uses PyTorch only. After changing dependency versions, restart the Kaggle session and rerun from the beginning.

The notebook clones `https://github.com/Pulak5/Ask_your_database`. Push the latest Kaggle-ready project changes first. If the repository is private or clone access is unavailable, upload the project as a Kaggle Dataset and update `PROJECT_DIR` in the notebook to its `/kaggle/input/<dataset-name>` location.

## Files to download from Kaggle

Download `queryiq_kaggle_artifacts.zip` from the notebook's Output tab. It contains:

- `outputs/final_adapter/` — LoRA adapter weights and tokenizer files; load these with the exact Qwen base model recorded in metadata.
- `outputs/eval_metrics.json` — validation loss and training evaluation metrics. This is not the held-out SQL execution-accuracy result.
- `outputs/run_metadata.json` — model, GPU, package versions, dataset sizes, optimizer steps, timestamp, and Git commit when available.
- `outputs/config_snapshot.yaml` — exact training settings used.

Keep `outputs/checkpoint-*` from the Notebook Output too if you want resumable checkpoints. To resume, add `--resume-from-checkpoint /kaggle/working/outputs/checkpoint-N` to the notebook's training command. The notebook deliberately bundles the adapter and small metadata files without duplicating checkpoints into the ZIP.

## After training

Download and extract the adapter into the project, then run the held-out execution benchmark against PostgreSQL using the same 100 evaluation questions and database seed as the baseline. Record those execution metrics separately from Kaggle's validation loss. Do not add the held-out evaluation file to Kaggle training inputs or use it for model selection.

The checked-in training set currently has 78 examples and 9 validation examples. Treat the run as an initial experiment and report that dataset size with its results.
