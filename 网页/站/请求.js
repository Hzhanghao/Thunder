/* 惊蛰 · 统一网络入口与错误收集（T5 容错）
   两页共用一个安全入口 safeFetchJson(url, 超时ms)：
   - 超时默认 8000ms（AbortController），超时/网络错误/HTTP 非 2xx/JSON 解析失败都不抛异常，返回 null；
   - 所有被捕获的错误推进 window.__nightErrors（数组，验收时直接读长度）；
   - 测试开关：?broken=1 → 词库拿到「words 不是数组」的坏数据；?broken=parse → 词库 JSON 解析失败。
     开关只影响词库，默认关闭，保留在代码里方便复验回退。 */

export const 超时默认 = 8000;

if (!Array.isArray(globalThis.__nightErrors)) globalThis.__nightErrors = [];

/** 记录一条已捕获的错误（含来源/消息/url/时间），返回该条目 */
export function 记错误(来源, 错误, 附加 = {}) {
  const 消息 = String(
    (错误 && (错误.message || 错误.reason?.message || 错误.reason)) || 错误 || '未知错误'
  );
  const 条目 = {
    时间: new Date().toISOString(),
    来源: String(来源 || '未知'),
    消息,
    ...附加,
  };
  globalThis.__nightErrors.push(条目);
  try {
    console.warn('[T5] 已捕获错误', 条目.来源, 消息, 附加.url || '');
  } catch { /* 控制台不可用也不影响主流程 */ }
  return 条目;
}

/** 统一取 JSON：超时 8s；任何失败都返回 null 并记进 __nightErrors，调用方只管回退 */
export async function safeFetchJson(url, 超时ms = 超时默认) {
  const 上限 = Math.max(1, Number(超时ms) || 超时默认);
  const 有控制器 = typeof AbortController === 'function';
  const 控制器 = 有控制器 ? new AbortController() : null;
  const 计时 = setTimeout(() => {
    try { 控制器?.abort(); } catch { /* 已结束 */ }
  }, 上限);
  try {
    const r = await fetch(url, 控制器 ? { signal: 控制器.signal, cache: 'no-store' } : { cache: 'no-store' });
    if (!r || !r.ok) {
      记错误('请求失败', new Error('HTTP ' + (r && r.status)), { url, 状态: r && r.status });
      return null;
    }
    try {
      return await r.json();
    } catch (e) {
      记错误('JSON 解析失败', e, { url });
      return null;
    }
  } catch (e) {
    记错误(e?.name === 'AbortError' ? '请求超时' : '网络错误', e, { url, 超时ms: 上限 });
    return null;
  } finally {
    clearTimeout(计时);
  }
}

/** 读取测试开关（?broken=1 / ?broken=parse），默认返回 ''（关闭） */
export function 坏词库开关() {
  try {
    return String(new URLSearchParams(location.search).get('broken') || '');
  } catch {
    return '';
  }
}

/** 测试开关打开时返回一个坏词库文档；未打开返回 undefined（调用方照常走真实网络） */
export async function 取测试坏词库() {
  const 开关 = 坏词库开关();
  if (!开关) return undefined;
  if (开关 === 'parse') {
    // 走一遍真实的「JSON 解析失败」路径：data URL 返回非法 JSON
    await safeFetchJson('data:application/json,%7B%22words%22%3A%5B', 超时默认);
    return null;
  }
  return { words: '不是数组', categories: [] };
}

/* 兜底：页面里没被 try/catch 接住的异常也进 __nightErrors，验收时「为空」即代表无未捕获异常 */
if (typeof addEventListener === 'function') {
  addEventListener('error', (e) => {
    记错误('未捕获异常', e.error || e.message, { 文件: e.filename, 行: e.lineno });
  });
  addEventListener('unhandledrejection', (e) => {
    记错误('未处理 Promise 拒绝', e.reason);
  });
}

/* 浏览器控制台/验收脚本直接可用：window.safeFetchJson(url, 8000) */
if (typeof window !== 'undefined') window.safeFetchJson = safeFetchJson;
