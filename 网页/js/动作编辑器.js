// 动作编辑器：① 摆姿势 ② 造动作（多关键帧） ③ 取帧 ④ 造词（时间轴）
// 左右两个画布（数字人 + 手部特写），基础姿势可设/可撤销/可存文件
import { Stage } from './三维舞台.js';
import { CONFIG } from './配置.js';

const $ = (s) => document.querySelector(s);
const 度转弧度 = (d) => (d * Math.PI) / 180;
const 弧度转度 = (r) => (r * 180) / Math.PI;

const S = {
  avatar: null,
  hand: null,
  THREE: null,
  骨骼: [],
  初始四元数: new Map(),
  关键帧: [],
  动作库: [],
  轴: [],
  播放中: false,
  缩放: 1,        // 时间轴缩放倍数（剪映式）
  拖动播放头: false,
  捆绑: new Map(),   // 骨骼名 -> Set(绑在一起的骨骼)
  待捆绑: false,
  多选捆绑: null,     // 按了 Shift+S，等选第二块
  时间: 0,
};
window.__动作编辑器 = S;

function toast(msg, ms = 2200) {
  const el = $('#toast');
  el.textContent = msg;
  el.classList.add('show');
  clearTimeout(el._t);
  el._t = setTimeout(() => el.classList.remove('show'), ms);
}

/* ---------------- 骨骼中文名 ---------------- */


/** 全部骨骼都翻译成中文（手指 + 身体 + 其它常见部位） */
const 部位中文 = {
  Clavicle: '锁骨', UpperArm: '上臂', Forearm: '前臂', Hand: '手腕',
  Thigh: '大腿', Calf: '小腿', Foot: '脚', Toe0: '脚趾', Toe: '脚趾',
  Spine: '脊柱', Spine1: '脊柱1', Spine2: '脊柱2', Spine3: '脊柱3',
  Neck: '脖子', Head: '头', Pelvis: '骨盆',
  Hair: '头发', Skirt: '裙摆', Sleeve: '袖子', Breast: '胸部', Eye: '眼睛',
  Knee: '膝盖', Arm: '手臂', Leg: '腿',
};
const 手指名 = ['拇指', '食指', '中指', '无名指', '小指'];

/** Bip001_L_Finger1 → 左手 · 食指 1；Bip001_L_Finger12 → 左手 · 食指 3 */
function 骨骼中文名(name) {
  const 侧 = /_L_/.test(name) ? '左手' : /_R_/.test(name) ? '右手' : '';
  const m = name.match(/_Finger(\d)(\d)?$/);
  if (m) {
    const 名 = 手指名[+m[1]] || ('第' + (+m[1] + 1) + '指');
    const 节 = m[2] ? (+m[2] + 1) : 1;          // 旧版命名：第 1/2/3 节
    return (侧 ? 侧 + ' · ' : '') + 名 + ' ' + 节;
  }
  const 尾m = name.match(/_([A-Za-z]+\d*)$/);
  const 尾 = 尾m ? 尾m[1] : '';
  const 部位 = 部位中文[尾] || 部位中文[尾.replace(/\d+$/, '')] || '';
  if (部位) return (侧 ? 侧 + ' · ' : '') + 部位;
  return name;   // 翻不出来就保留原名
}

/* ---------------- 启动 ---------------- */

async function 启动() {
  绑定();
  读捆绑();
  await 加载模型();
  await 刷新动作库();
  await 同步基础提示();
  window.__ready = true;
  document.title = 'READY · 动作编辑器';
}

async function 加载模型() {
  const 候选 = [];
  const 存过 = localStorage.getItem('选中的人模');
  if (存过) 候选.push(存过);
  (CONFIG.avatarUrls || []).forEach((u) => 候选.push(u));

  const avatar = new Stage($('#pane-avatar'), 'avatar');
  await avatar.init();
  let ok = false;
  for (const url of [...new Set(候选)]) {
    try { await avatar.loadModel(encodeURI(url)); ok = true; break; }
    catch (e) { console.warn('加载失败', url, e?.message || e); }
  }
  if (!ok) { $('#hint1').textContent = '模型加载失败'; return; }
  S.avatar = avatar;
  S.THREE = avatar.THREE;
  $('#hint1')?.remove();

  // 右手边：同一模型的手部特写（骨骼名一致，姿势天然同步）
  try {
    const hand = new Stage($('#pane-hand'), 'hand');
    await hand.init();
    await hand.loadCloned(avatar, { autoPose: false, frameHand: true });
    S.hand = hand;
    $('#hint2')?.remove();
  } catch (e) { console.warn('手部特写失败', e); }

  avatar.model.traverse((o) => {
    if (!o.isBone) return;
    S.骨骼.push(o.name);
    S.初始四元数.set(o.name, o.quaternion.clone());
  });

  // 基础姿势：本地缓存 → 文件
  let 基础 = null;
  try {
    基础 = JSON.parse(localStorage.getItem('自定义初始姿势-v8') || 'null');
    if (!基础) {
      const r = await fetch('../句库/基础姿势.json', { cache: 'no-store' });
      if (r.ok) 基础 = await r.json();
    }
  } catch { /* 忽略 */ }
  if (基础) await 应用基础姿势(基础, false);

  const sel = $('#骨骼');
  sel.innerHTML = '';
  // 手指优先排序
  { const 优 = (n) => (/_Finger\d+$/.test(n) ? 0 : /_Hand$/.test(n) ? 1 : /_Forearm$/.test(n) ? 2 : /_UpperArm$/.test(n) ? 3 : /_Clavicle$/.test(n) ? 4 : 5); S.骨骼.sort((a, b) => 优(a) - 优(b) || a.localeCompare(b)); }
  S.骨骼.forEach((name) => {
    const o = document.createElement('option');
    o.value = name;
    o.textContent = 骨骼中文名(name);
    sel.appendChild(o);
  });
  选中骨骼(S.骨骼[0]);
  初始化模块拖动();
  刷新捆绑提示();
}

/* ---------------- 姿势 ---------------- */

