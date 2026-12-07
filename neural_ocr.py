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
    os.environ["STUDYTUTOR_OCR_TEST_TRACE"]="1"
    with tempfile.TemporaryDirectory() as work:
        for index,text in enumerate(("Математика 42","English 42")):
            path=Path(work)/f"test-{index}.png"
            fixture(path,text)
            got=recognize(path)
            print("OCR:",got,flush=True)
            if " ".join(text.casefold().split()) != " ".join(got.casefold().split()):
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
    # Detect and orient each region once, then recognize identical crops in both
    # languages. Independently detected regions cannot be safely zipped or merged.
    from rapidocr.ch_ppocr_rec import TextRecInput
    def engine_for(lang,name):
        return RapidOCR(params={
            "Global.log_level":"error", "Global.text_score":0.0, "Det.box_thresh":0.3, "Det.unclip_ratio":2.0,
            "Det.model_path":str(MODELS/"ocr-det.onnx"),"Det.engine_type":EngineType.ONNXRUNTIME,"Det.lang_type":LangDet.CH,"Det.ocr_version":OCRVersion.PPOCRV5,"Det.model_type":ModelType.MOBILE,
            "Cls.model_path":str(MODELS/"ocr-cls.onnx"),"Cls.engine_type":EngineType.ONNXRUNTIME,"Cls.lang_type":LangCls.CH,"Cls.ocr_version":OCRVersion.PPOCRV4,"Cls.model_type":ModelType.MOBILE,
            "Rec.model_path":str(MODELS/name),"Rec.engine_type":EngineType.ONNXRUNTIME,"Rec.lang_type":lang,"Rec.ocr_version":OCRVersion.PPOCRV5,"Rec.model_type":ModelType.MOBILE,
            "EngineConfig.onnxruntime.intra_op_num_threads":2,"EngineConfig.onnxruntime.inter_op_num_threads":1})
    ru=engine_for(LangRec.CYRILLIC,"ocr-ru.onnx")
    image,record=ru.preprocess_img(pixels)
    from rapidocr.main import RapidOCRError
    try:
        crops,det=ru.detect_and_crop(image,record)
        crops,_=ru.cls_and_rotate(crops)
    except RapidOCRError:
        return ""
    if not crops:return ""
    ru_out=ru._load_rec_model()(TextRecInput(img=crops,return_word_box=False))
    del ru
    en=engine_for(LangRec.EN,"ocr-en.onnx")
    en_out=en._load_rec_model()(TextRecInput(img=crops,return_word_box=False))
    del en
    rows=[]
    for box,s,p,t,q in zip(det.boxes,ru_out.txts,ru_out.scores,en_out.txts,en_out.scores):
        x0,y0=np.min(box,axis=0);x1,y1=np.max(box,axis=0)
        text,score=choose_reading(s,float(p),t,float(q))
        rows.append(((float(x0),float(y0),float(x1),float(y1)),text,score))
    if os.environ.get("STUDYTUTOR_OCR_TEST_TRACE")=="1":
        print("OCR candidates:",repr(list(zip(ru_out.txts,ru_out.scores,en_out.txts,en_out.scores))),file=sys.stderr,flush=True)
    return format_rows(rows)


def choose_reading(s,p,t,q):
    s,t=s.strip(),t.strip()
    if not s:return t,q
    if not t:return s,p
    # A Cyrillic reading with adequate confidence is preferred over a Latin
    # approximation of the same region; a real English region has no such
    # Cyrillic reading or the English confidence wins by a substantial margin.
    cyr=len(re.findall(r"[\u0400-\u052f]",s))
    letters=sum(ch.isalpha() for ch in s)
    if cyr>=2 and cyr>=letters*0.6 and p>=0.45 and p>=q-0.25:
        # Keep a numeric suffix confidently recognized by the other model.
        suffix=re.search(r"(?<!\d)(\d+(?:[.,]\d+)?(?:\s+\d+(?:[.,]\d+)?)*)$",t)
        if suffix and q>=0.45 and not re.search(r"\d",s):
            return s+" "+suffix[1],p
        return s,p
    sn="".join(s.casefold().split());tn="".join(t.casefold().split())
    # A longer candidate is not necessarily more accurate. In particular,
    # preserve a very confident numeric reading rather than adding spurious
    # letters from the other recognizer (e.g. "42" versus "a 42").
    def numeric(value):
        return re.fullmatch(r"[+-]?\d+(?:[.,]\d+)*",value) is not None
    if numeric(sn) and sn in tn and any(ch.isalpha() for ch in t) and p>=0.95 and p-q>=0.12:return s,p
    if numeric(tn) and tn in sn and any(ch.isalpha() for ch in s) and q>=0.95 and q-p>=0.12:return t,q
    if sn!=tn and sn in tn and q>=0.45 and q>=p-0.25:return t,q
    if sn!=tn and tn in sn and p>=0.45 and p>=q-0.25:return s,p
    return (s,p) if p>=q else (t,q)


def format_rows(rows):
    lines=[]
    for box,text,score in sorted(rows,key=lambda row:(row[0][1]+row[0][3])/2):
        if score<0.45 or not text.strip():continue
        # Isolated punctuation requires stronger evidence than a word or number.
        # Preserve confidently recognized mathematical operators and punctuation.
        if len(text.strip())==1 and not text.strip().isalnum() and score<0.65:continue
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
