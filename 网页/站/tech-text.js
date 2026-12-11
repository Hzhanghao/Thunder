/* 惊蛰 · 开屏大字「惊蛰」的技术感悬停效果
   只保留 React Bits「TechText」的鼠标悬浮部分：悬停字由实心平滑变成虚线轮廓，
   外加虚线选框 + 四角方块 + 字符标注；去掉了入场动画（type/assemble/metrics）、
   自动扫掠（sweep）、碎点（specks）、拖动（draggable）与点击弹跳（clickKick）。*/

const LABEL_FONT = '10px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace';
const SPRING = 320;

const clamp01 = (v) => Math.min(1, Math.max(0, Number(v) || 0));
const smoothstep = (a, b, v) => {
  const t = clamp01((v - a) / (b - a));
  return t * t * (3 - 2 * t);
};
const approach = (cur, target, dt, sec) => cur + (target - cur) * (1 - Math.exp(-dt / sec));
const signed = (v) => (v > 0 ? `+${v}` : v < 0 ? `−${-v}` : '0');

export class 技术字 {
  constructor(容器, 选项 = {}) {
    this.容器 = 容器;
    this.设 = Object.assign({
      text: '惊蛰',
      fontWeight: 700,
      letterSpacing: -0.02,
      color: '',
      accentColor: '',
      reach: 160,
      softness: 0.7,
      dashLength: 3,
      dashGap: 2.5,
      strokeWidth: 0.9,
      labels: true,
      frame: true,
      监听: null,
    }, 选项);

    this.画布 = document.createElement('canvas');
    this.画布.className = 'tech-text-canvas';
    容器.appendChild(this.画布);
    this.ctx = this.画布.getContext('2d');
    this.刮刀 = document.createElement('canvas');
    this.刮刀.ctx = this.刮刀.getContext('2d');

    this.宽 = 1; this.高 = 1; this.dpr = 1;
    this.字们 = [];
    this.词 = null;
    this.停留 = -1;          // 当前悬停的字序号
    this.停留过渡 = 0;        // 0→1 的悬停强度
    this.指针 = { x: 0, y: 0, 在内: false };
    this.选框 = { x1: 0, y1: 0, x2: 0, y2: 0, alpha: 0, index: -1 };
    this.raf = 0;
    this.上次 = 0;
    this.可见 = true;
    this.布局脏 = true;

    this.绑定();
    this.调整();
    this.唤醒();
  }

  字体(size) {
    const fam = getComputedStyle(this.容器).fontFamily || 'sans-serif';
    return `${this.设.fontWeight} ${size}px ${fam}`;
  }

  取色() {
    const c = getComputedStyle(this.容器);
    const ink = this.设.color || c.color || '#fff';
    return { ink, accent: this.设.accentColor || c.color || '#fff' };
  }

  调整() {
    const r = this.容器.getBoundingClientRect();
    this.宽 = Math.max(1, r.width);
    this.高 = Math.max(1, r.height);
    this.dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = Math.round(this.宽 * this.dpr);
    const h = Math.round(this.高 * this.dpr);
    if (this.画布.width !== w) this.画布.width = w;
    if (this.画布.height !== h) this.画布.height = h;
    this.布局脏 = true;
  }

  量字(size) {
    const probe = this.刮刀.ctx;
    probe.font = this.字体(size);
    if ('letterSpacing' in probe) probe.letterSpacing = `${this.设.letterSpacing * size}px`;
    probe.textAlign = 'left';
    probe.textBaseline = 'alphabetic';
    let m = probe.measureText(this.设.text);
    const 宽 = m.actualBoundingBoxLeft + m.actualBoundingBoxRight;
    const 高 = m.actualBoundingBoxAscent + m.actualBoundingBoxDescent;
    const fit = Math.min(1, (this.宽 * 0.9) / Math.max(宽, 1), (this.高 * 0.8) / Math.max(高, 1));
    size *= fit;
    probe.font = this.字体(size);
    m = probe.measureText(this.设.text);
    const x = (this.宽 - (m.actualBoundingBoxLeft + m.actualBoundingBoxRight)) / 2 + m.actualBoundingBoxLeft;
    const baseline = (this.高 - (m.actualBoundingBoxAscent + m.actualBoundingBoxDescent)) / 2 + m.actualBoundingBoxAscent;
    return { size, x, baseline };
  }

