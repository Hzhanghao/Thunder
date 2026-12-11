/* 惊蛰 · 闪电开屏背景（原生 canvas 重写 React Bits "Lightning" 参数）
   参数与 React Bits 配置一一对应：color/bolts/spread/branches/xOffset/angle/size/thickness/
   glow/intensity/speed/flicker/mouseStrength/clickStrike/intro/fade/opacity/lightMode */
export class 闪电背景 {
  constructor(canvas, 覆盖 = {}) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
    this.参数 = Object.assign({
      color: '#3f445f',
      bolts: 1,
      spread: 1.35,
      branches: 0.5,
      xOffset: 0.05,
      angle: -29,
      size: 0.4,
      thickness: 1.1,
      glow: 1.6,
      intensity: 1.35,
      speed: 0.3,
      flicker: 1,
      mouseInteraction: true,
      mouseStrength: 1.85,
      clickStrike: true,
      intro: true,
      fade: 0,
      opacity: 1,
      lightMode: false,
    }, 覆盖);

    this.dpr = Math.min(window.devicePixelRatio || 1, 2);
    this.mouse = { x: 0.5, y: 0.5, 按下: false };
    this.闪电 = [];
    this.时间 = 0;
    this.初始进度 = this.参数.intro ? 0 : 1;
    this.已停 = false;

