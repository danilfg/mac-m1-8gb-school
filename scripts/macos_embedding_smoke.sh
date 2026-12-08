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
if ! "$WORK/venv/bin/python" -c 'import faster_whisper'; then
 "$WORK/venv/bin/python" -m uv pip install --python "$WORK/venv/bin/python" 'faster-whisper>=1.2,<2'
fi
"$WORK/venv/bin/python" speech_model.py "$WORK/webui-data/whisper-tiny" --install
# A real synthesized spoken sentence (not an empty audio file).
/usr/bin/say -o "$WORK/sample.aiff" "Hello, this is a test."
/usr/bin/afconvert -f WAVE -d LEI16 "$WORK/sample.aiff" "$WORK/sample.wav"
HF_HUB_OFFLINE=1 "$WORK/venv/bin/python" - "$WORK/webui-data/whisper-tiny" "$WORK/sample.aiff" <<'PY'
import sys
from speech_model import transcribe
text=transcribe(sys.argv[1],sys.argv[2])
print("Offline speech recognition:",text)
assert "test" in text.lower(), "Whisper failed to transcribe spoken fixture"
PY
mv "$WORK/hf" "$WORK/webui-data/hf"
ln -s "$WORK/venv" "$WORK/webui-venv"
cp webui_start.py "$WORK/webui_start.py"
# Synthetic CI-only administrator, never production credentials.
"$WORK/venv/bin/python" - "$WORK/webui-data/bootstrap.json" <<'PY'
import json,secrets,sys
from pathlib import Path
Path(sys.argv[1]).write_text(json.dumps({"WEBUI_ADMIN_EMAIL":"parent@example.invalid","WEBUI_ADMIN_PASSWORD":secrets.token_urlsafe(24)}))
PY
"$WORK/webui-venv/bin/python" "$WORK/webui_start.py" > "$WORK/webui.log" 2>&1 &
SERVER_PID=$!
trap 'kill "$SERVER_PID" 2>/dev/null || true; wait "$SERVER_PID" 2>/dev/null || true; rm -rf "$WORK"' EXIT
for i in {1..120}; do
 if /usr/bin/curl -fsS --max-time 2 http://127.0.0.1:8080/health >/dev/null 2>&1; then
  echo "Open WebUI health endpoint verified on macOS"
  "$WORK/venv/bin/python" - "$WORK/webui-data/bootstrap.json" "$WORK/sample.wav" <<'PY'
import json,sys,requests
from pathlib import Path
creds=json.loads(Path(sys.argv[1]).read_text())
base="http://127.0.0.1:8080"
login=requests.post(base+"/api/v1/auths/signin",json={"email":creds["WEBUI_ADMIN_EMAIL"],"password":creds["WEBUI_ADMIN_PASSWORD"]},timeout=30)
login.raise_for_status()
with open(sys.argv[2],"rb") as audio:
    response=requests.post(base+"/api/v1/audio/transcriptions",headers={"Authorization":"Bearer "+login.json()["token"]},files={"file":("sample.wav",audio,"audio/wav")},timeout=120)
response.raise_for_status()
text=response.json()["text"]
print("WebUI audio endpoint:",text)
assert "test" in text.lower(), "Audio endpoint did not recognize the test recording"
PY
  exit 0
 fi
 if ! kill -0 "$SERVER_PID" 2>/dev/null; then break; fi
 sleep 2
done
tail -n 100 "$WORK/webui.log"
exit 1