  造图(字, base, {}, 虚线, ink) {
    const pad = Math.ceil(this.设.strokeWidth * 2 + 4);
    const left = 字.盒.x1 - pad;
    const top = 字.盒.y1 - pad;
    const w = 字.盒.x2 - 字.盒.x1 + pad * 2;
    const h = 字.盒.y2 - 字.盒.y1 + pad * 2;
    const img = document.createElement('canvas');
    img.width = Math.max(1, Math.ceil(w * this.dpr));
    img.height = Math.max(1, Math.ceil(h * this.dpr));
    const c = img.getContext('2d');
    if (!c) return { img, left, top };
    c.setTransform(this.dpr, 0, 0, this.dpr, -left * this.dpr, -top * this.dpr);
    c.font = this.字体(base.size);
    if ('letterSpacing' in c) c.letterSpacing = `${this.设.letterSpacing * base.size}px`;
    c.textAlign = 'left';
    c.textBaseline = 'alphabetic';
    if (虚线) {
      c.lineJoin = 'round';
      c.lineCap = 'butt';
      c.lineWidth = this.设.strokeWidth * 2;
      c.strokeStyle = ink;
      c.setLineDash([Math.max(1, this.设.dashLength), Math.max(1, this.设.dashGap)]);
      c.strokeText(字.char, 字.x, base.baseline);
      c.setLineDash([]);
      c.globalCompositeOperation = 'destination-out';
      c.fillStyle = '#000';
      c.fillText(字.char, 字.x, base.baseline);
      c.globalCompositeOperation = 'source-over';
    } else {
      c.fillStyle = ink;
      c.fillText(字.char, 字.x, base.baseline);
    }
    return { img, left, top };
  }

  布局(ink) {
    if (!this.布局脏 && this.词) return this.词;
    this.布局脏 = false;
    const base = this.量字(parseFloat(getComputedStyle(this.容器).fontSize) || 160);
    const probe = this.刮刀.ctx;
    probe.font = this.字体(base.size);
    if ('letterSpacing' in probe) probe.letterSpacing = `${this.设.letterSpacing * base.size}px`;
    const chars = Array.from(this.设.text);
    this.字们 = [];
    let prefix = '';
    chars.forEach((ch) => {
      prefix += ch;
      if (!ch.trim()) return;
      const own = probe.measureText(ch);
      const gx = base.x + probe.measureText(prefix).width - own.width;
      const 盒 = {
        x1: gx - own.actualBoundingBoxLeft,
        y1: base.baseline - own.actualBoundingBoxAscent,
        x2: gx + own.actualBoundingBoxRight,
        y2: base.baseline + own.actualBoundingBoxDescent,
      };
      const 字 = { char: ch, x: gx, 盒, 轮廓: 0 };
      字.实心 = this.造图(字, base, {}, false, ink);
      字.虚线 = this.造图(字, base, {}, true, ink);
      this.字们.push(字);
    });
    this.词 = base;
    return base;
  }

  在字上(x, y) {
    if (!this.词) return -1;
    if (y < this.词.baseline - this.词.size || y > this.词.baseline + this.词.size * 0.4) return -1;
    let best = -1;
    let bestD = Infinity;
    this.字们.forEach((g, i) => {
      const d = x < g.盒.x1 ? g.盒.x1 - x : x > g.盒.x2 ? x - g.盒.x2 : 0;
      if (d < bestD) { bestD = d; best = i; }
    });
    return bestD < 32 ? best : -1;
  }

  画(now) {
    this.raf = 0;
    if (!this.可见) return;
    const dt = Math.min(0.05, Math.max(0.001, (now - this.上次) / 1000));
    this.上次 = now;
    const { ink, accent } = this.取色();
    const base = this.布局(ink);
    const ctx = this.ctx;

    // 悬停判定 + 平滑过渡
    const 命中 = this.指针.在内 ? this.在字上(this.指针.x, this.指针.y) : -1;
    if (命中 !== this.停留) this.停留 = 命中;
    this.停留过渡 = approach(this.停留过渡, 命中 >= 0 ? 1 : 0, dt, 0.1);

    this.字们.forEach((g, i) => {
      const 目标 = i === 命中 ? 1 : 0;
      g.轮廓 = approach(g.轮廓, 目标, dt, 0.09);
      if (Math.abs(g.轮廓 - 目标) < 0.002) g.轮廓 = 目标;
    });

    // 选框
    const 焦点 = 命中 >= 0 ? this.字们[命中] : null;
    if (焦点) {
      const pad = 6;
      this.选框.index = 命中;
      this.选框.x1 = 焦点.盒.x1 - pad;
      this.选框.y1 = 焦点.盒.y1 - pad;
      this.选框.x2 = 焦点.盒.x2 + pad;
      this.选框.y2 = 焦点.盒.y2 + pad;
    }
    this.选框.alpha = approach(this.选框.alpha, 焦点 ? 1 : 0, dt, 0.1);

    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, this.画布.width, this.画布.height);

