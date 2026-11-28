# bynk-llm-finetune

Fine-tuning and compiler-verified evaluation workflow for training small open-weight coding models on **Bynk** (`bynk-lang/bynk`), targeting a **16GB Apple Silicon (M1)** MacBook Pro with **MLX** (`mlx-lm`) and **LM Studio**.

## Workflow

1. **Harvest existing Bynk code & docs**
   ```bash
   python3 -m scripts.01_harvest_corpus ../bynk ../showcase --out data/raw/harvested.jsonl