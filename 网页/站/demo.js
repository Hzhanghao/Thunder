// 惊蛰 · 手语翻译演示页
import * as THREE from 'three';
import { Stage } from '../js/三维舞台.js';
import { CONFIG } from '../js/配置.js';

const $ = (s) => document.querySelector(s);
const $$ = (s) => [...document.querySelectorAll(s)];

/* ---------- 吐司 ---------- */
let toastTimer = 0;
function toast(msg, ms = 2200) {
  const el = $('#toast');
  el.textContent = msg;
  el.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('show'), ms);
}

/* ---------- 主题 / 字号 / 语言 ---------- */
function 切换主题(ev) {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  const x = ev?.clientX ?? innerWidth - 60;
  const y = ev?.clientY ?? 60;
  const 应用 = () => {
    document.documentElement.dataset.theme = next;
    localStorage.setItem("惊蛰-主题", next);
    if (舞台) 舞台.背景色();
  };
  if (matchMedia("(prefers-reduced-motion: reduce)").matches || !document.startViewTransition) return 应用();
  const r = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y)) * 1.1;
  document.documentElement.style.setProperty("--tx", x + "px");
  document.documentElement.style.setProperty("--ty", y + "px");
  document.documentElement.style.setProperty("--tr", r + "px");
  document.startViewTransition(应用);
}
const 字号档 = ['normal', 'large', 'senior'];
const 字号名 = { normal: '标准', large: '大', senior: '老年版' };
function 切换字号() {
  const cur = document.documentElement.dataset.size;
  const next = 字号档[(字号档.indexOf(cur) + 1) % 字号档.length];
  document.documentElement.dataset.size = next;
  localStorage.setItem('惊蛰-字号', next);
  $('#sizeBtn').textContent = next === 'normal' ? 'A' : next === 'large' ? 'A+' : 'A++';
  toast('字号：' + 字号名[next]);
}
function 切换语言() {
  const cur = document.documentElement.lang === 'en' ? 'zh-CN' : 'en';
  document.documentElement.lang = cur;
  localStorage.setItem('惊蛰-语言', cur);
  $('#langBtn').textContent = cur === 'en' ? '中' : 'EN';
  toast(cur === 'en' ? 'English' : '中文');
}

/* ---------- 舞台 ---------- */
let 舞台 = null;
let 模型源 = null;

class 演示舞台 extends Stage {
  背景色() {
    // 人物背景与页面主题相反：深色页面 → 亮一点的舞台；浅色页面 → 纯白舞台
    const dark = document.documentElement.dataset.theme === 'dark';
    this.scene.background = new THREE.Color(dark ? 0x15161a : 0xffffff);
  }
}

async function 启动舞台() {
  const pane = $('#stage');
  const stage = new 演示舞台(pane, 'avatar');
  await stage.init();
  stage.背景色();

  const 候选 = [];
  const 存 = localStorage.getItem('选中的人模');
  if (存) 候选.push(存);
  (CONFIG.avatarUrls || []).forEach((u) => 候选.push(u.startsWith('../') ? '../' + u : u));
  for (const url of [...new Set(候选)]) {
    try {
      await stage.loadModel(encodeURI(url));
      模型源 = url;
      break;
    } catch (e) { console.warn('模型加载失败', url, e?.message || e); }
  }
  舞台 = stage;
  $('#skeleton').classList.add('off');
  window.__stage = stage;
  window.__ready = true;
}

/* ---------- 数据 ---------- */
let 句子 = [];
let 卡组 = [];
let 词库 = [];

