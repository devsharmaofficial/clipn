#!/bin/sh
set -eu
project_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
export OLLAMA_MODELS="$project_dir/.local/models"
export OLLAMA_CONTEXT_LENGTH=16384
export OLLAMA_HOST=127.0.0.1:11434
exec "$project_dir/.local/ollama/ollama" serve
