#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按 新增手语视频/词表.csv 批量补录手语词。

用法（Thunder 根目录）：
  python -I 工具/批量新增手语词.py
  python -I 工具/批量新增手语词.py --only 加
"""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MANIFEST = ROOT / "新增手语视频" / "词表.csv"
DEFAULT_MP = r"C:/Users/seabot/.venvs/mp312/Scripts/python.exe"


def read_manifest(path: Path):
    for enc in ("utf-8-sig", "utf-8", "gbk"):
        try:
            with path.open(encoding=enc, newline="") as f:
                return list(csv.DictReader(f))
        except UnicodeDecodeError:
            continue
    raise SystemExit("词表编码无法识别，请另存为 UTF-8")


def video_duration(path: Path):
    try:
        import cv2
        cap = cv2.VideoCapture(str(path))
        fps = cap.get(cv2.CAP_PROP_FPS) or 0
        n = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
        cap.release()
        return round(n / fps, 2) if fps else 0
    except Exception:
        return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    ap.add_argument("--mp-python", default=DEFAULT_MP)
    ap.add_argument("--only", default="", help="只补某一个词")
    ap.add_argument("--force", action="store_true", help="已入库的词也重新导入")
    args = ap.parse_args()

    manifest = Path(args.manifest)
    if not manifest.exists():
        raise SystemExit(f"找不到词表：{manifest}")
    rows = read_manifest(manifest)
    folder = manifest.parent
    supp_path = ROOT / "句库" / "词库" / "补充词.json"
    supp_words = set()
    if supp_path.exists():
        try:
            supp_words = {w.get("word") for w in json.loads(supp_path.read_text(encoding="utf-8")).get("words", [])}
        except Exception:
            pass

    ok, skip, fail = [], [], []
    for row in rows:
        word = (row.get("词") or row.get("字") or "").strip()
        if not word:
            continue
        if args.only and word != args.only:
            continue
        if word in supp_words and not args.force:
            skip.append(word)
            print(f"[已入库] {word}")
            continue
        video = (row.get("视频文件") or "").strip()
        src = folder / video
        if not src.exists():
            skip.append(word)
            print(f"[跳过] {word}: 没有视频 {src.name}")
            continue
        dur = video_duration(src)
        if dur and (dur < 1 or dur > 10):
            print(f"[提醒] {word}: 视频 {dur}s，建议 2–6s，一段只打一个词")
        cmd = [
            sys.executable, "-I", "工具/新增手语词.py",
            "--word", word,
            "--pinyin", (row.get("拼音") or "").strip(),
            "--video", str(src),
            "--category", (row.get("分类") or "common").strip() or "common",
            "--mp-python", args.mp_python,
        ]
        print(f"\n[补录] {word} <- {src.name}")
        r = subprocess.run(cmd, cwd=str(ROOT))
        if r.returncode == 0:
            ok.append(word)
        else:
            fail.append(word)

    print("\n========== 汇总 ==========")
    print("成功:", "、".join(ok) or "无")
    print("跳过:", "、".join(skip) or "无")
    print("失败:", "、".join(fail) or "无")
    if skip:
        print(f"\n请把缺少的视频放进 {folder}，文件名与词表一致。")
    if ok:
        print("刷新网页即可看到新词（带 3D 标记）。")


if __name__ == "__main__":
    main()
