#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""平滑 3D 动作里手指骨骼的高频抖动（MediaPipe 关键点噪声）。

只处理手指轨道，首尾 6 帧垫帧和手臂/手腕不动。

用法：
  python -I 工具/平滑手指抖动.py --clip 句库/手语动作/clips/sign_language_word_00000003.json
  python -I 工具/平滑手指抖动.py --dir 句库/手语动作/clips --passes 2
"""
from __future__ import annotations

import argparse
import glob
import json
from pathlib import Path

import numpy as np

PAD = 6


def smooth_values(vals, passes=2):
    qs = [np.array(vals[i * 4:i * 4 + 4], float) for i in range(len(vals) // 4)]
    for _ in range(passes):
        out = qs[:]
        for i in range(PAD + 1, len(qs) - PAD - 1):
            a, b, c, d, e = qs[i - 2], qs[i - 1], qs[i], qs[i + 1], qs[i + 2]
            for q in (a, b, d, e):
                if np.dot(q, c) < 0:
                    q *= -1
            w = (a + 2 * b + 3 * c + 2 * d + e) / 9.0
            n = np.linalg.norm(w)
            out[i] = w / n if n > 1e-9 else c
        qs = out
    return [round(float(x), 6) for q in qs for x in q]


def process(path: Path, passes: int):
    clip = json.loads(path.read_text(encoding="utf-8"))
    n = 0
    for t in clip.get("tracks", []):
        if t.get("type") != "quaternion" or "Finger" not in t["name"]:
            continue
        t["values"] = smooth_values(t["values"], passes)
        n += 1
    path.write_text(json.dumps(clip, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clip")
    ap.add_argument("--dir")
    ap.add_argument("--passes", type=int, default=2)
    ap.add_argument("--exclude", default="", help="跳过的文件名（不含 .json），逗号分隔")
    args = ap.parse_args()
    skip = {s.strip() for s in args.exclude.split(",") if s.strip()}
    if args.clip:
        files = [Path(args.clip)]
    elif args.dir:
        files = [Path(f) for f in sorted(glob.glob(str(Path(args.dir) / "*.json")))]
    else:
        raise SystemExit("需要 --clip 或 --dir")
    files = [f for f in files if f.stem not in skip]
    total = 0
    for f in files:
        total += process(f, args.passes)
    print(f"处理 {len(files)} 个文件，平滑手指轨道 {total} 条")


if __name__ == "__main__":
    main()
