// 动作修正：动作播放时把「穿模」和「残余抖动」在运行时兜住。
//
// 为什么要单独一个文件：这里全是纯几何运算，不 import 任何东西（THREE 由外部注入），
// 所以浏览器和 Node 无头验证跑的是**同一份代码**，验证出来的数字就是线上行为。
//
// 两件事：
//   1) 碰撞修正：用「骨骼胶囊体」近似躯干 / 头 / 两侧手臂，把手掌、指根、指尖、前臂
//      当成球，算出互相嵌进去的深度，沿法线把**手腕目标点**推开，再用两骨 IK 重新解
//      上臂 + 前臂 —— 手是被手臂带过去的，不是被瞬移过去的，所以关节不会脱开，
//      手掌的世界朝向也保持不变（手语手形不能被带歪）。
//      每帧内迭代 3 次，把深穿模一次修到位；同时保留时间上的平滑，避免抽动。
//   2) 去抖：对「手 + 五指」的局部四元数做 one-euro 低通，压掉残余高频抖动。
//      数据层已经修过一轮（工具/动作后处理.py），这里是新片段进来时的兜底。
//
// 尺寸来源：工具/体积标定.json —— 在浏览器里对真实蒙皮网格（Body 56406 + Cloth01
// 46719 个顶点）的顶点云统计出来的分位数，不是拍脑袋估的。

export const 默认参数 = {
  碰撞: true,
  去抖: true,

  // 允许的贴合深度（米）：小于它不推，保证"手可以真的贴在身上"
  slack: 0.009,
  // 手腕单次最多被推开多少（米）
  maxPush: 0.18,
  // 每帧推离量的最大变化（米/帧），防止来回抽动
  maxPushStep: 0.04,
  // 推离量的平滑时间常数（秒）
  tau: 0.05,
  // 每帧内迭代次数（深穿模一次修到位）
  迭代: 10,

  // 躯干胶囊体半径：骨盆→脊柱→脊椎1→脊椎2→颈（顶点云 p50~p85）
  躯干半径: [0.115, 0.105, 0.100, 0.085],
  颈半径: 0.055,
  头半径: 0.118,

  // 手臂粗细
  上臂半径: 0.045,
  前臂半径: 0.032,
  // 手对自己同侧上臂/肩部（大袖子）的碰撞半径；手自然贴在肩前时允许少量贴合
  自身上臂半径: 0.075,
  // 手
  手腕半径: 0.045,
  掌心半径: 0.042,
  指根半径: 0.026,
  指尖半径: 0.016,

  // 去抖（one-euro）
  minCutoff: 4.0,
  beta: 0.015,
};

const 侧 = ['L', 'R'];
const 对方 = { L: 'R', R: 'L' };

/** 线段上离 p 最近的点 */
function closestOnSegment(a, b, p, out) {
  const abx = b.x - a.x; const aby = b.y - a.y; const abz = b.z - a.z;
  const apx = p.x - a.x; const apy = p.y - a.y; const apz = p.z - a.z;
  const len2 = abx * abx + aby * aby + abz * abz;
  let t = len2 > 1e-12 ? (apx * abx + apy * aby + apz * abz) / len2 : 0;
  t = t < 0 ? 0 : (t > 1 ? 1 : t);
  return out.set(a.x + abx * t, a.y + aby * t, a.z + abz * t);
}

export class 动作修正 {
  constructor(THREE, model, opts = {}) {
    this.THREE = THREE;
    this.model = model;
    this.参数 = { ...默认参数, ...opts };
    this.启用 = { 碰撞: this.参数.碰撞, 去抖: this.参数.去抖 };
    this.ok = false;
    this.bones = null;
    this._filters = new Map();
    this._push = new Map();
    this._pole = new Map();          // 每侧肘部的"极向量"，手臂接近伸直时用它稳定肘朝向
    for (const s of 侧) {
      this._push.set(s, new THREE.Vector3());
      this._pole.set(s, new THREE.Vector3());
    }
    this._last = { 推离: { L: 0, R: 0 }, 残余: 0 };
    this._init();
  }

