#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
bash scripts/macos_service_cwd_smoke.sh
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

# Test the actual WebUI entry point with the same environment and pinned dependencies.
mkdir -p "$WORK/webui-data"
mv "$WORK/hf" "$WORK/webui-data/hf"
ln -s "$WORK/venv" "$WORK/webui-venv"
cp webui_start.py "$WORK/webui_start.py"
"$WORK/webui-venv/bin/python" "$WORK/webui_start.py" > "$WORK/webui.log" 2>&1 &
SERVER_PID=$!
trap 'kill "$SERVER_PID" 2>/dev/null || true; wait "$SERVER_PID" 2>/dev/null || true; rm -rf "$WORK"' EXIT
for i in {1..120}; do
 if /usr/bin/curl -fsS --max-time 2 http://127.0.0.1:8080/health >/dev/null 2>&1; then
  echo "Open WebUI health endpoint verified on macOS"
  exit 0
 fi
 if ! kill -0 "$SERVER_PID" 2>/dev/null; then break; fi
 sleep 2
done
tail -n 100 "$WORK/webui.log"
exit 1
