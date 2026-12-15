#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""统计动作片段里手指/手腕的高频抖动（只读，不改文件）。

指标：
  step  = 相邻帧转角（度）的均值 / 95 分位 / 最大值
  jerk  = 二阶差分（加速度）转角的均值，最能代表"抖"的观感
  gsmooth = 经过 3 点平滑后仍残留的高频能量占比（越高越抖）

用法：
  python -I 工具/诊断_抖动统计.py --dir 句库/手语动作/clips --top 20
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
    d = min(1.0, abs(float(np.dot(qnorm(a), qnorm(b)))))
    return math.degrees(2 * math.acos(d))


def steps(qs):
    return np.array([qangle(qs[i], qs[i + 1]) for i in range(len(qs) - 1)])


def analyze_clip(path: Path):
    clip = json.loads(path.read_text(encoding="utf-8"))
    rows = {}
    for grp, key in (("finger", "Finger"), ("hand", "Hand")):
        alls, allj = [], []
        for t in clip.get("tracks", []):
            if t.get("type") != "quaternion" or key not in t["name"]:
                continue
            v = t["values"]
            qs = [np.array(v[i * 4:i * 4 + 4], float) for i in range(len(v) // 4)]
            if len(qs) <= PAD * 2 + 3:
                continue
            st = steps(qs)[PAD:-PAD]
            if len(st) < 2:
                continue
            jk = np.abs(np.diff(st))
            alls.extend(st.tolist())
            allj.extend(jk.tolist())
        if alls:
            a = np.array(alls)
            j = np.array(allj)
            rows[grp] = dict(step_mean=float(a.mean()), step_p95=float(np.percentile(a, 95)),
                             step_max=float(a.max()), jerk=float(j.mean()),
                             jerk_p95=float(np.percentile(j, 95)))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="句库/手语动作/clips")
    ap.add_argument("--top", type=int, default=15)
    ap.add_argument("--only", default="", help="只统计文件名含此串的片段")
    args = ap.parse_args()
    files = sorted(glob.glob(str(Path(args.dir) / "*.json")))
    if args.only:
        files = [f for f in files if args.only in Path(f).stem]
    res = []
    for f in files:
        try:
            r = analyze_clip(Path(f))
        except Exception as e:  # noqa: BLE001
            print("跳过", f, e)
            continue
        if r:
            res.append((Path(f).stem, r))
    if not res:
        print("没有数据")
        return
    for grp in ("finger", "hand"):
        g = [(n, r[grp]) for n, r in res if grp in r]
        if not g:
            continue
        print(f"\n===== {grp}  （{len(g)} 个片段）=====")
        for k in ("step_mean", "step_p95", "step_max", "jerk", "jerk_p95"):
            vals = np.array([x[1][k] for x in g])
            print(f"  {k:10s} 均值 {vals.mean():8.3f}  中位 {np.median(vals):8.3f}  "
                  f"p95 {np.percentile(vals, 95):8.3f}  最大 {vals.max():8.3f}")
        print(f"  --- 抖动最严重的 {args.top} 个（按 jerk 均值）---")
        for n, d in sorted(g, key=lambda x: -x[1]["jerk"])[:args.top]:
            print(f"  {n:42s} jerk {d['jerk']:7.3f}  step {d['step_mean']:6.2f} "
                  f"max {d['step_max']:7.1f}  p95 {d['step_p95']:6.2f}")


if __name__ == "__main__":
    main()
