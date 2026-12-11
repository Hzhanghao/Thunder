/* 惊蛰 · 学习页真实词库数据层（T4）
   数据链路：句库/词库/手语词库.json（1419 词）
            → 句库/手语动作/clips/sign_language_word_<id>.json
            → 三维舞台.playClip(clip)
   本模块只负责数据：加载词库、建播放索引、按分类轮换取轮盘词、clip 内存缓存。
   不接触 DOM；失败一律抛错或返回 null，由页面兜底，便于单独用 node 做校验。 */

import { safeFetchJson, 记错误, 取测试坏词库 } from './请求.js';

export const 词库地址 = '../../句库/词库/手语词库.json';
export const 片段目录 = '../../句库/手语动作/clips/';
export const 轮盘上限 = 60;              // 轮盘一次取 60 个词（验收要求 40~80）
export const 回退词 = ['你好', '谢谢', '对不起', '再见', '请坐', '喝水', '吃饭', '帮助', '名字', '朋友'];

/* T5/T6 计数：词库真实请求次数、clip 真实请求次数、缓存命中次数（验收可读） */
let 词库加载次数 = 0;
let 片段请求数 = 0;
let 片段缓存命中数 = 0;

/** clip 文件名取 id 开头的纯数字段（变体后缀 00000825_1 / 00001220.1_2 都归到片段 00000825 / 00001220）；
    缺 id 或含其它非法字符返回 ''，调用方跳过该条，不抛异常 */
export function 片段编号(id) {
  const m = /^(\d{6,8})(?:[._]\d+)*$/.exec(String(id ?? '').trim());
  return m ? m[1] : '';
}

/** 词的主分类：优先第一个非 common 的分类（common,time → time），都没有就当 common */
export function 词的主分类(w) {
  const 类 = Array.isArray(w?.categories) ? w.categories.filter(Boolean) : [];
  return 类.find((c) => c !== 'common') || 类[0] || 'common';
}

/** 真实词库原始数组 → 播放索引 Map(词 → {id, word, duration, categories, pinyin})；只收 has3d。
    T5：缺 id / id 含非法字符的单条直接跳过（不抛异常），has3d:false 静默跳过。 */
export function 建词库索引(原始词们) {
  const 索引 = new Map();
  let 非法 = 0;
  for (const w of Array.isArray(原始词们) ? 原始词们 : []) {
    if (!w || typeof w !== 'object') { 非法++; continue; }
    const 词 = String(w.word || '').trim();
    const id = 片段编号(w.id);
    if (!词 || !id) {
      if (w.has3d === true) console.warn('[T5] 学习页跳过词条（缺 id / id 非法）：' + (词 || '(空词)'));
      非法++;
      continue;
    }
    if (w.has3d !== true) continue;
    const 旧 = 索引.get(词);
    const 条目 = {
      id,
      word: 词,
      duration: Number(w.duration) > 0 ? Number(w.duration) : 0,
      categories: Array.isArray(w.categories) ? w.categories.filter(Boolean) : [],
      pinyin: String(w.pinyin || ''),
    };
    // 同一个词有多个变体时保留先出现的一条；只有旧的没有时长才用新条目补
    if (!旧 || (!(旧.duration > 0) && 条目.duration > 0)) 索引.set(词, 条目);
  }
  if (非法) console.warn('[T5] 学习页词库跳过 ' + 非法 + ' 条（缺 id / id 非法 / 空词）');
  return 索引;
}

