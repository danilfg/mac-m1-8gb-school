#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
python -m venv "$WORK/venv"
"$WORK/venv/bin/python" -m pip install uv
"$WORK/venv/bin/python" -m uv pip install --python "$WORK/venv/bin/python" 'open-webui==0.13.5'
export HF_HOME="$WORK/hf" HF_HUB_DISABLE_TELEMETRY=1
"$WORK/venv/bin/python" embedding_model.py
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 "$WORK/venv/bin/python" - <<'PY'
from sentence_transformers import SentenceTransformer
model = SentenceTransformer("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", device="cpu", local_files_only=True)
assert model.encode(["Проверка поиска по учебникам"]).shape == (1,384)
print("Offline inference verified")
PY
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 "$WORK/venv/bin/python" embedding_model.py