/** 两个画布同时执行 */
function 双方(处理) {
  for (const st of [S.avatar, S.hand]) {
    if (!st?.model) continue;
    处理(st);
    st.model.updateMatrixWorld(true);
  }
}

function 骨骼节点(name) {
  return S.avatar?.model?.getObjectByName(name) || null;
}

function 选中骨骼(name) {
  // 多选捆绑模式：把选到的骨骼放进待捆组
  if (S.多选捆绑 && name !== S.多选捆绑.源) {
    S.多选捆绑.目标.add(name);
    刷新捆绑提示();
  }
  // 旧的两根快速捆绑（Shift+S 单次）
  if (S.待捆绑 && S.上次骨骼 && S.上次骨骼 !== name) {
    加捆绑(S.上次骨骼, name);
    S.待捆绑 = false;
    toast('已捆绑：' + 骨骼中文名(S.上次骨骼) + ' ⇄ ' + 骨骼中文名(name), 2600);
  }
  S.上次骨骼 = name;
  刷新捆绑提示();
  const b = 骨骼节点(name);
  if (!b) return;
  const d = [弧度转度(b.rotation.x), 弧度转度(b.rotation.y), 弧度转度(b.rotation.z)];
  $('#rx').value = Math.round(d[0]);
  $('#ry').value = Math.round(d[1]);
  $('#rz').value = Math.round(d[2]);
  刷新数字();
}

function 刷新数字() {
  const x = $('#rx').value, y = $('#ry').value, z = $('#rz').value;
  $('#vx').textContent = x + '°';
  $('#vy').textContent = y + '°';
  $('#vz').textContent = z + '°';
  $('#nx').value = x; $('#ny').value = y; $('#nz').value = z;
}

function 应用当前角度() {
  const name = $('#骨骼').value;
  const x = 度转弧度(+$('#rx').value || 0);
  const y = 度转弧度(+$('#ry').value || 0);
  const z = 度转弧度(+$('#rz').value || 0);
  双方((st) => {
    const b = st.model.getObjectByName(name);
    if (b) b.rotation.set(x, y, z);
  });
  const 同步数 = 同步捆绑(name, x, y, z);
  if (同步数) 刷新捆绑提示();
}

/** 把"度"为单位的基础姿势对象套到两个画布，并同步"初始姿势"（关键：否则播完动作会跳回崩坏姿势） */
async function 应用基础姿势(对象, 存本地 = true) {
  双方((st) => {
    for (const [name, v] of Object.entries(对象)) {
      const b = st.model.getObjectByName(name);
      if (!b) continue;
      b.rotation.set(度转弧度(v[0]), 度转弧度(v[1]), 度转弧度(v[2]));
    }
  });
  // 同步每个画布的"初始姿势"，这样播放结束/恢复初始都回到基础姿势
  for (const st of [S.avatar, S.hand]) {
    if (!st) continue;
    st._setCurrentAsRestPose();
  }
  // 更新内部基准四元数（当前姿势对比用）
  S.初始四元数 = new Map();
  for (const name of S.骨骼) {
    const b = 骨骼节点(name);
    if (b) S.初始四元数.set(name, b.quaternion.clone());
  }
  if (存本地) {
    localStorage.setItem('自定义初始姿势-v8', JSON.stringify(对象));
    await fetch('../api/保存基础姿势', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ 数据: 对象 }),
    }).catch(() => {});
  }
  选中骨骼($('#骨骼').value);
}

function 当前姿势() {
  const out = {};
  for (const name of S.骨骼) {
    const b = 骨骼节点(name);
    if (!b) continue;
    const q0 = S.初始四元数.get(name);
    const dot = q0 ? Math.abs(b.quaternion.dot(q0)) : 1;
    const 角度 = 2 * Math.acos(Math.min(1, dot)) * 180 / Math.PI;
    if (角度 > 1.0) {
      out[name] = [弧度转度(b.rotation.x), 弧度转度(b.rotation.y), 弧度转度(b.rotation.z)]
        .map((x) => +x.toFixed(2));
    }
  }
  return out;
}

/* ---------------- 多选捆绑 ---------------- */
// Shift+S：开始收集（当前骨骼为源）；之后每选一根骨骼就加入待捆组；
// 点「完成捆绑」或按回车提交：一次把源骨骼与整组骨骼互相捆绑。

function 开始多选捆绑() {
  const 源 = document.getElementById('骨骼')?.value;
  if (!源) return;
  S.多选捆绑 = { 源, 目标: new Set() };
  刷新捆绑提示();
  toast('多选捆绑：继续选要绑的骨骼（可多根），选完点「完成捆绑」或按回车', 4000);
}

function 提交多选捆绑() {
  const 组 = S.多选捆绑;
  if (!组) return;
  let n = 0;
  组.目标.forEach((目标) => {
    if (!目标 || 目标 === 组.源) return;
    加捆绑(组.源, 目标);
    n++;
  });
  S.多选捆绑 = null;
  刷新捆绑提示();
  toast('已捆绑 ' + n + ' 根到 ' + 骨骼中文名(组.源), 3000);
}
/* ---------------- 关节捆绑 ---------------- */

function 加捆绑(a, b) {
  if (!S.捆绑.has(a)) S.捆绑.set(a, new Set());
  if (!S.捆绑.has(b)) S.捆绑.set(b, new Set());
  S.捆绑.get(a).add(b);
  S.捆绑.get(b).add(a);
  存捆绑();
}

function 解捆绑(name) {
  const 对方组 = S.捆绑.get(name);
  if (对方组) {
    对方组.forEach((o) => S.捆绑.get(o)?.delete(name));
    S.捆绑.delete(name);
  }
  存捆绑();
  刷新捆绑提示();
}

function 存捆绑() {
  const obj = {};
  S.捆绑.forEach((set, k) => { obj[k] = [...set]; });
  localStorage.setItem('骨骼捆绑', JSON.stringify(obj));
}