async function 读数据() {
  try {
    const r = await fetch('../../句库/句子表.json', { cache: 'no-store' });
    const doc = await r.json();
    句子 = doc.sentences || doc.句子 || [];
  } catch { 句子 = []; }
  卡组 = [];
  句子.slice(0, 6).forEach((s, i) => 卡组.push({ id: s.id, text: s.text, group: s.group || '' }));

  // 话题卡
  const chips = $('#chips');
  chips.innerHTML = '';
  const 分组 = new Map();
  句子.forEach((s) => { if (!分组.has(s.group)) 分组.set(s.group, []); 分组.get(s.group).push(s); });
  [...分组.keys()].slice(0, 6).forEach((g, i) => {
    const b = document.createElement('button');
    b.className = 'chip';
    b.textContent = `${i + 1}　${g}`;
    b.onclick = () => { $$('.chip').forEach((c) => c.classList.remove('on')); b.classList.add('on'); 播组(g); };
    chips.appendChild(b);
  });

  // 手动选句
  const sel = $('#manual');
  句子.forEach((s) => {
    const o = document.createElement('option');
    o.value = s.text;
    o.textContent = `${s.id} ${s.text}`;
    sel.appendChild(o);
  });
  sel.onchange = () => { if (sel.value) 处理(sel.value); };

  try {
    const d = await (await fetch('../../api/动作块列表', { cache: 'no-store' })).json();
    词库 = (d['块'] || []).filter((b) => (b['分类'] || '') === '词');
  } catch { 词库 = []; }
}

function 播组(group) {
  const 组内 = 句子.filter((s) => s.group === group);
  if (!组内.length) return;
  处理(组内[0].text);
}

/* ---------- 匹配 ---------- */
function 匹配句子(text) {
  const t = text.replace(/[，。！？、\s]/g, '');
  if (!t) return null;
  let best = null, bestScore = 0;
  for (const s of 句子) {
    const 词 = s.keywords || [];
    const 别名 = s.aliases || [];
    const 同一句 = s.text.replace(/[，。！？、\s]/g, '');
    let score = 0;
    if (同一句 === t) score = 1;
    else if (别名.includes(text) || 别名.includes(t)) score = 0.95;
    else {
      const 命中 = 词.filter((k) => t.includes(k)).length;
      if (词.length) score = (命中 / 词.length) * 0.8;
      if (同一句.includes(t) || t.includes(同一句)) score = Math.max(score, 0.72);
    }
    if (score > bestScore) { bestScore = score; best = s; }
  }
  return bestScore >= 0.5 ? best : null;
}

/* ---------- 播放 ---------- */
let 播放计时 = 0;
let 播放起点 = 0;
let 播放时长 = 0;
let 播放中 = false;
let 倍速 = 1;

function 播放(片段) {
  if (!片段 || !舞台) return false;
  const r = 舞台.playClip(片段);
  if (!r || !r.ok) return false;
  播放时长 = 片段.duration || 1;
  播放起点 = performance.now();
  播放中 = true;
  $('#playBtn').textContent = '❚❚';
  tick();
  return true;
}

function tick() {
  if (!播放中) return;
  const 过 = ((performance.now() - 播放起点) / 1000) * 倍速;
  const p = Math.min(1, 过 / 播放时长);
  $('#pfill').style.width = (p * 100).toFixed(1) + '%';
  $('#ptime').textContent = `${Math.min(过, 播放时长).toFixed(1)} / ${播放时长.toFixed(1)}`;
  if (p >= 1) { 播放中 = false; $('#playBtn').textContent = '▶'; return; }
  requestAnimationFrame(tick);
}

