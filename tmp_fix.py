import io
BASE = r"D:\Thunder_正式\网页\站"

# ① 全局关闭自动扫掠（含开屏惊蛰）；非开屏标题：只要悬停描边，不要选框/标注
t = io.open(BASE + r"\tech-text.js", encoding="utf-8").read()
t = t.replace("      sweep: true,\n      sweepSpeed: 0.9,", "      sweep: false,\n      sweepSpeed: 0.9,")
io.open(BASE + r"\tech-text.js", "w", encoding="utf-8", newline="\n").write(t)
print("① 自动扫掠默认关闭")

h = io.open(BASE + r"\home.js", encoding="utf-8").read()
h = h.replace("sweep: true, guides: false", "sweep: false, guides: false")
io.open(BASE + r"\home.js", "w", encoding="utf-8", newline="\n").write(h)
print("① 开屏惊蛰也关闭扫掠")

tt = io.open(BASE + r"\tech-titles.js", encoding="utf-8").read()
tt = tt.replace("      strokeWidth: 0.9,\n      监听: el,", "      strokeWidth: 0.5,\n      lineStyle: 'solid',\n      sweep: false,\n      guides: false,\n      frame: false,\n      labels: false,\n      监听: el,")
io.open(BASE + r"\tech-titles.js", "w", encoding="utf-8", newline="\n").write(tt)
print("① 其它标题：仅悬停描边（无扫掠/选框/标注）")

# ② 选中样式改柔和（浅色下不再出现一大块黑底）
c = io.open(BASE + r"\common.css", encoding="utf-8").read()
c = c.replace("::selection{background:var(--ink);color:var(--bg)}", "::selection{background:rgba(120,140,190,.28);color:inherit}")
c = c.replace("::-moz-selection{background:var(--ink);color:var(--bg)}", "::-moz-selection{background:rgba(120,140,190,.28);color:inherit}")
io.open(BASE + r"\common.css", "w", encoding="utf-8", newline="\n").write(c)
print("② 选中高亮改为淡蓝（不再是整块反色）")
