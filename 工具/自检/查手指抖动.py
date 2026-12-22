# -*- coding: utf-8 -*-
"""手指关节的高频抖动指标（角加加速度），用来判断"颤抖"到底还剩多少。

指标：
  step  = 相邻帧转角（度）
  jerk  = 相邻帧转角的二阶差分（度），肉眼抖动主要看它
  rev   = "方向反转率"：相邻两帧的转动方向夹角 >120° 的比例（来回抖的特征）
"""
import json, sys
from pathlib import Path
import numpy as np

sys.path.insert(0, '工具')
from importlib import import_module  # noqa: E402

sys.stdout.reconfigure(encoding='utf-8')
ap = import_module('动作后处理')

PAD = ap.PAD
SIDES = ('L', 'R')
FING = [f'Bip001_{s}_Finger{f}{t}' for s in SIDES for f in '01234' for t in ('', '1', '2')]


def log_map(q):
    """四元数 → 旋转向量（弧度*轴）"""
    q = ap.qn(q)
    if q[3] < 0:
        q = -q
    w = min(1.0, q[3])
    ang = 2 * np.arccos(w)
    s = np.sqrt(max(0.0, 1 - w * w))
    if s < 1e-8:
        return np.zeros(3)
    return q[:3] / s * ang


def clip_stats(path):
    clip = json.loads(Path(path).read_text(encoding='utf-8'))
    tr = {t['name'].split('.')[0]: t for t in clip['tracks'] if t['type'] == 'quaternion'}
    steps, jerks, revs = [], [], []
    for name in FING:
        if name not in tr:
            continue
        qs = ap.align_hemisphere(ap.track_frames(tr[name]))
        n = len(qs)
        ds = [log_map(ap.qmul(ap.qconj(qs[i]), qs[i + 1])) for i in range(n - 1)]
        for i in range(PAD, n - PAD - 1):
            steps.append(np.degrees(np.linalg.norm(ds[i])))
        for i in range(PAD + 1, n - PAD - 1):
            jerks.append(np.degrees(np.linalg.norm(ds[i] - ds[i - 1])))
            a, b = np.linalg.norm(ds[i - 1]), np.linalg.norm(ds[i])
            if a > 1e-6 and b > 1e-6:
                cosang = float(np.dot(ds[i - 1], ds[i]) / (a * b))
                revs.append(1.0 if cosang < -0.5 else 0.0)
    return np.array(steps), np.array(jerks), np.array(revs)


def run(label, paths):
    S, J, R = [], [], []
    for p in paths:
        s, j, r = clip_stats(p)
        S.append(s); J.append(j); R.append(r)
    s = np.concatenate(S); j = np.concatenate(J); r = np.concatenate(R)
    print(f'{label:22s} 转角/帧 均值 {s.mean():5.2f} p95 {np.percentile(s,95):5.2f}  |  '
          f'抖动(jerk) 均值 {j.mean():5.2f} p95 {np.percentile(j,95):5.2f}  |  '
          f'方向反转率 {r.mean()*100:5.1f}%  n={s.size}')


files = sorted(Path(sys.argv[1] if len(sys.argv) > 1 else '工具/自检/样本').glob('*.json'))
print(f'{len(files)} 个片段：')
run('修正前', files)
if len(sys.argv) <= 1:
    run('修正后', [Path('句库/手语动作/clips') / f.name for f in files])
    print()
    sample = sorted(Path('句库/手语动作/clips').glob('*.json'))[::60]
    run('全量抽样 修正后', sample)
