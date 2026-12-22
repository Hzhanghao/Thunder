# -*- coding: utf-8 -*-
"""全量动作片段质量快速扫描（只读）。
输出局部与世界空间的转角/急动统计，用于定位颤抖与突变片段。
用法: python -I 工具/快速质量扫描.py [--dir 句库/手语动作/clips] [--top 20]
"""
from __future__ import annotations
import argparse, glob, io, json, math, sys, time
from pathlib import Path
import numpy as np

PAD = 6

def qnorm(a):
    n = np.linalg.norm(a, axis=-1, keepdims=True)
    return a / np.where(n > 1e-9, n, 1.0)

def qmul(a, b):
    ax, ay, az, aw = a[...,0], a[...,1], a[...,2], a[...,3]
    bx, by, bz, bw = b[...,0], b[...,1], b[...,2], b[...,3]
    return np.stack([
        aw*bx + ax*bw + ay*bz - az*by,
        aw*by - ax*bz + ay*bw + az*bx,
        aw*bz + ax*by - ay*bx + az*bw,
        aw*bw - ax*bx - ay*by - az*bz,
    ], axis=-1)

def qang_steps(q):
    d = np.abs(np.sum(q[1:] * q[:-1], axis=-1))
    d = np.clip(d, 0, 1)
    return np.degrees(2 * np.arccos(d))

def stats(steps):
    if steps.size == 0:
        return dict(mean=0, p95=0, max=0, gt30=0, gt60=0, jerk=0, rev=0)
    j = np.abs(np.diff(steps)) if steps.size > 1 else np.zeros(1)
    return dict(mean=float(steps.mean()), p95=float(np.percentile(steps, 95)), max=float(steps.max()),
                gt30=float((steps > 30).mean()*100), gt60=float((steps > 60).mean()*100),
                jerk=float(j.mean()))

def scan_file(path):
    clip = json.loads(Path(path).read_text(encoding='utf-8'))
    tr = {}
    for t in clip.get('tracks', []):
        if t.get('type') != 'quaternion': continue
        nm = t['name'].split('.')[0]
        v = np.asarray(t['values'], float).reshape(-1, 4)
        tr[nm] = qnorm(v)
    res = {}
    if not tr: return res
    n = next(iter(tr.values())).shape[0]
    if n < PAD*2 + 4: return res
    lo, hi = PAD, n - PAD  # frames [lo, hi)
    def sel(nm):
        return tr[nm][lo:hi]
    for side in ('L', 'R'):
        # local groups
        groups = {
            'finger': [k for k in tr if f'_{side}_Finger' in k],
            'hand': [f'Bip001_{side}_Hand'] if f'Bip001_{side}_Hand' in tr else [],
            'forearm': [f'Bip001_{side}_Forearm'] if f'Bip001_{side}_Forearm' in tr else [],
            'upper': [f'Bip001_{side}_UpperArm'] if f'Bip001_{side}_UpperArm' in tr else [],
        }
        for g, keys in groups.items():
            steps = []
            for k in keys:
                q = sel(k)
                if len(q) < 2: continue
                steps.append(qang_steps(q))
            if steps:
                res.setdefault(g, []).append(np.concatenate(steps))
        # world hand rotation = Upper * Forearm * Hand
        nm_u, nm_f, nm_h = f'Bip001_{side}_UpperArm', f'Bip001_{side}_Forearm', f'Bip001_{side}_Hand'
        if all(k in tr for k in (nm_u, nm_f, nm_h)):
            up, fo, ha = sel(nm_u), sel(nm_f), sel(nm_h)
            hw = qnorm(qmul(qmul(up, fo), ha))
            hw_steps = qang_steps(hw)
            res.setdefault('hand_world', []).append(hw_steps)
    out = {}
    for g, arrs in res.items():
        out[g] = stats(np.concatenate(arrs))
    # per-clip worst local step & world hand step
    all_steps = []
    for k, q in tr.items():
        if 'Finger' in k or 'Forearm' in k or 'UpperArm' in k or '_Hand' in k:
            s = qang_steps(q[lo:hi])
            if s.size: all_steps.append(s)
    if all_steps:
        a = np.concatenate(all_steps)
        out['all_max'] = float(a.max())
        out['all_gt30'] = float((a > 30).mean()*100)
    hwmax = 0
    for side in ('L','R'):
        nm_u, nm_f, nm_h = f'Bip001_{side}_UpperArm', f'Bip001_{side}_Forearm', f'Bip001_{side}_Hand'
        if all(k in tr for k in (nm_u, nm_f, nm_h)):
            hw = qnorm(qmul(qmul(sel(nm_u), sel(nm_f)), sel(nm_h)))
            hwmax = max(hwmax, float(qang_steps(hw).max()))
    out['hand_world_max'] = hwmax
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dir', default='句库/手语动作/clips')
    ap.add_argument('--top', type=int, default=25)
    ap.add_argument('--only', default='')
    ap.add_argument('--json', default='')
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    files = sorted(glob.glob(str(Path(args.dir)/'*.json')))
    if args.only: files = [f for f in files if args.only in Path(f).stem]
    t0 = time.time()
    rows = []
    for i, f in enumerate(files):
        try:
            r = scan_file(f)
        except Exception as e:
            print('skip', f, e); continue
        if r: rows.append((Path(f).stem, r))
        if (i+1) % 200 == 0: print(f'... {i+1}/{len(files)}  {time.time()-t0:.1f}s', flush=True)
    print(f'scanned {len(rows)} clips in {time.time()-t0:.1f}s')
    # summary
    for g in ('finger','hand','forearm','upper','hand_world'):
        vals = [(n, r[g]) for n, r in rows if g in r]
        if not vals: continue
        print(f'\n== {g} ({len(vals)} clips) ==')
        for k in ('mean','p95','max','gt30','gt60','jerk'):
            a = np.array([v[1][k] for v in vals])
            print(f'  {k:6s} mean {a.mean():8.2f}  median {np.median(a):8.2f}  p95 {np.percentile(a,95):8.2f}  max {a.max():8.2f}')
    print('\n== Worst by hand_world_max ==')
    for n, r in sorted(rows, key=lambda x: -x[1].get('hand_world_max', 0))[:args.top]:
        print(f'  {n:42s} hw_max {r.get("hand_world_max",0):6.1f}  local_max {r.get("all_max",0):6.1f}  gt30 {r.get("all_gt30",0):5.2f}%  f_jerk {r.get("finger",{}).get("jerk",0):6.2f}  hw_mean {r.get("hand_world",{}).get("mean",0):6.2f}')
    print('\n== Worst by finger jerk ==')
    for n, r in sorted(rows, key=lambda x: -x[1].get('finger',{}).get('jerk',0))[:args.top]:
        f = r.get('finger', {})
        print(f'  {n:42s} f_jerk {f.get("jerk",0):6.2f}  f_mean {f.get("mean",0):6.2f}  f_p95 {f.get("p95",0):6.2f}  f_max {f.get("max",0):6.1f}  hw_max {r.get("hand_world_max",0):6.1f}')
    if args.json:
        Path(args.json).write_text(json.dumps({n: r for n, r in rows}, ensure_ascii=False), encoding='utf-8')

if __name__ == '__main__':
    main()
