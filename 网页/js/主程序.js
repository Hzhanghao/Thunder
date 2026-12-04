// 主逻辑：加载句库 -> 匹配 -> 播放（3D 动作 优先，2D 视频兜底，都没有就标「暂无手语」）

import { CONFIG } from './配置.js';
import { Matcher } from './匹配句子.js';
import { Stage, 初始姿势 } from './三维舞台.js?v=6';
import * as Speech from './语音识别.js';
import { buildWordLib, segmentText, relatedWords, mergeSupplement } from './词库分词.js?v=12';

const $ = (s) => document.querySelector(s);

const state = {
  doc: null,
  matcher: null,
  avatar: null,
  hand: null,
  avatarOk: false,
  handOk: false,
  cards: [],
  videoEl: null,
  modelList: [],
  wordLibReady: null,
  wordSeqToken: 0,
  lastSeg: null,
};

const esc = (s) => String(s).replace(/[&<>"']/g, (c) =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

/* ---------------- 启动 ---------------- */

async function boot() {
  bindInput();
  renderWordExamples();
  window.__mainState = state;
  state.wordLibReady = 加载3D词库();
  const 人模 = await loadModelList(); // 先拿模型列表（含用户上次选的）
  init3D(人模); // 不阻塞界面
  try {
    const doc = await fetch(CONFIG.dataUrl, { cache: 'no-store' }).then((r) => {
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      return r.json();
    });
    state.doc = doc;
    state.matcher = new Matcher(doc.sentences, CONFIG.matchThreshold);
    renderCards(doc.cards || []);
    renderManual(doc.sentences);
    updateStatus();
  } catch (err) {
    $('#subtitle').textContent = '句库加载失败，请确认 句库/句子表.json 是否存在（要用本地服务器打开，不能双击 html）';
    console.error(err);
  }
}

/** 读 素材/数字人/ 下的模型列表，填进顶部下拉框；返回本次要用的模型路径 */
async function loadModelList() {
  const sel = $('#avatar-select');
  const saved = localStorage.getItem('选中的人模') || '';
  let list = [];
  try {
    const r = await fetch('../api/模型列表', { cache: 'no-store' });
    if (r.ok) {
      const data = await r.json();
      list = data['模型'] || [];
    }
  } catch { /* 接口不可用时静默降级 */ }
  state.modelList = list;

  if (!sel) return saved || null;

  sel.innerHTML = '';
  if (!list.length) {
    const o = document.createElement('option');
    o.textContent = '（素材文件夹里还没模型）';
    sel.appendChild(o);
    return saved || null;
  }
  list.forEach((m) => {
    const o = document.createElement('option');
    o.value = '../' + m['路径'];
    // 中文路径要编码，否则 fetch 会失败
    o.dataset.raw = o.value;
    o.textContent = `${m['名称']}（${m['类型'].toUpperCase()} ${m['大小MB']}MB）`;
    sel.appendChild(o);
  });

  // 默认用配置里的首选（冰之女皇），而不是"最近下载的那个"，保证页面和编辑器一致
  const 配置首选 = (CONFIG.avatarUrls || [])[0];
  const 列表里有配置首选 = 配置首选 && list.some((m) => ('../' + m['路径']) === 配置首选);
  const useUrl = saved || (列表里有配置首选 ? 配置首选 : '../' + list[0]['路径']);
  sel.value = useUrl;
  if (sel.value !== useUrl) {
    // 保存的模型已经被删了，退回默认
    sel.value = 列表里有配置首选 ? 配置首选 : '../' + list[0]['路径'];
  }

  sel.addEventListener('change', () => {
    localStorage.setItem('选中的人模', sel.value);
    say('正在换人模，页面会刷新一下…');
    setTimeout(() => location.reload(), 200);
  });
  return sel.value;
}

/* ---------------- 3D ---------------- */

async function init3D(useUrl = null) {
  // 1) 数字人：优先用下拉框选的那个，其次配置里的备用列表
  const urls = [];
  if (useUrl) urls.push(useUrl);
  for (const m of state.modelList || []) urls.push('../' + m['路径']);
  for (const u of CONFIG.avatarUrls) urls.push(u);

  const avatar = new Stage($('#avatar-stage'), 'avatar');
  try {
    await avatar.init();
    let loaded = false;
    let lastErr = null;
    for (const url of [...new Set(urls)]) {
      try {
        await avatar.loadModel(encodeURI(url));
        loaded = true;
        break;
      } catch (err) {
        lastErr = err;
        console.warn(`[avatar] 加载失败 ${url}`, err?.message || err);
      }
    }
    state.avatar = loaded ? avatar : null;
    state.avatarOk = loaded;
    if (!loaded) console.warn('[avatar] 所有模型都加载失败', lastErr?.message || '');
  } catch (err) {
    console.warn('[avatar] 3D 初始化失败：', err?.message || err);
    state.avatarOk = false;
  }

  // 2) 手部特写：默认克隆数字人模型拍左手特写（骨骼名一致，动作天然同步）；
  //    只有在数字人加载失败时才退回使用 素材/手部模型/hand.glb
  const hand = new Stage($('#hand-stage'), 'hand');
  try {
    await hand.init();
    let loaded = false;
    if (state.avatarOk) {
      try {
        await hand.loadCloned(state.avatar, { autoPose: false, frameHand: true, handSide: 'R' });
        loaded = true;
      } catch (err) {
        console.warn('[hand] 克隆数字人失败：', err?.message || err);
      }
    }
    if (!loaded) {
      for (const url of CONFIG.handUrls) {
        try {
          await hand.loadModel(url);
          loaded = true;
          break;
        } catch {
          console.warn(`[hand] 没找到 ${url}`);
        }
      }
    }
    state.hand = loaded ? hand : null;
    state.handOk = loaded;
  } catch (err) {
    console.warn('[hand] 3D 初始化失败：', err?.message || err);
    state.handOk = false;
  }

  // 应用基础姿势：优先本地缓存，其次读 句库/基础姿势.json（这样换机器也能用同一套姿势）
  try {
    let 存 = 初始姿势.读();
    if (!存) {
      const r = await fetch('../句库/基础姿势.json', { cache: 'no-store' });
      if (r.ok) { 存 = await r.json(); 初始姿势.写(存); }
    }
    if (存) {
      初始姿势.应用(state.avatar);
      初始姿势.应用(state.hand);
    }
  } catch (e) {
    console.warn('应用基础姿势失败', e);
  }

  if (state.handOk && state.hand) {
    try { state.hand.followHand?.('R', { distance: 1.0, fov: 26 }); } catch { /* 老版本没有这个接口 */ }
  }

  updateStatus();
  wireDevPlay();
  window.__stage = state.avatar; // 调试用：控制台里可以直接摸到模型对象
  window.__hand = state.hand;
  // 显示异常自愈：清掉本地保存的人模/初始姿势，重新加载
  const 重置按钮 = document.getElementById('重置显示');
  if (重置按钮) {
    重置按钮.onclick = () => {
      localStorage.removeItem('选中的人模');
      localStorage.removeItem('自定义初始姿势');
      localStorage.removeItem('自定义初始姿势-v2');
      重置按钮.textContent = '重置中…';
      setTimeout(() => location.reload(), 300);
    };
  }

  window.__ready = true;
  document.title = 'READY · 手语辅助演示';
}

/** 一键播「测试动作」：用我们自己的 clip 格式驱动手指开合，证明动作链路是通的 */
function wireDevPlay() {
  const btn = $('#devplay');
  if (!state.avatarOk) {
    btn.hidden = true;
    return;
  }
  btn.hidden = false;
  btn.textContent = '试播测试动作（手指开合）';
  btn.onclick = () => {
    const n1 = state.avatar.playTestClip();
    const n2 = state.hand?.playTestClip();
    if (n1) say(`正在驱动 ${n1} 根手指骨骼（另一侧 ${n2 || 0} 根）—— 能看到指头动，说明动作数据链路是通的。`);
    else say('这个模型没有手指骨骼，打不了手语，建议换一个模型。');
  };
}

/* ---------------- 渲染 ---------------- */

function renderCards(cards) {
  const row = $('#card-row');
  row.innerHTML = '';
  cards.forEach((c) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'card';
    b.textContent = `${c.id}　${c.hint}`;
    b.addEventListener('click', () => {
      [...row.children].forEach((x) => x.classList.remove('active'));
      b.classList.add('active');
      renderChips(c.id);
    });
    row.appendChild(b);
  });
}

function renderChips(cardId) {
  let box = $('#chips');
  if (!box) {
    box = document.createElement('div');
    box.id = 'chips';
    box.className = 'chips';
    $('#card-row').after(box);
  }
  box.innerHTML = '';
  const items = state.doc.sentences.filter((s) => s.card === cardId);
  items.forEach((s) => {
    const c = document.createElement('button');
    c.type = 'button';
    c.className = 'chip';
    c.textContent = s.text;
    c.addEventListener('click', () => play(s));
    box.appendChild(c);
  });
}

function renderManual(sentences) {
  const sel = $('#manual');
  sel.innerHTML = '';
  const ph = document.createElement('option');
  ph.value = '';
  ph.textContent = '手动选句（救场用）';
  sel.appendChild(ph);
  sentences.forEach((s) => {
    const o = document.createElement('option');
    o.value = s.id;
    o.textContent = `${s.id} ${s.text}`;
    sel.appendChild(o);
  });
  sel.addEventListener('change', () => {
    const item = state.doc.sentences.find((x) => x.id === sel.value);
    if (item) play(item);
    sel.value = '';
  });
}

function renderExplain(item) {
  const box = $('#explain');
  const body = $('#explain-body');
  const nums = (item.text.match(/\d+|二十|三个|三楼|一碗|一点/g) || []);
  const parts = [];
  parts.push(`<div><span class="k">字幕：</span>${esc(item.text)}</div>`);
  if (nums.length) parts.push(`<div><span class="k">数字/量词：</span>${esc(nums.join('、'))}（数量类信息容易漏读，单独提示）</div>`);
  if (item.keywords?.length) parts.push(`<div><span class="k">关键词：</span>${esc(item.keywords.join(' / '))}</div>`);
  if (item.note) parts.push(`<div><span class="k">动作要点：</span>${esc(item.note)}</div>`);
  body.innerHTML = parts.join('');
  box.hidden = false;
}

function updateStatus() {
  const total = state.doc?.sentences?.length ?? 0;
  const withVideo = state.doc?.sentences?.filter((s) => s.has_2d).length ?? 0;
  const mark = (ok) => (ok ? '✓' : '—');
  const 三D数 = state.wordLib?.stats?.clips3d ?? 0;
  $('#status').textContent =
    `数字人 ${mark(state.avatarOk)}　手部 ${mark(state.handOk)}　素材 ${withVideo}/${total}　3D词库 ${三D数 || '加载中'}　语音识别 ${Speech.supported ? '可用' : '不可用（改用打字）'}`;
}

/** 没有整句动作文件时：读 句子动作表 → 依次载入词 → 合成一个 clip */
async function 由词序列合成(item) {
  let 表 = null;
  try {
    const r = await fetch('../句库/句子动作表.json', { cache: 'no-store' });
    if (r.ok) 表 = await r.json();
  } catch { return null; }
  // 手工保存的「句子→词组合」（词名 或 {词,起点}）
  let 词名 = (表 && (表[item.slug] || 表[item.text])) || null;
  const 块表 = await (await fetch('../api/动作块列表', { cache: 'no-store' })).json().catch(() => null);
  const 全部 = (块表 && 块表['块']) || [];
  if (!Array.isArray(词名) || !词名.length) return null;

  const 索引 = new Map(全部.map((b) => [b['名称'], b['路径']]));

  const 词数据 = [];
  for (const n of 词名) {
    const 路径 = 索引.get(n);
    if (!路径) return null;
    const r = await fetch('../' + 路径, { cache: 'no-store' });
    if (!r.ok) return null;
    词数据.push(await r.json());
  }
  if (!词数据.length) return null;

  // 用词的烘焙曲线拼一条总时间轴
  const THREE = await import('three');
  let 累计 = 0;
  const 段 = 词数据.map((w) => { const r = { data: w, start: 累计 }; 累计 += (w['时长'] || 1); return r; });
  const 总时长 = 累计;

  // 收集所有骨骼
  const 骨集合 = new Set();
  段.forEach((s) => ((s.data['烘焙'] && s.data['烘焙'].tracks) || []).forEach((tr) => 骨集合.add(tr.name.replace(/\.quaternion$/, ''))));

  const times = [];
  for (let t = 0; t <= 总时长 + 0.001; t += 1 / 30) times.push(+t.toFixed(4));

  const tracks = [];
  for (const 骨 of 骨集合) {
    const values = [];
    for (const t of times) {
      // 找当前生效的词（最后一个覆盖）
      let q = null;
      for (const s of 段) {
        const 局部 = t - s.start;
        if (局部 < 0 || 局部 > (s.data['时长'] || 1)) continue;
        const tr = ((s.data['烘焙'] || {}).tracks || []).find((x) => x.name === 骨 + '.quaternion');
        if (!tr) continue;
        let i = 0;
        while (i < tr.times.length - 1 && tr.times[i + 1] < 局部) i++;
        const t0 = tr.times[i], t1 = tr.times[Math.min(i + 1, tr.times.length - 1)];
        const p = t1 > t0 ? Math.min(1, Math.max(0, (局部 - t0) / (t1 - t0))) : 0;
        const j2 = Math.min(i + 1, tr.times.length - 1);
        const q0 = new THREE.Quaternion(tr.values[i * 4], tr.values[i * 4 + 1], tr.values[i * 4 + 2], tr.values[i * 4 + 3]);
        const q1 = new THREE.Quaternion(tr.values[j2 * 4], tr.values[j2 * 4 + 1], tr.values[j2 * 4 + 2], tr.values[j2 * 4 + 3]);
        q = q0.slerp(q1, p);
      }
      if (q) values.push(+q.x.toFixed(5), +q.y.toFixed(5), +q.z.toFixed(5), +q.w.toFixed(5));
    }
    if (values.length === times.length * 4) {
      tracks.push({ type: 'quaternion', name: 骨 + '.quaternion', times, values });
    }
  }
  if (!tracks.length) return null;
  return { name: '词序列-' + slug, duration: 总时长, tracks };
}

/** 取词库（分类=词）的 名称→路径 */
async function 取词索引() {
  // 每次都重新取，避免保存新词后页面缓存过期
  try {
    const d = await (await fetch('../api/动作块列表', { cache: 'no-store' })).json();
    return (d['块'] || []).filter((b) => (b['分类'] || '') === '词');
  } catch { return []; }
}

/** 最长匹配切分词串：返回 { 词名: [...], 覆盖: 0~1 } */
function 切分词串(text, 词们) {
  const 名称表 = 词们.map((w) => w['名称']).filter((n) => n && n.length).sort((a, b) => b.length - a.length);
  const 序列 = [];
  let i = 0, 命中字数 = 0;
  while (i < text.length) {
    let 匹配 = null;
    for (const n of 名称表) {
      if (text.startsWith(n, i)) { 匹配 = n; break; }
    }
    if (匹配) { 序列.push(匹配); 命中字数 += 匹配.length; i += 匹配.length; }
    else { i += 1; }
  }
  return { 词名: 序列, 覆盖: text.length ? 命中字数 / text.length : 0 };
}

/** 由「词名数组」合成一个 clip（逐词拼接） */
async function 由词名数组合成(词项, 词们) {
  const THREE = await import('three');
  const 索引 = new Map(词们.map((b) => [b['名称'], b['路径']]));
  // 词项可以是 "词名"，也可以是 { 词: 词名, 起点: 秒 }
  const 规范 = 词项.map((x) => (typeof x === 'string' ? { 词: x } : x));
  const 词数据 = [];
  for (const it of 规范) {
    const 路径 = 索引.get(it['词']);
    if (!路径) return null;
    const r = await fetch('../' + 路径, { cache: 'no-store' });
    if (!r.ok) return null;
    const d = await r.json();
    词数据.push({ data: d, 指定起点: (typeof it['起点'] === 'number' ? it['起点'] : null) });
  }
  if (!词数据.length) return null;

  let 累计 = 0;
  const 段 = 词数据.map((x) => {
    const start = (x.指定起点 === null ? 累计 : x.指定起点);
    累计 = Math.max(累计, start + (x.data['时长'] || 1));
    return { data: x.data, start };
  });
  const 总时长 = Math.max(0.2, 累计);

  const 骨集合 = new Set();
  段.forEach((s) => ((s.data['烘焙'] && s.data['烘焙'].tracks) || []).forEach((tr) => 骨集合.add(tr.name.replace(/\.quaternion$/, ''))));

  const times = [];
  for (let t = 0; t <= 总时长 + 0.001; t += 1 / 30) times.push(+t.toFixed(4));

  const tracks = [];
  for (const 骨 of 骨集合) {
    const values = [];
    for (const t of times) {
      let q = null;
      for (const s of 段) {
        const 局部 = t - s.start;
        if (局部 < 0 || 局部 > (s.data['时长'] || 1)) continue;
        const tr = ((s.data['烘焙'] || {}).tracks || []).find((x) => x.name === 骨 + '.quaternion');
        if (!tr) continue;
        let i = 0;
        while (i < tr.times.length - 1 && tr.times[i + 1] < 局部) i++;
        const t0 = tr.times[i], t1 = tr.times[Math.min(i + 1, tr.times.length - 1)];
        const p = t1 > t0 ? Math.min(1, Math.max(0, (局部 - t0) / (t1 - t0))) : 0;
        const j2 = Math.min(i + 1, tr.times.length - 1);
        const q0 = new THREE.Quaternion(tr.values[i * 4], tr.values[i * 4 + 1], tr.values[i * 4 + 2], tr.values[i * 4 + 3]);
        const q1 = new THREE.Quaternion(tr.values[j2 * 4], tr.values[j2 * 4 + 1], tr.values[j2 * 4 + 2], tr.values[j2 * 4 + 3]);
        q = q0.slerp(q1, p);
      }
      if (q) values.push(+q.x.toFixed(5), +q.y.toFixed(5), +q.z.toFixed(5), +q.w.toFixed(5));
    }
    if (values.length === times.length * 4) tracks.push({ type: 'quaternion', name: 骨 + '.quaternion', times, values });
  }
  if (!tracks.length) return null;
  return { name: '词串', duration: 总时长, tracks };
}

/** 整句 → 词串 → clip；覆盖不足 60% 视为不会 */
async function 试播词串(text) {
  const 词们 = await 取词索引();
  if (!词们.length) return null;
  const { 词名, 覆盖 } = 切分词串(text, 词们);
  // 界面上直接显示切词结果，便于判断哪一步不通
  const 回声 = document.querySelector('#echo');
  if (回声) {
    回声.innerHTML = '切词：<b>' + (词名.length ? 词名.join(' / ') : '（没有匹配到已存的词）') +
      '</b>　覆盖 ' + Math.round(覆盖 * 100) + '%　词库 ' + 词们.length + ' 个';
  }
  if (!词名.length || 覆盖 < 0.6) return null;
  return await 由词名数组合成(词名, 词们);
}

/* ---------------- 手语词库（从「手语应用」APK 提取） ---------------- */

const 三D词库路径 = '../句库/词库/手语词库.json';
const 补充词库路径 = '../句库/词库/补充词.json';
const 三D片段路径 = (video) => '../句库/手语动作/clips/' + String(video).replace(/\.mp4$/i, '') + '.json';
async function 加载3D词库() {
  try {
    const [d, supp] = await Promise.all([
      fetch(三D词库路径, { cache: 'no-store' }).then((r) => {
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return r.json();
      }),
      fetch(补充词库路径, { cache: 'no-store' }).then((r) => (r.ok ? r.json() : null)).catch(() => null),
    ]);
    const merged = mergeSupplement(d, supp);
    const lib = buildWordLib(merged);
    lib.stats = merged.stats;
    console.log('[3D词库] 加载', d.stats.entries, '词条', lib.byWord.size, '词');
    state.wordLib = lib;
    updateStatus();
    return lib;
  } catch (e) {
    console.warn('[3D词库] 加载失败', e);
    return null;
  }
}

function 相关词HTML(seg, lib) {
  if (!seg) return '';
  const misses = [...new Set(seg.tokens.filter((t) => t.kind === 'miss').map((t) => t.text))];
  if (!misses.length) return '';
  const parts = misses.map((ch) => {
    const rel = relatedWords(ch, lib, 4);
    const buttons = rel.length
      ? rel.map((x) => `<button type="button" class="suggest" data-suggest="${esc(x.word)}">${esc(x.word)}</button>`).join('')
      : '<span class="sug-none">暂无</span>';
    return `<span class="sug-char">${esc(ch)}</span>${buttons}`;
  });
  return `<div class="suggest-row"><span class="k">可替代：</span>${parts.join(' ')}</div>`;
}

function 绑定建议(box) {
  box.querySelectorAll('button[data-suggest]').forEach((b) => {
    b.addEventListener('click', () => {
      state.wordSeqToken += 1;
      handleText(b.dataset.suggest);
    });
  });
}

async function 播放3D词库(text) {
  const lib = await state.wordLibReady;
  if (!lib || !state.avatarOk) return false;
  const seg = segmentText(text, lib);
  state.lastSeg = seg;
  const matched = seg.tokens.filter((t) => t.kind === 'word');
  if (!matched.length) return false;

  const 分词 = seg.tokens
    .map((t) => (t.kind === 'word' ? (t.alias ? `${t.text}→${t.word}` : t.word) : t.kind === 'func' ? `(${t.text})` : `[${t.text}]`))
    .join(' / ');
  const 缺 = seg.tokens.filter((t) => t.kind === 'miss').map((t) => t.text).join('');
  const 替代 = seg.tokens.filter((t) => t.alias).map((t) => `${t.text}→${t.word}`);
  const 副 = $('#subtitle');
  if (副) {
    副.innerHTML = esc(text) +
      (缺 ? `<span class="miss">（缺 ${缺.length} 字）</span>` : 替代.length ? `<span class="miss">（含替代词）</span>` : '');
  }
  const 卡 = $('#explain');
  if (卡) {
    卡.hidden = false;
    $('#explain-body').innerHTML =
      `<div><span class="k">分词：</span>${esc(分词)}</div>` +
      `<div><span class="k">3D 覆盖：</span>${Math.round(seg.coverage * 100)}%（${matched.length} 个词）` +
      (缺 ? `　<span style="color:#ffb020">缺字：${esc(缺)}</span>` : '') + `</div>` +
      `<div><span class="k">说明：</span>用词库 3D 动作顺序拼接；缺词会优先自动使用替代词，虚词不单独打手语。</div>` +
      (替代.length ? `<div><span class="k">替代词：</span>${esc(替代.join('、'))}</div>` : '') +
      相关词HTML(seg, lib);
    绑定建议($('#explain-body'));
  }

  const 有3D = matched.filter((t) => t.entry.has3d !== false);
  if (!有3D.length) return false;
  const clips = await Promise.all(有3D.map((t) =>
    fetch(encodeURI(三D片段路径(t.entry.video)), { cache: 'no-store' })
      .then((r) => (r.ok ? r.json() : null))
      .catch(() => null)));
  const seq = 有3D.map((t, i) => ({ t, clip: clips[i] })).filter((x) => x.clip);
  if (!seq.length) return false;

  const token = ++state.wordSeqToken;
  let i = 0;
  const step = () => {
    if (token !== state.wordSeqToken) return;
    if (i >= seq.length) {
      say(`3D 词库：播放完毕（${seq.length} 个动作）`);
      return;
    }
    const x = seq[i++];
    const r1 = state.avatar?.playClip(x.clip);
    const r2 = state.hand?.playClip(x.clip);
    if (!(r1?.ok || r2?.ok)) { step(); return; }
    say(`3D 词库：${x.t.text}（${x.t.entry.pinyinRaw || x.t.entry.pinyin}）　${i}/${seq.length}`);
    setTimeout(step, Math.max(250, (x.clip.duration || 1) * 1000 + 60));
  };
  step();
  return true;
}

/* ---------------- 播放 ---------------- */

async function play(item) {
  hideBadge();
  state.lastSeg = null;
  state.wordSeqToken += 1;
  $('#subtitle').textContent = item.text;
  renderExplain(item);

  // 1) 优先播 3D 动作
  let played = false;
  try {
    // 只走「词」这条路：句子 → 切词 → 顺序播放词块
    let clip = await 由词序列合成(item);
    if (!clip) clip = await 试播词串(item.text);
    if (clip) {
      let ok = false;
      let dropped = 0;
      if (state.avatarOk && state.avatar) {
        const r = state.avatar.playClip(clip);
        ok = ok || r.ok;
        dropped = Math.max(dropped, r.dropped || 0);
      }
      if (state.handOk && state.hand) {
        const r = state.hand.playClip(clip);
        ok = ok || r.ok;
        dropped = Math.max(dropped, r.dropped || 0);
      }
      played = ok;
      if (!ok && dropped > 0) {
        console.warn(`动作数据有 ${dropped} 条轨道对不上模型骨骼，请重跑 retarget`);
      }
    }
  } catch (err) {
    // 没有动作数据是正常状态，不用报错
  }

  // 2) 词库 3D：把句子切成词，用冰之女皇逐词打手语
  if (!played) {
    try { played = await 播放3D词库(item.text); } catch (err) { console.warn('[3D词库] 播放失败', err); }
  }

  // 3) 2D 兜底（只有确实有 2D 素材时才走）
  if (!played && item.has_2d) played = playVideo(item);

  // 4) 都没有 -> 明确标「暂无手语」，不臆造
  if (!played) showBadge(item);
}

function playVideo(item) {
  if (!item.has_2d) return false;
  const pane = $('#hand-stage');
  if (!state.videoEl) {
    const v = document.createElement('video');
    v.className = 'fallback-video';
    v.muted = true;
    v.playsInline = true;
    v.loop = false;
    v.preload = 'auto';
    pane.appendChild(v);
    state.videoEl = v;
  }
  const v = state.videoEl;
  v.src = CONFIG.videoUrl(item.slug);
  v.classList.add('show');
  const p = v.play();
  if (p && p.catch) p.catch(() => finishVideo());
  v.onerror = () => finishVideo();
  v.onended = () => finishVideo();
  return true;
}

function finishVideo() {
  const v = state.videoEl;
  if (!v) return;
  v.classList.remove('show');
  v.removeAttribute('src');
}

function showBadge(item) {
  const badge = $('#no-sign');
  badge.hidden = false;
  const sub = $('#subtitle');
  sub.innerHTML = `${esc(item.text)}<span class="miss">（暂无手语）</span>`;
  const body = $('#explain-body');
  if (body) body.insertAdjacentHTML('beforeend',
    '<div><span class="k">说明：</span>这句还没有对应的手语素材，我们不做臆造——先保证字幕完整可读。</div>');
}

function hideBadge() {
  $('#no-sign').hidden = true;
  finishVideo();
}

/* ---------------- 输入 ---------------- */

function renderWordExamples() {
  const box = $('#word-examples');
  if (!box) return;
  const 例句 = ['东南大学', '今天天气很好', '我想喝水', '你叫什么名字', '很高兴认识你'];
  for (const text of 例句) {
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = text;
    b.addEventListener('click', () => handleText(text));
    box.appendChild(b);
  }
}

function bindInput() {
  const talk = $('#talk');
  let recog = null;
  let holding = false;

  const start = () => {
    if (!Speech.supported) {
      say('这个浏览器不支持语音识别，请在右边输入框打字（或换 Chrome / Edge）。');
      return;
    }
    if (holding) return;
    holding = true;
    talk.classList.add('listening');
    talk.textContent = '正在听…（松开发送）';
    recog = Speech.createRecognizer({
      lang: CONFIG.speechLang,
      onPartial: (t) => { $('#echo').innerHTML = `听到：<b>${esc(t)}</b>`; },
      onFinal: (t) => handleText(t),
      onError: (e) => say(`语音识别失败（${e}），请改用打字。`),
    });
    if (!recog || !recog.start()) {
      stop();
      say('启动语音识别失败，请改用打字。');
    }
  };

  const stop = () => {
    if (!holding) return;
    holding = false;
    talk.classList.remove('listening');
    talk.textContent = '按住说话';
    try { recog?.stop(); } catch { /* 忽略 */ }
    recog = null;
  };

  talk.addEventListener('pointerdown', (e) => { e.preventDefault(); start(); });
  talk.addEventListener('pointerup', stop);
  talk.addEventListener('pointercancel', stop);
  talk.addEventListener('pointerleave', stop);
  // 键盘无障碍：空格按下说话
  talk.addEventListener('keydown', (e) => { if (e.code === 'Space') { e.preventDefault(); start(); } });
  talk.addEventListener('keyup', (e) => { if (e.code === 'Space') stop(); });

  $('#typed').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      const v = e.target.value.trim();
      if (v) {
        e.target.value = '';
        handleText(v);
      }
    }
  });

  $('#report').addEventListener('click', () => {
    const text = $('#subtitle').textContent || '';
    const missing = (state.lastSeg?.tokens || []).filter((t) => t.kind === 'miss').map((t) => t.text);
    const list = JSON.parse(localStorage.getItem('missingReports') || '[]');
    list.push({ text, missing, at: new Date().toISOString() });
    localStorage.setItem('missingReports', JSON.stringify(list));
    say(`已记录缺词反馈（累计 ${list.length} 条）${missing.length ? '，缺字：' + missing.join('') : ''}，会写进测试材料。`);
  });

  window.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      hideBadge();
      $('#subtitle').textContent = '点一张话题卡，或者按住“按住说话”';
      $('#explain').hidden = true;
      state.avatar?.clear();
      state.hand?.clear();
    }
  });
}

