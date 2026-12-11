import io, re
BASE = r"D:\Thunder_正式\网页\站"

# CSS：网格改为 auto auto（不再 1fr 撑高，消除底部空白）；边距再小一档
c = io.open(BASE + r"\demo.css", encoding="utf-8").read()
c += """

/* 16:9 画幅：高度由 JS 算，容器不再撑高，消除多余空白 */
.demo-main{grid-template-rows:auto auto !important; align-content:start !important}
.stage-wrap{display:flex !important; justify-content:center !important; align-items:flex-start !important; height:auto !important}
.demo-main{padding-left:clamp(6px,1vw,14px) !important; padding-right:clamp(6px,1vw,14px) !important}
"""
io.open(BASE + r"\demo.css", "w", encoding="utf-8", newline="\n").write(c)

# JS：16:9，尽量饱满（宽优先，受可用高限制），不超视口
j = io.open(BASE + r"\demo.js", encoding="utf-8").read()
旧 = re.search(r"/\*\* 一屏 \+ 16:9[\s\S]*?new ResizeObserver\(适配一屏\)\.observe\(控\);\n\}\n", j)
新 = '''/** 16:9 画幅：能占多宽占多宽，受可用高度限制，一屏放下且不留空白 */
function 适配一屏() {
  const 主 = document.querySelector('.demo-main');
  const 台 = document.querySelector('.stage');
  const 控 = document.querySelector('.controls');
  if (!主 || !台 || !控) return;
  const 顶 = 主.getBoundingClientRect().top;
  const 可用高 = innerHeight - 顶 - 控.offsetHeight - 24;
  const 可用宽 = 主.clientWidth;
  if (可用高 < 160 || 可用宽 < 200) return;
  let 高 = 可用高;
  let 宽 = 高 * (16 / 9);
  if (宽 > 可用宽) { 宽 = 可用宽; 高 = 宽 * (9 / 16); }
  台.style.width = Math.round(宽) + 'px';
  台.style.height = Math.round(高) + 'px';
  台.style.marginInline = 'auto';
}
window.addEventListener('resize', 适配一屏);
if (window.ResizeObserver) {
  const 控 = document.querySelector('.controls');
  if (控) new ResizeObserver(适配一屏).observe(控);
}
'''
if 旧:
    j = j[:旧.start()] + 新 + j[旧.end():]
    io.open(BASE + r"\demo.js", "w", encoding="utf-8", newline="\n").write(j)
    print("适配函数已更新为宽优先")
