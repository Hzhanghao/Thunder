#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按国家标准手形描述，在冰之女皇骨骼上生成 26 个字母姿势（Python 版，可复现）。

关键约定（经原始动捕片段验证）：
  palm = normalize(cross(中指MCP-手腕, 小指MCP-食指MCP)) 指向的是「手心」。

用法：
  python -I 工具/生成字母姿势.py
输出：工具/letter_poses.json（覆盖）
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
RIG_PATH = ROOT / "工具" / "模型骨骼.json"
POSES_PATH = ROOT / "工具" / "letter_poses.json"

FINGERS = ["0", "1", "2", "3", "4"]


def qmul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return np.array([
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
        aw * bw - ax * bx - ay * by - az * bz,
    ])


def qconj(q):
    return np.array([-q[0], -q[1], -q[2], q[3]])


def qnorm(q):
    n = np.linalg.norm(q)
    return q / n if n > 1e-12 else np.array([0.0, 0.0, 0.0, 1.0])


def qrot(q, v):
    return qmul(qmul(q, np.array([v[0], v[1], v[2], 0.0])), qconj(q))[:3]


def qaxis(axis, deg):
    a = np.asarray(axis, float)
    n = np.linalg.norm(a)
    if n < 1e-9:
        return np.array([0.0, 0.0, 0.0, 1.0])
    a = a / n
    h = math.radians(deg) / 2
    return np.array([a[0] * math.sin(h), a[1] * math.sin(h), a[2] * math.sin(h), math.cos(h)])


def mat_to_quat(m):
    t = m[0, 0] + m[1, 1] + m[2, 2]
    if t > 0:
        s = math.sqrt(t + 1.0) * 2
        w = 0.25 * s
        x = (m[2, 1] - m[1, 2]) / s
        y = (m[0, 2] - m[2, 0]) / s
        z = (m[1, 0] - m[0, 1]) / s
    elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
        s = math.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2]) * 2
        w = (m[2, 1] - m[1, 2]) / s
        x = 0.25 * s
        y = (m[0, 1] + m[1, 0]) / s
        z = (m[0, 2] + m[2, 0]) / s
    elif m[1, 1] > m[2, 2]:
        s = math.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2]) * 2
        w = (m[0, 2] - m[2, 0]) / s
        x = (m[0, 1] + m[1, 0]) / s
        y = 0.25 * s
        z = (m[1, 2] + m[2, 1]) / s
    else:
        s = math.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1]) * 2
        w = (m[1, 0] - m[0, 1]) / s
        x = (m[0, 2] + m[2, 0]) / s
        y = (m[1, 2] + m[2, 1]) / s
        z = 0.25 * s
    return qnorm(np.array([x, y, z, w]))


def basis(f, y, n):
    return np.column_stack([f, y, n])


