#!/usr/bin/env bash
# Optional: local AI for the Sentinel diagnosis ("Explain with AI"). The Sentinel works fine without it.
set -e
echo "This installs Ollama (https://ollama.com) and downloads one model (about 5 GB)."
read -r -p "Model to download [qwen3:8b]: " MODEL
MODEL=${MODEL:-qwen3:8b}
if ! command -v ollama >/dev/null 2>&1; then
  echo "Ollama is not installed. The official installer will be downloaded from ollama.com and run (it asks for sudo)."
  read -r -p "Continue? [y/N] " yn
  [ "$yn" = "y" ] || [ "$yn" = "Y" ] || { echo "Cancelled. Install Ollama manually from https://ollama.com/download"; exit 1; }
  curl -fsSL https://ollama.com/install.sh | sh
fi
ollama pull "$MODEL"
echo
echo "Done. In the Sentinel open SETTINGS and INFO, 'AI requests and diagnosis', and set Model to: $MODEL"
echo "Tip: a model on the mining GPU can lower your hashrate. Run Ollama on the CPU (CUDA_VISIBLE_DEVICES=-1) or on another PC."
