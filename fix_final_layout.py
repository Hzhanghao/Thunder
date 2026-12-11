import io, re
BASE = r"D:\Thunder_正式\网页\站"

# 1) 删掉所有 .stage{...} 规则（避免 !important 打架），只保留 .stage 的定位/边框由原样式负责
c = io.open(BASE + r"\demo.css", encoding="utf-8").read()
c = re.sub(r"\.stage\{[^}]*\}\n", "", c)
io.open(BASE + r"\demo.css", "w", encoding="utf-8", newline="\n").write(c)
print("已移除所有 .stage 固定高度规则")

# 2) JS 精确设高：舞台 = 主区高度 - 控件区高度 - 间距
j = io.open(BASE + r"\demo.js", encoding="utf-8").read()
旧 = re.search(r"/\*\* 一屏布局：[\s\S]*?\n\}\n", j)
新 = '''/** 一屏：舞台高度 = 主区高度 - 控件区高度 - 间距（显式设置，不依赖 CSS 弹性） */
function 适配一屏() {
  const 主 = document.querySelector('.demo-main');
  const 台 = document.querySelector('.stage');
  const 控 = document.querySelector('.controls');
  if (!主 || !台 || !控) return;
  const 高 = 主.clientHeight - 控.offsetHeight - 20;
  if (高 > 180) 台.style.height = 高 + 'px';
}
window.addEventListener('resize', 适配一屏);
if (window.ResizeObserver) {
  const 控 = document.querySelector('.controls');
  if (控) new ResizeObserver(适配一屏).observe(控);
}
'''
if 旧:
    j = j[:旧.start()] + 新 + j[旧.end():]
    print("适配函数已替换")
else:
    j = j.replace("async function 启动() {", 新 + "\nasync function 启动() {", 1)
    print("适配函数已插入")
# 启动后多次适配（模型加载会改变高度）
j = j.replace("  适配一屏();\n  setTimeout(适配一屏, 300);\n  setTimeout(适配一屏, 1200);",
              "  适配一屏();\n  [80, 300, 800, 1600].forEach((ms) => setTimeout(适配一屏, ms));")
io.open(BASE + r"\demo.js", "w", encoding="utf-8", newline="\n").write(j)
