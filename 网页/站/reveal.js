/* 惊蛰 · 统一的进场：区块先出现，文字按位置从上到下依次上浮(学习页同款，稳定简单) */
(function () {
  const 降级 = () => matchMedia('(prefers-reduced-motion: reduce)').matches || document.documentElement.dataset.size === 'senior';

  const 文字选择器 = [
    '.hero-title', '.sec-title', '.home-title', '.entry-body h4', '.ab h4',
    '.hero-sub', '.ab p', '.about-prose p', '.eyebrow', '.subtitle',
    '.foot-brand', '.learn-main h1', '.sec-h', '.wordlist b', '.explain', '.gate-claim',
  ].join(',');

  const 面板选择器 = '.entry-card, .ab, .stage-wrap, .controls, .about-prose, .letters, .wordlist, .stage';

  const 已播 = new WeakSet();



  function 初始化() {
    if (降级()) {
      document.querySelectorAll(文字选择器 + ',' + 面板选择器).forEach((el) => {
        el.classList.add('in');
        el.style.opacity = '1';
        el.style.transform = 'none';
      });
      return;
    }
    document.querySelectorAll(面板选择器).forEach((el) => {
      if (el.classList.contains('fz-panel')) el.classList.remove('fz-panel');
      el.classList.add('reveal');
      el.style.opacity = '';
      el.style.transform = '';
    });
    document.querySelectorAll(文字选择器).forEach((el) => {
      el.classList.add('reveal');
      el.style.opacity = '';
      el.style.transform = '';
    });
  }

  function 检查() {
    const 全部 = [...document.querySelectorAll('.reveal:not(.in)')];
    全部.forEach((el) => {
      const r = el.getBoundingClientRect();
      if (r.top > innerHeight * 0.92 || r.bottom < 0) return;
      const 同一区 = [...el.closest('section, .stage-wrap, .controls, .learn-main, footer')?.querySelectorAll('.reveal:not(.in)') || []];
      同一区.sort((a, b) => a.getBoundingClientRect().top - b.getBoundingClientRect().top);
      const idx = Math.max(0, 同一区.indexOf(el));
      el.style.setProperty('--d', String(idx % 6));
      el.classList.add('in');
    });
  }

  if (document.readyState === 'loading') {
    addEventListener('DOMContentLoaded', () => { 初始化(); 检查(); });
  } else { 初始化(); 检查(); }

  addEventListener('scroll', 检查, { passive: true });
  addEventListener('resize', 检查, { passive: true });
  let 次 = 0;
  const 定时 = setInterval(() => { 检查(); if (++次 > 20) clearInterval(定时); }, 500);
  window.__reveal = { 检查 };
})();
