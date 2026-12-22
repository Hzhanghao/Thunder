#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""重做「谢谢」的 3D 动作片段。

问题（2026-12-22）：旧片段手指几乎伸不直也握不紧（食指 PIP 仅约 60°）、
拇指两次点头几乎消失。根因是 MediaPipe 的 world 手部关键点（w）把手指
弯曲压扁了；改用 2D 手部关键点（n）重建手指方向后，握拳约 165°+、
拇指点头约 65°/47°，与源视频一致。

第二个问题：world 关键点算出的掌心法线会在握拳时整体翻转（x 从 -0.95
跳到 +0.98），导致整只手左右扭 180° 又扭回来。这里用 --palm-stabilize 7
（整段中位方向对齐 + 7 帧分量中值）固定掌心朝向。

第三个问题：2D 方向落在相机平面，可能让四指弯向手背（外翻）；build_clip
会把四指（拇指除外）沿掌面镜像到掌心一侧，保证握拳是向内的。

第四个问题：即使第一指节内扣，第二指节仍会折回手背（像钩子）。这里直接借用
「好」片段（同为竖拇指握拳）在 t=0.8s 的右手四指局部旋转，作为握拳阶段的
四指姿态：PIP 约 74°、DIP 约 48°，两节保持自然弯曲。

第五步（用户确认手心/手背方向后）：把右手四指逐帧沿掌面镜像到相反一侧，
拇指、手掌和手臂不动。最终版本四指两节都朝用户确认的手心方向翻折。

手指后处理：
- 拇指/食指保留较轻平滑，保住快速握拳与拇指点头；
- 中指/无名指/小指用默认平滑，清掉 2D 投影翻转造成的尖刺。

输出会先备份旧片段到 Thunder-备份/谢谢-旧版-2026-12-22.zip。

用法：
  python -I 工具/重做谢谢动作.py
