#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""动作片段后处理：根治「手指止不住地颤抖」与大片穿模。

问题根源（2026-12-13 实测，1209 个片段）
---------------------------------------
`动捕重定向.py` 用手心法线 `cross(食指MCP-手腕, 小指MCP-手腕)` 求手掌绕自身长轴的
roll（twist）。MediaPipe 的手心法线在深度方向极不稳，相邻帧符号又是"遇到就取反"，
于是 Hand 骨骼在世界空间里**绕自己的长轴每帧翻转 120~180°**：

  * 手部世界转角/帧：p95 = 72°，p99 = 137°，最大 180°；>60°/帧 的帧占 6.4%；
  * 这些大跳变帧的相对旋转轴与「手腕→中指根」的 |cos| 中位数 = 0.97 —— 是纯 roll；
  * 同一帧手指**局部**旋转只变 1.5~9°（手指没有反向补偿），前臂也只动几度。

即：整只手（手掌 + 五指）在以 25fps 高速打滚。这就是肉眼看到的"手指止不住地颤抖"，
同时指尖在高速扫掠，也是穿模的一大来源。

另外两个同源缺陷：
  * 前臂世界转角/帧 p99 = 71°，>60°/帧 占 2.3%（关键点深度噪声造成的单帧尖刺）；
  * 手指仍有 0.06% 的帧单帧跳 60~180°（旧 5 点平滑没有野值剔除，压不住单帧尖刺）。

本工具的四个步骤
----------------
1. **野值剔除**（球面中值 + 邻帧一致性判据）：只替换"孤立尖刺"，真实快速动作会
   连续多帧同向变化，不会被剔除。
2. **roll 去翻转**：把相邻帧的相对旋转做 swing/twist 分解，取绕手长轴的 twist 分量；
   |twist| > 90°/帧 判定为翻滚伪影，绕长轴补 ∓180° 拉回最短分支。真实摆腕不受影响。
3. **自适应去抖**（双边滤波）：只把"角度上接近"的邻帧平均进来 —— 静止/慢动作强平滑
   （杀掉残余抖动），快速真实动作基本保留。
4. **限速兜底**：按角度限速防止残留单帧跳变。

首尾 6 帧垫帧保持原样（播放器 `playClip` 会裁掉）。

用法：
  python -I 工具/动作后处理.py --dir 句库/手语动作/clips --report 工具/数据/后处理报告.json
  python -I 工具/动作后处理.py --clip 句库/手语动作/clips/xxx.json --dry-run
  python -I 工具/动作后处理.py --dir ... --world-metrics 40    # 额外算指尖世界抖动（抽样 40 个）
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import sys
from pathlib import Path

import numpy as np

PAD = 6
MODEL_BONES = Path(__file__).resolve().parent / "模型骨骼.json"
X = np.array([1.0, 0.0, 0.0])          # 模型骨骼长轴（与 动捕重定向.py 的约定一致）
SIDES = ("L", "R")
FINGER_SUFFIX = [f"{f}{t}" for f in "01234" for t in ("", "1", "2")]
TIP_NAMES = ["Finger02", "Finger12", "Finger22", "Finger32", "Finger42"]   # 五指末节


# --------------------------------------------------------------------------- 四元数
def qn(q):
    q = np.asarray(q, float)
    n = np.linalg.norm(q)
    return q / n if n > 1e-9 else np.array([0.0, 0.0, 0.0, 1.0])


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
    q = qn(q)
    u, w = q[:3], q[3]
    t = 2.0 * np.cross(u, v)
    return v + w * t + np.cross(u, t)


def qangle(a, b):
    d = min(1.0, abs(float(np.dot(qn(a), qn(b)))))
    return math.degrees(2 * math.acos(d))


def q_axis_angle(axis, ang_rad):
    axis = np.asarray(axis, float)
    n = np.linalg.norm(axis)
    if n < 1e-9:
        return np.array([0.0, 0.0, 0.0, 1.0])
    axis = axis / n
    s = math.sin(ang_rad / 2)
    return np.array([axis[0] * s, axis[1] * s, axis[2] * s, math.cos(ang_rad / 2)])


