/* 惊蛰 · 手语翻译页（皮：我们的界面；骨：队友的模块）
   骨 = 网页/js/三维舞台.js（Stage + 初始姿势）
        网页/js/词库分词.js（buildWordLib / segmentText / segmentLabel）
        网页/js/匹配句子.js（scoreOf 整句打分）
        网页/js/单字绑定.js（单字缺词 → 近义整词）
        句库/词库/手语词库.json + 句库/手语动作/clips/*.json */
import { Stage, 初始姿势 } from '../js/三维舞台.js';
import { CONFIG } from '../js/配置.js';
import { buildWordLib, segmentText, segmentLabel } from '../js/词库分词.js';
import { scoreOf, DEFAULT_THRESHOLD } from '../js/匹配句子.js';
import { SINGLE_CHAR_BINDINGS } from '../js/单字绑定.js';
import { 采集基准, 限幅片段, 隐藏网格 } from './骨架适配.js';

const $ = (s) => document.querySelector(s);
const 根 = document.documentElement;

/* ---------- 主题 / 字号 / 语言 ---------- */
根.dataset.theme = localStorage.getItem('主题') || 'light';
const 存字号 = localStorage.getItem('字号');
if (存字号) 根.dataset.size = 存字号;

function 更新图标() {
  const link = document.getElementById('favicon');
  const 暗 = 根.dataset.theme === 'dark';
  const 路径 = 暗 ? 'assets/icon-dark.png' : 'assets/icon-light.png';
  if (link) link.href = 路径 + '?v=' + Date.now();
  const 品牌 = document.getElementById('brandIcon');
  if (品牌) 品牌.src = 路径;
}
function 刷新按钮() {
  $('#sizeBtn').textContent = 根.dataset.size === 'large' ? 'A+' : 根.dataset.size === 'senior' ? 'A++' : 'A';
  $('#langBtn').textContent = 根.dataset.lang === 'en' ? '中' : 'EN';
}
function 切主题() {
  根.dataset.theme = 根.dataset.theme === 'dark' ? 'light' : 'dark';
  localStorage.setItem('主题', 根.dataset.theme);
  更新图标();
}
function 切字号() {
  const 序 = ['normal', 'large', 'senior'];
  根.dataset.size = 序[(序.indexOf(根.dataset.size || 'normal') + 1) % 3];
  localStorage.setItem('字号', 根.dataset.size);
  刷新按钮();
  适配一屏();
}
function 切语言() {
  根.dataset.lang = 根.dataset.lang === 'en' ? 'zh' : 'en';
  localStorage.setItem('语言', 根.dataset.lang);
  刷新按钮();
}
$('#themeBtn').onclick = 切主题;
$('#sizeBtn').onclick = 切字号;
$('#langBtn').onclick = 切语言;
刷新按钮();
更新图标();

/* ---------- toast ---------- */
let toastTimer = 0;
function toast(msg, ms = 2200) {
  const t = $('#toast');
  t.textContent = msg;
  t.classList.add('on');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.remove('on'), ms);
}

/* ---------- 骨：队友的模块与数据 ---------- */
const 句库词表地址 = '../../句库/词库/手语词库.json';
const 句子表地址 = '../../句库/句子表.json';
const 片段目录 = '../../句库/手语动作/clips/';
const 片段缓存 = new Map();

let 舞台 = null;
let 词库 = null;          // buildWordLib 的结果（队友）
let 词库列表 = [];
let 句子们 = [];
let 上次片段 = null;
let 播放时长 = 0;
let 播放起点 = 0;
let 播放中 = false;
let 倍速 = 1;
let 处理序号 = 0;

const 编号 = (id) => String(id || '').replace(/[^0-9].*$/, '').padStart(8, '0');

async function 加载数据() {
  const 文档 = await fetch(句库词表地址, { cache: 'no-store' }).then((r) => r.json());
  词库列表 = Array.isArray(文档) ? 文档 : (文档.words || []);
  词库 = buildWordLib(文档);
  window.__词库 = 词库;
  window.__词库列表 = 词库列表;
  console.log('[骨] 词库就绪', 词库.byWord.size, '词 / 最长', 词库.maxLen);

  const 句表 = await fetch(句子表地址, { cache: 'no-store' }).then((r) => r.json());
  句子们 = 句表.sentences || 句表.句子 || [];
  console.log('[骨] 句子表', 句子们.length, '句');
}

function 条目(entry, word) {
  return { id: 编号(entry.id), word, duration: entry.duration || 2, has3d: entry.has3d !== false };
}

function 匹配句子(text) {
  let 最佳 = null;
  for (const item of 句子们) {
    const score = scoreOf(text, item);
    if (!最佳 || score > 最佳.score) 最佳 = { item, score };
  }
  if (最佳 && 最佳.score < DEFAULT_THRESHOLD) return null;
  return 最佳;
}

