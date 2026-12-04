#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成「缺单字动作的字 → 相关整词」绑定表。

规则：
1. 只处理词库里出现过的汉字，且该字没有单字词条。
2. 优先使用人工校正表；否则选一个包含该字、有 3D 动作的整词。
3. 优先 common 分类、词首包含、非专有名词、双字词。
4. 无法找到合理整词的少量字跳过，并在报告中列出。

输出：
  网页/js/单字绑定.js
  句库/词库/单字绑定.json
  句库/词库/单字绑定.md
"""
from __future__ import annotations

import json
from collections import OrderedDict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FUNC = set("的了着过吗呢吧啊呀嘛哦嗯咯啦呗")
CJK = lambda c: "一" <= c <= "鿿"

# 人工校正：高频/多义字优先绑定更贴近的整词
CURATED = {
    "数": "数学", "学": "学习", "校": "学校", "院": "医院",
    "母": "妈妈", "父": "爸爸", "兄": "哥哥", "姐": "姐姐", "妹": "妹妹",
    "弟": "弟弟", "爷": "爷爷", "奶": "奶奶", "妻": "爱人", "夫": "爱人",
    "子": "孩子", "女": "女儿", "孩": "孩子",
    "京": "北京", "中": "中间", "交": "交流", "信": "信息", "体": "身体",
    "国": "国家", "力": "力量", "码": "号码", "才": "才能", "可": "可以",
    "闻": "新闻", "止": "停止", "情": "情况", "导": "导游", "语": "语言",
    "题": "问题", "桌": "桌子", "今": "今天", "明": "明天", "昨": "昨天",
    "早": "早上", "晚": "晚上", "午": "中午", "年": "今年", "月": "月亮",
    "日": "生日", "时": "时间", "分": "分钟", "号": "号码", "岁": "年龄",
    "路": "道路", "车": "汽车", "店": "商店", "乐": "快乐", "乒": "乒乓球",
    "乓": "乒乓球", "什": "什么", "么": "什么", "们": "你们", "也": "也许",
    "武": "武术", "术": "技艺", "对": "对着",
    "主": "主要", "作": "工作", "便": "方便", "司": "公司",
}

# 没有合适包含词、但有语义相近整词的字
SYNONYM = {
    "鲁": "山东", "木": "树", "齐": "一起", "呼": "叫", "称": "叫",
    "肥": "胖", "州": "城市", "甘": "甜", "耀": "光", "古": "旧",
}

# 这些字没有合适包含词，也没有语义相近整词，暂不自动绑定
SKIP = set("王荣山港吉圳庄徽昆沈津肃苏萨郑蒙藏建昌架石哈浩兰宁乌件份佛台汉湖湾线袖龙任仿伤使依促亮仓")

# 专有名词/地名，自动选择时降权，避免把「古」配到「蒙古」
PROPER_WORDS = {
    "王者荣耀", "乌鲁木齐", "哈尔滨", "呼和浩特", "石家庄", "内蒙古", "蒙古",
    "南昌", "合肥", "福建", "吉林", "北京", "南京", "上海", "广州", "深圳",
    "台北", "台湾", "香港", "澳门", "太原", "成都",
}


def main():
    main_data = json.loads((ROOT / "句库" / "词库" / "手语词库.json").read_text(encoding="utf-8"))
    supp_data = json.loads((ROOT / "句库" / "词库" / "补充词.json").read_text(encoding="utf-8"))
    raw = [w for w in main_data["words"] + supp_data.get("words", []) if w.get("available") is not False]

    # 同一个词优先取补充词版本
    info = OrderedDict()
    for w in raw:
        name = w["word"]
        if name not in info or w.get("source") == "补充词":
            info[name] = w
    words = list(info.keys())
    singles = {w for w in words if len(w) == 1}
    chars = set("".join(words))
    missing = [c for c in sorted(chars) if CJK(c) and len(c) == 1 and c not in singles and c not in FUNC]

    def cats(w):
        return set(info[w].get("categories") or [])

    def is_proper(w):
        return w in PROPER_WORDS or "place_names" in cats(w)

    def score(c, w):
        x = info[w]
        sorts = x.get("sort") if isinstance(x.get("sort"), dict) else {}
        return (
            1 if is_proper(w) else 0,
            0 if "common" in cats(w) else 1,
            0 if w.startswith(c) else 1,
            len(w),
            sorts.get("common", 9999),
            words.index(w),
        )

    bindings = OrderedDict()
    items = []
    skipped = []
    for c in missing:
        target = None
        kind = "auto"
        if c in SKIP:
            skipped.append({"char": c, "reason": "语义偏离过大"})
            continue
        if c in CURATED and CURATED[c] in info and CURATED[c] != c:
            target = CURATED[c]
            kind = "curated"
        elif c in SYNONYM and SYNONYM[c] in info:
            target = SYNONYM[c]
            kind = "synonym"
        else:
            cands = [w for w in words if len(w) > 1 and c in w and w != c and info[w].get("has3d") is not False]
            if not cands:
                skipped.append({"char": c, "reason": "没有包含该字的整词"})
                continue
            cands.sort(key=lambda w: score(c, w))
            target = cands[0]
            kind = "auto-proper" if is_proper(target) else "auto"
        bindings[c] = target
        items.append({
            "char": c,
            "target": target,
            "kind": kind,
            "targetCategories": sorted(cats(target)),
            "targetHas3d": info[target].get("has3d", True),
        })

    js_lines = [
        "// 自动生成：缺单字动作的字 → 相关整词绑定",
        f"// 生成日期：{date.today().isoformat()}；条目：{len(bindings)}；重新生成：python -I 工具/生成单字绑定.py",
        "export const SINGLE_CHAR_BINDINGS = Object.freeze({",
    ]
    for c, t in bindings.items():
        js_lines.append(f"  {json.dumps(c, ensure_ascii=False)}: {json.dumps(t, ensure_ascii=False)},")
    js_lines.append("});")
    (ROOT / "网页" / "js" / "单字绑定.js").write_text("\n".join(js_lines) + "\n", encoding="utf-8")

    report = {
        "generated": date.today().isoformat(),
        "libraryWords": len(words),
        "singleEntries": len(singles),
        "chars": len(chars),
        "missingSingles": len(missing),
        "bound": len(bindings),
        "skipped": skipped,
        "items": items,
    }
    (ROOT / "句库" / "词库" / "单字绑定.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")

    lines = [
        "# 单字绑定表", "",
        f"- 日期：{date.today().isoformat()}",
        f"- 词库：{len(words)} 个词；单字词条 {len(singles)} 个",
        f"- 词库中出现过的汉字：{len(chars)}；缺单字动作：{len(missing)}",
        f"- 已绑定：{len(bindings)}；跳过：{len(skipped)}",
        "",
        "规则：优先人工校正；否则选包含该字、有 3D 动作、common 分类、非专有名词的整词。",
        "",
        "## 人工校正（高频/多义字）", "",
        "| 字 | 绑定词 | 说明 |", "| --- | --- | --- |",
    ]
    for it in items:
        if it["kind"] == "curated":
            lines.append(f"| {it['char']} | {it['target']} | 人工校正 |")
    lines += ["", "## 自动绑定（示例）", "", "| 字 | 绑定词 | 类型 |", "| --- | --- | --- |"]
    for it in items:
        if it["kind"] in ("auto", "auto-proper"):
            lines.append(f"| {it['char']} | {it['target']} | {it['kind']} |")
    lines += ["", "## 语义替代（不含该字，但含义相近）", "", "| 字 | 替代词 |", "| --- | --- |"]
    for it in items:
        if it["kind"] == "synonym":
            lines.append(f"| {it['char']} | {it['target']} |")
    if skipped:
        lines += ["", "## 跳过", "", "| 字 | 原因 |", "| --- | --- |"]
        for s in skipped:
            lines.append(f"| {s['char']} | {s['reason']} |")
    (ROOT / "句库" / "词库" / "单字绑定.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 待补录单字清单（无合适绑定或绑定牵强）
    PINYIN = {
        "王":"wang","荣":"rong","山":"shan","港":"gang","吉":"ji","圳":"zhen","庄":"zhuang",
        "徽":"hui","昆":"kun","昌":"chang","建":"jian","架":"jia","沈":"shen","津":"jin",
        "浩":"hao","石":"shi","肃":"su","苏":"su","萨":"sa","蒙":"meng","藏":"zang","郑":"zheng",
        "乌":"wu","兰":"lan","宁":"ning","哈":"ha","件":"jian","份":"fen","佛":"fo","台":"tai",
        "汉":"han","湖":"hu","湾":"wan","线":"xian","袖":"xiu","龙":"long","任":"ren","仿":"fang",
        "伤":"shang","使":"shi","依":"yi","促":"cu","亮":"liang","仓":"cang",
    }
    import csv
    pending_path = ROOT / "新增手语视频" / "待补录单字.csv"
    with pending_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["字", "拼音", "视频文件", "分类", "备注"])
        for s0 in skipped:
            c = s0["char"]
            w.writerow([c, PINYIN.get(c, ""), f"{c}.mp4", "common", s0["reason"]])

    print("missing", len(missing), "bound", len(bindings), "skipped", len(skipped))
    print("curated", sum(1 for x in items if x["kind"] == "curated"),
          "auto", sum(1 for x in items if x["kind"] == "auto"),
          "auto-proper", sum(1 for x in items if x["kind"] == "auto-proper"))


if __name__ == "__main__":
    main()
