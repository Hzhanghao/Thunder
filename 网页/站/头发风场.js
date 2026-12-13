/* 惊蛰 · 头发风场（皮）
   模型（冰之女皇）自带头发骨骼链：
     Bone_HairA01/02_L/R、Bone_HairB01~04_L/R、Bone_HairC01、Bone_HairD01、Bone_HairSideA01_L/R
   动作 clip 只驱动手臂/手指，不碰头发 → 这里接管头发骨骼，做持续的风吹摆动。
   做法：以初始四元数为基准，叠加一个缓慢的正弦角偏移（越靠发梢幅度越大），
        再用第二条低频正弦做"阵风"包络，避免机械感。 */

let 头发 = [];         // [{bone, base: Quaternion, 层, 相位, 幅度}]
let 风场状态 = { 运行: false, 时间: 0, 速度: 1.0, 幅度: 1.0 };
let raf = null;
let 上次 = 0;

const 默认 = { 速度: 1.0, 幅度: 1.0, 最大角度: 3.2 };

/** 扫描头发骨骼，记录基准姿态 */
export function 采集头发(stage, 匹配 = /Bone_Hair/i) {
  const THREE = stage?.THREE;
  if (!THREE || !stage?.model) return 0;
  头发 = [];
  stage.model.traverse((o) => {
    if (!o.isBone || !匹配.test(o.name)) return;
    // 层级：名字里的 01/02/03/04 越大越靠发梢
    const m = 名字层级(o.name);
    头发.push({
      bone: o,
      base: o.quaternion.clone(),
      层: m,
      相位: 相位Of(o.name),
      幅度: 0.35 + m * 0.32,     // 发根 0.35，发梢 1.6
    });
  });
  window.__头发骨骼 = 头发.map((x) => x.bone.name);
  console.log('[风] 头发骨骼', 头发.length, '根');
  return 头发.length;
}

function 名字层级(name) {
  const m = /(\d{2})/.exec(name);
  return m ? Math.min(4, Math.max(1, parseInt(m[1], 10))) : 2;
}

function 相位Of(name) {
  // 用名字稳定生成相位，左右两侧错开
  let h = 0;
  for (const c of name) h = (h * 31 + c.charCodeAt(0)) % 997;
  const 左 = /_L\b|_L_/.test(name) ? 0 : Math.PI * 0.6;
  return (h / 997) * Math.PI * 2 + 左;
}

const 轴 = { x: 0, y: 0, z: 0 };

/** 每帧更新：叠加风偏 */
function 帧(now) {
  if (!风场状态.运行) return;
  const dt = Math.min(0.05, (now - 上次) / 1000 || 0.016);
  上次 = now;
  风场状态.时间 += dt;
  const t = 风场状态.时间 * 风场状态.速度;
  const THREE = window.__舞台THREE;
  // 阵风包络：0.12Hz 慢速起伏，让摆动有强弱
  const 阵风 = 0.55 + 0.45 * Math.sin(t * 0.75 + 0.4) * Math.sin(t * 0.31 + 1.7);
  const 最大 = 默认.最大角度 * Math.PI / 180 * 风场状态.幅度;

  for (const h of 头发) {
    const 摆 = Math.sin(t * 1.6 + h.相位) * 最大 * h.幅度 * 阵风;
    const 摆2 = Math.cos(t * 1.13 + h.相位 * 0.7) * 最大 * 0.55 * h.幅度 * 阵风;
    // 以基准姿态 × 小角度旋转（X 轴前后、Z 轴左右）
    const q = h.base.clone();
    const dq = new THREE.Quaternion().setFromEuler(new THREE.Euler(摆, 0, 摆2, 'XYZ'));
    h.bone.quaternion.copy(q.multiply(dq));
  }
  // 让舞台的渲染循环继续跑（它自己会 tween），这里只负责更新骨骼
  raf = requestAnimationFrame(帧);
}

export function 启动风场(stage, 选项 = {}) {
  if (!stage?.THREE) return false;
  window.__舞台THREE = stage.THREE;
  Object.assign(默认, 选项);
  if (!头发.length) 采集头发(stage);
  if (!头发.length) return false;
  if (风场状态.运行) return true;
  风场状态.运行 = true;
  上次 = performance.now();
  raf = requestAnimationFrame(帧);
  return true;
}

export function 停止风场() {
  风场状态.运行 = false;
  cancelAnimationFrame(raf);
  raf = null;
  for (const h of 头发) h.bone.quaternion.copy(h.base);
}

/** 调风：强度/速度（1 = 默认） */
export function 调风(速度 = 1, 幅度 = 1) {
  风场状态.速度 = 速度;
  风场状态.幅度 = 幅度;
}
