#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从用户自录的音节视频（A/B/C/D）提取稳定手形，重定向成左手姿势。

视频里举起的是画面右侧的手，未镜像画面里就是左手；不做 mirror_frame，
直接按左手重定向，模型呈现的动作和视频完全一致（不镜像）。
用法（mp venv）：
  C:/Users/seabot/.venvs/mp312/Scripts/python.exe -I 工具/提取用户音节.py
输出：
  工具/用户音节姿势.json   （只包含 A/B/C/D 的左手骨骼）
  工具/数据/用户音节报告.json
"""
from __future__ import annotations

import json
import os
import sys

import cv2

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from 动捕重定向 import build_clip, Rig  # noqa: E402
from 提取拼音姿势 import frame_from_image, make_processors, mirror_frame  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RIG = os.path.join(ROOT, "工具", "模型骨骼.json")
OUT_POSE = os.path.join(ROOT, "工具", "用户音节姿势.json")
OUT_REPORT = os.path.join(ROOT, "工具", "数据", "用户音节报告.json")
FRAMES_DIR = os.path.join(ROOT, "工具", "数据", "用户音节取帧")
REPEAT = 24

VIDEOS = {s: os.path.join(ROOT, "素材", "用户音节", s + ".mp4") for s in ("A", "B", "C", "D")}


def read_upright(cap):
    """mp312 里的 OpenCV 4.x 不按旋转元数据转正；手动按 meta 旋转。"""
    ok, im = cap.read()
    if not ok:
        return ok, im
    meta = cap.get(getattr(cv2, "CAP_PROP_ORIENTATION_META", 48)) or 0
    if meta == 270:
        im = cv2.rotate(im, cv2.ROTATE_90_COUNTERCLOCKWISE)
    elif meta == 90:
        im = cv2.rotate(im, cv2.ROTATE_90_CLOCKWISE)
    elif meta == 180:
        im = cv2.rotate(im, cv2.ROTATE_180)
    elif im.shape[0] < im.shape[1]:
        im = cv2.rotate(im, cv2.ROTATE_90_COUNTERCLOCKWISE)
    return True, im


def pick_hand(fr):
    """选出举起来的那只手：假设画面里最高的手就是被演示的手。"""
    hs = [h for h in (fr.get("hands") or []) if h.get("n")]
    if not hs:
        return None
    h = min(hs, key=lambda x: sum(x["n"][i * 3 + 1] for i in range(21)) / 21)
    mean_y = sum(h["n"][i * 3 + 1] for i in range(21)) / 21
    return h if mean_y < 0.72 else None


def force_left(fr, hand):
    """镜头前抬起的是画面右侧的手=左手；只保留手部关键点，把它分配给 L 侧。"""
    out = dict(fr)
    p2 = list(fr.get("pose2d") or [0.0] * 33)
    while len(p2) < 33:
        p2.append(0.0)
    p2[7 * 3], p2[7 * 3 + 1] = hand["n"][0], hand["n"][1]  # 左手腕对手部关键点
    p2[8 * 3], p2[8 * 3 + 1] = -10.0, -10.0               # 右手腕放远处
    out["pose2d"] = p2
    out["hands"] = [hand]
    return out


def hand_vel_pts(ha, hb):
    if not ha or not hb or not ha.get("n") or not hb.get("n"):
        return 1.0
    a, b = ha["n"], hb["n"]
    total = 0.0
    for i in range(21):
        dx = a[i * 3] - b[i * 3]
        dy = a[i * 3 + 1] - b[i * 3 + 1]
        total += (dx * dx + dy * dy) ** 0.5
    return total / 21


def main():
    holistic, hands = make_processors()
    rig = Rig(RIG)
    poses, report = {}, {}

    for syl, path in VIDEOS.items():
        cap = cv2.VideoCapture(path)
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        dur = n / fps
        lo, hi = dur * 0.08, dur * 0.7
        times, frames = [], []
        t = lo
        while t <= hi:
            cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
            ok, im = read_upright(cap)
            if not ok:
                break
            frames.append(mirror_frame(frame_from_image(im, holistic, hands)))
            times.append(round(t, 2))
            t += 0.1
        hands_by_frame = [pick_hand(fr) for fr in frames]
        scored = []
        for i, h in enumerate(hands_by_frame):
            if not h:
                continue
            v_prev = hand_vel_pts(hands_by_frame[i - 1], h) if i > 0 else 1.0
            v_next = hand_vel_pts(h, hands_by_frame[i + 1]) if i + 1 < len(frames) else 1.0
            scored.append((max(v_prev, v_next), i))
        # 取“最早的稳定保持帧”：动作开始后第一个低速帧，避免选到抬手前/放下后的静止段
        steady = [x for x in scored if x[0] <= 0.008]
        if steady:
            vel, i = steady[0]
        elif scored:
            vel, i = min(scored)
        else:
            i = min(range(len(frames)), key=lambda k: abs(times[k] - 1.0))
            vel = None
        fr = force_left(frames[i], hands_by_frame[i])
        side, score = "L", None
        os.makedirs(FRAMES_DIR, exist_ok=True)
        cap.set(cv2.CAP_PROP_POS_MSEC, times[i] * 1000)
        ok, im = read_upright(cap)
        if ok:
            ok2, buf = cv2.imencode(".jpg", im)
            if ok2:
                with open(os.path.join(FRAMES_DIR, f"{syl}_{times[i]:.2f}s.jpg"), "wb") as f:
                    f.write(buf.tobytes())
        lmjson = {"video": "user_" + syl, "fps": 25, "width": 1080, "height": 1920,
                  "frames": [fr] * REPEAT}
        clip = build_clip(rig, lmjson)
        mid = 6 + REPEAT // 2
        pose = {}
        for tr in clip["tracks"]:
            bone = tr["name"].split(".")[0]
            if bone.startswith("Bip001_L_"):
                pose[bone] = [round(tr["values"][mid * 4 + k], 6) for k in range(4)]
        poses[syl] = pose
        report[syl] = {"time": times[i], "raised": side, "raise_score": score,
                       "stability": vel, "bones": len(pose),
                       "hand_labels": [(h.get("label"), h.get("score")) for h in (fr.get("hands") or [])]}
        print(syl, "t", times[i], "side", side, "vel", vel, "bones", len(pose),
              "labels", report[syl]["hand_labels"])
        cap.release()

    holistic.close()
    hands.close()
    json.dump(poses, open(OUT_POSE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(report, open(OUT_REPORT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("姿势 ->", OUT_POSE)


if __name__ == "__main__":
    main()
