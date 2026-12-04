// 词库手语：手心手语词表 → 分词 → 逐词播放手语视频
// 数据：句库/词库/手语词库.json（从 手语应用 APK 提取）
// 剪辑点：句库/词库/视频剪辑点.json（去掉每条视频首尾静息帧）

import { Stage, 初始姿势 } from './三维舞台.js?v=6';
import { buildWordLib, segmentText, uniqueByVideo, mergeSupplement } from './词库分词.js?v=12';

const $ = (s) => document.querySelector(s);
const DATA_URL = '../句库/词库/手语词库.json';
const TRIM_URL = '../句库/词库/视频剪辑点.json';
const SUPP_URL = '../句库/词库/补充词.json';

const state = {
  data: null,
  trim: {},
  lib: null,
  byWord: new Map(),
  maxLen: 1,
  filterCat: '',
  query: '',
  playlist: [],
  index: -1,
  loop: false,
  speed: 1,
  remoteTried: false,
  advancing: false,
  current: null,
  selected: null,
  tokenEls: [],
  mode: 'video',
  stage: null,
  stageReady: false,
  stageLoading: null,
  handStage: null,
  handFollow: null,
  timer: null,
  playing3D: false,
  seqToken: 0,
};

const player = $('#player');

const esc = (s) => String(s).replace(/[&<>"']/g, (c) =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

function fold(s) {
  return String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
}

/* ---------------- 启动 ---------------- */

async function init() {
  try {
    const [data, trim, supp] = await Promise.all([
      fetch(DATA_URL, { cache: 'no-store' }).then((r) => {
        if (!r.ok) throw new Error(`词库 HTTP ${r.status}`);
        return r.json();
      }),
      fetch(TRIM_URL, { cache: 'no-store' }).then((r) => (r.ok ? r.json() : {})).catch(() => ({})),
      fetch(SUPP_URL, { cache: 'no-store' }).then((r) => (r.ok ? r.json() : null)).catch(() => null),
    ]);
    state.data = mergeSupplement(data, supp);
    state.trim = trim || {};
    window.__word3d = state;
    prepare();
    renderStats();
    renderCategories();
    renderWords();
    renderExamples();
    bind();
    $('#text').value = '你好，很高兴认识你';
    translate(false);
  } catch (err) {
    console.error(err);
    $('#stat').textContent = '词库加载失败';
    $('#tokens').innerHTML = '<span class="empty">无法读取 句库/词库/手语词库.json。请用本地服务器打开本页（不能双击 HTML）。</span>';
  }
}

function prepare() {
  state.lib = buildWordLib(state.data);
  state.byWord = state.lib.byWord;
  state.maxLen = state.lib.maxLen;
}

function renderStats() {
  const s = state.data.stats;
  $('#stat').textContent = `${s.entries} 词条 · ${s.availableVideos ?? s.uniqueVideos} 视频 · ${s.clips3d ?? 0} 个 3D · ${s.categories} 类`;
  $('#about-n').textContent = `${s.entries} 条词条、${s.uniqueVideos} 条视频、${s.clips3d ?? 0} 个 3D 动作、${s.categories} 个分类`;
}

/* ---------------- 左栏：分类 / 搜索 / 词表 ---------------- */

function renderCategories() {
  const box = $('#cats');
  const all = document.createElement('button');
  all.type = 'button';
  all.className = 'cat active';
  all.dataset.cat = '';
  all.innerHTML = `全部 <b>${state.data.stats.entries}</b>`;
  box.appendChild(all);
  for (const c of state.data.categories) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'cat';
    b.dataset.cat = c.key;
    b.innerHTML = `${esc(c.name)} <b>${c.count}</b>${c.referencedInApp ? '' : ' ·档'}`;
    b.title = c.referencedInApp ? `${c.name}（原 App 加载）` : `${c.name}（APK 内附带但原 App 未加载）`;
    box.appendChild(b);
  }
  box.addEventListener('click', (e) => {
    const b = e.target.closest('.cat');
    if (!b) return;
    state.filterCat = b.dataset.cat;
    box.querySelectorAll('.cat').forEach((x) => x.classList.toggle('active', x === b));
    renderWords();
  });
}

function filteredWords() {
  const q = fold(state.query);
  const base = state.data.words.filter((w) => {
    if (state.filterCat && !w.categories.includes(state.filterCat)) return false;
    if (!q) return true;
    return fold(w.word).includes(q) || fold(w.raw).includes(q) || w.pinyin.includes(q);
  });
  if (!q) return base;
  const rank = (w) => {
    const ww = fold(w.word);
    if (ww === q) return 0;
    if (ww.startsWith(q)) return 1;
    if (w.pinyin === q) return 2;
    if (w.pinyin.startsWith(q)) return 3;
    if (ww.includes(q)) return 4;
    return 5;
  };
  return base
    .map((w, i) => ({ w, i, r: rank(w) }))
    .sort((a, b) => a.r - b.r || a.i - b.i)
    .map((x) => x.w);
}

function renderWords() {
  const list = $('#words');
  const items = filteredWords();
  $('#list-count').textContent = `${items.length} 个词条`;
  list.innerHTML = '';
  const frag = document.createDocumentFragment();
  for (const w of items) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'word-item';
    b.dataset.video = w.video;
    const variant = w.variant ? `<span class="v">${'①②③④⑤⑥⑦⑧⑨⑩'[w.variant - 1] || w.variant}</span>` : '';
    const catNames = w.categories.map((c) => (state.data.categories.find((x) => x.key === c) || {}).name || c);
    const missing = w.available === false ? ' · 原视频不可用' : '';
    if (missing) {
      b.classList.add('unavailable');
      b.title = '原视频源返回 403，词条与拼音仍保留';
    }
    const badge3d = w.has3d ? '<span class="b3">3D</span>' : '';
    b.innerHTML = `<span class="w">${esc(w.word)}${variant}${badge3d}<span class="p">${esc(w.pinyin)}</span></span>
      <span class="sub"><span class="cats-mini">${esc(catNames.join(' / '))}${missing}</span></span>`;
    b.addEventListener('click', () => {
      const entries = state.byWord.get(w.word) || [w];
      selectWord(entries, entries.findIndex((x) => x.video === w.video));
      setPlaylist([{ entry: w, token: null }]);
      playIndex(0);
    });
    frag.appendChild(b);
  }
  if (!items.length) {
    const p = document.createElement('p');
    p.className = 'dim';
    p.style.padding = '10px';
    p.textContent = '没有匹配的词。';
    frag.appendChild(p);
  }
  list.appendChild(frag);
}