"""
from __future__ import annotations

import copy
import json
import math
import sys
import zipfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "工具"))

from 动捕重定向 import Rig, build_clip, qmul, qrot, X  # noqa: E402
import 动作后处理 as pp  # noqa: E402

KEY = ROOT / "素材" / "手语动作" / "关键点" / "sign_language_word_00000096.json"
OUT = ROOT / "句库" / "手语动作" / "clips" / "sign_language_word_00000096.json"
BACKUP = ROOT.parent / "Thunder-备份" / "谢谢-旧版-2026-12-22.zip"

SOFT_FINGERS = ("Finger0", "Finger1")   # 右手拇指、食指：轻平滑

GOOD = ROOT / "句库" / "手语动作" / "clips" / "sign_language_word_00000017.json"
GOOD_FIST_FRAME = 26                    # 「好」片段 trimmed t=0.8s（raw 帧 = 6 垫帧 + 20）
FOUR_FINGERS = {
    "Finger1", "Finger11", "Finger12",
    "Finger2", "Finger21", "Finger22",
    "Finger3", "Finger31", "Finger32",
    "Finger4", "Finger41", "Finger42",
}


def _qn(q):
    n = float(np.linalg.norm(q))
    return q / n if n > 1e-12 else np.array([0.0, 0.0, 0.0, 1.0])


def _slerp(a, b, t):
    a, b = _qn(np.asarray(a, float)), _qn(np.asarray(b, float))
    d = float(np.dot(a, b))
    if d < 0:
        b, d = -b, -d
    if d > 0.9995:
        return _qn(a + t * (b - a))
    th = math.acos(max(-1.0, min(1.0, d)))
    s = math.sin(th)
    return _qn((math.sin((1 - t) * th) / s) * a + (math.sin(t * th) / s) * b)


def _smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def _fist_weight(fi):
    """input 帧号 → 借用「好」拳头姿态的权重（f12–f24 握拳，f54–f62 松开）。"""
    if fi <= 12:
        return 0.0
    if fi < 24:
        return _smooth((fi - 12) / 12.0)
    if fi <= 54:
        return 1.0
    if fi < 62:
        return 1.0 - _smooth((fi - 54) / 8.0)
    return 0.0


def 套用好拳头姿态(clip):
    """把右手四指（拇指除外）的握拳阶段先替换为「好」片段的自然拳形，随后再镜像。"""
    good = json.loads(GOOD.read_text(encoding="utf-8"))
    gt = {t["name"]: t for t in good["tracks"]}
    for t in clip["tracks"]:
        bone = t["name"].split(".")[0]
        if not bone.startswith("Bip001_R_") or bone.split("_")[-1] not in FOUR_FINGERS or t["name"] not in gt:
            continue
        target = np.asarray(gt[t["name"]]["values"][GOOD_FIST_FRAME * 4: GOOD_FIST_FRAME * 4 + 4], float)
        v = t["values"]
        n = len(v) // 4
        out = []
        for i in range(n):
            w = _fist_weight(i - 6)
            q = np.asarray(v[i * 4:i * 4 + 4], float)
            out.append(_slerp(q, target, w) if w > 0 else q)
        prev = None
        vals = []
        for q in out:
            q = _qn(q)
            if prev is not None and np.dot(prev, q) < 0:
                q = -q
            prev = q
            vals.extend([round(float(x), 6) for x in q])
        t["values"] = vals


def 镜像四指(clip, rig):
    """把右手四指（拇指除外）逐帧沿 Hand 局部 XZ 面镜像，翻折方向取反。

    Hand 局部 Y 轴垂直于掌面；把每个指节的 Hand 局部方向 Y 取反，
    再用 align_local 重新求局部四元数，即可得到与当前姿态严格反向的
    四指翻折（角度大小不变）。拇指、手掌和手臂完全不动。
    """
    chains = [
        ("Finger1", "Finger11", "Finger12"),
        ("Finger2", "Finger21", "Finger22"),
        ("Finger3", "Finger31", "Finger32"),
        ("Finger4", "Finger41", "Finger42"),
    ]
    tr = {t["name"]: t for t in clip["tracks"]}

    def getq(bone, i):
        v = tr[f"Bip001_R_{bone}.quaternion"]["values"]
        return _qn(np.asarray(v[i * 4:i * 4 + 4], float))

    def mirror(v):
        return np.array([v[0], -v[1], v[2]], float)

    n = len(tr["Bip001_R_Finger1.quaternion"]["values"]) // 4
    newq = {b: [] for chain in chains for b in chain}
    for i in range(n):
        for b0, b1, b2 in chains:
            q0, q1, q2 = getq(b0, i), getq(b1, i), getq(b2, i)
            d0 = qrot(q0, X)
            d1 = qrot(qmul(q0, q1), X)
            d2 = qrot(qmul(qmul(q0, q1), q2), X)
            q0n = rig.align_local(f"Bip001_R_{b0}", mirror(d0), [0.0, 0.0, 0.0, 1.0])
            q1n = rig.align_local(f"Bip001_R_{b1}", mirror(d1), q0n)
            q2n = rig.align_local(f"Bip001_R_{b2}", mirror(d2), _qn(qmul(q0n, q1n)))
            newq[b0].append(q0n)
            newq[b1].append(q1n)
            newq[b2].append(q2n)

    for bone, qs in newq.items():
        prev = None
        vals = []
        for q in qs:
            q = _qn(q)
            if prev is not None and np.dot(prev, q) < 0:
                q = -q
            prev = q
            vals.extend([round(float(x), 6) for x in q])
        tr[f"Bip001_R_{bone}.quaternion"]["values"] = vals


def main():
    rig = Rig(str(ROOT / "工具" / "模型骨骼.json"))
    lm = json.loads(KEY.read_text(encoding="utf-8"))
    name = "sign_language_word_00000096"
    raw = build_clip(rig, lm, name, fingers_2d=True, palm_stabilize=7)

    default = copy.deepcopy(raw)
    pp.process_clip(default, rig.raw, dict(pp.DEFAULTS), dry_run=False)

    soft = copy.deepcopy(raw)
    opts = dict(pp.DEFAULTS)
    opts.update(finger_presmooth=0, finger_sigma=1.2, finger_passes=1, finger_max_step=35.0)
    pp.process_clip(soft, rig.raw, opts, dry_run=False)

    soft_tracks = {t["name"]: t for t in soft["tracks"]}
    tracks = []
    for t in default["tracks"]:
        bone = t["name"].split(".")[0]
        tail = bone.split("_")[-1]
        use_soft = bone.startswith("Bip001_R_Finger") and any(tail.startswith(p) for p in SOFT_FINGERS)
        tracks.append(soft_tracks[t["name"]] if use_soft else t)
    default["tracks"] = tracks
    套用好拳头姿态(default)
    镜像四指(default, rig)
    default["name"] = name
    default["source"] = "sign_language_word_00000096.mp4"
    default["duration"] = round(len(tracks[0]["values"]) // 4 / 25.0, 4)

    if OUT.exists() and not BACKUP.exists():
        BACKUP.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(BACKUP, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(OUT, f"clips/{OUT.name}")
        print("旧片段已备份:", BACKUP)

    OUT.write_text(json.dumps(default, ensure_ascii=False, separators=(",", ":")),
                   encoding="utf-8")
    print("已写入:", OUT)
    print("轨道", len(tracks), "时长", default["duration"])


if __name__ == "__main__":
    main()
