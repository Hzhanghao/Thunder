// 词库分词：正向/反向最大匹配，供「手语演示」和「词库手语」共用
// 数据来自 句库/词库/手语词库.json（手语翻译官 APK 提取）

export const FUNC_WORDS = new Set('的了着过吗呢吧啊呀嘛哦嗯咯啦呗');
export const DIGITS = { '0': '零', '1': '一', '2': '二', '3': '三', '4': '四', '5': '五', '6': '六', '7': '七', '8': '八', '9': '九' };

// 用户确认的单字绑定：单字缺词时，直接借用整词的 3D 打法
export const CHAR_ALIASES = {
  '原': '原本',
  '神': '神明',
  '启': '启动',
  '几': '什么',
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
  return { byWord, maxLen, stats: data.stats || {} };
}

function wordToken(chars, start, hit) {
  return {
    kind: 'word',
    text: chars.slice(start, start + hit.L).map((c) => c.o).join(''),
    word: hit.key,
    entries: hit.arr,
    entry: hit.arr[0],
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
      for (let L = Math.min(lib.maxLen, chars.length - i); L >= 1; L--) {
        const key = chars.slice(i, i + L).map((c) => c.n).join('');
        const arr = lib.byWord.get(key);
        if (arr) { hit = { key, arr, L }; break; }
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
    for (let L = Math.min(lib.maxLen, i + 1); L >= 1; L--) {
      const key = chars.slice(i - L + 1, i + 1).map((c) => c.n).join('');
      const arr = lib.byWord.get(key);
      if (arr) { hit = { key, arr, L }; break; }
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
  const raw = better(f, b);
  const tokens = raw.map((t) => {
    if (t.kind !== 'miss') return t;
    const target = CHAR_ALIASES[t.text];
    if (!target) return t;
    const arr = lib.byWord.get(target);
    if (!arr || !arr.length) return t;
    return {
      kind: 'word',
      text: t.text,
      word: target,
      entries: arr,
      entry: arr[0],
      alias: true,
      matchLen: t.text.length,
    };
  });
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
