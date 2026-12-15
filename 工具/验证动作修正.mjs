// 无头验证：用线上真代码（网页/js/动作修正.js）评估
//   1) 碰撞修正前后，手部穿模的「帧占比 / 平均深度 / 最大深度」
//   2) 运行时去抖前后，指尖在世界空间里的抖动（cm/帧）
// 骨架来自 工具/模型骨骼.json（躯干与线上完全一致，手臂由片段驱动）。
//
// 用法：
//   node 工具/验证动作修正.mjs --dir 工具/自检/样本-修正后 [--limit 40] [--no-collide]
import fs from 'node:fs';
import path from 'node:path';
import * as THREE from '../网页/第三方/three/three.module.js';
import { 动作修正 } from '../网页/js/动作修正.js';

const args = process.argv.slice(2);
const arg = (k, d) => {
  const i = args.indexOf('--' + k);
  return i >= 0 ? args[i + 1] : d;
};
const has = (k) => args.includes('--' + k);
const DIR = arg('dir', '工具/自检/样本-修正后');
const LIMIT = Number(arg('limit', '0')) || 0;
const 原样 = has('raw');                 // 只跑数据（不跑运行时修正），用来单独看数据层修复
const FPS = 25;
const DT = 1 / FPS;
const PAD = 6;

const boneData = JSON.parse(fs.readFileSync('工具/模型骨骼.json', 'utf8')).bones;

// ---- 用骨骼数据搭一棵 three 骨骼树（根骨骼用 worldQuat / worldPos）
function buildRig() {
  const root = new THREE.Group();
  root.name = '__root';
  const bones = new Map();
  for (const [name, b] of Object.entries(boneData)) {
    const bone = new THREE.Bone();
    bone.name = name;
    bone.position.fromArray(b.pos);
    bone.quaternion.fromArray(b.quat);
    bone.userData.rest = { pos: b.pos.slice(), quat: b.quat.slice() };
    bones.set(name, bone);
  }
  for (const [name, b] of Object.entries(boneData)) {
    const bone = bones.get(name);
    const parent = bones.get(b.parent);
    if (parent) parent.add(bone);
    else {
      bone.position.fromArray(b.worldPos);
      bone.quaternion.fromArray(b.worldQuat);
      root.add(bone);
    }
  }
  root.updateMatrixWorld(true);
  return { root, bones };
}

function resetPose(bones) {
  for (const [, b] of bones) {
    const r = b.userData.rest;
    b.position.fromArray(r.pos);
    b.quaternion.fromArray(r.quat);
  }
}

function applyClipFrame(bones, tracks, i) {
  resetPose(bones);
  for (const [name, t] of tracks) {
    const b = bones.get(name);
    if (!b) continue;
    b.quaternion.set(
      t.values[i * 4], t.values[i * 4 + 1], t.values[i * 4 + 2], t.values[i * 4 + 3],
    );
  }
}

const 百分位 = (arr, p) => {
  if (!arr.length) return 0;
  const a = arr.slice().sort((x, y) => x - y);
  return a[Math.min(a.length - 1, Math.floor(p * a.length))];
};
const 两位 = (x) => Number(x.toFixed(2));

const files = fs.readdirSync(DIR).filter((f) => f.endsWith('.json')).sort();
const use = LIMIT ? files.slice(0, LIMIT) : files;

const 汇总 = {
  帧数: 0,
  穿模前: [], 穿模后: [],
  分项前: { 躯干: 0, 头: 0, 手臂: 0, 手对手: 0 },
  分项后: { 躯干: 0, 头: 0, 手臂: 0, 手对手: 0 },
  分项帧前: { 躯干: 0, 头: 0, 手臂: 0, 手对手: 0 },
  分项帧后: { 躯干: 0, 头: 0, 手臂: 0, 手对手: 0 },
  推离: [],
  指尖抖动前: [], 指尖抖动后: [],
  指尖位移前: [], 指尖位移后: [],
  穿模帧前: 0, 穿模帧后: 0,
  clampTimes: 0,
};

const { root, bones } = buildRig();
const fixer = new 动作修正(THREE, root, {});
const fixerNoDeblur = new 动作修正(THREE, root, { 去抖: false });
const noCollide = new 动作修正(THREE, root, { 碰撞: false });

