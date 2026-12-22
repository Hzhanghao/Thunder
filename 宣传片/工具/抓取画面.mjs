// 用本机 Edge（经 playwright-core 驱动）抓取「惊蛰」网站的三维手语画面
// 用法：node 抓取画面.mjs test   → 抓一张演示页整页截图
//       node 抓取画面.mjs capture → 抓一组去背景的女皇手语帧（10fps）
import { chromium } from 'playwright-core';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '..');
const THUNDER = path.resolve(ROOT, '..');
const EDGE = 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
const BASE = 'http://localhost:8000/%E7%BD%91%E9%A1%B5/%E7%AB%99/';
const mode = process.argv[2] || 'test';

const browser = await chromium.launch({
  executablePath: EDGE,
  headless: true,
  args: ['--enable-unsafe-swiftshader', '--use-angle=swiftshader', '--ignore-gpu-blocklist', '--enable-webgl', '--hide-scrollbars'],
});
const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
await ctx.addInitScript(() => {
  try { localStorage.setItem('主题', 'dark'); localStorage.setItem('语言', 'zh'); } catch (e) {}
});
const page = await ctx.newPage();
page.on('console', (m) => { const t = m.text(); if (!t.includes('[vite]')) console.log('[console]', m.type(), t.slice(0, 200)); });
page.on('pageerror', (e) => console.log('[pageerror]', e.message));

console.log('打开演示页…');
await page.goto(BASE + '%E6%BC%94%E7%A4%BA.html', { waitUntil: 'domcontentloaded', timeout: 60000 });
try {
  await page.waitForFunction(() => window.__ready === true || window.__err, null, { timeout: 180000 });
} catch (e) {
  console.log('等待舞台超时', e.message);
  await page.screenshot({ path: path.join(ROOT, '预览', '演示页-超时.png') });
  await browser.close();
  process.exit(1);
}
console.log('舞台状态', await page.evaluate(() => ({ ready: window.__ready, err: window.__err || null })));
await page.waitForTimeout(1500);

if (mode === 'test') {
  await page.screenshot({ path: path.join(ROOT, '预览', '演示页-测试.png') });
  console.log('已截图 预览/演示页-测试.png');
  await browser.close();
  process.exit(0);
}

// 演示页整页截图（带界面，用于现实段落里的平板/屏幕镜头）
await page.evaluate(() => window.__处理('你好'));
await page.waitForTimeout(700);
fs.mkdirSync(path.join(ROOT, '素材'), { recursive: true });
await page.screenshot({ path: path.join(ROOT, '素材', '演示页截图.png') });
console.log('已截图 素材/演示页截图.png');

// ---------- capture：只保留舞台，深色背景，逐帧截图 ----------
await page.evaluate(() => {
  const st = document.querySelector('#stage');
  st.querySelectorAll('.player, .stage-tools, .stage-badge, .stage-skeleton').forEach((el) => (el.style.display = 'none'));
  document.body.innerHTML = '';
  document.body.style.cssText = 'margin:0;background:#070c1c;overflow:hidden';
  document.body.appendChild(st);
  // demo.js 里无保护地访问这些节点，补上隐藏占位
  document.body.insertAdjacentHTML('beforeend',
    '<button id="playBtn" style="display:none"></button><div id="pfill" style="display:none"></div>' +
    '<span id="ptime" style="display:none"></span><div id="toast" style="display:none"></div>' +
    '<div id="subtitle" style="display:none"></div>');
  st.style.cssText = 'position:fixed;inset:0;width:100vw;height:100vh;margin:0;max-width:none;border-radius:0;background:transparent;';
});
await page.waitForTimeout(400);

const outDir = path.join(ROOT, '素材', '女皇');
fs.mkdirSync(outDir, { recursive: true });
for (const f of fs.readdirSync(outDir)) if (f.endsWith('.png')) fs.unlinkSync(path.join(outDir, f));

const FPS_CAP = 10;
const DUR = 7.6;
const total = Math.round(FPS_CAP * DUR);
const t0 = Date.now();
for (let i = 0; i < total; i++) {
  const target = t0 + (i * 1000) / FPS_CAP;
  const wait = target - Date.now();
  if (wait > 0) await page.waitForTimeout(wait);
  if (i === 0) await page.evaluate(() => window.__处理('你好'));
  if (i === Math.round(FPS_CAP * 4.2)) await page.evaluate(() => window.__处理('谢谢'));
  await page.screenshot({ path: path.join(outDir, `f_${String(i).padStart(4, '0')}.png`), type: 'png' });
  if (i % 10 === 0) console.log('frame', i, '/', total, '分词', await page.evaluate(() => (window.__上次分词 || {}).词条));
}
fs.writeFileSync(path.join(outDir, 'meta.json'), JSON.stringify({ fps: FPS_CAP, duration: DUR }));
console.log('抓取完成', total, '帧 →', outDir);
await browser.close();