function 合成词序列(词名们, 词索引) {
  // 简化：逐词串行，构造成一个 clip
  const 段 = [];
  let 累计 = 0;
  for (const n of 词名们) {
    const w = 词索引.get(n);
    if (!w) continue;
    段.push({ 数据: w, 起点: 累计 });
    累计 += (w['时长'] || 1);
  }
  if (!段.length) return null;
  const times = [];
  for (let t = 0; t <= 累计 + 0.001; t += 1 / 30) times.push(+t.toFixed(4));
  const 骨集 = new Set();
  段.forEach((s) => ((s.数据['烘焙'] || {}).tracks || []).forEach((tr) => 骨集.add(tr.name.replace(/\.quaternion$/, ''))));
  const tracks = [];
  for (const 骨 of 骨集) {
    const values = [];
    for (const t of times) {
      let q = null;
      for (const s of 段) {
        const 局 = t - s.起点;
        if (局 < 0 || 局 > (s.数据['时长'] || 1)) continue;
        const tr = ((s.数据['烘焙'] || {}).tracks || []).find((x) => x.name === 骨 + '.quaternion');
        if (!tr) continue;
        let i = 0;
        while (i < tr.times.length - 1 && tr.times[i + 1] < 局) i++;
        const t0 = tr.times[i], t1 = tr.times[Math.min(i + 1, tr.times.length - 1)];
        const p = t1 > t0 ? Math.min(1, Math.max(0, (局 - t0) / (t1 - t0))) : 0;
        const j = Math.min(i + 1, tr.times.length - 1);
        const q0 = new THREE.Quaternion(tr.values[i * 4], tr.values[i * 4 + 1], tr.values[i * 4 + 2], tr.values[i * 4 + 3]);
        const q1 = new THREE.Quaternion(tr.values[j * 4], tr.values[j * 4 + 1], tr.values[j * 4 + 2], tr.values[j * 4 + 3]);
        q = q0.slerp(q1, p);
      }
      if (q) values.push(+q.x.toFixed(5), +q.y.toFixed(5), +q.z.toFixed(5), +q.w.toFixed(5));
    }
    if (values.length === times.length * 4) tracks.push({ type: 'quaternion', name: 骨 + '.quaternion', times, values });
  }
  return tracks.length ? { name: '词序列', duration: 累计, tracks } : null;
}

async function 取词数据(词名们) {
  const 索引 = new Map(词库.map((b) => [b['名称'], b['路径']]));
  const m = new Map();
  for (const n of 词名们) {
    const p = 索引.get(n);
    if (!p) return null;
    const r = await fetch('../../' + p, { cache: 'no-store' });
    if (!r.ok) return null;
    m.set(n, await r.json());
  }
  return m;
}

async function 切词播放(text) {
  const 名 = 词库.map((w) => w['名称']).filter((n) => n && text.includes(n))
    .sort((a, b) => b.length - a.length);
  const 序 = [];
  let i = 0;
  while (i < text.length) {
    const hit = 名.find((n) => text.startsWith(n, i));
    if (hit) { 序.push(hit); i += hit.length; } else i += 1;
  }
  $('#echo').innerHTML = 序.length ? '切词：<b>' + 序.join(' / ') + '</b>' : '切词：没有匹配到已收录的词';
  if (!序.length) return null;
  const 数据 = await 取词数据(序);
  if (!数据) return null;
  return 合成词序列(序, 数据);
}

async function 处理(text) {
  $('#subtitle').textContent = text;
  const 命中 = 匹配句子(text);
  let 片段 = null;

  if (命中) {
    try {
      const r = await fetch(`../../句库/动作文件/${命中.slug}.json`, { cache: 'no-store' });
      if (r.ok) 片段 = await r.json();
    } catch { /* 没有整句动作就往下走 */ }
  }
  if (!片段) 片段 = await 切词播放(text);

  if (片段) {
    $('#noSign').hidden = true;
    $('#stage').classList.remove('grayed');
    $('#explain').hidden = true;
    if (命中 && 命中.card) {
      $('#explain').hidden = false;
      $('#explain').textContent = 命中.card;
    }
    播放(片段);
  } else {
    $('#noSign').hidden = false;
    $('#stage').classList.add('grayed');
    $('#explain').hidden = true;
    toast('这句还没有收录手语，只显示字幕');
  }
}

/* ---------- 启动 ---------- */

/** 一屏布局：把剩余高度全部给舞台，避免中间留白（模板里 flex 在某些浏览器不生效） */
function 适配一屏() {
  const 包 = document.querySelector('.stage-wrap');
  const 台 = document.querySelector('.stage');
  const 读 = document.querySelector('.readout');
  if (!包 || !台 || !读) return;
  const 可用 = 包.clientHeight - 读.offsetHeight - 8;
  if (可用 > 160) 台.style.height = 可用 + 'px';
}
window.addEventListener('resize', 适配一屏);