function 读捆绑() {
  try {
    const obj = JSON.parse(localStorage.getItem('骨骼捆绑') || '{}');
    S.捆绑 = new Map(Object.entries(obj).map(([k, v]) => [k, new Set(v)]));
  } catch { S.捆绑 = new Map(); }
}

/** 提示当前骨骼绑了谁 + 同步给它们 */
function 刷新捆绑提示() {
  const el = document.getElementById('捆绑提示');
  if (!el) return;
  if (S.多选捆绑) {
    el.style.color = '#ffb020';
    el.textContent = '⚡ 多选捆绑中：源 = ' + 骨骼中文名(S.多选捆绑.源) +
      '，已选 ' + S.多选捆绑.目标.size + ' 根（继续选，回车或点「完成捆绑」提交）';
    return;
  }
  const name = document.getElementById('骨骼')?.value;
  const 组 = S.捆绑.get(name);
  if (!组 || !组.size) {
    el.textContent = S.待捆绑 ? '⚡ 捆绑模式：再选另一根骨骼就绑上了' : '（没有捆绑）选中骨骼后按 Shift+S，再选另一根即可捆绑';
    el.style.color = S.待捆绑 ? '#ffb020' : '#9aa4b2';
    return;
  }
  el.style.color = '#7fc4ff';
  el.textContent = '🔗 已捆绑：' + [...组].map(骨骼中文名).join('、') + '（调这根，它们会一起动）';
}

/** 把同一组角度同步给捆绑的骨骼 */
function 同步捆绑(name, x, y, z) {
  const 组 = S.捆绑.get(name);
  if (!组) return 0;
  let n = 0;
  双方((st) => {
    组.forEach((other) => {
      const b = st.model.getObjectByName(other);
      if (b) { b.rotation.set(x, y, z); n++; }
    });
  });
  return n;
}

/* ---------------- ② 动作（多关键帧） ---------------- */

function 重排帧时间() {
  let t = 0;
  S.关键帧.forEach((k) => {
    k.时间 = +t.toFixed(3);
    t += (k.时长 || 0.35);
  });
}

function 记一帧() {
  S.关键帧.push({ 时间: 0, 时长: 0.35, 姿势: 当前姿势() });
  重排帧时间();
  刷新帧列表();
  document.getElementById('时间').value = +(t + 0.35).toFixed(2);   // 与旧版一致：每帧默认 0.35 秒
  toast('已记第 ' + S.关键帧.length + ' 帧（' + t.toFixed(2) + ' 秒）');
}

function 刷新帧列表() {
  const box = document.getElementById('帧列表');
  if (!box) return;
  if (!S.关键帧.length) { box.textContent = '还没有关键帧'; return; }
  box.innerHTML = '';
  S.关键帧.forEach((帧, i) => {
    const row = document.createElement('div');
    row.className = 'frameItem';
    row.draggable = true;
    row.dataset.index = i;
    row.style.cssText = 'display:flex;align-items:center;gap:6px;margin:3px 0;padding:2px 4px;border-radius:6px';

    const 柄 = document.createElement('span');
    柄.textContent = '≡';
    柄.title = '按住拖动可调整帧顺序';
    柄.style.cssText = 'cursor:grab;font-size:16px;color:#7aa7d9;letter-spacing:-1px';

    const 标 = document.createElement('span');
    标.textContent = '#' + (i + 1);
    标.style.cssText = 'width:32px;color:#9aa4b2';

    const 时 = document.createElement('input');
    时.type = 'number'; 时.min = '0.05'; 时.step = '0.05';
    时.value = (帧.时长 || 0.35).toFixed(2);
    时.style.cssText = 'width:74px';
    时.title = '这一帧到下一帧的时长（秒）';
    时.oninput = () => {
      帧.时长 = Math.max(0.05, +(时.value || 0.35));
      重排帧时间(); 刷新帧列表();
    };

    const 标签 = document.createElement('span');
    标签.textContent = '秒  @' + 帧.时间.toFixed(2) + 's · ' + Object.keys(帧.姿势).length + ' 骨';
    标签.style.cssText = 'color:#5b6472;font-size:11px';

    const 删 = document.createElement('button');
    删.textContent = '删';
    删.style.cssText = 'padding:0 7px;font-size:11px';
    删.onclick = () => { S.关键帧.splice(i, 1); 重排帧时间(); 刷新帧列表(); };

    row.append(柄, 标, 时, 标签, 删);

    row.ondragstart = (ev) => { ev.dataTransfer.setData('text/plain', String(i)); row.style.opacity = '0.4'; };
    row.ondragend = () => { row.style.opacity = '1'; };
    row.ondragover = (ev) => { ev.preventDefault(); row.style.background = 'rgba(77,163,255,.12)'; };
    row.ondragleave = () => { row.style.background = ''; };
    row.ondrop = (ev) => {
      ev.preventDefault();
      row.style.background = '';
      const 从 = parseInt(ev.dataTransfer.getData('text/plain'), 10);
      if (isNaN(从) || 从 === i) return;
      const [移] = S.关键帧.splice(从, 1);
      S.关键帧.splice(i, 0, 移);
      重排帧时间(); 刷新帧列表();
    };

    box.appendChild(row);
  });
}

