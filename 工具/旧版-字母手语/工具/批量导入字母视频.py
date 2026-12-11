#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""批量导入 26 个手指字母视频：A.mp4 ... Z.mp4 → 3D 字母动作。

用法（Thunder 根目录）：
  1) 把 26 段视频放进 新增手语视频/字母/，文件名 A.mp4、B.mp4 ... Z.mp4（大小写均可）
  2) python -I 工具/批量导入字母视频.py

输出：
  素材/手语字母/letter_A.mp4
  素材/手语动作/关键点/letter_A.json
  句库/手语动作/clips/letter_A.json
  句库/词库/字母手语.json（更新 26 个字母的时长）
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "新增手语视频" / "字母"
VIDEO_DIR = ROOT / "素材" / "手语字母"
KEY_DIR = ROOT / "素材" / "手语动作" / "关键点"
CLIP_DIR = ROOT / "句库" / "手语动作" / "clips"
MANIFEST = ROOT / "句库" / "词库" / "字母手语.json"
DEFAULT_MP = r"C:/Users/seabot/.venvs/mp312/Scripts/python.exe"
PAD_SECONDS = 0.48


def find_video(ch: str):
    for p in sorted(SRC_DIR.iterdir()):
        if p.suffix.lower() in (".mp4", ".mov", ".mkv", ".webm") and p.stem.upper() == ch:
            return p
    return None


def run(cmd, what):
    print(f"[{what}] {' '.join(str(x) for x in cmd)}")
    r = subprocess.run(cmd, cwd=str(ROOT))
    if r.returncode != 0:
        raise SystemExit(f"{what} 失败，退出码 {r.returncode}")


def main():
    if not SRC_DIR.exists():
        raise SystemExit(f"请先创建并放入视频：{SRC_DIR}")
    for d in (VIDEO_DIR, KEY_DIR, CLIP_DIR):
        d.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {"version": 1, "fps": 25, "letters": {}}

    ok, missing = [], []
    for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        src = find_video(ch)
        if not src:
            missing.append(ch)
            continue
        stem = f"letter_{ch}"
        dst = VIDEO_DIR / f"{stem}{src.suffix.lower()}"
        shutil.copyfile(src, dst)
        print(f"\n===== {ch} <- {src.name} =====")
        run([DEFAULT_MP, "-I", "工具/动捕提取.py", "--video", str(dst), "--out", str(KEY_DIR)], "MediaPipe 动捕")
        kp = KEY_DIR / f"{stem}.json"
        if not kp.exists():
            print(f"[跳过] {ch}：没有产出关键点")
            missing.append(ch)
            continue
        run([sys.executable, "-I", "工具/动捕重定向.py", "--rig", "工具/模型骨骼.json",
             "--landmarks", str(kp), "--out", str(CLIP_DIR)], "3D 重定向")
        clip_path = CLIP_DIR / f"{stem}.json"
        if not clip_path.exists():
            print(f"[跳过] {ch}：没有产出动作片段")
            missing.append(ch)
            continue
        # 手指平滑
        run([sys.executable, "-I", "工具/平滑手指抖动.py", "--clip", str(clip_path)], "手指平滑")
        clip = json.loads(clip_path.read_text(encoding="utf-8"))
        dur = clip.get("duration", 2)
        manifest.setdefault("letters", {})[ch] = {
            "clip": f"{stem}.json",
            "duration": dur,
            "hold": round(max(0.2, dur - PAD_SECONDS), 2),
        }
        ok.append(ch)

    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n========== 汇总 ==========")
    print("成功:", "".join(ok) or "无")
    print("缺失:", "".join(missing) or "无")
    if missing:
        print(f"\n把缺少的字母视频放进 {SRC_DIR}，文件名 A.mp4 … Z.mp4，然后重跑本脚本。")


if __name__ == "__main__":
    main()
