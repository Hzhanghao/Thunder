#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从拼音音节视频的关键帧提取手形，重定向成 3D 姿势。

只处理 工具/数据/拼音音节时间点.json 里每个音节的 sample 帧。
用法（mp venv）：
  C:/Users/seabot/.venvs/mp312/Scripts/python.exe -I 工具/提取拼音姿势.py
输出：
  工具/数据/拼音关键点.json   （30 个音节各一帧关键点）
  工具/拼音手语姿势.json      （30 个音节 × 18 骨骼局部四元数）
"""
from __future__ import annotations

import json
import os
import sys

import cv2
import mediapipe as mp
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from 动捕重定向 import build_clip, Rig, POSE, vec_at  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VIDEO = r"C:/Users/seabot/Downloads/29276704438-1-192.mp4"
TIME_FILE = os.path.join(ROOT, "工具", "数据", "拼音音节时间点.json")
KEY_OUT = os.path.join(ROOT, "工具", "数据", "拼音关键点.json")
POSE_OUT = os.path.join(ROOT, "工具", "拼音手语姿势.json")
RIG = os.path.join(ROOT, "工具", "模型骨骼.json")

POSE_KEEP = [0, 7, 8, 11, 12, 13, 14, 15, 16, 23, 24]
REPEAT = 24


def lm(landmarks, dims=3):
    if landmarks is None:
        return None
    out = []
    for p in landmarks.landmark:
        if dims == 3:
            out.extend([round(p.x, 5), round(p.y, 5), round(p.z, 5)])
        else:
            out.extend([round(p.x, 5), round(p.y, 5), round(p.z, 5), round(p.visibility, 4)])
    return out


def make_processors():
    holistic = mp.solutions.holistic.Holistic(
        static_image_mode=True, model_complexity=1, smooth_landmarks=False,
        refine_face_landmarks=False, min_detection_confidence=0.4,
        min_tracking_confidence=0.4)
    hands = mp.solutions.hands.Hands(
        static_image_mode=True, max_num_hands=2, model_complexity=1,
        min_detection_confidence=0.4, min_tracking_confidence=0.4)
    return holistic, hands


def frame_from_image(im, holistic, hands):
    rgb = cv2.cvtColor(im, cv2.COLOR_BGR2RGB)
    r = holistic.process(rgb)
    hr = hands.process(rgb)
    frame = {"pose": None, "pose2d": None, "hands": []}
    if r.pose_world_landmarks is not None:
        out, out2 = [], []
        for idx in POSE_KEEP:
            p = r.pose_world_landmarks.landmark[idx]
            out.extend([round(p.x, 5), round(p.y, 5), round(p.z, 5), round(p.visibility, 4)])
            n = r.pose_landmarks.landmark[idx]
            out2.extend([round(n.x, 5), round(n.y, 5), round(n.visibility, 4)])
        frame["pose"] = out
        frame["pose2d"] = out2
    if hr.multi_hand_world_landmarks:
        for i, wl in enumerate(hr.multi_hand_world_landmarks):
            lab, score = "", 0.0
            if hr.multi_handedness and i < len(hr.multi_handedness):
                c = hr.multi_handedness[i].classification[0]
                lab, score = c.label, c.score
            frame["hands"].append({"label": lab, "score": round(score, 3),
                                   "w": lm(wl), "n": lm(hr.multi_hand_landmarks[i])})
    return frame


SWAP = [(1, 2), (3, 4), (5, 6), (7, 8), (9, 10)]


def mirror_frame(fr):
    """自拍视频是镜像的：沿竖直面镜像关键点并交换左右，把真实右手还原出来。"""
    out = {"pose": None, "pose2d": None, "hands": []}
    if fr.get("pose"):
        p = fr["pose"][:]
        for i in range(0, len(p), 4):
            p[i] = -p[i]
        for a, b in SWAP:
            p[a * 4:a * 4 + 4], p[b * 4:b * 4 + 4] = p[b * 4:b * 4 + 4], p[a * 4:a * 4 + 4]
        out["pose"] = p
    if fr.get("pose2d"):
        p = fr["pose2d"][:]
        for i in range(0, len(p), 3):
            p[i] = round(1.0 - p[i], 5)
        for a, b in SWAP:
            p[a * 3:a * 3 + 3], p[b * 3:b * 3 + 3] = p[b * 3:b * 3 + 3], p[a * 3:a * 3 + 3]
        out["pose2d"] = p
    for h in fr.get("hands") or []:
        nh = dict(h)
        for key in ("w", "n"):
            if h.get(key):
                v = h[key][:]
                for i in range(0, len(v), 3):
                    v[i] = -v[i]
                nh[key] = v
        out["hands"].append(nh)
    return out


def hand_distance(fa, fb):
    """两帧同一只手的归一化 2D 关键点平均位移，用来找最稳定的保持帧。"""
    ha = max(fa.get("hands") or [], key=lambda h: h.get("score", 0), default=None)
    hb = max(fb.get("hands") or [], key=lambda h: h.get("score", 0), default=None)
    if not ha or not hb or not ha.get("n") or not hb.get("n"):
        return 1.0
    a, b = ha["n"], hb["n"]
    total = 0.0
    for i in range(21):
        dx = a[i * 3] - b[i * 3]
        dy = a[i * 3 + 1] - b[i * 3 + 1]
        total += (dx * dx + dy * dy) ** 0.5
    return total / 21


def grab_frame(cap, t, holistic, hands):
    cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
    ok, im = cap.read()
    if not ok:
        return None
    fr = frame_from_image(im, holistic, hands)
    return mirror_frame(fr)


def pick_sample(cap, item, holistic, hands):
    """在音节段前半段找手部最稳定的时刻：真人会在保持期旋转展示不同角度。"""
    a, b = item["start"], item["end"]
    lo, hi = a + 0.2, a + (b - a) * 0.6
    times, frames = [], []
    t = lo
    while t <= hi:
        fr = grab_frame(cap, t, holistic, hands)
        if fr is not None:
            times.append(round(t, 2))
            frames.append(fr)
        t += 0.1
    # 丢帧处结束排序
    order = sorted(range(len(frames)), key=lambda i: i)
    scored = []
    for i in order:
        if not hand_present(frames[i]):
            continue
        v_prev = hand_distance(frames[i - 1], frames[i]) if i - 1 >= 0 else 1.0
        v_next = hand_distance(frames[i], frames[i + 1]) if i + 1 < len(frames) else 1.0
        scored.append((max(v_prev, v_next), i))
    if not scored:
        fr = grab_frame(cap, a + 0.4, holistic, hands)
        return (a + 0.4, fr, None)
    scored.sort()
    vel, i = scored[0]
    return (times[i], frames[i], round(vel, 5))


def raised_side(frame):
    """哪只手举起来了：手腕 2D y 明显高于肩。返回 ('L'|'R', 分数)。"""
    p2 = frame.get("pose2d")
    if not p2:
        return None, -1e9
    wr = {}
    for s in ("L", "R"):
        wr[s] = p2[POSE["wr" + s] * 3 + 1]
    sh = {}
    for s in ("L", "R"):
        sh[s] = p2[POSE["sh" + s] * 3 + 1]
    score = {s: sh[s] - wr[s] for s in ("L", "R")}  # 越大越举得高
    side = "L" if score["L"] >= score["R"] else "R"
    return side, round(score[side], 4)


def hand_present(frame):
    if not frame.get("hands"):
        return False
    return any(h.get("w") and len(h["w"]) == 63 for h in frame["hands"])


def main():
    cap = cv2.VideoCapture(VIDEO)
    fps_v = cap.get(cv2.CAP_PROP_FPS)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    holistic, hands = make_processors()
    rig = Rig(RIG)
    times = json.load(open(TIME_FILE, encoding="utf-8"))["syllables"]

    keyframes, poses, report = {}, {}, []
    for item in times:
        syl = item["syllable"]
        t, fr, vel = pick_sample(cap, item, holistic, hands)
        if fr is None:
            report.append({"syllable": syl, "error": "no-frame"})
            continue
        side, score = raised_side(fr)
        keyframes[syl] = {"time": round(t, 2), "frame": fr, "raised": side}

        lmjson = {"video": "pinyin_" + syl, "fps": 25, "width": w, "height": h,
                  "frames": [fr] * REPEAT}
        clip = build_clip(rig, lmjson)
        mid = 6 + REPEAT // 2  # 跳过垫帧，取平滑后的中间帧
        pose = {}
        for tr in clip["tracks"]:
            bone = tr["name"].split(".")[0]
            if not bone.startswith("Bip001_%s_" % side):
                continue
            pose[bone] = [round(tr["values"][mid * 4 + k], 6) for k in range(4)]
        poses[syl] = pose
        report.append({"syllable": syl, "time": round(t, 2), "raised": side,
                       "stability": vel, "raise_score": score,
                       "hands": [(h_["label"], h_["score"]) for h_ in fr["hands"]],
                       "bones": len(pose)})
        print(syl, "side", side, "score", score, "t", round(t, 2), "vel", vel, "bones", len(pose),
              "hands", [(h_["label"], h_["score"]) for h_ in fr["hands"]])

    cap.release()
    holistic.close()
    hands.close()
    json.dump(keyframes, open(KEY_OUT, "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(poses, open(POSE_OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(report, open(os.path.join(ROOT, "工具", "数据", "拼音提取报告.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("关键点 ->", KEY_OUT)
    print("姿势 ->", POSE_OUT)


if __name__ == "__main__":
    main()
