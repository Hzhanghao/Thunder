import io
P = r"D:\Thunder_正式\网页\站\tech-text.js"
s = io.open(P, encoding="utf-8").read()

# ① 量字时补齐基线/字高/降部等度量
s = s.replace("""    const x = (this.宽 - (m.actualBoundingBoxLeft + m.actualBoundingBoxRight)) / 2 + m.actualBoundingBoxLeft;
    const baseline = (this.高 - (m.actualBoundingBoxAscent + m.actualBoundingBoxDescent)) / 2 + m.actualBoundingBoxAscent;
    return { size, x, baseline };""",
"""    const x = (this.宽 - (m.actualBoundingBoxLeft + m.actualBoundingBoxRight)) / 2 + m.actualBoundingBoxLeft;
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
    return { size, x, baseline, left: x - m.actualBoundingBoxLeft, right: x + m.actualBoundingBoxRight, lines, bands, inkTop, inkBottom };""")

# ② 度量线 + 填充绘制
插入 = '''
  画度量(视图, 进度, accent, 末端) {
    const ctx = this.ctx;
    const pad = Math.max(14, 视图.size * 0.14);
    const x1 = Math.round(视图.left - pad);
    const x2 = Math.round(视图.right + pad);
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
      ctx.fillText(line.label, x2 + 8, line.y);
    });
    ctx.globalAlpha = 1;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
  }

  画填充(字, 视图, 进度, 序号, 总数) {
    const ctx = this.ctx;
    const lead = 总数 > 1 ? 序号 / (总数 - 1) : 0;
    const art = 字.实心;
    const left = Math.floor(art.left * this.dpr);
    const top = Math.floor(art.top * this.dpr);
    const w = art.img.width + 2;
    const h = art.img.height + 2;
    const fill = Math.min(1, Math.max(0, (进度 - 0.24 - 0.28 * lead) / 0.48));
    const rects = [];
    for (const band of 视图.bands) {
      const t = Math.min(1, Math.max(0, (fill - 0.3 * band.order) / 0.4));
      const amount = t * t * (3 - 2 * t);
      if (amount <= 0) continue;
      const span = (band.y1 - band.y0) * amount;
      const y0 = Math.round((band.up ? band.y1 - span : band.y0) * this.dpr);
      const y1 = Math.round((band.up ? band.y1 : band.y0 + span) * this.dpr);
      if (y1 > y0) rects.push([y0, y1 - y0]);
    }
    const outline = Math.min(1, Math.max(0, (进度 - (0.08 + 0.2 * lead)) / (0.14))); 
    if (outline > 0.001) {
      ctx.save();
      ctx.beginPath();
      ctx.rect(left - 2, top - 2, w + 2, h + 2);
      for (const [y, span] of rects) ctx.rect(left - 2, y, w + 2, span);
      ctx.clip('evenodd');
      ctx.globalAlpha = outline;
      ctx.drawImage(字.虚线.img, Math.round(字.虚线.left * this.dpr), Math.round(字.虚线.top * this.dpr));
      ctx.restore();
    }
    if (rects.length) {
      ctx.save();
      ctx.beginPath();
      for (const [y, span] of rects) ctx.rect(left - 2, y, w + 2, span);
      ctx.clip();
      ctx.drawImage(art.img, Math.round(art.left * this.dpr), Math.round(art.top * this.dpr));
      ctx.restore();
    }
    ctx.globalAlpha = 1;
  }
'''
s = s.replace("  画线性(字, base, 进度, 序号, 总数) {", 插入 + "\n  画线性(字, base, 进度, 序号, 总数) {")

# ③ 入场分支加 metrics
s = s.replace("""      const n = this.字们.length;
      if (this.设.intro === 'assemble') {""",
"""      const n = this.字们.length;
      if (this.设.intro === 'metrics') {
        this.画度量(base, this.入场, accent, false);
        this.字们.forEach((g, i) => this.画填充(g, base, this.入场, i, n));
      } else if (this.设.intro === 'assemble') {""")
io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("已加入 metrics 入场（度量线 + 字高填充）")

# ④ 开屏改用 metrics
h = io.open(r"D:\Thunder_正式\网页\站\home.js", encoding="utf-8").read()
h = h.replace("intro: 'line', introDuration: 0.95,", "intro: 'metrics', introDuration: 2.0,")
io.open(r"D:\Thunder_正式\网页\站\home.js", "w", encoding="utf-8", newline="\n").write(h)
print("开屏入场 → metrics")
