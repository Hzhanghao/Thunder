// 对比同一片段同一帧：修正前数据 vs 修正后数据，看哪些骨骼的世界位置变了、变了多少。
// 用法：node 工具/对比骨骼位置.mjs <修正前目录> <修正后目录> <片段名> <t秒>
import fs from 'node:fs';
import path from 'node:path';
import * as THREE from '../网页/第三方/three/three.module.js';

const [, , dirA, dirB, clipName, tArg] = process.argv;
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

function setFrame(clip, i) {
  for (const [, b] of bones) {
    b.position.fromArray(b.userData.rest.pos);
    b.quaternion.fromArray(b.userData.rest.quat);
  }
  for (const tr of clip.tracks) {
    if (tr.type !== 'quaternion') continue;
    const b = bones.get(tr.name.split('.')[0]);
    if (!b) continue;
    b.quaternion.set(tr.values[i * 4], tr.values[i * 4 + 1], tr.values[i * 4 + 2], tr.values[i * 4 + 3]);
  }
  root.updateMatrixWorld(true);
}

const A = JSON.parse(fs.readFileSync(path.join(dirA, clipName + '.json'), 'utf8'));
const B = JSON.parse(fs.readFileSync(path.join(dirB, clipName + '.json'), 'utf8'));
const n = A.tracks.find((t) => t.type === 'quaternion').times.length;
const frame = Math.round(PAD + T * FPS);
console.log(`片段 ${clipName}  t=${T}s -> 原始帧 ${frame}（共 ${n} 帧）`);

const posA = new Map();
setFrame(A, frame);
for (const [name] of bones) {
  const v = new THREE.Vector3().setFromMatrixPosition(bones.get(name).matrixWorld);
  posA.set(name, v);
}
setFrame(B, frame);
console.log('\n骨骼                      修正前(cm)                修正后(cm)              位移(cm)');
const rows = [];
for (const [name] of bones) {
  if (name.includes('Finger')) continue;
  const v = new THREE.Vector3().setFromMatrixPosition(bones.get(name).matrixWorld);
  const a = posA.get(name);
  rows.push([name, a, v, a.distanceTo(v) * 100]);
}
for (const [name, a, b, d] of rows) {
  const f = (p) => `[${[p.x, p.y, p.z].map((x) => (x * 100).toFixed(1)).join(',')}]`;
  console.log(`${name.padEnd(24)} ${f(a).padEnd(24)} ${f(b).padEnd(24)} ${d.toFixed(2)}`);
}