# 字母参数：
#   curl: {指: 每节角度}；spread: {指: 度}；thumb: [(轴, 度), ...]
#   yaw: 绕世界 Y 的附加旋转；roll: 绕世界 Z 的附加旋转
LETTERS = {
    "A": {"curl": {f: 85 for f in FINGERS}, "yaw": -90},
    "B": {"thumb": [("z", -50), ("x", 40)]},
    "C": {"curl": {f: (70, 50, 30) for f in FINGERS}, "thumb": [("x", 50)]},
    "D": {"curl": {f: 85 for f in FINGERS}, "thumb": [("z", -48), ("x", 55)]},
    "E": {"curl": {"1": (70, 50, 0)}, "spread": {"2": 12, "4": -12}, "thumb": [("z", -35), ("x", 30)], "yaw": 180, "roll": 90},
    "F": {"curl": {"3": 85, "4": 85}, "thumb": [("z", -40), ("x", 40)], "yaw": 180, "roll": 90},
    "G": {"curl": {"2": 85, "3": 85, "4": 85}, "thumb": [("z", -40), ("x", 40)], "yaw": 180, "roll": 90},
    "H": {"spread": {"1": 6, "2": -6}, "thumb": [("z", -55), ("x", 45)]},
    "I": {"curl": {"2": 85, "3": 85, "4": 85}, "thumb": [("z", -30), ("x", 55)]},
    "J": {"curl": {"1": (55, 45, 35), "2": 85, "3": 85, "4": 85}, "thumb": [("z", -30), ("x", 55)]},
    "K": {"curl": {"2": (85, 0, 0)}, "thumb": [("z", -30), ("x", 55)]},
    "L": {"curl": {"2": 85, "3": 85, "4": 85}, "thumb": [("z", 75)]},
    "M": {"curl": {"1": (65, 50, 35), "2": (65, 50, 35), "3": (65, 50, 35)}, "thumb": [("z", -85), ("x", 25)]},
    "N": {"curl": {"1": (65, 50, 35), "2": (65, 50, 35)}, "thumb": [("z", -65), ("x", 30)]},
    "O": {"curl": {f: (55, 50, 35) for f in FINGERS}, "thumb": [("z", -25), ("x", 60)]},
    "P": {"curl": {"1": (55, 45, 0)}, "thumb": [("z", -35), ("x", 50)], "roll": 180},
    "Q": {"curl": {"1": (60, 50, 0), "2": (60, 50, 0)}, "thumb": [("z", -30), ("x", 55)]},
    "R": {"yaw": 180, "roll": 90, "thumb": [("z", 60)]},
    "S": {"curl": {f: (85, 85, 60) for f in FINGERS}},
    "T": {"curl": {"2": (60, 50, 0), "3": (60, 50, 0)}, "thumb": [("z", -50), ("x", 50)]},
    "U": {"spread": {"1": 8}, "thumb": [("z", 40)]},
    "V": {"spread": {"1": 15, "2": -15}},
    "W": {"spread": {"1": 15, "3": -15}},
    "X": {"spread": {"2": -12}, "curl": {"2": (25, 0, 0)}, "thumb": [("z", -20), ("x", 35)]},
    "Y": {"curl": {"2": 85, "3": 85, "4": 85}, "thumb": [("z", 30)]},
    "Z": {"curl": {"2": 85, "3": 85}, "yaw": 180, "roll": 90},
}


class HandRig:
    def __init__(self, rig, arm_pose):
        self.rig = rig
        self.local = {n: np.array(b["quat"], float) for n, b in rig.items()}
        self.parent = {n: b.get("parent") for n, b in rig.items()}
        self.world = {}
        # 手臂姿态
        for n in ("Bip001_R_Clavicle", "Bip001_R_UpperArm", "Bip001_R_Forearm"):
            if n in arm_pose:
                self.local[n] = np.array(arm_pose[n], float)
        for n in ["Bip001_R_Hand"] + [f"Bip001_R_Finger{f}{s}" for f in FINGERS for s in ("", "1", "2")]:
            if n in rig:
                self.local[n] = np.array(rig[n]["quat"], float)
        self._refresh()

    def _world_of(self, n):
        p = self.parent.get(n)
        # Spine2 及以上不由本脚本改动，直接用采集数据里的世界四元数（避免丢失模型根旋转）
        if p == "Bip001_Spine2" or p not in self.rig:
            pw = np.array(self.rig[p]["worldQuat"], float) if p in self.rig else np.array([0, 0, 0, 1.0])
        else:
            pw = self._world_of(p)
        return qnorm(qmul(pw, self.local[n]))

    def _refresh(self):
        for n in self.local:
            if n.startswith("Bip001_R_"):
                self.world[n] = self._world_of(n)

    def rotate_bone(self, n, axis_world, deg):
        ax_local = qrot(qconj(self.world[n]), axis_world)
        self.local[n] = qnorm(qmul(self.local[n], qaxis(ax_local, deg)))
        self._refresh()