function 烘焙关键帧() {
  const kfs = S.关键帧;
  if (kfs.length < 2) return null;
  const THREE = S.THREE;
  const 时长 = Math.max(0.1, kfs.reduce((a, k) => a + (k.时长 || 0.35), 0));
  const 帧数 = Math.max(2, Math.round(时长 * 30));
  const times = [];
  for (let i = 0; i <= 帧数; i++) times.push(+((i / 30)).toFixed(4));
  const 涉及 = new Set();
  kfs.forEach((k) => Object.keys(k.姿势).forEach((b) => 涉及.add(b)));
  if (!涉及.size) return null;
  const 基础 = {};
  for (const [name, q] of S.初始四元数) {
    const e = new THREE.Euler().setFromQuaternion(q, 'XYZ');
    基础[name] = [弧度转度(e.x), 弧度转度(e.y), 弧度转度(e.z)];
  }
  const tracks = [];
  for (const name of 涉及) {
    const values = [];
    for (const t of times) {
      let a = kfs[0], b = kfs[kfs.length - 1];
      for (let i = 0; i < kfs.length - 1; i++) {
        if (t >= kfs[i].时间 && t <= kfs[i + 1].时间) { a = kfs[i]; b = kfs[i + 1]; break; }
      }
      const span = Math.max(0.0001, b.时间 - a.时间);
      const p = Math.min(1, Math.max(0, (t - a.时间) / span));
      const ea = a.姿势[name] || 基础[name] || [0, 0, 0];
      const eb = b.姿势[name] || 基础[name] || [0, 0, 0];
      const q = new THREE.Quaternion().setFromEuler(new THREE.Euler(
        度转弧度(ea[0] + (eb[0] - ea[0]) * p),
        度转弧度(ea[1] + (eb[1] - ea[1]) * p),
        度转弧度(ea[2] + (eb[2] - ea[2]) * p), 'XYZ'));
      values.push(+q.x.toFixed(5), +q.y.toFixed(5), +q.z.toFixed(5), +q.w.toFixed(5));
    }
    tracks.push({ type: 'quaternion', name: name + '.quaternion', times, values });
  }
  return { duration: 时长, tracks };
}

function 预览动作() {
  const 烘焙 = 烘焙关键帧();
  if (!烘焙) { toast('至少要 2 个关键帧'); return; }
  const clip = { name: '预览', duration: 烘焙.duration, tracks: 烘焙.tracks };
  let ok = false;
  for (const st of [S.avatar, S.hand]) {
    const r = st?.playClip(clip);
    if (r && r.ok) ok = true;
  }
  toast(ok ? '播放中（' + 烘焙.duration.toFixed(2) + ' 秒）' : '播放失败');
}

async function 保存动作() {
  const 烘焙 = 烘焙关键帧();
  if (!烘焙) { toast('至少要 2 个关键帧'); return; }
  const 名称 = ($('#动作名').value || '').trim() || '未命名动作';
  const 数据 = { 名称, 类型: '动作', 时长: 烘焙.duration, 关键帧: S.关键帧, 烘焙 };
  try {
    const r = await fetch('../api/保存动作块', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ 名称, 分类: '动作', 数据 }),
    });
    const d = await r.json();
    if (d['成功']) { toast('动作已保存：' + d['文件'], 2600); await 刷新动作库(); }
    else toast('保存失败：' + (d['错误'] || '未知'));
  } catch (e) { toast('保存失败：' + (e?.message || e)); }
}

/* ---------------- ③ 取帧 ---------------- */

async function 刷新动作库() {
  try {
    const r = await fetch('../api/动作块列表', { cache: 'no-store' });
    const data = await r.json();
    S.动作库 = (data['块'] || []).filter((b) => (b['分类'] || '动作') === '动作');
  } catch { S.动作库 = []; }
  ['#取帧动作', '#词动作库'].forEach((sel) => {
    const el = $(sel);
    if (!el) return;
    el.innerHTML = '';
    if (!S.动作库.length) {
      const o = document.createElement('option');
      o.value = ''; o.textContent = '（先保存动作）'; el.appendChild(o);
      return;
    }
    S.动作库.forEach((b) => {
      const o = document.createElement('option');
      o.value = b['路径']; o.textContent = b['名称'];
      el.appendChild(o);
    });
  });
}

async function 取帧() {
  const 路径 = $('#取帧动作').value;
  const 帧号 = parseInt($('#取帧序号').value, 10);
  if (!路径) { toast('先选一个动作'); return; }
  if (!(帧号 >= 2)) { toast('只能取第 2 帧及以后（第一帧不能拷贝）'); return; }
  try {
    const r = await fetch('../' + 路径, { cache: 'no-store' });
    const 数据 = await r.json();
    const kfs = 数据.关键帧 || [];
    if (帧号 > kfs.length) { toast('这个动作只有 ' + kfs.length + ' 帧'); return; }
    双方((st) => {
      for (const [name, v] of Object.entries(kfs[帧号 - 1].姿势)) {
        const b = st.model.getObjectByName(name);
        if (b) b.rotation.set(度转弧度(v[0]), 度转弧度(v[1]), 度转弧度(v[2]));
      }
    });
    选中骨骼($('#骨骼').value);
    toast('已取「' + 数据.名称 + '」第 ' + 帧号 + ' 帧作为当前姿势', 2600);
  } catch (e) { toast('取帧失败：' + (e?.message || e)); }
}

/* ---------------- ④ 词（时间轴） ---------------- */

async function 加到时间轴() {
  const 路径 = $('#词动作库').value;
  if (!路径) { toast('先保存动作'); return; }
  const 起点 = Math.max(0, +(parseFloat($('#动作起点').value) || 0));
  try {
    const r = await fetch('../' + 路径, { cache: 'no-store' });
    const 数据 = await r.json();
    S.轴.push({ 动作: 数据, 起点 });
    重画时间轴();
    toast('已加入「' + 数据.名称 + '」@ ' + 起点.toFixed(2) + ' 秒');
  } catch (e) { toast('加入失败：' + (e?.message || e)); }
}

function 像素每秒() {
  const 总 = Math.max(0.4, +(parseFloat(document.getElementById('词时长').value) || 2));
  const 基准 = (document.getElementById('tl').clientWidth || 700) / 总;
  return Math.max(18, Math.min(600, 基准 * S.缩放));
}

