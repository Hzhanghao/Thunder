#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从备份 zip 还原 3D 动作片段。

用法：
  python -I 工具/还原动作备份.py --zip "C:/Users/seabot/Desktop/Thunder-备份/clips-未平滑-2026-12-08.zip"
加 --yes 跳过确认。
"""
from __future__ import annotations

import argparse
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLIPS = ROOT / "句库" / "手语动作" / "clips"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", required=True)
    ap.add_argument("--yes", action="store_true")
    args = ap.parse_args()
    src = Path(args.zip)
    if not src.exists():
        raise SystemExit(f"找不到备份：{src}")
    with zipfile.ZipFile(src) as z:
        names = [n for n in z.namelist() if n.startswith("clips/") and n.endswith(".json")]
        print(f"备份包含 {len(names)} 个动作文件，将覆盖 {CLIPS}")
        if not args.yes:
            ans = input("确认还原？输入 yes 继续：").strip().lower()
            if ans != "yes":
                print("已取消")
                return
        CLIPS.mkdir(parents=True, exist_ok=True)
        for n in names:
            z.extract(n, ROOT / "句库" / "手语动作")
    print("还原完成，刷新页面即可。")


if __name__ == "__main__":
    main()
