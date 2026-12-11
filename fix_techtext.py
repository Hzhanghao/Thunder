import io
BASE = r"D:\Thunder_正式\网页\站"

# ① 开屏标题：保留文字兜底 + 叠加技术字画布
h = io.open(BASE + r"\index.html", encoding="utf-8").read()
h = h.replace('<h1 class="gate-title" data-g>惊蛰</h1>',
              '<h1 class="gate-title" data-g id="gateTitle"><span class="gate-fallback">惊蛰</span>'
              '<span class="tech-text" id="gateTech" aria-hidden="true"></span></h1>')
io.open(BASE + r"\index.html", "w", encoding="utf-8", newline="\n").write(h)
print("① 开屏标题已挂画布容器")

# ② CSS
c = io.open(BASE + r"\common.css", encoding="utf-8").read()
c += """

/* 开屏「惊蛰」技术字：画布叠在文字上，悬停时字变虚线轮廓 + 选框 */
.gate-title{position:relative}
.gate-fallback{transition:opacity .35s ease}
.gate-title.tech-on .gate-fallback{opacity:0}
.gate-title .tech-text{position:absolute;left:-6%;top:-8%;width:112%;height:116%;display:block;cursor:crosshair}
.gate-title .tech-text canvas{display:block;width:100%;height:100%}
"""
io.open(BASE + r"\common.css", "w", encoding="utf-8", newline="\n").write(c)
print("② 技术字样式已加")

# ③ home.js 初始化
j = io.open(BASE + r"\home.js", encoding="utf-8").read()
if "技术字" not in j:
    j = j.replace("import { 闪电背景 } from './lightning.js';",
                  "import { 闪电背景 } from './lightning.js';\nimport { 技术字 } from './tech-text.js';")
    j = j.replace("  setTimeout(() => $('#gate').classList.add('ready'), 80);",
                  """  // 开屏「惊蛰」悬停技术字
  try {
    const 字容器 = document.getElementById('gateTech');
    if (字容器) {
      window.__技术字 = new 技术字(字容器, { text: '惊蛰', fontWeight: 800, dashLength: 5, dashGap: 3, strokeWidth: 1.8 });
      document.getElementById('gateTitle').classList.add('tech-on');
    }
  } catch (e) { console.warn('技术字启动失败', e); }
  setTimeout(() => $('#gate').classList.add('ready'), 80);""")
    io.open(BASE + r"\home.js", "w", encoding="utf-8", newline="\n").write(j)
    print("③ home.js 已初始化技术字")
