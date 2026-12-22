/* 惊蛰 · 手语翻译页（皮：我们的界面；骨：队友的模块）
   骨 = 网页/js/三维舞台.js（Stage + 初始姿势）
        网页/js/词库分词.js（buildWordLib / segmentText / segmentLabel）
        网页/js/匹配句子.js（scoreOf 整句打分）
        网页/js/单字绑定.js（单字缺词 → 近义整词）
        句库/词库/手语词库.json + 句库/手语动作/clips/*.json */
import { Stage, 初始姿势 } from '../js/三维舞台.js?v=31';
import { CONFIG } from '../js/配置.js';
import { buildWordLib, segmentText, segmentLabel, mergeSupplement } from '../js/词库分词.js';
import { 采集基准, 限幅片段, 隐藏网格 } from './骨架适配.js';
import { 采集形态, 启动眨眼 } from './表情.js';
import { 启动风场 } from './头发风场.js';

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
const 补充词地址 = '../../句库/词库/补充词.json';
const 句子表地址 = '../../句库/句子表.json';
const 片段目录 = '../../句库/手语动作/clips/';
const 片段缓存 = new Map();

let 舞台 = null;
let 词库 = null;          // buildWordLib 的结果（队友）
let 词库列表 = [];
let 句子们 = [];
let 上次片段 = null;
let 播放时长 = 0;
let 播放中 = false;
let 倍速 = 1;
let 处理序号 = 0;
let 上次序列 = null;      // 上一句：{ 列表: [{ token, entry, clip, duration }] }
let 当前序列 = null;      // 正在播放的整句（含整体进度状态）
let 播放状态 = 'idle';    // idle | playing | paused

const 编号 = (id) => String(id || '').replace(/[^0-9].*$/, '').padStart(8, '0');

