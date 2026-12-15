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
  发饰最大角: 2.6,      // 度：后面发饰 / 配件
  袖子最大角: 3.4,      // 度：袖子垂落（布料更软，摆幅更大但更慢）
  蝴蝶结最大角: 2.0,    // 度：蝴蝶结/飘带
  阵风最小间隔: 6000,   // ms
  阵风最大间隔: 12000,   // ms
  阵风最短持续: 1000,    // ms
  阵风最长持续: 2000,   // ms
  阵风放大: 2.8,        // 阵风时幅度倍率
};

/* 阵风状态 */
const 阵风 = {
  下次: 0,        // 下一次阵风的时间点（时钟秒）
  开始: -1,       // 本次阵风开始时间
  持续: 0,        // 持续秒
  强度: 0,        // 实际强度（平滑后）
  目标: 0,        // 包络算出的目标强度
  方向: 0,        // 本次阵风吹向（弧度）
  实际方向: 0,    // 平滑后的方向
  上一方向: 0,
};

/** 阵风包络：缓升 → 保持 → 加速下落（像被风吹起后靠重力落下），末尾允许一点点回摆 */
function 阵风包络(k) {
  if (k <= 0 || k >= 1) return 0;
  const 升 = 0.12, 落开始 = 0.24;
  const smooth = (x) => x * x * (3 - 2 * x);
  if (k < 升) return smooth(k / 升);            // 缓升（风渐强）
  if (k < 落开始) return 1;                       // 保持（吹起来）
  const u = (k - 落开始) / (1 - 落开始);
  // 慢回落：一开始就往下走，但越接近静止越慢（(1-u)^1.6），像头发慢慢垂下来
  const 落 = Math.pow(1 - u, 1.6);
  const 回摆 = Math.sin(u * Math.PI * 2.0) * 0.05 * (u > 0.8 ? (u - 0.8) / 0.2 : 0);
  return Math.max(0, 落 + 回摆);
}

let THREE = null;

