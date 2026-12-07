"""Local PP-OCRv5, in a separate process to release its memory before LLM inference."""
import argparse
import json
import os
from pathlib import Path
import socket
import sys
import hashlib
import re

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
            if " ".join(text.casefold().split()) not in " ".join(got.casefold().split()):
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
            "Global.log_level":"error", "Global.text_score":0.0, "Det.box_thresh":0.3, "Det.unclip_ratio":2.0,
            "Det.model_path":str(MODELS/"ocr-det.onnx"),"Det.engine_type":EngineType.ONNXRUNTIME,"Det.lang_type":LangDet.CH,"Det.ocr_version":OCRVersion.PPOCRV5,"Det.model_type":ModelType.MOBILE,
            "Cls.model_path":str(MODELS/"ocr-cls.onnx"),"Cls.engine_type":EngineType.ONNXRUNTIME,"Cls.lang_type":LangCls.CH,"Cls.ocr_version":OCRVersion.PPOCRV4,"Cls.model_type":ModelType.MOBILE,
            "Rec.model_path":str(MODELS/name),"Rec.engine_type":EngineType.ONNXRUNTIME,"Rec.lang_type":lang,"Rec.ocr_version":OCRVersion.PPOCRV5,"Rec.model_type":ModelType.MOBILE,
            "EngineConfig.onnxruntime.intra_op_num_threads":2,"EngineConfig.onnxruntime.inter_op_num_threads":1})
        out=engine(pixels)
        rows=[]
        if getattr(out,"boxes",None) is not None and getattr(out,"txts",None) is not None:
            for box,text,score in zip(out.boxes,out.txts,out.scores):
                x0,y0=np.min(box,axis=0);x1,y1=np.max(box,axis=0)
                rows.append(((float(x0),float(y0),float(x1),float(y1)),text,float(score)))
        results.append(rows)
        del engine
    return merge_rows(*results)


def merge_rows(a,b):
    # Match geometric regions, not list indexes: an empty result in one language
    # must not erase a number or other region recognized in the other language.
    def overlap(a,b):
        x0,y0,x1,y1=a;u0,v0,u1,v1=b
        intersection=max(0,min(x1,u1)-max(x0,u0))*max(0,min(y1,v1)-max(y0,v0))
        smaller=min((x1-x0)*(y1-y0),(u1-u0)*(v1-v0))
        return intersection/smaller if smaller>0 else 0
    def choose(x,y):
        _,s,p=x;_,t,q=y
        sn="".join(s.casefold().split());tn="".join(t.casefold().split())
        # Preserve a longer reading when the other is a strict substring,
        # provided its confidence is not substantially lower.
        if sn and sn!=tn and sn in tn and q>=0.45 and q>=p-0.25:return y
        if tn and sn!=tn and tn in sn and p>=0.45 and p>=q-0.25:return x
        # A confidently read numeric suffix must not disappear merely because
        # another recognizer returns a shorter, higher-confidence reading.
        if p>=0.45 and re.search(r"\d",s) and not re.search(r"\d",t) and p>=q-0.15:return x
        if q>=0.45 and re.search(r"\d",t) and not re.search(r"\d",s) and q>=p-0.15:return y
        return max((x,y),key=lambda row:row[2])
    used=set()
    merged=[]
    for row in a:
        matches=[(overlap(row[0],other[0]),i) for i,other in enumerate(b) if i not in used]
        score,index=max(matches,default=(0,-1))
        if score>=0.65:
            used.add(index);merged.append(choose(row,b[index]))
        else:merged.append(row)
    merged.extend(row for i,row in enumerate(b) if i not in used)
    merged=[row for row in merged if row[2]>=0.45 and row[1].strip()]
    # Group neighboring boxes on the same baseline, then order left to right.
    lines=[]
    for box,text,score in sorted(merged,key=lambda row:(row[0][1]+row[0][3])/2):
        center=(box[1]+box[3])/2;height=box[3]-box[1]
        if lines and abs(center-lines[-1][0])<=0.6*max(height,lines[-1][1]):
            lines[-1][2].append((box[0],text))
        else:lines.append((center,height,[(box[0],text)]))
    return "\n".join(" ".join(text for _,text in sorted(items)) for _,_,items in lines).strip()



if __name__=="__main__":
    # Windows redirected stdout otherwise inherits the system ANSI code page.
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,"reconfigure"):stream.reconfigure(encoding="utf-8",errors="backslashreplace")
    parser=argparse.ArgumentParser()
    parser.add_argument("--install",action="store_true")
    parser.add_argument("--self-test",action="store_true")
    parser.add_argument("image",nargs="?")
    args=parser.parse_args()
    if args.install: install()
    elif args.self_test: self_test()
    else: print(json.dumps({"text":recognize(args.image)},ensure_ascii=True))