async function 加载数据() {
  const [文档, 补充] = await Promise.all([
    fetch(句库词表地址, { cache: 'no-store' }).then((r) => r.json()),
    fetch(补充词地址, { cache: 'no-store' }).then((r) => (r.ok ? r.json() : null)).catch(() => null),
  ]);
  // 补充词（用户自录/新增动捕词，如「惊蛰」）合并进主词库，与旧版词库页/主程序一致
  const 合并 = mergeSupplement(文档, 补充);
  词库列表 = Array.isArray(合并) ? 合并 : (合并.words || []);
  词库 = buildWordLib(合并);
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


function 文本转词条(text) {
  // 完全照队友 词库手语.js 的 translate()：直接分词，不做整句替换
  const seg = segmentText(text, 词库);
  const 标签 = segmentLabel(seg);
  const 播放列表 = seg.tokens.filter((t) => t.kind === 'word' && t.entry);
  window.__上次分词 = {
    输入: text,
    分词: 标签,
    词条: 播放列表.map((t) => t.word),
    未命中: seg.tokens.filter((t) => t.kind === 'miss').map((t) => t.text),
    coverage: seg.coverage,
  };
  console.log('[分词]', 标签, '· 可播', 播放列表.length);
  return 播放列表.map((t) => ({ entry: t.entry, token: t }));
}

async function 取片段(id) {
  if (片段缓存.has(id)) return 片段缓存.get(id);
  const p = fetch(片段目录 + 'sign_language_word_' + id + '.json', { cache: 'no-store' })
    .then((r) => { if (!r.ok) throw new Error('clip ' + r.status); return r.json(); })
    .catch((e) => { 片段缓存.delete(id); throw e; });
  片段缓存.set(id, p);
  return p;
}

const 关闭限幅 = new URLSearchParams(location.search).has('nolimit');

function 播一段(clip) {
  if (!clip || !舞台) return { ok: false, duration: 1 };
  const 适配后 = 关闭限幅 ? clip : 限幅片段(clip, 舞台, 1);
  const res = 舞台.playClip(适配后) || {};
  return { ok: res.ok !== false, duration: res.duration || clip.duration || 1, res };
}

/** 片段真实播放时长：与 三维舞台.js Stage.playClip 裁掉首尾 6 帧垫帧后的时长一致 */
function 片段实际时长(clip) {
  const t = clip?.tracks?.[0];
  const times = t?.times;
  if (times?.length) {
    const PAD_FRAMES = 6;
    const dt = times[1] - times[0];
    const stride = t.type === 'quaternion' ? 4 : t.type === 'vector' ? 3 : 1;
    const v = t.values;
    const same = (i, j) => {
      for (let k = 0; k < stride; k++) if (Math.abs(v[i * stride + k] - v[j * stride + k]) > 1e-4) return false;
      return true;
    };
    const last = times.length - 1;
    if (times.length > PAD_FRAMES * 2 + 2 && dt > 0 && same(0, PAD_FRAMES - 1) && same(last, last - PAD_FRAMES + 1)) {
      return Math.max(0.1, times[last - PAD_FRAMES] - times[PAD_FRAMES]);
    }
    return Math.max(0.1, times[last]);
  }
  return Math.max(0.1, clip?.duration || 2);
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
  采集形态(台);
  启动眨眼();
  console.log('[风]', 启动风场(台) ? '头发摆动已开启' : '未找到头发骨骼');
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
  // 桌面 16:9 电影画幅；手机竖屏用更高画幅，让人物占满屏宽
  const 宽高比 = innerWidth <= 640 ? 0.86 : 1.9;
  let 宽 = 可用宽;
  let 高 = 宽 / 宽高比;
  if (高 > 可用高) { 高 = 可用高; 宽 = 高 * 宽高比; }
  台.style.width = Math.round(宽) + 'px';
  台.style.height = Math.round(高) + 'px';
  台.style.marginInline = 'auto';
}
addEventListener('resize', 适配一屏, { passive: true });

/* ---------- 播放：整句连续播放，进度条按整句总时长推进 ---------- */
function 字幕(text) { const el = $('#subtitle'); if (el) el.textContent = text; }

function 更新进度(已播, 总长) {
  const p = 总长 > 0 ? Math.min(1, Math.max(0, 已播 / 总长)) : 0;
  const fill = $('#pfill');
  if (fill) fill.style.width = (p * 100).toFixed(1) + '%';
  const pt = $('#ptime');
  if (pt) pt.textContent = Math.min(已播, 总长).toFixed(1) + ' / ' + Math.max(0, 总长).toFixed(1);
}

function 重置进度() {
  const fill = $('#pfill'); if (fill) fill.style.width = '0%';
  const pt = $('#ptime'); if (pt) pt.textContent = '0.0 / 0.0';
}

function 停掉当前序列() {
  播放状态 = 'idle';
  播放中 = false;
  当前序列 = null;
  const btn = $('#playBtn'); if (btn) btn.textContent = '▶';
}

function 播当前片段(序列) {
  const 项 = 序列?.列表?.[序列.序号];
  if (!项 || !舞台) return;
  上次片段 = 项.clip;
  播放时长 = 项.duration;
  序列.片段已播 = 0;
  序列.片段时长 = 项.duration;
  const r = 播一段(项.clip);
  if (r && r.ok === false) toast('这个片段暂时没有 3D 动作');
  console.log('[播放]', (序列.序号 + 1) + '/' + 序列.列表.length, 项.entry.word, 项.clip.name, '时长', 项.duration.toFixed(2));
}

function 开始序列(序列号, 列表) {
  const 总时长 = 列表.reduce((sum, x) => sum + x.duration, 0);
  当前序列 = { 序列号, 列表, 总时长, 序号: 0, 前置: 0, 片段已播: 0, 片段时长: 列表[0].duration, 末帧: 0 };
  播放状态 = 'playing';
  播放中 = true;
  const btn = $('#playBtn'); if (btn) btn.textContent = '❚❚';
  try { if (舞台?.mixer) 舞台.mixer.timeScale = 倍速; } catch (e) {}
  更新进度(0, 总时长);
  播当前片段(当前序列);
  requestAnimationFrame(进度);
}

function 进度(帧时间) {
  const 序列 = 当前序列;
  if (!序列 || 序列.序列号 !== 处理序号 || 播放状态 !== 'playing') return;
  const 现在 = typeof 帧时间 === 'number' ? 帧时间 : performance.now();
  if (!序列.末帧) 序列.末帧 = 现在;
  const dt = Math.min(0.1, Math.max(0, (现在 - 序列.末帧) / 1000));
  序列.末帧 = 现在;
  序列.片段已播 += dt * 倍速;
  const 总过 = Math.min(序列.总时长, 序列.前置 + Math.min(序列.片段已播, 序列.片段时长));
  更新进度(总过, 序列.总时长);
  if (序列.片段已播 >= 序列.片段时长 + 0.08) {
    const 下一 = 序列.序号 + 1;
    if (下一 >= 序列.列表.length) {
      完成序列();
      return;
    }
    序列.前置 += 序列.片段时长;
    序列.序号 = 下一;
    播当前片段(序列);
  }
  requestAnimationFrame(进度);
}

function 完成序列() {
  const 序列 = 当前序列;
  播放状态 = 'idle';
  播放中 = false;
  const btn = $('#playBtn'); if (btn) btn.textContent = '▶';
  if (序列) 更新进度(序列.总时长, 序列.总时长);
  try { if (舞台?.mixer) 舞台.mixer.timeScale = 倍速; } catch (e) {}
}

function 暂停序列() {
  if (播放状态 !== 'playing') return;
  播放状态 = 'paused';
  播放中 = false;
  const btn = $('#playBtn'); if (btn) btn.textContent = '▶';
  try { if (舞台?.mixer) 舞台.mixer.timeScale = 0; } catch (e) {}
}

function 继续序列() {
  if (播放状态 !== 'paused' || !当前序列) return;
  播放状态 = 'playing';
  播放中 = true;
  当前序列.末帧 = 0;
  const btn = $('#playBtn'); if (btn) btn.textContent = '❚❚';
  try { if (舞台?.mixer) 舞台.mixer.timeScale = 倍速; } catch (e) {}
  requestAnimationFrame(进度);
}

function 重播上次序列() {
  if (!上次序列?.列表?.length) return;
  const 我的 = ++处理序号;
  停掉当前序列();
  重置进度();
  开始序列(我的, 上次序列.列表);
}

/* ---------- 主流程 ---------- */
async function 处理(text) {
  const 净 = String(text || '').trim();
  if (!净) return;
  const 我的 = ++处理序号;
  停掉当前序列();
  重置进度();
  const 播放列表 = 文本转词条(净);
  window.__播放列表 = 播放列表.map((x) => x.token.word);
  if (!播放列表.length) { toast('没有可播的手语：' + 净); return; }

  // 并行取齐整句片段，得到每段真实时长与整句总时长
  const 片段们 = await Promise.all(播放列表.map(async ({ entry, token }) => {
    const clipUrl = encodeURI(片段目录 + String(entry.video).replace(/\.mp4$/i, '') + '.json');
    try {
      const clip = await fetch(clipUrl, { cache: 'no-store' }).then((r) => (r.ok ? r.json() : null));
      if (!clip) { console.warn('[播放] 无片段', entry.word, clipUrl); return null; }
      return { token, entry, clip, duration: 片段实际时长(clip) };
    } catch (e) {
      console.warn('[播放] 取片段失败', clipUrl, e?.message || e);
      return null;
    }
  }));
  if (我的 !== 处理序号) return;
  const 列表 = 片段们.filter(Boolean);
  if (!列表.length) { toast('没有可播的手语：' + 净); 重置进度(); return; }
  上次序列 = { 列表 };
  开始序列(我的, 列表);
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
function 提交文字() {
  const el = $('#typed');
  if (!el) return;
  const v = el.value.trim();
  if (!v) return;
  el.value = '';
  el.blur();
  处理(v);
}
$('#textConfirm')?.addEventListener('click', 提交文字);
$('#typed')?.addEventListener('keydown', (e) => {
  if (e.key !== 'Enter' || e.isComposing || e.keyCode === 229) return;
  e.preventDefault();
  提交文字();
});

$('#playBtn').onclick = () => {
  if (播放状态 === 'playing') { 暂停序列(); return; }
  if (播放状态 === 'paused') { 继续序列(); return; }
  重播上次序列();
};
$('#replayBtn').onclick = () => { 重播上次序列(); };
$('#speedBtn').onclick = () => {
  倍速 = 倍速 === 1 ? 1.5 : 倍速 === 1.5 ? 0.5 : 1;
  $('#speedBtn').textContent = 倍速 + '×';
  if (播放状态 === 'playing') {
    try { if (舞台?.mixer) 舞台.mixer.timeScale = 倍速; } catch (e) {}
  }
};
$('#arrange')?.addEventListener('click', () => { try { 舞台?.followHand?.('L'); toast('镜头对准左手'); } catch (e) {} });
$('#follow')?.addEventListener('change', (e) => {
  try {
    if (e.target.checked) 舞台?.followHand?.('L');
    else 舞台?.cancelFollowHand?.();
  } catch (err) {}
});
let 识别中 = false;
$('#talk')?.addEventListener('click', () => {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) return toast('这个浏览器不支持语音识别，请用输入框');
  if (识别中) return;
  const rec = new SR();
  rec.lang = 'zh-CN';
  rec.continuous = false;
  rec.interimResults = true;
  rec.maxAlternatives = 1;
  const 输入框 = $('#typed');
  const 按钮 = $('#talk');
  let 最终 = '';
  let 临时 = '';
  let 已播 = '';
  let 结束 = false;

  识别中 = true;
  按钮.textContent = '正在听…';
  rec.onresult = (e) => {
    最终 = ''; 临时 = '';
    for (let i = 0; i < e.results.length; i++) {
      const r = e.results[i];
      if (r.isFinal) 最终 += r[0].transcript;
      else 临时 += r[0].transcript;
    }
    const 显示 = (最终 + 临时).trim();
    if (显示 && 输入框) 输入框.value = 显示;
  };
  rec.onerror = (ev) => {
    if (ev.error === 'no-speech') toast('没听清，再试一次');
    else if (ev.error === 'not-allowed') toast('没有麦克风权限，请允许后重试');
    else toast('没听清，试试打字');
  };
  rec.onend = () => {
    结束 = true;
    识别中 = false;
    按钮.textContent = '按住说话';
    const 文本 = (最终 || 临时).trim();
    if (!文本) return;
    if (输入框) 输入框.value = 文本;
    if (文本 !== 已播) { 已播 = 文本; 处理(文本); }
  };
  const 收尾 = () => { try { rec.stop(); } catch (e) {} };
  try {
    rec.start();
    toast('正在听…');
  } catch (e) {
    识别中 = false;
    按钮.textContent = '按住说话';
    toast('语音识别启动失败，请用输入框');
  }
  // 避免浏览器不自动结束时一直停在“正在听…”
  setTimeout(() => { if (!结束) 收尾(); }, 8000);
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
    处理('好');
  } catch (e) {
    console.error('[启动] 舞台失败', e);
    window.__err = '舞台: ' + ((e && e.message) || e);
    $('#skeleton')?.classList.add('off');
  }
})();

window.__处理 = 处理;
window.__词条 = 文本转词条;
window.__播放状态 = () => ({ 状态: 播放状态, 总时长: 当前序列?.总时长 || 0, 已播: 当前序列 ? 当前序列.前置 + Math.min(当前序列.片段已播, 当前序列.片段时长) : 0, 序号: 当前序列?.序号 ?? -1, 共: 当前序列?.列表?.length || 0 });
