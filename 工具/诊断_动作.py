# -*- coding: utf-8 -*-
"""动作片段的骨骼正向运动学（FK）诊断：看世界空间里到底发生了什么。

只读，不改文件。用来区分「四元数符号/局部表示问题」和「真的在世界空间里乱跳」。
"""
import json, math, sys
from pathlib import Path
import numpy as np

sys.stdout.reconfigure(encoding='utf-8')

BONE_JSON = Path('工具/模型骨骼.json')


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
    return q / n if n > 1e-9 else np.array([0., 0., 0., 1.])


def qrot(q, v):
    q = qnorm(q)
    u = q[:3]
    w = q[3]
    t = 2.0 * np.cross(u, v)
    return v + w * t + np.cross(u, t)


def qangle_vec(a, b):
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    if na < 1e-9 or nb < 1e-9:
        return 0.0
    d = max(-1.0, min(1.0, float(np.dot(a, b) / na / nb)))
    return math.degrees(math.acos(d))


def qangle(a, b):
    d = min(1.0, abs(float(np.dot(qnorm(a), qnorm(b)))))
    return math.degrees(2 * math.acos(d))


def load_skeleton():
    d = json.loads(BONE_JSON.read_text(encoding='utf-8'))
    return d['bones']


def fk(bones, overrides):
    """overrides: {bone: quaternion} 覆盖局部旋转。返回 name -> (worldQuat, worldPos)"""
    order = []
    seen = set()

    def visit(n):
        if n in seen or n not in bones:
            return
        p = bones[n]['parent']
        if p in bones:
            visit(p)
        seen.add(n)
        order.append(n)

    for n in bones:
        visit(n)
    world = {}
    for n in order:
        b = bones[n]
        loc_q = overrides.get(n, b['quat'])
        loc_p = b['pos']
        p = b['parent']
        if p in world:
            pq, pp = world[p]
            wq = qmul(pq, loc_q)
            wp = pp + qrot(pq, loc_p)
        else:
            wq = loc_q
            wp = np.array(loc_p, float)
        world[n] = (wq, wp)
    return world


def per_frame(clip, bones, rest_pose=None):
    tracks = {t['name'].split('.')[0]: t for t in clip['tracks'] if t['type'] == 'quaternion'}
    if not tracks:
        return []
    times = next(iter(tracks.values()))['times']
    out = []
    for i in range(len(times)):
        ov = dict(rest_pose or {})
        for name, t in tracks.items():
            v = t['values'][i * 4:i * 4 + 4]
            ov[name] = np.array(v, float)
        out.append(fk(bones, ov))
    return out


if __name__ == '__main__':
    bones = load_skeleton()
    clip = json.loads(Path('句库/手语动作/clips/user_c431b50f_c431.json').read_text(encoding='utf-8'))
    frames = per_frame(clip, bones)
    print('帧数', len(frames))
    tips = ['Bip001_L_Finger02', 'Bip001_L_Finger42', 'Bip001_R_Finger02', 'Bip001_R_Finger42']
    for side in ('L', 'R'):
        hand = f'Bip001_{side}_Hand'
        tipn = f'Bip001_{side}_Finger22'
        wq = [f[hand][0] for f in frames]
        pw = [f[hand][1] for f in frames]
        pt = [f[tipn][1] for f in frames]
        loc = [f[hand][0] for f in frames]
        print(f'\n== {hand} ==')
        print(' 世界四元数相邻帧转角:', np.round([qangle(wq[i], wq[i+1]) for i in range(len(wq)-1)], 1))
        print(' 手腕世界位移(cm)   :', np.round([np.linalg.norm(pw[i+1]-pw[i])*100 for i in range(len(pw)-1)], 1))
        print(' 中指尖世界位移(cm) :', np.round([np.linalg.norm(pt[i+1]-pt[i])*100 for i in range(len(pt)-1)], 1))
        d = [pt[i] - pw[i] for i in range(len(pw))]
        print(' 指根→指尖向量转角  :', np.round([qangle_vec(d[i], d[i+1]) for i in range(len(d)-1)], 1))