export function 采集风场骨骼(stage) {
  THREE = stage?.THREE;
  if (!THREE || !stage?.model) return 0;
  骨组 = [];
  stage.model.traverse((o) => {
    if (!o.isBone) return;
    const 基 = { bone: o, base: o.quaternion.clone(), 层: 层级(o.name), 相位: 相位(o.name) };
    if (/Bone_Hair/i.test(o.name)) 骨组.push({ ...基, 类型: 'hair' });
    else if (/Bone_Earrings/i.test(o.name)) 骨组.push({ ...基, 层: 3, 相位: 基.相位 + 1.1, 类型: 'earring' });
    else if (/Bone_Accessories/i.test(o.name)) 骨组.push({ ...基, 类型: 'ornament' });   // 后面发饰 / 配件
    else if (/Bone_Sleeve/i.test(o.name)) 骨组.push({ ...基, 类型: 'sleeve' });          // 袖子
    else if (/Bone_Bowknot/i.test(o.name)) 骨组.push({ ...基, 类型: 'bow' });            // 蝴蝶结 / 飘带
  });
  window.__风场骨骼 = 骨组.map((x) => x.bone.name);
  console.log('[风] 骨骼', 骨组.length, '根：', ['hair','earring','ornament','sleeve','bow'].map((t)=>t+'='+骨组.filter((x)=>x.类型===t).length).join(' '));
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
    // 阵风只吹"前半球"：左 / 前 / 右（-75° ~ +75°），不往后、不上下乱吹
    阵风.上一方向 = 阵风.方向;
    const 扇区 = [-75, -45, -20, 0, 20, 45, 75];
    let 选 = 扇区[Math.floor(Math.random() * 扇区.length)];
    if (Math.abs(选 - 阵风.上一方向 * 180 / Math.PI) < 15) 选 = 选 > 0 ? 选 - 35 : 选 + 35;   // 别和上次太像
    阵风.方向 = 选 * Math.PI / 180;
    window.__上次阵风方向 = 选;   // 便于验收：应始终在 -75 ~ 75
    window.__阵风方向记录 = (window.__阵风方向记录 || []).concat([选]);
    window.__阵风次数 = (window.__阵风次数 || 0) + 1;
    console.log('[风] 阵风', (阵风.持续 * 1000).toFixed(0) + 'ms', '方向', (阵风.方向 * 180 / Math.PI).toFixed(0) + '°');
  }
  // 阵风包络：进快出慢的钟形
  if (阵风.开始 >= 0) {
    const k = (时钟 - 阵风.开始) / 阵风.持续;
    if (k >= 1) { 阵风.开始 = -1; 阵风.目标 = 0; 安排下一次阵风(时钟); }
    else 阵风.目标 = 阵风包络(k) * (参数.阵风放大 - 1);   // 0 ~ (放大-1)，缓升缓降
  }
  // 强度做指数平滑：上升/回落都不会是直角
  // 起风快、回落慢：上升时间常数小，下降时间常数大
  const 上升 = 阵风.目标 > 阵风.强度;
  const tau = 上升 ? 0.08 : 1.15;
  const kk = 1 - Math.exp(-dt / tau);
  阵风.强度 += (阵风.目标 - 阵风.强度) * kk;
  // 方向做最短弧平滑
  let 差 = 阵风.方向 - 阵风.实际方向;
  while (差 > Math.PI) 差 -= Math.PI * 2;
  while (差 < -Math.PI) 差 += Math.PI * 2;
  阵风.实际方向 += 差 * (1 - Math.exp(-dt / 0.35));
  if (Math.abs(阵风.目标 - 阵风.强度) < 0.002) 阵风.强度 = 阵风.目标;
  const 风强 = 1 + 阵风.强度;

  // 基础微风：幅度起伏 + 方向缓慢漂移（让"风有方向"）
  const 微风 = 0.6 + 0.4 * Math.sin(t * 0.75 + 0.4) * Math.sin(t * 0.31 + 1.7);
  const 基础风向 = (Math.sin(t * 0.23) * 0.55 + Math.sin(t * 0.11 + 1.2) * 0.25);   // 只在左右 ±20° 内慢漂
  const 度 = Math.PI / 180;
  const 幅 = {
    hair:     参数.头发最大角 * 度 * 参数.幅度 * 风强,
    earring:  参数.耳坠最大角 * 度 * 参数.幅度 * 风强,
    ornament: 参数.发饰最大角 * 度 * 参数.幅度 * 风强,
    sleeve:   参数.袖子最大角 * 度 * 参数.幅度 * 风强,
    bow:      参数.蝴蝶结最大角 * 度 * 参数.幅度 * 风强,
  };
  const 频 = { hair: 1.6, earring: 1.9, ornament: 1.35, sleeve: 0.85, bow: 1.1 };
  const 延迟表 = { hair: 0.0, earring: 0.06, ornament: 0.07, sleeve: 0.10, bow: 0.05 };
  const dirX = Math.cos(阵风.实际方向), dirZ = Math.sin(阵风.实际方向);
  const 基X = Math.cos(基础风向), 基Z = Math.sin(基础风向);
  const 阵风量 = 阵风.强度;                 // 0 ~ (放大-1)

  for (const g of 骨组) {
    const 基准幅 = 幅[g.类型] || 幅.hair;
    const 层增益 = g.类型 === 'hair' ? (0.35 + 0.32 * g.层)
                 : g.类型 === 'earring' ? 1.2
                 : g.类型 === 'ornament' ? (0.8 + 0.25 * g.层)
                 : g.类型 === 'sleeve' ? (0.7 + 0.3 * g.层)
                 : (0.6 + 0.25 * g.层);
    // 风"经过"的延迟：越靠发梢/袖口越晚被吹到
    const 延迟 = (延迟表[g.类型] || 0) + (g.类型 === 'hair' ? g.层 * 0.045 : g.层 * 0.02);
    const 到风 = 阵风包络(Math.max(0, Math.min(1, (时钟 - (阵风.开始 >= 0 ? 阵风.开始 : 时钟) - 延迟) / Math.max(0.001, 阵风.持续)))) * 阵风量;

    // 微弱摆动（呼吸感）；袖子更慢更软
    const f = 频[g.类型] || 1.4;
    const 摆A = Math.sin(t * f + g.相位) * 基准幅 * 层增益 * (0.45 + 0.3 * 微风);
    const 摆B = Math.cos(t * f * 0.7 + g.相位 * 0.7) * 基准幅 * 0.55 * 层增益 * (0.45 + 0.3 * 微风);
    // 基础风方向偏置（很小，但能看出风往哪边）
    const 偏A = 基X * 基准幅 * 层增益 * 0.35;
    const 偏B = 基Z * 基准幅 * 层增益 * 0.35;
    // 阵风：朝一个方向整体倾倒（这是"风向"最明显的部分）
    const 阵A = dirX * 基准幅 * 层增益 * 1.25 * 到风;
    const 阵B = dirZ * 基准幅 * 层增益 * 1.25 * 到风;

    // 物理化：把「风方向」转成每根骨骼的局部旋转轴，绕它倾倒（任何风向都正确）
    const 上限表 = { hair: 24, earring: 30, ornament: 16, sleeve: 14, bow: 12 };
    const 上限 = (上限表[g.类型] || 16) * Math.PI / 180;
    let ax = 摆A + 偏A + 阵A;
    let az = 摆B + 偏B + 阵B;
    const 合 = Math.hypot(ax, az);
    if (合 > 上限) { const k2 = 上限 / 合; ax *= k2; az *= k2; }
    const 倾角 = Math.hypot(ax, az);
    if (倾角 < 1e-5) continue;

    // 让骨骼朝 (ax, az) 这一侧的「风推方向」倒
    const 风向世界 = new THREE.Vector3(ax, 0, az).normalize();
    const 轴世界 = new THREE.Vector3(0, 1, 0).cross(风向世界).normalize();
    const 父四元数 = new THREE.Quaternion();
    (g.bone.parent || g.bone).getWorldQuaternion(父四元数);
    const 轴局部 = 轴世界.clone().applyQuaternion(父四元数.clone().invert()).normalize();
    const dq = new THREE.Quaternion().setFromAxisAngle(轴局部, 倾角);
    g.bone.quaternion.copy(g.base).multiply(dq);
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