/* ---------------- 右栏：词条详情 ---------------- */

function selectWord(entries, active = 0) {
  const uniq = uniqueByVideo(entries);
  const e = uniq[Math.max(0, Math.min(active, uniq.length - 1))];
  state.selected = { entries: uniq, active: uniq.indexOf(e) };
  const catNames = e.categories.map((c) => (state.data.categories.find((x) => x.key === c) || {}).name || c);
  const variants = uniq.length > 1
    ? `<div class="variants">${uniq.map((x, i) =>
      `<button type="button" data-i="${i}" class="${i === state.selected.active ? 'active' : ''}">${'①②③④⑤⑥⑦⑧⑨⑩'[x.variant - 1] || x.variant || i + 1} 版本</button>`).join('')}</div>`
    : '';
  $('#detail').innerHTML = `
    <div class="big">${esc(e.raw)}</div>
    <div class="py">${esc(e.pinyinRaw || e.pinyin)}</div>
    <dl class="kv">
      <dt>规范词</dt><dd>${esc(e.word)}</dd>
      <dt>分类</dt><dd>${esc(catNames.join(' / ') || '—')}</dd>
      <dt>状态</dt><dd>${e.available === false ? '<span style="color:#ffb020">原视频 403，仅保留词条</span>' : (e.has3d ? '可播放 · 3D 动作已生成' : '可播放 · 3D 动作待生成')}</dd>
      <dt>词条 id</dt><dd>${esc(e.id)}</dd>
      <dt>视频</dt><dd>${esc(e.video)}</dd>
      <dt>本地</dt><dd>${esc(e.clip)}</dd>
      <dt>远程</dt><dd><a href="${esc(e.url)}" target="_blank" rel="noopener">vivo CDN</a></dd>
    </dl>
    ${variants}
    <p class="dim">点版本可切换同一词的多种打法；虚线标签表示该词有多条视频。</p>`;
  $('#detail').querySelectorAll('.variants button').forEach((b) => {
    b.addEventListener('click', () => {
      const i = Number(b.dataset.i);
      selectWord(uniq, i);
      setPlaylist([{ entry: uniq[i], token: null }]);
      playIndex(0);
    });
  });
}