  /* ---------------------------------------------------------------- 初始化 */
  _init() {
    const 名 = (n) => this.model.getObjectByName(n);
    const body = {};
    const want = {
      pelvis: 'Bip001_Pelvis', spine: 'Bip001_Spine', spine1: 'Bip001_Spine1',
      spine2: 'Bip001_Spine2', neck: 'Bip001_Neck', head: 'Bip001_Head',
    };
    for (const [k, n] of Object.entries(want)) {
      const b = 名(n);
      if (b) body[k] = b;
    }
    const sides = {};
    for (const s of 侧) {
      const up = 名(`Bip001_${s}_UpperArm`);
      const fore = 名(`Bip001_${s}_Forearm`);
      const hand = 名(`Bip001_${s}_Hand`);
      if (!up || !fore || !hand) return;            // 换模型时直接停用，不报错
      const tips = [];
      for (const t of ['Finger02', 'Finger12', 'Finger22', 'Finger32', 'Finger42']) {
        const b = 名(`Bip001_${s}_${t}`);
        if (b) tips.push(b);
      }
      sides[s] = {
        up, fore, hand, tips,
        knuckleIndex: 名(`Bip001_${s}_Finger1`),
        knucklePinky: 名(`Bip001_${s}_Finger4`),
        knuckleMid: 名(`Bip001_${s}_Finger2`),
      };
    }
    if (!sides.L || !sides.R || !body.pelvis) return;

    this.bones = { body, sides };
    // 头的球心：骨骼在颈根，颅骨中心还要往上；用模型包围盒推出来
    this._headOffset = 0.118;
    try {
      const box = new this.THREE.Box3().setFromObject(this.model);
      if (!box.isEmpty() && body.head) {
        const headY = new this.THREE.Vector3().setFromMatrixPosition(body.head.matrixWorld).y;
        const dy = (box.max.y - headY) - this.参数.头半径 * 0.9;
        this._headOffset = Math.min(0.17, Math.max(0.05, dy));
      }
    } catch { /* 拿不到包围盒就用默认值 */ }

    this._smoothTargets = [];
    for (const s of 侧) {
      const o = sides[s];
      this._smoothTargets.push(o.hand, o.knuckleIndex, o.knucklePinky, o.knuckleMid, ...o.tips);
    }
    this._smoothTargets = this._smoothTargets.filter(Boolean);
    this.ok = true;
  }

  /** 换动作 / 换姿势时清掉滤波与推离状态，避免被上一段拖住 */
  reset() {
    this._filters.clear();
    for (const s of 侧) this._push.get(s).set(0, 0, 0);
  }

  setEnabled(opt = {}) {
    if (opt.碰撞 !== undefined) this.启用.碰撞 = !!opt.碰撞;
    if (opt.去抖 !== undefined) this.启用.去抖 = !!opt.去抖;
    if (!this.启用.去抖) this._filters.clear();
    if (!this.启用.碰撞) for (const s of 侧) this._push.get(s).set(0, 0, 0);
  }

  /* ---------------------------------------------------------------- 每帧 */
  /**
   * 播放中调用。只有「正在播动作片段」时才动手：
   * 待机姿势 / 编辑器里手动摆的姿势一律不碰，避免和用户的手动调整打架。
   */
  update(dt, 播放中 = true) {
    if (!this.ok || !播放中) return;
    const 步 = Math.min(Math.max(dt || 0.016, 0.001), 0.1);
    if (this.启用.去抖) this._去抖(步);
    if (this.启用.碰撞) this._碰撞(步);
  }

