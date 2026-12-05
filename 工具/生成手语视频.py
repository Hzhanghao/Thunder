#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""调用「手语翻译官」新版的 beta 文字转手语视频接口，批量生成缺词视频。

仅供本人在自己的设备/账号上、为个人教学研究少量生成；请遵守应用服务条款，
不要批量转售或公开再分发生成结果。

用法（Thunder 根目录）：
  python -I 工具/生成手语视频.py --vaid <你的设备vaid> --limit 3
  python -I 工具/生成手语视频.py --vaid <你的设备vaid>

输入：新增手语视频/待生成词表.csv 的「词」列
输出：新增手语视频/<词>.mp4，可直接交给 工具/批量新增手语词.py
"""
from __future__ import annotations

import argparse
import csv
import json
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE_URL = "https://ai-avatar.vivo.com.cn"
PKG = "com.vivo.accessibility.avatar"
UA = "okhttp/4.12.0"


def base_info(vaid: str) -> dict:
    return {
        "appId": PKG, "pkgName": PKG, "vaid": vaid, "brand": "vivo",
        "productId": "PD2005", "emmcid": "", "timestamp": int(time.time() * 1000),
        "versionCode": 13000000, "versionName": "1.3.0.0",
    }


def request(method: str, path: str, body: dict | None = None) -> dict:
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    req = urllib.request.Request(BASE_URL + path, data=data, method=method)
    req.add_header("Content-Type", "application/json; charset=utf-8")
    req.add_header("User-Agent", UA)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:500]
        raise SystemExit(f"HTTP {e.code} {path}: {detail}")


def submit(vaid: str, text: str) -> dict:
    body = {
        "base": base_info(vaid),
        "text": text,
        "width": 720,
        "height": 830,
        "subtitleMode": 0,
        "dedupMode": 0,
        "forceTranslate": True,
    }
    return request("POST", "/v1/sign/paragraph/submit", body)


def wait_task(vaid: str, task_id: str, timeout_s: int = 600) -> dict:
    start = time.time()
    interval = 3.0
    while time.time() - start < timeout_s:
        time.sleep(interval)
        resp = request("GET", f"/v1/sign/paragraph/status?taskId={task_id}&vaid={vaid}")
        data = resp.get("data") or {}
        status = str(data.get("status", "")).upper()
        print(f"  {status or '?'} {data.get('progress', '')}%")
        if status in ("SUCCESS", "COMPLETED", "COMPLETED_UNVIEWED", "COMPLETED_VIEWED"):
            return data
        if status in ("FAILED", "TIMEOUT", "CANCELLED"):
            raise SystemExit(f"任务失败：{data.get('errorMsg') or status}")
        interval = min(interval * 1.2, 10.0)
    raise SystemExit("轮询超时")


def download(url: str, dst: Path):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r, dst.open("wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vaid", required=True, help="App 内可查的设备 vaid")
    ap.add_argument("--manifest", default=str(ROOT / "新增手语视频" / "待生成词表.csv"))
    ap.add_argument("--out", default=str(ROOT / "新增手语视频"))
    ap.add_argument("--limit", type=int, default=0, help="只做前 N 个，用于测试")
    ap.add_argument("--skip-existing", action="store_true", default=True)
    args = ap.parse_args()

    rows = list(csv.DictReader(Path(args.manifest).open(encoding="utf-8-sig", newline="")))
    words = [r["词"].strip() for r in rows if (r.get("词") or "").strip()]
    if args.limit:
        words = words[: args.limit]
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    ok, fail = [], []
    for i, word in enumerate(words, 1):
        dst = out_dir / f"{word}.mp4"
        if args.skip_existing and dst.exists():
            print(f"[{i}/{len(words)}] 跳过（已存在）：{word}")
            continue
        print(f"[{i}/{len(words)}] 提交：{word}")
        try:
            resp = submit(args.vaid, word)
            data = resp.get("data") or {}
            task_id = data.get("taskId")
            if not task_id:
                raise SystemExit(f"提交失败：{json.dumps(resp, ensure_ascii=False)[:300]}")
            status = str(data.get("status", "")).upper()
            if status in ("SUCCESS", "COMPLETED"):
                info = request("GET", f"/v1/sign/paragraph/status?taskId={task_id}&vaid={args.vaid}").get("data") or {}
            else:
                info = wait_task(args.vaid, task_id)
            url = info.get("videoUrl")
            if not url:
                raise SystemExit(f"没有返回视频地址：{json.dumps(info, ensure_ascii=False)[:300]}")
            download(url, dst)
            ok.append(word)
            print(f"  已保存 {dst.name}")
        except SystemExit as e:
            print("  失败：", e)
            fail.append(word)
        except Exception as e:
            print("  失败：", e)
            fail.append(word)

    print(f"\n完成 {len(ok)} 个，失败 {len(fail)} 个：{'、'.join(fail) or '无'}")
    print(f"下一步：python -I 工具/批量新增手语词.py --manifest {args.manifest}")


if __name__ == "__main__":
    main()