    // 字：实心 + 虚线按轮廓强度混合
    this.字们.forEach((g) => {
      if (g.轮廓 < 0.999) {
        ctx.globalAlpha = 1 - g.轮廓;
        ctx.drawImage(g.实心.img, Math.round(g.实心.left * this.dpr), Math.round(g.实心.top * this.dpr));
      }
      if (g.轮廓 > 0.001) {
        ctx.globalAlpha = g.轮廓;
        ctx.drawImage(g.虚线.img, Math.round(g.虚线.left * this.dpr), Math.round(g.虚线.top * this.dpr));
      }
      ctx.globalAlpha = 1;
    });

    // 选框 + 四角 + 标注
    if (this.选框.alpha > 0.01 && this.设.frame) {
      const a = this.选框.alpha;
      const x1 = Math.round(this.选框.x1 * this.dpr) + 0.5;
      const y1 = Math.round(this.选框.y1 * this.dpr) + 0.5;
      const x2 = Math.round(this.选框.x2 * this.dpr) + 0.5;
      const y2 = Math.round(this.选框.y2 * this.dpr) + 0.5;
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.strokeStyle = accent;
      ctx.fillStyle = accent;
      ctx.lineWidth = Math.max(1, this.dpr);
      ctx.globalAlpha = 0.5 * a;
      ctx.strokeRect(x1, y1, x2 - x1, y2 - y1);
      ctx.globalAlpha = 0.95 * a;
      const s = 5 * this.dpr;
      [[x1, y1], [x2, y1], [x2, y2], [x1, y2]].forEach(([cx, cy]) => {
        ctx.fillRect(Math.round(cx) - s / 2, Math.round(cy) - s / 2, s, s);
      });
      if (this.设.labels) {
        const g = this.字们[this.选框.index];
        ctx.font = `${10 * this.dpr}px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace`;
        ctx.textAlign = 'left';
        ctx.textBaseline = 'bottom';
        ctx.globalAlpha = 0.62 * a;
        const label = g ? `${g.char}  ${Math.round(g.盒.x2 - g.盒.x1)} × ${Math.round(g.盒.y2 - g.盒.y1)}` : '';
        ctx.fillText(label, Math.round(this.选框.x1 * this.dpr), Math.round(this.选框.y1 * this.dpr) - 7 * this.dpr);
      }
      ctx.globalAlpha = 1;
    }

    const 需要继续 =
      this.停留过渡 > 0.002 ||
      this.字们.some((g) => g.轮廓 > 0.001 && g.轮廓 < 0.999) ||
      (this.选框.alpha > 0.01 && this.选框.alpha < 0.99) ||
      this.指针.在内;
    if (需要继续) this.raf = requestAnimationFrame((t) => this.画(t));
  }

  绑定() {
    const c = this.容器;
    const 外 = this.设.监听;
    const 定位 = (e) => {
      const r = c.getBoundingClientRect();
      this.指针.x = e.clientX - r.left;
      this.指针.y = e.clientY - r.top;
    };
    const 进 = (e) => { 定位(e); this.指针.在内 = true; this.唤醒(); };
    c.addEventListener('pointermove', 进, { passive: true });
    if (外 && 外 !== c) 外.addEventListener('pointermove', 进, { passive: true });
    c.addEventListener('pointerenter', 进, { passive: true });
    if (外 && 外 !== c) 外.addEventListener('pointerenter', 进, { passive: true });
    c.addEventListener('pointerleave', () => { this.指针.在内 = false; this.唤醒(); }, { passive: true });
    new ResizeObserver(() => { this.调整(); this.唤醒(); }).observe(c);
    document.addEventListener('visibilitychange', () => { if (!document.hidden) this.唤醒(); });
  }

  唤醒() {
    if (this.raf) return;
    this.上次 = performance.now();
    this.raf = requestAnimationFrame((t) => this.画(t));
  }
}
