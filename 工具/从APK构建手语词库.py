#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从「手语翻译官」APK 的已解包 assets 构建 Thunder 可用的手语词库。

用法（在 Thunder 根目录运行）：
  python -I 工具/从APK构建手语词库.py \
      --apk-dir "C:/Users/seabot/Desktop/SEU AIC/_apk_extract" \
      --out-dir "C:/Users/seabot/Desktop/Thunder" \
      --download

输入：<apk-dir>/assets/vocalbulary/*.json、assets/hear_common_word.txt
输出：句库/词库/手语词库.json
      素材/手语词库/sign_language_word_XXXXXXXX.mp4
      句库/词库/视频下载清单.json
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import re
import sys
import unicodedata
from collections import Counter, OrderedDict

import requests

CATEGORY_NAMES = OrderedDict([
    ("common", "通用常用词"),
    ("comminicate", "沟通用语"),
    ("digital_metering", "数字与计量"),
    ("direction", "方向方位"),
    ("food", "食物饮食"),
    ("natural_landscape", "自然景观"),
    ("place_names", "地名"),
    ("place", "场所地点"),
    ("profession", "职业身份"),
    ("relationship", "亲属关系"),
    ("season", "季节天气"),
    ("time", "时间"),
    ("traffic", "交通出行"),
])

# dex 中实际加载的 9 个分类；其余 4 个是包内未引用的完整素材，仍然保留
APP_REFERENCED = {"common", "digital_metering", "food", "natural_landscape",
                  "place", "profession", "relationship", "time", "traffic"}

CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
VARIANT_RE = re.compile(r"([%s])$" % CIRCLED)
VIDEO_RE = re.compile(r"(sign_language_word_\d+\.mp4)$")
CJK_RE = re.compile(r"[\u3400-\u9fff]")


def clean_id(raw: str) -> str:
    return raw.strip().lstrip("'").strip()


def split_variant(word: str):
    word = word.strip()
    m = VARIANT_RE.search(word)
    if not m:
        return word, 0
    return word[: m.start()].strip(), CIRCLED.index(m.group(1)) + 1


def fold_pinyin(raw: str) -> str:
    s = unicodedata.normalize("NFD", raw or "")
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.lower().replace("ü", "v").replace("u:", "v")
    s = re.sub(r"[^a-z]", "", s)
    return s


def load_vocabulary(apk_dir: str):
    vocab_dir = os.path.join(apk_dir, "assets", "vocalbulary")
    if not os.path.isdir(vocab_dir):
        raise SystemExit("找不到 assets/vocalbulary，请检查 --apk-dir")

    entries = []
    for fn in sorted(os.listdir(vocab_dir)):
        if not fn.endswith(".json"):
            continue
        key = fn.replace("_sign_language_word.json", "")
        path = os.path.join(vocab_dir, fn)
        with open(path, encoding="utf-8") as f:
            rows = json.load(f)
        if not isinstance(rows, list):
            continue
        for row in rows:
            word_raw = str(row.get("word", "")).strip()
            url = str(row.get("url", "")).strip()
            m = VIDEO_RE.search(url)
            if not word_raw or not m:
                continue
            word, variant = split_variant(word_raw)
            if not word:
                continue
            entries.append({
                "id": clean_id(str(row.get("id", ""))),
                "word": word,
                "raw": word_raw,
                "variant": variant,
                "pinyin": fold_pinyin(str(row.get("pinyin", ""))),
                "pinyinRaw": str(row.get("pinyin", "")).strip(),
                "sort": row.get("sort"),
                "url": url,
                "video": m.group(1),
                "category": key,
            })
    return entries


def merge_entries(entries):
    """同一 (word, raw, variant, video) 可能出现在多个分类：合并分类，保留首条排序。"""
    merged = OrderedDict()
    for e in entries:
        k = (e["word"], e["raw"], e["variant"], e["video"])
        if k not in merged:
            merged[k] = dict(e, categories=[e["category"]], sorts={e["category"]: e["sort"]})
        else:
            cur = merged[k]
            if e["category"] not in cur["categories"]:
                cur["categories"].append(e["category"])
            cur["sorts"].setdefault(e["category"], e["sort"])
            # 同一视频在不同分类里拼音可能一条残缺（如 抱歉：bao / baoqian），取更完整的
            if len(e["pinyin"]) > len(cur["pinyin"]):
                cur["pinyin"], cur["pinyinRaw"], cur["id"] = e["pinyin"], e["pinyinRaw"], e["id"]
    return list(merged.values())


def load_common_phrases(apk_dir: str):
    out = []
    for fn, source in [("hear_common_word.txt", "听障用户常用语"),
                       ("hear_avatar_common_word.txt", "数字人常用语")]:
        path = os.path.join(apk_dir, "assets", fn)
        if not os.path.exists(path):
            continue
        text = open(path, encoding="utf-8", errors="replace").read()
        for m in re.finditer(r'"content"\s*:\s*(.+?)\s*,\s*"createTime"', text, re.S):
            content = m.group(1).strip().strip('"')
            if content:
                out.append({"text": content, "source": source})
    return out


def build_dataset(apk_dir: str, out_dir: str):
    raw = load_vocabulary(apk_dir)
    merged = merge_entries(raw)
    words = []
    for e in merged:
        cats = [c for c in CATEGORY_NAMES if c in e["categories"]]
        words.append({
            "id": e["id"],
            "word": e["word"],
            "raw": e["raw"],
            "variant": e["variant"],
            "pinyin": e["pinyin"],
            "pinyinRaw": e["pinyinRaw"],
            "categories": cats,
            "url": e["url"],
            "video": e["video"],
            "clip": "素材/手语词库/" + e["video"],
            "sort": e["sorts"],
        })
    # 排序：分类顺序、分类内 sort、拼音、词
    cat_order = {c: i for i, c in enumerate(CATEGORY_NAMES)}

    def sort_key(w):
        c0 = w["categories"][0] if w["categories"] else "common"
        return (cat_order.get(c0, 999), (w["sort"].get(c0) if isinstance(w["sort"].get(c0), int) else 9999),
                w["pinyin"], w["word"], w["variant"])
    words.sort(key=sort_key)

    counts = Counter(w["category"] if False else c for w in words for c in w["categories"])
    categories = []
    for key, name in CATEGORY_NAMES.items():
        categories.append({
            "key": key, "name": name,
            "count": counts.get(key, 0),
            "referencedInApp": key in APP_REFERENCED,
        })

    videos = OrderedDict((w["video"], w["url"]) for w in words)

    # 下载清单/剪辑点已存在时，把可用状态与时长写回词条，网页端可直接跳过失效视频
    manifest_path = os.path.join(out_dir, "句库", "词库", "视频下载清单.json")
    trim_path = os.path.join(out_dir, "句库", "词库", "视频剪辑点.json")
    status = {}
    if os.path.exists(manifest_path):
        with open(manifest_path, encoding="utf-8") as f:
            status = {it["video"]: it["status"] for it in json.load(f).get("items", [])}
    trims = {}
    if os.path.exists(trim_path):
        with open(trim_path, encoding="utf-8") as f:
            trims = json.load(f)
    clip_dir = os.path.join(out_dir, "句库", "手语动作", "clips")
    for w in words:
        w["available"] = status.get(w["video"]) in ("ok", "cached") if status else True
        clip_name = os.path.splitext(w["video"])[0] + ".json"
        w["has3d"] = os.path.exists(os.path.join(clip_dir, clip_name))
        if w["video"] in trims:
            w["duration"] = trims[w["video"]]["duration"]
            w["start"] = trims[w["video"]]["start"]
            w["end"] = trims[w["video"]]["end"]

    dataset = {
        "version": 1,
        "generated": "2026-11-29",
        "source": {
            "app": "手语翻译官",
            "package": "vivo AI 数字人手语（从 base.apk 提取）",
            "assets": "assets/vocalbulary/*_sign_language_word.json",
            "note": "词表为本地词→手语视频映射；整句连续手语由 vivo 云端 WebSocket 合成，"
                    "APK 内不含可离线复用的骨骼动作数据。",
            "cloud": {
                "synthesis": "wss://ai-avatar.vivo.com.cn/v1/sign_synthesis",
                "recognition": "wss://ai-avatar.vivo.com.cn/v1/sign_recognition",
            },
        },
        "stats": {
            "rawEntries": len(raw),
            "entries": len(words),
            "uniqueWords": len({w["word"] for w in words}),
            "uniqueVideos": len(videos),
            "availableVideos": len({w["video"] for w in words if w.get("available", True)}),
            "clips3d": len({w["video"] for w in words if w.get("has3d")}),
            "categories": len(categories),
            "commonPhrases": 0,
        },
        "categories": categories,
        "words": words,
        "commonPhrases": [],
        "matching": {
            "method": "greedy-longest-match",
            "description": "按词长从长到短做最长匹配；未命中的字符单独标出。多版本词（①/②）默认取第一个，可手动切换。",
            "stripPunctuation": True,
            "functionWordsNote": "的/了/吗/呢 等虚词通常不单独打手语，匹配不到时会标为「跳过」。",
        },
    }
    dataset["commonPhrases"] = load_common_phrases(apk_dir)
    dataset["stats"]["commonPhrases"] = len(dataset["commonPhrases"])
    return dataset, videos


def download_all(videos, out_dir, workers=16, retries=3):
    video_dir = os.path.join(out_dir, "素材", "手语词库")
    os.makedirs(video_dir, exist_ok=True)
    items = list(videos.items())
    session = requests.Session()
    session.headers.update({"User-Agent": "Mozilla/5.0 Thunder-dataset/1.0"})

    def fetch(item):
        name, url = item
        path = os.path.join(video_dir, name)
        if os.path.exists(path) and os.path.getsize(path) > 0:
            return {"video": name, "url": url, "bytes": os.path.getsize(path), "status": "cached"}
        last = ""
        for _ in range(retries):
            try:
                r = session.get(url, timeout=30)
                if r.status_code == 200 and len(r.content) > 1000:
                    tmp = path + ".part"
                    with open(tmp, "wb") as f:
                        f.write(r.content)
                    os.replace(tmp, path)
                    return {"video": name, "url": url, "bytes": len(r.content), "status": "ok"}
                last = "HTTP %s / %d bytes" % (r.status_code, len(r.content))
            except Exception as e:  # noqa: BLE001
                last = repr(e)
        return {"video": name, "url": url, "bytes": 0, "status": "fail", "error": last}

    done = 0
    results = []
    with cf.ThreadPoolExecutor(max_workers=workers) as ex:
        for res in ex.map(fetch, items):
            done += 1
            results.append(res)
            if done % 100 == 0 or done == len(items):
                ok = sum(1 for x in results if x["status"] in ("ok", "cached"))
                sys.stdout.write("\r下载 %d/%d  成功 %d" % (done, len(items), ok))
                sys.stdout.flush()
    sys.stdout.write("\n")
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apk-dir", required=True, help="解包后的 APK 目录（含 assets/）")
    ap.add_argument("--out-dir", required=True, help="Thunder 根目录")
    ap.add_argument("--download", action="store_true", help="下载全部手语视频到 素材/手语词库")
    ap.add_argument("--workers", type=int, default=16)
    args = ap.parse_args()

    dataset, videos = build_dataset(args.apk_dir, args.out_dir)
    out_json_dir = os.path.join(args.out_dir, "句库", "词库")
    os.makedirs(out_json_dir, exist_ok=True)
    out_json = os.path.join(out_json_dir, "手语词库.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(dataset, f, ensure_ascii=False, indent=1)
    print("词库已写入:", out_json)
    print("统计:", json.dumps(dataset["stats"], ensure_ascii=False))

    if args.download:
        results = download_all(videos, args.out_dir, workers=args.workers)
        manifest = {
            "generated": dataset["generated"],
            "total": len(results),
            "ok": sum(1 for r in results if r["status"] in ("ok", "cached")),
            "fail": sum(1 for r in results if r["status"] == "fail"),
            "bytes": sum(r["bytes"] for r in results),
            "items": results,
        }
        mpath = os.path.join(out_json_dir, "视频下载清单.json")
        with open(mpath, "w", encoding="utf-8") as f:
            json.dump(manifest, f, ensure_ascii=False, indent=1)
        print("下载完成: ok=%d fail=%d bytes=%.1f MB" % (
            manifest["ok"], manifest["fail"], manifest["bytes"] / 1048576))
        print("清单:", mpath)
        for r in results:
            if r["status"] == "fail":
                print("失败:", r["video"], r.get("error"))


if __name__ == "__main__":
    main()
