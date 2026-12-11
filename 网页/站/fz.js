/* 惊蛰 · 进场动效引擎（拆行遮罩式瀑布浮现）
   规格：面板先淡入 → 文字按行从下往上；行间隔 84ms，元素间 100–120ms；820ms power3.out
   触发：视口内立即播，其余 IntersectionObserver 到 82% 播一次；resize 220ms 重建；3 秒兜底强制显示 */
(function () {
  const 降级查询 = matchMedia('(prefers-reduced-motion: reduce)');
  const 是降级 = () => 降级查询.matches || document.documentElement.dataset.size === 'senior';

  const 文字选择器 = [
    '.hero-title', '.sec-title', '.home-title', '.entry-body h4', '.ab h4',
    '.hero-sub', '.ab p', '.about-prose p', '.eyebrow', '.subtitle',
    '.foot-brand', '.learn-main h1', '.sec-h', '.wordlist b', '.explain',
  ].join(',');

  const 面板选择器 = '.entry-card, .ab, .stat, .stage-wrap, .controls, .about-prose, .letters, .wordlist';

  const 已播 = new WeakSet();
  const 已拆 = new WeakSet();
  let 初始化过 = false;

  function 清掉旧机制(el) {
    el.classList.remove('reveal', 'in');
    el.style.removeProperty('opacity');
    el.style.removeProperty('transform');
    el.style.removeProperty('transition-delay');
  }

  /** 用 Range 逐字测 top，把文字切成行；保留 <em>/<a> 等 inline 标签 */
  function 拆行(el) {
    const 全部文本 = el.textContent || '';
    if (!全部文本.trim()) return [];

    // 建立 字符索引 → text node/offset 的映射
    const 映射 = [];
    const 走 = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, null);
    let 节点;
    while ((节点 = 走.nextNode())) {
      const 文 = 节点.nodeValue || '';
      for (let i = 0; i < 文.length; i++) 映射.push({ 节点, 偏移: i });
    }
    if (!映射.length) return [];

    // 逐字 rect.top，同一 top 归一行
    const 行组 = [];
    let 当前 = null;
    for (let i = 0; i < 映射.length; i++) {
      const { 节点: n, 偏移 } = 映射[i];
      const r = document.createRange();
      r.setStart(n, 偏移);
      r.setEnd(n, 偏移 + 1);
      const rect = r.getBoundingClientRect();
      if (!rect.height && !rect.width) continue;      // 空字符
      const top = Math.round(rect.top);
      if (!当前 || Math.abs(top - 当前.top) > 2) {
        当前 = { top, 起: i, 止: i };
        行组.push(当前);
      } else {
        当前.止 = i;
      }
    }
    if (!行组.length) return [];

    // 按行重建
    const 文档 = el.ownerDocument;
    const 片 = 文档.createDocumentFragment();
    const 行列表 = [];
    行组.forEach((组) => {
      const 行 = 文档.createElement('span');
      行.className = 'fz-line';
      const 内 = 文档.createElement('span');
      内.className = 'fz-in';
      // 取 起..止 的区间内容（保留 inline 标签结构）
      const 范围 = 文档.createRange();
      const 起 = 映射[组.起], 止 = 映射[Math.min(组.止, 映射.length - 1)];
      范围.setStart(起.节点, 起.偏移);
      范围.setEnd(止.节点, 止.偏移 + 1);
      内.appendChild(范围.cloneContents());
      行.appendChild(内);
      片.appendChild(行);
      行列表.push(内);
    });

    el.textContent = '';
    el.appendChild(片);
    return 行列表;
  }

  /** 播放一个元素：按行依次上浮 */
  function 播(el, 基延迟) {
    if (已播.has(el)) return;
    el.style.visibility = 'visible';
    el.style.opacity = '';
    el.style.transform = '';
    已播.add(el);
    const 行 = el.querySelectorAll('.fz-in');
    行.forEach((线, i) => {
      线.style.transitionDelay = (基延迟 + i * 84) + 'ms';
      线.classList.add('fz-go');
    });
    // 播完后解除遮罩，避免单字悬停放大被裁掉
    setTimeout(() => el.classList.add('fz-done'), 基延迟 + 行.length * 84 + 900);
  }

  function 播面板(el, 提前) {
    if (已播.has(el)) return;
    已播.add(el);
    el.style.transitionDelay = (-提前) + 'ms';
    el.classList.add('fz-go');
  }

  function 初始化(根) {
    if (是降级()) {
      document.querySelectorAll(文字选择器 + ',' + 面板选择器).forEach((el) => {
        el.style.opacity = '1';
        el.style.transform = 'none';
      });
      return;
    }
    根 = 根 || document;
    根.querySelectorAll(文字选择器).forEach((el) => {
      if (已拆.has(el)) return;
      清掉旧机制(el);
      // 懒拆：只处理视口附近 1.4 屏内的文字，其余等滚到再拆（减少首屏开销）
      const r = el.getBoundingClientRect();
      if (r.top > innerHeight * 1.0) return;   // 远处先不拆，滚到再拆（不隐藏，避免漏播变空白）
      已拆.add(el);
      try { 拆行(el); } catch (e) { el.style.opacity = '1'; }
    });
    根.querySelectorAll(面板选择器).forEach((el) => {
      清掉旧机制(el);
      if (!el.classList.contains('fz-panel')) el.classList.add('fz-panel');
    });
  }

  function 播放全部(根) {
    根 = 根 || document;
    const 面板们 = [...根.querySelectorAll('.fz-panel:not(.fz-go)')];
    面板们.forEach((p) => 播面板(p, 120));

    // 按页面真实位置从上到下排序
    const 文字们 = [...根.querySelectorAll(文字选择器)].filter((el) => el.querySelector('.fz-in'));
    文字们.sort((a, b) => a.getBoundingClientRect().top - b.getBoundingClientRect().top);
    文字们.forEach((el, i) => 播(el, 220 + i * 110));
  }

  /** 播一个区块：内部所有面板先淡入，再让文字按位置依次上浮 */
  function 播区块(块, 立即) {
    if (!块 || 已播.has(块)) return;
    已播.add(块);
    const 面板们 = [...块.querySelectorAll('.fz-panel')];
    if (块.classList.contains('fz-panel')) 面板们.unshift(块);
    面板们.forEach((p) => 播面板(p, 立即 ? 120 : 120));
    const 文字们 = [...块.querySelectorAll(文字选择器)].filter((el) => el.querySelector('.fz-in'));
    文字们.sort((a, b) => a.getBoundingClientRect().top - b.getBoundingClientRect().top);
    文字们.forEach((el, i) => {
      if (!已拆.has(el)) { try { 拆行(el); 已拆.add(el); } catch (e) {} }
      el.style.visibility = 'visible';
      el.style.opacity = '';
      el.style.transform = '';
      播(el, 60 + i * 110);
    });
  }

  /** 复位一个区块：文字与面板瞬间回到初始态（不播过渡），下次进入可重播 */
  function 复位区块(块) {
    if (!块) return;
    已播.delete(块);
    // 内部文字与面板也要解绑，否则第二次播放会被"已播"挡住
    块.querySelectorAll('.fz-in').forEach((l) => {
      const 父 = l.closest('.fz-line')?.parentElement || l.parentElement;
      if (父) 已播.delete(父);
    });
    块.querySelectorAll('.fz-panel').forEach((p) => 已播.delete(p));
    块.querySelectorAll('.fz-in').forEach((l) => {
      l.style.transition = 'none';
      l.classList.remove('fz-go');
      l.style.transform = 'translateY(140%)';
      l.style.opacity = '0';
      l.style.transitionDelay = '0ms';
    });
    块.querySelectorAll('.fz-panel').forEach((p) => {
      p.style.transition = 'none';
      p.classList.remove('fz-go');
      p.style.transform = 'translateY(22px)';
      p.style.opacity = '0';
      p.style.transitionDelay = '0ms';
    });
    void 块.offsetHeight;   // 强制回流，让复位立即生效
    块.querySelectorAll('.fz-in,.fz-panel').forEach((el) => { el.style.transition = ''; });
  }

  function 设置观察() {
    const 块们 = [...document.querySelectorAll('section, .hero, .entries, .about, .stats, .footer, .stage-wrap, .controls, .learn-main')];
    const 播放中 = new WeakMap();

    const 检查 = () => {
      块们.forEach((块) => {
        if (已播.has(块)) return;                    // 只播一次，不重复
        const r = 块.getBoundingClientRect();
        if (r.top < innerHeight * 0.9 && r.bottom > 0) 播区块(块, r.top < innerHeight * 0.3);
      });
    };

    检查();
    addEventListener('scroll', () => 检查(), { passive: true });
    addEventListener('resize', () => 检查(), { passive: true });
    let 次 = 0;
    const 定时 = setInterval(() => { 检查(); if (++次 > 20) clearInterval(定时); }, 800);
  }




  let 缩放计时 = 0;
  function 绑定缩放() {
    addEventListener('resize', () => {
      clearTimeout(缩放计时);
      缩放计时 = setTimeout(() => {
        // 重新拆行（未播过的），已播过的直接摆正
        document.querySelectorAll(文字选择器).forEach((el) => {
          if (已播.has(el)) return;
          已拆.delete(el);
        });
        初始化(document);
        document.querySelectorAll('.fz-in').forEach((l) => {
          if (!l.classList.contains('fz-go')) { l.style.transform = 'none'; l.style.opacity = '1'; }
        });
      }, 220);
    });
  }

  function 启动() {
    if (初始化过) return;
    初始化过 = true;
    初始化(document);
    设置观察();
    绑定缩放();
    // 3 秒兜底：任何异常都不让文字停在不显示
    // 兜底：只处理视口内的元素，视口外交给滚动触发（否则滚动时就看不到浮现）
    setTimeout(() => {
      document.querySelectorAll('.fz-in:not(.fz-go)').forEach((l) => {
        const r = l.getBoundingClientRect();
        if (r.top < innerHeight && r.bottom > 0) { l.style.transform = 'none'; l.style.opacity = '1'; l.classList.add('fz-go'); }
      });
    }, 2500);

  }

  // 外部 API：动态文字（如字幕）重播
  window.__fz = {
    重置(el) {
      if (!el) return;
      已播.delete(el);
      已拆.delete(el);
      el.querySelectorAll('.fz-in').forEach((l) => { l.classList.remove('fz-go'); l.style.transitionDelay = '0ms'; l.style.transform = ''; l.style.opacity = ''; });
      初始化(el.parentNode || document);
    },
    播放(el) { if (el) 播(el, 0); },
    全部播放() { 播放全部(document); },
    重来() { 已播.delete(document.body); 初始化(document); 播放全部(document); },
  };

  if (document.readyState === 'loading') addEventListener('DOMContentLoaded', 启动);
  else 启动();
})();