/* ---------------- 分词 ---------------- */

function renderTokens(tokens) {
  const box = $('#tokens');
  state.tokenEls = [];
  box.innerHTML = '';
  if (!tokens.length) {
    box.innerHTML = '<span class="empty">没有可显示的汉字。</span>';
    return;
  }
  tokens.forEach((t) => {
    const el = document.createElement(t.kind === 'word' ? 'button' : 'span');
    if (t.kind === 'word') el.type = 'button';
    el.className = 'token ' + t.kind + (t.kind === 'word' && t.entry.variant ? ' v1' : '') + (t.alias ? (' alias ' + (t.aliasKind === 'auto' ? 'auto' : 'bind')) : '');
    if (t.kind === 'word') {
      const badge = t.alias ? `<span class="badge">${t.aliasKind === 'auto' ? '替' : '绑'}</span>` : (t.entries.length > 1 ? '<span class="badge">多版</span>' : '');
      el.innerHTML = `<span class="tw">${esc(t.text)}</span><span class="tp">${esc(t.entry.pinyin)}</span>${badge}`;
      el.title = t.alias ? `${t.text} → ${t.word}（${t.aliasKind === 'auto' ? '自动替代' : '手动绑定'}）` : `${t.word} · ${t.entry.pinyinRaw || ''} · 点这个位置开始播`;
      el.addEventListener('click', () => {
        const idx = state.playlist.findIndex((x) => x.token === t);
        if (idx >= 0) playIndex(idx);
        else {
          setPlaylist([{ entry: t.entry, token: t }]);
          playIndex(0);
        }
      });
      t.el = el;
      state.tokenEls.push(el);
    } else {
      el.innerHTML = `<span class="tw">${esc(t.text)}</span><span class="tp">${t.kind === 'func' ? '虚词·跳过' : '缺词'}</span>`;
      el.title = t.kind === 'func' ? '虚词通常不单独打手语' : '词库里没有这个词';
    }
    box.appendChild(el);
  });
}

function updateCoverage(tokens) {
  const wordChars = tokens.filter((t) => t.kind === 'word').reduce((n, t) => n + (t.matchLen || t.word.length), 0);
  const missChars = tokens.filter((t) => t.kind === 'miss').length;
  const total = wordChars + missChars;
  const acts = tokens.filter((t) => t.kind === 'word').length;
  const pct = total ? Math.round((wordChars / total) * 100) : 0;
  $('#coverage').textContent = `${acts} 个动作 · 覆盖率 ${pct}%${missChars ? ` · 缺 ${missChars} 字` : ''}`;
}

/* ---------------- 播放 ---------------- */

function srcOf(e) { return encodeURI('../' + e.clip); }

function trimOf(e) {
  const t = state.trim[e.video];
  if (!t) return { start: 0, end: 0, duration: 0 };
  return t;
}

function setPlaylist(items) {
  state.playlist = items.filter((x) => x && x.entry);
  state.index = -1;
}

function playIndex(i) {
  if (!state.playlist.length) return;
  if (i < 0) i = 0;
  if (i >= state.playlist.length) i = state.playlist.length - 1;
  state.index = i;
  const item = state.playlist[i];
  state.current = item.entry;
  state.remoteTried = false;
  state.advancing = false;
  selectWord(item.entry.entries || state.byWord.get(item.entry.word) || [item.entry],
    (state.byWord.get(item.entry.word) || [item.entry]).findIndex((x) => x.video === item.entry.video));
  highlightToken(item.token);
  updateProgress();
  if (state.mode === '3d') {
    play3DItem(item);
    return;
  }
  if (item.entry.available === false) {
    showUnavailable(item.entry);
    return;
  }
  loadAndPlay(item.entry);
  preloadNext();
}