def q_axis_angle_of(q):
    q = qn(q)
    if q[3] < 0:
        q = -q
    w = min(1.0, q[3])
    ang = 2 * math.acos(w)
    s = math.sqrt(max(0.0, 1 - w * w))
    if s < 1e-8:
        return np.array([0.0, 1.0, 0.0]), 0.0
    return q[:3] / s, ang


# --------------------------------------------------------------------------- 轨道
def track_frames(track):
    v = track["values"]
    return [np.array(v[i * 4:i * 4 + 4], float) for i in range(len(v) // 4)]


def write_frames(track, qs):
    track["values"] = [round(float(x), 6) for q in qs for x in q]


def interior_steps(qs):
    """只统计真实播放区间（首尾 6 帧垫帧会被播放器裁掉，边界跳变不算问题）。"""
    n = len(qs)
    return [qangle(qs[i], qs[i + 1]) for i in range(PAD, n - PAD - 1)]


def align_hemisphere(qs):
    out = [qn(qs[0])]
    for q in qs[1:]:
        q = qn(q)
        out.append(-q if np.dot(q, out[-1]) < 0 else q)
    return out


def arm_world(up, fore, hand, clav_world):
    upw = [qn(qmul(clav_world, q)) for q in up]
    fw = [qn(qmul(u, f)) for u, f in zip(upw, fore)]
    hw = [qn(qmul(f, h)) for f, h in zip(fw, hand)]
    return upw, fw, hw


# --------------------------------------------------------------------------- 1. 野值剔除
def sph_median(qs, i, radius):
    """窗口内的 L1 球面中值：对单帧野值不敏感（比均值滤波鲁棒）。"""
    lo, hi = max(0, i - radius), min(len(qs) - 1, i + radius)
    best, best_cost = i, None
    for j in range(lo, hi + 1):
        cost = sum(qangle(qs[j], qs[k]) for k in range(lo, hi + 1))
        if best_cost is None or cost < best_cost:
            best, best_cost = j, cost
    return qs[best]


def despike(qs, min_spike=18.0, radius=2, max_replace=0.35):
    """只替换孤立尖刺：本帧远离中值、而左右邻帧都靠近中值。"""
    n = len(qs)
    out = list(qs)
    lo, hi = PAD, n - PAD - 1
    replaced = 0
    for i in range(lo, hi + 1):
        med = sph_median(qs, i, radius)
        d_self = qangle(qs[i], med)
        if d_self < min_spike:
            continue
        d_left = qangle(qs[max(0, i - 1)], med)
        d_right = qangle(qs[min(n - 1, i + 1)], med)
        # 邻帧都贴着中值 → 本帧是孤立尖刺
        if d_left + d_right < d_self * 0.75:
            out[i] = med
            replaced += 1
    # 替换比例过高说明整条轨道都在乱跳，不做“局部替换”而交给后面的平滑
    if replaced > max_replace * n:
        return list(qs), 0
    return out, replaced


# --------------------------------------------------------------------------- 2. roll 去翻转
def _deflip_pass(world, fore_world, shift180):
    """沿时间连续性把翻滚拉回最短分支；shift180 为 True 时全程先翻 180°（另一分支）。"""
    n = len(world)
    w = list(world)
    fixed = 0
    if shift180:
        for i in range(n):
            u = qn(qrot(w[i], X))
            w[i] = qn(qmul(q_axis_angle(u, math.pi), w[i]))
    for i in range(1, n):
        u = qn(qrot(w[i], X))                        # 手长轴（世界系）
        rel = qmul(w[i], qconj(w[i - 1]))            # 相对上一帧
        twist = 2.0 * math.atan2(float(np.dot(rel[:3], u)), rel[3])   # swing/twist 的 twist 分量
        if abs(twist) <= math.pi / 2:
            continue
        delta = (-math.pi if twist > 0 else math.pi)  # 翻滚伪影：补 ∓180° 拉回最短分支
        w[i] = qn(qmul(q_axis_angle(u, delta), w[i]))
        fixed += 1
    return w, fixed


def deflip_roll(hand_local, fore_world):
    """把绕手长轴 ±180° 的翻滚伪影拉回连续分支。

    连续分支有两个（相差 180° 掌心朝向），用「和原始数据一致的帧数多」来定：
    原始数据虽然逐帧乱翻，但**多数帧仍落在正确分支**上，所以多数表决能选对绝对朝向。
    """
    n = len(hand_local)
    if n < 4:
        return list(hand_local), 0, False
    raw = [qn(qmul(fore_world[i], hand_local[i])) for i in range(n)]

    best = None
    for shift in (False, True):
        w, fixed = _deflip_pass(raw, fore_world, shift)
        agree = sum(1 for i in range(PAD, n - PAD)
                    if qangle(w[i], raw[i]) < 90.0)
        cand = (agree, shift, w, fixed)
        if best is None or cand[0] > best[0]:
            best = cand
    _, shift, w, fixed = best
    out = [qn(qmul(qconj(fore_world[i]), w[i])) for i in range(n)]
    return out, fixed, bool(shift)


# --------------------------------------------------------------------------- 3. 自适应去抖
def smooth5(qs, passes=2):
    """无条件 5 点加权平均（1,2,3,2,1)/9。

    为什么需要它：双边滤波是「按角度差加权」的，噪声幅度一大（原始重定向出来的手指
    抖动可达 14°/帧）就没有邻帧落进阈值，等于不滤波。所以先用一次无条件低通把
    大振幅噪声压掉，再用双边滤波处理剩下的细小抖动。
    """
    cur = align_hemisphere(qs)
    n = len(cur)
    for _ in range(max(1, passes)):
        out = list(cur)
        for i in range(PAD, n - PAD):
            a, b, c, d, e = cur[i - 2], cur[i - 1], cur[i], cur[i + 1], cur[i + 2]
            for q in (a, b, d, e):
                if np.dot(q, c) < 0:
                    q = -q
            out[i] = qn((a + 2 * b + 3 * c + 2 * d + e) / 9.0)
        cur = out
    return cur


def adaptive_smooth(qs, sigma_deg=3.5, radius=2, center_w=1.6, passes=2):
    cur = align_hemisphere(qs)
    n = len(cur)
    for _ in range(passes):
        out = list(cur)
        for i in range(PAD, n - PAD):
            acc = np.zeros(4)
            wsum = 0.0
            for j in range(max(0, i - radius), min(n, i + radius + 1)):
                q = cur[j]
                if np.dot(q, cur[i]) < 0:
                    q = -q
                d = qangle(q, cur[i])
                w = (center_w if j == i else 1.0) * math.exp(-(d / sigma_deg) ** 2)
                acc += w * q
                wsum += w
            if wsum > 1e-9:
                out[i] = qn(acc / wsum)
        cur = out
    return cur


# --------------------------------------------------------------------------- 4. 限速
def slerp(a, b, t):
    """球面插值。注意：四元数不能直接线性插值再归一化 —— 大角度时会把转角插得更大。"""
    a = qn(a)
    b = qn(b)
    d = float(np.dot(a, b))
    if d < 0:
        b, d = -b, -d
    d = max(-1.0, min(1.0, d))
    if d > 0.9995:
        return qn(a + (b - a) * t)
    th = math.acos(d)
    s = math.sin(th)
    return qn(a * (math.sin((1 - t) * th) / s) + b * (math.sin(t * th) / s))


def rate_limit_world(local, parent_world, cap_deg):
    """在世界系下限速：把世界转角压到 cap 以内后，再折回局部。

    为什么不能直接限局部：世界转角 = 父骨世界旋转 × 本骨局部旋转，父骨自己也在动，
    限局部会出现"局部没变、世界反而多转了 35°"的情况（实测确实发生过）。
    """
    n = len(local)
    world = [qn(qmul(parent_world[i], local[i])) for i in range(n)]
    out_w = list(world)
    lo, hi = PAD, n - PAD - 1

    def step(a, b, cap):
        ang = qangle(a, b)
        if ang <= cap or ang < 1e-9:
            return b
        return slerp(a, b, cap / ang)

    # 注意：不要拿首尾垫帧当参考 —— 垫帧和第一帧真实姿势差很远，
    # 拿它当参考会把边界几帧硬拉过去，反而造出新的大转角（实测会多出 2.6% 的 30°+ 帧）。
    for i in range(lo + 1, hi + 1):
        out_w[i] = step(out_w[i - 1], out_w[i], cap_deg)
    for i in range(hi - 1, lo - 1, -1):
        out_w[i] = step(out_w[i + 1], out_w[i], cap_deg)
    return [qn(qmul(qconj(parent_world[i]), out_w[i])) for i in range(n)]


def rate_limit(qs, max_step_deg):
    """局部系限速（手指这种父骨几乎不动的情况用它就够了）。"""
    n = len(qs)
    out = list(qs)
    lo, hi = PAD, n - PAD - 1

    def step(a, b, cap):
        ang = qangle(a, b)
        if ang <= cap or ang < 1e-9:
            return b
        return slerp(a, b, cap / ang)

    for i in range(lo + 1, hi + 1):
        out[i] = step(out[i - 1], out[i], max_step_deg)
    for i in range(hi - 1, lo - 1, -1):
        out[i] = step(out[i + 1], out[i], max_step_deg)
    return out


# --------------------------------------------------------------------------- 世界系指标（抽样）
class WorldMetrics:
    """算「指尖在世界空间里的抖动」，这是肉眼真正看到的东西。"""

    def __init__(self, bones):
        self.bones = bones
        self.order = self._order()
        self.tip_cache = {}

    def _order(self):
        order, seen = [], set()

        def visit(n):
            if n in seen or n not in self.bones:
                return
            p = self.bones[n].get("parent")
            if p in self.bones:
                visit(p)
            seen.add(n)
            order.append(n)
        for n in self.bones:
            visit(n)
        return order

    def fk(self, overrides):
        pos, quat = {}, {}
        for n in self.order:
            b = self.bones[n]
            p = b.get("parent")
            if p not in self.bones:
                # 根骨骼：FBX 根节点上面还有变换，必须用采样到的世界变换当基准
                quat[n] = qn(overrides.get(n) or b.get("worldQuat") or b["quat"])
                pos[n] = np.asarray(b.get("worldPos") or b["pos"], float)
                continue
            lq = overrides.get(n)
            lq = qn(lq if lq is not None else b["quat"])
            lp = np.asarray(b["pos"], float)
            quat[n] = qn(qmul(quat[p], lq))
            pos[n] = pos[p] + qrot(quat[p], lp)
        return pos

    def tips(self, clip_tracks, side):
        """返回该侧五指指尖的世界坐标序列（cm 位移指标用）。"""
        names = [f"Bip001_{side}_{t}" for t in TIP_NAMES]
        seq = {n: [] for n in names}
        for i in range(len(clip_tracks)):
            pos = self.fk(clip_tracks[i])
            for n in names:
                if n in pos:
                    seq[n].append(pos[n])
        return seq


def clip_frame_overrides(clip):
    tracks = {t["name"].split(".")[0]: t for t in clip.get("tracks", [])
              if t.get("type") == "quaternion"}
    if not tracks:
        return []
    n = len(next(iter(tracks.values()))["times"])
    frames = []
    for i in range(n):
        frames.append({k: np.array(t["values"][i * 4:i * 4 + 4], float) for k, t in tracks.items()})
    return frames


# --------------------------------------------------------------------------- 主流程
DEFAULTS = dict(
    spike=18.0, hand_spike=34.0, spike_radius=2,
    hand_sigma=3.5, hand_passes=2, hand_max_step=22.0,
    # 2026-12-22：手腕世界朝向二次低通（5 点二项式核）—— 之前只做了 roll 去翻转与限速，
    # 残留的 ±10~25° 高频摆动让 hand_world 方向反转率达 24%~27%（手指/前臂/上臂仅 0.1%~0.3%）。
    # 直接在世界系对整只手做零相位低通，再折回局部，可把反转率压到 0.5% 以下且不裁手势。
    hand_world_smooth=3,
    # 上臂/前臂轻微低通（同样在世界链上更稳），顺带降低手腕轨迹的细碎抖动。
    arm_smooth=2,
    finger_presmooth=2,
    finger_sigma=3.5, finger_passes=2, finger_max_step=16.0,
    fore_median=True, fore_max_step=35.0,
)


def process_clip(clip, bones, opts, dry_run=False):
    tracks = {t["name"].split(".")[0]: t for t in clip.get("tracks", []) if t.get("type") == "quaternion"}
    stats = {}
    changed = False
    for side in SIDES:
        bn = {k: f"Bip001_{side}_{k}" for k in ("UpperArm", "Forearm", "Hand", "Clavicle")}
        if not all(k in tracks for k in (bn["UpperArm"], bn["Forearm"], bn["Hand"])):
            continue
        up = align_hemisphere(track_frames(tracks[bn["UpperArm"]]))
        fore = align_hemisphere(track_frames(tracks[bn["Forearm"]]))
        hand = align_hemisphere(track_frames(tracks[bn["Hand"]]))
        clav_w = qn(bones.get(bn["Clavicle"], {}).get("worldQuat", [0, 0, 0, 1]))

        # 记录修正前的世界转角（只算内部帧）
        _, fw0, hw0 = arm_world(up, fore, hand, clav_w)
        stats.setdefault("foreWorldStepBefore", []).extend(interior_steps(fw0))
        stats.setdefault("handWorldStepBefore", []).extend(interior_steps(hw0))

        # 1) 手部 roll 去翻转（必须先做：翻滚不是"孤立尖刺"，中值滤波无法区分）
        _, fore_world, _ = arm_world(up, fore, hand, clav_w)
        hand, flips, shifted = deflip_roll(hand, fore_world)
        stats["rollFlips"] = stats.get("rollFlips", 0) + flips
        stats["branchShift"] = stats.get("branchShift", 0) + (1 if shifted else 0)

        # 2) 去翻转之后仍然孤立的高频尖刺（阈值放宽，避免吃掉真实甩腕）
        hand, nrep = despike(hand, opts["hand_spike"], opts["spike_radius"])
        stats["spikes"] = stats.get("spikes", 0) + nrep

        # 3) 手 自适应去抖
        hand = adaptive_smooth(hand, opts["hand_sigma"], 2, 1.6, opts["hand_passes"])

        # 3.5) 上臂 / 前臂轻微低通（零相位 5 点二项式，消除肢体细碎抖动并稳住手腕轨迹）
        arm_smooth = opts.get("arm_smooth", 0)
        if arm_smooth:
            up = smooth5(up, arm_smooth)
            fore = smooth5(fore, arm_smooth)
            if not dry_run:
                write_frames(tracks[bn["UpperArm"]], up)

        # 3.6) 手腕世界朝向低通：之前遗漏的一步，是 hand_world 反转率 25% 的主因
        _, fore_world1, hand_world1 = arm_world(up, fore, hand, clav_w)
        hw_smooth = opts.get("hand_world_smooth", 0)
        if hw_smooth:
            hand_world2 = smooth5(hand_world1, hw_smooth)
            hand = align_hemisphere([qn(qmul(qconj(fore_world1[i]), hand_world2[i]))
                                     for i in range(len(hand))])

        # 4) 前臂：世界系限速兜底（单帧 90° 的深刺很罕见，但很扎眼）
        upw, _, _ = arm_world(up, fore, hand, clav_w)
        if opts["fore_max_step"]:
            fore = rate_limit_world(fore, upw, opts["fore_max_step"])
            if not dry_run:
                write_frames(tracks[bn["Forearm"]], fore)

        # 5) 手：再按世界系限速兜底（父骨世界旋转已经定稿，这一步保证"眼睛看到的"单帧转角不超限）
        _, fore_world2, _ = arm_world(up, fore, hand, clav_w)
        hand = rate_limit_world(hand, fore_world2, opts["hand_max_step"])
        hand = align_hemisphere(hand)
        if not dry_run:
            write_frames(tracks[bn["Hand"]], hand)
            changed = True

        _, fw1, hw1 = arm_world(up, fore, hand, clav_w)
        stats.setdefault("foreWorldStepAfter", []).extend(interior_steps(fw1))
        stats.setdefault("handWorldStepAfter", []).extend(interior_steps(hw1))

    for name in [f"Bip001_{s}_Finger{x}" for s in SIDES for x in FINGER_SUFFIX]:
        t = tracks.get(name)
        if not t:
            continue
        qs = align_hemisphere(track_frames(t))
        stats.setdefault("fingerStepBefore", []).extend(interior_steps(qs))
        if opts.get("finger_presmooth"):
            qs = smooth5(qs, opts["finger_presmooth"])
        qs, _ = despike(qs, opts["spike"], opts["spike_radius"])
        qs = adaptive_smooth(qs, opts["finger_sigma"], 2, 1.6, opts["finger_passes"])
        qs = rate_limit(qs, opts["finger_max_step"])
        qs = align_hemisphere(qs)
        stats.setdefault("fingerStepAfter", []).extend(interior_steps(qs))
        if not dry_run:
            write_frames(t, qs)
            changed = True

    return changed, stats


def row(label, values):
    a = np.asarray(values, float)
    if a.size == 0:
        return None
    return dict(指标=label, 均值=round(float(a.mean()), 2), p95=round(float(np.percentile(a, 95)), 2),
                最大=round(float(a.max()), 1), 超30度=round(float((a > 30).mean() * 100), 2),
                超60度=round(float((a > 60).mean() * 100), 2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clip")
    ap.add_argument("--dir")
    ap.add_argument("--only", default="")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--report", nargs="?", const="", default=None)
    ap.add_argument("--world-metrics", type=int, default=0, help="抽样多少个片段算指尖世界抖动")
    ap.add_argument("--spike", type=float, default=DEFAULTS["spike"])
    ap.add_argument("--hand-spike", type=float, default=DEFAULTS["hand_spike"])
    ap.add_argument("--hand-sigma", type=float, default=DEFAULTS["hand_sigma"])
    ap.add_argument("--hand-passes", type=int, default=DEFAULTS["hand_passes"])
    ap.add_argument("--hand-max-step", type=float, default=DEFAULTS["hand_max_step"])
    ap.add_argument("--hand-world-smooth", type=int, default=DEFAULTS["hand_world_smooth"],
                    help="手腕世界朝向零相位低通遍数（0=关闭，默认 3）")
    ap.add_argument("--arm-smooth", type=int, default=DEFAULTS["arm_smooth"],
                    help="上臂/前臂局部低通遍数（0=关闭，默认 2）")
    ap.add_argument("--finger-sigma", type=float, default=DEFAULTS["finger_sigma"])
    ap.add_argument("--finger-presmooth", type=int, default=DEFAULTS["finger_presmooth"],
                    help="手指无条件低通遍数（0 = 不预平滑，只靠双边滤波）")
    ap.add_argument("--finger-passes", type=int, default=DEFAULTS["finger_passes"])
    ap.add_argument("--finger-max-step", type=float, default=DEFAULTS["finger_max_step"])
    ap.add_argument("--fore-max-step", type=float, default=DEFAULTS["fore_max_step"],
                    help="前臂相邻帧最大转角（度/帧）；默认 35，只拦单帧深刺")
    args = ap.parse_args()

    bones = json.loads(MODEL_BONES.read_text(encoding="utf-8"))["bones"]
    opts = dict(spike=args.spike, hand_spike=args.hand_spike, spike_radius=2,
                finger_presmooth=args.finger_presmooth,
                hand_sigma=args.hand_sigma, hand_passes=args.hand_passes,
                hand_max_step=args.hand_max_step,
                hand_world_smooth=args.hand_world_smooth, arm_smooth=args.arm_smooth,
                finger_sigma=args.finger_sigma,
                finger_passes=args.finger_passes, finger_max_step=args.finger_max_step,
                fore_median=True, fore_max_step=args.fore_max_step)

    if args.clip:
        files = [Path(args.clip)]
    elif args.dir:
        files = [Path(f) for f in sorted(glob.glob(str(Path(args.dir) / "*.json")))]
    else:
        raise SystemExit("需要 --clip 或 --dir")
    if args.only:
        files = [f for f in files if args.only in f.stem]

    agg, spikes, flips, touched, shifted = {}, 0, 0, 0, 0
    wm = WorldMetrics(bones) if args.world_metrics else None
    step = max(1, len(files) // args.world_metrics) if args.world_metrics else 1
    tip_before, tip_after = [], []
    world_taken = 0

    for idx, f in enumerate(files, 1):
        try:
            clip = json.loads(f.read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            print("跳过", f.name, e)
            continue
        take_world = bool(wm) and world_taken < args.world_metrics and ((idx - 1) % step == 0) and not args.dry_run
        before_ov = None
        if take_world:
            before_ov = clip_frame_overrides(clip)
        changed, st = process_clip(clip, bones, opts, dry_run=args.dry_run)
        spikes += st.get("spikes", 0)
        flips += st.get("rollFlips", 0)
        shifted += st.get("branchShift", 0)
        touched += 1 if changed else 0
        for k, v in st.items():
            if k in ("spikes", "rollFlips", "branchShift"):
                continue
            agg.setdefault(k, []).extend(v)
        if take_world and before_ov:
            after = json.loads(json.dumps(clip))
            after_ov = clip_frame_overrides(after)
            for side in SIDES:
                b = wm.tips(before_ov, side)
                a = wm.tips(after_ov, side)
                for n in b:
                    if len(b[n]) > 3 and len(a[n]) > 3:
                        k = len(b[n])
                        # 只取内部帧（首尾垫帧的边界跳变会被播放器裁掉）
                        rng = range(PAD, k - PAD - 1)
                        tip_before.extend(np.linalg.norm(b[n][i + 1] - b[n][i]) * 100 for i in rng)
                        tip_after.extend(np.linalg.norm(a[n][i + 1] - a[n][i]) * 100 for i in rng)
            world_taken += 1
        if changed:
            f.write_text(json.dumps(clip, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        if idx % 200 == 0:
            print(f"  ... {idx}/{len(files)}", flush=True)

    print(f"\n片段 {len(files)} 个（改写 {touched}），剔除孤立尖刺 {spikes} 帧，"
          f"修复绕轴翻滚 {flips} 帧，整条换掌背分支 {shifted} 条臂")

    rows = [
        row("手部世界转角/帧 修正前", agg.get("handWorldStepBefore", [])),
        row("手部世界转角/帧 修正后", agg.get("handWorldStepAfter", [])),
        row("前臂世界转角/帧 修正前", agg.get("foreWorldStepBefore", [])),
        row("前臂世界转角/帧 修正后", agg.get("foreWorldStepAfter", [])),
        row("手指局部转角/帧 修正前", agg.get("fingerStepBefore", [])),
        row("手指局部转角/帧 修正后", agg.get("fingerStepAfter", [])),
    ]
    if tip_before:
        rows.append(row("指尖世界位移 cm/帧 修正前", tip_before))
        rows.append(row("指尖世界位移 cm/帧 修正后", tip_after))
    rows = [r for r in rows if r]

    print(f"\n{'指标':30s}{'均值':>8s}{'p95':>8s}{'最大':>8s}{'超30°%':>9s}{'超60°%':>9s}")
    for r in rows:
        print(f"{r['指标']:30s}{r['均值']:8.2f}{r['p95']:8.2f}{r['最大']:8.1f}"
              f"{r['超30度']:9.2f}{r['超60度']:9.2f}")

    if args.report is not None:
        out = dict(clips=len(files), touched=touched, spikes=spikes, rollFlips=flips,
                   branchShift=shifted, opts=opts, metrics=rows)
        if args.report:
            Path(args.report).parent.mkdir(parents=True, exist_ok=True)
            Path(args.report).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
            print("\n报告", args.report)
        else:
            print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
