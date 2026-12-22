# -*- coding: utf-8 -*-
"""动作质量验收扫描（只读）：手/腕/臂/指的转角、急动与方向反转率。

用法:
  python -I 工具/质量验收.py --dir 句库/手语动作/clips
  python -I 工具/质量验收.py --dir <新目录> --baseline <旧 zip 或目录>
"""
from __future__ import annotations
import argparse, glob, io, json, math, os, sys, time, zipfile
from pathlib import Path
import numpy as np

PAD = 6

def qnorm(a):
    n = np.linalg.norm(a, axis=-1, keepdims=True)
    return a / np.where(n > 1e-9, n, 1.0)

def qmul(a, b):
    ax, ay, az, aw = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    bx, by, bz, bw = b[..., 0], b[..., 1], b[..., 2], b[..., 3]
    return np.stack([
        aw*bx + ax*bw + ay*bz - az*by, aw*by - ax*bz + ay*bw + az*bx,
        aw*bz + ax*by - ay*bx + az*bw, aw*bw - ax*bx - ay*by - az*bz], axis=-1)

def qconj(q):
    return np.concatenate([-q[..., :3], q[..., 3:]], axis=-1)

def align(q):
    out = q.copy()
    for i in range(1, len(out)):
        if np.dot(out[i], out[i - 1]) < 0:
            out[i] = -out[i]
    return out

def steps_vec(q):
    q = align(q)
    r = qmul(q[1:], qconj(q[:-1]))
    w = np.clip(np.abs(r[:, 3]), 0, 1)
    ang = np.degrees(2 * np.arccos(w))
    s = np.sqrt(np.clip(1 - w * w, 0, 1))
    ax = r[:, :3] / np.where(s[:, None] > 1e-9, s[:, None], 1)
    ax = ax * np.where(r[:, 3] < 0, -1.0, 1.0)[:, None]
    return ang, ax

def load_clip_rows(source, name):
    """source 可以是目录路径或 zip 路径。"""
    if source.endswith('.zip'):
        z = zipfile.ZipFile(source)
        cands = [n for n in z.namelist() if os.path.basename(n) == name]
        if not cands:
            return None
        return json.loads(z.read(cands[0]).decode('utf-8'))
    p = os.path.join(source, name)
    if not os.path.exists(p):
        return None
    return json.loads(io.open(p, encoding='utf-8').read())

def scan_source_clip(clip):
    tr = {}
    for t in clip.get('tracks', []):
        if t.get('type') != 'quaternion':
            continue
        tr[t['name'].split('.')[0]] = qnorm(np.asarray(t['values'], float).reshape(-1, 4))
    if not tr:
        return None
    n = len(next(iter(tr.values())))
    if n < PAD * 2 + 4:
        return None
    lo, hi = PAD, n - PAD
    groups = {k: [] for k in ('finger', 'hand', 'hand_world', 'forearm', 'upper')}
    for side in ('L', 'R'):
        up = tr.get(f'Bip001_{side}_UpperArm')
        fo = tr.get(f'Bip001_{side}_Forearm')
        ha = tr.get(f'Bip001_{side}_Hand')
        if ha is not None:
            groups['hand'].append(ha[lo:hi])
        if up is not None and fo is not None and ha is not None:
            groups['upper'].append(up[lo:hi])
            groups['forearm'].append(qnorm(qmul(up[lo:hi], fo[lo:hi])))
            groups['hand_world'].append(qnorm(qmul(qmul(up[lo:hi], fo[lo:hi]), ha[lo:hi])))
        for fn in [f'Bip001_{side}_Finger{x}' for x in ('0', '01', '02', '1', '11', '12', '2', '21', '22', '3', '31', '32', '4', '41', '42')]:
            q = tr.get(fn)
            if q is not None:
                groups['finger'].append(q[lo:hi])
    out = {}
    for g, arrs in groups.items():
        if not arrs:
            continue
        angs, rev, tot, thr = [], 0, 0, (2.0 if g == 'finger' else 3.0)
        for q in arrs:
            a, ax = steps_vec(q)
            if len(a) < 3:
                continue
            angs.append(a)
            dotv = np.sum(ax[1:] * ax[:-1], axis=1)
            mask = (a[1:] > thr) & (a[:-1] > thr)
            rev += int((dotv[mask] < -0.3).sum())
            tot += int(mask.sum())
        if not angs:
            continue
        allang = np.concatenate(angs)
        jerk = float(np.mean([np.abs(np.diff(a)).mean() for a in angs if len(a) > 1]))
        out[g] = dict(mean=float(allang.mean()), p95=float(np.percentile(allang, 95)),
                      max=float(allang.max()), jerk=jerk, rev=rev, revn=tot)
    return out

def summarize(label, files, loader):
    acc = {g: dict(angs=[], jerks=[], maxs=[], rev=0, revn=0) for g in ('finger', 'hand', 'hand_world', 'forearm', 'upper')}
    nclip = 0
    for name in files:
        clip = loader(name)
        if clip is None:
            continue
        r = scan_source_clip(clip)
        if not r:
            continue
        nclip += 1
        for g, d in r.items():
            acc[g]['jerks'].append(d['jerk']); acc[g]['maxs'].append(d['max'])
            acc[g]['rev'] += d['rev']; acc[g]['revn'] += d['revn']
    print(f'\n== {label}  ({nclip} clips) ==')
    for g in ('hand_world', 'hand', 'forearm', 'upper', 'finger'):
        a = acc[g]
        if not a['jerks']:
            continue
        revrate = a['rev'] / max(1, a['revn']) * 100
        print(f'  {g:10s} clip_mean_max {np.mean(a["maxs"]):5.1f}°  clip_mean_jerk {np.mean(a["jerks"]):5.2f}°  reversal {revrate:5.2f}% ({a["rev"]}/{a["revn"]})')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dir', default='句库/手语动作/clips')
    ap.add_argument('--baseline', default='')
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    files = sorted(os.path.basename(p) for p in glob.glob(str(Path(args.dir) / '*.json')))
    if args.baseline:
        bnames = []
        if args.baseline.endswith('.zip'):
            bnames = sorted({os.path.basename(n) for n in zipfile.ZipFile(args.baseline).namelist() if n.endswith('.json')})
        else:
            bnames = files
        summarize('基线 ' + os.path.basename(args.baseline), bnames, lambda n: load_clip_rows(args.baseline, n))
    summarize('当前 ' + args.dir, files, lambda n: load_clip_rows(args.dir, n))

if __name__ == '__main__':
    main()