  /* ---------------------------------------------------------------- 去抖 */
  _去抖(dt) {
    const { minCutoff, beta } = this.参数;
    const 度 = 180 / Math.PI;
    for (const bone of this._smoothTargets) {
      const t = bone.quaternion;
      let st = this._filters.get(bone);
      if (!st) { this._filters.set(bone, { q: t.clone() }); continue; }
      const dot = Math.min(1, Math.abs(st.q.dot(t)));
      const ang = 2 * Math.acos(dot);
      if (ang < 1e-6) { bone.quaternion.copy(st.q); continue; }
      const 速度 = (ang / dt) * 度;
      const fc = minCutoff + beta * 速度;
      const alpha = 1 / (1 + 1 / (2 * Math.PI * fc * dt));
      st.q.slerp(t, Math.min(1, Math.max(0.05, alpha)));
      bone.quaternion.copy(st.q);
    }
  }

  /* ---------------------------------------------------------------- 碰撞 */
  /** 从当前骨骼世界变换重建碰撞体（躯干胶囊 + 颈 + 头球 + 两侧臂） */
  _碰撞体() {
    const THREE = this.THREE;
    const B = this.bones;
    const wp = (b) => new THREE.Vector3().setFromMatrixPosition(b.matrixWorld);
    const 躯干 = [];
    const 关节 = [B.body.pelvis, B.body.spine, B.body.spine1, B.body.spine2, B.body.neck].filter(Boolean);
    for (let i = 0; i < 关节.length - 1; i += 1) {
      躯干.push({
        a: wp(关节[i]), b: wp(关节[i + 1]),
        r: this.参数.躯干半径[Math.min(i, this.参数.躯干半径.length - 1)],
      });
    }
    let 颈 = null;
    let 头 = null;
    if (B.body.neck && B.body.head) {
      const a = wp(B.body.neck);
      const b = wp(B.body.head);
      颈 = { a, b, r: this.参数.颈半径 };
      const c = b.clone(); c.y += this._headOffset;
      头 = { a: c, b: c, r: this.参数.头半径 };
    }
    const 臂 = {};
    for (const s of 侧) {
      const o = B.sides[s];
      const a = wp(o.up); const e = wp(o.fore); const w = wp(o.hand);
      臂[s] = [
        { a, b: e, r: this.参数.上臂半径, owner: s },
        { a: e, b: w, r: this.参数.前臂半径, owner: s },
      ];
    }
    return { 躯干, 颈, 头, 臂 };
  }

  /** 每侧手部采样球（手腕 / 掌心 / 指根 / 指尖 / 前臂中段） */
  _手部点() {
    const THREE = this.THREE;
    const B = this.bones;
    const wp = (b) => new THREE.Vector3().setFromMatrixPosition(b.matrixWorld);
    const out = {};
    for (const s of 侧) {
      const o = B.sides[s];
      const w = wp(o.hand);
      const fore = wp(o.fore);
      const pts = [
        { p: w, r: this.参数.手腕半径, 类: 'hand' },
        // 前臂中段：手掌不能穿身体，前臂也不行
        { p: w.clone().add(fore).multiplyScalar(0.5), r: this.参数.前臂半径, 类: 'forearm' },
      ];
      if (o.knuckleMid) {
        const m = wp(o.knuckleMid);
        pts.push({ p: w.clone().add(m).multiplyScalar(0.5), r: this.参数.掌心半径, 类: 'hand' });
        pts.push({ p: m, r: this.参数.指根半径, 类: 'hand' });
      }
      for (const k of [o.knuckleIndex, o.knucklePinky]) {
        if (k) pts.push({ p: wp(k), r: this.参数.指根半径, 类: 'hand' });
      }
      for (const t of o.tips) pts.push({ p: wp(t), r: this.参数.指尖半径, 类: 'hand' });
      out[s] = pts;
    }
    return out;
  }