/* ---------------- 3D 冰之女皇：重定向动作 ---------------- */

function startHandFollow() {
  if (state.handFollow) cancelAnimationFrame(state.handFollow);
  const hs = state.handStage;
  if (!hs) return;
  const T = hs.THREE;
  const p = new T.Vector3();
  const tick = () => {
    state.handFollow = requestAnimationFrame(tick);
    if (!state.handStage || state.mode !== '3d' || $('#hand3d').hidden) return;
    const h = hs.model?.getObjectByName('Bip001_R_Hand');
    const f = hs.model?.getObjectByName('Bip001_R_Finger21');
    if (!h) return;
    h.getWorldPosition(p);
    if (f) {
      const q = new T.Vector3();
      f.getWorldPosition(q);
      p.add(q).multiplyScalar(0.5);
    }
    hs.camera.position.set(p.x + 0.12, p.y + 0.07, p.z + 0.52);
    hs.camera.lookAt(p);
    if (hs.controls) hs.controls.target.copy(p);
  };
  tick();
}

async function ensure3D() {
  if (state.stageReady) return true;
  if (state.stageLoading) return state.stageLoading;
  state.stageLoading = (async () => {
    try {
      const stage = new Stage($('#stage3d'), 'avatar');
      await stage.init();
      await stage.loadModel(encodeURI('../素材/数字人/冰之女皇/Model/Anastasya_Model.fbx'));
      let 存 = 初始姿势.读();
      if (!存) {
        try {
          const r = await fetch('../句库/基础姿势.json', { cache: 'no-store' });
          if (r.ok) { 存 = await r.json(); 初始姿势.写(存); }
        } catch { /* 没有基础姿势就用模型自带 */ }
      }
      if (存) 初始姿势.应用(stage);
      // 手语取景：胸口以上，保证手部看得清
      const T = stage.THREE;
      const box = new T.Box3().setFromObject(stage.model);
      const c = box.getCenter(new T.Vector3());
      const sz = box.getSize(new T.Vector3());
      const ty = c.y + sz.y * 0.18;
      stage.camera.fov = 28;
      stage.camera.updateProjectionMatrix();
      stage.camera.position.set(c.x, ty + 0.08, c.z + sz.y * 0.95);
      stage.camera.lookAt(c.x, ty, c.z);
      if (stage.controls) {
        stage.controls.target.set(c.x, ty, c.z);
        stage.controls.update();
      }
      state.stage = stage;
      state.stageReady = true;
      $('#stage3d .pane-hint').hidden = true;
      window.dispatchEvent(new Event('resize'));
      // 词库页只保留半身数字人；手部小窗会露出 Body 图集里的衣服花纹，暂不启用
      $('#hand3d').hidden = true;
      return true;
    } catch (err) {
      console.error('[3d] 模型加载失败', err);
      const hint = $('#stage3d .pane-hint');
      hint.hidden = false;
      hint.textContent = '3D 模型加载失败：' + (err && (err.message || err.reason) || err);
      return false;
    } finally {
      state.stageLoading = null;
    }
  })();
  return state.stageLoading;
}

