// 词库分词：正向/反向最大匹配，供「手语演示」和「词库手语」共用
import { SINGLE_CHAR_BINDINGS } from './单字绑定.js?v=2';
// 数据来自 句库/词库/手语词库.json（手语应用 APK 提取）

export const FUNC_WORDS = new Set('的了着过吗呢吧啊呀嘛哦嗯咯啦呗');
export const DIGITS = { '0': '零', '1': '一', '2': '二', '3': '三', '4': '四', '5': '五', '6': '六', '7': '七', '8': '八', '9': '九' };

// 用户确认的单字绑定：单字缺词时，直接借用整词的 3D 打法
export const CHAR_ALIASES = {
  '原': '原本',
  '神': '神明',
  '启': '启动',
  '几': '什么',
};

// 用户确认的整词绑定
export const WORD_ALIASES = {
  '母亲': '妈妈',
  '术': '技艺',
  '武': '武术',
  '对': '对着',
};

// 缺词时自动借用的近义/相关整词（第一个存在的目标生效）
export const AUTO_ALIASES = {
  '老婆': ['爱人'], '老板': ['领导', '经理'], '前': ['前面'], '停': ['停止'],
  '台风': ['刮风'], '帮忙': ['帮助'], '报警': ['警察'], '急救': ['医院', '医生'],
  '火警': ['警察'], '头疼': ['感冒', '难受'], '头痛': ['感冒', '难受'],
  '痛': ['难受'], '疼': ['难受'], '病': ['感冒', '医院'],
  '受伤': ['医院', '医生'], '流血': ['医院', '医生'], '体检': ['医院', '医生'],
  '消毒': ['干净'], '退货': ['换'], '尺码': ['号码'], '市场': ['超市', '商店'],
  '项目': ['工作'], '文件': ['纸'], '邮件': ['电子邮件'], '视频': ['电影', '照片'],
  '面试': ['工作', '考试'], '简历': ['经历', '介绍'], '耳机': ['手机', '声音'],
  '登录': ['密码'], 'Wi-Fi': ['网络'], 'wifi': ['网络'], '拍照': ['照片'], '语音': ['声音'],
  '微信': ['手机', '短信'], '难过': ['伤心', '难受'], '生气': ['脾气'],
  '困': ['累', '睡觉'], '怎么': ['怎么样'], '回': ['回家'], '睡': ['睡觉'],
  '帮': ['帮助'], '学': ['学习'], '教': ['教室'], '写': ['写字'], '读': ['阅读'],
  '开': ['开始', '开车'], '关': ['关系', '关心'], '住': ['居住'],
  '接': ['接受', '接待'], '恭喜': ['高兴'], '保重': ['照顾'],
  '馒头': ['包子'], '可乐': ['饮料'], '导航': ['地图'], '迷路': ['地图'],
  '救命': ['帮助', '医生', '警察'], '扫码': ['手机'], '付款': ['钱'],
  '现金': ['钱'], '微信支付': ['手机'], '支付宝': ['手机'], '名字': ['姓名'],
  '路': ['道路'], '新年': ['春节'], '银行卡': ['钱', '号码'],
  '手机号': ['电话', '号码'], '岁': ['年龄'], '视频通话': ['电话'],
};

export function normalizeChars(text) {
  const out = [];
  for (const ch of String(text || '').normalize('NFKC')) {
    if (/[㐀-鿿]/.test(ch)) out.push({ n: ch, o: ch });
    else if (/[0-9]/.test(ch)) out.push({ n: DIGITS[ch], o: ch });
    else if (/[a-zA-Z]/.test(ch)) out.push({ n: ch.toLowerCase(), o: ch });
  }
  return out;
}

export function uniqueByVideo(arr) {
  const seen = new Set();
  const out = [];
  for (const w of arr) {
    if (seen.has(w.video)) continue;
    seen.add(w.video);
    out.push(w);
  }
  return out;
}

