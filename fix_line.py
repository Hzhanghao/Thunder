import io
P = r"D:\Thunder_正式\网页\站\tech-text.js"
s = io.open(P, encoding="utf-8").read()

# 默认入场改为线性（逐字从遮罩下方向上顶出）
s = s.replace("      intro: 'assemble',\n      introDuration: 1.9,", "      intro: 'line',\n      introDuration: 0.95,")

# 线性入场绘制：每个字用自己的外框裁剪，从下方 translateY 上滑
插入 = '''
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
'''
s = s.replace("  确保格子(字, base) {", 插入 + "\n  确保格子(字, base) {")

# 入场分支：line 走 画线性
s = s.replace("""    // 入场：像素拼装
    if (this.入场中) {
      this.入场时钟 += dt;
      this.入场 = Math.min(1, this.入场时钟 / Math.max(0.4, this.设.introDuration));
      this.字们.forEach((g, i) => { g.序号 = i; this.确保格子(g, base); });
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.clearRect(0, 0, this.画布.width, this.画布.height);
      this.字们.forEach((g) => this.画拼装(g, base, this.入场));
      if (this.入场 < 1) { this.raf = requestAnimationFrame((t) => this.画(t)); return; }
      this.入场中 = false;
    }""",
"""    // 入场：默认线性（逐字从下方向上顶出）；也支持 assemble 像素拼装
    if (this.入场中) {
      this.入场时钟 += dt;
      this.入场 = Math.min(1, this.入场时钟 / Math.max(0.3, this.设.introDuration));
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.clearRect(0, 0, this.画布.width, this.画布.height);
      const n = this.字们.length;
      if (this.设.intro === 'assemble') {
        this.字们.forEach((g, i) => { g.序号 = i; this.确保格子(g, base); });
        this.字们.forEach((g) => this.画拼装(g, base, this.入场));
      } else {
        this.字们.forEach((g, i) => this.画线性(g, base, this.入场, i, n));
      }
      if (this.入场 < 1) { this.raf = requestAnimationFrame((t) => this.画(t)); return; }
      this.入场中 = false;
    }""")
io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("入场改为线性上滑（intro='line'）")

# 开屏参数里显式声明
h = io.open(r"D:\Thunder_正式\网页\站\home.js", encoding="utf-8").read()
h = h.replace("text: '惊蛰', fontWeight: 800,", "text: '惊蛰', fontWeight: 800, intro: 'line', introDuration: 0.95,")
io.open(r"D:\Thunder_正式\网页\站\home.js", "w", encoding="utf-8", newline="\n").write(h)
print("开屏显式使用线性入场")