async function play3DItem(item) {
  if (!item) return;
  const entry = item.entry;
  if (entry.has3d === false) {
    state.playing3D = false;
    setPlayButton(false);
    $('#player-tag').hidden = false;
    $('#player-tag').textContent = `${entry.raw} · 3D 动作暂缺`;
    $('#player-sub').innerHTML = `${esc(entry.word)}<small>这个词还没有生成 3D 动作</small>`;
    if (state.playlist.length > 1) {
      setTimeout(() => { if (state.mode === '3d' && !state.playing3D) advance3D(1); }, 700);
    }
    return;
  }
  const token = ++state.seqToken;
  const ok = await ensure3D();
  if (token !== state.seqToken) return;
  if (!ok) {
    setMode('video', { silent: true });
    playIndex(state.index);
    return;
  }
  clearTimeout(state.timer);
  state.timer = null;
  state.playing3D = true;
  setPlayButton(true);
  $('#player-hint').hidden = true;
  $('#player-tag').hidden = false;
  $('#player-tag').textContent = `${entry.raw} · 3D 冰之女皇`;
  $('#player-sub').innerHTML = `${esc(entry.word)}<small>${esc(entry.pinyinRaw || entry.pinyin)} · 重定向动作</small>`;
  updateProgress();

  let clip = null;
  let clipErr = null;
  const clipUrl = encodeURI(`../句库/手语动作/clips/${entry.video.replace(/\.mp4$/i, '')}.json`);
  for (let attempt = 0; attempt < 2 && !clip; attempt++) {
    try {
      const r = await fetch(clipUrl, { cache: 'no-store' });
      if (r.ok) clip = await r.json();
      else { clipErr = 'HTTP ' + r.status; break; }
    } catch (e) { clipErr = String(e); }
    if (!clip && attempt === 0) await new Promise((r) => setTimeout(r, 200));
  }
  if (token !== state.seqToken) return;
  state.last3D = { stageReady: state.stageReady, clip: !!clip, clipUrl, clipErr };
  if (!clip) {
    state.playing3D = false;
    setPlayButton(false);
    $('#player-tag').hidden = false;
    $('#player-tag').textContent = `${entry.raw} · 3D 动作暂缺`;
    $('#player-sub').innerHTML = `${esc(entry.word)}<small>该词的 3D 动作尚未生成${clipErr ? '（' + esc(clipErr) + '）' : ''}</small>`;
    if (state.playlist.length > 1) {
      setTimeout(() => { if (state.mode === '3d' && !state.playing3D) advance3D(1); }, 700);
    }
    return;
  }
  const res = state.stage.playClip(clip);
  state.last3D.res = res;
  if (!res.ok) {
    state.playing3D = false;
    setPlayButton(false);
    $('#player-tag').textContent = `${entry.raw} · 3D 骨骼不匹配`;
    if (state.playlist.length > 1) setTimeout(() => advance3D(1), 700);
    return;
  }
  if (state.stage._signAction) state.stage._signAction.timeScale = state.speed;
  if (state.handStage) {
    try {
      state.handStage.playClip(clip);
      if (state.handStage._signAction) state.handStage._signAction.timeScale = state.speed;
    } catch { /* 手特写失败不影响主画面 */ }
  }
  const ms = Math.max(300, (clip.duration || 1) * 1000 / state.speed + 100);
  state.timer = setTimeout(() => { if (state.playing3D) advance3D(1); }, ms);
}

function stop3D() {
  clearTimeout(state.timer);
  state.timer = null;
  state.playing3D = false;
  setPlayButton(false);
  try { state.stage?.clear(); } catch { /* 未加载 */ }
  try { state.handStage?.clear(); } catch { /* 未加载 */ }
}

function advance3D(dir) {
  if (!state.playlist.length) return;
  let ni = state.index + dir;
  if (ni < 0 || ni >= state.playlist.length) {
    if (state.loop) ni = (ni + state.playlist.length) % state.playlist.length;
    else { stop3D(); return; }
  }
  playIndex(ni);
}

function setMode(mode, { silent = false } = {}) {
  if (mode === state.mode) return;
  state.mode = mode;
  $('#mode-video').classList.toggle('active', mode === 'video');
  $('#mode-3d').classList.toggle('active', mode === '3d');
  const wrap = $('#player-wrap');
  if (mode === '3d') {
    player.pause();
    if (state.handStage) $('#hand3d').hidden = false;
    clearTimeout(state.timer);
    state.timer = null;
    $('#stage3d').hidden = false;
    wrap.classList.add('mode-3d');
    window.dispatchEvent(new Event('resize'));
    ensure3D();
  } else {
    stop3D();
    $('#hand3d').hidden = true;
    $('#stage3d').hidden = true;
    wrap.classList.remove('mode-3d');
    window.dispatchEvent(new Event('resize'));
  }
  if (!silent && state.playlist.length && state.index >= 0) playIndex(state.index);
}

