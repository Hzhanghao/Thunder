#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 MediaPipe 关键点重定向到冰之女皇 Bip001 骨骼，生成 three.js clip JSON。

用法：
  python -I 工具/动捕重定向.py \
    --rig 工具/模型骨骼.json \
    --landmarks 素材/手语动作/关键点/sign_language_word_00000017.json \
    --out 句库/手语动作/clips
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import sys

import numpy as np

X = np.array([1.0, 0.0, 0.0])

POSE = {"nose": 0, "earL": 1, "earR": 2, "shL": 3, "shR": 4,
        "elL": 5, "elR": 6, "wrL": 7, "wrR": 8, "hipL": 9, "hipR": 10}

FINGERS = {
    "0": [1, 2, 3, 4],
    "1": [5, 6, 7, 8],
    "2": [9, 10, 11, 12],
    "3": [13, 14, 15, 16],
    "4": [17, 18, 19, 20],
}


def qnorm(q):
    q = np.asarray(q, dtype=float)
    n = np.linalg.norm(q)
    return q / n if n > 1e-12 else np.array([0, 0, 0, 1.0])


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


def qrot(q, v):
    qv = np.array([v[0], v[1], v[2], 0.0])
    return qmul(qmul(q, qv), qconj(q))[:3]


def q_from_two(u, v):
    u = np.asarray(u, float)
    v = np.asarray(v, float)
    nu, nv = np.linalg.norm(u), np.linalg.norm(v)
    if nu < 1e-9 or nv < 1e-9:
        return np.array([0, 0, 0, 1.0])
    u, v = u / nu, v / nv
    d = float(np.clip(np.dot(u, v), -1, 1))
    if d > 0.999999:
        return np.array([0, 0, 0, 1.0])
    if d < -0.999999:
        axis = np.cross(u, [1.0, 0, 0])
        if np.linalg.norm(axis) < 1e-6:
            axis = np.cross(u, [0, 1.0, 0])
        axis /= np.linalg.norm(axis)
        return np.array([axis[0], axis[1], axis[2], 0.0])
    c = np.cross(u, v)
    return qnorm(np.array([c[0], c[1], c[2], 1.0 + d]))


def q_axis_angle(axis, angle):
    axis = np.asarray(axis, float)
    n = np.linalg.norm(axis)
    if n < 1e-9:
        return np.array([0, 0, 0, 1.0])
    axis /= n
    s = math.sin(angle / 2)
    return np.array([axis[0] * s, axis[1] * s, axis[2] * s, math.cos(angle / 2)])


def qslerp(a, b, t):
    a, b = qnorm(a), qnorm(b)
    d = float(np.dot(a, b))
    if d < 0:
        b, d = -b, -d
    if d > 0.9995:
        return qnorm(a + t * (b - a))
    th = math.acos(max(-1, min(1, d)))
    s = math.sin(th)
    return (math.sin((1 - t) * th) / s) * a + (math.sin(t * th) / s) * b


def to_model(v):
    """MediaPipe 相机坐标 → 模型坐标：x 同向，y 向上，z 朝向相机。"""
    return np.array([v[0], -v[1], -v[2]], dtype=float)


def vec_at(arr, i, stride=3):
    return np.array([arr[i * stride], arr[i * stride + 1], arr[i * stride + 2]], dtype=float)


def norm(v):
    n = np.linalg.norm(v)
    return v / n if n > 1e-9 else np.zeros(3)


class Rig:
    def __init__(self, path):
        self.raw = json.load(open(path, encoding="utf-8"))["bones"]
        self.q_rest = {}
        self.q_world_rest = {}
        self.parent = {}
        self.d_rest_world = {}
        for name, b in self.raw.items():
            self.q_rest[name] = qnorm(b["quat"])
            self.q_world_rest[name] = qnorm(b["worldQuat"])
            self.parent[name] = b["parent"]
            self.d_rest_world[name] = norm(qrot(self.q_world_rest[name], X))
        self.model = json.load(open(path, encoding="utf-8"))["model"]

    def exists(self, name):
        return name in self.raw

    def align_local(self, name, target_world, parent_world):
        q_rest = self.q_rest[name]
        d_rest_local = qrot(q_rest, X)
        d_target_parent = qrot(qconj(parent_world), target_world)
        q_align = q_from_two(d_rest_local, d_target_parent)
        return qnorm(qmul(q_align, q_rest))


def hand_normals(rig, side):
    # 模型休息姿态下的掌心法线（用食指 MCP、小指 MCP、手腕）
    h = "Bip001_%s_Hand" % side
    i = "Bip001_%s_Finger1" % side
    p = "Bip001_%s_Finger4" % side
    wp = lambda n: np.array(rig.raw[n]["worldPos"], float)
    n = np.cross(wp(i) - wp(h), wp(p) - wp(h))
    return norm(n)