function 重画时间轴() {
  const box = document.getElementById('tl');
  if (!box) return;
  const 总 = Math.max(0.4, +(parseFloat(document.getElementById('词时长').value) || 2));
  const 每秒 = 像素每秒();
  box.style.height = (34 + Math.max(1, S.轴.length) * 28) + 'px';
  box.innerHTML = '';

  // 刻度尺
  const 尺 = document.createElement('div');
  尺.style.cssText = 'position:relative;height:22px;border-bottom:1px solid #2a2f3a;cursor:pointer';
  const 步 = 每秒 * 0.5 < 28 ? 1 : 0.5;   // 缩得太小时按 1 秒一格
  for (let t = 0; t <= 总 + 0.001; t += 步) {
    const 刻 = document.createElement('div');
    刻.style.cssText = `position:absolute;left:${t * 每秒}px;top:0;bottom:0;border-left:1px solid #2a2f3a`;
    const 字 = document.createElement('span');
    字.textContent = t.toFixed(1) + 's';
    字.style.cssText = 'position:absolute;left:3px;top:2px;font-size:10px;color:#5b6472';
    刻.appendChild(字);
    尺.appendChild(刻);
  }
  尺.onclick = (ev) => {
    const r = 尺.getBoundingClientRect();
    S.时间 = Math.max(0, Math.min(总, (ev.clientX - r.left) / 每秒));
    应用合成(合成姿势(S.时间));
    刷新播放头();
  };
  box.appendChild(尺);

  // 轨道
  const 区 = document.createElement('div');
  区.style.cssText = 'position:relative';
  if (!S.轴.length) {
    const 空 = document.createElement('div');
    空.textContent = '时间轴是空的：左边选动作 → ＋加到时间轴';
    空.style.cssText = 'color:#5b6472;font-size:12px;padding:8px';
    区.appendChild(空);
  }
  S.轴.forEach((item, i) => {
    const 行 = document.createElement('div');
    行.style.cssText = 'position:relative;height:28px';
    const 条 = document.createElement('div');
    条.className = 'bar';
    条.style.cssText = `position:absolute;top:3px;height:22px;left:${item.起点 * 每秒}px;` +
      `width:${Math.max(20, (item.动作.时长 || 0.5) * 每秒)}px;background:linear-gradient(180deg,#2b6cb0,#1f4f83);` +
      'border:1px solid #4da3ff;border-radius:5px;color:#eaf2ff;font-size:11px;padding:2px 16px 2px 6px;' +
      'white-space:nowrap;overflow:hidden;cursor:grab;user-select:none';
    条.textContent = item.动作.名称;
    // 右边缘拉伸
    const 柄 = document.createElement('div');
    柄.style.cssText = 'position:absolute;right:0;top:0;width:10px;height:100%;cursor:ew-resize;background:rgba(255,255,255,.18)';
    条.appendChild(柄);

    const 吸附 = (v) => Math.max(0, Math.round(v / 0.05) * 0.05);
    let 拖 = null;
    柄.onpointerdown = (ev) => {
      ev.stopPropagation();
      拖 = { 模式: '拉', x: ev.clientX, 时长: item.动作.时长 || 0.5 };
      柄.setPointerCapture(ev.pointerId);
    };
    条.onpointerdown = (ev) => {
      if (ev.button !== 0) return;
      拖 = { 模式: '移', x: ev.clientX, 起点: item.起点 };
      条.setPointerCapture(ev.pointerId);
    };
    条.onpointermove = (ev) => {
      if (!拖) return;
      if (拖.模式 === '移') {
        item.起点 = +吸附(拖.起点 + (ev.clientX - 拖.x) / 每秒).toFixed(2);
        条.style.left = item.起点 * 每秒 + 'px';
      } else {
        const 新 = Math.max(0.1, 拖.时长 + (ev.clientX - 拖.x) / 每秒);
        item.动作.时长 = +吸附(新).toFixed(2);
        条.style.width = Math.max(20, item.动作.时长 * 每秒) + 'px';
      }
    };
    条.onpointerup = () => { 拖 = null; };
    条.oncontextmenu = (ev) => { ev.preventDefault(); S.轴.splice(i, 1); 重画时间轴(); };
    行.appendChild(条);
    区.appendChild(行);
  });
  box.appendChild(区);

  // 播放头
  const 头 = document.createElement('div');
  头.id = '播放头';
  头.style.cssText = 'position:absolute;top:0;bottom:0;width:2px;background:#ff6b6b;pointer-events:none;z-index:5';
  头.style.left = (S.时间 || 0) * 每秒 + 'px';
  box.style.position = 'relative';
  box.appendChild(头);
  刷新播放头();
}

function 刷新播放头() {
  const 头 = document.getElementById('播放头');
  if (!头) return;
  头.style.left = (S.时间 || 0) * 像素每秒() + 'px';
}

function 采样(动作, t) {
  const THREE = S.THREE;
  const pose = new Map();
  const 烘焙 = 动作.烘焙;
  if (!烘焙 || !烘焙.tracks) return pose;
  for (const tr of 烘焙.tracks) {
    const 骨 = tr.name.replace(/\.quaternion$/, '');
    const times = tr.times, vals = tr.values;
    if (!times.length) continue;
    let i = 0;
    while (i < times.length - 1 && times[i + 1] < t) i++;
    const t0 = times[i], t1 = times[Math.min(i + 1, times.length - 1)];
    const p = t1 > t0 ? Math.min(1, Math.max(0, (t - t0) / (t1 - t0))) : 0;
    const j = Math.min(i + 1, times.length - 1);
    const q0 = new THREE.Quaternion(vals[i * 4], vals[i * 4 + 1], vals[i * 4 + 2], vals[i * 4 + 3]);
    const q1 = new THREE.Quaternion(vals[j * 4], vals[j * 4 + 1], vals[j * 4 + 2], vals[j * 4 + 3]);
    pose.set(骨, q0.slerp(q1, p));
  }
  return pose;
}

function 合成姿势(t) {
  const pose = new Map();
  for (const item of S.轴) {
    const 局部 = t - item.起点;
    if (局部 < 0 || 局部 > (item.动作.时长 || 0.5)) continue;
    for (const [骨, q] of 采样(item.动作, 局部)) pose.set(骨, q);
  }
  return pose;
}

function 应用合成(pose) {
  双方((st) => {
    for (const name of S.骨骼) {
      const b = st.model.getObjectByName(name);
      if (!b) continue;
      const q = pose.get(name) || S.初始四元数.get(name);
      if (q) b.quaternion.copy(q);
    }
  });
}

