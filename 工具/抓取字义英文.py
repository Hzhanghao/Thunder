#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""抓取缺单字动作汉字的英文释义，缓存到 工具/数据/字义英文.json。

数据源：金山词霸 iciba getsuggest（仅取英文释义，用于本地语义匹配）。
"""
from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "工具" / "数据" / "字义英文.json"
FUNC = set("的了着过吗呢吧啊呀嘛哦嗯咯啦呗")
URL = "https://dict-mobile.iciba.com/interface/index.php"


def missing_chars():
    main = json.loads((ROOT / "句库" / "词库" / "手语词库.json").read_text(encoding="utf-8"))
    supp = json.loads((ROOT / "句库" / "词库" / "补充词.json").read_text(encoding="utf-8"))
    words = [w["word"] for w in main["words"] + supp.get("words", []) if w.get("available") is not False]
    singles = {w for w in words if len(w) == 1}
    chars = set("".join(words))
    return [c for c in sorted(chars) if len(c) == 1 and c not in singles and c not in FUNC and "一" <= c <= "鿿"]


def fetch(c, retries=3):
    for i in range(retries):
        try:
            r = requests.get(URL, params={
                "c": "word", "m": "getsuggest", "nums": 1, "is_need_mean": 1, "word": c,
            }, headers={"User-Agent": "Mozilla/5.0"}, timeout=12)
            d = r.json()
            m = (d.get("message") or [{}])[0]
            return c, {"paraphrase": m.get("paraphrase", ""), "means": m.get("means", [])}
        except Exception:
            time.sleep(0.4 * (i + 1))
    return c, None


def main():
    cache = {}
    if OUT.exists():
        cache = json.loads(OUT.read_text(encoding="utf-8"))
    todo = [c for c in missing_chars() if c not in cache or not cache[c]]
    print("待抓取", len(todo), "已有", len(cache))
    done = 0
    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = {ex.submit(fetch, c): c for c in todo}
        for fut in as_completed(futs):
            c, v = fut.result()
            if v:
                cache[c] = v
            done += 1
            if done % 50 == 0:
                OUT.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
                print("完成", done, "/", len(todo))
    OUT.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    ok = sum(1 for c in todo if cache.get(c))
    print("完成", len(todo), "成功", ok, "缓存", len(cache))


if __name__ == "__main__":
    main()
