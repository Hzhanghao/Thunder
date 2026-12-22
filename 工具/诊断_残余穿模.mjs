// 诊断：逐片段统计运行时修正后的残余穿模（分部位）与是否贴近自己上臂；输出最差片段清单。
// 用法: node 工具/诊断_残余穿模.mjs --dir 句库/手语动作/clips [--limit 0] [--out 文件]
import fs from 'node:fs';
import path from 'node:path';
import * as THREE from '../网页/第三方/three/three.module.js';
import { 动作修正 } from '../网页/js/动作修正.js';

const args = process.argv.slice(2);
const arg = (k, d) => { const i = args.indexOf('--' + k); return i >= 0 ? args[i + 1] : d; };
const DIR = arg('dir', '句库/手语动作/clips');
const LIMIT = Number(arg('limit', '0')) || 0;
const OUT = arg('out', '');
const boneData = JSON.parse(fs.readFileSync('工具/模型骨骼.json', 'utf8')).bones;
const root = new THREE.Group();
const bones = new Map();
for (const [name, b] of Object.entries(boneData)) {
  const bone = new THREE.Bone(); bone.name = name;
  bone.position.fromArray(b.pos); bone.quaternion.fromArray(b.quat);
  bone.userData.rest = { pos: b.pos.slice(), quat: b.quat.slice() };
  bones.set(name, bone);
}
for (const [name, b] of Object.entries(boneData)) {
  const bone = bones.get(name); const parent = bones.get(b.parent);
  if (parent) parent.add(bone);
  else { bone.position.fromArray(b.worldPos); bone.quaternion.fromArray(b.worldQuat); root.add(bone); }
}
root.updateMatrixWorld(true);
const fixer = new 动作修正(THREE, root, {});

const files = fs.readdirSync(DIR).filter(f => f.endsWith('.json')).sort();
const use = LIMIT ? files.slice(0, LIMIT) : files;
const rows = [];
const FPS = 25, DT = 1 / FPS, PAD = 6;
let totalFrames = 0, residFrames = 0;

function ownArmDepth(fixer) {
  // 测量手部点到“自己同侧上臂/肩部”胶囊的穿透（当前运行时修正未包含此项）
  const B = fixer.bones; if (!B) return { L: 0, R: 0 };
  const out = { L: 0, R: 0 };
  const wp = (b) => new THREE.Vector3().setFromMatrixPosition(b.matrixWorld);
  for (const s of ['L', 'R']) {
    const o = B.sides[s];
    const a = wp(o.up), e = wp(o.fore);
    const pts = fixer._手部点()[s];
    // 简化：手部采样点到上臂线段距离
    const ab = e.clone().sub(a); const len2 = ab.lengthSq();
    for (const pt of pts) {
      const t = Math.max(0, Math.min(1, pt.p.clone().sub(a).dot(ab) / Math.max(1e-12, len2)));
      const q = a.clone().addScaledVector(ab, t);
      const d = pt.p.distanceTo(q);
      const dep = (pt.r + 0.085) - d - fixer.参数.slack;
      if (dep > out[s]) out[s] = dep;
    }
  }
  return out;
}