let 上一帧 = 0;
function 循环(ts) {
  if (!S.播放中) return;
  const dt = 上一帧 ? (ts - 上一帧) / 1000 : 0;
  上一帧 = ts;
  S.时间 += dt;
  const 总 = Math.max(0.4, +(parseFloat($('#词时长').value) || 2));
  if (S.时间 > 总) { S.时间 = 总; S.播放中 = false; }
  应用合成(合成姿势(S.时间));
  刷新播放头();
  $('#提示').textContent = '播放中 ' + S.时间.toFixed(2) + ' / ' + 总.toFixed(2) + ' 秒';
  if (S.播放中) requestAnimationFrame(循环);
  else $('#提示').textContent = '播放结束';
}

async function 保存词() {
  if (!S.轴.length) {
    // 时间轴为空但选了动作：自动加进去，避免"存了动作却没存成词"
    const 选 = document.getElementById('词动作库');
    if (选 && 选.value) {
      await 加到时间轴();
      await new Promise((r) => setTimeout(r, 400));
    } else {
      toast('请先保存动作，并在「动作」下拉里选中它，再点保存词');
      return;
    }
  }
  const THREE = S.THREE;
  const 总 = Math.max(0.4, +(parseFloat($('#词时长').value) || 2));
  const 帧数 = Math.max(2, Math.round(总 * 30));
  const times = [];
  for (let i = 0; i <= 帧数; i++) times.push(+((i / 30)).toFixed(4));
  const 涉及 = new Set();
  for (const item of S.轴) for (const tr of (item.动作.烘焙?.tracks || [])) 涉及.add(tr.name.replace(/\.quaternion$/, ''));
  const tracks = [];
  for (const name of 涉及) {
    const values = [];
    for (const t of times) {
      const q = 合成姿势(t).get(name);
      if (!q) continue;
      values.push(+q.x.toFixed(5), +q.y.toFixed(5), +q.z.toFixed(5), +q.w.toFixed(5));
    }
    tracks.push({ type: 'quaternion', name: name + '.quaternion', times, values });
  }
  const 名称 = ($('#词名').value || '').trim() || '未命名词';
  const 数据 = {
    名称, 类型: '词', 时长: 总,
    时间轴: S.轴.map((x) => ({ 动作: x.动作.名称, 起点: x.起点 })),
    烘焙: { duration: 总, tracks },
  };
  try {
    const r = await fetch('../api/保存动作块', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ 名称, 分类: '词', 数据 }),
    });
    const d = await r.json();
    if (d['成功']) { $('#提示').textContent = '已保存词：' + d['文件']; toast('词已保存：' + d['文件'], 2600); }
    else toast('保存失败：' + (d['错误'] || '未知'));
  } catch (e) { toast('保存失败：' + (e?.message || e)); }
}

/** 把当前时间轴合成结果保存成「整句动作」，演示页面点这个编号的句子就能播 */
async function 保存整句() {
  if (!S.轴.length) { toast('时间轴是空的：先把动作加进时间轴'); return; }
  const THREE = S.THREE;
  const 总 = Math.max(0.4, +(parseFloat($('#词时长').value) || 2));
  const 帧数 = Math.max(2, Math.round(总 * 30));
  const times = [];
  for (let i = 0; i <= 帧数; i++) times.push(+((i / 30)).toFixed(4));
  const 涉及 = new Set();
  for (const item of S.轴) for (const tr of (item.动作.烘焙?.tracks || [])) 涉及.add(tr.name.replace(/\.quaternion$/, ''));
  const tracks = [];
  for (const name of 涉及) {
    const values = [];
    for (const t of times) {
      const q = 合成姿势(t).get(name);
      if (!q) continue;
      values.push(+q.x.toFixed(5), +q.y.toFixed(5), +q.z.toFixed(5), +q.w.toFixed(5));
    }
    tracks.push({ type: 'quaternion', name: name + '.quaternion', times, values });
  }
  const 名称 = (document.getElementById('整句文件名').value || '').trim();
  if (!名称) { toast('先填整句文件名，例如 001-ni-hao'); return; }
  const 数据 = { name: 名称, duration: 总, tracks };
  try {
    const r = await fetch('../api/保存动作', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ 名称, 数据 }),
    });
    const d = await r.json();
    if (d['成功']) {
      document.getElementById('提示').textContent = '已保存整句动作：' + d['文件'];
      toast('整句动作已保存：' + d['文件'] + '（演示页面点这句就能播）', 3000);
    } else toast('保存失败：' + (d['错误'] || '未知'));
  } catch (err) { toast('保存失败：' + (err?.message || err)); }
}
/* ---------------- ⑤ 句子 = 词序列 ---------------- */
const 序列状态 = { 句子: '', 词: [] };

async function 初始化序列区() {
  // 句子下拉
  try {
    const r = await fetch('../句库/句子表.json', { cache: 'no-store' });
    const doc = await r.json();
    const sel = document.getElementById('序列句子');
    sel.innerHTML = '';
    (doc.sentences || []).forEach((s) => {
      const o = document.createElement('option');
      o.value = s.slug;
      o.textContent = s.id + ' ' + s.text;
      sel.appendChild(o);
    });
  } catch (e) { console.warn('句子表读取失败', e); }
  await 刷新词下拉();
}

async function 刷新词下拉() {
  const sel = document.getElementById('序列词库');
  if (!sel) return;
  sel.innerHTML = '';
  let 词们 = [];
  try {
    const r = await fetch('../api/动作块列表', { cache: 'no-store' });
    const d = await r.json();
    词们 = (d['块'] || []).filter((b) => (b['分类'] || '') === '词');
  } catch {}
  if (!词们.length) {
    const o = document.createElement('option');
    o.value = ''; o.textContent = '（先保存词）'; sel.appendChild(o); return;
  }
  词们.forEach((b) => {
    const o = document.createElement('option');
    o.value = b['路径']; o.textContent = b['名称'];
    sel.appendChild(o);
  });
}

