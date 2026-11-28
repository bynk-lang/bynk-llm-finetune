# bynk-llm-finetune

Fine-tuning and compiler-verified evaluation workflow for training small open-weight coding models on **Bynk** (`bynk-lang/bynk`), targeting a **16GB Apple Silicon (M1)** MacBook Pro with **MLX** (`mlx-lm`) and **LM Studio**.

## Repository Structure

```text
bynk-finetune/
├── README.md
├── pyproject.toml
├── config/
│   ├── lora_7b_m1_16gb.yaml
│   └── prompts.py
├── scripts/
│   ├── 01_harvest_corpus.py
│   ├── 02_synthesize_pairs.py
│   ├── 03_verify_and_split.py
│   ├── 04_eval_compiler.py
│   └── 05_fuse_for_lmstudio.sh
├── data/
└── outputs/
```

## Workflow

1. **Harvest existing Bynk code & docs**

```bash
python3 -m scripts.01_harvest_corpus ../bynk ../showcase --out data/raw/harvested.jsonl
```

2. **Synthesize training pairs (optional)**

```bash
export OPENAI_API_KEY="..."
python3 -m scripts.02_synthesize_pairs --count 100 --repair-errors
```

3. **Filter with `bynk check` & split train/validation sets**

```bash
python3 -m scripts.03_verify_and_split
```

4. **QLoRA fine-tune on 16GB M1 via MLX**

```bash
caffeinate -dimsu python3 -m mlx_lm lora --config config/lora_7b_m1_16gb.yaml
```

5. **Fuse adapter & install into LM Studio**

```bash
bash scripts/05_fuse_for_lmstudio.sh
```

6. **Evaluate Pass@1 compiler pass rate**

```bash
python3 -m scripts.04_eval_compiler --model Qwen2.5-Coder-7B-Bynk-MLX
```

## Memory Notes (16GB M1)

* Keep `--batch-size 1`, `--grad-checkpoint`, and conservative context lengths (`8192`–`16384` in LM Studio) so unified memory stays clear of swap.
* Monitor `sysctl vm.swapusage` during training and evaluation runs.