def build():
    rig = json.loads(RIG_PATH.read_text(encoding="utf-8"))["bones"]
    old = json.loads(POSES_PATH.read_text(encoding="utf-8"))
    arm_pose = {}
    for k in ("Bip001_R_Clavicle", "Bip001_R_UpperArm", "Bip001_R_Forearm"):
        for ch, pose in old.items():
            if k in pose:
                arm_pose[k] = pose[k]
                break

    # 手腕的绑定基（网格固定）：用 rest 世界坐标 + rest 世界四元数换成手部局部
    hw = np.array(rig["Bip001_R_Hand"]["worldPos"], float)
    fw = np.array(rig["Bip001_R_Finger2"]["worldPos"], float)
    aw = np.array(rig["Bip001_R_Finger4"]["worldPos"], float)
    iw = np.array(rig["Bip001_R_Finger1"]["worldPos"], float)
    qh = np.array(rig["Bip001_R_Hand"]["worldQuat"], float)
    f_local = qrot(qconj(qh), (fw - hw) / np.linalg.norm(fw - hw))
    across_w = (aw - iw) / np.linalg.norm(aw - iw)
    a_local = qrot(qconj(qh), across_w)
    n_local = np.cross(f_local, a_local)
    n_local /= np.linalg.norm(n_local)

    X, Y, Z = np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), np.array([0, 0, 1.0])

    out = {}
    for letter, spec in sorted(LETTERS.items()):
        hr = HandRig(rig, arm_pose)

        # 1) 手心朝前、手指向上（在当前手臂姿态的世界坐标里做差）
        f_t, n_t = np.array([0, 1.0, 0]), np.array([0, 0, 1.0])
        y_t = np.cross(n_t, f_t)
        q_hand0 = hr.world["Bip001_R_Hand"]
        f_cur = qrot(q_hand0, f_local)
        a_cur = qrot(q_hand0, a_local)
        n_cur = qrot(q_hand0, n_local)
        B = basis(f_cur, np.cross(n_cur, f_cur), n_cur)
        T = basis(f_t, y_t, n_t)
        delta = mat_to_quat(T @ B.T)
        hand_world = qnorm(qmul(delta, q_hand0))
        fore_world = hr.world["Bip001_R_Forearm"]
        hr.local["Bip001_R_Hand"] = qnorm(qmul(qconj(fore_world), hand_world))
        hr._refresh()

        # 2) 手指弯曲 / 张开 / 拇指
        for f, c in spec.get("curl", {}).items():
            arr = c if isinstance(c, (tuple, list)) else (c, c, c)
            for k in range(3):
                nm = f"Bip001_R_Finger{f}" + ("" if k == 0 else str(k))
                if nm in hr.local:
                    hr.rotate_bone(nm, X, arr[k])
        for f, d in spec.get("spread", {}).items():
            nm = f"Bip001_R_Finger{f}"
            if nm in hr.local:
                hr.rotate_bone(nm, Z, d)
        for axis, deg in spec.get("thumb", []):
            v = {"x": X, "y": Y, "z": Z}[axis]
            for nm, k in (("Bip001_R_Finger0", 1.0), ("Bip001_R_Finger01", 0.6), ("Bip001_R_Finger02", 0.3)):
                if nm in hr.local:
                    hr.rotate_bone(nm, v, deg * k)

        # 3) 整手附加旋转（绕世界轴，手部局部更新，手指随动）
        hand_world = hr.world["Bip001_R_Hand"]
        if spec.get("yaw"):
            hand_world = qnorm(qmul(qaxis(Y, spec["yaw"]), hand_world))
        if spec.get("roll"):
            hand_world = qnorm(qmul(qaxis(Z, spec["roll"]), hand_world))
        hr.local["Bip001_R_Hand"] = qnorm(qmul(qconj(hr.world["Bip001_R_Forearm"]), hand_world))
        hr._refresh()

        nouns = ["Bip001_R_Clavicle", "Bip001_R_UpperArm", "Bip001_R_Forearm", "Bip001_R_Hand"] + \
                [f"Bip001_R_Finger{f}{s}" for f in FINGERS for s in ("", "1", "2")]
        out[letter] = {n: [round(float(x), 5) for x in hr.local[n]] for n in nouns if n in hr.local}

    # 用户确认保留的字母（如原版 A）优先使用，避免重新生成时被覆盖
    keep = ROOT / "工具" / "字母A-保留.json"
    if keep.exists():
        try:
            kept = json.loads(keep.read_text(encoding="utf-8"))
            for ch, pose in kept.items():
                if ch in out and isinstance(pose, dict):
                    out[ch] = pose
        except Exception:
            pass
    POSES_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("生成", len(out), "个字母姿势 ->", POSES_PATH)


if __name__ == "__main__":
    build()