async function 启动() {
  const 主 = localStorage.getItem('惊蛰-主题');
  if (主) document.documentElement.dataset.theme = 主;
  const 号 = localStorage.getItem('惊蛰-字号');
  if (号) { document.documentElement.dataset.size = 号; $('#sizeBtn').textContent = 号 === 'normal' ? 'A' : 号 === 'large' ? 'A+' : 'A++'; }
  const 语 = localStorage.getItem('惊蛰-语言');
  if (语) { document.documentElement.lang = 语; $('#langBtn').textContent = 语 === 'en' ? '中' : 'EN'; }

  $('#themeBtn').onclick = 切换主题;
  $('#sizeBtn').onclick = 切换字号;
  $('#langBtn').onclick = 切换语言;

  // 返回顶部
  const top = $('#toTop'), ring = $('#toTopRing');
  addEventListener('scroll', () => {
    const y = scrollY;
    top.classList.toggle('on', y > 400);
    const 总 = document.body.scrollHeight - innerHeight;
    ring.style.strokeDashoffset = String(100 - (总 > 0 ? Math.min(1, y / 总) : 0) * 100);
  }, { passive: true });
  top.onclick = () => scrollTo({ top: 0, behavior: 'smooth' });

  // 播放控件
  $('#playBtn').onclick = () => {
    if (!播放中) { if (播放时长 > 0) { 播放起点 = performance.now(); 播放中 = true; $('#playBtn').textContent = '❚❚'; tick(); } }
    else { 播放中 = false; $('#playBtn').textContent = '▶'; 舞台?.playClip({ name: '暂停', duration: 0.01, tracks: [] }); }
  };
  $('#speedBtn').onclick = () => {
    倍速 = 倍速 === 1 ? 1.5 : 倍速 === 1.5 ? 2 : 倍速 === 2 ? 0.5 : 1;
    $('#speedBtn').textContent = 倍速 + '×';
    toast('播放速度 ' + 倍速 + '×');
  };
  $('#replayBtn').onclick = () => { if (window.__上次片段) 播放(window.__上次片段); else toast('还没有可重播的内容'); };

  // 说话按钮（浏览器语音识别）
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  const talk = $('#talk');
  if (SR) {
    let rec = null;
    talk.onclick = () => {
      if (rec) { rec.stop(); rec = null; talk.classList.remove('rec'); talk.textContent = '按住说话'; return; }
      rec = new SR();
      rec.lang = 'zh-CN';
      rec.interimResults = false;
      rec.onresult = (e) => { const t = e.results[0][0].transcript; if (t) 处理(t); };
      rec.onend = () => { rec = null; talk.classList.remove('rec'); talk.textContent = '按住说话'; };
      rec.onerror = () => toast('没听清，试试点话题卡或输入文字');
      rec.start();
      talk.classList.add('rec');
      talk.textContent = '正在听…点一下结束';
    };
  } else {
    talk.onclick = () => toast('这个浏览器不支持语音识别，请用输入框');
    talk.disabled = true;
  }

  // 输入
  $('#typed').addEventListener('keydown', (e) => { if (e.key === 'Enter') { const v = e.target.value.trim(); if (v) { 处理(v); e.target.value = ''; } } });

  // 上报缺词
  $('#report').onclick = () => {
    const t = $('#subtitle').textContent.trim();
    try {
      const arr = JSON.parse(localStorage.getItem('missingReports') || '[]');
      arr.push({ text: t, at: new Date().toISOString() });
      localStorage.setItem('missingReports', JSON.stringify(arr));
    } catch { /* 忽略 */ }
    toast('已记录：' + t);
  };

  // 试播手指动作
  $('#testClip').onclick = () => { 舞台?.playTestClip(); toast('试播手指开合'); };

  // 对准手 / 跟随手
  $('#arrange').onclick = () => { 舞台?.对准左手?.(); toast('镜头对准左手'); };
  $('#follow').onchange = (e) => { if (舞台) 舞台.autoFollow = e.target.checked; };

  await 读数据();
  await 启动舞台();
  适配一屏();
  setTimeout(适配一屏, 300);
  setTimeout(适配一屏, 1200);
}

启动().catch((e) => {
  console.error(e);
  toast('启动失败：' + (e?.message || e));
  window.__ready = true;
});
