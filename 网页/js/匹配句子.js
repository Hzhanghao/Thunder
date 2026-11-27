// 句库匹配：和 pipeline/match.py 的算法保持一致，改一边记得改另一边
//
// 评分顺序（取最高）：
//   1.00 完全一致
//   0.95 完全命中别名
//   0.88 输入里包含了某条整句/别名（≥3 字），如「我叫王芳」包含「我叫」
//   其余 关键词覆盖率*0.55 + 字符二元组 Dice*0.45
// 低于 threshold 一律判「这句我还不会」——宁可不匹配，也不硬凑。

const PUNCT = /[\s，。！？、；：,.!?;:"'“”‘’（）()《》\[\]…—~·_]+/g;
const BLANK = /_+/g;

export const DEFAULT_THRESHOLD = 0.5;

export function norm(s) {
  return (s || '').replace(PUNCT, '').toLowerCase();
}

function bigrams(s) {
  s = norm(s);
  if (s.length < 2) return new Set(s ? [s] : []);
  const out = new Set();
  for (let i = 0; i < s.length - 1; i++) out.add(s.slice(i, i + 2));
  return out;
}

function dice(a, b) {
  const A = bigrams(a), B = bigrams(b);
  if (!A.size || !B.size) return 0;
  let inter = 0;
  for (const g of A) if (B.has(g)) inter++;
  return (2 * inter) / (A.size + B.size);
}

function coverage(text, keywords) {
  if (!keywords || !keywords.length) return 0;
  const t = norm(text);
  let hit = 0;
  for (const k of keywords) if (k && t.includes(norm(k))) hit++;
  return hit / keywords.length;
}

export function scoreOf(text, item) {
  const t = norm(text);
  const s = norm(item.text);
  if (t && t === s) return 1;
  for (const a of item.aliases || []) if (t && t === norm(a)) return 0.95;

  // 包含关系：「我叫王芳」包含「我叫」
  const cands = [item.text, ...(item.aliases || [])];
  for (const c of cands) {
    const n = norm(c).replace(BLANK, '');
    if (n.length >= 3 && t.includes(n)) return 0.88;
  }

  let d = dice(text, item.text);
  for (const a of item.aliases || []) d = Math.max(d, dice(text, a));

  const cov = coverage(text, item.keywords);
  const li = norm(text).length;
  const lc = Math.max(norm(item.text).length, 1);
  // 输入比候选长太多：说明候选只解释了输入的一小块，按长度比衰减
  const lenPenalty = li > lc * 2 ? Math.max(0.6, (lc * 2) / li) : 1;

  let score = (0.55 * cov + 0.45 * d) * lenPenalty;
  // 关键词几乎没命中的，直接封顶：防止「我们学校今年新开了三个专业」被配到「我学的是」
  if (cov < 0.34) score = Math.min(score, 0.45);
  return score;
}

export class Matcher {
  constructor(sentences, threshold = DEFAULT_THRESHOLD) {
    this.sentences = sentences;
    this.threshold = threshold;
  }

  /** @returns {{best: object|null, score: number, top: Array}} */
  match(text) {
    const scored = this.sentences
      .map((it) => ({ item: it, score: scoreOf(text, it) }))
      .sort((a, b) => b.score - a.score);
    const best = scored[0] || { item: null, score: 0 };
    return {
      best: best.score >= this.threshold ? best.item : null,
      score: best.score,
      top: scored.slice(0, 3),
    };
  }
}
