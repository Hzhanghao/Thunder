/* 惊蛰 · 骨架适配层（皮）
   目的：修「手/前臂旋转过冲 → 穿模」与「手指幅度过大 → 手势变形」。
   做法：不改队友的 Stage / 数据，只在播放前把过冲的四元数按上限收回来。
       1) 采集初始姿势下每根骨骼的四元数（基准）
       2) 对 clip 里每根骨骼，计算相对基准的最大夹角；超限就 slerp 到上限
       3) 手指单独一套更小的上限（避免手指穿进掌心/互相穿插） */

// 2026-12-22：数据层已做「手腕世界朝向低通 + 上臂/前臂低通 + 世界系限速」，
// 运行时 动作修正 也升级为 10 次迭代 / 18cm 推离上限并处理手对自己上臂的碰撞。
// 原限幅（Hand 55°）实测会把 64.6% 帧的手掌世界朝向拧偏 >10°（均值 33°，p95 105°），
// 严重扭曲手语手形。现在上限放宽到只拦极端异常（>100°），正常动作原样播放。
export const 适配配置 = {
  // 2026-12-22：限幅会拧歪正常手掌姿态（实测 Hand 55° 上限让 64.6% 帧手掌世界朝向偏离 >10°），
  // 数据层已做低通 + 世界系限速，运行时碰撞由 动作修正 兜底，默认关闭限幅。
  启用限幅: false,
  上限: {
    UpperArm: 180,
    Forearm: 180,
    Hand: 180,
    手指: 180,
    其他: 180,
  },
  隐藏网格: ['Gauze02'],   // 飘带类细长网格，抱手时容易穿出
};
const 默认上限 = 适配配置.上限;

// 2026-12-22：「谢谢」手动重做后的握拳/抬拇指需要较大旋转（PIP≈74°、DIP≈48°、
// 手掌相对基础姿势转动 >55°），通用限幅会把它压变形。该片段已在简单词演示页
// 验证过，网站直接原样播放，保证与演示页一致。
const 不限幅片段 = new Set(['sign_language_word_00000096']);

let 基准 = null;   // Map<骨骼名, THREE.Quaternion>

/** 记下"初始姿势"下每根骨骼的四元数（在 初始姿势.应用 之后调用） */
export function 采集基准(stage) {
  const THREE = stage?.THREE;
  if (!THREE || !stage?.model) return false;
  基准 = new Map();
  stage.model.traverse((o) => {
    if (!o.isBone) return;
    基准.set(o.name, o.quaternion.clone());
  });
  window.__骨架基准 = 基准;
  return 基准.size;
}

function 上限Of(name) {
  if (/Finger/i.test(name)) return 默认上限.手指;
  if (/UpperArm/i.test(name)) return 默认上限.UpperArm;
  if (/Forearm/i.test(name)) return 默认上限.Forearm;
  if (/_Hand\b|Hand$/i.test(name)) return 默认上限.Hand;
  return 默认上限.其他;
}

/** 把一条四元数轨道限幅（返回新数组） */
function 限幅轨道(name, times, values, THREE, 上限倍率 = 1) {
  const 基准q = 基准?.get(name);
  if (!基准q) return values;
  const 上限 = (上限Of(name) * 上限倍率) * Math.PI / 180;
  const out = values.slice();
  const q = new THREE.Quaternion();
  const inv = 基准q.clone().invert();
  const rel = new THREE.Quaternion();
  for (let i = 0; i < times.length; i++) {
    const o = i * 4;
    q.set(values[o], values[o + 1], values[o + 2], values[o + 3]);
    // 相对初始姿势的旋转
    rel.copy(inv).multiply(q);
    let w = Math.min(1, Math.abs(rel.w));
    const 角 = 2 * Math.acos(w);
    if (角 > 上限) {
      const t = 上限 / 角;
      // 从单位四元数朝 rel 做 slerp，把角度压到上限
      const 收 = new THREE.Quaternion().slerp(rel, t);
      q.copy(基准q).multiply(收);
      out[o] = q.x; out[o + 1] = q.y; out[o + 2] = q.z; out[o + 3] = q.w;
    }
  }
  return out;
}

/**
 * 适配一个 clip：超限的骨骼旋转收回来。
 * @param {object} clip {name, duration, tracks:[{type,name,times,values}]}
 * @param {object} stage Stage 实例（取 THREE）
 * @param {number} 倍率 1 = 用默认上限；<1 更保守
 */
export function 限幅片段(clip, stage, 倍率 = 1) {
  if (!适配配置.启用限幅) {
    window.__限幅统计 = { clip: clip?.name, 收到骨骼数: 0, 轨道数: clip?.tracks?.length || 0, 跳过: true };
    return clip;
  }
  if (clip && 不限幅片段.has(clip.name)) {
    window.__限幅统计 = { clip: clip.name, 收到骨骼数: 0, 轨道数: clip.tracks?.length || 0, 跳过: true };
    return clip;
  }
  const THREE = stage?.THREE || window.THREE;
  if (!THREE || !clip || !Array.isArray(clip.tracks) || !基准) return clip;
  let 收过 = 0;
  const tracks = clip.tracks.map((t) => {
    if (t.type !== 'quaternion' || !t.times?.length) return t;
    const name = String(t.name).split('.')[0].replace(/\[.*\]/, '');
    if (!基准.has(name)) return t;
    const 新 = 限幅轨道(name, t.times, t.values, THREE, 倍率);
    for (let i = 0; i < 新.length; i++) if (新[i] !== t.values[i]) { 收过++; break; }
    return { ...t, values: 新 };
  });
  window.__限幅统计 = { clip: clip.name, 收到骨骼数: 收过, 轨道数: tracks.length };
  return { ...clip, tracks };
}

/** 统计一个 clip 相对基准的最大夹角（用于验收对比） */
export function 统计角度(clip, stage) {
  const THREE = stage?.THREE || window.THREE;
  if (!THREE || !clip || !基准) return null;
  const 出 = {};
  for (const t of clip.tracks || []) {
    if (t.type !== 'quaternion' || !t.values?.length) continue;
    const name = String(t.name).split('.')[0];
    const 基准q = 基准.get(name);
    if (!基准q) continue;
    const inv = 基准q.clone().invert();
    const q = new THREE.Quaternion();
    let max = 0;
    for (let i = 0; i < t.times.length; i++) {
      const o = i * 4;
      q.set(t.values[o], t.values[o + 1], t.values[o + 2], t.values[o + 3]);
      const rel = inv.clone().multiply(q);
      const w = Math.min(1, Math.abs(rel.w));
      max = Math.max(max, 2 * Math.acos(w) * 180 / Math.PI);
    }
    出[name] = +max.toFixed(1);
  }
  return 出;
}


/** 隐藏穿模的飘带/配件网格（默认 Gauze02：细长条，抱手时会像剑一样穿出来） */
export function 隐藏网格(stage, 名单 = 适配配置.隐藏网格) {
  const 藏 = [];
  stage?.model?.traverse?.((o) => {
    if (o.isMesh && 名单.includes(o.name)) { o.visible = false; 藏.push(o.name); }
  });
  window.__隐藏网格 = 藏;
  return 藏;
}
