"""Populate the normal HF cache, using GHCR for the large pinned embedding weights."""
import hashlib
import os
from pathlib import Path
import shutil
import sys
import tempfile

from component_registry import component
from download_model import download_locked

MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
CONFIGS = ["1_Pooling/config.json", "config.json", "config_sentence_transformers.json",
           "modules.json", "sentence_bert_config.json", "sentencepiece.bpe.model",
           "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json", "unigram.json"]


def install():
    from sentence_transformers import SentenceTransformer
    from huggingface_hub import snapshot_download
    from huggingface_hub.constants import HF_HUB_CACHE
    # Preserve the already usable model, including its vector space and cached documents.
    try:
        SentenceTransformer(MODEL, device="cpu", local_files_only=True)
        print("Document model already installed", flush=True)
        return
    except Exception:
        pass
    item = component("minilm.safetensors")
    revision = item["revision"]
    snapshot = Path(snapshot_download(MODEL, revision=revision, allow_patterns=CONFIGS))
    target = snapshot / "model.safetensors"
    valid = False
    if target.is_file():
        with target.open("rb") as file:
            valid = hashlib.file_digest(file,"sha256").hexdigest() == item["sha256"]
    if not valid:
        # Store large weights outside the snapshot until their checksum is confirmed.
        cache = Path(HF_HUB_CACHE) / ("models--" + MODEL.replace("/", "--"))
        incoming = cache / "studytutor-download"
        incoming.mkdir(parents=True,exist_ok=True)
        candidate = incoming / "minilm.safetensors"
        download_locked("minilm.safetensors",candidate)
        with candidate.open("rb") as file:
            if hashlib.file_digest(file,"sha256").hexdigest() != item["sha256"]:
                raise RuntimeError("Embedding checksum mismatch")
        os.replace(candidate,target)
    # Verify an actual local inference before advertising the snapshot as main.
    model = SentenceTransformer(str(snapshot), device="cpu", local_files_only=True)
    vector = model.encode(["Проверка поиска по учебникам"])
    if vector.shape != (1,384):
        raise RuntimeError("Unexpected embedding model dimension")
    refs = snapshot.parent.parent / "refs"
    refs.mkdir(exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=".main-",dir=refs)
    with os.fdopen(fd,"w",encoding="ascii") as file:
        file.write(revision)
    os.replace(temp,refs/"main")
    SentenceTransformer(MODEL,device="cpu",local_files_only=True)
    print("Document model ready",flush=True)


if __name__ == "__main__":
    install()
