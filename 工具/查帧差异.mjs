// 逐轨道对比两个版本在第 78 帧的局部旋转差多少度。
import fs from 'node:fs';

const [, , fileA, fileB, frameArg] = process.argv;
const i = Number(frameArg || 78);
const A = JSON.parse(fs.readFileSync(fileA, 'utf8'));
const B = JSON.parse(fs.readFileSync(fileB, 'utf8'));
const map = (c) => new Map(c.tracks.map((t) => [t.name, t]));
const ma = map(A);
const mb = map(B);
const ang = (a, b) => {
  const dot = Math.min(1, Math.abs(a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3]));
  return (2 * Math.acos(dot) * 180) / Math.PI;
};
const rows = [];
for (const [name, ta] of ma) {
  const tb = mb.get(name);
  if (!tb) { rows.push([name, NaN]); continue; }
  const qa = ta.values.slice(i * 4, i * 4 + 4);
  const qb = tb.values.slice(i * 4, i * 4 + 4);
  rows.push([name, ang(qa, qb)]);
}
rows.sort((x, y) => y[1] - x[1]);
console.log(`第 ${i} 帧，局部旋转差异 >1° 的轨道：`);
for (const [n, d] of rows) {
  if (!(d > 1)) continue;
  console.log(`  ${n.padEnd(34)} ${d.toFixed(1)}°`);
}
console.log(`轨道数 A=${A.tracks.length} B=${B.tracks.length}；时间轴一致=${JSON.stringify(A.tracks[0].times) === JSON.stringify(B.tracks[0].times)}`);
