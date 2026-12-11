#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 工具/letter_poses.json（浏览器摆好的 26 个字母手形）转成带过渡的 3D 动作片段。

动作结构（25fps）：
  6 帧静止垫帧 | 抬手上举 0.4s | 保持 1.0s | 放下 0.4s | 6 帧静止垫帧

用法：
  python -I 工具/生成字母动作.py
输出：
  句库/手语动作/clips/letter_A.json ... letter_Z.json
  句库/词库/字母手语.json
"""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "工具" / "letter_poses.json"
BASE_POSE = ROOT / "句库" / "基础姿势.json"
CLIPS = ROOT / "句库" / "手语动作" / "clips"
MANIFEST = ROOT / "句库" / "词库" / "字母手语.json"

FPS = 25
PAD = 6
RAISE = 10   # 0.4s
HOLD = 25    # 1.0s
LOWER = 10   # 0.4s


def euler_xyz_to_quat(x: float, y: float, z: float):
    """three.js Quaternion.setFromEuler(..., 'XYZ') 的同一套公式，输入为弧度。"""
    c1, c2, c3 = math.cos(x / 2), math.cos(y / 2), math.cos(z / 2)
    s1, s2, s3 = math.sin(x / 2), math.sin(y / 2), math.sin(z / 2)
    qx = s1 * c2 * c3 + c1 * s2 * s3
    qy = c1 * s2 * c3 - s1 * c2 * s3
    qz = c1 * c2 * s3 + s1 * s2 * c3
    qw = c1 * c2 * c3 - s1 * s2 * s3
    return (qx, qy, qz, qw)


def qnorm(q):
    n = math.sqrt(sum(x * x for x in q)) or 1.0
    return tuple(x / n for x in q)


def slerp(a, b, t):
    dot = sum(x * y for x, y in zip(a, b))
    if dot < 0:
        b = tuple(-x for x in b)
        dot = -dot
    if dot > 0.9995:
        return qnorm(tuple(x + (y - x) * t for x, y in zip(a, b)))
    theta = math.acos(max(-1.0, min(1.0, dot)))
    sin_t = math.sin(theta)
    wa = math.sin((1 - t) * theta) / sin_t
    wb = math.sin(t * theta) / sin_t
    return qnorm(tuple(wa * x + wb * y for x, y in zip(a, b)))


def smoothstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def main():
    poses = json.loads(SRC.read_text(encoding="utf-8"))
    base_raw = json.loads(BASE_POSE.read_text(encoding="utf-8")) if BASE_POSE.exists() else {}
    base = {name: qnorm(euler_xyz_to_quat(*(math.radians(v) for v in deg))) for name, deg in base_raw.items()}

    CLIPS.mkdir(parents=True, exist_ok=True)
    manifest = {"version": 2, "fps": FPS, "letters": {}}
    n_frames = PAD + RAISE + HOLD + LOWER + PAD
    times = [round(i / FPS, 4) for i in range(n_frames)]

    for letter, pose in sorted(poses.items()):
        tracks = []
        for bone, q in pose.items():
            q_letter = qnorm(tuple(float(x) for x in q))
            q_base = base.get(bone)
            if q_base is None:
                # 基础姿势里没有的骨骼（如 Clavicle）：全程保持字母姿势
                q_base = q_letter
            frames = []
            for i in range(n_frames):
                k = i - PAD
                if k < RAISE:
                    q = slerp(q_base, q_letter, smoothstep(k / RAISE))
                elif k < RAISE + HOLD:
                    q = q_letter
                elif k < RAISE + HOLD + LOWER:
                    q = slerp(q_letter, q_base, smoothstep((k - RAISE - HOLD) / LOWER))
                else:
                    q = q_base
                frames.extend(round(x, 6) for x in q)
            tracks.append({"type": "quaternion", "name": bone + ".quaternion",
                           "times": times, "values": frames})
        clip = {"name": "letter_" + letter, "duration": round(n_frames / FPS, 4),
                "tracks": tracks, "source": "letters"}
        (CLIPS / f"letter_{letter}.json").write_text(
            json.dumps(clip, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        manifest["letters"][letter] = {
            "clip": f"letter_{letter}.json",
            "duration": clip["duration"],
            "hold": round(HOLD / FPS, 2),
        }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"生成 {len(poses)} 个字母片段（带过渡）-> {CLIPS}")
    print(f"清单 -> {MANIFEST}")


if __name__ == "__main__":
    main()
