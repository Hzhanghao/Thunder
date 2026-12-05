#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通过 adb 操控「手语翻译官」beta 页面，批量生成缺词手语视频并下载。

前置：
  - 手机开启 USB 调试并授权；
  - 已安装并启用 ADBKeyboard（用于 adb 输入中文）；
  - App 已登录/能正常使用「手语视频生成」页面。

用法（Thunder 根目录）：
  python -I 工具/批量生成手语视频.py --limit 3
  python -I 工具/批量生成手语视频.py
"""
from __future__ import annotations

import argparse
import csv
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ADB = r"C:/Users/seabot/AppData/Local/Temp/adb/platform-tools/adb.exe"
CDN = "https://photo-storage-bj.vivo.com.cn/ai-avatar/{}.mp4"

# 该机型（1272x2800）上的固定坐标
XY_INPUT = (636, 600)
XY_GENERATE = (636, 1330)
XY_CLEAR = (1070, 1044)


def adb(adb_path: str, *args: str, timeout=30) -> str:
    r = subprocess.run([adb_path, *args], capture_output=True, text=True, timeout=timeout,
                       encoding="utf-8", errors="replace")
    return r.stdout or ""


def shell(adb_path: str, cmd: str, timeout=30) -> str:
    return adb(adb_path, "shell", cmd, timeout=timeout)


def dump_ui(adb_path: str) -> str:
    shell(adb_path, "uiautomator dump /sdcard/ui.xml")
    return shell(adb_path, "cat /sdcard/ui.xml")


def find_bounds(xml: str, label: str):
    """在界面 XML 里找包含 label 的节点，返回其中心坐标。"""
    for m in re.finditer(r'<node[^>]*>', xml):
        node = m.group(0)
        if f'text="{label}"' not in node and f'content-desc="{label}"' not in node:
            continue
        b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', node)
        if b:
            x1, y1, x2, y2 = map(int, b.groups())
            return (x1 + x2) // 2, (y1 + y2) // 2
    return None


def tap(adb_path: str, xy):
    adb(adb_path, "shell", "input", "tap", str(xy[0]), str(xy[1]))


def input_text(adb_path: str, text: str):
    adb(adb_path, "shell", "am", "broadcast", "-a", "ADB_CLEAR_TEXT")
    time.sleep(0.3)
    adb(adb_path, "shell", "am", "broadcast", "-a", "ADB_INPUT_TEXT", "--es", "msg", text)


def on_input_page(adb_path: str) -> bool:
    xml = dump_ui(adb_path)
    return "sign_video_input_et" in xml


def ensure_input_page(adb_path: str):
    for _ in range(3):
        if on_input_page(adb_path):
            return True
        shell(adb_path, "input keyevent 4")
        time.sleep(1.0)
    return False


def wait_video_id(adb_path: str, timeout=25):
    start = time.time()
    while time.time() - start < timeout:
        out = adb(adb_path, "logcat", "-d", "-s", "_V_VA11Y-VCodeReportUtil", timeout=20)
        ids = re.findall(r"video_id=([0-9a-f]{32})", out)
        if ids:
            return ids[-1]
        time.sleep(1.0)
    return None


def download(video_id: str, dst: Path) -> bool:
    url = CDN.format(video_id)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r, dst.open("wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
        return dst.stat().st_size > 1000
    except Exception as e:
        print("  下载失败:", e)
        if dst.exists():
            dst.unlink()
        return False


def generate_one(adb_path: str, word: str, dst: Path) -> str:
    if not ensure_input_page(adb_path):
        return "不在输入页"
    tap(adb_path, XY_INPUT)
    time.sleep(0.4)
    input_text(adb_path, word)
    time.sleep(0.6)
    adb(adb_path, "logcat", "-c")
    tap(adb_path, XY_GENERATE)
    # 校验弹窗可能延迟出现：轮询最多 10 秒，见到「跳过校验」就点，见到结果页就停
    for _ in range(10):
        time.sleep(1.0)
        xml = dump_ui(adb_path)
        if "跳过校验" in xml:
            xy = find_bounds(xml, "跳过校验")
            if xy:
                tap(adb_path, xy)
            continue
        if "生成结果" in xml or "重新编辑" in xml:
            break
        if "已达上限" in xml or ("上限" in xml and "次数" in xml):
            return "额度上限"

    vid = wait_video_id(adb_path, timeout=25)
    if not vid:
        xml = dump_ui(adb_path)
        if "上限" in xml or "额度" in xml or "次数" in xml:
            return "额度上限"
        return "未生成"
    if not download(vid, dst):
        time.sleep(2.0)
        if not download(vid, dst):
            return "服务器失败"
    return f"ok {vid}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--adb", default=DEFAULT_ADB)
    ap.add_argument("--manifest", default=str(ROOT / "新增手语视频" / "待生成词表.csv"))
    ap.add_argument("--out", default=str(ROOT / "新增手语视频"))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--only", default="", help="只跑指定词，逗号分隔")
    ap.add_argument("--skip-existing", action="store_true", default=True)
    args = ap.parse_args()

    rows = list(csv.DictReader(Path(args.manifest).open(encoding="utf-8-sig", newline="")))
    words = [r["词"].strip() for r in rows if (r.get("词") or "").strip()]
    if args.only:
        wanted = [w.strip() for w in args.only.split(",") if w.strip()]
        words = [w for w in wanted if w in words] or wanted
    if args.limit:
        words = words[: args.limit]
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = out_dir / "生成记录.csv"
    done = {}
    if log_path.exists():
        for r in csv.DictReader(log_path.open(encoding="utf-8-sig", newline="")):
            done[r["词"]] = r["状态"]
    log_f = log_path.open("a", encoding="utf-8-sig", newline="")
    log_w = csv.writer(log_f)
    if log_path.stat().st_size == 0:
        log_w.writerow(["词", "状态", "时间"])

    ok = fail = skip = 0
    consec_fail = 0
    for i, word in enumerate(words, 1):
        dst = out_dir / f"{word}.mp4"
        if dst.exists() and dst.stat().st_size > 1000:
            skip += 1
            continue
        print(f"[{i}/{len(words)}] {word} ...", flush=True)
        try:
            status = generate_one(args.adb, word, dst)
        except Exception as e:
            status = f"异常 {e}"
        print("   ", status, flush=True)
        log_w.writerow([word, status, time.strftime("%Y-%m-%d %H:%M:%S")])
        log_f.flush()
        if status.startswith("ok"):
            ok += 1
            consec_fail = 0
        elif status == "额度上限":
            print("触发额度上限，停止。清零后可重新运行本脚本继续。")
            break
        else:
            fail += 1
            # 服务器明确失败（result=0）不计入熔断，避免几个生僻字就中止整批
            if status != "服务器失败":
                consec_fail += 1
            if consec_fail >= 3:
                print("连续 3 个词没有生成结果，可能是额度上限或 App 状态异常，先停止。")
                break
        ensure_input_page(args.adb)

    print(f"\n完成：成功 {ok}，跳过 {skip}，失败 {fail}")
    print("下一步：python -I 工具/批量新增手语词.py --manifest 新增手语视频/待生成词表.csv")


if __name__ == "__main__":
    main()