  /**
   * 算接触：返回每侧需要位移的向量 + 分项最大深度。
   * 只读，不改骨架。
   */
  _接触(碰撞体, 手点) {
    const THREE = this.THREE;
    const slack = this.参数.slack;
    const 推 = { L: new THREE.Vector3(), R: new THREE.Vector3() };
    const 深 = { 躯干: 0, 头: 0, 手臂: 0, 手对手: 0 };
    const 推最大 = { L: 0, R: 0 };      // 单点最大嵌入深度（决定推离量的"量级"）
    const tmp = new THREE.Vector3();
    const q = new THREE.Vector3();

    // 多个接触点：方向按向量和，量级只取最深的那一个 —— 直接求和会推过头
    const 累加 = (s, n, d, 类) => {
      推[s].addScaledVector(n, d);
      if (d > 推最大[s]) 推最大[s] = d;
      if (d > 深[类]) 深[类] = d;
    };

    for (const s of 侧) {
      const other = 对方[s];
      for (const pt of 手点[s]) {
        // 躯干
        for (const c of 碰撞体.躯干) {
          closestOnSegment(c.a, c.b, pt.p, q);
          tmp.copy(pt.p).sub(q);
          let d = tmp.length();
          if (d < 1e-6) { tmp.set(0, 0, 1).normalize(); d = 1e-6; } else tmp.divideScalar(d);
          const 嵌 = (pt.r + c.r) - d - slack;
          if (嵌 > 0) 累加(s, tmp, 嵌, '躯干');
        }
        // 颈
        if (碰撞体.颈) {
          closestOnSegment(碰撞体.颈.a, 碰撞体.颈.b, pt.p, q);
          tmp.copy(pt.p).sub(q);
          let d = tmp.length();
          if (d < 1e-6) { tmp.set(0, 0, 1).normalize(); d = 1e-6; } else tmp.divideScalar(d);
          const 嵌 = (pt.r + 碰撞体.颈.r) - d - slack;
          if (嵌 > 0) 累加(s, tmp, 嵌, '躯干');
        }
        // 头
        if (碰撞体.头) {
          tmp.copy(pt.p).sub(碰撞体.头.a);
          let d = tmp.length();
          if (d < 1e-6) { tmp.set(0, 0, 1).normalize(); d = 1e-6; } else tmp.divideScalar(d);
          const 嵌 = (pt.r + 碰撞体.头.r) - d - slack;
          if (嵌 > 0) 累加(s, tmp, 嵌, '头');
        }
        // 对方手臂
        for (const c of 碰撞体.臂[other]) {
          closestOnSegment(c.a, c.b, pt.p, q);
          tmp.copy(pt.p).sub(q);
          let d = tmp.length();
          if (d < 1e-6) { tmp.set(0, 0, 1).normalize(); d = 1e-6; } else tmp.divideScalar(d);
          const 嵌 = (pt.r + c.r) - d - slack;
          if (嵌 > 0) 累加(s, tmp, 嵌, '手臂');
        }
        // 自己同侧上臂/肩部（大袖子）：手不能插进自己的肩膀；前臂中点本身就在肘附近，跳过
        if (this.参数.自身上臂半径 > 0 && pt.类 !== 'forearm') {
          const c = 碰撞体.臂[s][0];
          closestOnSegment(c.a, c.b, pt.p, q);
          tmp.copy(pt.p).sub(q);
          let d = tmp.length();
          if (d < 1e-6) { tmp.set(0, 0, 1).normalize(); d = 1e-6; } else tmp.divideScalar(d);
          const 嵌 = (pt.r + this.参数.自身上臂半径) - d - slack;
          if (嵌 > 0) 累加(s, tmp, 嵌, '手臂');
        }
        // 另一只手（两边各承担一半）
        for (const pt2 of 手点[other]) {
          tmp.copy(pt.p).sub(pt2.p);
          const d = tmp.length();
          if (d < 1e-6) continue;
          tmp.divideScalar(d);
          const 嵌 = (pt.r + pt2.r) - d - slack;
          if (嵌 > 0) 累加(s, tmp, 嵌 * 0.5, '手对手');
        }
      }
    }
    return { 推, 深, 推最大 };
  }

