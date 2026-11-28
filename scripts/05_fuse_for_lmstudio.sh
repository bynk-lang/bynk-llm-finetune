#!/usr/bin/env bash
set -euo pipefail

BASE_MODEL="mlx-community/Qwen2.5-Coder-7B-Instruct-4bit"
ADAPTER_PATH="./outputs/adapters-qwen2.5-coder-7b-bynk"
FUSED_DIR="./outputs/Qwen2.5-Coder-7B-Bynk-MLX"
LMSTUDIO_DEST="$HOME/.lmstudio/models/bynk-lang/Qwen2.5-Coder-7B-Bynk-MLX"

python3 -m mlx_lm fuse \
  --model "$BASE_MODEL" \
  --adapter-path "$ADAPTER_PATH" \
  --save-path "$FUSED_DIR"

mkdir -p "$(dirname "$LMSTUDIO_DEST")"
rm -rf "$LMSTUDIO_DEST"
cp -R "$FUSED_DIR" "$LMSTUDIO_DEST"

echo "Fused model installed to: $LMSTUDIO_DEST"
echo "Open LM Studio, select the model, and set context length to 8192 or 16384."