function loadAndPlay(entry) {
  const t = trimOf(entry);
  const start = Math.max(0, t.start || 0);
  $('#player-hint').hidden = true;
  $('#player-tag').hidden = false;
  $('#player-tag').textContent = entry.raw + (entry.pinyinRaw ? '  ' + entry.pinyinRaw : '');
  $('#player-sub').innerHTML = `${esc(entry.word)}<small>${esc(entry.pinyinRaw || entry.pinyin)}</small>`;

  player.onloadedmetadata = () => {
    try {
      const maxStart = Math.max(0, (player.duration || 0) - 0.05);
      player.currentTime = Math.min(start, maxStart);
    } catch { /* 元数据异常时从头播 */ }
    player.playbackRate = state.speed;
    player.play().catch(() => setPlayButton(false));
  };
  player.src = srcOf(entry);
  player.load();
}

function showUnavailable(entry) {
  player.pause();
  player.removeAttribute('src');
  player.load();
  setPlayButton(false);
  $('#player-hint').hidden = true;
  $('#player-tag').hidden = false;
  $('#player-tag').textContent = `${entry.raw} · 原视频不可用`;
  $('#player-sub').innerHTML = `${esc(entry.word)}<small>原视频源返回 403，词条与拼音仍保留</small>`;
  if (state.playlist.length > 1) {
    setTimeout(() => { if (state.current === entry) advance(1, true); }, 900);
  }
}

function preloadNext() {
  const next = state.playlist[state.index + 1];
  if (!next) return;
  let pre = document.getElementById('preload-video');
  if (!pre) {
    pre = document.createElement('video');
    pre.id = 'preload-video';
    pre.muted = true;
    pre.preload = 'auto';
    pre.style.display = 'none';
    document.body.appendChild(pre);
  }
  pre.src = srcOf(next.entry);
}

function advance(dir, auto = false) {
  if (state.mode === '3d') { advance3D(dir); return; }
  if (!state.playlist.length) return;
  let ni = state.index + dir;
  if (ni < 0 || ni >= state.playlist.length) {
    if (state.loop) ni = (ni + state.playlist.length) % state.playlist.length;
    else {
      if (auto) {
        player.pause();
        setPlayButton(false);
      }
      return;
    }
  }
  playIndex(ni);
}

function highlightToken(token) {
  state.tokenEls.forEach((el) => el.classList.remove('cur'));
  if (token && token.el) {
    token.el.classList.add('cur');
    token.el.scrollIntoView({ block: 'nearest', inline: 'nearest', behavior: 'smooth' });
  }
}

function updateProgress() {
  const e = state.current;
  const i = state.index >= 0 ? state.index + 1 : (e ? 1 : 0);
  const n = state.playlist.length || (e ? 1 : 0);
  if (state.mode === '3d') {
    $('#progress').textContent = n ? `${i}/${n} · 3D` : '—';
    return;
  }
  const t = e ? trimOf(e) : null;
  const end = t && t.end ? t.end : (player.duration || 0);
  const cur = player.currentTime || 0;
  $('#progress').textContent = n
    ? `${i}/${n} · ${cur.toFixed(2)}s / ${end ? end.toFixed(2) : '—'}s`
    : '—';
}

function setPlayButton(playing) {
  $('#play').textContent = playing ? (state.mode === '3d' ? '停止' : '暂停') : '播放';
}

function togglePlay() {
  if (!state.playlist.length) {
    translate(true);
    return;
  }
  if (state.mode === '3d') {
    if (state.playing3D) { stop3D(); return; }
    playIndex(state.index >= 0 ? state.index : 0);
    return;
  }
  if (!player.getAttribute('src')) {
    playIndex(state.index >= 0 ? state.index : 0);
    return;
  }
  if (player.paused) {
    const e = state.current;
    const t = e ? trimOf(e) : null;
    if (t && t.end && player.currentTime >= t.end - 0.05) {
      try { player.currentTime = t.start || 0; } catch { /* ignore */ }
    }
    player.play().catch(() => {});
  } else {
    player.pause();
  }
}

