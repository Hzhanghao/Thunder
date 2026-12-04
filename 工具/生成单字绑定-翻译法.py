#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""翻译式单字绑定：中文单字 → 英文释义 → 词库中语义最接近的中文整词。

数据源：CC-CEDICT（MDBG，CC BY-SA 4.0）。用法：
  python -I 工具/生成单字绑定-翻译法.py
输出：
  网页/js/单字绑定.js
  句库/词库/单字绑定.json
  句库/词库/单字绑定.md
  新增手语视频/待补录单字.csv
"""
from __future__ import annotations

import csv
import gzip
import json
import re
from collections import OrderedDict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CEDICT = ROOT / "工具" / "数据" / "cedict.txt.gz"
ENTRY = re.compile(r"^(\S+)\s+(\S+)\s+\[([^\]]*)\]\s+/(.*)/$")
FUNC = set("的了着过吗呢吧啊呀嘛哦嗯咯啦呗")

# 人工校正：用户明确示例、亲属称谓、少量多义/专有字
CURATED = {
    "数": "数学", "饭": "米饭", "学": "学习", "校": "学校", "院": "医院",
    "母": "妈妈", "父": "爸爸", "兄": "哥哥", "姐": "姐姐", "妹": "妹妹",
    "弟": "弟弟", "爷": "爷爷", "奶": "奶奶", "妻": "爱人", "夫": "爱人",
    "子": "孩子", "女": "女儿", "孩": "孩子",
    "京": "北京", "信": "信息", "体": "身体", "国": "国家",
    "武": "武术", "术": "技艺", "对": "对着",
    "主": "主要", "作": "工作", "便": "方便", "司": "公司",
    "古": "旧", "木": "树", "甘": "甜", "鲁": "山东", "齐": "一起",
    "呼": "叫", "称": "叫", "肥": "胖", "州": "城市", "耀": "光", "汉": "民族",
    "台": "桌子", "可": "可以", "交": "交流", "亲": "亲戚", "价": "价格",
    "同": "相同", "向": "方向", "工": "工作", "回": "回家", "开": "开始",
    "帮": "帮助", "教": "教室", "写": "写字", "读": "阅读", "关": "关系",
    "住": "居住", "接": "接受", "睡": "睡觉", "困": "累", "前": "前面",
    "停": "停止", "痛": "难受", "疼": "难受", "病": "感冒", "路": "道路",
    "岁": "年龄", "份": "部分",
}

SKIP = {
    "件": "量词，无独立实义",
    "港": "港口/海港缺失，候选易误配",
    "王": "国王/君主缺失，候选易误配",
    "荣": "荣耀/光荣缺失，候选易误配",
    "佛": "佛教/佛像缺失，候选易误配",
    "山": "山/山脉缺失，候选只有地名",
    "湖": "湖/湖泊缺失，候选只有地名",
    "线": "线/线路缺失，候选只有斑马线",
    "龙": "龙/龙年缺失，候选易误配",
}

PROPER_WORDS = {
    "王者荣耀", "乌鲁木齐", "哈尔滨", "呼和浩特", "石家庄", "内蒙古", "蒙古",
    "南昌", "合肥", "福建", "吉林", "北京", "南京", "上海", "广州", "深圳",
    "台北", "台湾", "香港", "澳门", "太原", "成都",
}
STOP = set("""
a an the to of in on at for from by with and or be is are was were been being
this that these those it its as etc cl classifier class measure word mw lit fig
coll colloq old var variant surname abbr abbreviation also see used
one thing things sth sb person people place time way kind type form make do does did
go goes went come get put take have has had can may must will would able often usually
""".split())

GENERIC = set("""
thing things person people place time way kind type form part head line point state
long short high low big small old new good bad one first last name word letter number
make do go come get put take have use used will would able can may must often usually over
""".split())


def stem(w):
    w = w.lower()
    if len(w) > 4 and w.endswith("ies"):
        w = w[:-3] + "y"
    elif len(w) > 4 and w.endswith("ing"):
        w = w[:-3]
    elif len(w) > 4 and w.endswith("ed"):
        w = w[:-2]
    elif len(w) > 3 and w.endswith("es"):
        w = w[:-2]
    elif len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        w = w[:-1]
    return w


def tokens(glosses):
    out = set()
    for g in glosses:
        # 去掉 [pinyin]、CL: 量词说明、括号注释；只保留小写英文词，自动排除专有名词
        g = re.sub(r"\[[^\]]*\]", " ", g)
        g = re.sub(r"CL:[^/]*", " ", g)
        g = re.sub(r"\([^)]*\)", " ", g)
        for raw in re.findall(r"(?<![A-Za-z])[a-z][a-z'-]*(?![A-Za-z])", g):
            for w in raw.split("-"):
                if not w or w in STOP or len(w) < 2:
                    continue
                out.add(stem(w))
    return out


def load_cedict():
    single = {}
    multi = {}
    with gzip.open(CEDICT, "rt", encoding="utf-8") as f:
        for line in f:
            if line.startswith("#"):
                continue
            m = ENTRY.match(line.strip())
            if not m:
                continue
            _trad, simp, _py, gloss = m.groups()
            parts = [p for p in gloss.split("/") if p]
            if len(simp) == 1:
                single.setdefault(simp, []).append(parts)
            else:
                multi.setdefault(simp, []).append(parts)
    return single, multi


def main():
    main_data = json.loads((ROOT / "句库" / "词库" / "手语词库.json").read_text(encoding="utf-8"))
    supp_data = json.loads((ROOT / "句库" / "词库" / "补充词.json").read_text(encoding="utf-8"))
    raw = [w for w in main_data["words"] + supp_data.get("words", []) if w.get("available") is not False]
    info = OrderedDict()
    for w in raw:
        if w["word"] not in info or w.get("source") == "补充词":
            info[w["word"]] = w
    words = list(info.keys())
    singles = {w for w in words if len(w) == 1}
    chars = set("".join(words))
    missing = [c for c in sorted(chars) if len(c) == 1 and c not in singles and c not in FUNC and "一" <= c <= "鿿"]

    single_gloss, multi_gloss = load_cedict()

    def cats(w):
        return set(info[w].get("categories") or [])

    def is_proper(w):
        return w in PROPER_WORDS or "place_names" in cats(w)

    # 预计算词库整词的英文 token
    word_tokens = {}
    for w in words:
        if len(w) > 1 and w in multi_gloss:
            word_tokens[w] = tokens([p for entry in multi_gloss[w] for p in entry])
    for w in CURATED.values():
        if w in info and w not in word_tokens and w in multi_gloss:
            word_tokens[w] = tokens([p for entry in multi_gloss[w] for p in entry])

    iciba = json.loads((ROOT / "工具" / "数据" / "字义英文.json").read_text(encoding="utf-8"))

    def clean_term(t):
        t = re.sub(r"（[^）]*）", " ", t)
        t = re.sub(r"\([^)]*\)", " ", t)
        t = re.sub(r"\[[^\]]*\]", " ", t)
        t = re.sub(r"\s+", " ", t).strip(" ;,.")
        if not t or len(t) > 55:
            return None
        low = t.lower()
        if any(k in low for k in ("surname", "short for", "pertaining to", "chinese system", "the unit of", "nationality")):
            return None
        if t[0].isupper():
            return None
        return t

    def char_terms(c):
        d = iciba.get(c) or {}
        raw = []
        for part in d.get("means") or []:
            raw.extend(part.get("means") or [])
        raw.extend((d.get("paraphrase") or "").split(";"))
        out = []
        seen = set()
        for t in raw:
            t = clean_term(t)
            if not t:
                continue
            key = t.lower()
            if key in seen:
                continue
            seen.add(key)
            out.append(t)
            if len(out) >= 8:
                break
        return out

    cur_terms = {c: [tokens([t]) for t in char_terms(c)] for c in missing}

    bindings = OrderedDict()
    items = []
    skipped = []
    for c in missing:
        if c in SKIP:
            skipped.append({"char": c, "reason": SKIP[c]})
            continue
        if c in CURATED and CURATED[c] in info:
            target = CURATED[c]
            bindings[c] = target
            items.append({"char": c, "target": target, "kind": "curated", "gloss": "",
                          "score": None, "categories": sorted(cats(target))})
            continue
        term_sets = cur_terms.get(c) or []
        if not term_sets:
            skipped.append({"char": c, "reason": "没有可用的英文释义"})
            continue
        best = None
        best_key = None
        for w, wt in word_tokens.items():
            if w == c or info[w].get("has3d") is False or is_proper(w):
                continue
            score = 0
            matched = 0
            hit = set()
            for i, tt in enumerate(term_sets):
                ov = tt & wt
                non = ov - GENERIC
                if not non:
                    continue
                matched += 1
                score += 10 + (8 if i == 0 else 6 if i == 1 else 0) + min(len(non), 3) * 2
                hit |= non
            if matched == 0:
                continue
            key = (
                -score,
                -matched,
                0 if "common" in cats(w) else 1,
                0 if w.startswith(c) else 1,
                len(w),
                words.index(w),
            )
            if best_key is None or key < best_key:
                best_key, best = key, (w, hit)
        if not best:
            skipped.append({"char": c, "reason": "主要英文含义与词库整词没有语义重叠，或候选只有专有名词"})
            continue
        target, overlap = best
        bindings[c] = target
        items.append({
            "char": c,
            "target": target,
            "kind": "translation",
            "gloss": " / ".join(sorted(overlap)),
            "score": len(overlap),
            "categories": sorted(cats(target)),
        })

    js = [
        "// 自动生成：单字 → 英文释义 → 语义最接近的中文整词",
        f"// 数据源 CC-CEDICT (MDBG)；生成日期 {date.today().isoformat()}；条目 {len(bindings)}",
        "export const SINGLE_CHAR_BINDINGS = Object.freeze({",
    ]
    for c, t in bindings.items():
        js.append(f"  {json.dumps(c, ensure_ascii=False)}: {json.dumps(t, ensure_ascii=False)},")
    js.append("});")
    (ROOT / "网页" / "js" / "单字绑定.js").write_text("\n".join(js) + "\n", encoding="utf-8")

    report = {
        "generated": date.today().isoformat(),
        "source": "CC-CEDICT (MDBG), CC BY-SA 4.0",
        "missingSingles": len(missing),
        "bound": len(bindings),
        "skipped": skipped,
        "items": items,
    }
    (ROOT / "句库" / "词库" / "单字绑定.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")

    lines = [
        "# 翻译式单字绑定", "",
        f"- 日期：{date.today().isoformat()}",
        f"- 数据源：CC-CEDICT（MDBG，CC BY-SA 4.0）",
        f"- 缺单字动作：{len(missing)}；已绑定：{len(bindings)}；待补录：{len(skipped)}",
        "",
        "方法：单字英文释义 → 与词库整词的英文释义做 token 重叠匹配；优先 primary 释义、common 分类、非专有名词。",
        "",
        "## 绑定表", "",
        "| 字 | 英文重叠 | 绑定词 | 类型 |",
        "| --- | --- | --- | --- |",
    ]
    for it in items:
        lines.append(f"| {it['char']} | {it['gloss'] or '人工校正'} | {it['target']} | {it['kind']} |")
    if skipped:
        lines += ["", "## 待补录（没有合适语义重叠）", "", "| 字 | 原因 |", "| --- | --- |"]
        for s in skipped:
            lines.append(f"| {s['char']} | {s['reason']} |")
    (ROOT / "句库" / "词库" / "单字绑定.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    PINYIN = {}
    with (ROOT / "新增手语视频" / "待补录单字.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["字", "拼音", "视频文件", "分类", "备注"])
        for s in skipped:
            c = s["char"]
            w.writerow([c, PINYIN.get(c, ""), f"{c}.mp4", "common", s["reason"]])

    print("missing", len(missing), "bound", len(bindings), "skipped", len(skipped))
    print("curated", sum(1 for x in items if x["kind"] == "curated"),
          "translation", sum(1 for x in items if x["kind"] == "translation"))


if __name__ == "__main__":
    main()