for (const f of use) {
  const clip = JSON.parse(fs.readFileSync(path.join(DIR, f), 'utf8'));
  const tracks = new Map();
  for (const t of clip.tracks) {
    if (t.type !== 'quaternion') continue;
    tracks.set(t.name.split('.')[0], t);
  }
  const n = tracks.size ? tracks.values().next().value.times.length : 0;
  if (n < PAD * 2 + 3) continue;

  const tips = [];
  for (const s of ['L', 'R']) {
    for (const t of ['Finger02', 'Finger12', 'Finger22', 'Finger32', 'Finger42']) {
      const b = bones.get(`Bip001_${s}_${t}`);
      if (b) tips.push(b);
    }
  }

  const 前Tip = new Map();
  const 后Tip = new Map();
  let prevA = null;
  let prevB = null;
  let prevDA = null;
  let prevDB = null;

  for (let i = PAD; i < n - PAD; i += 1) {
    const inside = i >= PAD && i < n - PAD;

    // --- 修正前：只应用片段，不跑修正
    applyClipFrame(bones, tracks, i);
    root.updateMatrixWorld(true);
    const 前 = noCollide.测量明细();
    const 前max = Math.max(前.躯干, 前.头, 前.手臂, 前.手对手);
    if (inside) {
      汇总.穿模前.push(前max);
      if (前max > 0) 汇总.穿模帧前 += 1;
      for (const k of Object.keys(汇总.分项前)) {
        if (前[k] > 汇总.分项前[k]) 汇总.分项前[k] = 前[k];
        if (前[k] > 0) 汇总.分项帧前[k] += 1;
      }
    }
    const A = tips.map((b) => new THREE.Vector3().setFromMatrixPosition(b.matrixWorld));
    if (prevA) {
      const d = A.map((p, k) => p.distanceTo(prevA[k]) * 100);
      const dd = prevDA ? d.map((x, k) => Math.abs(x - prevDA[k])) : null;
      汇总.指尖位移前.push(...d);
      if (dd) 汇总.指尖抖动前.push(...dd);
      prevDA = d;
    }
    prevA = A;

    // --- 修正后：同一帧跑线上代码
    applyClipFrame(bones, tracks, i);
    root.updateMatrixWorld(true);
    if (!原样) fixer.update(DT);
    root.updateMatrixWorld(true);
    const 后 = fixer.测量明细();
    const 后max = Math.max(后.躯干, 后.头, 后.手臂, 后.手对手);
    if (inside) {
      汇总.穿模后.push(后max);
      if (后max > 0) 汇总.穿模帧后 += 1;
      for (const k of Object.keys(汇总.分项后)) {
        if (后[k] > 汇总.分项后[k]) 汇总.分项后[k] = 后[k];
        if (后[k] > 0) 汇总.分项帧后[k] += 1;
      }
      if (fixer._last.推离.L === 0.055 || fixer._last.推离.R === 0.055) 汇总.clampTimes += 1;
    }
    汇总.推离.push(Math.max(fixer._last.推离.L, fixer._last.推离.R));
    const B = tips.map((b) => new THREE.Vector3().setFromMatrixPosition(b.matrixWorld));
    if (prevB) {
      const d = B.map((p, k) => p.distanceTo(prevB[k]) * 100);
      const dd = prevDB ? d.map((x, k) => Math.abs(x - prevDB[k])) : null;
      汇总.指尖位移后.push(...d);
      if (dd) 汇总.指尖抖动后.push(...dd);
      prevDB = d;
    }
    prevB = B;
    汇总.帧数 += 1;
  }
}

const pct = (a) => (a.length ? (a.filter((x) => x > 0).length / a.length) * 100 : 0);
const mean = (a) => (a.length ? a.reduce((s, x) => s + x, 0) / a.length : 0);
const posMean = (a) => {
  const p = a.filter((x) => x > 0);
  return p.length ? p.reduce((s, x) => s + x, 0) / p.length : 0;
};

console.log(`\n目录 ${DIR}  片段 ${use.length}  内部帧 ${汇总.帧数}（每帧含左右手）`);
console.log('\n== 穿模（越界深度，已扣 9mm 贴合余量）==');
const fmt = (x) => (x * 100).toFixed(2);
console.log(`  有穿模的帧占比   修正前 ${((汇总.穿模帧前 / 汇总.帧数) * 100).toFixed(1)}%`
  + `  →  修正后 ${((汇总.穿模帧后 / 汇总.帧数) * 100).toFixed(1)}%`);
console.log(`  平均深度(cm)     修正前 ${fmt(mean(汇总.穿模前.filter((x) => x > 0)))}`
  + `  →  修正后 ${fmt(mean(汇总.穿模后.filter((x) => x > 0)))}`);
console.log(`  最大深度(cm)     修正前 ${fmt(Math.max(0, ...汇总.穿模前))}`
  + `  →  修正后 ${fmt(Math.max(0, ...汇总.穿模后))}`);
console.log('  分项（最大深度 cm / 有穿模帧占比 %）:');
for (const k of Object.keys(汇总.分项前)) {
  console.log(`    ${k.padEnd(6, '　')} 前 ${fmt(汇总.分项前[k]).padStart(6)} (${((汇总.分项帧前[k] / 汇总.帧数) * 100).toFixed(1)}%)`
    + `   后 ${fmt(汇总.分项后[k]).padStart(6)} (${((汇总.分项帧后[k] / 汇总.帧数) * 100).toFixed(1)}%)`);
}
console.log(`  推离量 cm: 平均 ${fmt(mean(汇总.推离))}  p95 ${fmt(百分位(汇总.推离, 0.95))}`
  + `  最大 ${fmt(Math.max(0, ...汇总.推离))}（上限 ${(fixer.参数.maxPush * 100).toFixed(1)}cm）`);

console.log('\n== 指尖世界抖动（肉眼看到的"抖"）==');
console.log(`  单帧位移 cm   修正前 均值 ${两位(mean(汇总.指尖位移前))} p95 ${两位(百分位(汇总.指尖位移前, 0.95))}`
  + `  →  修正后 均值 ${两位(mean(汇总.指尖位移后))} p95 ${两位(百分位(汇总.指尖位移后, 0.95))}`);
console.log(`  方向突变 cm   修正前 均值 ${两位(mean(汇总.指尖抖动前))} p95 ${两位(百分位(汇总.指尖抖动前, 0.95))}`
  + `  →  修正后 均值 ${两位(mean(汇总.指尖抖动后))} p95 ${两位(百分位(汇总.指尖抖动后, 0.95))}`);
