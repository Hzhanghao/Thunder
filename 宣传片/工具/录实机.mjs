// 用本机 Edge 无头模式对「惊蛰」网站做真实录屏（CDP Page.startScreencast）
// 用法：node 录实机.mjs home | demo | learn
import { chromium } from 'playwright-core';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '..');
const EDGE = 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
const BASE = 'http://localhost:8000/%E7%BD%91%E9%A1%B5/%E7%AB%99/';
const mode = process.argv[2] || 'home';

const browser = await chromium.launch({
  executablePath: EDGE,
  headless: true,
  args: ['--enable-unsafe-swiftshader', '--use-angle=swiftshader', '--ignore-gpu-blocklist', '--enable-webgl', '--hide-scrollbars'],
});
const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
await ctx.addInitScript(() => {
  try { localStorage.setItem('主题', 'dark'); localStorage.setItem('惊蛰-主题', 'dark'); localStorage.setItem('语言', 'zh'); localStorage.setItem('惊蛰-语言', 'zh'); localStorage.setItem('字号', 'normal'); } catch (e) {}
});
const page = await ctx.newPage();
page.on('pageerror', (e) => console.log('[pageerror]', e.message));

const outDir = path.join(ROOT, '素材', '实机', mode);
fs.rmSync(outDir, { recursive: true, force: true });
fs.mkdirSync(outDir, { recursive: true });

const client = await ctx.newCDPSession(page);
const times = [];
let n = 0;
let recording = false;
client.on('Page.screencastFrame', async (ev) => {
  try {
    if (recording) {
      fs.writeFileSync(path.join(outDir, `f_${String(n).padStart(5, '0')}.jpg`), Buffer.from(ev.data, 'base64'));
      times.push(ev.metadata.timestamp);
      n++;
    }
    await client.send('Page.screencastFrameAck', { sessionId: ev.sessionId }).catch(() => {});
  } catch (e) { /* ignore */ }
});

async function startRec() {
  recording = true;
  await client.send('Page.startScreencast', { format: 'jpeg', quality: 92, maxWidth: 1920, maxHeight: 1080, everyNthFrame: 1 });
}
async function stopRec() {
  await client.send('Page.stopScreencast');
  recording = false;
  fs.writeFileSync(path.join(outDir, 'meta.json'), JSON.stringify({ frames: n, timestamps: times, start: times[0] || 0 }));
  console.log(`[${mode}] 录制完成 ${n} 帧，时长 ${(times.length > 1 ? times[times.length - 1] - times[0] : 0).toFixed(1)}s → ${outDir}`);
}
const sleep = (ms) => page.waitForTimeout(ms);

if (mode === 'home') {
  console.log('打开首页…');
  await page.goto(BASE + 'index.html', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await sleep(2600);
  await startRec();
  await sleep(2800);                                  // 开屏：闪电 + 惊蛰
  await page.keyboard.press('Enter');                 // 进站
  await sleep(2600);
  await page.mouse.move(960, 600);
  await sleep(400);
  for (const [sel, wait] of [['#entries', 2300], ['#about', 4200], ['.abilities', 2400], ['.stats', 3000], ['#about-us', 1800]]) {
    await page.evaluate((s) => document.querySelector(s)?.scrollIntoView({ behavior: 'smooth', block: 'start' }), sel);
    await sleep(wait);
  }
  await sleep(600);
  await stopRec();
} else if (mode === 'demo') {
  console.log('打开展示页…');
  await page.goto(BASE + '%E6%BC%94%E7%A4%BA.html', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForFunction(() => window.__ready === true || window.__err, null, { timeout: 180000 });
  console.log('舞台就绪', await page.evaluate(() => ({ ready: window.__ready, err: window.__err || null })));
  await sleep(1200);
  await startRec();
  await sleep(1200);
  await page.click('#typed');
  await sleep(500);
  for (const ch of '你好，谢谢') {
    await page.keyboard.insertText(ch);
    await sleep(220);
  }
  await sleep(500);
  await page.keyboard.press('Enter');
  await sleep(8500);
  await stopRec();
} else if (mode === 'learn') {
  console.log('打开学习页…');
  await page.goto(BASE + '%E5%AD%A6%E4%B9%A0.html', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForFunction(() => window.__ready === true, null, { timeout: 180000 });
  await sleep(1500);
  await startRec();
  await sleep(1500);
  const box = await page.evaluate(() => { const r = document.querySelector('#wheel').getBoundingClientRect(); return { x: r.x + r.width / 2, y: r.y + r.height / 2 }; });
  await page.mouse.move(box.x, box.y);
  await sleep(300);
  await page.mouse.wheel(0, 380);
  await sleep(1500);
  await page.mouse.wheel(0, 380);
  await sleep(1600);
  await page.click('#播放词');
  await sleep(5200);
  await stopRec();
}
await browser.close();