/* ---------------- 翻译入口 ---------------- */

function translate(autoplay = true) {
  const text = $('#text').value.trim();
  if (!text) return;
  const seg = segmentText(text, state.lib);
  const tokens = seg.tokens;
  renderTokens(tokens);
  updateCoverage(tokens);
  state.playlist = tokens.filter((t) => t.kind === 'word' && t.entry)
    .map((t) => ({ entry: t.entry, token: t }));
  state.index = -1;
  if (!state.playlist.length) {
    player.pause();
    player.removeAttribute('src');
    player.load();
    $('#player-hint').hidden = false;
    $('#player-tag').hidden = true;
    $('#player-sub').textContent = '';
    $('#progress').textContent = '—';
    return;
  }
  if (autoplay) {
    playIndex(0);
  } else {
    highlightToken(null);
    const first = state.playlist[0].entry;
    state.current = first;
    $('#player-hint').hidden = false;
    $('#player-tag').hidden = true;
    $('#player-sub').innerHTML = `<small>${state.playlist.length} 个动作准备好，点「播放」开始</small>`;
    updateProgress();
  }
}

/* ---------------- 事件绑定 ---------------- */

function bind() {
  $('#q').addEventListener('input', (e) => {
    state.query = e.target.value;
    renderWords();
  });
  $('#clear-filter').addEventListener('click', () => {
    state.query = '';
    state.filterCat = '';
    $('#q').value = '';
    document.querySelectorAll('.cat').forEach((x) => x.classList.toggle('active', !x.dataset.cat));
    renderWords();
  });
  $('#trans-form').addEventListener('submit', (e) => {
    e.preventDefault();
    translate(true);
  });
  $('#play').addEventListener('click', togglePlay);
  $('#prev').addEventListener('click', () => advance(-1));
  $('#next').addEventListener('click', () => advance(1));
  $('#speed').addEventListener('change', (e) => {
    state.speed = Number(e.target.value) || 1;
    player.playbackRate = state.speed;
    if (state.stage?._signAction) state.stage._signAction.timeScale = state.speed;
    if (state.handStage?._signAction) state.handStage._signAction.timeScale = state.speed;
  });
  $('#mode-video').addEventListener('click', () => setMode('video'));
  $('#mode-3d').addEventListener('click', () => setMode('3d'));
  $('#loop').addEventListener('change', (e) => { state.loop = e.target.checked; });
  $('#sound').addEventListener('change', (e) => { player.muted = !e.target.checked; });

  player.addEventListener('play', () => setPlayButton(true));
  player.addEventListener('pause', () => setPlayButton(false));
  player.addEventListener('ended', () => { if (!state.advancing) advance(1, true); });
  player.addEventListener('timeupdate', () => {
    updateProgress();
    const t = state.current ? trimOf(state.current) : null;
    if (!t || !t.end || state.advancing) return;
    if (player.currentTime >= t.end - 0.03) {
      state.advancing = true;
      advance(1, true);
      setTimeout(() => { state.advancing = false; }, 120);
    }
  });
  player.addEventListener('error', () => {
    const e = state.current;
    if (!e || e.available === false) return;
    if (!state.remoteTried) {
      state.remoteTried = true;
      player.src = e.url;
      player.load();
      return;
    }
    $('#player-tag').textContent = `${e.raw} · 视频不可用`;
    setTimeout(() => advance(1, true), 500);
  });
}

function renderExamples() {
  const box = $('#examples');
  const seen = new Set();
  const list = (state.data.commonPhrases || []).filter((p) => {
    if (seen.has(p.text)) return false;
    seen.add(p.text);
    return true;
  });
  for (const p of list) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'example';
    b.textContent = p.text;
    b.title = p.source + '；点一下直接翻译';
    b.addEventListener('click', () => {
      $('#text').value = p.text;
      translate(true);
    });
    box.appendChild(b);
  }
}

init();