  /** 把「向量和」的推离方向 + 「最深单点」的量级合成最终推离量（避免多头接触推过头） */
  _规范推(数据) {
    for (const s of 侧) {
      const v = 数据.推[s];
      const 量 = 数据.推最大[s];
      if (v.lengthSq() < 1e-12 || 量 <= 0) { v.set(0, 0, 0); continue; }
      v.setLength(量);
    }
    return 数据;
  }

  _碰撞(dt) {
    if (!this.bones) return;
    this.model.updateMatrixWorld(true);
    const { maxPush, maxPushStep, tau, 迭代 } = this.参数;

    // 1) 时间平滑：把这一帧算出来的推离量往历史状态靠
    let 数据 = this._规范推(this._接触(this._碰撞体(), this._手部点()));
    const a = 1 - Math.exp(-dt / Math.max(0.005, tau));
    for (const s of 侧) {
      const cur = this._push.get(s);
      const tgt = 数据.推[s];
      if (tgt.length() > maxPush) tgt.setLength(maxPush);
      const next = cur.clone().lerp(tgt, a);
      const step = next.clone().sub(cur);
      if (step.length() > maxPushStep) step.setLength(maxPushStep);
      cur.add(step);
      if (cur.length() > maxPush) cur.setLength(maxPush);
      if (cur.length() < 1e-4) cur.set(0, 0, 0);
    }

    // 2) 应用 + 帧内迭代：把残余的深穿模一次修到位
    for (let it = 0; it < Math.max(1, 迭代); it += 1) {
      let 有动作 = false;
      for (const s of 侧) {
        const cur = this._push.get(s);
        if (cur.lengthSq() < 1e-8) continue;
        this._ik(s, cur);
        有动作 = true;
      }
      this.model.updateMatrixWorld(true);
      if (!有动作) break;
      数据 = this._规范推(this._接触(this._碰撞体(), this._手部点()));
      let 残余最大 = 0;
      let 有残余 = false;
      for (const s of 侧) {
        const 残 = 数据.推[s];
        const 剩余 = 残.length();
        if (剩余 > 1e-4) {
          有残余 = true;
          const 余量 = Math.max(0, maxPush - this._push.get(s).length());
          if (余量 > 1e-5) {
            const add = 残.clone();
            if (add.length() > 余量) add.setLength(余量);
            this._push.get(s).add(add);
          }
          残余最大 = Math.max(残余最大, 剩余);
        }
      }
      this._last.残余 = 残余最大;
      if (!有残余 || it === 迭代 - 1) break;
    }
    this._last.推离.L = this._push.get('L').length();
    this._last.推离.R = this._push.get('R').length();
  }

