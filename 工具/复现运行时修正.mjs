// 在 Node 里复现「运行修正」对某一帧到底做了什么：手腕位置、推离量、肘部朝向。
// 用法：node 工具/复现运行时修正.mjs <片段目录> <片段名> <t秒>
import fs from 'node:fs';
import path from 'node:path';
import * as THREE from '../网页/第三方/three/three.module.js';
import { 动作修正 } from '../网页/js/动作修正.js';

const [, , dir, clipName, tArg] = process.argv;
const T = Number(tArg || '2.88');
const FPS = 25;
const PAD = 6;

const boneData = JSON.parse(fs.readFileSync('工具/模型骨骼.json', 'utf8')).bones;
const root = new THREE.Group();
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

const clip = JSON.parse(fs.readFileSync(path.join(dir, clipName + '.json'), 'utf8'));
const tracks = clip.tracks.filter((t) => t.type === 'quaternion');
const n = tracks[0].times.length;
const frame = Math.round(PAD + T * FPS);

function applyFrame(i) {
  for (const [, b] of bones) {
    b.position.fromArray(b.userData.rest.pos);
    b.quaternion.fromArray(b.userData.rest.quat);
  }
  for (const tr of tracks) {
    const b = bones.get(tr.name.split('.')[0]);
    if (!b) continue;
    b.quaternion.set(tr.values[i * 4], tr.values[i * 4 + 1], tr.values[i * 4 + 2], tr.values[i * 4 + 3]);
  }
  root.updateMatrixWorld(true);
}

const wp = (name) => {
  const v = new THREE.Vector3();
  bones.get(name).getWorldPosition(v);
  return `[${[v.x, v.y, v.z].map((x) => (x * 100).toFixed(1)).join(',')}]`;
};

const fixer = new 动作修正(THREE, root, {});

console.log(`片段 ${clipName}  t=${T}s -> 原始帧 ${frame}（共 ${n} 帧）`);
applyFrame(frame);
console.log('原始姿态   L手', wp('Bip001_L_Hand'), ' R手', wp('Bip001_R_Hand'),
  ' 穿模', (fixer.测量() * 100).toFixed(2), 'cm');

for (let k = 1; k <= 6; k += 1) {
  fixer.update(1 / FPS, true);          // 正常播放：一帧一次
  root.updateMatrixWorld(true);
  const info = fixer._last;
  console.log(`第 ${k} 帧修正后 L手`, wp('Bip001_L_Hand'), ' R手', wp('Bip001_R_Hand'),
    ` 推离 L=${(info.推离.L * 100).toFixed(1)}cm R=${(info.推离.R * 100).toFixed(1)}cm`,
    ` 残余=${(info.残余 * 100).toFixed(2)}cm`);
  applyFrame(frame);                     // 模拟播放器：下一帧 mixer 重新写入原姿态
}
