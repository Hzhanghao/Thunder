#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用 MediaPipe Holistic 从手语词视频里提取身体/双手 3D 关键点。

用法：
  mp-python 工具/动捕提取.py --video 素材/手语词库/sign_language_word_00000017.mp4 --out 素材/手语动作/关键点
  mp-python 工具/动捕提取.py --dir 素材/手语词库 --out 素材/手语动作/关键点 --workers 2

输出每个视频一个 JSON：poseWorld(33×3)、左/右手 world(21×3)、朝向标签。
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed

import cv2
import mediapipe as mp

POSE_KEEP = [0, 7, 8, 11, 12, 13, 14, 15, 16, 23, 24]


def _lm(landmarks, dims=3):
    if landmarks is None:
        return None
    out = []
    for p in landmarks.landmark:
        if dims == 3:
            out.extend([round(p.x, 5), round(p.y, 5), round(p.z, 5)])
        else:
            out.extend([round(p.x, 5), round(p.y, 5), round(p.z, 5), round(p.visibility, 4)])
    return out


def extract_one(path: str):
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        return {"video": os.path.basename(path), "error": "open_failed"}
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    holistic = mp.solutions.holistic.Holistic(
        static_image_mode=False,
        model_complexity=1,
        smooth_landmarks=True,
        refine_face_landmarks=False,
        min_detection_confidence=0.5,
        min_tracking_confidence=0.5,
    )
    hands = mp.solutions.hands.Hands(
        static_image_mode=False,
        max_num_hands=2,
        model_complexity=1,
        min_detection_confidence=0.5,
        min_tracking_confidence=0.5,
    )
    frames = []
    while True:
        ok, im = cap.read()
        if not ok:
            break
        rgb = cv2.cvtColor(im, cv2.COLOR_BGR2RGB)
        r = holistic.process(rgb)
        hr = hands.process(rgb)
        pose = r.pose_world_landmarks
        frame = {
            "pose": None,
            "pose2d": None,
            "hands": [],
        }
        if pose is not None:
            out = []
            out2 = []
            for idx in POSE_KEEP:
                p = pose.landmark[idx]
                out.extend([round(p.x, 5), round(p.y, 5), round(p.z, 5), round(p.visibility, 4)])
                n = r.pose_landmarks.landmark[idx]
                out2.extend([round(n.x, 5), round(n.y, 5), round(n.visibility, 4)])
            frame["pose"] = out
            frame["pose2d"] = out2
        if hr.multi_hand_world_landmarks:
            for i, wl in enumerate(hr.multi_hand_world_landmarks):
                lab = ""
                score = 0.0
                if hr.multi_handedness and i < len(hr.multi_handedness):
                    c = hr.multi_handedness[i].classification[0]
                    lab, score = c.label, c.score
                frame["hands"].append({
                    "label": lab,
                    "score": round(score, 3),
                    "w": _lm(wl),
                    "n": _lm(hr.multi_hand_landmarks[i]),
                })
        frames.append(frame)
    cap.release()
    holistic.close()
    hands.close()
    return {
        "video": os.path.basename(path),
        "fps": round(fps, 2),
        "width": w,
        "height": h,
        "frames": frames,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video")
    ap.add_argument("--dir")
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--skip-existing", action="store_true")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    if args.video:
        files = [args.video]
    elif args.dir:
        files = sorted(glob.glob(os.path.join(args.dir, "*.mp4")))
        if args.limit:
            files = files[: args.limit]
    else:
        raise SystemExit("需要 --video 或 --dir")

    if args.skip_existing:
        files = [f for f in files if not os.path.exists(os.path.join(args.out, os.path.splitext(os.path.basename(f))[0] + ".json"))]
        print("待处理", len(files), "条")

    done = 0
    errors = []
    if len(files) == 1 or args.workers <= 1:
        for f in files:
            res = extract_one(f)
            path = os.path.join(args.out, os.path.splitext(os.path.basename(f))[0] + ".json")
            with open(path, "w", encoding="utf-8") as fp:
                json.dump(res, fp, ensure_ascii=False, separators=(",", ":"))
            done += 1
            if res.get("error"):
                errors.append((f, res["error"]))
            print("完成", done, "/", len(files), os.path.basename(f))
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            futs = {ex.submit(extract_one, f): f for f in files}
            for fut in as_completed(futs):
                f = futs[fut]
                try:
                    res = fut.result()
                except Exception as e:  # noqa: BLE001
                    errors.append((f, repr(e)))
                    continue
                path = os.path.join(args.out, os.path.splitext(os.path.basename(f))[0] + ".json")
                with open(path, "w", encoding="utf-8") as fp:
                    json.dump(res, fp, ensure_ascii=False, separators=(",", ":"))
                done += 1
                if res.get("error"):
                    errors.append((f, res["error"]))
                if done % 20 == 0 or done == len(files):
                    sys.stdout.write("\r完成 %d/%d" % (done, len(files)))
                    sys.stdout.flush()
        print()
    print("输出目录", args.out, "错误", len(errors))
    for f, e in errors[:10]:
        print("错误:", os.path.basename(f), e)


if __name__ == "__main__":
    main()