  /**
   * 两骨 IK：把手腕放到 (当前位置 + 推离量)，保持肘部朝向和手掌世界朝向。
   * 只改上臂/前臂/手的旋转，不动骨骼位置，所以关节永远连在一起。
   */
  _ik(s, push) {
    const THREE = this.THREE;
    const o = this.bones.sides[s];
    if (!o) return 0;
    const S = new THREE.Vector3().setFromMatrixPosition(o.up.matrixWorld);
    const E0 = new THREE.Vector3().setFromMatrixPosition(o.fore.matrixWorld);
    const W0 = new THREE.Vector3().setFromMatrixPosition(o.hand.matrixWorld);
    const L1 = S.distanceTo(E0);
    const L2 = E0.distanceTo(W0);
    if (L1 < 1e-5 || L2 < 1e-5) return 0;

    const T = W0.clone().add(push);
    const dRaw = T.distanceTo(S);
    const dMin = Math.abs(L1 - L2) + 1e-3;
    const dMax = L1 + L2 - 1e-3;
    const d = Math.min(dMax, Math.max(dMin, dRaw));
    const n = T.clone().sub(S);
    if (n.lengthSq() < 1e-12) return 0;
    n.normalize();
    const u = E0.clone().sub(S);
    u.addScaledVector(n, -u.dot(n));
    if (u.lengthSq() < 4e-4) {
      // 手臂快伸直时"当前肘方向"退化，用上一帧的极向量（再不行才用固定轴），
      // 否则肘部平面会突然翻转，看起来像抽了一下。
      const 记忆 = this._pole.get(s);
      if (记忆 && 记忆.lengthSq() > 4e-4) u.copy(记忆);
      u.addScaledVector(n, -u.dot(n));
    }
    if (u.lengthSq() < 1e-9) {
      u.set(0, 0, 1).cross(n);
      if (u.lengthSq() < 1e-9) u.set(1, 0, 0);
    }
    u.normalize();
    this._pole.get(s).copy(u);
    const cosA = Math.min(1, Math.max(-1, (L1 * L1 + d * d - L2 * L2) / (2 * L1 * d)));
    const sinA = Math.sqrt(Math.max(0, 1 - cosA * cosA));
    const E = S.clone().addScaledVector(n, cosA * L1).addScaledVector(u, sinA * L1);
    // 手掌原本的世界朝向：必须在动手臂之前取，否则手会跟着手臂一起被转（手形被带歪）
    const qHandWorld = new THREE.Quaternion();
    o.hand.getWorldQuaternion(qHandWorld);

    // ---- 上臂：把 (E0-S) 转到 (E-S)
    const qd1 = new THREE.Quaternion().setFromUnitVectors(
      E0.clone().sub(S).normalize(), E.clone().sub(S).normalize(),
    );
    const qUpWorld = new THREE.Quaternion();
    o.up.getWorldQuaternion(qUpWorld);
    const qUpNew = qd1.multiply(qUpWorld);
    const qUpParent = new THREE.Quaternion();
    o.up.parent.getWorldQuaternion(qUpParent);
    o.up.quaternion.copy(qUpParent.invert().multiply(qUpNew));
    this.model.updateMatrixWorld(true);

    // ---- 前臂：把 (W1-E1) 转到 (T-E1)
    const E1 = new THREE.Vector3().setFromMatrixPosition(o.fore.matrixWorld);
    const W1 = new THREE.Vector3().setFromMatrixPosition(o.hand.matrixWorld);
    const qForeWorld = new THREE.Quaternion();
    o.fore.getWorldQuaternion(qForeWorld);
    let 目标方向 = T.clone().sub(E1);
    if (目标方向.lengthSq() < 1e-12) 目标方向 = W1.clone().sub(E1);
    const qd2 = new THREE.Quaternion().setFromUnitVectors(
      W1.clone().sub(E1).normalize(), 目标方向.normalize(),
    );
    const qForeNew = qd2.multiply(qForeWorld);
    const qForeParent = new THREE.Quaternion();
    o.fore.parent.getWorldQuaternion(qForeParent);
    o.fore.quaternion.copy(qForeParent.invert().multiply(qForeNew));

    // ---- 手掌保持原来的世界朝向（手语手形不能被带歪）
    o.hand.quaternion.copy(qForeNew.invert().multiply(qHandWorld));
    return push.length();
  }

  /* ---------------------------------------------------------------- 测量（给无头验证） */
  测量() {
    if (!this.bones) return 0;
    this.model.updateMatrixWorld(true);
    const d = this._接触(this._碰撞体(), this._手部点()).深;
    return Math.max(d.躯干, d.头, d.手臂, d.手对手);
  }

  /** 分项穿模深度（米，已扣掉 slack） */
  测量明细() {
    if (!this.bones) return { 躯干: 0, 头: 0, 手臂: 0, 手对手: 0 };
    this.model.updateMatrixWorld(true);
    return this._接触(this._碰撞体(), this._手部点()).深;
  }
}
