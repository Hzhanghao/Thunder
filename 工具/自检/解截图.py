#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 对照截图.json 里的 dataURL 解成 PNG，并检查画面不是空白。"""
import base64
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")
src = Path("工具/对照截图.json")
if not src.exists():
    raise SystemExit("还没有 工具/对照截图.json（先跑 工具/自检/对照.html?shot=1）")
d = json.loads(src.read_text(encoding="utf-8"))
out = Path("工具/自检/截图")
out.mkdir(parents=True, exist_ok=True)
for key in ("a", "b"):
    url = d.get(key) or ""
    if not url.startswith("data:image/png;base64,"):
        print("没有拿到的图像：", key)
        continue
    raw = base64.b64decode(url.split(",", 1)[1])
    p = out / f"{'修正前' if key == 'a' else '修正后'}.png"
    p.write_bytes(raw)
    im = Image.open(p).convert("RGB")
    a = np.array(im)
    # 背景是深色：统计"明显亮于背景"的像素占比，判断模型画出来了没有
    lum = a.mean(axis=2)
    cover = float((lum > 60).mean() * 100)
    print(f"{p}  {im.size}  非背景像素占比 {cover:.1f}%  亮度均值 {lum.mean():.1f}  颜色数 {len(np.unique(a.reshape(-1,3), axis=0))}")
print("\n片段", d.get("clip"), "@", d.get("t"), "s  view =", d.get("view"))
