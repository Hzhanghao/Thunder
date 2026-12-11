import io
P = r"D:\Thunder_正式\网页\站\tech-text.js"
s = io.open(P, encoding="utf-8").read()

# ① 参数：入场模式与时长
s = s.replace("      labels: true,\n      frame: true,\n      监听: null,",
              "      labels: true,\n      frame: true,\n      intro: 'assemble',\n      introDuration: 1.9,\n      监听: null,")

# ② 状态
s = s.replace("    this.布局脏 = true;",
              "    this.布局脏 = true;\n    this.入场 = 0;            // 0→1 入场进度\n    this.入场时钟 = 0;\n    this.入场开始 = performance.now();\n    this.入场中 = this.设.intro !== 'none';")

# ③ 入场绘制 + 逐字拼装（移植原组件的 ensureCells / drawAssembling）
插入 = '''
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
'''
s = s.replace("  在字上(x, y) {", 插入 + "\n  在字上(x, y) {")

# ④ 画循环里：入场中走拼装，走后正常
s = s.replace("    // 字：实心 + 虚线按轮廓强度混合", """    // 入场：像素拼装
    if (this.入场中) {
      this.入场时钟 += dt;
      this.入场 = Math.min(1, this.入场时钟 / Math.max(0.4, this.设.introDuration));
      this.字们.forEach((g, i) => { g.序号 = i; this.确保格子(g, base); });
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.clearRect(0, 0, this.画布.width, this.画布.height);
      this.字们.forEach((g) => this.画拼装(g, base, this.入场));
      if (this.入场 < 1) { this.raf = requestAnimationFrame((t) => this.画(t)); return; }
      this.入场中 = false;
    }

    // 字：实心 + 虚线按轮廓强度混合""")

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("已加入 assemble 入场（像素拼装）")

# ⑤ 去掉 CSS 雾化入场
c = io.open(r"D:\Thunder_正式\网页\站\common.css", encoding="utf-8").read()
c = c.replace(""".gate-title{opacity:0;filter:blur(18px);transform:translateY(28px)}
.gate.ready .gate-title{animation:gateTitleIn 1s var(--ease) forwards}
@keyframes gateTitleIn{
  to{opacity:1;filter:blur(0);transform:translateY(0)}
}
""", "")
io.open(r"D:\Thunder_正式\网页\站\common.css", "w", encoding="utf-8", newline="\n").write(c)
print("已去掉雾化入场 CSS")
