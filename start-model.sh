#!/bin/sh
set -eu
project_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
export OLLAMA_MODELS="$project_dir/.local/models"
export OLLAMA_CONTEXT_LENGTH=16384
export OLLAMA_HOST=127.0.0.1:11434

if [ -x "$project_dir/.local/ollama/ollama" ]; then
  ollama_bin="$project_dir/.local/ollama/ollama"
elif command -v ollama >/dev/null 2>&1; then
  ollama_bin=$(command -v ollama)
else
  echo "Ollama is not installed. Install it with: brew install ollama" >&2
  exit 1
fi

exec "$ollama_bin" serve
