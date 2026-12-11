#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""清理 3D 动作里手腕/手指的跳变与高频抖动。

比 平滑手指抖动.py 多两步：
  1) 双向角度限速：相邻帧转角超过阈值就向邻帧收，挡住单帧 100°+ 的跟踪跳变；
  2) 手腕(Hand)和手指(Finger)都做 5 点加权平滑。
手臂(UpperArm/Forearm/Clavicle)不动，首尾 6 帧垫帧不动。

用法：
  python -I 工具/平滑动作抖动.py --clip 句库/手语动作/clips/sign_language_word_00000096.json
  python -I 工具/平滑动作抖动.py --dir 句库/手语动作/clips --passes 2
"""
from __future__ import annotations

import argparse
import glob
import json
import math
from pathlib import Path

import numpy as np

PAD = 6


def qnorm(q):
    n = np.linalg.norm(q)
    return q / n if n > 1e-9 else np.array([0.0, 0.0, 0.0, 1.0])


def qangle(a, b):
    d = min(1.0, abs(float(np.dot(a, b))))
    return math.degrees(2 * math.acos(d))


def slerp(a, b, t):
    a = qnorm(a)
    b = qnorm(b)
    d = float(np.dot(a, b))
    if d < 0:
        b, d = -b, -d
    if d > 0.9995:
        return qnorm(a + t * (b - a))
    th = math.acos(max(-1.0, min(1.0, d)))
    s = math.sin(th)
    return (math.sin((1 - t) * th) / s) * a + (math.sin(t * th) / s) * b


def limit_speed(qs, max_step):
    """双向限速：正向走一遍、反向走一遍，把跳变拉回来。"""
    out = [qnorm(q) for q in qs]
    for i in range(PAD + 1, len(out)):
        ang = qangle(out[i - 1], out[i])
        if ang > max_step:
            out[i] = qnorm(slerp(out[i - 1], out[i], max_step / ang))
    for i in range(len(out) - PAD - 2, -1, -1):
        ang = qangle(out[i + 1], out[i])
        if ang > max_step:
            out[i] = qnorm(slerp(out[i + 1], out[i], max_step / ang))
    return out


def smooth_pass(qs):
    out = qs[:]
    for i in range(PAD + 1, len(qs) - PAD - 1):
        a, b, c, d, e = qs[i - 2], qs[i - 1], qs[i], qs[i + 1], qs[i + 2]
        for q in (a, b, d, e):
            if np.dot(q, c) < 0:
                q = -q
        w = (a + 2 * b + 3 * c + 2 * d + e) / 9.0
        out[i] = qnorm(w)
    return out


def process(path: Path, passes: int, max_hand: float, max_finger: float):
    clip = json.loads(path.read_text(encoding="utf-8"))
    n = 0
    for t in clip.get("tracks", []):
        if t.get("type") != "quaternion":
            continue
        name = t["name"]
        if "Hand" in name:
            max_step = max_hand
        elif "Finger" in name:
            max_step = max_finger
        else:
            continue
        qs = [np.array(t["values"][i * 4:i * 4 + 4], float) for i in range(len(t["values"]) // 4)]
        qs = limit_speed(qs, max_step)
        for _ in range(passes):
            qs = smooth_pass(qs)
        qs = limit_speed(qs, max_step)
        t["values"] = [round(float(x), 6) for q in qs for x in q]
        n += 1
    path.write_text(json.dumps(clip, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clip")
    ap.add_argument("--dir")
    ap.add_argument("--passes", type=int, default=2)
    ap.add_argument("--max-hand", type=float, default=12.0, help="手腕相邻帧最大转角（度/帧）")
    ap.add_argument("--max-finger", type=float, default=10.0, help="手指相邻帧最大转角（度/帧）")
    args = ap.parse_args()
    if args.clip:
        files = [Path(args.clip)]
    elif args.dir:
        files = [Path(f) for f in sorted(glob.glob(str(Path(args.dir) / "*.json")))]
    else:
        raise SystemExit("需要 --clip 或 --dir")
    total = 0
    for f in files:
        total += process(f, args.passes, args.max_hand, args.max_finger)
    print(f"处理 {len(files)} 个文件，平滑手腕/手指轨道 {total} 条")


if __name__ == "__main__":
    main()
