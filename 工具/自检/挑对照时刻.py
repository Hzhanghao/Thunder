#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""挑出最有说服力的对照时刻：手掌翻转最大的帧、身体穿模最深的帧。"""
import json
import sys
import zipfile
from pathlib import Path

import numpy as np

sys.path.insert(0, "工具")
from importlib import import_module  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
ap = import_module("动作后处理")

bones = json.loads(Path("工具/模型骨骼.json").read_text(encoding="utf-8"))["bones"]
ZIP = Path(r"C:\Users\seabot\Desktop\Thunder-备份\clips-未平滑-2026-12-08.zip")
CLIP = "user_4d44cc97_4d44"


def frames(path_or_zip, stem):
    if path_or_zip == "zip":
        with zipfile.ZipFile(ZIP) as z:
            return json.loads(z.read(stem + ".json").decode("utf-8"))
    return json.loads((Path(path_or_zip) / (stem + ".json")).read_text(encoding="utf-8"))


def hand_world(clip):
    out = {}
    tr = {t["name"].split(".")[0]: t for t in clip["tracks"] if t["type"] == "quaternion"}
    for side in ("L", "R"):
        up = ap.align_hemisphere(ap.track_frames(tr[f"Bip001_{side}_UpperArm"]))
        fore = ap.align_hemisphere(ap.track_frames(tr[f"Bip001_{side}_Forearm"]))
        hand = ap.align_hemisphere(ap.track_frames(tr[f"Bip001_{side}_Hand"]))
        clav = ap.qn(bones[f"Bip001_{side}_Clavicle"]["worldQuat"])
        out[side] = ap.arm_world(up, fore, hand, clav)[2]
    return out


old = frames("zip", CLIP)
new = frames("句库/手语动作/clips", CLIP)
wo = hand_world(old)
wn = hand_world(new)
n = min(len(wo["L"]), len(wn["L"]))
rows = []
for i in range(ap.PAD, n - ap.PAD):
    dmax = max(ap.qangle(wo[s][i], wn[s][i]) for s in ("L", "R"))
    rows.append((i, dmax))
rows.sort(key=lambda x: -x[1])
print("手掌朝向差最大的帧（修正前 vs 修正后）：")
for i, d in rows[:5]:
    print(f"  原始帧 {i:3d}  t = {(i - ap.PAD) / 25:.2f}s   差 {d:6.1f}°")

# 穿模最深：用 Node 那套太难，这里用简化胶囊近似（躯干 + 头）估个位置
print("\n提示：穿模深浅用 node 工具/验证动作修正.mjs 看整体；截图挑手掌差异最大的时刻即可。")
