/* 惊蛰 · 给全站标题挂上「技术感悬停」画布
   复用 tech-text.js 的 技术字；只取悬停部分（虚线轮廓 + 选框 + 标注）。
   含渐变 <em> 的标题跳过（画布无法还原渐变），文字保持原样。*/

import { 技术字 } from './tech-text.js';

const 标题选择器 = [
  '.hero-title',
  '.sec-title',
  '.home-title',
  '.foot-brand',
  '.nav-brand span:last-child',
  '.learn-main h1',
  '.wheel-pane__head h2',
].join(',');

function 装一个(el) {
  if (!el || el.dataset.tech) return;
  if (el.querySelector('em')) return;                 // 渐变字跳过
  const 文 = el.textContent.trim();
  if (!文) return;

  el.dataset.tech = '1';
  el.style.position = el.style.position || 'relative';

  const 底 = document.createElement('span');
  底.className = 'tech-base';
  while (el.firstChild) 底.appendChild(el.firstChild);
  el.appendChild(底);

  const 容器 = document.createElement('span');
  容器.className = 'tech-text';
  容器.setAttribute('aria-hidden', 'true');
  el.appendChild(容器);

  try {
    const 实例 = new 技术字(容器, {
      text: 文,
      fontWeight: parseInt(getComputedStyle(el).fontWeight, 10) || 600,
      letterSpacing: -0.015,
      dashLength: 3,
      dashGap: 2.5,
      strokeWidth: 0.5,
      lineStyle: 'solid',
      sweep: false,
      guides: false,
      frame: false,
      labels: false,
      监听: el,
    });
    el.classList.add('tech-on');
    实例.唤醒();
  } catch (e) {
    console.warn('技术字挂载失败', e);
    el.classList.remove('tech-on');
  }
}

export function 挂标题技效() {
  document.querySelectorAll(标题选择器).forEach(装一个);
}