def assign_hands(frame):
    """根据 2D 手腕位置把检测到的双手分配给左/右。"""
    pose2d = frame.get("pose2d")
    if not pose2d:
        return None, None
    wrL = np.array([pose2d[POSE["wrL"] * 3], pose2d[POSE["wrL"] * 3 + 1]])
    wrR = np.array([pose2d[POSE["wrR"] * 3], pose2d[POSE["wrR"] * 3 + 1]])
    out = {"L": None, "R": None}
    for h in frame.get("hands") or []:
        n = h.get("n")
        if not n:
            continue
        w = np.array([n[0], n[1]])
        dl = np.linalg.norm(w - wrL)
        dr = np.linalg.norm(w - wrR)
        side = "L" if dl <= dr else "R"
        if out[side] is None or h.get("score", 0) > out[side].get("score", 0):
            out[side] = h
    return out["L"], out["R"]


def frame_targets(frame, side, fingers_2d=False, width=0, height=0):
    """取出一帧某只手的 3D 方向：上臂/前臂/手/五指三节。

    fingers_2d=True 时，手指改用 2D 手部关键点重建方向：MediaPipe 的
    world 手部关键点（w）会明显压扁手指弯曲，握拳时食指只有约 100°
    （画面实际约 157°）；2D 关键点（n）的弯曲与拇指点头都清晰得多。
    """
    pose = frame.get("pose")
    if not pose:
        return None
    p = lambda k: to_model(vec_at(pose, POSE[k], 4))
    sh = p("sh" + side)
    el = p("el" + side)
    wr = p("wr" + side)
    out = {
        "upper": norm(el - sh),
        "fore": norm(wr - el),
    }
    lh, rh = assign_hands(frame)
    hand = lh if side == "L" else rh
    if not hand or not hand.get("w"):
        out["hand"] = None
        out["fingers"] = None
        return out
    w = hand["w"]
    hp = [to_model(vec_at(w, i)) for i in range(21)]
    out["hand"] = norm(hp[9] - hp[0])
    palm = norm(np.cross(hp[5] - hp[0], hp[17] - hp[0]))
    # 右手与左手手性相反，叉积得到的是手背法线，取反才是手心
    out["palm"] = -palm if side == "R" else palm
    fingers = {}
    n = hand.get("n") if fingers_2d else None
    if n:
        W = float(width) or 1.0
        H = float(height) or 1.0
        # 2D 归一化坐标 → 模型 XY 平面（y 向下，模型 y=0 时需反转）；深度置 0
        n2 = [np.array([n[i * 3] * W, -n[i * 3 + 1] * H, 0.0]) for i in range(21)]
        for f, idx in FINGERS.items():
            segs = []
            for a, b in zip(idx, idx[1:]):
                segs.append(norm(n2[b] - n2[a]))
            fingers[f] = segs
    else:
        for f, idx in FINGERS.items():
            segs = []
            for a, b in zip(idx, idx[1:]):
                segs.append(norm(hp[b] - hp[a]))
            fingers[f] = segs
    out["fingers"] = fingers
    return out