function buildAliasMap(byWord) {
  const map = new Map();
  const put = (key, target, kind) => {
    if (!key || !target || byWord.has(key)) return;
    if (!byWord.get(target)?.length) return;
    if (!map.has(key)) map.set(key, { target, kind });
  };
  for (const [key, target] of Object.entries(CHAR_ALIASES)) put(key, target, 'explicit');
  for (const [key, target] of Object.entries(WORD_ALIASES)) put(key, target, 'explicit');
  for (const [key, targets] of Object.entries(AUTO_ALIASES)) {
    const target = (targets || []).find((t) => byWord.get(t)?.length);
    if (target) put(key, target, 'auto');
  }
  for (const [key, target] of Object.entries(SINGLE_CHAR_BINDINGS)) {
    if (byWord.has(key) || !byWord.get(target)?.length) continue;
    const existing = map.get(key);
    if (existing && existing.kind !== 'auto') continue;
    map.set(key, { target, kind: 'auto' });
  }
  const aliasMaxLen = Math.max(0, ...Array.from(map.keys(), (k) => k.length));
  return { map, aliasMaxLen };
}

export function buildWordLib(data, { skipUnavailable = true } = {}) {
  const byWord = new Map();
  for (const w of data.words || []) {
    if (skipUnavailable && w.available === false) continue;
    if (!byWord.has(w.word)) byWord.set(w.word, []);
    byWord.get(w.word).push(w);
  }
  for (const arr of byWord.values()) {
    arr.sort((a, b) => ((b.source === '补充词' ? 1 : 0) - (a.source === '补充词' ? 1 : 0)) || a.variant - b.variant);
    const uniq = uniqueByVideo(arr);
    arr.length = 0;
    arr.push(...uniq);
  }
  const maxLen = Math.max(1, ...Array.from(byWord.keys(), (w) => w.length));
  const aliases = buildAliasMap(byWord);
  return { byWord, maxLen, aliasMap: aliases.map, aliasMaxLen: aliases.aliasMaxLen, stats: data.stats || {} };
}

function wordToken(chars, start, hit) {
  const isAlias = hit.kind && hit.kind !== 'word';
  return {
    kind: 'word',
    text: chars.slice(start, start + hit.L).map((c) => c.o).join(''),
    word: hit.target || hit.key,
    entries: hit.arr,
    entry: hit.arr[0],
    ...(isAlias ? { alias: true, aliasKind: hit.kind, matchLen: hit.L } : {}),
  };
}

function missToken(c) {
  return {
    kind: FUNC_WORDS.has(c.n) ? 'func' : 'miss',
    text: c.o,
    word: c.n,
    entries: null,
    entry: null,
  };
}

function greedy(chars, lib, reverse) {
  const tokens = [];
  if (!reverse) {
    let i = 0;
    while (i < chars.length) {
      let hit = null;
      const maxL = Math.min(Math.max(lib.maxLen, lib.aliasMaxLen || 0), chars.length - i);
      for (let L = maxL; L >= 1; L--) {
        const key = chars.slice(i, i + L).map((c) => c.n).join('');
        const arr = lib.byWord.get(key);
        if (arr) { hit = { key, arr, L, kind: 'word' }; break; }
        const al = lib.aliasMap?.get(key);
        const alArr = al && lib.byWord.get(al.target);
        if (alArr) { hit = { key, arr: alArr, L, kind: al.kind, target: al.target }; break; }
      }
      if (hit) {
        tokens.push(wordToken(chars, i, hit));
        i += hit.L;
      } else {
        tokens.push(missToken(chars[i]));
        i += 1;
      }
    }
    return tokens;
  }
  let i = chars.length - 1;
  const rev = [];
  while (i >= 0) {
    let hit = null;
    const maxL = Math.min(Math.max(lib.maxLen, lib.aliasMaxLen || 0), i + 1);
    for (let L = maxL; L >= 1; L--) {
      const key = chars.slice(i - L + 1, i + 1).map((c) => c.n).join('');
      const arr = lib.byWord.get(key);
      if (arr) { hit = { key, arr, L, kind: 'word' }; break; }
      const al = lib.aliasMap?.get(key);
      const alArr = al && lib.byWord.get(al.target);
      if (alArr) { hit = { key, arr: alArr, L, kind: al.kind, target: al.target }; break; }
    }
    if (hit) {
      rev.push(wordToken(chars, i - hit.L + 1, hit));
      i -= hit.L;
    } else {
      rev.push(missToken(chars[i]));
      i -= 1;
    }
  }
  return rev.reverse();
}

