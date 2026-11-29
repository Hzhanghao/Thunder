#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""计算手语视频的动作起止点：去掉每条词视频开头/结尾的静息帧。

输出 句库/词库/视频剪辑点.json：
  { "sign_language_word_XXXX.mp4": {"duration":1.28,"start":0.32,"end":1.28,"frames":32} }
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import glob
import json
import os
import sys

import cv2


def analyze(path: str, threshold: int = 2500, diff_level: int = 20):
    cap = cv2.VideoCapture(path)
    frames = []
    while True:
        ok, im = cap.read()
        if not ok:
            break
        frames.append(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    cap.release()
    if len(frames) < 3:
        return None
    ref = frames[0]
    diffs = [int((cv2.absdiff(g, ref) > diff_level).sum()) for g in frames]
    prefix = 0
    while prefix < len(frames) and diffs[prefix] <= threshold:
        prefix += 1
    suffix = len(frames) - 1
    while suffix > 0 and diffs[suffix] <= threshold:
        suffix -= 1
    # 至少留 0.4s，避免把短词剪没
    start = max(0.0, min((prefix - 1) / fps, max(0.0, len(frames) / fps - 0.4)))
    # 结尾保留到最后一个动作帧后再给 2 帧回位
    end = min(len(frames) / fps, (suffix + 3) / fps)
    if end - start < 0.4:
        end = min(len(frames) / fps, start + 0.4)
    return {
        "duration": round(len(frames) / fps, 3),
        "start": round(start, 3),
        "end": round(end, 3),
        "frames": len(frames),
        "prefixFrames": prefix,
        "suffixFrames": len(frames) - 1 - suffix,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()

    files = sorted(glob.glob(os.path.join(args.video_dir, "*.mp4")))
    result = {}
    done = 0
    with cf.ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(analyze, f): f for f in files}
        for fut in cf.as_completed(futs):
            f = futs[fut]
            done += 1
            try:
                r = fut.result()
            except Exception as e:  # noqa: BLE001
                print("跳过", os.path.basename(f), repr(e))
                continue
            if r:
                result[os.path.basename(f)] = r
            if done % 100 == 0 or done == len(files):
                sys.stdout.write("\r分析 %d/%d" % (done, len(files)))
                sys.stdout.flush()
    sys.stdout.write("\n")
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fp:
        json.dump(result, fp, ensure_ascii=False, indent=1)
    print("已写入", args.out, "共", len(result))


if __name__ == "__main__":
    main()