def build_clip(rig, landmarks, name=None, fingers_2d=False, palm_stabilize=0):
    fps = landmarks.get("fps") or 25.0
    frames = landmarks["frames"]
    width = landmarks.get("width") or 0
    height = landmarks.get("height") or 0
    n = len(frames)
    bones = []
    for side in ("L", "R"):
        for b in ("UpperArm", "Forearm", "Hand"):
            bones.append("Bip001_%s_%s" % (side, b))
        for f in "01234":
            for t in ("", "1", "2"):
                bones.append("Bip001_%s_Finger%s%s" % (side, f, t))
    tracks = {b: [] for b in bones}
    normals_rest = {s: hand_normals(rig, s) for s in ("L", "R")}
    prev_palm = {"L": None, "R": None}
    smooth = {"L": {}, "R": {}}

    rest_quats = {b: rig.q_rest[b] for b in bones}
    # 首尾各 6 帧静息：沿用视频首帧的姿势（视频里的抱手站姿），不再回落到模型绑定姿势
    pad = 6
    seq = frames

    # 掌心法线稳定（可选）：world 手部关键点在握拳/背手时会把掌心法线算反，
    # 导致整只手在 180° 附近来回翻转；先做符号连续 + 分量中值滤波。
    palm_series = {}
    if palm_stabilize and palm_stabilize > 1:
        half = palm_stabilize // 2
        for side in ("L", "R"):
            raw0 = []
            for fr in seq:
                tg0 = frame_targets(fr, side, fingers_2d, width, height) if fr else None
                p = tg0.get("palm") if tg0 else None
                raw0.append(norm(p) if p is not None and np.linalg.norm(p) > 1e-6 else None)
            valid = [p for p in raw0 if p is not None]
            ref = np.median(np.array(valid), axis=0) if valid else np.zeros(3)
            nr = np.linalg.norm(ref)
            if nr > 1e-9:
                ref = ref / nr
                # 统一到同一个半球：逐帧连续性在近零/翻转帧会漂移，改用整段中位方向做参考
                raw0 = [(-p if (p is not None and np.dot(p, ref) < 0) else p) for p in raw0]
            raw = []
            prev = None
            for p in raw0:
                if p is not None:
                    prev = p
                    raw.append(p)
                else:
                    raw.append(prev if prev is not None else np.zeros(3))
            out = []
            for i in range(len(raw)):
                win = np.array(raw[max(0, i - half): min(len(raw), i + half + 1)])
                med = np.median(win, axis=0)
                nv = np.linalg.norm(med)
                out.append(med / nv if nv > 1e-9 else raw[i])
            palm_series[side] = out

    for fi, frame in enumerate(seq):
        for side in ("L", "R"):
            q = {}
            if frame is None:
                for b in bones:
                    if b.startswith("Bip001_%s_" % side):
                        q[b] = rest_quats[b]
                for b, v in q.items():
                    tracks[b].append(v)
                continue
            tg = frame_targets(frame, side, fingers_2d, width, height)
            if palm_series:
                tg["palm"] = palm_series[side][fi]
            clav = "Bip001_%s_Clavicle" % side
            q_clav = rig.q_world_rest[clav]
            up = "Bip001_%s_UpperArm" % side
            fore = "Bip001_%s_Forearm" % side
            hand = "Bip001_%s_Hand" % side
            if tg is None or tg.get("fore") is None:
                for b in bones:
                    if b.startswith("Bip001_%s_" % side):
                        q[b] = rest_quats[b]
                for b, v in q.items():
                    tracks[b].append(v)
                continue
            # 方向平滑（对抗关键点抖动）
            sm = smooth[side]
            for key in ("upper", "fore", "hand", "palm"):
                if tg.get(key) is None:
                    if key == "palm":
                        continue          # 手心法线缺失就跳过，别拿别的方向顶替
                    tg[key] = sm.get(key, rig.d_rest_world.get(up, X))
                prev = sm.get(key)
                sm[key] = norm(tg[key] if prev is None else (0.45 * prev + 0.55 * tg[key]))
                tg[key] = sm[key]
            if tg.get("fingers"):
                for f, segs in tg["fingers"].items():
                    for i, s in enumerate(segs):
                        key = "f%s_%d" % (f, i)
                        prev = sm.get(key)
                        sm[key] = norm(s if prev is None else (0.45 * prev + 0.55 * s))
                        segs[i] = sm[key]

            # 2D 手指只给出了画面平面方向；若四指弯向手背，沿掌面镜像到掌心一侧。
            # 拇指不参与（拇指点头/对掌有自己的运动平面）。
            if fingers_2d and tg.get("palm") is not None and tg.get("fingers"):
                pn = norm(tg["palm"])
                base = [tg["fingers"][k][0] for k in "1234" if tg["fingers"].get(k)]
                if base and sum(float(np.dot(s, pn)) for s in base) < 0:
                    for k in "1234":
                        if tg["fingers"].get(k):
                            tg["fingers"][k] = [norm(s - 2.0 * float(np.dot(s, pn)) * pn)
                                                for s in tg["fingers"][k]]

            q_up_local = rig.align_local(up, tg["upper"], q_clav)
            q_up_world = qnorm(qmul(q_clav, q_up_local))
            q_fore_local = rig.align_local(fore, tg["fore"], q_up_world)
            q_fore_world = qnorm(qmul(q_up_world, q_fore_local))
            if tg.get("hand") is None:
                q_hand_local = rest_quats[hand]
                q_hand_world = qnorm(qmul(q_fore_world, q_hand_local))
            else:
                q_hand_dir = rig.align_local(hand, tg["hand"], q_fore_world)
                q_hand_world = qnorm(qmul(q_fore_world, q_hand_dir))

                # 掌心朝向：绕手方向轴补一个 twist，保证手掌不翻面
                if tg.get("palm") is not None and np.linalg.norm(tg["palm"]) > 1e-6:
                    hd = norm(tg["hand"])
                    q_delta = qmul(q_hand_world, qconj(rig.q_world_rest[hand]))
                    n_after = qrot(q_delta, normals_rest[side])
                    n_after = norm(n_after - np.dot(n_after, hd) * hd)
                    nt = norm(tg["palm"] - np.dot(tg["palm"], hd) * hd)
                    # 始终跟随源视频的掌心法线；只在相邻帧之间做符号连续，避免叉乘翻转
                    if prev_palm[side] is not None and np.dot(nt, prev_palm[side]) < 0:
                        nt = -nt
                    ang = math.atan2(float(np.dot(np.cross(n_after, nt), hd)), float(np.dot(n_after, nt)))
                    q_twist = q_axis_angle(hd, ang)
                    q_hand_world = qnorm(qmul(q_twist, q_hand_world))
                    prev_palm[side] = nt
                    q_hand_local = qnorm(qmul(qconj(q_fore_world), q_hand_world))
                else:
                    q_hand_local = q_hand_dir

            q[up] = q_up_local
            q[fore] = q_fore_local
            q[hand] = q_hand_local

            for f, segs in (tg.get("fingers") or {}).items():
                parent = q_hand_world
                for i, t in enumerate(("", "1", "2")):
                    bn = "Bip001_%s_Finger%s%s" % (side, f, t)
                    if not rig.exists(bn):
                        continue
                    target = segs[i] if i < len(segs) else segs[-1]
                    ql = rig.align_local(bn, target, parent)
                    q[bn] = ql
                    parent = qnorm(qmul(parent, ql))
            for b in bones:
                if b.startswith("Bip001_%s_" % side) and b not in q:
                    q[b] = rest_quats[b]
            for b in bones:
                if b.startswith("Bip001_%s_" % side):
                    tracks[b].append(q[b])

    for b in bones:
        if tracks[b]:
            rest = tracks[b][0]
            tracks[b] = [rest] * pad + tracks[b] + [rest] * pad

    n_out = len(tracks[bones[0]])
    duration = n_out / fps
    times = [round(i / fps, 4) for i in range(n_out)]
    out_tracks = []
    for b in bones:
        vals = []
        prev = None
        for q in tracks[b]:
            q = qnorm(q)
            if prev is not None and np.dot(prev, q) < 0:
                q = -q
            prev = q
            vals.extend([round(float(x), 6) for x in q])
        out_tracks.append({"type": "quaternion", "name": b + ".quaternion",
                           "times": times, "values": vals})
    return {"name": name or os.path.splitext(landmarks["video"])[0],
            "duration": round(duration, 4), "tracks": out_tracks,
            "source": landmarks["video"]}