/** 拼音排序键：优先纯拼音字段，去掉声调符号和间隔点，保证不同环境排序稳定 */
function 拼音键(w) {
  return String(w.pinyin || w.pinyinRaw || w.word || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase();
}

/** 按分类轮换取样：has3d 过滤 → 按词去重 → 组内按拼音排序 → 组间按词库分类顺序 → 每轮各取一个。
    返回长度 ≤ 上限 的真实词数组（默认 60）。顺序只取决于词库内容，稳定可复现。 */
export function 取样轮盘词(原始词们, 分类顺序 = [], 上限 = 轮盘上限) {
  const 见过 = new Set();
  const 组表 = new Map();
  for (const w of Array.isArray(原始词们) ? 原始词们 : []) {
    if (!w || w.has3d !== true) continue;
    const 词 = String(w.word || '').trim();
    if (!词 || 见过.has(词)) continue;
    见过.add(词);
    const 类 = 词的主分类(w);
    if (!组表.has(类)) 组表.set(类, []);
    组表.get(类).push(w);
  }
  for (const 词们 of 组表.values()) {
    词们.sort((a, b) =>
      拼音键(a).localeCompare(拼音键(b), 'en') ||
      String(a.word).localeCompare(String(b.word), 'zh-Hans-CN')
    );
  }
  const 位次 = (类) => {
    const i = 分类顺序.indexOf(类);
    return i < 0 ? 999 : i;
  };
  const 组们 = [...组表.entries()].sort(
    (a, b) => 位次(a[0]) - 位次(b[0]) || String(a[0]).localeCompare(String(b[0]), 'en')
  );
  // 轮换：每一轮从每个分类各取一个（词少的分类先取完），直到凑满上限
  const 结果 = [];
  let 轮 = 0;
  while (结果.length < 上限) {
    let 本轮 = 0;
    for (const [, 词们] of 组们) {
      if (结果.length >= 上限) break;
      if (轮 < 词们.length) { 结果.push(词们[轮]); 本轮++; }
    }
    if (!本轮) break;
    轮++;
  }
  return 结果;
}

/** 加载词库文档：返回 { 列表, 分类顺序, 分类名 }；网络/超时/JSON 损坏/格式不对都抛错，由调用方回退。
    T5：默认走统一入口 safeFetchJson（超时 8s，错误进 window.__nightErrors）；测试可传自定义 取。
    ?broken=1 时故意拿坏词库（words 不是数组），?broken=parse 时走 JSON 解析失败，默认关闭。 */
export async function 加载词库(取 = null) {
  const 测试坏 = 取 ? undefined : await 取测试坏词库();
  let 文档;
  if (测试坏 !== undefined) {
    文档 = 测试坏;
  } else if (取) {
    词库加载次数++;
    const r = await 取(词库地址);
    if (!r || !r.ok) throw new Error('词库 HTTP ' + (r && r.status));
    文档 = await r.json();
  } else {
    词库加载次数++;
    文档 = await safeFetchJson(词库地址);
    if (!文档) throw new Error('词库加载失败（网络/超时/JSON）');
  }
  const 列表 = Array.isArray(文档) ? 文档 : (文档 && (文档.words || 文档['词'])) || [];
  if (!Array.isArray(列表) || !列表.length) {
    console.warn('[T5] 学习页词库格式异常（words 不是数组），回退旧词表');
    throw new Error('词库 words 不是数组/为空');
  }
  const 分类们 = 文档 && Array.isArray(文档.categories) ? 文档.categories : [];
  const 有效分类 = 分类们.filter((c) => c && c.key);
  return {
    列表,
    分类顺序: 有效分类.map((c) => c.key),
    分类名: new Map(有效分类.map((c) => [c.key, c.name || c.key])),
  };
}

/** 学习页启动数据：真实词库 → 索引 + 轮盘词。失败直接抛错交给页面回退。
    T6：页面重复调用时复用同一个 Promise，词库只加载一次。 */
let 轮盘数据加载中 = null;
export function 加载轮盘数据(取 = null) {
  if (取) return 加载轮盘数据一次(取);
  if (!轮盘数据加载中) 轮盘数据加载中 = 加载轮盘数据一次(null);
  return 轮盘数据加载中;
}

async function 加载轮盘数据一次(取) {
  const { 列表, 分类顺序, 分类名 } = await 加载词库(取);
  const 索引 = 建词库索引(列表);
  const 词们 = 取样轮盘词(列表, 分类顺序).map((w) => String(w.word || '').trim());
  return { 索引, 词们, 分类名 };
}

/* ---------- clip 缓存：同一个片段号只发一次请求，失败也缓存，避免反复 404 ---------- */
const 片段缓存 = new Map();

/** 取真实 clip（带缓存）。返回 clip 对象；不存在/损坏/网络失败返回 null，不抛异常。
    T5：id 非法直接跳过；404、JSON 解析失败、tracks 不是数组都记进 window.__nightErrors。 */
export function 取真实片段(编号, 取 = null) {
  const 号 = 片段编号(编号);
  if (!号) return Promise.resolve(null);
  if (片段缓存.has(号)) {
    片段缓存命中数++;
    return 片段缓存.get(号);
  }
  片段请求数++;
  const 请求 = (async () => {
    try {
      let clip = null;
      if (取) {
        const r = await 取(`${片段目录}sign_language_word_${号}.json`);
        if (!r || !r.ok) {
          console.warn('[T4] 片段不存在 sign_language_word_' + 号 + ' HTTP ' + (r && r.status));
          return null;
        }
        clip = await r.json();
      } else {
        clip = await safeFetchJson(`${片段目录}sign_language_word_${号}.json`);
        if (!clip) {
          console.warn('[T5] 片段不可用 sign_language_word_' + 号);
          return null;
        }
      }
      if (!Array.isArray(clip.tracks) || !clip.tracks.length) {
        console.warn('[T5] 片段 JSON 损坏（tracks 不是非空数组） sign_language_word_' + 号);
        记错误('片段损坏', new Error('tracks 不是非空数组'), { url: 'sign_language_word_' + 号 });
        return null;
      }
      return clip;
    } catch (e) {
      记错误('片段加载失败', e, { url: 'sign_language_word_' + 号 });
      console.warn('[T4] 片段加载失败 sign_language_word_' + 号, e?.message || e);
      return null;
    }
  })();
  片段缓存.set(号, 请求);
  return 请求;
}

/** 验收/调试用：当前缓存的片段数 */
export function 片段缓存大小() {
  return 片段缓存.size;
}

/** 验收/调试用：请求/命中/词库加载次数（T6 数据） */
export function 片段统计() {
  return {
    requests: 片段请求数,
    cacheHits: 片段缓存命中数,
    cached: 片段缓存.size,
    wordLoads: 词库加载次数,
  };
}

/** 测试用：清空片段缓存 */
export function 清空片段缓存() {
  片段缓存.clear();
}
