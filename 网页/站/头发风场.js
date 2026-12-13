/* 惊蛰 · 风场（皮）
   模型（冰之女皇）自带：
     头发骨骼 Bone_HairA/B/C/D/Side（16 根）
     耳坠骨骼 Bone_EarringsA01_L / R
   动作 clip 只驱动手臂/手指，不碰这些 → 这里接管，做持续微风 + 随机阵风。
   阵风：每隔 3.5~8 秒来一次，持续 0.7~1.4 秒，幅度放大到 2.4~3.2 倍，
        头发与耳坠一起被吹动（耳坠更轻，反应更明显）。 */

let 骨组 = [];          // [{bone, base, 层, 相位, 幅度, 类型}]
let 运行 = false;
let raf = null;
let 上次 = 0;
let 时钟 = 0;

const 参数 = {
  速度: 1.0,
  幅度: 1.0,
  头发最大角: 3.0,      // 度：基础风
  耳坠最大角: 3.5,      // 度：基础风（挂饰更轻，摆更大）
  阵风最小间隔: 3500,   // ms
  阵风最大间隔: 8000,   // ms
  阵风最短持续: 700,    // ms
  阵风最长持续: 1400,   // ms
  阵风放大: 2.8,        // 阵风时幅度倍率
};

/* 阵风状态 */
const 阵风 = {
  下次: 0,        // 下一次阵风的时间点（时钟秒）
  开始: -1,       // 本次阵风开始时间
  持续: 0,        // 持续秒
  强度: 0,        // 0~1 包络
};

let THREE = null;

export function 采集风场骨骼(stage) {
  THREE = stage?.THREE;
  if (!THREE || !stage?.model) return 0;
  骨组 = [];
  stage.model.traverse((o) => {
    if (!o.isBone) return;
    if (/Bone_Hair/i.test(o.name)) {
      骨组.push({ bone: o, base: o.quaternion.clone(), 层: 层级(o.name), 相位: 相位(o.name), 类型: 'hair' });
    } else if (/Bone_Earrings/i.test(o.name)) {
      骨组.push({ bone: o, base: o.quaternion.clone(), 层: 3, 相位: 相位(o.name) + 1.1, 类型: 'earring' });
    }
  });
  window.__风场骨骼 = 骨组.map((x) => x.bone.name);
  console.log('[风] 骨骼', 骨组.length, '根（头发', 骨组.filter((x) => x.类型 === 'hair').length, '/ 耳坠', 骨组.filter((x) => x.类型 === 'earring').length, '）');
  安排下一次阵风(0);
  return 骨组.length;
}

function 层级(name) {
  const m = /(\d{2})/.exec(name);
  return m ? Math.min(4, Math.max(1, parseInt(m[1], 10))) : 2;
}
function 相位(name) {
  let h = 0;
  for (const c of name) h = (h * 31 + c.charCodeAt(0)) % 997;
  return (h / 997) * Math.PI * 2 + (/_L\b|_L_/.test(name) ? 0 : Math.PI * 0.6);
}

function 安排下一次阵风(now) {
  const 间隔 = (参数.阵风最小间隔 + Math.random() * (参数.阵风最大间隔 - 参数.阵风最小间隔)) / 1000;
  阵风.下次 = now + 间隔;
  阵风.开始 = -1;
  window.__下次阵风 = Math.round(间隔 * 10) / 10 + 's';
}

/** 每帧：基础微风 + 阵风包络 */
function 帧(now) {
  if (!运行) return;
  const dt = Math.min(0.05, (now - 上次) / 1000 || 0.016);
  上次 = now;
  时钟 += dt;
  const t = 时钟 * 参数.速度;

  // 阵风触发
  if (阵风.开始 < 0 && 时钟 >= 阵风.下次) {
    阵风.开始 = 时钟;
    阵风.持续 = (参数.阵风最短持续 + Math.random() * (参数.阵风最长持续 - 参数.阵风最短持续)) / 1000;
    window.__阵风次数 = (window.__阵风次数 || 0) + 1;
    console.log('[风] 阵风', (阵风.持续 * 1000).toFixed(0) + 'ms');
  }
  // 阵风包络：进快出慢的钟形
  if (阵风.开始 >= 0) {
    const k = (时钟 - 阵风.开始) / 阵风.持续;
    if (k >= 1) { 阵风.开始 = -1; 阵风.强度 = 0; 安排下一次阵风(时钟); }
    else {
      const 钟形 = Math.sin(Math.PI * Math.min(1, Math.max(0, k)));
      阵风.强度 = Math.pow(钟形, 0.7) * (参数.阵风放大 - 1);   // 0 ~ (放大-1)
    }
  }
  const 风强 = 1 + 阵风.强度;

  // 基础慢速起伏（始终存在的微风）
  const 微风 = 0.6 + 0.4 * Math.sin(t * 0.75 + 0.4) * Math.sin(t * 0.31 + 1.7);
  const 发角 = 参数.头发最大角 * Math.PI / 180 * 参数.幅度 * 风强;
  const 耳角 = 参数.耳坠最大角 * Math.PI / 180 * 参数.幅度 * 风强;

  for (const g of 骨组) {
    const 基准幅 = g.类型 === 'earring' ? 耳角 : 发角;
    const 层增益 = g.类型 === 'earring' ? 1.15 : (0.35 + 0.32 * g.层);
    const 摆A = Math.sin(t * 1.6 + g.相位) * 基准幅 * 层增益 * (0.55 + 0.45 * 微风);
    const 摆B = Math.cos(t * 1.13 + g.相位 * 0.7) * 基准幅 * 0.6 * 层增益 * (0.55 + 0.45 * 微风);
    const q = g.base.clone();
    const dq = new THREE.Quaternion().setFromEuler(new THREE.Euler(摆A, 0, 摆B, 'XYZ'));
    g.bone.quaternion.copy(q.multiply(dq));
  }

  window.__阵风强度 = +(阵风.强度).toFixed(2);
  raf = requestAnimationFrame(帧);
}

export function 启动风场(stage, 选项 = {}) {
  if (!stage?.THREE) return false;
  Object.assign(参数, 选项);
  if (!骨组.length && !采集风场骨骼(stage)) return false;
  if (运行) return true;
  THREE = stage.THREE;
  运行 = true;
  上次 = performance.now();
  raf = requestAnimationFrame(帧);
  return true;
}

export function 停止风场() {
  运行 = false;
  cancelAnimationFrame(raf);
  raf = null;
  for (const g of 骨组) g.bone.quaternion.copy(g.base);
}

/** 调风：速度 / 幅度 */
export function 调风(速度 = 1, 幅度 = 1) {
  参数.速度 = 速度;
  参数.幅度 = 幅度;
}

/** 手动触发一次阵风（调试/演示用） */
export function 触发阵风() {
  阵风.开始 = 时钟;
  阵风.持续 = (参数.阵风最短持续 + Math.random() * (参数.阵风最长持续 - 参数.阵风最短持续)) / 1000;
}
