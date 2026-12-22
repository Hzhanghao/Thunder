// 复刻 三维舞台.playClip 的裁垫帧判据，看看两个版本算出来的片段时长是否一致。
import fs from 'node:fs';
import path from 'node:path';

const PAD = 6;
function analyze(file) {
  const clip = JSON.parse(fs.readFileSync(file, 'utf8'));
  const srcTracks = clip.tracks || [];
  const srcTimes = srcTracks[0]?.times;
  let s = 0; let e = srcTimes ? srcTimes.length - 1 : 0; let offset = 0;
  if (srcTimes && srcTimes.length > PAD * 2 + 2) {
    const stride = 4;
    const v = srcTracks[0].values;
    const same = (i, j) => {
      for (let k = 0; k < stride; k += 1) if (Math.abs(v[i * stride + k] - v[j * stride + k]) > 1e-4) return false;
      return true;
    };
    const last = srcTimes.length - 1;
    if (same(0, PAD - 1) && same(last, last - PAD + 1)) {
      s = PAD; e = last - PAD; offset = srcTimes[s];
    }
  }
  const dur = srcTimes[e] - offset;
  return { name: path.basename(file), raw: srcTimes.length, s, e, dur: +dur.toFixed(3), firstTrack: srcTracks[0].name };
}

for (const f of process.argv.slice(2)) console.log(analyze(f));