def 后处理(clip, rig):
    """统一走 工具/动作后处理.py：绕轴翻滚去翻转 + 自适应去抖。

    重定向出来的片段**必须**过这一步 —— 掌心法线在深度方向不稳，会把手腕绕自身长轴
    翻 120~180°，直接播放就是"手指不停颤抖 + 指尖扫出穿模"。
    """
    try:
        sys.dont_write_bytecode = True      # 别在 工具/ 里留 __pycache__
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from 动作后处理 import process_clip, DEFAULTS     # noqa: PLC0415
        changed, st = process_clip(clip, rig.raw, dict(DEFAULTS), dry_run=False)
        return st
    except Exception as e:                                  # noqa: BLE001
        print("  ! 后处理失败（片段仍会写出，但抖动未清理）：", e)
        return {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rig", required=True)
    ap.add_argument("--landmarks")
    ap.add_argument("--dir")
    ap.add_argument("--out", required=True)
    ap.add_argument("--fingers-2d", action="store_true",
                    help="手指方向改用 2D 手部关键点重建（修复握拳/拇指点头被 world 关键点压扁）")
    ap.add_argument("--palm-stabilize", type=int, default=0, metavar="N",
                    help="掌心法线做 N 帧分量中值滤波（如 7），消除握拳时整只手左右翻转")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    rig = Rig(args.rig)
    if args.landmarks:
        files = [args.landmarks]
    elif args.dir:
        files = sorted(glob.glob(os.path.join(args.dir, "*.json")))
    else:
        raise SystemExit("需要 --landmarks 或 --dir")
    for f in files:
        lm = json.load(open(f, encoding="utf-8"))
        clip = build_clip(rig, lm, fingers_2d=args.fingers_2d, palm_stabilize=args.palm_stabilize)
        st = 后处理(clip, rig)          # 必须：去翻滚 + 去抖（见函数注释）
        path = os.path.join(args.out, os.path.splitext(os.path.basename(f))[0] + ".json")
        with open(path, "w", encoding="utf-8") as fp:
            json.dump(clip, fp, ensure_ascii=False, separators=(",", ":"))
        print("生成", path, "骨骼", len(clip["tracks"]), "时长", clip["duration"],
              "| 去翻滚", st.get("rollFlips", 0), "帧")


if __name__ == "__main__":
    main()