function 文本转词条(text) {
  const 句 = 匹配句子(text);
  const 目标 = 句 ? 句.item.text : text;
  const seg = segmentText(目标, 词库);
  const 标签 = segmentLabel(seg);
  const 词条 = [];
  for (const t of seg.tokens) {
    if (t.kind === 'word' && t.entry) { 词条.push(条目(t.entry, t.word)); continue; }
    if (t.kind === 'miss' && t.text) {
      const 绑 = SINGLE_CHAR_BINDINGS[t.text];
      if (绑) {
        const arr = 词库.byWord.get(绑);
        if (arr && arr[0]) 词条.push(条目(arr[0], 绑));
      }
    }
  }
  window.__上次分词 = {
    输入: text,
    命中句子: 句 ? { text: 句.item.text, score: +句.score.toFixed(2) } : null,
    分词: 标签,
    词条: 词条.map((x) => x.word),
  };
  console.log('[匹配]', 句 ? `${句.item.text} (${句.score.toFixed(2)})` : '未命中整句');
  console.log('[分词]', 标签);
  return 词条;
}

async function 取片段(id) {
  if (片段缓存.has(id)) return 片段缓存.get(id);
  const p = fetch(片段目录 + 'sign_language_word_' + id + '.json', { cache: 'no-store' })
    .then((r) => { if (!r.ok) throw new Error('clip ' + r.status); return r.json(); })
    .catch((e) => { 片段缓存.delete(id); throw e; });
  片段缓存.set(id, p);
  return p;
}

async function 拼序列(词条们) {
  const 片段们 = [];
  for (const 条 of 词条们) {
    try {
      const 原 = await 取片段(条.id);
      // 皮：过冲角度收回来（治穿模）；手指更严
      片段们.push(限幅片段(原, 舞台, 1));
    } catch (e) { console.warn('[播放] 跳过无片段', 条.word, e.message); }
  }
  if (!片段们.length) return null;
  const 合并 = new Map();
  let 偏移 = 0;
  for (const clip of 片段们) {
    const 时长 = clip.duration || 2;
    for (const tr of clip.tracks || []) {
      const key = tr.name;
      let 轨 = 合并.get(key);
      if (!轨) { 轨 = { type: tr.type || 'quaternion', name: key, times: [], values: [] }; 合并.set(key, 轨); }
      for (const t of tr.times) 轨.times.push(+(t + 偏移).toFixed(4));
      轨.values.push(...tr.values);
    }
    偏移 += 时长;
  }
  return { name: '词序列:' + 词条们.map((x) => x.word).join(''), duration: 偏移, tracks: [...合并.values()] };
}

/* ---------- 舞台（队友 Stage + 初始姿势） ---------- */
async function 启动舞台() {
  const 台 = new Stage($('#stage'), 'avatar');
  await 台.init();
  let ok = false;
  for (const u of (CONFIG.avatarUrls || [])) {
    try { await 台.loadModel(encodeURI(u.startsWith('../') ? '../' + u : u)); ok = true; break; }
    catch (e) { console.warn('[舞台] 模型失败', u, e?.message || e); }
  }
  if (!ok) throw new Error('模型全部加载失败');
  try {
    const r = await fetch('../../句库/基础姿势.json', { cache: 'no-store' });
    if (r.ok) { 初始姿势.写(await r.json()); 初始姿势.应用(台); }
  } catch (e) { console.warn('[舞台] 初始姿势失败', e); }
  // 皮：记住初始姿势下的骨骼四元数，用于给过冲动作限幅
  console.log('[适配] 基准骨骼', 采集基准(台), '隐藏网格', 隐藏网格(台).join(','));
  舞台 = 台;
  window.__stage = 台;
  window.__ready = true;
  $('#skeleton')?.classList.add('off');
}

function 适配一屏() {
  const 主 = $('.demo-main');
  const 台 = $('.stage');
  const 控 = $('.controls');
  if (!主 || !台 || !控) return;
  const 可用高 = innerHeight - 主.getBoundingClientRect().top - 控.offsetHeight - 24;
  const 可用宽 = 主.clientWidth;
  if (可用高 < 160 || 可用宽 < 200) return;
  let 宽 = 可用宽;
  let 高 = 宽 / 1.9;
  if (高 > 可用高) { 高 = 可用高; 宽 = 高 * 1.9; }
  台.style.width = Math.round(宽) + 'px';
  台.style.height = Math.round(高) + 'px';
  台.style.marginInline = 'auto';
}
addEventListener('resize', 适配一屏, { passive: true });

/* ---------- 播放 ---------- */
function 字幕(text) { const el = $('#subtitle'); if (el) el.textContent = text; }

function 播放(片段, 文本) {
  if (!片段 || !舞台) return;
  上次片段 = 片段;
  播放时长 = 片段.duration || 1;
  播放起点 = performance.now();
  播放中 = true;
  $('#playBtn').textContent = '❚❚';
  try { if (舞台.mixer) 舞台.mixer.timeScale = 倍速; } catch (e) {}
  const r = 舞台.playClip(片段);
  if (r && r.ok === false) toast('这个片段暂时没有 3D 动作');
  if (文本 !== undefined) 字幕(文本);
  console.log('[播放]', 片段.name, '时长', 播放时长.toFixed(2) + 's');
  requestAnimationFrame(进度);
}

