#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 工具/拼音手语姿势.json（视频关键帧重定向出的手形）转成带过渡的 3D 动作片段。

动作结构（25fps）：
  6 帧静止垫帧 | 抬手上举 0.5s | 保持 1.2s | 放下 0.5s | 6 帧静止垫帧

用法：
  python -I 工具/生成拼音动作.py
输出：
  句库/手语动作/clips/pinyin_<音节>.json
  句库/词库/拼音手语.json
"""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "工具" / "拼音手语姿势.json"
USER_POSES = ROOT / "工具" / "用户音节姿势.json"
BASE_POSE = ROOT / "句库" / "基础姿势.json"
CLIPS = ROOT / "句库" / "手语动作" / "clips"
MANIFEST = ROOT / "句库" / "词库" / "拼音手语.json"
RIG = ROOT / "工具" / "模型骨骼.json"
ARM_TEMPLATE = ROOT / "工具" / "旧版-字母手语" / "工具" / "letter_poses.json"

FPS = 25
PAD = 6
RAISE = 13   # 0.52s
HOLD = 30    # 1.2s
LOWER = 13   # 0.52s

ORDER = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M",
         "N", "O", "P", "Q", "R", "S", "T", "U", "V", "W", "X", "Y", "Z",
         "ZH", "CH", "SH", "NG"]


def euler_xyz_to_quat(x: float, y: float, z: float):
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


def qmul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw,
            aw * bw - ax * bx - ay * by - az * bz)


def qconj(q):
    return (-q[0], -q[1], -q[2], q[3])


ARM_BONES = ("Bip001_R_Clavicle", "Bip001_R_UpperArm", "Bip001_R_Forearm")
ARM_BONES_L = ("Bip001_L_Clavicle", "Bip001_L_UpperArm", "Bip001_L_Forearm")
PALM_FLIP = {"L": False, "R": False}


def rest_world_dir(rig, name):
    return qrot(qnorm(tuple(rig[name]["worldQuat"])), X_AXIS)


def align_local(rig, name, target_world, parent_world):
    q_rest = qnorm(tuple(rig[name]["quat"]))
    q_align = q_from_two(qrot(q_rest, X_AXIS), qrot(qconj(parent_world), target_world))
    return qnorm(qmul(q_align, q_rest))


def q_axis_angle(axis, angle):
    n = math.sqrt(sum(x * x for x in axis))
    if n < 1e-9:
        return (0.0, 0.0, 0.0, 1.0)
    x, y, z = (c / n for c in axis)
    s = math.sin(angle / 2)
    return (x * s, y * s, z * s, math.cos(angle / 2))


def flip_hand_world(hand_world):
    """重定向出的手会绕手指轴多转 180°（手心/手背对调）；绕手指轴翻回来。"""
    axis = qrot(hand_world, X_AXIS)
    return qmul(q_axis_angle(axis, math.pi), hand_world)


def apply_arm_template(poses, rig):
    """视频估计出的肩肘方向抖动大、容易把手拧到身前；换成统一抬臂姿势。

    R 侧直接套旧字母模块的手臂；L 侧用它的镜像方向（x 取反）求局部四元数。
    手的世界朝向和手指局部姿势保持视频原样，手指本来就相对手定义，不用改。
    """
    tpl = json.loads(ARM_TEMPLATE.read_text(encoding="utf-8"))
    first = next(iter(tpl.values()))
    arm = {b: qnorm(tuple(float(x) for x in first[b])) for b in ARM_BONES}

    # R 模板的世界方向
    parent = qmul(qnorm(tuple(rig["Bip001_R_Clavicle"]["worldQuat"])),
                  qconj(qnorm(tuple(rig["Bip001_R_Clavicle"]["quat"]))))
    arm_dirs = []
    for b in ARM_BONES:
        parent = qmul(parent, arm[b])
        arm_dirs.append(qrot(parent, X_AXIS))
    arm_dirs_m = [(-d[0], d[1], d[2]) for d in arm_dirs]

    # L 手臂的父世界（Spine2）
    parent_l0 = qmul(qnorm(tuple(rig["Bip001_L_Clavicle"]["worldQuat"])),
                     qconj(qnorm(tuple(rig["Bip001_L_Clavicle"]["quat"]))))
    arm_l = {}
    parent = parent_l0
    for b, d in zip(ARM_BONES_L, arm_dirs_m):
        ql = align_local(rig, b, d, parent)
        arm_l[b] = ql
        parent = qmul(parent, ql)
    fore_world_l = parent

    out = {}
    for syl, pose in poses.items():
        p = {k: qnorm(tuple(float(x) for x in v)) for k, v in pose.items()}
        if "Bip001_L_UpperArm" in p:
            clav_rest_world = qnorm(tuple(rig["Bip001_L_Clavicle"]["worldQuat"]))
            up_old = qmul(clav_rest_world, p["Bip001_L_UpperArm"])
            fore_old = qmul(up_old, p["Bip001_L_Forearm"])
            hand_world = qmul(fore_old, p["Bip001_L_Hand"])
            if PALM_FLIP["L"]:
                hand_world = flip_hand_world(hand_world)
            new = dict(p)
            new.update(arm_l)
            new["Bip001_L_Hand"] = qnorm(qmul(qconj(fore_world_l), hand_world))
        else:
            clav_rest_world = qnorm(tuple(rig["Bip001_R_Clavicle"]["worldQuat"]))
            clav_rest_local = qnorm(tuple(rig["Bip001_R_Clavicle"]["quat"]))
            parent_world = qmul(clav_rest_world, qconj(clav_rest_local))
            up_old = qmul(clav_rest_world, p["Bip001_R_UpperArm"])
            fore_old = qmul(up_old, p["Bip001_R_Forearm"])
            hand_world = qmul(fore_old, p["Bip001_R_Hand"])
            clav_world = qmul(parent_world, arm["Bip001_R_Clavicle"])
            up_world = qmul(clav_world, arm["Bip001_R_UpperArm"])
            fore_world = qmul(up_world, arm["Bip001_R_Forearm"])
            new = dict(p)
            new.update(arm)
            new["Bip001_R_Hand"] = qnorm(qmul(qconj(fore_world), hand_world))
        out[syl] = new
    return out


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


THUMB_TARGETS = {}
X_AXIS = (1.0, 0.0, 0.0)


def qconj(q):
    return (-q[0], -q[1], -q[2], q[3])


def qrot(q, v):
    x, y, z, w = q
    vx, vy, vz = v
    tx = 2 * (y * vz - z * vy)
    ty = 2 * (z * vx - x * vz)
    tz = 2 * (x * vy - y * vx)
    return (vx + w * tx + y * tz - z * ty,
            vy + w * ty + z * tx - x * tz,
            vz + w * tz + x * ty - y * tx)


def vnorm(v):
    n = math.sqrt(sum(c * c for c in v))
    return tuple(c / n for c in v) if n > 1e-9 else (0.0, 0.0, 0.0)


def q_from_two(u, v):
    d = max(-1.0, min(1.0, sum(a * b for a, b in zip(u, v))))
    if d > 0.999999:
        return (0.0, 0.0, 0.0, 1.0)
    if d < -0.999999:
        axis = (0.0, 0.0, 0.0)
        for cand in ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0)):
            c = (u[1] * cand[2] - u[2] * cand[1],
                 u[2] * cand[0] - u[0] * cand[2],
                 u[0] * cand[1] - u[1] * cand[0])
            if sum(x * x for x in c) > 1e-9:
                axis = vnorm(c)
                break
        return (axis[0], axis[1], axis[2], 0.0)
    c = (u[1] * v[2] - u[2] * v[1],
         u[2] * v[0] - u[0] * v[2],
         u[0] * v[1] - u[1] * v[0])
    return qnorm((c[0], c[1], c[2], 1.0 + d))


def qpos(bone, rig):
    return tuple(float(x) for x in rig[bone]["worldPos"])


def hand_world(locals_, rig):
    def get(name):
        q = qnorm(tuple(locals_.get(name, rig[name]["quat"])))
        parent = rig[name]["parent"]
        return qmul(get(parent), q) if parent in rig else q
    return get("Bip001_R_Hand")


def vcross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def vsubl(a, b):
    return tuple(x - y for x, y in zip(a, b))


def apply_thumb_targets(poses, rig):
    """按视频里的拇指落点重建拇指链（MediaPipe 对收拢的拇指估计不可靠）。"""
    hname = "Bip001_R_Hand"
    hand_rest = qnorm(tuple(rig[hname]["worldQuat"]))
    hand_world_rest = tuple(float(x) for x in rig[hname]["worldPos"])
    f_local = vnorm(qrot(qconj(hand_rest), vsubl(qpos("Bip001_R_Finger2", rig), hand_world_rest)))
    a_local = vnorm(qrot(qconj(hand_rest), vsubl(qpos("Bip001_R_Finger4", rig), qpos("Bip001_R_Finger1", rig))))
    n_local = vnorm(vcross(f_local, a_local))
    base_local = qrot(qconj(hand_rest), vsubl(qpos("Bip001_R_Finger0", rig), hand_world_rest))
    lengths = []
    for a, b in (("Bip001_R_Finger0", "Bip001_R_Finger01"),
                 ("Bip001_R_Finger01", "Bip001_R_Finger02")):
        lengths.append(math.dist(qpos(a, rig), qpos(b, rig)))
    lengths.append(0.02)  # 末节到指尖

    for syl, target in THUMB_TARGETS.items():
        if syl not in poses:
            continue
        pose = poses[syl]
        # 目标点是手掌基（f,a,n）坐标，先换回手部局部向量
        tgt_vec = tuple(f_local[i] * target[0] + a_local[i] * target[1] + n_local[i] * target[2]
                        for i in range(3))
        hw = hand_world(pose, rig)
        d_all = vnorm(vsubl(tgt_vec, base_local))
        tgt = tuple(t - d_all[i] * lengths[2] for i, t in enumerate(tgt_vec))
        p = base_local
        parent = hw
        for bone, length in zip(("Bip001_R_Finger0", "Bip001_R_Finger01", "Bip001_R_Finger02"), lengths):
            d = vnorm(vsubl(tgt, p))
            wdir = qrot(hw, d)
            q_rest = qnorm(tuple(rig[bone]["quat"]))
            q_align = q_from_two(qrot(q_rest, X_AXIS), qrot(qconj(parent), wdir))
            q_local = qnorm(qmul(q_align, q_rest))
            pose[bone] = list(q_local)
            parent = qnorm(qmul(parent, q_local))
            p = tuple(x + d[i] * length for i, x in enumerate(p))
    return poses


def main():
    poses = json.loads(SRC.read_text(encoding="utf-8"))
    if USER_POSES.exists():
        user = json.loads(USER_POSES.read_text(encoding="utf-8"))
        poses.update(user)
        print("用户视频覆盖:", " ".join(sorted(user)))
    rig = json.loads(RIG.read_text(encoding="utf-8"))["bones"]
    poses = apply_arm_template(poses, rig)
    poses = apply_thumb_targets(poses, rig)
    base_raw = json.loads(BASE_POSE.read_text(encoding="utf-8")) if BASE_POSE.exists() else {}
    base = {name: qnorm(euler_xyz_to_quat(*(math.radians(v) for v in deg))) for name, deg in base_raw.items()}

    CLIPS.mkdir(parents=True, exist_ok=True)
    manifest = {"version": 1, "fps": FPS, "order": ORDER, "syllables": {}}
    n_frames = PAD + RAISE + HOLD + LOWER + PAD
    times = [round(i / FPS, 4) for i in range(n_frames)]

    missing = [s for s in ORDER if s not in poses]
    if missing:
        raise SystemExit("缺少姿势: " + " ".join(missing))

    for syllable in ORDER:
        pose = poses[syllable]
        tracks = []
        for bone, q in pose.items():
            q_target = qnorm(tuple(float(x) for x in q))
            q_base = base.get(bone, q_target)
            frames = []
            for i in range(n_frames):
                k = i - PAD
                if k < RAISE:
                    q = slerp(q_base, q_target, smoothstep(k / RAISE))
                elif k < RAISE + HOLD:
                    q = q_target
                elif k < RAISE + HOLD + LOWER:
                    q = slerp(q_target, q_base, smoothstep((k - RAISE - HOLD) / LOWER))
                else:
                    q = q_base
                frames.extend(round(x, 6) for x in q)
            tracks.append({"type": "quaternion", "name": bone + ".quaternion",
                           "times": times, "values": frames})
        stem = "pinyin_" + syllable
        clip = {"name": stem, "duration": round(n_frames / FPS, 4),
                "tracks": tracks, "source": "pinyin_syllables"}
        (CLIPS / f"{stem}.json").write_text(
            json.dumps(clip, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        manifest["syllables"][syllable] = {
            "clip": f"{stem}.json",
            "duration": clip["duration"],
            "hold": round(HOLD / FPS, 2),
        }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"生成 {len(ORDER)} 个拼音指式片段（带过渡）-> {CLIPS}")
    print(f"清单 -> {MANIFEST}")


if __name__ == "__main__":
    main()
