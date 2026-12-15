#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把对照截图拼成一张带标注的总览图（给人工看，不参与任何计算）。"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.stdout.reconfigure(encoding="utf-8")
SRC = Path("工具/自检/截图/原始")
OUT = Path("工具/自检/截图/对照-总览.png")

ROWS = [
    ("t = 1.80s · 上半身", "body-180", "手掌朝向差 180°"),
    ("t = 1.80s · 右手特写", "hand-180", "同一帧的手部"),
    ("t = 2.88s · 右手特写", "hand-288", "另一处 180° 翻转"),
    ("t = 2.88s · 上半身", "body-288", ""),
]

FONT = None
for f in ("C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simhei.ttf", "C:/Windows/Fonts/simsun.ttc"):
    if Path(f).exists():
        FONT = ImageFont.truetype(f, 22)
        break
FONT_S = ImageFont.truetype(Path(f).as_posix(), 18) if FONT else ImageFont.load_default()

PAD = 8
BAR = 34
cells = []
for title, stem, note in ROWS:
    a = Image.open(SRC / f"{stem}-前.png").convert("RGB")
    b = Image.open(SRC / f"{stem}-后.png").convert("RGB")
    h = min(a.height, b.height)
    cells.append((title, note, a.crop((0, 0, a.width, h)), b.crop((0, 0, b.width, h))))

W = sum(c[2].width + c[3].width + PAD * 3 for c in cells[:1])
col_w = cells[0][2].width + cells[0][3].width + PAD * 3
H = sum(max(c[2].height, c[3].height) + BAR + PAD for c in cells) + PAD
sheet = Image.new("RGB", (col_w, H), (16, 19, 24))
draw = ImageDraw.Draw(sheet)

y = PAD
for title, note, a, b in cells:
    draw.text((PAD * 2, y + 4), title + (f"　{note}" if note else ""), fill=(220, 228, 238), font=FONT)
    y += BAR
    sheet.paste(a, (PAD * 2, y))
    sheet.paste(b, (PAD * 2 + a.width + PAD, y))
    draw.rectangle([PAD * 2 + 4, y + 4, PAD * 2 + 74, y + 28], fill=(30, 18, 16))
    draw.text((PAD * 2 + 8, y + 6), "修正前", fill=(255, 160, 130), font=FONT_S)
    bx = PAD * 2 + a.width + PAD
    draw.rectangle([bx + 4, y + 4, bx + 74, y + 28], fill=(16, 30, 20))
    draw.text((bx + 8, y + 6), "修正后", fill=(130, 220, 160), font=FONT_S)
    y += max(a.height, b.height) + PAD

sheet.save(OUT)
print("已写出", OUT, sheet.size)