function 渲染序列() {
  const box = document.getElementById('序列显示');
  if (!box) return;
  if (!序列状态.词.length) { box.textContent = '（还没有词）'; return; }
  box.innerHTML = '';
  序列状态.词.forEach((x, i) => {
    const row = document.createElement('div');
    row.style.cssText = 'display:flex;align-items:center;gap:6px;margin:2px 0';
    row.appendChild(document.createTextNode('#' + (i + 1) + ' ' + x.名称 + '  起点'));
    const 输 = document.createElement('input');
    输.type = 'number'; 输.step = '0.05'; 输.min = '0';
    输.value = (x.起点 || 0).toFixed(2);
    输.style.width = '74px';
    输.oninput = () => { x.起点 = Math.max(0, +(输.value || 0)); };
    row.appendChild(输);
    row.appendChild(document.createTextNode('秒'));
    box.appendChild(row);
  });
}

async function 序列加词() {
  let sel = document.getElementById('序列词库');
  if (!sel || !sel.value) { try { await 刷新词下拉(); } catch (e) {} sel = document.getElementById('序列词库'); }
  if (!sel || !sel.value) { toast('先保存并选择一个词'); return; }
  const 名 = sel.options[sel.selectedIndex].textContent;
  const 末 = 序列状态.词.reduce((a, x) => Math.max(a, (x.起点 || 0) + 0.5), 0);
  序列状态.词.push({ 名称: 名, 路径: sel.value, 起点: +末.toFixed(2) });
  渲染序列();
  toast('已加入序列：' + sel.options[sel.selectedIndex].textContent);
}

async function 保存序列() {
  const 句子 = document.getElementById('序列句子').value;
  if (!句子) { toast('先选句子'); return; }
  if (!序列状态.词.length) { toast('序列是空的'); return; }
  let 表 = {};
  try {
    const r = await fetch('../句库/句子动作表.json', { cache: 'no-store' });
    if (r.ok) 表 = await r.json();
  } catch {}
  表[句子] = 序列状态.词.map((x) => ({ 词: x.名称, 起点: +(x.起点 || 0).toFixed(2) }));
  try {
    const r = await fetch('../api/保存句子动作表', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ 数据: 表 }),
    });
    const d = await r.json();
    if (d['成功']) {
      document.getElementById('序列提示').textContent = '已保存：' + 句子 + ' = ' +
        表[句子].map((x) => x.词 + '@' + x.起点 + 's').join(' → ');
      toast('词序列已保存，演示页面点这句会依次播放', 3000);
    } else toast('保存失败：' + (d['错误'] || '未知'));
  } catch (e) { toast('保存失败：' + (e?.message || e)); }
}


// 各模块用标题上的 ≡ 拖动排序
function 初始化模块拖动() {
   document.querySelectorAll('.box').forEach((box) => {
    const 标题 = box.querySelector('h2');
    if (!标题 || 标题.querySelector('.拖动手柄')) return;
    标题.draggable = true;
    const 柄 = document.createElement('span');
    柄.className = '拖动手柄';
    柄.textContent = '≡';
    柄.title = '按住拖动可移动这个模块';
    柄.style.cssText = 'float:right;cursor:grab;color:#7aa7d9;font-size:16px;letter-spacing:-1px';
    标题.prepend(柄);

    标题.ondragstart = (ev) => { ev.dataTransfer.setData('text/plain', '模块'); box.classList.add('拖动中'); box.style.opacity = '0.5'; };
    标题.ondragend = () => { box.style.opacity = '1'; box.classList.remove('拖动中'); };
    box.ondragover = (ev) => {
      ev.preventDefault();
      const 拖 = document.querySelector('.box.拖动中');
      if (!拖 || 拖 === box) return;
      const r = box.getBoundingClientRect();
      const 后 = (ev.clientY - r.top) > r.height / 2;
      box.parentNode.insertBefore(拖, 后 ? box.nextSibling : box);
    };
  });
}

/* ---------------- 基础姿势管理 ---------------- */

async function 同步基础提示() {
  let 本地 = '没有';
  let 文件 = '没有';
  try { 本地 = localStorage.getItem('自定义初始姿势-v8') ? '有' : '没有'; } catch { /* */ }
  try { const r = await fetch('../句库/基础姿势.json', { method: 'HEAD', cache: 'no-store' }); 文件 = r.ok ? '有' : '没有'; } catch { /* */ }
  const el = $('#基础提示');
  if (el) el.textContent = '当前：浏览器里 ' + 本地 + ' · 文件里 ' + 文件 + '（设基础姿势会同时写这两处，并自动备份旧版为 基础姿势-v1.json）';
}

/* ---------------- 绑定 ---------------- */

