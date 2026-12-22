import { chromium } from 'playwright-core';
const EDGE = 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
const browser = await chromium.launch({ executablePath: EDGE, headless: true, args: ['--enable-unsafe-swiftshader','--use-angle=swiftshader','--ignore-gpu-blocklist','--enable-webgl'] });
const ctx = await browser.newContext({ viewport: { width: 1000, height: 900 } });
const page = await ctx.newPage();
const logs=[]; page.on('console', m => logs.push(m.type()+': '+m.text().slice(0,140)));
const resps=[]; page.on('response', r => { if (decodeURI(r.url()).includes('user_ta')) resps.push(r.status()+' '+decodeURI(r.url()).split('/').pop()); });
await page.goto('https://jingzhe-sign.pages.dev/%E7%BD%91%E9%A1%B5/%E7%AB%99/' + encodeURI('学习.html'), { waitUntil: 'domcontentloaded', timeout: 60000 });
await page.waitForFunction(() => window.__ready === true || window.__err, null, { timeout: 180000 });
for (let i=0;i<40;i++){ if (await page.evaluate(()=> (window.__简单词表||[]).some(w=>w.word==='塔'))) break; await page.waitForTimeout(250); }
await page.evaluate(() => window.__learnSelect('塔'));
await page.waitForTimeout(4000);
console.log('state', JSON.stringify(await page.evaluate(() => ({ n: window.__简单词表?.length, word: window.__learnLastWord, clip: window.__learnLastClip, fix: window.__stage.motionFixInfo?.(), toast: document.getElementById('toast')?.textContent }))));
console.log('resps', JSON.stringify(resps));
console.log('logs', JSON.stringify(logs.filter(x=>x.includes('学习')||x.includes('失败')).slice(-6)));
await browser.close();