function metrics(tokens) {
  let matched = 0;
  let missing = 0;
  let words = 0;
  let singles = 0;
  for (const t of tokens) {
    if (t.kind === 'word') {
      matched += t.matchLen || t.word.length;
      words += 1;
      if (t.word.length === 1) singles += 1;
    } else if (t.kind === 'miss') {
      missing += 1;
    }
  }
  return {
    matched,
    missing,
    words,
    singles,
    coverage: matched + missing ? matched / (matched + missing) : 0,
  };
}

function better(a, b) {
  const ma = metrics(a);
  const mb = metrics(b);
  if (ma.matched !== mb.matched) return ma.matched > mb.matched ? a : b;
  if (ma.singles !== mb.singles) return ma.singles < mb.singles ? a : b;
  if (ma.words !== mb.words) return ma.words < mb.words ? a : b;
  return a;
}

/** @returns {{tokens:Array, matched:number, missing:number, words:number, singles:number, coverage:number, text:string}} */
export function segmentText(text, lib) {
  const chars = normalizeChars(text);
  if (!chars.length) return { tokens: [], text: String(text || ''), ...metrics([]) };
  const f = greedy(chars, lib, false);
  const b = greedy(chars, lib, true);
  const tokens = better(f, b);
  return { tokens, text: String(text || ''), ...metrics(tokens) };
}

export function segmentLabel(seg) {
  return seg.tokens
    .map((t) => (t.kind === 'word' ? (t.alias ? `${t.text}→${t.word}` : t.word) : t.kind === 'func' ? `(${t.text})` : `[${t.text}]`))
    .join(' / ');
}


export const CHAR_SYNONYMS = {
  '加': ['增加', '参加', '加班'],
  '原': ['原来', '原因', '原谅'],
  '动': ['动作', '运动', '活动', '感动', '激动', '动物'],
  '几': ['多少'],
  '启': ['开始'],
};

/** 单字缺词时，找可替代的词：先找包含该字的词，再找同义/近义词。 */
export function relatedWords(ch, lib, limit = 6) {
  const out = [];
  const seen = new Set();
  for (const [word, arr] of lib.byWord) {
    if (word.length > 1 && word.includes(ch) && !seen.has(word)) {
      out.push({ word, entry: arr[0], kind: 'related' });
      seen.add(word);
      if (out.length >= limit) return out;
    }
  }
  for (const syn of CHAR_SYNONYMS[ch] || []) {
    const arr = lib.byWord.get(syn);
    if (arr && !seen.has(syn)) {
      out.push({ word: syn, entry: arr[0], kind: 'synonym' });
      seen.add(syn);
      if (out.length >= limit) return out;
    }
  }
  return out;
}

/** 把用户补充词合并进主词库（不修改 APK 生成的原始文件） */
export function mergeSupplement(main, supp) {
  const extra = (supp && supp.words) || [];
  if (!extra.length) return main;
  const byKey = new Map();
  for (const w of main.words || []) byKey.set(w.word + '|' + w.video, w);
  for (const w of extra) byKey.set(w.word + '|' + w.video, w);
  const words = [...byKey.values()];

  const catMap = new Map((main.categories || []).map((c) => [c.key, { ...c, count: 0 }]));
  for (const w of words) {
    for (const c of w.categories || []) {
      if (!catMap.has(c)) catMap.set(c, { key: c, name: c, count: 0, referencedInApp: false });
    }
  }
  for (const w of words) {
    for (const c of w.categories || []) {
      const hit = catMap.get(c);
      if (hit) hit.count += 1;
    }
  }
  const categories = [...catMap.values()];
  const stats = {
    ...main.stats,
    entries: words.length,
    uniqueWords: new Set(words.map((w) => w.word)).size,
    uniqueVideos: new Set(words.map((w) => w.video)).size,
    availableVideos: new Set(words.filter((w) => w.available !== false).map((w) => w.video)).size,
    clips3d: new Set(words.filter((w) => w.has3d).map((w) => w.video)).size,
    supplement: extra.length,
  };
  return { ...main, words, categories, stats };
}
