#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用语音识别把老师演示视频里的字母发音对齐到时间点。

用法：
  python -I 工具/字母视频对齐.py --video <mp4> --out 工具/字母时间点.json
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

MODEL_DIR = r"C:/Users/seabot/.cache/whisper-turbo"

# 中文常见的英文字母读音转写（whisper 可能输出拉丁字母，也可能是这些谐音）
HOMOPHONE = {
    "诶": "A", "哎": "A", "欸": "A", "埃": "A",
    "逼": "B", "比": "B", "壁": "B", "币": "B",
    "西": "C", "希": "C", "熙": "C", "系": "C",
    "弟": "D", "低": "D", "迪": "D", "地": "D",
    "衣": "E", "一": "E", "依": "E", "伊": "E",
    "夫": "F", "艾夫": "F", "埃夫": "F",
    "鸡": "G", "几": "G", "基": "G", "机": "G",
    "尺": "H", "艾尺": "H", "诶尺": "H",
    "挨": "I", "爱": "I", "艾": "I",
    "杰": "J", "姐": "J", "接": "J",
    "开": "K", "凯": "K", "克": "K",
    "欧": "O", "哦": "O",
    "屁": "P", "批": "P", "劈": "P",
    "扣": "Q", "丘": "Q", "求": "Q",
    "啊": "R", "阿": "R", "阿尔": "R",
    "艾斯": "S", "爱斯": "S", "诶斯": "S",
    "提": "T", "替": "T", "踢": "T",
    "优": "U", "由": "U", "游": "U",
    "维": "V", "威": "V", "微": "V",
    "达不溜": "W", "达布溜": "W", "double u": "W",
    "艾克斯": "X", "爱克斯": "X", "叉": "X",
    "歪": "Y", "外": "Y", "why": "Y",
    "泽特": "Z", "贼特": "Z", "泽": "Z",
}


def detect_letters(text: str) -> list[str]:
    t = (text or "").strip()
    if not t:
        return []
    out = []
    # 直接的拉丁字母（可能连写）
    for ch in re.findall(r"[A-Za-z]", t):
        out.append(ch.upper())
    if out:
        return out
    # 谐音（先长后短）
    keys = sorted(HOMOPHONE, key=len, reverse=True)
    i = 0
    while i < len(t):
        hit = None
        for k in keys:
            if t.startswith(k, i):
                hit = k
                break
        if hit:
            out.append(HOMOPHONE[hit])
            i += len(hit)
        else:
            i += 1
    return out


def decode_audio(path: str, rate: int = 16000):
    """用自己的 PyAV 解码，绕开 faster-whisper 对 av.open 参数的不兼容。"""
    import av
    import numpy as np
    container = av.open(path)
    stream = container.streams.audio[0]
    resampler = av.AudioResampler(format="flt", layout="mono", rate=rate)
    chunks = []
    for frame in container.decode(stream):
        for out in resampler.resample(frame):
            chunks.append(out.to_ndarray())
    if not chunks:
        raise SystemExit("视频没有音轨")
    data = np.concatenate([c.reshape(-1) for c in chunks]).astype(np.float32)
    return data


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent / "字母时间点.json"))
    args = ap.parse_args()

    from faster_whisper import WhisperModel
    model = WhisperModel(MODEL_DIR, device="cpu", compute_type="int8")
    audio = decode_audio(args.video)
    segments, _ = model.transcribe(audio, language="zh", word_timestamps=True, vad_filter=False)

    words = []
    for seg in segments:
        for w in (seg.words or []):
            words.append({"start": round(w.start, 2), "end": round(w.end, 2), "word": w.word, "letters": detect_letters(w.word)})

    # 按顺序去重：连续重复同一个字母只保留第一次
    mapping = {}
    order = []
    for w in words:
        for ch in w["letters"]:
            if ch not in mapping:
                mapping[ch] = {"start": w["start"], "end": w["end"], "word": w["word"]}
                order.append(ch)
        print(f'{w["start"]:6.2f}-{w["end"]:6.2f}  {w["word"]!r} -> {w["letters"]}')

    result = {"video": args.video, "order": order, "letters": mapping, "words": words}
    Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n识别到的字母顺序:", "".join(order))
    print("输出:", args.out)


if __name__ == "__main__":
    main()
