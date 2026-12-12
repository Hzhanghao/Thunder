// 惊蛰 · 手语翻译演示页
import * as THREE from 'three';
import { Stage } from '../js/三维舞台.js';
import { CONFIG } from '../js/配置.js';
import { safeFetchJson, 记错误, 取测试坏词库 } from './请求.js';
import { buildWordLib, segmentText, segmentLabel } from '../js/词库分词.js';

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


/** 套用队友的「基础姿势」：否则模型停在模型自带崩坏姿势（手往后张） */
async function 应用基础姿势到舞台(stage) {
  try {
    const 基础 = await (window.safeFetchJson
      ? window.safeFetchJson('../../句库/基础姿势.json')
      : (await fetch('../../句库/基础姿势.json', { cache: 'no-store' })).json());
    if (!基础) return false;
    stage._applyPoseObject?.(基础);
    stage._setCurrentAsRestPose?.();
    console.log('[姿势] 基础姿势已应用:', Object.keys(基础).length, '根骨骼');
    return true;
  } catch (e) {
    console.warn('[姿势] 基础姿势应用失败', e);
    return false;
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
  await 应用基础姿势到舞台(stage);
  // 相机微调：留出脚部空间
  try {
    const 目标 = stage.controls?.target?.clone?.() || new THREE.Vector3(0, 1, 0);
    stage.camera.position.sub(目标).multiplyScalar(1.06).add(目标);
    stage.camera.updateProjectionMatrix?.();
    stage.controls?.update?.();
  } catch (e) { /* 相机微调 */ }
  $('#skeleton').classList.add('off');
  window.__stage = stage;
  window.__ready = true;
}

/* ---------- 数据 ---------- */
let 句子 = [];
let 卡组 = [];
let 词库 = [];

/* ---------- 真实词库（T1：词库 → clips → playClip） ---------- */
// 词库 1419 条只在启动时解析一次，建 Map；同一段 clip 也只 fetch 一次。
window.__词库索引 = new Map();
const 词库地址 = '../../句库/词库/手语词库.json';
const 片段目录 = '../../句库/手语动作/clips/';
let 真词索引 = window.__词库索引;
let 真词索引加载 = null;
const 片段缓存 = new Map();
const 无3D词 = new Set();        // has3d:false 的词：不进播放索引，命中时提示「暂无 3D 动作」
let 词库请求次数 = 0;            // T6：词库真实网络请求次数（只应为 1）
let 片段请求数 = 0;              // T6：真正发出的 clip 网络请求数
let 片段缓存命中数 = 0;          // T6：命中内存缓存的次数
let 处理序号 = 0;                // T5：快速连切时只让最后一次输入/选词生效
let 上次真实词缺片段 = '';       // T5：命中了词库但 clip 404/损坏，回退时提示「暂无 3D 动作」
let 上次序列跳过 = [];           // T5：上一句话里没有 3D 的词
let 上次未匹配字符 = [];         // T5：上一句里词库完全不认识的字

/** clip 文件名取 id 开头的纯数字段（词库 id 可能带变体后缀：00000825_1 / 00001220.1_2）；
    缺 id 或含其它非法字符返回 ''，调用方跳过该条，不抛异常 */
function 片段编号(id) {
  const m = /^(\d{6,8})(?:[._]\d+)*$/.exec(String(id ?? '').trim());
  return m ? m[1] : '';
}

/** 加载词库建索引：word 与 raw 都能命中；同一个词有多个变体时优先保留 has3d 的 */
function 加载真词库() {
  if (真词索引加载) return 真词索引加载;
  真词索引加载 = (async () => {
    try {
      // T5 测试开关：?broken=1 时故意拿坏词库（默认关闭），用来验证回退不白屏
      const 测试坏 = await 取测试坏词库();
      let 文档;
      if (测试坏 !== undefined) {
        文档 = 测试坏;
      } else {
        词库请求次数++;
        window.__词库请求数 = 词库请求次数;
        文档 = await safeFetchJson(词库地址);
      }
      window.__词库原始 = 文档;
      // 队友的分词表：用原始词库建（含别名/最长词长）
      try {
        window.__词库分词表 = buildWordLib(文档);
        console.log('[分词] 表就绪', window.__词库分词表.byWord.size, '词 / 最长', window.__词库分词表.maxLen);
      } catch (e) { console.warn('[分词] 建表失败', e); }

      const 列表 = Array.isArray(文档) ? 文档 : (文档 && (文档.words || 文档['词']));
      if (!Array.isArray(列表) || !列表.length) {
        console.warn('[T5] 词库格式异常（words 不是数组），回退旧链路');
        throw new Error('词库 words 不是数组/为空');
      }
      const 索引 = new Map();
      let 跳过 = 0;
      for (const w of 列表) {
        if (!w || typeof w !== 'object') { 跳过++; continue; }
        const 词 = String(w.word || '').trim();
        if (!词) { 跳过++; continue; }
        if (!w.has3d) { 无3D词.add(词); 跳过++; continue; }   // 无 3D：不进播放索引，改为提示
        const id = 片段编号(w.id);
        if (!id) {
          console.warn('[T5] 跳过词条（缺 id / id 非法）：' + 词);
          跳过++;
          continue;
        }
        const 条目 = {
          id,
          has3d: true,
          duration: Number(w.duration) || 0,
          word: 词,
        };
        for (const 写法 of [w.word, w.raw]) {
          const 键 = String(写法 || '').trim();
          if (!键) continue;
          const 旧的 = 索引.get(键);
          if (!旧的 || (!旧的.has3d && 条目.has3d)) 索引.set(键, 条目);
        }
      }
      // T2：自选词要用原始条目（categories/pinyin）和词库自带的分类中文名
      window.__词库列表 = 列表;
      window.__词库无3D = 无3D词;
      window.__词库分类 = new Map(
        (Array.isArray(文档 && 文档.categories) ? 文档.categories : [])
          .filter((c) => c && c.key)
          .map((c) => [c.key, c.name || c.key])
      );
      window.__词库分类顺序 = [...window.__词库分类.keys()];
      真词索引 = 索引;
      window.__词库索引 = 索引;
      console.log('[T1] 词库就绪', 索引.size);
      if (跳过) console.warn('[T5] 词库跳过 ' + 跳过 + ' 条（无 id / id 非法 / has3d:false）');
      return 索引;
    } catch (e) {
      记错误('词库加载/解析', e, { url: 词库地址 });
      console.warn('[T1] 词库加载失败，回退旧链路', e?.message || e);
      return 真词索引;
    }
  })();
  return 真词索引加载;
}

/** 精确查词：整句匹配（去首尾空白、忽略常用标点），分词组合留给后续任务 */
function 精确查真词(text) {
  if (!真词索引 || !真词索引.size) return null;
  const 原 = String(text || '').trim();
  if (!原) return null;
  const 无标点 = 原.replace(/[，。！？、,.!?；;：:\s]/g, '');
  return 真词索引.get(原) || (无标点 ? 真词索引.get(无标点) : null) || null;
}

/** 命中「有词库条目但没 3D」的词：返回命中的词，否则 ''（T5：给明确提示，不白屏） */
function 查无3D词(text) {
  const 原 = String(text || '').trim();
  if (!原 || !无3D词.size) return '';
  if (无3D词.has(原)) return 原;
  const 净 = 规整文本(原);
  return 净 && 无3D词.has(净) ? 净 : '';
}

/** 取真实 clip：缓存 Promise，同一个片段号只发一次请求（并发调用也不会重复请求）。
    404 / JSON 解析失败 / tracks 不是数组都返回 null，不抛异常，由调用方提示与回退。 */
function 取真实片段(编号) {
  if (片段缓存.has(编号)) {
    片段缓存命中数++;
    return 片段缓存.get(编号);
  }
  片段请求数++;
  const 请求 = (async () => {
    const clip = await safeFetchJson(`${片段目录}sign_language_word_${编号}.json`);
    if (!clip) {
      console.warn('[T5] 片段不可用 sign_language_word_' + 编号);
      return null;
    }
    if (!Array.isArray(clip.tracks) || !clip.tracks.length) {
      console.warn('[T5] 片段 JSON 损坏（tracks 不是非空数组） sign_language_word_' + 编号);
      记错误('片段损坏', new Error('tracks 不是非空数组'), { url: 'sign_language_word_' + 编号 });
      return null;
    }
    return clip;
  })();
  片段缓存.set(编号, 请求);
  return 请求;
}

/** T6 验收用：当前请求/命中统计 */
window.__clipStats = () => ({
  requests: 片段请求数,
  cacheHits: 片段缓存命中数,
  cached: 片段缓存.size,
  wordRequests: 词库请求次数,
  plays: Array.isArray(window.__播放记录) ? window.__播放记录.length : 0,
});

/** 舞台还没就绪时等一会儿（模型异步下载），最多 12 秒 */
function 等舞台(最长 = 12000) {
  if (舞台) return Promise.resolve(true);
  return new Promise((resolve) => {
    const 开始 = performance.now();
    const 查 = () => {
      if (舞台) return resolve(true);
      if (performance.now() - 开始 > 最长) return resolve(false);
      setTimeout(查, 100);
    };
    查();
  });
}

/** T1：整句精确命中词库且有 3D → 播真实片段；返回 true 表示已走新链路 */
async function 试播真实词(text, 我的请求 = ++处理序号) {
  await 加载真词库();
  if (我的请求 !== 处理序号) return true;          // 已被更新的输入接管
  const 词 = 精确查真词(text);
  if (!词 || !词.has3d || !词.id) return false;
  const clip = await 取真实片段(词.id);
  if (我的请求 !== 处理序号) return true;
  if (!clip) {
    if (我的请求 === 处理序号) {
      上次真实词缺片段 = 词.word;
      toast('「' + 词.word + '」暂无 3D 动作');
    }
    return false;
  }
  if (!(await 等舞台())) return false;
  if (我的请求 !== 处理序号) return true;
  const 时长 = 词.duration > 0 ? 词.duration : (Number(clip.duration) || 0);
  if (!播放(clip, 时长, 词.word)) {
    console.warn('[T1] playClip 失败（可能骨骼不匹配）', clip.name);
    return false;
  }
  $('#noSign').hidden = true;
  $('#stage').classList.remove('grayed');
  $('#explain').hidden = true;
  window.__上次片段 = clip;
  console.log('[T1] clip', clip.name, 时长);
  return true;
}

/* ---------- 句子 → 词序列（T3：句子表 keywords / 词库最长匹配 → 多段 clip 拼接） ---------- */
// 句子级 3D 没有烘焙（句子表 has_3d 全为 false），所以一句话按 keywords 拆成词，
// 每个词取一段真实 clip，按顺序拼成一个多轨 clip 交给 舞台.playClip 一次播完。
let 切词索引 = null;    // 首字 → 词库 key（长的在前），用于贪心切分
const 片段帧 = 0.04;    // clips 固定 25fps

/** 去掉标点/空白，只留能匹配的字 */
function 规整文本(text) {
  return String(text || '').replace(/[，。！？、,.!?；;：:\s"'“”‘’（）()【】\[\]…\-—~～·]/g, '');
}

/** 按单个词查词条：原样查不到就查去标点后的写法（整句匹配是 T1 的 精确查真词） */
function 查词条目(名) {
  if (!真词索引 || !真词索引.size) return null;
  const 原 = String(名 || '').trim();
  if (!原) return null;
  return 真词索引.get(原) || 真词索引.get(规整文本(原)) || null;
}

/** 句子表匹配：text 精确 → 别名精确 → 输入里包含的句子 text（取最长的一句） */
function 找匹配句(净) {
  if (!净 || !句子.length) return null;
  let 命中 = 句子.find((s) => 规整文本(s.text) === 净);
  if (命中) return 命中;
  命中 = 句子.find((s) => (s.aliases || []).some((a) => 规整文本(a) === 净));
  if (命中) return 命中;
  let 最长 = null;
  for (const s of 句子) {
    const 句 = 规整文本(s.text);
    if (句.length >= 2 && 净.includes(句) && (!最长 || 句.length > 规整文本(最长.text).length)) 最长 = s;
  }
  return 最长;
}

/** 建贪心切词索引：按首字分组，组内按 key 长度从长到短 */
function 建切词索引() {
  if (切词索引 || !真词索引 || !真词索引.size) return;
  const m = new Map();
  for (const k of 真词索引.keys()) {
    const 键 = String(k || '').trim();
    if (!键) continue;
    const 首 = 键[0];
    if (!m.has(首)) m.set(首, []);
    m.get(首).push(键);
  }
  for (const arr of m.values()) arr.sort((a, b) => b.length - a.length);
  切词索引 = m;
}

/** 词库最长匹配切分：当前位置找最长的词库 key；一个字的都对不上就跳过这个字符 */
function 贪心切词(净) {
  建切词索引();
  const 词们 = [];
  const 未匹配 = [];
  let i = 0;
  while (i < 净.length) {
    const 候选 = (切词索引 && 切词索引.get(净[i])) || [];
    const 命中 = 候选.find((k) => 净.startsWith(k, i));
    if (命中) { 词们.push(命中); i += 命中.length; }
    else { 未匹配.push(净[i]); i += 1; }
  }
  上次未匹配字符 = 未匹配;   // T5：告诉用户哪些字没有手语，而不是悄悄吞掉
  return 词们;
}

/** T3-1：输入文本 → 词条数组（句子表 keywords，或词库最长匹配切分） */
function 句子转序列(text) {
  上次序列跳过 = [];
  上次未匹配字符 = [];
  const 净 = 规整文本(text);
  if (!净) return [];
  const 句 = 找匹配句(净);
  const 词名们 = 句
    ? (句.keywords || []).map((k) => String(k || '').trim()).filter(Boolean)
    : 贪心切词(净);
  // 查不到的词条也保留（has3d=false），让 拼序列片段 统一 warn + 跳过，不中断整句
  return 词名们.map((名) => 查词条目(名) || { id: '', has3d: false, duration: 0, word: 名, 缺失: true });
}

/** 一段 clip 的时长：优先 clip.duration → 最后一个关键帧 + 1 帧 → 词库时长 */
function 片段时长(clip, 词条) {
  const 自带 = Number(clip && clip.duration);
  if (自带 > 0.01) return 自带;
  let 末 = 0;
  for (const tr of (clip && clip.tracks) || []) {
    const t = Number(tr && tr.times && tr.times[tr.times.length - 1]);
    if (Number.isFinite(t)) 末 = Math.max(末, t);
  }
  if (末 > 0) return +(末 + 片段帧).toFixed(4);
  return Number(词条 && 词条.duration) > 0 ? Number(词条.duration) : 1;
}

/** T3-2：词条数组 → 一个多轨 clip（每段 times 加累计偏移，同 type+name 合并成一条 track） */
async function 拼序列片段(词条数组) {
  const 条目们 = Array.isArray(词条数组) ? 词条数组 : [];
  const 可播 = [];
  const 跳过 = [];
  for (const 条 of 条目们) {
    const 名 = String((条 && 条.word) || '') || '(空词)';
    if (!条 || !条.has3d || !条.id) {
      console.warn('[T3] 跳过「' + 名 + '」：词库没有 3D 数据');
      跳过.push(名);
      continue;
    }
    可播.push(条);
  }
  if (!可播.length) {
    上次序列跳过 = 跳过;
    return null;
  }

  const clips = await Promise.all(可播.map((条) => 取真实片段(条.id)));
  const 轨表 = new Map();   // type|name → { type, name, times, values }
  const 段们 = [];
  let 累计 = 0;
  for (let i = 0; i < 可播.length; i++) {
    const 条 = 可播[i];
    const clip = clips[i];
    if (!clip || !Array.isArray(clip.tracks) || !clip.tracks.length) {
      console.warn('[T3] 跳过「' + 条.word + '」：没有可用的 3D 片段文件');
      跳过.push(条.word);
      continue;
    }
    const 段长 = 片段时长(clip, 条);
    for (const tr of clip.tracks) {
      if (!tr || !tr.type || !tr.name || !Array.isArray(tr.times) || !Array.isArray(tr.values)) continue;
      const 键 = tr.type + '|' + tr.name;
      let 目标 = 轨表.get(键);
      if (!目标) { 目标 = { type: tr.type, name: tr.name, times: [], values: [] }; 轨表.set(键, 目标); }
      for (const t of tr.times) 目标.times.push(+(Number(t) + 累计).toFixed(4));
      for (const v of tr.values) 目标.values.push(v);
    }
    段们.push({ 词: 条.word, 时长: 段长 });
    累计 += 段长;
  }
  if (!段们.length) {
    上次序列跳过 = 跳过;
    return null;
  }

  const 步长表 = { quaternion: 4, vector: 3, number: 1 };
  const tracks = [];
  for (const t of 轨表.values()) {
    const 步长 = 步长表[t.type] || 0;
    if (!步长 || !t.times.length || t.values.length !== t.times.length * 步长) continue;
    tracks.push(t);
  }
  if (!tracks.length) {
    上次序列跳过 = 跳过;
    return null;
  }

  const duration = +累计.toFixed(4);
  return {
    clip: { name: '词序列:' + 段们.map((s) => s.词).join(''), duration, tracks },
    duration,
    段们,
    跳过,
  };
}

/** T3：句子/文本 → 词序列 → 播放；返回 true 表示已走 T3 链路（播放失败也算接管过） */
async function 试播句子序列(text, 我的请求 = ++处理序号) {
  await 加载真词库();
  if (我的请求 !== 处理序号) return true;
  if (!真词索引 || !真词索引.size) return false;
  const 序列 = 句子转序列(text);
  if (!序列.length) {
    if (上次未匹配字符.length) console.warn('[T5] 这些字没有手语：' + 上次未匹配字符.join(''));
    return false;
  }
  const 结果 = await 拼序列片段(序列);
  if (我的请求 !== 处理序号) return true;   // 更新的输入已经接管，别把它的动作顶掉
  if (!结果) {
    if (上次序列跳过.length && 我的请求 === 处理序号) {
      toast('暂无 3D 动作：' + 上次序列跳过.slice(0, 4).join('、'));
    }
    return false;
  }
  if (!(await 等舞台())) {
    console.warn('[T3] 舞台未就绪，暂不播序列');
    return false;
  }
  if (我的请求 !== 处理序号) return true;
  console.log('[T3] words=' + 结果.段们.map((s) => s.词).join(',') + ' duration=' + 结果.duration.toFixed(2));
  console.log('[T3] 段落 ' + 结果.段们.map((s) => s.词 + '=' + s.时长.toFixed(2)).join(' ') + (结果.跳过.length ? ' 跳过=' + 结果.跳过.join(',') : ''));
  if (!播放(结果.clip, 结果.duration, 结果.段们.map((s) => s.词).join(''))) {
    console.warn('[T3] playClip 失败（可能骨骼不匹配）', 结果.clip.name);
    return false;
  }
  $('#noSign').hidden = true;
  $('#stage').classList.remove('grayed');
  $('#explain').hidden = true;
  window.__上次片段 = 结果.clip;
  // T5：整句照常播，但把没手语的字/词明确告诉用户，避免「输入了却没反应」的错觉
  const 漏 = 结果.跳过.concat(上次未匹配字符);
  if (漏.length) toast('部分内容暂无 3D 动作：' + 漏.slice(0, 5).join('、'));
  return true;
}

/* ---------- 自选词（T2：真实词库 → 按分类分组的 optgroup） ---------- */
// 下拉上限：每组最多 60 个，总数最多 300 个，避免一次塞进上千个词。
const 自选每组上限 = 60;
const 自选总数上限 = 300;

/** 原始词条：T1 建的索引只有播放信息，分组/排序要用带 categories/pinyin 的原始数组 */
function 取词库原始列表() {
  if (Array.isArray(window.__词库列表) && window.__词库列表.length) return window.__词库列表;
  // 兜底：从 T1 索引里反推（按 id 去重）
  const 见过 = new Set();
  const 列表 = [];
  for (const w of 真词索引.values()) {
    if (!w || 见过.has(w.id)) continue;
    见过.add(w.id);
    列表.push(w);
  }
  return 列表;
}

/** 词的主分类：优先第一个非 common 的分类（common,time → time），都没有就当 common */
function 词的主分类(w) {
  const 类 = Array.isArray(w.categories) ? w.categories.filter(Boolean) : [];
  return 类.find((c) => c !== 'common') || 类[0] || 'common';
}

/** 过滤 has3d、按词去重、按主分类分组；组按词库分类元数据排序（common 在最前） */
function 分组真实词(列表) {
  const 见过 = new Set();
  const 组表 = new Map();
  for (const w of 列表) {
    if (!w || !w.has3d) continue;
    const 词 = String(w.word || '').trim();
    if (!词 || 见过.has(词)) continue;
    见过.add(词);
    const 类 = 词的主分类(w);
    if (!组表.has(类)) 组表.set(类, []);
    组表.get(类).push(w);
  }
  const 拼音键 = (w) => String(w.pinyin || w.pinyinRaw || w.word || '');
  const 组们 = [];
  for (const [类, 词们] of 组表) {
    词们.sort(
      (a, b) =>
        拼音键(a).localeCompare(拼音键(b), 'en') ||
        String(a.word).localeCompare(String(b.word), 'zh-Hans-CN')
    );
    const 名 = window.__词库分类?.get?.(类);
    组们.push({ 分类: 类, 标签: 名 || 类, 词们 });
  }
  const 顺序 = Array.isArray(window.__词库分类顺序) ? window.__词库分类顺序 : [];
  const 位次 = (类) => {
    const i = 顺序.indexOf(类);
    return i < 0 ? 999 : i;
  };
  组们.sort((a, b) => 位次(a.分类) - 位次(b.分类) || b.词们.length - a.词们.length);
  return 组们;
}

/** 名额：先每组均分保底，剩余名额依次补给大组；封顶每组 60、总共 300 */
function 分配自选名额(组们) {
  if (!组们.length) return;
  const 保底 = Math.floor(自选总数上限 / 组们.length);
  let 余 = 自选总数上限;
  for (const g of 组们) {
    g.名额 = Math.min(g.词们.length, 自选每组上限, 保底);
    余 -= g.名额;
  }
  for (const g of 组们) {
    if (余 <= 0) break;
    const 加 = Math.min(余, 自选每组上限 - g.名额, g.词们.length - g.名额);
    g.名额 += 加;
    余 -= 加;
  }
}

/** 渲染分组下拉，返回 DOM 里的 option / optgroup 数（用于 [T2] 日志和验收） */
function 渲染自选词(组们) {
  const 自选 = document.getElementById('自选词');
  if (!自选) return { options: 0, groups: 0 };
  自选.innerHTML = '';
  const 占位 = document.createElement('option');
  占位.value = '';
  占位.textContent = '自选词（选一个直接播）';
  自选.appendChild(占位);
  for (const g of 组们) {
    if (!g.名额) continue;
    const 组 = document.createElement('optgroup');
    组.label = g.标签;
    for (const w of g.词们.slice(0, g.名额)) {
      const o = document.createElement('option');
      o.value = w.word;
      o.textContent = w.word;
      组.appendChild(o);
    }
    自选.appendChild(组);
  }
  自选.onchange = () => {
    if (自选.value) 自选词播放(自选.value).catch((e) => 记错误('自选词播放', e, { word: 自选.value }));
  };
  return { options: 自选.querySelectorAll('option').length, groups: 自选.querySelectorAll('optgroup').length };
}

/** 词库不可用时的旧链路：/api/动作块列表 的「词」→ 句子表，保持原来的平铺下拉 */
function 回退填充自选词() {
  const 自选 = document.getElementById('自选词');
  if (!自选) return { options: 0, groups: 0 };
  自选.innerHTML = '';
  const 占位 = document.createElement('option');
  占位.value = '';
  占位.textContent = '自选词（选一个直接播）';
  自选.appendChild(占位);
  const 列表 = 词库.length ? 词库.map((w) => w['名称']) : 句子.map((x) => x.text);
  const 加过 = new Set();
  for (const 名 of 列表) {
    const 词 = String(名 || '').trim();
    if (!词 || 加过.has(词)) continue;
    加过.add(词);
    const o = document.createElement('option');
    o.value = 词;
    o.textContent = 词;
    自选.appendChild(o);
  }
  自选.onchange = () => {
    if (自选.value) 自选词播放(自选.value).catch((e) => 记错误('自选词播放', e, { word: 自选.value }));
  };
  return { options: 自选.querySelectorAll('option').length, groups: 自选.querySelectorAll('optgroup').length };
}

/** 选中自选词：字幕先同步，再走 T1 的真实片段；没有 3D 就提示，不抛错 */
async function 自选词播放(词) {
  const 我的请求 = ++处理序号;   // T5：快速连续选词时只播最后一次
  const 字幕 = document.getElementById('subtitle');
  if (字幕) 字幕.textContent = 词;
  let 已播 = false;
  try {
    已播 = await 试播真实词(词, 我的请求);
  } catch (e) {
    记错误('自选词播放', e);
    console.warn('[T2] 自选词播放失败', e?.message || e);
  }
  if (!已播 && 我的请求 === 处理序号) toast('「' + 词 + '」暂无 3D 动作');
  return 已播;
}

/** 启动时调用：优先真实词库分组，词库不可用就回退旧列表，绝不白屏 */
async function 填充自选词() {
  let 统计 = null;
  try {
    await 加载真词库();
    const 组们 = 分组真实词(取词库原始列表());
    if (组们.length) {
      分配自选名额(组们);
      统计 = 渲染自选词(组们);
    }
  } catch (e) {
    console.warn('[T2] 词库分组失败，回退旧列表', e?.message || e);
  }
  if (!统计 || !统计.options) 统计 = 回退填充自选词();
  console.log('[T2] options=' + 统计.options + ' groups=' + 统计.groups);
  return 统计;
}

async function 读数据() {
  try {
    const r = await fetch('../../句库/句子表.json', { cache: 'no-store' });
    const doc = await r.json();
    句子 = doc.sentences || doc.句子 || [];
  } catch (e) { 记错误('句子表加载', e); 句子 = []; }
  // 词库（自选词要用）
  try {
    const d = await (await fetch('../../api/动作块列表', { cache: 'no-store' })).json();
    词库 = (d['块'] || []).filter((b) => (b['分类'] || '') === '词');
  } catch (e) { 记错误('动作块列表加载', e); 词库 = []; }

  // 自选词改到 T2 的 填充自选词()：用真实词库按分类分组填充（这里不再动下拉）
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

function 播放(片段, 时长 = 0, 词 = '') {
  if (!片段 || !舞台) return false;
  let r = null;
  try {
    r = 舞台.playClip(片段);
  } catch (e) {
    记错误('playClip 异常', e, { clip: 片段.name });
    return false;
  }
  if (!r || !r.ok) return false;
  播放时长 = Math.max(0.1, Number(时长) || Number(片段.duration) || 1);
  播放起点 = performance.now();
  播放中 = true;
  $('#playBtn').textContent = '❚❚';
  tick();
  // 验收用记录：最后一条就是「最终播的词/片段」，连切时只应出现最后那个词
  window.__播放记录 = Array.isArray(window.__播放记录) ? window.__播放记录 : [];
  window.__播放记录.push({ 词: String(词 || ''), clip: String(片段.name || ''), at: Date.now() });
  if (window.__播放记录.length > 50) window.__播放记录.shift();
  // T6：每次播放后输出一次缓存统计
  console.log('[T6] clipRequests=' + 片段请求数 + ' cacheHits=' + 片段缓存命中数);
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
  if (!序.length) return null;
  const 数据 = await 取词数据(序);
  if (!数据) return null;
  return 合成词序列(序, 数据);
}


/** 用队友的分词（segmentText）把一句话切成词，再拼成 3D 序列播放 */
async function 分词播放(text, 我的请求 = ++处理序号) {
  const lib = window.__词库分词表;
  if (!lib) return false;
  const seg = segmentText(text, lib);
  const 标签 = segmentLabel(seg);
  window.__分词结果 = { text, 标签, tokens: seg.tokens.map((t) => ({ kind: t.kind, text: t.text, word: t.word, id: t.entry?.id })), coverage: seg.coverage, matched: seg.matched };
  console.log('[分词]', text, '→', 标签);
  const 词条 = seg.tokens
    .filter((t) => t.kind === 'word' && t.entry && t.entry.has3d !== false && t.entry.id)
    .map((t) => ({ id: String(t.entry.id).replace(/[^0-9].*$/, '').padStart(8, '0'), duration: t.entry.duration || 2, word: t.word, has3d: true }));
  if (!词条.length) return false;
  if (我的请求 !== 处理序号) return true;
  const 片段 = await 拼序列片段(词条);
  if (我的请求 !== 处理序号 || !片段) return true;
  字幕(text);
  播放(片段);
  return true;
}

async function 处理(text) {
  // 队友分词优先：一句多词时能正确切开（如「今天天气很好」→ 今天/天气/很/好）
  if (window.__词库分词表 && text.trim().length > 1) {
    const 走了 = await 分词播放(text).catch((e) => { console.warn('[分词] 播放失败', e); return false; });
    if (走了) return;
  }

  const 我的请求 = ++处理序号;   // T5：连续快速输入时，只有最后一次的结果允许上屏
  上次真实词缺片段 = '';
  $('#subtitle').textContent = text;
  // T1：先试真实词库（整句精确匹配），命中就播真实 3D 片段；不中再回退旧链路
  try {
    if (await 试播真实词(text, 我的请求)) return;
  } catch (e) {
    记错误('真实词链路', e, { text });
    console.warn('[T1] 新链路出错，回退旧链路', e?.message || e);
  }
  if (我的请求 !== 处理序号) return;
  // T5：词库里有这个词但没有 3D → 明确提示，不白屏
  const 无3D = 查无3D词(text);
  if (无3D) {
    $('#noSign').hidden = false;
    $('#stage').classList.add('grayed');
    $('#explain').hidden = true;
    toast('「' + 无3D + '」暂无 3D 动作，只显示字幕');
    return;
  }
  // T3：整词没命中 → 按句子表 keywords / 词库最长匹配拆成词序列，拼一段多轨 clip 播
  try {
    if (await 试播句子序列(text, 我的请求)) return;
  } catch (e) {
    记错误('序列链路', e, { text });
    console.warn('[T3] 序列链路出错，回退旧链路', e?.message || e);
  }
  if (我的请求 !== 处理序号) return;
  const 命中 = 匹配句子(text);
  let 片段 = null;

  if (命中) {
    try {
      const r = await fetch(`../../句库/动作文件/${命中.slug}.json`, { cache: 'no-store' });
      if (r.ok) 片段 = await r.json();
    } catch { /* 没有整句动作就往下走 */ }
  }
  if (!片段) 片段 = await 切词播放(text);
  if (我的请求 !== 处理序号) return;

  if (片段) {
    $('#noSign').hidden = true;
    $('#stage').classList.remove('grayed');
    $('#explain').hidden = true;
    if (命中 && 命中.card) {
      $('#explain').hidden = false;
      $('#explain').textContent = 命中.card;
    }
    播放(片段, 0, (命中 && 命中.text) || text);
  } else {
    $('#noSign').hidden = false;
    $('#stage').classList.add('grayed');
    $('#explain').hidden = true;
    toast(
      上次真实词缺片段
        ? '「' + 上次真实词缺片段 + '」暂无 3D 动作，只显示字幕'
        : '这句还没有收录手语，只显示字幕'
    );
  }
}

/* ---------- 启动 ---------- */

/** 舞台：按改造前的原始比例（约 1.9:1）等比放大，尽量占满，边距很小 */
function 适配一屏() {
  const 主 = document.querySelector('.demo-main');
  const 台 = document.querySelector('.stage');
  const 控 = document.querySelector('.controls');
  if (!主 || !台 || !控) return;
  const 比例 = 1.9;                     // 改造前的原始宽高比
  const 可用宽 = innerWidth - 24;        // 左右各留 12px
  const 顶 = 主.getBoundingClientRect().top;
  const 可用高 = innerHeight - 顶 - 控.offsetHeight - 24;
  if (可用高 < 160 || 可用宽 < 200) return;
  let 宽 = 可用宽;
  let 高 = 宽 / 比例;
  if (高 > 可用高) { 高 = 可用高; 宽 = 高 * 比例; }
  台.style.width = Math.round(宽) + 'px';
  台.style.height = Math.round(高) + 'px';
  台.style.marginInline = 'auto';
}
window.addEventListener('resize', 适配一屏);
if (window.ResizeObserver) {
  const 控 = document.querySelector('.controls');
  if (控) new ResizeObserver(适配一屏).observe(控);
}
window.addEventListener('resize', 适配一屏);


/** 相机取景：宽高都装得下，留 8% 边距（舞台变宽后人物不再被放大） */
function 取景适配() {
  if (!舞台 || !舞台.model) return;
  const THREE = 舞台.THREE;
  const 盒 = new THREE.Box3().setFromObject(舞台.model);
  const 尺寸 = 盒.getSize(new THREE.Vector3());
  const 中心 = 盒.getCenter(new THREE.Vector3());
  const 画布 = 舞台.renderer.domElement;
  const 宽高比 = 画布.clientWidth / Math.max(1, 画布.clientHeight);
  const fov弧度 = (舞台.camera.fov * Math.PI) / 180;
  const 高距 = (尺寸.y / 2) / Math.tan(fov弧度 / 2);
  const 宽距 = (尺寸.x / 2) / (Math.tan(fov弧度 / 2) * 宽高比);
  const 距离 = Math.max(高距, 宽距) * 1.08;
  舞台.camera.position.set(中心.x, 中心.y, 中心.z + 距离);
  舞台.camera.lookAt(中心);
  if (舞台.controls) { 舞台.controls.target.copy(中心); 舞台.controls.update(); }
}
window.addEventListener('resize', () => setTimeout(取景适配, 120));

async function 启动() {
  window.__播放记录 = [];
  window.__词库请求数 = 0;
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


  // 输入
  $('#typed').addEventListener('keydown', (e) => {
    if (e.key !== 'Enter') return;
    const v = e.target.value.trim();
    if (!v) return;
    e.target.value = '';
    处理(v).catch((err) => {
      记错误('输入处理', err, { text: v });
      toast('这句暂时处理不了，请换一句');
    });
  });


  // 试播手指动作

  // 对准手 / 跟随手
  $('#arrange').onclick = () => { 舞台?.对准左手?.(); toast('镜头对准左手'); };
  $('#follow').onchange = (e) => { if (舞台) 舞台.autoFollow = e.target.checked; };


  // 按住说话（浏览器语音识别）
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  const talk = document.getElementById('talk');
  if (talk) {
    if (SR) {
      let rec = null;
      talk.onclick = () => {
        if (rec) { rec.stop(); rec = null; talk.textContent = '按住说话'; return; }
        rec = new SR();
        rec.lang = 'zh-CN';
        rec.interimResults = false;
        rec.onresult = (e) => {
          const t = e.results[0][0].transcript;
          if (t) 处理(t).catch((err) => 记错误('语音输入处理', err, { text: t }));
        };
        rec.onend = () => { rec = null; talk.textContent = '按住说话'; };
        rec.onerror = () => toast('没听清，试试打字或自选词');
        rec.start();
        talk.textContent = '正在听…点一下结束';
      };
    } else {
      talk.onclick = () => toast('这个浏览器不支持语音识别，请用输入框');
    }
  }

  // 上报缺词
  const report = document.getElementById('report');
  if (report) {
    report.onclick = () => {
      const t = (document.getElementById('subtitle') || {}).textContent || '';
      try {
        const arr = JSON.parse(localStorage.getItem('missingReports') || '[]');
        arr.push({ text: t, at: new Date().toISOString() });
        localStorage.setItem('missingReports', JSON.stringify(arr));
      } catch (e) {}
      toast('已记录缺词：' + t);
    };
  }

  // 试播手指动作
  const testClip = document.getElementById('testClip');
  if (testClip) {
    testClip.onclick = () => { 舞台?.playTestClip(); toast('试播手指开合'); };
  }

  await Promise.all([读数据(), 加载真词库()]);
  // T2：真实词库 → 自选词分组下拉（失败自动回退旧列表）
  await 填充自选词().catch((e) => console.warn('[T2] 自选词填充失败', e?.message || e));
  await 启动舞台();
  适配一屏();
  [80, 300, 800, 1600].forEach((ms) => setTimeout(适配一屏, ms));
  [400, 1200, 2400].forEach((ms) => setTimeout(取景适配, ms));
}

启动().catch((e) => {
  console.error(e);
  toast('启动失败：' + (e?.message || e));
  window.__ready = true;
});
