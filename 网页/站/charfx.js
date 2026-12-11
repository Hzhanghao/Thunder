/* 惊蛰 · 单字涟漪放大（光标下最大，邻近递减，从底部顶起来）
   规则：只改 transform:scale()，不动 font-size/width；rect 缓存 + rAF 节流；
   触屏 / prefers-reduced-motion 不启用 */
(function () {
  const 支持 = !matchMedia('(prefers-reduced-motion: reduce)').matches && matchMedia('(pointer:fine)').matches;
  if (!支持) return;

  const 目标选择器 = [
    '.hero-title', '.sec-title', '.home-title', '.entry-body h4', '.ab h4',
    '.foot-brand', '.learn-main h1', '.sec-h', '.gate-title',
  ].join(',').replace(',em', '');

  const 最大 = 1.0;   // 按要求取消悬停放大
  const 过渡上 = 'transform .18s cubic-bezier(.22,.61,.36,1)';
  const 过渡回 = 'transform .3s cubic-bezier(.22,.61,.36,1)';

  const 组们 = [];

  function 拆字(el) {
    if (el.dataset.ch) return;
    // 已有拆行结构就只在每行内部包字，绝不重写整块（否则遮罩结构被破坏、文字消失）
    const 行们 = el.querySelectorAll('.fz-in');
    const 目标们 = 行们.length ? [...行们] : [el];
    let 有字 = false;
    目标们.forEach((盒) => {
      if (盒.querySelector('.ch')) return;
      const 节点们 = [...盒.childNodes].filter((n) => !(n.nodeType === 1 && n.tagName === 'EM'));
      节点们.forEach((n) => {
        if (n.nodeType !== 3) return;                       // 只处理纯文本节点，inline 标签原样保留
        const 文 = n.nodeValue;
        if (!文 || !文.trim()) return;
        const 片 = document.createDocumentFragment();
        [...文].forEach((c) => {
          const s = document.createElement('span');
          s.className = 'ch';
          s.textContent = c === ' ' ? '\u00a0' : c;
          s.style.transformOrigin = 'bottom center';
          片.appendChild(s);
        });
        n.replaceWith(片);
        有字 = true;
      });
      // 渐变/链接元素（em、a）保持原样，不拆字，避免彩虹字失效
      盒.querySelectorAll('strong,b,i').forEach((子) => {
        if (子.querySelector('.ch')) return;
        [...子.childNodes].forEach((n) => {
          if (n.nodeType !== 3 || !n.nodeValue || !n.nodeValue.trim()) return;
          const 片2 = document.createDocumentFragment();
          [...n.nodeValue].forEach((c) => {
            const s = document.createElement('span');
            s.className = 'ch';
            s.textContent = c;
            s.style.transformOrigin = 'bottom center';
            片2.appendChild(s);
          });
          n.replaceWith(片2);
          有字 = true;
        });
      });
    });
    if (有字) {
      el.dataset.ch = '1';
      el.style.paddingBottom = '0.06em';
      el.style.marginBottom = '-0.06em';
    }
  }


  function 建组(el) {
    const 字们 = [...el.querySelectorAll('.ch')].filter((s) => !s.closest('em'));
    if (!字们.length) return;
    组们.push({ el, 字们, rects: null, 目标缩放: 字们.map(() => 1), 光标: 字们.map(() => 0), raf: 0 });
  }

  function 重算(el) {
    const 组 = 组们.find((g) => g.el === el);
    if (!组) return;
    组.rects = 组.字们.map((s) => {
      const r = s.getBoundingClientRect();
      return { cx: r.left + r.width / 2, cy: r.top + r.height / 2, 字号: r.height || 16, 宽: r.width || 12 };
    });
  }

  function 应用(组) {
    组.raf = 0;
    if (!组.rects) 重算(组.el);
    const n = 组.字们.length;
    // 1) 每个字放大后多出来的宽度
    const 多出 = 组.字们.map((s, i) => {
      const 宽 = 组.rects[i]?.宽 || 0;
      return 宽 * (组.目标缩放[i] - 1);
    });
    // 2) 找到光标正下方那个字（t 最大）
    let 中心 = 0;
    for (let i = 1; i < n; i++) if (组.光标[i] > 组.光标[中心]) 中心 = i;
    // 3) 往两侧累计挤开
    const 位移们 = new Array(n).fill(0);
    let 累 = 0;
    for (let i = 中心 - 1; i >= 0; i--) {
      累 += 多出[i + 1] * 0.65;
      位移们[i] = -累;
    }
    累 = 0;
    for (let i = 中心 + 1; i < n; i++) {
      累 += 多出[i - 1] * 0.65;
      位移们[i] = 累;
    }
    位移们[中心] = 0;
    // 4) 写入 transform（只改 transform，不触发布局）
    组.字们.forEach((s, i) => {
      const 目标 = 组.目标缩放[i];
      const dx = 位移们[i];
      const 当前 = s.dataset.z ? +s.dataset.z : 1;
      if (Math.abs(目标 - 当前) < 0.004 && Math.abs(dx - (+s.dataset.dx || 0)) < 0.2) return;
      s.dataset.z = String(目标);
      s.dataset.dx = String(dx);
      s.style.transition = 目标 > 当前 ? 过渡上 : 过渡回;
      s.style.transform = 'translate(' + dx.toFixed(2) + 'px, -0.06em) scale(' + 目标.toFixed(3) + ')';
    });
  }


  function 处理移动(组, e) {
    if (!组.rects) 重算(组.el);
    let 变了 = false;
    组.字们.forEach((s, i) => {
      const r = 组.rects[i];
      if (!r) return;
      const d = Math.hypot(e.clientX - r.cx, e.clientY - r.cy);
      const 半径 = Math.max(18, r.字号 * 1.2);
      const t = Math.max(0, 1 - d / 半径);
      const 目标 = 1 + (最大 - 1) * t;
      组.目标缩放[i] = 目标;
      组.光标[i] = t;
      变了 = true;
    });
    if (变了 && !组.raf) 组.raf = requestAnimationFrame(() => 应用(组));
  }

  function 离开(组) {
    组.字们.forEach((s) => { s.dataset.dx = '0'; });
    组.目标缩放 = 组.字们.map(() => 1);
    组.光标 = 组.字们.map(() => 0);
    if (!组.raf) 组.raf = requestAnimationFrame(() => 应用(组));
  }

  // 超过这个字号的"大标题"一律不做放大（渐变字旁边的大字也在此列）
  const 最大可放大字号 = 46;

  function 初始化() {
    document.querySelectorAll(目标选择器).forEach((el) => {
      if (组们.some((g) => g.el === el)) return;
      const 字号 = parseFloat(getComputedStyle(el).fontSize) || 16;
      if (字号 > 最大可放大字号) return;        // 大标题直接跳过，不拆字、不放大
      拆字(el);
      建组(el);
      el.addEventListener('pointermove', (e) => 处理移动(组们.find((g) => g.el === el), e), { passive: true });
      el.addEventListener('pointerleave', () => 离开(组们.find((g) => g.el === el)));
    });
  }

  let 缩放计时 = 0;
  addEventListener('resize', () => {
    clearTimeout(缩放计时);
    缩放计时 = setTimeout(() => {
      初始化();
      组们.forEach((g) => { g.rects = null; });
    }, 200);
  }, { passive: true });

  if (document.readyState === 'loading') addEventListener('DOMContentLoaded', 初始化);
  else 初始化();
  window.__chfx = { 初始化 };
})();
