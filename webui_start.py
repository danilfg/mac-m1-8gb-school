"""Start original Open WebUI with conservative local-only defaults."""
import os, json, subprocess
from pathlib import Path
base=Path(__file__).resolve().parent
data=base/"webui-data"
language=(base/"language").read_text().strip() if (base/"language").exists() else "ru"
settings={
 "HOME":str(data),"DATA_DIR":str(data),"HF_HOME":str(data/"hf"),
 "HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1","HF_HUB_DISABLE_TELEMETRY":"1","ANONYMIZED_TELEMETRY":"False",
 "WEBUI_AUTH":"True","ENABLE_SIGNUP":"False","DEFAULT_USER_ROLE":"pending","DEFAULT_LOCALE":"en-US" if language=="en" else "ru-RU",
 "ENABLE_PERSISTENT_CONFIG":"False",
 "DEFAULT_MODELS":"studytutor", "DEFAULT_MODEL_PARAMS":'{"function_calling":"legacy"}',
 "DEFAULT_MODEL_METADATA":'{"capabilities":{"builtin_tools":false,"file_context":true,"file_upload":true,"vision":true,"web_search":false,"code_interpreter":false,"terminal":false}}',
 "ENABLE_OLLAMA_API":"False","ENABLE_OPENAI_API":"True","OPENAI_API_BASE_URL":"http://127.0.0.1:8765/v1","OPENAI_API_KEY":"local",
 "ENABLE_DIRECT_CONNECTIONS":"False","ENABLE_WEB_SEARCH":"False","ENABLE_RAG_WEB_SEARCH":"False",
 "ENABLE_CODE_EXECUTION":"False","ENABLE_CODE_INTERPRETER":"False","ENABLE_IMAGE_GENERATION":"False","ENABLE_API_KEYS":"False",
 "ENABLE_TITLE_GENERATION":"False","ENABLE_TAGS_GENERATION":"False","ENABLE_FOLLOW_UP_GENERATION":"False","ENABLE_SEARCH_QUERY_GENERATION":"False","ENABLE_RETRIEVAL_QUERY_GENERATION":"False",
 "RAG_EMBEDDING_ENGINE":"","RAG_EMBEDDING_MODEL":"sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2","RAG_EMBEDDING_MODEL_AUTO_UPDATE":"False",
 "RAG_TOP_K":"2","CHUNK_SIZE":"450","CHUNK_OVERLAP":"50","RAG_FULL_TEXT_THRESHOLD":"0","RAG_SYSTEM_CONTEXT":"True",
 "USER_PERMISSIONS_WORKSPACE_MODELS_ACCESS":"False","USER_PERMISSIONS_WORKSPACE_TOOLS_ACCESS":"False","USER_PERMISSIONS_WORKSPACE_PROMPTS_ACCESS":"False",
 "USER_PERMISSIONS_WORKSPACE_KNOWLEDGE_ACCESS":"True","USER_PERMISSIONS_CHAT_FILE_UPLOAD":"True",
 "USER_PERMISSIONS_FEATURES_WEB_SEARCH":"False","USER_PERMISSIONS_FEATURES_CODE_INTERPRETER":"False","USER_PERMISSIONS_FEATURES_DIRECT_CONNECTIONS":"False","USER_PERMISSIONS_FEATURES_API_KEYS":"False",
 "AIOHTTP_CLIENT_TIMEOUT":"1800","OMP_NUM_THREADS":"2","TOKENIZERS_PARALLELISM":"false",
}
bootstrap=data/"bootstrap.json"
if bootstrap.exists():
 settings.update(json.loads(bootstrap.read_text()))
os.environ.update(settings)
exe=base/("webui-venv/Scripts/open-webui.exe" if os.name=="nt" else "webui-venv/bin/open-webui")
args=[str(exe),"serve","--host","127.0.0.1","--port","8080"]
if os.name=="nt":raise SystemExit(subprocess.call(args))
os.execv(str(exe),args)
