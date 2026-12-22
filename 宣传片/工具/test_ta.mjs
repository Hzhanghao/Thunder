import { chromium } from 'playwright-core';
const EDGE = 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
const live = process.argv.includes('--live');
const BASE = live ? 'https://jingzhe-sign.pages.dev/%E7%BD%91%E9%A1%B5/%E7%AB%99/' : 'http://127.0.0.1:8790/' + encodeURI('网页/站/');
const browser = await chromium.launch({ executablePath: EDGE, headless: true, args: ['--enable-unsafe-swiftshader','--use-angle=swiftshader','--ignore-gpu-blocklist','--enable-webgl','--hide-scrollbars'] });
const ctx = await browser.newContext({ viewport: { width: 1000, height: 900 }, deviceScaleFactor: 1 });
const errs = []; const tag = live ? 'live' : 'local';
{
  const page = await ctx.newPage();
  page.on('pageerror', e => errs.push('learn:' + String(e).slice(0,160)));
  page.on('console', m => { if (m.type() === 'error' && !m.text().includes('404')) errs.push('learn:' + m.text().slice(0,160)); });
  await page.goto(BASE + encodeURI('学习.html'), { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForFunction(() => window.__ready === true || window.__err, null, { timeout: 180000 });
  for (let i = 0; i < 40; i++) { if (await page.evaluate(() => (window.__简单词表||[]).some(w => w.word === '塔'))) break; await page.waitForTimeout(250); }
  const info = await page.evaluate(() => ({ total: (window.__简单词表 || []).length, has: (window.__简单词表 || []).some(w => w.word === '塔') }));
  await page.evaluate(() => window.__learnSelect('塔'));
  await page.waitForTimeout(2200);
  const st = await page.evaluate(() => ({ word: window.__learnLastWord, clip: window.__learnLastClip, hint: document.getElementById('词提示')?.textContent, fix: window.__stage.motionFixInfo?.() }));
  await page.screenshot({ path: `C:/Users/seabot/Desktop/SEU AIC/塔词条-诊断/learn-${tag}.png` });
  console.log('LEARN', JSON.stringify({ info, st }));
  await page.close();
}
{
  const page = await ctx.newPage();
  page.on('pageerror', e => errs.push('demo:' + String(e).slice(0,160)));
  page.on('console', m => { if (m.type() === 'error' && !m.text().includes('404')) errs.push('demo:' + m.text().slice(0,160)); });
  await page.goto(BASE + encodeURI('演示.html'), { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForFunction(() => window.__ready === true || window.__err, null, { timeout: 180000 });
  await page.waitForTimeout(1500);
  await page.fill('#typed', '塔');
  await page.press('#typed', 'Enter');
  await page.waitForTimeout(3600);
  const st = await page.evaluate(() => ({ has: window.__词库?.byWord?.has('塔'), played: window.__播放列表, seg: window.__上次分词, fix: window.__stage.motionFixInfo?.(), toast: document.getElementById('toast')?.textContent }));
  await page.screenshot({ path: `C:/Users/seabot/Desktop/SEU AIC/塔词条-诊断/demo-${tag}.png` });
  console.log('DEMO', JSON.stringify(st));
  await page.close();
}
console.log('ERRS', JSON.stringify(errs));
await browser.close();
