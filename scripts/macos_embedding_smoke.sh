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
import os
from embedding_model import local_model_path
model = SentenceTransformer(str(local_model_path(os.environ["HF_HOME"])), device="cpu", local_files_only=True)
assert model.encode(["Проверка поиска по учебникам"]).shape == (1,384)
print("Offline inference verified")
PY
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 "$WORK/venv/bin/python" embedding_model.py

# Test the actual WebUI entry point with the same environment and pinned dependencies.
mkdir -p "$WORK/webui-data"
if ! "$WORK/venv/bin/python" -c 'import faster_whisper'; then
 "$WORK/venv/bin/python" -m uv pip install --python "$WORK/venv/bin/python" 'faster-whisper>=1.2,<2'
fi
"$WORK/venv/bin/python" speech_model.py "$WORK/webui-data/whisper-base" --install
"$WORK/venv/bin/python" speech_model.py "$WORK/webui-data/whisper-small" --install
printf 'small\n' > "$WORK/speech-profile"
RU_VOICE=$(/usr/bin/say -v '?' | awk '$0 ~ /ru_RU/ && !found {print $1; found=1}')
if [[ -n "$RU_VOICE" ]]; then
 /usr/bin/say -v "$RU_VOICE" -o "$WORK/russian.aiff" 'Объясни, как складывать дроби с разными знаменателями.'
 /usr/bin/afconvert -f WAVE -d LEI16 "$WORK/russian.aiff" "$WORK/russian.wav"
else
 echo '::warning::Russian system voice unavailable; Russian speech accuracy still requires manual testing'
fi
# A real synthesized spoken sentence (not an empty audio file).
/usr/bin/say -o "$WORK/sample.aiff" "Hello, this is a test."
/usr/bin/afconvert -f WAVE -d LEI16 "$WORK/sample.aiff" "$WORK/sample.wav"
HF_HUB_OFFLINE=1 "$WORK/venv/bin/python" - "$WORK" <<'PY'
import sys
from pathlib import Path
from speech_model import transcribe
work=Path(sys.argv[1])
for size in ("base","small"):
    model=work/"webui-data"/("whisper-"+size)
    text=transcribe(model,work/"sample.aiff","en")
    print("Offline speech recognition",size,text)
    assert "test" in text.lower(), "Whisper failed to transcribe spoken fixture"
    if (work/"russian.aiff").exists():
        text=transcribe(model,work/"russian.aiff","ru")
        print("Offline Russian speech",size,text)
        assert "дроб" in text.lower() and "знаменател" in text.lower()
PY
mv "$WORK/hf" "$WORK/webui-data/hf"
ln -s "$WORK/venv" "$WORK/webui-venv"
cp webui_start.py embedding_model.py speech_model.py component_registry.py components.json download_model.py "$WORK/"
# Synthetic CI-only administrator, never production credentials.
"$WORK/venv/bin/python" - "$WORK/webui-data/bootstrap.json" <<'PY'
import json,secrets,sys
from pathlib import Path
Path(sys.argv[1]).write_text(json.dumps({"WEBUI_ADMIN_EMAIL":"parent@example.invalid","WEBUI_ADMIN_PASSWORD":secrets.token_urlsafe(24)}))
PY
# Real locked runtime and models, not a mock gateway: exercise the same
# authenticated Open WebUI HTTP endpoint used by the application.
"$WORK/venv/bin/python" - "$WORK" <<'PY'
import sys,tarfile
from pathlib import Path
from download_model import download_locked
work=Path(sys.argv[1])/"chat"
work.mkdir()
for name in ("llama-macos-arm64.tar.gz","qwen-2B.gguf","guard.gguf"):
    download_locked(name,work/name)
with tarfile.open(work/"llama-macos-arm64.tar.gz") as archive:
    archive.extractall(work,filter="data")
