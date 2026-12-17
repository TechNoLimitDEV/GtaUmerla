"""Local processing for the Miami studio."""
from functools import lru_cache
from pathlib import Path
import hashlib
import json
import re
import shutil
import tempfile
import urllib.request
import zipfile

import cv2
import numpy as np
from PySide6.QtCore import QThread, Signal

MODEL = 'translate-en_ru-1_9'
MODEL_SHA = '591d743ae103752b88ffc38785c50421320f4eff93c8967e0d3d2e14d4e27811'


@lru_cache(maxsize=1)
def detail_table():
    """Evaluate the 3-20-12-1 luminance network once per quantized feature tuple."""
    weights = json.loads(Path(__file__).with_name('detail_weights.json').read_text())
    features = np.indices((128,32,32),dtype=np.float32).reshape(3,-1).T
    features = (features - np.array([64,0,16],np.float32))/16
    for w,b in weights:
        features = features @ np.asarray(w,np.float32) + np.asarray(b,np.float32)
        if len(b)>1:
            np.maximum(features,0,out=features)
    delta = (features.reshape(128,32,32)*16).clip(-20,20)
    delta[64,0,16] = 0
    return np.rint(delta+128).astype(np.uint8)


def restore(frame, strength):
    if strength <= 0:
        return frame
    y = cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(y,(3,3),0)
    residual = cv2.addWeighted(y,1,blur,-1,128)
    edge = cv2.blur(cv2.absdiff(y,blur),(5,5))
    mean = cv2.blur(residual,(3,3))
    row = cv2.subtract(residual,64,dtype=cv2.CV_16S)
    column = cv2.addWeighted(cv2.min(edge,31),32,cv2.min(cv2.subtract(mean,112),31),1,0,dtype=cv2.CV_16S)
    delta = cv2.remap(detail_table().reshape(128,1024),cv2.merge((column,row)),None,
                      cv2.INTER_NEAREST,borderMode=cv2.BORDER_REPLICATE)
    mix = min(1,strength/100)
    return cv2.addWeighted(frame,1,cv2.cvtColor(delta,cv2.COLOR_GRAY2BGR),mix,-128*mix)


def install_pack(archive, root):
    with archive.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest() != MODEL_SHA:
            raise ValueError("SHA-256 mismatch")
    with zipfile.ZipFile(archive) as z:
        for member in ("model/model.bin","model/config.json","model/shared_vocabulary.json",
                       "sentencepiece.model","metadata.json","README.md"):
            dest = root/MODEL/member
            dest.parent.mkdir(exist_ok=True,parents=True)
            with z.open(MODEL+"/"+member) as src, dest.open("wb") as out:
                shutil.copyfileobj(src,out)


class ModelDownload(QThread):
    progress = Signal(int)
    error = Signal(str)

    def __init__(self, root):
        super().__init__()
        self.root = root

    def run(self):
        try:
            with tempfile.TemporaryDirectory(dir=self.root) as work:
                work = Path(work)
                file = work/"language.zip"
                url = f"https://argos-net.com/v1/{MODEL}.argosmodel"
                with urllib.request.urlopen(url,timeout=15) as response, file.open("wb") as out:
                    while chunk := response.read(512*1024):
                        if self.isInterruptionRequested():
                            return
                        out.write(chunk)
                        if out.tell()>196000000:
                            raise ValueError("Unexpected archive size")
                        self.progress.emit(int(99*out.tell()/195746693))
                install_pack(file,work)
                (work/MODEL).rename(self.root/MODEL)
        except Exception as exc:
            self.error.emit(str(exc)[:160])


class RussianTranslator:
    def __init__(self,root):
        import ctranslate2
        import sentencepiece
        folder = root/MODEL
        self.tokens = sentencepiece.SentencePieceProcessor(model_file=str(folder/"sentencepiece.model"))
        self.engine = ctranslate2.Translator(str(folder/"model"),device="cpu",compute_type="int8",
                                             inter_threads=1,intra_threads=2)
        self.translate = lru_cache(maxsize=128)(self._translate)

    def _translate(self,text):
        if not re.search("[a-zA-Z]",text) or re.search("[а-яА-ЯёЁ]",text):
            return text
        pieces = self.tokens.encode(text[:300],out_type=str)
        output = self.engine.translate_batch([pieces],beam_size=2,max_decoding_length=100)
        return self.tokens.decode(output[0].hypotheses[0]).strip() or text


def scan_hud(ocr, frame, language, config, area):
    """Restrict Tesseract to selected regions and discard low-confidence words."""
    h,w=frame.shape[:2]
    zones = [(0,.02,.48,.35),(.09,.68,.91,.98)] if area=="auto" else {
        "bottom":[(.06,.64,.94,1)], "full":[(0,0,1,1)]}[area]
    strips=[]
    for left,top,right,bottom in zones:
        crop=frame[int(top*h):int(bottom*h),int(left*w):int(right*w)]
        gray=cv2.cvtColor(crop,cv2.COLOR_BGR2GRAY)
        scale=min(2,1600/gray.shape[1])
        gray=cv2.resize(gray,None,fx=scale,fy=scale,interpolation=cv2.INTER_CUBIC)
        mask=cv2.threshold(gray,165,255,cv2.THRESH_BINARY_INV)[1]
        strips.append(cv2.copyMakeBorder(mask,12,12,10,10,cv2.BORDER_CONSTANT,value=255))
    sheet=np.full((sum(a.shape[0] for a in strips),max(a.shape[1] for a in strips)),255,np.uint8)
    pos=0
    for part in strips:
        sheet[pos:pos+len(part),:part.shape[1]]=part
        pos+=len(part)
    data=ocr.image_to_data(sheet,lang=language,config=config,timeout=2,output_type=ocr.Output.DICT)
    lines={}
    for i,word in enumerate(data["text"]):
        if float(data["conf"][i])<42 or not word.strip():
            continue
        key=tuple(data[k][i] for k in ("block_num","par_num","line_num"))
        lines.setdefault(key,[]).append(word)
    return list(dict.fromkeys(" ".join(words)[:150] for words in lines.values()
                              if len(re.findall("[a-zA-Zа-яА-ЯёЁ]"," ".join(words)))>=3))[:5]
