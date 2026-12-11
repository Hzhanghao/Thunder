import io
P = r"D:\Thunder_正式\网页\站\tech-text.js"
s = io.open(P, encoding="utf-8").read()

# ① 参数默认值对齐参考配置
s = s.replace("      letterSpacing: -0.02,", "      letterSpacing: -0.06,")
s = s.replace("      dashLength: 3,\n      dashGap: 2.5,\n      strokeWidth: 0.9,",
              "      dashLength: 2,\n      dashGap: 2,\n      strokeWidth: 0.5,\n      lineStyle: 'solid',")
s = s.replace("      introDuration: 2.0,\n      sweep: true,\n      sweepSpeed: 0.55,\n      guides: true,",
              "      introDuration: 1.7,\n      sweep: true,\n      sweepSpeed: 0.9,\n      guides: false,")

# ② 造图支持实线/虚线
s = s.replace("      c.setLineDash([Math.max(1, this.设.dashLength), Math.max(1, this.设.dashGap)]);",
              "      if (this.设.lineStyle !== 'solid') c.setLineDash([Math.max(1, this.设.dashLength), Math.max(1, this.设.dashGap)]);")

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("① 参数对齐：实线细描边 0.5、字距 -0.06、入场 1.7s、guides 关、speed 0.9")

# ③ 开屏参数同步
h = io.open(r"D:\Thunder_正式\网页\站\home.js", encoding="utf-8").read()
h = h.replace("text: '惊蛰', fontWeight: 800, intro: 'metrics', introDuration: 2.0, sweep: true, guides: true,",
              "text: '惊蛰', fontWeight: 500, intro: 'metrics', introDuration: 1.7, sweep: true, guides: false, lineStyle: 'solid', strokeWidth: 0.5, letterSpacing: -0.06, dashLength: 2, dashGap: 2, sweepSpeed: 0.9,")
io.open(r"D:\Thunder_正式\网页\站\home.js", "w", encoding="utf-8", newline="\n").write(h)
print("② 开屏参数已同步")
