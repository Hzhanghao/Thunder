#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""合并 6 个代理的“翻译式单字绑定”结果，校验目标词并生成网页数据。

输入：
  工具/数据/字组1..6.txt
  工具/数据/绑定结果1..6.json
  工具/数据/词库词表.txt
输出：
  网页/js/单字绑定.js
  句库/词库/单字绑定.json
  句库/词库/单字绑定.md
  新增手语视频/待补录单字.csv
"""
from __future__ import annotations

import csv
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "工具" / "数据"

CURATED = {
    "数": "数学", "饭": "米饭", "学": "学习", "校": "学校", "院": "医院",
    "母": "妈妈", "父": "爸爸", "兄": "哥哥", "姐": "姐姐", "妹": "妹妹",
    "弟": "弟弟", "爷": "爷爷", "奶": "奶奶", "妻": "爱人", "夫": "爱人",
    "子": "孩子", "女": "女儿", "孩": "孩子",
    "世": "世界", "痛": "痛苦",
    "京": "北京", "信": "信息", "体": "身体", "国": "国家",
    "武": "武术", "术": "技艺", "对": "对着",
    "主": "主要", "作": "工作", "便": "方便", "司": "公司",
    "台": "桌子", "可": "可以", "交": "交流", "亲": "亲戚", "价": "价格",
    "同": "相同", "向": "方向", "工": "工作", "回": "回家", "开": "开始",
    "帮": "帮助", "教": "教室", "写": "写字", "读": "阅读", "关": "关系",
    "住": "居住", "接": "接受", "睡": "睡觉", "困": "累", "前": "前面",
    "停": "停止", "疼": "难受", "病": "感冒", "路": "道路",
    "岁": "年龄", "份": "部分", "古": "旧", "木": "树", "甘": "甜",
    "鲁": "山东", "齐": "一起", "呼": "叫", "称": "叫", "肥": "胖",
    "州": "城市", "耀": "光", "汉": "民族",
    "丈": "丈夫", "佛": "仿佛", "兰": "兰州", "士": "博士", "巴": "尾巴",
    "戒": "戒指", "斑": "斑马线", "昌": "南昌", "架": "吵架", "济": "经济",
    "浩": "呼和浩特", "滨": "哈尔滨", "精": "精彩", "羽": "羽毛球",
    "肩": "摩肩接踵", "萨": "拉萨", "袖": "领袖", "郑": "郑州", "馆": "宾馆",
    "驰": "驰名", "鼎": "大名鼎鼎",
}

PINYIN = {
    "件": "jian", "份": "fen", "线": "xian", "龙": "long", "山": "shan",
    "湖": "hu", "港": "gang", "王": "wang", "荣": "rong", "佛": "fo",
    "建": "jian", "架": "jia", "石": "shi", "袖": "xiu", "台": "tai",
}


def load_json(path: Path):
    if not path.exists():
        return {}
    txt = path.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"\{.*\}", txt, re.S)
    if not m:
        return {}
    try:
        return json.loads(m.group())
    except Exception:
        return {}


def main():
    words = [w.strip() for w in (DATA / "词库词表.txt").read_text(encoding="utf-8").splitlines() if w.strip()]
    word_set = set(words)
    groups = []
    for i in range(1, 7):
        chars = [c.strip() for c in (DATA / f"字组{i}.txt").read_text(encoding="utf-8").splitlines() if c.strip()]
        res = load_json(DATA / f"绑定结果{i}.json")
        groups.append((chars, res))

    bindings = {}
    items = []
    pending = []
    seen = set()
    for chars, res in groups:
        for c in chars:
            if c in seen:
                continue
            seen.add(c)
            target = None
            kind = "translation"
            if c in CURATED and CURATED[c] in word_set:
                target = CURATED[c]
                kind = "curated"
            else:
                v = res.get(c)
                if isinstance(v, str) and v.strip() and v.strip() not in ("null", "None") and v.strip() in word_set:
                    target = v.strip()
            if not target or target == c:
                pending.append({"char": c, "reason": "没有语义接近的词，或代理填了 null/无效词"})
                continue
            bindings[c] = target
            items.append({"char": c, "target": target, "kind": kind})

    # 未在代理结果中出现的字按待补录处理
    # （正常不会发生；留作兜底）
    js = [
        "// 翻译式单字绑定：单字 → 英文主要含义 → 词库中语义最接近的整词",
        f"// 生成日期 {date.today().isoformat()}；条目 {len(bindings)}",
        "export const SINGLE_CHAR_BINDINGS = Object.freeze({",
    ]
    for c, t in bindings.items():
        js.append(f"  {json.dumps(c, ensure_ascii=False)}: {json.dumps(t, ensure_ascii=False)},")
    js.append("});")
    (ROOT / "网页" / "js" / "单字绑定.js").write_text("\n".join(js) + "\n", encoding="utf-8")

    report = {
        "generated": date.today().isoformat(),
        "method": "char → primary English meaning → closest Chinese word (6-agent semantic review)",
        "totalMissing": len(seen),
        "bound": len(bindings),
        "pending": pending,
        "items": items,
    }
    (ROOT / "句库" / "词库" / "单字绑定.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")

    lines = [
        "# 翻译式单字绑定", "",
        f"- 日期：{date.today().isoformat()}",
        f"- 方法：单字 → 英文主要含义 → 词库中语义最接近的整词（6 组并行语义审核）",
        f"- 缺单字动作：{len(seen)}；已绑定：{len(bindings)}；待补录：{len(pending)}",
        "",
        "## 绑定表", "",
        "| 字 | 绑定词 | 来源 |",
        "| --- | --- | --- |",
    ]
    for it in items:
        lines.append(f"| {it['char']} | {it['target']} | {it['kind']} |")
    if pending:
        lines += ["", "## 待补录（没有语义接近的词）", "", "| 字 | 原因 |", "| --- | --- |"]
        for p in pending:
            lines.append(f"| {p['char']} | {p['reason']} |")
    (ROOT / "句库" / "词库" / "单字绑定.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    with (ROOT / "新增手语视频" / "待补录单字.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["字", "拼音", "视频文件", "分类", "备注"])
        for p in pending:
            c = p["char"]
            w.writerow([c, PINYIN.get(c, ""), f"{c}.mp4", "common", p["reason"]])

    print("total", len(seen), "bound", len(bindings), "pending", len(pending))
    print("pending:", "".join(p["char"] for p in pending))


if __name__ == "__main__":
    main()