function 绑定() {
  $('#骨骼').onchange = () => 选中骨骼($('#骨骼').value);
  ['rx', 'ry', 'rz'].forEach((id) => { $('#' + id).oninput = () => { 刷新数字(); 应用当前角度(); }; });
  ['nx', 'ny', 'nz'].forEach((numId) => {
    const el = $('#' + numId);
    el.oninput = () => {
      const map = { nx: 'rx', ny: 'ry', nz: 'rz' };
      $('#' + map[numId]).value = Math.max(-180, Math.min(180, +el.value || 0));
      刷新数字(); 应用当前角度();
    };
  });

  $('#恢复初始').onclick = () => {
    for (const st of [S.avatar, S.hand]) st?._restoreRestPose?.();
    选中骨骼($('#骨骼').value);
    toast('已恢复基础姿势');
  };
  $('#只恢复这根').onclick = () => {
    const name = $('#骨骼').value;
    const q = S.初始四元数.get(name);
    双方((st) => { const b = st.model.getObjectByName(name); if (b && q) b.quaternion.copy(q); });
    选中骨骼(name);
    toast('这根已恢复');
  };

  $('#设为基础').onclick = async () => {
    const 对象 = {};
    for (const name of S.骨骼) {
      const b = 骨骼节点(name);
      if (!b) continue;
      const e = new S.THREE.Euler().setFromQuaternion(b.quaternion, 'XYZ');
      对象[name] = [弧度转度(e.x), 弧度转度(e.y), 弧度转度(e.z)].map((x) => +x.toFixed(2));
    }
    await 应用基础姿势(对象, true);
    toast('已设为基础姿势（' + Object.keys(对象).length + ' 根骨骼），并备份旧版', 3000);
    await 同步基础提示();
  };
  $('#导出基础').onclick = async () => {
    const 对象 = {};
    for (const name of S.骨骼) {
      const b = 骨骼节点(name);
      if (!b) continue;
      const e = new S.THREE.Euler().setFromQuaternion(b.quaternion, 'XYZ');
      对象[name] = [弧度转度(e.x), 弧度转度(e.y), 弧度转度(e.z)].map((x) => +x.toFixed(2));
    }
    try {
      const r = await fetch('../api/保存基础姿势', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ 数据: 对象 }),
      });
      const d = await r.json();
      toast(d['成功'] ? '已写入文件：' + d['文件'] : '失败：' + (d['错误'] || ''), 2600);
      await 同步基础提示();
    } catch (e) { toast('失败：' + (e?.message || e)); }
  };
  $('#从文件读').onclick = async () => {
    try {
      const r = await fetch('../句库/基础姿势.json', { cache: 'no-store' });
      if (!r.ok) { toast('还没有文件，先点「永久保存到文件」'); return; }
      const 对象 = await r.json();
      await 应用基础姿势(对象, true);
      toast('已从文件读取基础姿势（' + Object.keys(对象).length + ' 根骨骼）', 2600);
      await 同步基础提示();
    } catch (e) { toast('读取失败：' + (e?.message || e)); }
  };
  $('#撤销基础').onclick = async () => {
    try {
      const r = await fetch('../api/撤销基础姿势', { method: 'POST' });
      const d = await r.json();
      if (!d['成功']) { toast('撤销失败：' + (d['错误'] || '未知')); return; }
      localStorage.removeItem('自定义初始姿势-v8');
      toast('已用上一次的基础姿势覆盖，正在刷新…', 2500);
      setTimeout(() => location.reload(), 900);
    } catch (e) { toast('撤销失败：' + (e?.message || e)); }
  };

  $('#记一帧').onclick = 记一帧;
  $('#清空帧').onclick = () => { S.关键帧 = []; 刷新帧列表(); toast('已清空关键帧'); };
  $('#预览动作').onclick = 预览动作;
  $('#保存动作').onclick = 保存动作;

  $('#取帧按钮').onclick = 取帧;
  $('#刷新动作库').onclick = async () => { await 刷新动作库(); toast('动作库已刷新'); };

  $('#加到时间轴').onclick = 加到时间轴;
  $('#播放词').onclick = () => { S.播放中 = true; S.时间 = 0; 上一帧 = 0; requestAnimationFrame(循环); };
  $('#停止词').onclick = () => { S.播放中 = false; S.时间 = 0; 应用合成(new Map()); $('#提示').textContent = '已停止'; };
  $('#清空轴').onclick = () => { S.轴 = []; 重画时间轴(); toast('时间轴已清空'); };
  $('#保存词').onclick = 保存词;
  $('#词时长').oninput = 重画时间轴;
  window.addEventListener('resize', 重画时间轴);
}

// Shift+S：进入捆绑模式，再选另一根骨骼即完成捆绑；Esc 取消
window.addEventListener('keydown', (ev) => {
  if (ev.shiftKey && (ev.key === 'S' || ev.key === 's')) {
    ev.preventDefault();
    const 当前 = document.getElementById('骨骼')?.value;
    if (!当前) return;
    开始多选捆绑();
  }
  if (ev.key === 'Escape') {
    window.__动作编辑器.待捆绑 = false;
    window.__动作编辑器.多选捆绑 = null;
    刷新捆绑提示();
  }
  if (ev.key === 'Enter' && window.__动作编辑器.多选捆绑) {
    ev.preventDefault();
    提交多选捆绑();
  }
});

document.getElementById('完成捆绑')?.addEventListener('click', () => { if (window.__动作编辑器.多选捆绑) 提交多选捆绑(); else toast('先按 Shift+S 开始多选'); });
document.getElementById('清除捆绑')?.addEventListener('click', () => {
  const 当前 = document.getElementById('骨骼')?.value;
  if (当前) { 解捆绑(当前); toast('已解除这根骨骼的捆绑'); }
});

// ⑤ 句子=词序列 的按钮绑定（放在启动前，元素已存在）
document.getElementById('序列加词')?.addEventListener('click', 序列加词);
document.getElementById('序列清空')?.addEventListener('click', () => { 序列状态.词 = []; 渲染序列(); });
document.getElementById('序列保存')?.addEventListener('click', 保存序列);


// 时间轴：空格播放/暂停、±缩放、Ctrl+滚轮缩放
document.addEventListener('keydown', (ev) => {
  if (ev.code === 'Space' && !/INPUT|SELECT|TEXTAREA/.test((ev.target || {}).tagName || '')) {
    ev.preventDefault();
    const 播 = document.getElementById('播放词');
    const 停 = document.getElementById('停止词');
    if (window.__动作编辑器.播放中) 停?.click(); else 播?.click();
  }
});
document.getElementById('缩放加')?.addEventListener('click', () => { window.__动作编辑器.缩放 = Math.min(8, window.__动作编辑器.缩放 * 1.5); 重画时间轴(); });
document.getElementById('缩放减')?.addEventListener('click', () => { window.__动作编辑器.缩放 = Math.max(0.2, window.__动作编辑器.缩放 / 1.5); 重画时间轴(); });
document.getElementById('tl')?.addEventListener('wheel', (ev) => {
  if (!ev.ctrlKey) return;
  ev.preventDefault();
  window.__动作编辑器.缩放 = Math.max(0.2, Math.min(8, window.__动作编辑器.缩放 * (ev.deltaY > 0 ? 0.9 : 1.1)));
  重画时间轴();
}, { passive: false });

启动().catch((e) => {
  console.error(e);
  toast('启动失败：' + (e?.message || e));
  window.__ready = true;
});
