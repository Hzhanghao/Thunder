#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""扫描日常高频词在词库中的覆盖情况，输出缺词清单。

用法：
  python -I 工具/日常缺词扫描.py
输出：
  句库/词库/日常缺词清单.json
  句库/词库/日常缺词清单.md
  句库/词库/日常缺词补录候选.csv
"""
from __future__ import annotations

import csv
import json
import os
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FUNC = set("的了着过吗呢吧啊呀嘛哦嗯咯啦呗")
DIGITS = {"0": "零", "1": "一", "2": "二", "3": "三", "4": "四", "5": "五", "6": "六", "7": "七", "8": "八", "9": "九"}
ALIASES = {"原": "原本", "神": "神明", "启": "启动", "几": "什么"}
SYNONYMS = {
    "加": ["增加", "参加", "加班"], "原": ["原来", "原因", "原谅"],
    "动": ["动作", "运动", "活动", "感动", "激动", "动物"],
    "几": ["多少"], "启": ["开始"], "神": [],
}

WORD_SYNONYMS = {
    "老婆": ["爱人"], "老板": ["领导", "经理"], "前": ["前面"], "停": ["停止"],
    "台风": ["刮风"], "帮忙": ["帮助"], "报警": ["警察"], "急救": ["医院", "医生"],
    "火警": ["警察"], "头疼": ["感冒", "难受"], "受伤": ["医院", "医生"], "流血": ["医院", "医生"],
    "体检": ["医院", "医生"], "消毒": ["干净"], "退货": ["换"], "尺码": ["号码"],
    "市场": ["超市", "商店"], "项目": ["工作"], "文件": ["纸"], "邮件": ["电子邮件"],
    "视频": ["电影", "照片"], "面试": ["工作", "考试"], "简历": ["经历", "介绍"],
    "耳机": ["手机", "声音"], "登录": ["密码"], "Wi-Fi": ["网络"], "拍照": ["照片"],
    "语音": ["声音"], "微信": ["手机", "短信"], "难过": ["伤心", "难受"], "生气": ["脾气"],
    "困": ["累", "睡觉"], "疼": ["难受"], "怎么": ["怎么样"], "回": ["回家"], "睡": ["睡觉"],
    "帮": ["帮助"], "学": ["学习"], "教": ["教室"], "写": ["写字"], "读": ["阅读"],
    "开": ["开始", "开车"], "关": ["关系", "关心"], "住": ["居住"], "接": ["接受", "接待"],
    "恭喜": ["高兴"], "保重": ["照顾"], "馒头": ["包子"], "可乐": ["饮料"],
    "导航": ["地图"], "救命": ["帮助", "医生", "警察"], "扫码": ["手机"], "付款": ["钱"],
    "现金": ["钱"], "微信支付": ["手机"], "支付宝": ["手机"], "名字": ["姓名"],
    "路": ["道路"], "病": ["感冒", "医院"], "痛": ["难受"], "新年": ["春节"],
    "银行卡": ["钱", "号码"], "手机号": ["电话", "号码"], "岁": ["年龄"],
    "头痛": ["感冒", "难受"], "视频通话": ["电话"], "迷路": ["地图"],
}

PRIORITY = set("厕所 左 右 再见 拜拜 肉 辣 咸 筷子 勺子 扫码 二维码 付款 现金 微信支付 支付宝 迷路 加油 收据 坐 新年 平安 路 疼 病".split())

CANDIDATES = {
    "问候社交": "你好 您好 早上好 上午好 下午好 晚上好 晚安 再见 拜拜 谢谢 谢谢你 不客气 对不起 没关系 抱歉 请问 请稍等 欢迎 加油 辛苦了 生日快乐 恭喜 新年快乐 新年 平安 名字 好久不见 最近怎么样 你叫什么名字 很高兴认识你 我爱你 我想你 保重 一路平安".split(),
    "日常起居": "吃饭 喝水 睡觉 起床 上厕所 洗手 洗澡 刷牙 洗脸 穿衣服 脱衣服 上班 下班 上学 放学 回家 出门 买菜 做饭 洗碗 洗衣服 打扫 休息 帮忙 借钱 还钱 买东西 多少钱 太贵了 便宜一点 扫码 付款 现金 微信支付 支付宝 银行卡 手机号 岁 密码 手机 充电 没电 网络 地图 导航 迷路".split(),
    "饮食": "米饭 面条 饺子 包子 馒头 鸡蛋 牛奶 面包 水果 苹果 香蕉 西瓜 蔬菜 肉 鱼 辣 甜 咸 酸 好吃 不好吃 饿了 渴了 外卖 打包 买单 菜单 筷子 勺子 杯子 碗 盘子 咖啡 茶 水 啤酒 可乐".split(),
    "出行方向": "左 右 前 后 上 下 里面 外面 附近 远 近 走 路 停 过马路 红绿灯 左转 右转 直走 路口 车站 地铁站 公交站 入口 出口 出租车 公交车 高铁 火车 飞机 机场 火车站 酒店 厕所 洗手间 医院 药店 银行 邮局 派出所".split(),
    "时间天气": "现在 几点 上午 下午 中午 晚上 早上 周末 星期一 星期二 星期三 星期四 星期五 星期六 星期天 下雪 晴天 阴天 热 冷 刮风 台风 温度 摄氏度".split(),
    "家庭人物": "妈妈 爷爷 奶奶 外公 外婆 儿子 女儿 老公 老婆 男朋友 女朋友 孩子 朋友 同事 老师 学生 医生 司机 老板 邻居 同学".split(),
    "健康紧急": "救命 报警 火警 急救 不舒服 头疼 头痛 痛 疼 病 发烧 过敏 受伤 流血 看病 吃药 打针 挂号 体检 口罩 消毒".split(),
    "购物支付": "便宜 贵 打折 现金 刷卡 发票 收据 退货 换货 尺码 颜色 试穿 超市 商场 市场 快递".split(),
    "工作学习": "开会 迟到 请假 加班 项目 电脑 文件 打印 复印 邮件 电话 视频 会议 上课 下课 作业 考试 图书馆 教室 宿舍 食堂 校园 毕业 面试 简历 工资".split(),
    "科技通讯": "充电器 耳机 密码 登录 网络 Wi-Fi 蓝牙 二维码 扫码 下载 上传 拍照 录像 语音 视频通话 短信 微信".split(),
    "情绪表达": "开心 难过 生气 害怕 累 困 饿 渴 疼 舒服 不舒服 喜欢 讨厌 同意 不同意 可以 不可以 没关系".split(),
    "疑问词": "谁 哪里 为什么 怎么 什么时候 几个 哪个".split(),
    "常用动词": "是 有 没有 要 不要 想 不想 能 不能 会 不会 去 来 回 走 看 听 说 吃 喝 睡 买 卖 给 拿 做 等 找 帮 学 教 写 读 开 关 坐 站 住 用 送 接".split(),
    "地点场所": "图书馆 食堂 超市 银行 医院 学校 宿舍 教室 厕所 机场 火车站 地铁站 公交站 商场 市场 公园".split(),
    "专有名词": "南京 上海 北京 广州 深圳 东南大学 原神".split(),
}


def norm_chars(text):
    out = []
    for ch in unicodedata.normalize("NFKC", str(text)):
        if "㐀" <= ch <= "鿿":
            out.append((ch, ch))
        elif ch.isdigit():
            out.append((DIGITS[ch], ch))
        elif ch.isalpha() and ch.isascii():
            out.append((ch.lower(), ch))
    return out


def greedy(chars, by_word, max_len, reverse):
    tokens = []
    if not reverse:
        i = 0
        while i < len(chars):
            hit = None
            for L in range(min(max_len, len(chars) - i), 0, -1):
                key = "".join(c[0] for c in chars[i:i + L])
                if key in by_word:
                    hit = (key, L)
                    break
            if hit:
                tokens.append({"kind": "word", "text": "".join(c[1] for c in chars[i:i + hit[1]]), "word": hit[0], "len": hit[1]})
                i += hit[1]
            else:
                tokens.append(miss(chars[i]))
                i += 1
        return tokens
    i = len(chars) - 1
    rev = []
    while i >= 0:
        hit = None
        for L in range(min(max_len, i + 1), 0, -1):
            key = "".join(c[0] for c in chars[i - L + 1:i + 1])
            if key in by_word:
                hit = (key, L)
                break
        if hit:
            rev.append({"kind": "word", "text": "".join(c[1] for c in chars[i - hit[1] + 1:i + 1]), "word": hit[0], "len": hit[1]})
            i -= hit[1]
        else:
            rev.append(miss(chars[i]))
            i -= 1
    return list(reversed(rev))


def miss(c):
    return {"kind": "func" if c[0] in FUNC else "miss", "text": c[1], "word": c[0], "len": 1}


def metrics(tokens):
    matched = missing = words = singles = 0
    for t in tokens:
        if t["kind"] == "word":
            matched += t.get("matchLen", t["len"])
            words += 1
            if t["len"] == 1:
                singles += 1
        elif t["kind"] == "miss":
            missing += 1
    return matched, missing, words, singles


def segment(text, by_word, max_len):
    chars = norm_chars(text)
    if not chars:
        return [], 0, 0
    f = greedy(chars, by_word, max_len, False)
    b = greedy(chars, by_word, max_len, True)
    mf, mb = metrics(f), metrics(b)
    tokens = f if (mf[0], -mf[3], -mf[2]) >= (mb[0], -mb[3], -mb[2]) else b
    out = []
    for t in tokens:
        if t["kind"] == "miss" and t["text"] in ALIASES:
            target = ALIASES[t["text"]]
            if target in by_word:
                out.append({"kind": "word", "text": t["text"], "word": target, "len": t["len"], "matchLen": t["len"], "alias": True})
                continue
        out.append(t)
    matched, missing, words, singles = metrics(out)
    cov = matched / (matched + missing) if matched + missing else 0
    return out, matched, cov


def related(char, by_word, limit=4):
    out = []
    for w in by_word:
        if len(w) > 1 and char in w:
            out.append(w)
            if len(out) >= limit:
                return out
    for s in SYNONYMS.get(char, []):
        if s in by_word and s not in out:
            out.append(s)
            if len(out) >= limit:
                break
    return out


def main():
    main_data = json.loads((ROOT / "句库" / "词库" / "手语词库.json").read_text(encoding="utf-8"))
    supp_data = json.loads((ROOT / "句库" / "词库" / "补充词.json").read_text(encoding="utf-8"))
    words = list(main_data["words"]) + list(supp_data.get("words", []))
    by_word = {}
    for w in words:
        if w.get("available") is False:
            continue
        by_word.setdefault(w["word"], []).append(w)
    for arr in by_word.values():
        arr.sort(key=lambda w: (0 if w.get("source") == "补充词" else 1, w.get("variant", 0)))
    max_len = max(len(w) for w in by_word)

    rows = []
    seen = set()
    for cat, items in CANDIDATES.items():
        for word in items:
            if word in seen:
                continue
            seen.add(word)
            if word in by_word:
                rows.append({"分类": cat, "词语": word, "状态": "已有", "覆盖率": 1.0, "缺字": "", "分词": word, "词级替代": "", "建议": "", "优先": False})
                continue
            tokens, matched, cov = segment(word, by_word, max_len)
            label = " / ".join(
                (t["text"] + "→" + t["word"]) if t.get("alias") else
                (t["word"] if t["kind"] == "word" else f"[{t['text']}]")
                for t in tokens)
            missing_chars = "".join(t["text"] for t in tokens if t["kind"] == "miss")
            if matched == 0:
                status = "完全缺失"
            elif missing_chars:
                status = "部分可打"
            else:
                status = "可逐字近似"
            suggestions = []
            for ch in missing_chars:
                rel = related(ch, by_word, 3)
                if rel:
                    suggestions.append(f"{ch}→" + "/".join(rel))
            word_alts = [x for x in WORD_SYNONYMS.get(word, []) if x in by_word]
            if word_alts:
                suggestions.insert(0, "词级替代：" + "/".join(word_alts))
            rows.append({
                "分类": cat, "词语": word, "状态": status, "覆盖率": round(cov, 3),
                "缺字": missing_chars, "分词": label, "词级替代": "/".join(word_alts),
                "建议": "；".join(suggestions), "优先": word in PRIORITY,
            })

    out_dir = ROOT / "句库" / "词库"
    (out_dir / "日常缺词清单.json").write_text(
        json.dumps({"generated": "2026-11-29", "library": len(words), "items": rows}, ensure_ascii=False, indent=1),
        encoding="utf-8")

    order = {"完全缺失": 0, "部分可打": 1, "可逐字近似": 2, "已有": 3}
    missing = [r for r in rows if r["状态"] != "已有"]
    missing.sort(key=lambda r: (order[r["状态"]], list(CANDIDATES).index(r["分类"])))

    with (out_dir / "日常缺词补录候选.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["词", "拼音", "视频文件", "分类", "状态", "缺字", "建议"])
        for r in missing:
            w.writerow([r["词语"], "", f"{r['词语']}.mp4", "common", r["状态"], r["缺字"], r["建议"]])

    counts = {}
    for r in rows:
        counts[r["状态"]] = counts.get(r["状态"], 0) + 1

    lines = ["# 日常高频词缺词扫描", "", "- 日期：2026-11-29", f"- 词库：{len(words)} 条（主词库 + 补充词）", f"- 候选：{len(rows)} 个", ""]
    lines.append("| 状态 | 数量 |")
    lines.append("| --- | ---: |")
    for k in ("完全缺失", "部分可打", "可逐字近似", "已有"):
        lines.append(f"| {k} | {counts.get(k, 0)} |")
    lines.append("")

    no_alt = [r for r in missing if r["状态"] == "完全缺失" and not r["词级替代"]]
    has_alt = [r for r in missing if r["词级替代"]]
    lines += ["## 优先补录：完全缺失且无词级替代", "", "| 类别 | 词语 | 缺字 | 建议相关词 |", "| --- | --- | --- | --- |"]
    for r in no_alt:
        lines.append(f"| {r['分类']} | {r['词语']} | {r['缺字'] or '—'} | {r['建议'] or '—'} |")
    lines += ["", "## 完全缺失但有词级替代", "", "| 类别 | 词语 | 词级替代 |", "| --- | --- | --- |"]
    for r in has_alt:
        lines.append(f"| {r['分类']} | {r['词语']} | {r['词级替代']} |")
    lines.append("")

    for status in ("完全缺失", "部分可打", "可逐字近似"):
        lines.append(f"## {status}")
        lines.append("")
        lines.append("| 类别 | 词语 | 覆盖率 | 缺字 | 分词 | 词级替代 | 建议 |")
        lines.append("| --- | --- | ---: | --- | --- | --- | --- |")
        for r in [x for x in missing if x["状态"] == status]:
            lines.append(f"| {r['分类']} | {r['词语']} | {round(r['覆盖率']*100)}% | {r['缺字'] or '—'} | {r['分词']} | {r['词级替代'] or '—'} | {r['建议'] or '—'} |")
        lines.append("")

    priority = [r for r in missing if r["优先"]]
    if priority:
        with (out_dir / "日常缺词优先补录.csv").open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["词", "拼音", "视频文件", "分类", "状态", "缺字", "建议"])
            for r in priority:
                w.writerow([r["词语"], "", f"{r['词语']}.mp4", "common", r["状态"], r["缺字"], r["建议"]])
    (out_dir / "日常缺词清单.md").write_text("\n".join(lines), encoding="utf-8")

    print("候选", len(rows), "状态", counts)
    for status in ("完全缺失", "部分可打", "可逐字近似"):
        items = [r["词语"] for r in missing if r["状态"] == status]
        print(status, len(items), "：", "、".join(items[:30]))
    print("输出", out_dir)


if __name__ == "__main__":
    main()
