import io, re
BASE = r"D:\Thunder_正式\网页\站"

# ① 适配函数：舞台按 16:9 取最大可用尺寸，居中
j = io.open(BASE + r"\demo.js", encoding="utf-8").read()
新 = '''/** 一屏 + 16:9 电影画幅：舞台按 16:9 取能放下的最大尺寸并居中，输入区紧贴其下 */
function 适配一屏() {
  const 主 = document.querySelector('.demo-main');
  const 台 = document.querySelector('.stage');
  const 控 = document.querySelector('.controls');
  if (!主 || !台 || !控) return;
  const 可用高 = 主.clientHeight - 控.offsetHeight - 18;
  const 可用宽 = 主.clientWidth - 8;
  if (可用高 < 160 || 可用宽 < 200) return;
  // 16:9，取能放下的最大框
  let 高 = 可用高;
  let 宽 = 高 * (16 / 9);
  if (宽 > 可用宽) { 宽 = 可用宽; 高 = 宽 * (9 / 16); }
  台.style.height = Math.round(高) + 'px';
  台.style.width = Math.round(宽) + 'px';
  台.style.marginInline = 'auto';
}
window.addEventListener('resize', 适配一屏);
if (window.ResizeObserver) {
  const 控 = document.querySelector('.controls');
  if (控) new ResizeObserver(适配一屏).observe(控);
}
'''
旧 = re.search(r"/\*\* 一屏[^\n]*\n[\s\S]*?new ResizeObserver\(适配一屏\)\.observe\(控\);\n\}\n", j)
if 旧:
    j = j[:旧.start()] + 新 + j[旧.end():]
else:
    j = j.replace("async function 启动() {", 新 + "\nasync function 启动() {", 1)
io.open(BASE + r"\demo.js", "w", encoding="utf-8", newline="\n").write(j)
print("① 适配函数改为 16:9 居中")

# ② 边距收紧 + 舞台居中
c = io.open(BASE + r"\demo.css", encoding="utf-8").read()
c += """

/* 16:9 电影画幅：舞台居中，边距收紧 */
.stage-wrap{display:flex !important; justify-content:center !important; align-items:center !important}
.stage{margin-inline:auto}
.demo-main{padding-left:clamp(8px,1.2vw,18px) !important; padding-right:clamp(8px,1.2vw,18px) !important}
"""
io.open(BASE + r"\demo.css", "w", encoding="utf-8", newline="\n").write(c)
print("② 边距收紧")
