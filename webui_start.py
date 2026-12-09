"""Start original Open WebUI with conservative local-only defaults."""
import os, json, secrets, sys
from pathlib import Path
from embedding_model import local_model_path
from speech_model import selected_directory
base=Path(__file__).resolve().parent
data=base/"webui-data"
language=(base/"language").read_text().strip() if (base/"language").exists() else "ru"
settings={
 "HOME":str(data),"DATA_DIR":str(data),"HF_HOME":str(data/"hf"),
 "NO_PROXY":"127.0.0.1,localhost","no_proxy":"127.0.0.1,localhost",
 "HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1","HF_HUB_DISABLE_TELEMETRY":"1","ANONYMIZED_TELEMETRY":"False",
 "WEBUI_AUTH":"True","ENABLE_SIGNUP":"False","DEFAULT_USER_ROLE":"pending","DEFAULT_LOCALE":"en-US" if language=="en" else "ru-RU",
 "ENABLE_PERSISTENT_CONFIG":"False",
 "DEFAULT_MODELS":"studytutor", "DEFAULT_MODEL_PARAMS":'{"function_calling":"legacy"}',
 "DEFAULT_MODEL_METADATA":'{"capabilities":{"builtin_tools":false,"file_context":true,"file_upload":true,"vision":true,"web_search":false,"code_interpreter":false,"terminal":false}}',
 "ENABLE_OLLAMA_API":"False","ENABLE_OPENAI_API":"True","OPENAI_API_BASE_URL":"http://127.0.0.1:8765/v1","OPENAI_API_KEY":"local",
 "ENABLE_DIRECT_CONNECTIONS":"False","ENABLE_WEB_SEARCH":"False","ENABLE_RAG_WEB_SEARCH":"False",
 "ENABLE_CODE_EXECUTION":"False","ENABLE_CODE_INTERPRETER":"False","ENABLE_IMAGE_GENERATION":"False","ENABLE_API_KEYS":"False",
 "AUDIO_STT_ENGINE":"","WHISPER_MODEL":str(selected_directory(base)),"WHISPER_MODEL_DIR":str(data/"whisper-cache"),
 "WHISPER_COMPUTE_TYPE":"int8","WHISPER_MULTILINGUAL":"True","WHISPER_MODEL_AUTO_UPDATE":"False","BYPASS_PYDUB_PREPROCESSING":"True","AUDIO_TTS_ENGINE":"",
 "ENABLE_TITLE_GENERATION":"False","ENABLE_TAGS_GENERATION":"False","ENABLE_FOLLOW_UP_GENERATION":"False","ENABLE_SEARCH_QUERY_GENERATION":"False","ENABLE_RETRIEVAL_QUERY_GENERATION":"False",
 "RAG_EMBEDDING_ENGINE":"","RAG_EMBEDDING_MODEL":str(local_model_path(data/"hf")),"RAG_EMBEDDING_MODEL_AUTO_UPDATE":"False",
 "RAG_TOP_K":"2","CHUNK_SIZE":"450","CHUNK_OVERLAP":"50","RAG_FULL_TEXT_THRESHOLD":"0","RAG_SYSTEM_CONTEXT":"True",
 "USER_PERMISSIONS_WORKSPACE_MODELS_ACCESS":"False","USER_PERMISSIONS_WORKSPACE_TOOLS_ACCESS":"False","USER_PERMISSIONS_WORKSPACE_PROMPTS_ACCESS":"False",
 "USER_PERMISSIONS_WORKSPACE_KNOWLEDGE_ACCESS":"True","USER_PERMISSIONS_CHAT_FILE_UPLOAD":"True",
 "USER_PERMISSIONS_FEATURES_WEB_SEARCH":"False","USER_PERMISSIONS_FEATURES_CODE_INTERPRETER":"False","USER_PERMISSIONS_FEATURES_DIRECT_CONNECTIONS":"False","USER_PERMISSIONS_FEATURES_API_KEYS":"False",
 "AIOHTTP_CLIENT_TIMEOUT":"1800","OMP_NUM_THREADS":"2","TOKENIZERS_PARALLELISM":"false",
}
bootstrap=data/"bootstrap.json"
if bootstrap.exists():
 settings.update(json.loads(bootstrap.read_text()))
# All mutable state belongs to the protected service data directory.
# Never write secrets into the read-only installation or package directory.
os.chdir(data)
keyfile=data/".webui_secret_key"
if not keyfile.exists():
    try:
        fd=os.open(keyfile,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"w",encoding="ascii") as key:
            key.write(secrets.token_urlsafe(48))
    except FileExistsError:
        pass
secret=keyfile.read_text(encoding="ascii").strip()
if not secret:
    raise RuntimeError("Empty WebUI secret key in protected data directory")
if os.name=="nt":
    static=data/"static"
    static.mkdir(exist_ok=True)
    settings["STATIC_DIR"]=str(static)
settings["WEBUI_SECRET_KEY"]=secret
settings["WEBUI_SECRET_KEY_FILE"]=str(keyfile)
os.environ.update(settings)
exe=base/("webui-venv/Scripts/open-webui.exe" if os.name=="nt" else "webui-venv/bin/open-webui")
args=[str(exe),"serve","--host","127.0.0.1","--port","8080"]
if os.name=="nt":
    # Invoke the installed console entry point in the task process itself.
    # This avoids nested console launchers and preserves the service log.
    from importlib.metadata import entry_points
    entry=next(iter(entry_points(group="console_scripts",name="open-webui")))
    print("Starting Open WebUI in protected data directory",flush=True)
    sys.argv=args
    raise SystemExit(entry.load()())
os.execv(str(exe),args)
