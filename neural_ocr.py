"""Local PP-OCRv5, in a separate process to release its memory before LLM inference."""
import argparse
import json
import os
from pathlib import Path
import socket
import sys
import hashlib

BASE = Path(__file__).resolve().parent
NAMES = ("ocr-det.onnx", "ocr-ru.onnx", "ocr-en.onnx", "ocr-cls.onnx")
MODELS = BASE / "ocr-models"


def install():
    from component_registry import component
    from download_model import download_locked
    MODELS.mkdir(parents=True, exist_ok=True)
    for name in NAMES:
        target = MODELS/name
        expected = component(name)["sha256"]
        if target.is_file():
            with target.open("rb") as file:
                if hashlib.file_digest(file,"sha256").hexdigest() == expected:
                    continue
        download_locked(name,target)


def offline():
    def denied(*args, **kwargs):
        raise OSError("Network is disabled in OCR worker")
    socket.socket.connect = denied
    socket.socket.connect_ex = denied
    socket.create_connection = denied
    socket.getaddrinfo = denied


def fixture(path, text):
    from PIL import Image, ImageDraw, ImageFont
    candidates = [Path("/System/Library/Fonts/Supplemental/Arial.ttf"), Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf"), Path("C:/Windows/Fonts/arial.ttf"), Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")]
    font_path = next(p for p in candidates if p.is_file())
    image = Image.new("RGB",(1100,230),"white")
    ImageDraw.Draw(image).text((40,50),text,fill="black",font=ImageFont.truetype(str(font_path),64))
    image.save(path)


def self_test():
    import tempfile
    with tempfile.TemporaryDirectory() as work:
        for index,text in enumerate(("Математика 42","English 42")):
            path=Path(work)/f"test-{index}.png"
            fixture(path,text)
            got=recognize(path)
            print("OCR:",got,flush=True)
            if text.casefold() not in got.casefold():
                raise RuntimeError("Neural OCR test failed: "+text)


def recognize(path):
    offline()
    from PIL import Image, ImageOps
    import numpy as np
    from rapidocr import RapidOCR, EngineType, LangDet, LangCls, LangRec, ModelType, OCRVersion
    Image.MAX_IMAGE_PIXELS = 20_000_000
    with Image.open(path) as source:
        if source.width * source.height > 20_000_000:
            raise ValueError("Image too large")
        image = ImageOps.exif_transpose(source).convert("RGB")
        image.thumbnail((2200,2200))
        pixels = np.asarray(image)[:,:,::-1].copy()
    results=[]
    for lang, name in ((LangRec.CYRILLIC,"ocr-ru.onnx"),(LangRec.EN,"ocr-en.onnx")):
        engine = RapidOCR(params={
            "Global.log_level":"error", "Global.text_score":0.0,
            "Det.model_path":str(MODELS/"ocr-det.onnx"),"Det.engine_type":EngineType.ONNXRUNTIME,"Det.lang_type":LangDet.CH,"Det.ocr_version":OCRVersion.PPOCRV5,"Det.model_type":ModelType.MOBILE,
            "Cls.model_path":str(MODELS/"ocr-cls.onnx"),"Cls.engine_type":EngineType.ONNXRUNTIME,"Cls.lang_type":LangCls.CH,"Cls.ocr_version":OCRVersion.PPOCRV4,"Cls.model_type":ModelType.MOBILE,
            "Rec.model_path":str(MODELS/name),"Rec.engine_type":EngineType.ONNXRUNTIME,"Rec.lang_type":lang,"Rec.ocr_version":OCRVersion.PPOCRV5,"Rec.model_type":ModelType.MOBILE,
            "EngineConfig.onnxruntime.intra_op_num_threads":2,"EngineConfig.onnxruntime.inter_op_num_threads":1})
        out=engine(pixels)
        results.append(list(zip(out.txts if out.txts is not None else [],out.scores if out.scores is not None else [])))
        del engine
    # The detector is identical; only compare recognition results for aligned lines.
    a,b=results
    if len(a)==len(b):
        lines=[max((x,y),key=lambda p:p[1]) for x,y in zip(a,b)]
    else:
        lines=max(results,key=lambda rows:sum(score for _,score in rows))
    return "\n".join(text for text,score in lines if score>=0.45).strip()


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--install",action="store_true")
    parser.add_argument("--self-test",action="store_true")
    parser.add_argument("image",nargs="?")
    args=parser.parse_args()
    if args.install: install()
    elif args.self_test: self_test()
    else: print(json.dumps({"text":recognize(args.image)},ensure_ascii=True))