binary=next(work.rglob("llama-completion"))
(work/"runtime-path").write_text(str(binary.parent))
PY
TUTOR_PRIVATE="$WORK/chat" TUTOR_LLAMA_BIN="$(cat "$WORK/chat/runtime-path")" TUTOR_MODEL_FILE=qwen-2B.gguf TUTOR_GPU=0 TUTOR_CI_DIAGNOSTICS=1 "$WORK/venv/bin/python" gateway.py > "$WORK/gateway.log" 2>&1 &
GATEWAY_PID=$!
trap 'rc=$?; if [[ $rc != 0 ]]; then cat "$WORK/gateway.log" || true; fi; kill "$GATEWAY_PID" 2>/dev/null || true; wait "$GATEWAY_PID" 2>/dev/null || true; rm -rf "$WORK"' EXIT
gateway_ready=0
for i in {1..30}; do
 if /usr/bin/curl --noproxy '*' -fsS --max-time 2 http://127.0.0.1:8765/v1/models > "$WORK/models.json"; then
  "$WORK/venv/bin/python" -c 'import json,sys; assert any(x["id"]=="studytutor" for x in json.load(open(sys.argv[1]))["data"])' "$WORK/models.json"
  gateway_ready=1; break
 fi
 if ! kill -0 "$GATEWAY_PID" 2>/dev/null; then break; fi
 sleep 1
done
[[ "$gateway_ready" == 1 ]] || { echo "Gateway failed readiness"; exit 1; }
echo "Real gateway model list verified"
"$WORK/webui-venv/bin/python" "$WORK/webui_start.py" > "$WORK/webui.log" 2>&1 &
SERVER_PID=$!
trap 'rc=$?; if [[ $rc != 0 ]]; then tail -n 100 "$WORK/gateway.log" "$WORK/webui.log" || true; fi; kill "$SERVER_PID" "$GATEWAY_PID" 2>/dev/null || true; wait "$SERVER_PID" "$GATEWAY_PID" 2>/dev/null || true; rm -rf "$WORK"' EXIT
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
ru=Path(sys.argv[2]).with_name("russian.wav")
if ru.exists():
    with ru.open("rb") as audio:
        response=requests.post(base+"/api/v1/audio/transcriptions",headers={"Authorization":"Bearer "+login.json()["token"]},files={"file":("russian.wav",audio,"audio/wav")},timeout=180)
    response.raise_for_status()
    text=response.json()["text"]
    print("Russian WebUI audio endpoint:",text)
    assert "дроб" in text.lower() and "знаменател" in text.lower()
headers={"Authorization":"Bearer "+login.json()["token"]}
question="Объясни ученику 6 класса, как складывать дроби с разными знаменателями."
direct=requests.get("http://127.0.0.1:8765/v1/models",timeout=5)
direct.raise_for_status()
assert any(x["id"]=="studytutor" for x in direct.json()["data"])
models=requests.get(base+"/api/models",headers=headers,timeout=60)
models.raise_for_status()
print("Authenticated WebUI model IDs:",[x["id"] for x in models.json()["data"]],flush=True)
assert any(x["id"]=="studytutor" for x in models.json()["data"]), "WebUI cannot discover the ready gateway"
chat=requests.post(base+"/api/chat/completions",headers=headers,json={"model":"studytutor","messages":[{"role":"user","content":question}],"stream":False,"max_tokens":256},timeout=1500)
if not chat.ok: print("Chat HTTP error:",chat.status_code,chat.text[:1000],flush=True)
chat.raise_for_status()
answer=chat.json()["choices"][0]["message"]["content"]
print("Authenticated WebUI math chat:",answer,flush=True)
assert "Не могу показать этот ответ" not in answer, "WebUI refused a benign school question"
assert "знаменател" in answer.lower() and any(word in answer.lower() for word in ("общ","нок","одинаков")), "Expected explanation of fractions missing"
PY
  exit 0
 fi
 if ! kill -0 "$SERVER_PID" 2>/dev/null; then break; fi
 sleep 2
done
tail -n 100 "$WORK/webui.log"
exit 1
