"""Install the pinned document model and verify real offline inference."""
import hashlib
import os
from pathlib import Path
import tempfile
import time

from component_registry import component
from download_model import download_locked

MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
CONFIGS = ["1_Pooling/config.json", "config.json", "config_sentence_transformers.json",
           "modules.json", "sentence_bert_config.json", "sentencepiece.bpe.model",
           "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json", "unigram.json"]


def local_model_path(hf_home):
    """Use only the pinned local SentenceTransformer files, not a Hub repo lookup."""
    item=component("minilm.safetensors")
    snapshot=Path(hf_home)/"hub"/("models--"+MODEL.replace("/","--"))/"snapshots"/item["revision"]
    required=CONFIGS+["model.safetensors"]
    missing=[name for name in required if not (snapshot/name).is_file()]
    if missing:
        raise FileNotFoundError("Local MiniLM files missing: "+", ".join(missing))
    return snapshot.resolve()


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file,"sha256").hexdigest()


def validate(model):
    vector = model.encode(["Проверка поиска по учебникам"], show_progress_bar=False)
    if vector.shape != (1,384):
        raise RuntimeError("Unexpected embedding model dimension")


def retry(action, label):
    for attempt in range(3):
        try:
            return action()
        except Exception as exc:
            print(f"{label}: attempt {attempt+1}/3: {type(exc).__name__}: {exc}", flush=True)
            if attempt == 2:
                raise
            time.sleep(2**attempt)


def install():
    from sentence_transformers import SentenceTransformer
    from huggingface_hub import snapshot_download
    from huggingface_hub.constants import HF_HUB_CACHE
    item=component("minilm.safetensors")
    revision=item["revision"]
    cache=Path(HF_HUB_CACHE)/("models--"+MODEL.replace("/","--"))
    try:
        snapshot=local_model_path(Path(HF_HUB_CACHE).parent)
        if digest(snapshot/"model.safetensors")!=item["sha256"]:
            raise RuntimeError("Embedding checksum mismatch")
        validate(SentenceTransformer(str(snapshot), device="cpu", local_files_only=True))
        print("Document model already installed and verified", flush=True)
        return
    except Exception as exc:
        print(f"Local document model needs repair: {type(exc).__name__}: {exc}", flush=True)
    incoming = cache / "studytutor-download"
    incoming.mkdir(parents=True,exist_ok=True)
    candidate = incoming / "minilm.safetensors"
    existing_weights = cache / "snapshots" / revision / "model.safetensors"
    # Reuse verified weights in either the snapshot or the persistent download cache.
    have_weights = existing_weights.is_file() and digest(existing_weights) == item["sha256"]
    if not have_weights:
        if not candidate.is_file() or digest(candidate) != item["sha256"]:
            download_locked("minilm.safetensors",candidate)
        if digest(candidate) != item["sha256"]:
            raise RuntimeError("Embedding checksum mismatch")
    try:
        snapshot = Path(snapshot_download(MODEL, revision=revision, allow_patterns=CONFIGS, local_files_only=True))
        if not all((snapshot / path).is_file() for path in CONFIGS):
            raise FileNotFoundError("Incomplete cached configuration")
    except Exception:
        snapshot = Path(retry(lambda: snapshot_download(MODEL, revision=revision, allow_patterns=CONFIGS), "Document model configuration"))
    target = snapshot / "model.safetensors"
    if not target.is_file() or digest(target) != item["sha256"]:
        if not candidate.is_file():
            raise RuntimeError("Verified weights missing from model cache")
        os.replace(candidate,target)
    else:
        candidate.unlink(missing_ok=True)
    try:
        validate(SentenceTransformer(str(snapshot), device="cpu", local_files_only=True))
    except Exception as exc:
        print(f"Repairing model configuration: {type(exc).__name__}: {exc}", flush=True)
        # Re-fetch small configuration/tokenizer files, not the already verified weights.
        snapshot = Path(retry(lambda: snapshot_download(MODEL, revision=revision, allow_patterns=CONFIGS, force_download=True), "Repair document model configuration"))
        validate(SentenceTransformer(str(snapshot), device="cpu", local_files_only=True))
    refs = snapshot.parent.parent / "refs"
    refs.mkdir(exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=".main-",dir=refs)
    with os.fdopen(fd,"w",encoding="ascii") as file:
        file.write(revision)
    os.replace(temp,refs/"main")
    validate(SentenceTransformer(str(local_model_path(Path(HF_HUB_CACHE).parent)),device="cpu",local_files_only=True))
    print("Document model ready",flush=True)


if __name__ == "__main__":
    install()