    this.绑定();
    this.缩放();
    this.重生成();
    this.循环();
  }

  绑定() {
    addEventListener('resize', () => { this.缩放(); this.重生成(); });
    if (this.参数.mouseInteraction) {
      addEventListener('pointermove', (e) => {
        this.mouse.x = e.clientX / innerWidth;
        this.mouse.y = e.clientY / innerHeight;
      }, { passive: true });
      addEventListener('pointerdown', () => { if (this.参数.clickStrike) this.点击(); });
    }
  }

  缩放() {
    const w = innerWidth, h = innerHeight;
    this.canvas.width = Math.floor(w * this.dpr);
    this.canvas.height = Math.floor(h * this.dpr);
    this.canvas.style.width = w + 'px';
    this.canvas.style.height = h + 'px';
    this.ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    this.宽 = w; this.高 = h;
  }

  /** 生成一道闪电：主杆 + 分叉 */
  生成一道(起始x, 强度 = 1) {
    const p = this.参数;
    const 点们 = [];
    const 段数 = 14;
    const 顶 = -30;
    const 底 = this.高 + 30;
    let x = 起始x;
    const 倾角 = Math.tan((p.angle * Math.PI) / 180);
    for (let i = 0; i <= 段数; i++) {
      const t = i / 段数;
      const y = 顶 + (底 - 顶) * t;
      const 抖 = (Math.random() - 0.5) * this.宽 * 0.055 * p.spread;
      x += 抖 + 倾角 * (底 - 顶) / 段数;
      点们.push({ x, y });
    }
    const 闪电 = { 点们, 分叉: [], 寿命: 1, 衰减: 0.012 + Math.random() * 0.012, 强度 };

    // 分叉
    const 分叉数 = Math.round(p.branches * 7);
    for (let b = 0; b < 分叉数; b++) {
      const 起点 = 点们[4 + Math.floor(Math.random() * (点们.length - 6))];
      const 方向 = Math.random() < 0.5 ? -1 : 1;
      const 叉点 = [{ x: 起点.x, y: 起点.y }];
      const 叉段 = 6;
      for (let i = 1; i <= 叉段; i++) {
        const t = i / 叉段;
        叉点.push({
          x: 起点.x + 方向 * this.宽 * 0.09 * p.spread * t + (Math.random() - 0.5) * 26,
          y: 起点.y + this.高 * 0.16 * t,
        });
      }
      闪电.分叉.push(叉点);
    }
    return 闪电;
  }

  重生成() {
    const p = this.参数;
    this.闪电 = [];
    const 数量 = Math.max(1, Math.round(p.bolts));
    for (let i = 0; i < 数量; i++) {
      const 基准 = this.宽 * (0.5 + (i - (数量 - 1) / 2) * p.spread * 0.22);
      this.闪电.push(this.生成一道(基准 + this.宽 * p.xOffset));
    }
  }

  点击() {
    const p = this.参数;
    for (let i = 0; i < Math.max(1, Math.round(p.bolts)); i++) {
      const x = this.mouse.x * this.宽 + (Math.random() - 0.5) * this.宽 * 0.18;
      this.闪电.push(this.生成一道(x, 1.5));
    }
    if (this.闪电.length > 8) this.闪电.splice(0, this.闪电.length - 8);
  }

  画一条(点们, alpha, 线宽) {
    const ctx = this.ctx;
    const p = this.参数;
    if (alpha <= 0.01) return;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';

    const 描 = (宽度, 颜色, 模糊, 透明度) => {
      ctx.beginPath();
      点们.forEach((pt, i) => (i ? ctx.lineTo(pt.x, pt.y) : ctx.moveTo(pt.x, pt.y)));
      ctx.strokeStyle = 颜色;
      ctx.globalAlpha = Math.min(1, 透明度);
      ctx.lineWidth = 宽度;
      ctx.shadowBlur = 模糊;
      ctx.shadowColor = 颜色;
      ctx.stroke();
    };

    // ① 云雾扩散（大面积柔光，营造参考图的烟云感）
    描(线宽 * 10, p.color, 46 * p.glow, alpha * 0.07 * p.intensity);
    描(线宽 * 4.2, p.color, 26 * p.glow, alpha * 0.16 * p.intensity);
    // ② 光晕层
    描(线宽 * 1.8, p.color, 16 * p.glow, alpha * 0.5 * p.intensity);
    // ③ 白色芯线（最亮）
    描(Math.max(0.9, 线宽 * 0.45), 'rgba(235,240,255,0.62)', 6 * p.glow, alpha * 0.75);

    ctx.shadowBlur = 0;
    ctx.globalAlpha = 1;
  }


  循环() {
    if (this.已停) return;
    const p = this.参数;
    const ctx = this.ctx;
    this.时间 += 1 / 60;
    if (this.初始进度 < 1) this.初始进度 = Math.min(1, this.初始进度 + 0.045);

    ctx.clearRect(0, 0, this.宽, this.高);

    const 闪烁 = p.flicker * (0.55 + 0.45 * Math.sin(this.时间 * 7.3)) + (1 - p.flicker);
    const 鼠标偏移 = p.mouseInteraction ? (this.mouse.x - 0.5) * this.宽 * 0.12 * p.mouseStrength : 0;

    this.闪电.forEach((l, i) => {
      l.寿命 -= l.衰减 * (0.6 + p.speed);
      if (l.寿命 <= 0) {
        // 重生：保持数量稳定
        const 新 = this.生成一道(this.宽 * (0.5 + (Math.random() - 0.5) * p.spread) + this.宽 * p.xOffset);
        this.闪电[i] = 新;
        return;
      }
      const 基础 = Math.max(0, Math.min(1, l.寿命 * 1.25));
      const alpha = 基础 * p.opacity * this.初始进度 * (0.92 + 0.08 * 闪烁) * (1 - p.fade * 0.5);
      const 线宽 = Math.max(1.1, p.thickness * 2.4 * (0.8 + p.size));
      const 位移 = 鼠标偏移 * (0.4 + 基础 * 0.6);
      const 移动后 = l.点们.map((pt) => ({ x: pt.x + 位移, y: pt.y }));
      this.画一条(移动后, alpha, 线宽);
      l.分叉.forEach((叉) => this.画一条(叉.map((pt) => ({ x: pt.x + 位移, y: pt.y })), alpha * 0.55, 线宽 * 0.55));
    });

    this.raf = requestAnimationFrame(() => this.循环());
  }

  设置主题(暗) {
    // 暗色：冷灰蓝闪电；浅色：深蓝灰闪电
    this.参数.lightMode = !暗;
    this.参数.color = 暗 ? '#3f445f' : '#5b6178';
  }

  停止() {
    if (this.已停) return;
    this.已停 = true;
    cancelAnimationFrame(this.raf);
    this.canvas.style.display = 'none';
  }
}
