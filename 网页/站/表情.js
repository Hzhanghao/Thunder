/* 惊蛰 · 表情层（皮）
   模型（冰之女皇 FBX）自带 blend shape：
     Face_Eye：Eye_WinkA_L/R、Eye_WinkB_L/R、Eye_WinkC_L/R、Eye_Ha、Eye_Tired…
     Face    ：Mouth_A01/Open01/Smile01…
     Brow    ：Brow_Up_L/R、Brow_Shy_L/R…
   这里只用它们做「自动眨眼」等小表情，不改模型、不改队友的 Stage。 */

let 形态表 = null;      // Map<形态名, {mesh, index}>
let 眨眼定时 = null;
let 眨眼动画 = null;
let 已启动 = false;

/** 扫描模型里所有 blend shape，建「形态名 → 网格+索引」表 */
export function 采集形态(stage) {
  形态表 = new Map();
  stage?.model?.traverse?.((o) => {
    if (!o.isMesh || !o.morphTargetDictionary) return;
    for (const [名, idx] of Object.entries(o.morphTargetDictionary)) {
      if (!形态表.has(名)) 形态表.set(名, { mesh: o, index: idx });
    }
  });
  window.__形态表 = 形态表;
  console.log('[表情] 形态', 形态表.size, '个');
  return 形态表.size;
}

export function 有形态(名) { return !!形态表?.has(名); }

/** 设某个形态权重 0~1 */
export function 设形态(名, 值) {
  const hit = 形态表?.get(名);
  if (!hit) return false;
  const arr = hit.mesh.morphTargetInfluences;
  if (!arr) return false;
  arr[hit.index] = Math.max(0, Math.min(1, 值));
  return true;
}

/** 一次眨眼：闭眼 90ms → 睁开 130ms（用 ease 收尾，避免僵硬） */
export function 眨一次(种类 = 'A', 强度 = 1) {
  const 左 = `Eye_Wink${种类}_L`;
  const 右 = `Eye_Wink${种类}_R`;
  if (!有形态(左) && !有形态(右)) return false;
  window.__眨眼次数 = (window.__眨眼次数 || 0) + 1;
  const 开始 = performance.now();
  const 闭 = 90, 开 = 130;
  const 步 = (now) => {
    const t = now - 开始;
    let v;
    if (t < 闭) v = Math.min(1, t / (闭 * 0.6)) * 强度;          // 闭
    else if (t < 闭 + 开) v = 强度 * (1 - (t - 闭) / 开);        // 睁
    else v = 0;
    设形态(左, v);
    设形态(右, v);
    if (t < 闭 + 开) 眨眼动画 = requestAnimationFrame(步);
    else {
      // 收尾：一定回到睁眼，避免卡在闭眼
      设形态(左, 0); 设形态(右, 0);
      眨眼动画 = null;
    }
  };
  cancelAnimationFrame(眨眼动画);
  眨眼动画 = requestAnimationFrame(步);
  return true;
}

/** 随机眨眼：每 2.5~6.5 秒一次，偶尔连眨两下 */
export function 启动眨眼(间隔最小 = 1100, 间隔最大 = 2800) {
  if (已启动) return;
  已启动 = true;
  const 排 = () => {
    眨眼定时 = setTimeout(() => {
      if (document.hidden) { 排(); return; }
      const 种类 = Math.random() < 0.78 ? 'A' : (Math.random() < 0.5 ? 'B' : 'C');
      眨一次(种类, 0.85 + Math.random() * 0.15);
      // 15% 概率连眨
      if (Math.random() < 0.15) setTimeout(() => 眨一次('A', 0.9), 260);
      排();
    }, 间隔最小 + Math.random() * (间隔最大 - 间隔最小));
  };
  排();
}

export function 停止眨眼() {
  clearTimeout(眨眼定时);
  cancelAnimationFrame(眨眼动画);
  眨眼定时 = null; 眨眼动画 = null; 已启动 = false;
  for (const 名 of 形态表?.keys?.() || []) {
    if (/Eye_Wink/.test(名)) 设形态(名, 0);
  }
}