async function handleText(text) {
  text = String(text).trim();
  if (!text) return;
  state.lastSeg = null;
  $('#echo').innerHTML = `我听到的是：<b>${esc(text)}</b>`;
  const { best, score } = state.matcher.match(text);
  // 带空格的模板句（如「我叫_____」）不直接播，否则会把名字/地名丢掉；交给原句分词
  if (best && !/_/.test(best.text)) {
    play(best);
    return;
  }
  hideBadge();

  // 句库没有这句 → 优先用 3D 词库：任意文本都可以切词后逐词打手语
  try {
    const ok = await 播放3D词库(text);
    if (ok) return;
  } catch (err) { console.warn('[3D词库] 播放失败', err); }

  // 3D 词库覆盖不足 → 试着用本地手工动作块
  try {
    const c = await 试播词串(text);
    if (c) {
      $('#subtitle').textContent = text;
      hideBadge();
      renderExplain({ text, keywords: [], note: '' });
      state.avatar?.playClip(c);
      state.hand?.playClip(c);
      return;
    }
  } catch { /* 忽略 */ }

  {
    hideBadge();
    renderExplain({ text, keywords: [], note: '' });
    const seg = state.wordLib ? segmentText(text, state.wordLib) : null;
    state.lastSeg = seg;
    const 分词 = seg
      ? seg.tokens.map((t) => (t.kind === 'word' ? (t.alias ? `${t.text}→${t.word}` : t.word) : t.kind === 'func' ? `(${t.text})` : `[${t.text}]`)).join(' / ')
      : '';
    const 缺 = seg ? seg.tokens.filter((t) => t.kind === 'miss').map((t) => t.text).join('') : '';
    const sub = $('#subtitle');
    sub.innerHTML = `${esc(text)}<span class="miss">（暂无可播放动作）</span>`;
    $('#no-sign').hidden = false;
    $('#explain-body').innerHTML =
      `<div><span class="k">说明：</span>没有匹配到可播放的词或替代词（句库相似度 ${(score * 100).toFixed(0)} 分）。</div>` +
      (seg ? `<div><span class="k">分词：</span>${esc(分词)}　<span style="color:#ffb020">缺字：${esc(缺 || '无')}</span></div>` : '') +
      (seg ? 相关词HTML(seg, state.wordLib) : '') +
      `<div><span class="k">建议：</span>换一种说法，或去「手语词库」页查单个词的打法。</div>`;
    绑定建议($('#explain-body'));
    state.avatar?.clear();
    state.hand?.clear();
  }
}

function say(msg) {
  $('#echo').textContent = msg;
}

boot();
