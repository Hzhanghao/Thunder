import io
P = r"D:\Thunder_正式\网页\站\tech-text.js"
s = io.open(P, encoding="utf-8").read()

# ① 参数：自动扫掠 + 参考线
s = s.replace("      intro: 'metrics',\n      introDuration: 2.0,",
              "      intro: 'metrics',\n      introDuration: 2.0,\n      sweep: true,\n      sweepSpeed: 0.55,\n      guides: true,\n      reach: 150,")

# ② 状态：扫掠镜头
s = s.replace("    this.入场中 = this.设.intro !== 'none';",
              "    this.入场中 = this.设.intro !== 'none';\n    this.扫掠钟 = 0;\n    this.镜头 = { x: 0, y: 0 };\n    this.出现 = 0;   // 扫掠存在感 0→1")

# ③ 画循环：入场结束后，若鼠标不在内部 → 扫掠；镜头附近字变虚线 + 参考线
s = s.replace("""    // 悬停判定 + 平滑过渡
    const 命中 = this.指针.在内 ? this.在字上(this.指针.x, this.指针.y) : -1;
    if (命中 !== this.停留) this.停留 = 命中;
    this.停留过渡 = approach(this.停留过渡, 命中 >= 0 ? 1 : 0, dt, 0.1);

    this.字们.forEach((g, i) => {
      const 目标 = i === 命中 ? 1 : 0;
      g.轮廓 = approach(g.轮廓, 目标, dt, 0.09);
      if (Math.abs(g.轮廓 - 目标) < 0.002) g.轮廓 = 目标;
    });""",
"""    // 悬停判定
    const 命中 = this.指针.在内 ? this.在字上(this.指针.x, this.指针.y) : -1;
    if (命中 !== this.停留) this.停留 = 命中;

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
      if (自动) {
        // 镜头附近的字才变虚线，形成扫过的感觉
        const cx = (g.盒.x1 + g.盒.x2) / 2;
        const 距 = Math.abs(cx - this.镜头.x) / Math.max(60, this.设.reach);
        目标 = Math.max(目标, Math.max(0, 1 - 距) * this.出现);
      }
      g.轮廓 = approach(g.轮廓, 目标, dt, 0.09);
      if (Math.abs(g.轮廓 - 目标) < 0.002) g.轮廓 = 目标;
    });""")

# ④ 参考线：扫掠时显示（放在画字之前）
s = s.replace("    // 入场：默认线性",
"""    // 扫掠时显示度量参考线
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

    // 入场：默认线性""")

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("已加入自动扫掠 + 参考线")

# ⑤ 开屏启用
h = io.open(r"D:\Thunder_正式\网页\站\home.js", encoding="utf-8").read()
h = h.replace("intro: 'metrics', introDuration: 2.0,", "intro: 'metrics', introDuration: 2.0, sweep: true, guides: true,")
io.open(r"D:\Thunder_正式\网页\站\home.js", "w", encoding="utf-8", newline="\n").write(h)
print("开屏已启用扫掠")
