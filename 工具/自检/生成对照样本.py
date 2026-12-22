#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从「原始（未平滑）」备份 zip 抽出 8 个手部翻滚最严重的片段，放到 工具/自检/样本/。

用途：给 工具/自检/对照.html 做「修正前 vs 修正后」的并排对照。
修正后的片段直接从 句库/手语动作/clips/ 取同名文件即可。

默认取 2026-12-08 那份**未做任何平滑**的重定向原始结果，这样「修正前」才是真正的病灶。

用法：
  python -I 工具/自检/生成对照样本.py
  python -I 工具/自检/生成对照样本.py --zip "clips-修正前-2026-12-13.zip" --out 工具/自检/样本
"""
from __future__ import annotations

import argparse
import sys
import zipfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_ZIP = Path(r"C:\Users\seabot\Desktop\Thunder-备份\clips-未平滑-2026-12-08.zip")

# 2026-12-13 实测：手部世界转角 >90°/帧 帧数最多的 8 个片段
WORST = [
    "user_4d44cc97_4d44", "user_ecb1c499_ecb1", "user_c431b50f_c431",
    "sign_language_word_00000789", "user_30a4a5c1_30a4", "user_26b41cbd_26b4",
    "user_1af5d568_1af5", "user_84932056_8493",
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", default=str(DEFAULT_ZIP))
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent / "样本"))
    ap.add_argument("--count", type=int, default=len(WORST))
    args = ap.parse_args()

    src = Path(args.zip)
    if not src.exists():
        raise SystemExit(f"找不到备份 zip：{src}")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for f in out.glob("*.json"):
        f.unlink()

    n = 0
    with zipfile.ZipFile(src) as z:
        names = {Path(x).stem: x for x in z.namelist() if x.endswith(".json")}
        for stem in WORST[:args.count]:
            entry = names.get(stem)
            if not entry:
                print("备份里没有：", stem)
                continue
            (out / f"{stem}.json").write_bytes(z.read(entry))
            n += 1
    print(f"抽出 {n} 个「修正前」片段 -> {out}")


if __name__ == "__main__":
    main()
