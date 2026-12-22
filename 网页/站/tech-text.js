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
      letterSpacing: -0.06,
      color: '',
      accentColor: '',
      reach: 160,
      softness: 0.7,
      dashLength: 1.5,
      dashGap: 1.5,
      strokeWidth: 0.4,
      lineStyle: 'dashed',
      labels: true,
      frame: true,
      intro: 'line',
      introDuration: 0.95,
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
    this.淡入 = 1;          // 0→1：主题切换后标题与圆圈同步淡入
    this.淡入秒 = 0.62;
    this.强制色 = null;      // 主题切换时绕过过渡中间值取到的最终色
    this.布局脏 = true;
    this.入场 = 0;            // 0→1 入场进度
    this.入场时钟 = 0;
    this.入场开始 = performance.now();
    this.入场中 = this.设.intro !== 'none';
    this.扫掠钟 = 0;
    this.同步钟 = 0;
    this.镜头 = { x: 0, y: 0 };
    this.出现 = 0;   // 扫掠存在感 0→1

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
    const ink = this.设.color || this.强制色 || c.color || '#fff';
    return { ink, accent: this.设.accentColor || this.强制色 || c.color || '#fff' };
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
    this.入场 = 0;            // 0→1 入场进度
    this.入场时钟 = 0;
    this.入场开始 = performance.now();
    this.入场中 = this.设.intro !== 'none';
    this.扫掠钟 = 0;
    this.同步钟 = 0;
    this.镜头 = { x: 0, y: 0 };
    this.出现 = 0;   // 扫掠存在感 0→1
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
    probe.font = this.字体(size);
    const xHeight = baseline - probe.measureText('x').actualBoundingBoxAscent;
    const capHeight = baseline - probe.measureText('H').actualBoundingBoxAscent;
    const ascender = baseline - probe.measureText('d').actualBoundingBoxAscent;
    const descender = baseline + probe.measureText('p').actualBoundingBoxDescent;
    const inkTop = Math.min(baseline - m.actualBoundingBoxAscent, capHeight) - 2;
    const inkBottom = Math.max(baseline + m.actualBoundingBoxDescent, baseline) + 2;
    const lines = [
      { y: baseline, label: 'baseline' },
      { y: xHeight, label: 'x-height' },
      { y: capHeight, label: 'cap height' },
      ...(capHeight - ascender > Math.max(11, size * 0.06) ? [{ y: ascender, label: 'ascender' }] : []),
      { y: descender, label: 'descender' },
    ];
    const bands = [
      { y0: xHeight, y1: baseline, up: true, order: 0 },
      { y0: capHeight, y1: xHeight, up: true, order: 1 },
      { y0: inkTop, y1: capHeight, up: true, order: 2 },
      { y0: baseline, y1: inkBottom, up: false, order: 1 },
    ].filter((b) => b.y1 - b.y0 > 0.5);
    return { size, x, baseline, left: x - m.actualBoundingBoxLeft, right: x + m.actualBoundingBoxRight, lines, bands, inkTop, inkBottom };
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
      if (this.设.lineStyle !== 'solid') c.setLineDash([Math.max(1, this.设.dashLength), Math.max(1, this.设.dashGap)]);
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




  画度量(视图, 进度, accent, 末端) {
    const ctx = this.ctx;
    const pad = Math.max(14, 视图.size * 0.14);
    const x1 = Math.round(视图.left - pad * 0.6);
    const x2 = Math.round(视图.right + pad * 0.6);
    ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    ctx.strokeStyle = accent;
    ctx.fillStyle = accent;
    ctx.lineWidth = Math.max(0.6, 1 / this.dpr);
    ctx.font = `${10}px ui-monospace, Menlo, Consolas, monospace`;
    ctx.textBaseline = 'middle';
    ctx.textAlign = 'left';
    视图.lines.forEach((line, k) => {
      const grow = Math.min(1, Math.max(0, (进度 - 0.02 - 0.04 * k) / 0.18));
      if (grow <= 0.001) return;
      const y = Math.round(line.y) + 0.5;
      const end = x1 + (x2 - x1) * grow;
      ctx.globalAlpha = (末端 ? 0.5 : 0.4) * (1 - Math.max(0, (进度 - 0.75) / 0.25)) + 0.05;
      ctx.beginPath();
      ctx.moveTo(x1, y);
      ctx.lineTo(end, y);
      ctx.stroke();
      ctx.globalAlpha = 0.75;
      ctx.fillRect(x1 - 1.5, y - 1.5, 3, 3);
      ctx.fillRect(end - 1.5, y - 1.5, 3, 3);
      ctx.globalAlpha = 0.5 * grow;
      ctx.fillText(line.label, x2 + 6, line.y);
    });
    ctx.globalAlpha = 1;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
  }

  画填充(字, 视图, 进度, 序号, 总数) {
    const ctx = this.ctx;
    const p = Math.min(1, Math.max(0, (进度 - 0.12) / 0.62));   // 0.12→0.74 之间完成横扫
    const eased = p * p * (3 - 2 * p);
    const 前沿 = 视图.left + (视图.right - 视图.left) * eased;
    const 宽 = 字.盒.x2 - 字.盒.x1;
    const 可见 = Math.min(宽, Math.max(0, 前沿 - 字.盒.x1));
    const pad = 4;
    const top = Math.round((字.盒.y1 - pad) * this.dpr);
    const h = Math.round((字.盒.y2 - 字.盒.y1 + pad * 2) * this.dpr);
    // 未填充部分：虚线轮廓
    ctx.globalAlpha = 0.9;
    ctx.drawImage(字.虚线.img, Math.round(字.虚线.left * this.dpr), Math.round(字.虚线.top * this.dpr));
    // 已填充部分：从左往右裁剪实心字
    if (可见 > 0.5) {
      ctx.save();
      ctx.beginPath();
      ctx.rect(Math.round((字.盒.x1 - pad) * this.dpr), top, Math.round((可见 + pad * 2) * this.dpr), h);
      ctx.clip();
      ctx.globalAlpha = 1;
      ctx.drawImage(字.实心.img, Math.round(字.实心.left * this.dpr), Math.round(字.实心.top * this.dpr));
      ctx.restore();
    }
    ctx.globalAlpha = 1;
  }


  画线性(字, base, 进度, 序号, 总数) {
    const ctx = this.ctx;
    const 错峰 = 0.18;                       // 字与字之间的间隔占比
    const p = Math.min(1, Math.max(0, (进度 - 序号 * 错峰) / (1 - 错峰 * (总数 - 1))));
    const eased = 1 - Math.pow(1 - p, 3);    // cubic ease-out（接近给你那套的 cubic-bezier）
    const 位移 = (1 - eased) * (字.盒.y2 - 字.盒.y1) * 1.15;
    const pad = 4;
    const x = Math.round((字.盒.x1 - pad) * this.dpr);
    const y = Math.round((字.盒.y1 - pad) * this.dpr);
    const w = Math.round((字.盒.x2 - 字.盒.x1 + pad * 2) * this.dpr);
    const h = Math.round((字.盒.y2 - 字.盒.y1 + pad * 2) * this.dpr);
    ctx.save();
    ctx.beginPath();
    ctx.rect(x, y, w, h);
    ctx.clip();
    ctx.globalAlpha = Math.min(1, p * 1.6);
    ctx.drawImage(
      字.实心.img,
      Math.round(字.实心.left * this.dpr),
      Math.round((字.实心.top + 位移) * this.dpr)
    );
    ctx.restore();
    ctx.globalAlpha = 1;
  }

  确保格子(字, base) {
    if (字.格子) return 字.格子;
    const art = 字.实心;
    const 格 = Math.max(3, Math.round(base.size / 26));
    const w = art.img.width, h = art.img.height;
    const src = art.img.getContext('2d');
    const cells = [];
    字.格子 = cells;
    字.落定 = 0;
    if (!src || w < 2 || h < 2) return cells;
    const data = src.getImageData(0, 0, w, h).data;
    const gx = Math.floor(art.left / 格) * 格;
    const gy = Math.floor(art.top / 格) * 格;
    const cols = Math.ceil((art.left + w / this.dpr - gx) / 格) + 1;
    const rows = Math.ceil((art.top + h / this.dpr - gy) / 格) + 1;
    const hit = new Uint8Array(cols * rows);
    for (let py = 0; py < h; py++) {
      for (let px = 0; px < w; px++) {
        if (data[(py * w + px) * 4 + 3] < 24) continue;
        const cx = Math.floor((art.left + px / this.dpr - gx) / 格);
        const cy = Math.floor((art.top + py / this.dpr - gy) / 格);
        hit[cy * cols + cx] = 1;
      }
    }
    const 序 = 字.序号 || 0;
    for (let k = 0; k < hit.length; k++) {
      if (!hit[k]) continue;
      const ang = Math.random() * Math.PI * 2;
      const dist = base.size * (0.25 + Math.random() * 0.6);
      const start = 0.03 + 0.10 * 序 + Math.random() * 0.12;
      const land = start + 0.30 + Math.random() * 0.14;
      cells.push({
        x: gx + (k % cols) * 格,
        y: gy + Math.floor(k / cols) * 格,
        格,
        dx: Math.cos(ang) * dist,
        dy: Math.sin(ang) * dist * 0.7,
        start, land,
      });
      字.落定 = Math.max(字.落定, land);
    }
    return cells;
  }

  画拼装(字, base, 进度) {
    const ctx = this.ctx;
    const cells = 字.格子 || [];
    ctx.save();
    ctx.beginPath();
    let landed = 0;
    for (const c of cells) {
      if (进度 < c.land) continue;
      const l = Math.round(c.x * this.dpr), t = Math.round(c.y * this.dpr);
      ctx.rect(l, t, Math.round(c.格 * this.dpr), Math.round(c.格 * this.dpr));
      landed++;
    }
    if (landed) {
      ctx.clip();
      ctx.drawImage(字.实心.img, Math.round(字.实心.left * this.dpr), Math.round(字.实心.top * this.dpr));
    }
    ctx.restore();
    // 飞行中的像素格
    const { accent } = this.取色();
    ctx.fillStyle = accent;
    for (const c of cells) {
      if (进度 < c.start || 进度 >= c.land) continue;
      const u = (进度 - c.start) / (c.land - c.start);
      const eased = 1 - Math.pow(1 - u, 4);
      const size = c.格 * (0.4 + 0.6 * eased) * this.dpr;
      const x = (c.x + (c.格 - size / this.dpr) / 2 + c.dx * (1 - eased)) * this.dpr;
      const y = (c.y + (c.格 - size / this.dpr) / 2 + c.dy * (1 - eased)) * this.dpr;
      ctx.globalAlpha = Math.min(1, u * 4) * (0.55 + 0.45 * eased);
      ctx.fillRect(x, y, Math.max(1, size), Math.max(1, size));
    }
    ctx.globalAlpha = 1;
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
    if (this.淡入 < 1) this.淡入 = Math.min(1, this.淡入 + dt / this.淡入秒);
    const { ink, accent } = this.取色();
    const base = this.布局(ink);
    const ctx = this.ctx;

    // 悬停判定
    // 同步闪烁模式下不做单字悬停（否则一个亮一个不亮）
    const 命中 = (this.设.同步闪烁 || !this.指针.在内) ? -1 : this.在字上(this.指针.x, this.指针.y);
    if (命中 !== this.停留) this.停留 = 命中;

    // 同步闪烁：所有字一起亮 / 一起灭（不再一个个扫）
    let 同步值 = -1;
    if (this.设.同步闪烁 && 命中 < 0 && !this.入场中) {
      this.同步钟 += dt;
      const 周期 = Math.max(0.6, this.设.同步周期);
      const 时长 = Math.min(周期 * 0.8, Math.max(0.15, this.设.同步时长));
      const t = this.同步钟 % 周期;
      if (t < 时长) {
        const u = t / 时长;
        同步值 = Math.sin(Math.PI * u);     // 0 → 1 → 0，一起亮一起灭
      } else {
        同步值 = 0;
      }
    }

    // 自动扫掠：鼠标不在文字上时，镜头从左到右巡回
    const 自动 = this.设.sweep && 命中 < 0 && !this.入场中;
    if (自动) this.扫掠钟 += dt * this.设.sweepSpeed;
    this.出现 = approach(this.出现, 自动 ? 1 : 0, dt, 0.25);
    if (自动) {
      const t = 0.5 - 0.5 * Math.cos(this.扫掠钟 * Math.PI * 2 * 0.5);
      this.镜头.x = base.left + (base.right - base.left) * t;
      this.镜头.y = (base.baseline || 0);
    }

    this.字们.forEach((g, i) => {
      let 目标 = i === 命中 ? 1 : 0;
      if (同步值 >= 0) 目标 = 同步值;
      if (自动) {
        // 镜头附近的字才变虚线，形成扫过的感觉
        const cx = (g.盒.x1 + g.盒.x2) / 2;
        const 距 = Math.abs(cx - this.镜头.x) / Math.max(80, this.设.reach);
        // 镜头扫过时整字干净地变成虚线（而不是半透明混叠）
        const t = Math.min(1, Math.max(0, (1.15 - 距) / 0.55));
        目标 = Math.max(目标, t * t * (3 - 2 * t) * this.出现);
      }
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

    // 扫掠时显示度量参考线
    if (this.设.guides && this.出现 > 0.02 && !this.入场中) {
      const a = this.出现 * 0.5;
      const ctx0 = this.ctx;
      ctx0.save();
      ctx0.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
      ctx0.strokeStyle = accent;
      ctx0.fillStyle = accent;
      ctx0.lineWidth = 1 / this.dpr;
      ctx0.font = '10px ui-monospace, Menlo, Consolas, monospace';
      ctx0.textBaseline = 'middle';
      (base.lines || []).forEach((ln) => {
        const y = Math.round(ln.y) + 0.5;
        ctx0.globalAlpha = a * 0.35;
        ctx0.beginPath();
        ctx0.moveTo(base.left - 24, y);
        ctx0.lineTo(base.right + 24, y);
        ctx0.stroke();
        ctx0.globalAlpha = a * 0.6;
        ctx0.fillText(ln.label, base.right + 30, ln.y);
      });
      ctx0.globalAlpha = 1;
      ctx0.restore();
    }

    // 入场：默认线性（逐字从下方向上顶出）；也支持 assemble 像素拼装
    if (this.入场中) {
      this.入场时钟 += dt;
      this.入场 = Math.min(1, this.入场时钟 / Math.max(0.3, this.设.introDuration));
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.clearRect(0, 0, this.画布.width, this.画布.height);
      const n = this.字们.length;
      if (this.设.intro === 'metrics') {
        this.画度量(base, this.入场, accent, false);
        this.字们.forEach((g, i) => this.画填充(g, base, this.入场, i, n));
      } else if (this.设.intro === 'assemble') {
        this.字们.forEach((g, i) => { g.序号 = i; this.确保格子(g, base); });
        this.字们.forEach((g) => this.画拼装(g, base, this.入场));
      } else {
        this.字们.forEach((g, i) => this.画线性(g, base, this.入场, i, n));
      }
      if (this.入场 < 1) { this.raf = requestAnimationFrame((t) => this.画(t)); return; }
      this.入场中 = false;
    }

    // 字：实心 + 虚线按轮廓强度混合
    this.字们.forEach((g) => {
      if (g.轮廓 < 0.999) {
        ctx.globalAlpha = (1 - g.轮廓) * this.淡入;
        ctx.drawImage(g.实心.img, Math.round(g.实心.left * this.dpr), Math.round(g.实心.top * this.dpr));
      }
      if (g.轮廓 > 0.001) {
        ctx.globalAlpha = g.轮廓 * this.淡入;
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
      this.入场中 ||
      this.淡入 < 1 ||
      this.停留过渡 > 0.002 ||
      this.字们.some((g) => g.轮廓 > 0.001 && g.轮廓 < 0.999) ||
      (this.选框.alpha > 0.01 && this.选框.alpha < 0.99) ||
      (this.设.sweep && !this.入场中) ||
      (this.设.同步闪烁 && !this.指针.在内 && !this.入场中) ||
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

  /** 主题/字号变化后重建字形贴图：颜色是烘焙进 sprite 的，不重建就一直是旧色 */
  刷新颜色(淡入秒 = 0.62) {
    // body 上有 color .5s 过渡，直接读会拿到中间灰；临时关掉过渡取最终色
    try {
      const 目标 = this.设.监听 || this.容器?.parentElement || this.容器;
      const b = document.body;
      const 原 = b ? b.style.transition : '';
      if (b) { b.style.transition = 'none'; void b.offsetWidth; }
      this.强制色 = 目标 ? getComputedStyle(目标).color : null;
      if (b) b.style.transition = 原;
    } catch (e) { this.强制色 = null; }
    this.淡入 = 0;
    this.淡入秒 = Math.max(0.08, 淡入秒);
    this.布局脏 = true;
    for (const g of this.字们) {
      delete g.实心;
      delete g.虚线;
      if (g.格子) delete g.格子;
    }
    this.入场 = 0;
    this.入场中 = false;
    this.唤醒();
  }

  唤醒() {
    if (this.raf) return;
    this.上次 = performance.now();
    this.raf = requestAnimationFrame((t) => this.画(t));
  }
}