function 进度() {
  if (!播放中) return;
  const 过 = ((performance.now() - 播放起点) / 1000) * 倍速;
  const p = Math.min(1, 过 / 播放时长);
  const fill = $('#pfill'); if (fill) fill.style.width = (p * 100).toFixed(1) + '%';
  const pt = $('#ptime'); if (pt) pt.textContent = Math.min(过, 播放时长).toFixed(1) + ' / ' + 播放时长.toFixed(1);
  if (p >= 1) { 播放中 = false; $('#playBtn').textContent = '▶'; return; }
  requestAnimationFrame(进度);
}

/* ---------- 主流程 ---------- */
async function 处理(text) {
  const 净 = String(text || '').trim();
  if (!净) return;
  const 我的 = ++处理序号;
  const 词条 = 文本转词条(净);
  if (!词条.length) { toast('没有可播的手语：' + 净); return; }
  if (我的 !== 处理序号) return;
  const 片段 = await 拼序列(词条);
  if (我的 !== 处理序号 || !片段) return;
  字幕(净);
  播放(片段, 净);
}

/* ---------- 自选词（真实词库） ---------- */
function 填自选词() {
  const sel = $('#自选词');
  if (!sel || !词库) return;
  sel.innerHTML = '<option value="">自选词（选一个直接播）</option>';
  const 词们 = [...词库.byWord.keys()].filter((w) => {
    const e = 词库.byWord.get(w)[0];
    return e && e.has3d !== false && e.id;
  }).sort((a, b) => a.localeCompare(b, 'zh'));
  for (const w of 词们.slice(0, 300)) {
    const o = document.createElement('option');
    o.value = w; o.textContent = w;
    sel.appendChild(o);
  }
  sel.onchange = () => { if (sel.value) 处理(sel.value); };
  console.log('[自选词]', 词们.length);
}

/* ---------- 交互 ---------- */
$('#typed')?.addEventListener('keydown', (e) => {
  if (e.key !== 'Enter') return;
  e.preventDefault();
  const v = e.target.value.trim();
  if (v) { e.target.value = ''; 处理(v); }
});

$('#playBtn').onclick = () => {
  if (!上次片段) return;
  if (播放中) {
    播放中 = false;
    $('#playBtn').textContent = '▶';
    try { if (舞台?.mixer) 舞台.mixer.timeScale = 0; } catch (e) {}
    return;
  }
  播放(上次片段);
};
$('#replayBtn').onclick = () => { if (上次片段) 播放(上次片段); };
$('#speedBtn').onclick = () => {
  倍速 = 倍速 === 1 ? 1.5 : 倍速 === 1.5 ? 0.5 : 1;
  $('#speedBtn').textContent = 倍速 + '×';
  try { if (舞台?.mixer) 舞台.mixer.timeScale = 倍速; } catch (e) {}
};
$('#arrange')?.addEventListener('click', () => { try { 舞台?.followHand?.('L'); toast('镜头对准左手'); } catch (e) {} });
$('#follow')?.addEventListener('change', (e) => {
  try {
    if (e.target.checked) 舞台?.followHand?.('L');
    else 舞台?.cancelFollowHand?.();
  } catch (err) {}
});
$('#talk')?.addEventListener('click', () => {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) return toast('这个浏览器不支持语音识别，请用输入框');
  const rec = new SR();
  rec.lang = 'zh-CN';
  rec.onresult = (e) => { const t = e.results[0][0].transcript; if (t) 处理(t); };
  rec.onerror = () => toast('没听清，试试打字');
  rec.start();
  toast('正在听…');
});
$('#report')?.addEventListener('click', () => {
  const 缺 = (window.__上次分词 && window.__上次分词.词条) || [];
  toast(缺.length ? '已记录：' + 缺.join('、') : '暂无可记录的词');
});
$('#testClip')?.addEventListener('click', () => { 处理('好'); });
const 上 = $('#toTop');
addEventListener('scroll', () => 上?.classList.toggle('on', scrollY > innerHeight * 0.6), { passive: true });
上?.addEventListener('click', () => scrollTo({ top: 0, behavior: 'smooth' }));

/* ---------- 启动 ---------- */
(async () => {
  try { await 加载数据(); 填自选词(); }
  catch (e) { console.error('[启动] 数据失败', e); toast('词库加载失败'); }

  try {
    await 启动舞台();
    适配一屏();
    setTimeout(适配一屏, 600);
    const arr = 词库?.byWord.get('好');
    if (arr && arr[0]) {
      const 片段 = await 拼序列([条目(arr[0], '好')]).catch(() => null);
      if (片段) 播放(片段, '好');
    }
  } catch (e) {
    console.error('[启动] 舞台失败', e);
    window.__err = '舞台: ' + ((e && e.message) || e);
    $('#skeleton')?.classList.add('off');
  }
})();

window.__处理 = 处理;
window.__词条 = 文本转词条;