for (const f of use) {
  const clip = JSON.parse(fs.readFileSync(path.join(DIR, f), 'utf8'));
  const tracks = new Map();
  for (const t of clip.tracks) if (t.type === 'quaternion') tracks.set(t.name.split('.')[0], t);
  const n = tracks.size ? tracks.values().next().value.times.length : 0;
  if (n < PAD * 2 + 3) continue;
  const apply = (i) => {
    for (const [, b] of bones) { b.position.fromArray(b.userData.rest.pos); b.quaternion.fromArray(b.userData.rest.quat); }
    for (const [name, t] of tracks) { const b = bones.get(name); if (b) b.quaternion.set(t.values[i*4], t.values[i*4+1], t.values[i*4+2], t.values[i*4+3]); }
    root.updateMatrixWorld(true);
  };
  fixer.reset();
  // 先把 fixer 状态对齐到第一帧之前的推进（与 验证动作修正 相同：逐帧 apply -> update）
  let fResid = 0, fMax = 0, fOwn = 0, fPush = 0, worstI = -1, worstPart = '';
  const frameHits = [];
  const partsTotal = { 躯干: 0, 头: 0, 手臂: 0, 手对手: 0 };
  const partsMax = { 躯干: 0, 头: 0, 手臂: 0, 手对手: 0 };
  for (let i = PAD; i < n - PAD; i++) {
    apply(i);
    fixer.update(DT, true);
    root.updateMatrixWorld(true);
    const d = fixer.测量明细();
    const mx = Math.max(d.躯干, d.头, d.手臂, d.手对手);
    totalFrames++;
    if (mx > 0.001) {
      fResid++; residFrames++;
      frameHits.push([i, +(mx * 100).toFixed(2), Object.entries(d).filter(([, v]) => v > 0.001).map(([k, v]) => k + ':' + (v * 100).toFixed(1)).join(',')]);
      for (const k of Object.keys(partsTotal)) { if (d[k] > 0.001) partsTotal[k]++; if (d[k] > partsMax[k]) partsMax[k] = d[k]; }
      if (mx > fMax) { fMax = mx; worstI = i; worstPart = Object.entries(d).sort((a,b)=>b[1]-a[1])[0][0]; }
    }
    const own = ownArmDepth(fixer);
    fOwn = Math.max(fOwn, own.L, own.R);
    fPush = Math.max(fPush, fixer._last.推离.L, fixer._last.推离.R);
  }
  const frames = n - 2 * PAD;
  rows.push({
    clip: f, frames, residFrames: fResid, residRatio: +(fResid / frames * 100).toFixed(1),
    maxDepthCm: +(fMax * 100).toFixed(2), maxAtFrame: worstI, maxPart: worstPart,
    ownArmCm: +(fOwn * 100).toFixed(2), pushMaxCm: +(fPush * 100).toFixed(1),
    partsTotal, partsMax: Object.fromEntries(Object.entries(partsMax).map(([k, v]) => [k, +(v * 100).toFixed(2)])),
    hits: frameHits.slice(0, 8),
  });
  if (rows.length % 100 === 0) console.log('...', rows.length, '/', use.length);
}
rows.sort((a, b) => b.maxDepthCm - a.maxDepthCm);
const withResid = rows.filter(r => r.residFrames > 0);
console.log(`clips ${rows.length}, frames ${totalFrames}, residual frames ${residFrames} (${(residFrames/totalFrames*100).toFixed(2)}%)`);
console.log(`clips with residual: ${withResid.length}/${rows.length}`);
const ownTop = [...rows].sort((a, b) => b.ownArmCm - a.ownArmCm).slice(0, 15);
console.log('top residual clips:');
for (const r of rows.slice(0, 25)) console.log(`  ${r.clip.padEnd(42)} max ${String(r.maxDepthCm).padStart(5)}cm @f${r.maxAtFrame} ${r.maxPart || ''} residFrames ${r.residFrames}/${r.frames} (${r.residRatio}%) ownArm ${r.ownArmCm}cm push ${r.pushMaxCm}cm`);
console.log('top own-arm proximity clips (手贴近自己上臂):');
for (const r of ownTop) console.log(`  ${r.clip.padEnd(42)} ownArm ${r.ownArmCm}cm maxDepth ${r.maxDepthCm}cm`);
const aggParts = { 躯干: 0, 头: 0, 手臂: 0, 手对手: 0 };
for (const r of rows) for (const k of Object.keys(aggParts)) aggParts[k] += r.partsTotal[k];
console.log('part frame totals:', JSON.stringify(aggParts));
if (OUT) fs.writeFileSync(OUT, JSON.stringify(rows, null, 1));
