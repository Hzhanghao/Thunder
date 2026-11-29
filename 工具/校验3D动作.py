#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校验重定向生成的手语动作片段，并输出 句库/手语动作/清单.json。

用法：
  python -I 工具/校验3D动作.py --clips 句库/手语动作/clips --data 句库/词库/手语词库.json --out 句库/手语动作/清单.json
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
from collections import Counter


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clips", required=True)
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    files = sorted(glob.glob(os.path.join(args.clips, "*.json")))
    bad = []
    durations = []
    track_counts = Counter()
    for f in files:
        try:
            d = json.load(open(f, encoding="utf-8"))
            tracks = d.get("tracks") or []
            dur = float(d.get("duration") or 0)
            durations.append(dur)
            track_counts[len(tracks)] += 1
            if not tracks or dur <= 0.1:
                bad.append((os.path.basename(f), "empty"))
                continue
            for t in tracks:
                times = t.get("times") or []
                vals = t.get("values") or []
                if len(vals) != len(times) * 4:
                    bad.append((os.path.basename(f), "value-length"))
                    break
                if any(not math.isfinite(x) for x in vals):
                    bad.append((os.path.basename(f), "nan"))
                    break
                if any(times[i] > times[i + 1] for i in range(len(times) - 1)):
                    bad.append((os.path.basename(f), "time-order"))
                    break
        except Exception as e:  # noqa: BLE001
            bad.append((os.path.basename(f), repr(e)))

    data = json.load(open(args.data, encoding="utf-8"))
    words = data.get("words", [])
    clip_ids = {os.path.splitext(os.path.basename(f))[0] for f in files}
    by_cat = {c["key"]: {"total": 0, "has3d": 0} for c in data.get("categories", [])}
    missing = []
    for w in words:
        cid = os.path.splitext(w["video"])[0]
        ok = cid in clip_ids
        if not ok:
            missing.append({"word": w["word"], "video": w["video"], "categories": w.get("categories", [])})
        for c in w.get("categories", []):
            if c in by_cat:
                by_cat[c]["total"] += 1
                by_cat[c]["has3d"] += 1 if ok else 0

    result = {
        "generated": data.get("generated"),
        "clips": len(files),
        "tracksPerClip": dict(track_counts),
        "durationMedian": round(sorted(durations)[len(durations) // 2], 3) if durations else 0,
        "durationMax": round(max(durations), 3) if durations else 0,
        "bad": bad,
        "missing": missing,
        "categories": by_cat,
    }
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fp:
        json.dump(result, fp, ensure_ascii=False, indent=1)
    print("片段", len(files), "坏片段", len(bad), "缺动作词条", len(missing))
    print("轨道数", dict(track_counts), "时长中位数", result["durationMedian"])
    print("清单", args.out)


if __name__ == "__main__":
    main()
