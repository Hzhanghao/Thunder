#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""给词库补录一个新词：一段短视频 → 动捕 → 冰之女皇 3D 动作 → 补充词库。

用法（在 Thunder 根目录）：
  python -I 工具/新增手语词.py --word 加 --pinyin jia --video D:/signs/jia.mp4
  python -I 工具/新增手语词.py --word 启动 --pinyin qidong --video D:/signs/qidong.mp4 --category common

视频要求：单人、正面、上半身、手部完整入镜、一个词、2~6 秒、不要剪辑转场。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MP = r"C:/Users/seabot/.venvs/mp312/Scripts/python.exe"


def fold_pinyin(raw: str) -> str:
    s = unicodedata.normalize("NFD", raw or "")
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.lower().replace("ü", "v").replace("u:", "v")
    return re.sub(r"[^a-z0-9]", "", s)


def make_slug(word: str, pinyin: str) -> str:
    base = fold_pinyin(pinyin) or hashlib.md5(word.encode("utf-8")).hexdigest()[:8]
    base = re.sub(r"[^a-z0-9]", "", base)[:24] or "word"
    return f"user_{base}_{hashlib.md5(word.encode('utf-8')).hexdigest()[:4]}"


def run(cmd, what):
    print(f"\n[{what}] {' '.join(str(x) for x in cmd)}")
    r = subprocess.run(cmd, cwd=str(ROOT))
    if r.returncode != 0:
        raise SystemExit(f"{what} 失败，退出码 {r.returncode}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--word", required=True)
    ap.add_argument("--video", required=True)
    ap.add_argument("--pinyin", default="")
    ap.add_argument("--category", default="common")
    ap.add_argument("--mp-python", default=DEFAULT_MP)
    args = ap.parse_args()

    word = args.word.strip()
    src = Path(args.video).expanduser()
    if not word or not src.exists():
        raise SystemExit("词为空或视频文件不存在")
    if src.suffix.lower() not in (".mp4", ".mov", ".webm", ".mkv"):
        raise SystemExit("视频格式建议 mp4/mov/webm/mkv")
    if not Path(args.mp_python).exists():
        raise SystemExit(f"找不到动捕 Python：{args.mp_python}\n请按 工具/requirements-motion.txt 建环境，或加 --mp-python 指定路径")

    slug = make_slug(word, args.pinyin)
    video_dir = ROOT / "素材" / "手语词库"
    key_dir = ROOT / "素材" / "手语动作" / "关键点"
    clip_dir = ROOT / "句库" / "手语动作" / "clips"
    for d in (video_dir, key_dir, clip_dir):
        d.mkdir(parents=True, exist_ok=True)

    video_dst = video_dir / f"{slug}.mp4"
    shutil.copyfile(src, video_dst)
    print("视频已复制:", video_dst)

    run([args.mp_python, "-I", "工具/动捕提取.py", "--video", str(video_dst), "--out", str(key_dir)], "MediaPipe 动捕")
    key_json = key_dir / f"{slug}.json"
    if not key_json.exists():
        raise SystemExit("动捕没有产出关键点")
    run([sys.executable, "-I", "工具/动捕重定向.py", "--rig", "工具/模型骨骼.json",
         "--landmarks", str(key_json), "--out", str(clip_dir)], "3D 重定向")
    clip_json = clip_dir / f"{slug}.json"
    if not clip_json.exists():
        raise SystemExit("重定向没有产出动作片段")

    supp_path = ROOT / "句库" / "词库" / "补充词.json"
    if supp_path.exists():
        supp = json.loads(supp_path.read_text(encoding="utf-8"))
    else:
        supp = {"version": 1, "words": []}
    supp.setdefault("words", [])

    entry = {
        "id": f"supp_{slug}",
        "word": word,
        "raw": word,
        "variant": 0,
        "pinyin": fold_pinyin(args.pinyin),
        "pinyinRaw": args.pinyin.strip(),
        "categories": [args.category],
        "url": "",
        "video": f"{slug}.mp4",
        "clip": f"素材/手语词库/{slug}.mp4",
        "sort": {args.category: 9999},
        "available": True,
        "has3d": True,
        "source": "补充词",
        "added": date.today().isoformat(),
    }
    supp["words"] = [w for w in supp["words"] if not (w.get("word") == word and w.get("id") == entry["id"])]
    supp["words"].append(entry)
    supp_path.write_text(json.dumps(supp, ensure_ascii=False, indent=1), encoding="utf-8")

    # 如果这个词正好在缺字反馈里，标记为已补录
    fb_path = ROOT / "句库" / "词库" / "缺字反馈.json"
    if fb_path.exists():
        try:
            fb = json.loads(fb_path.read_text(encoding="utf-8"))
            for item in fb.get("items", []):
                if item.get("字") == word:
                    item["状态"] = "已补录"
                    item["补充词id"] = entry["id"]
            fb_path.write_text(json.dumps(fb, ensure_ascii=False, indent=1), encoding="utf-8")
        except Exception:
            pass

    print("\n完成：")
    print("  词条:", word)
    print("  视频:", video_dst)
    print("  3D 动作:", clip_json)
    print("  补充词库:", supp_path)
    print("刷新网页后，这个词会出现在词库并带 3D 标记。")


if __name__ == "__main__":
    main()
