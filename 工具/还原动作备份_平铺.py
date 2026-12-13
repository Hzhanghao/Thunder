#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从「平铺」备份 zip 还原动作片段（entries 是 xxx.json，没有 clips/ 前缀）。

用法：
  python -I 工具/还原动作备份_平铺.py --zip "C:/Users/seabot/Desktop/Thunder-备份/clips-修正前-2026-12-13.zip" --yes
"""
from __future__ import annotations

import argparse
import sys
import zipfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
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
        names = [n for n in z.namelist() if n.endswith(".json")]
        print(f"备份包含 {len(names)} 个动作文件，将覆盖 {CLIPS}")
        if not args.yes:
            if input("确认还原？输入 yes 继续：").strip().lower() != "yes":
                print("已取消")
                return
        CLIPS.mkdir(parents=True, exist_ok=True)
        for n in names:
            (CLIPS / Path(n).name).write_bytes(z.read(n))
    print("还原完成")


if __name__ == "__main__":
    main()
