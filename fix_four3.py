import io
BASE = r"D:\Thunder_正式\网页\站"

# 技术字：监听元素传入；虚线更细
t = io.open(BASE + r"\tech-text.js", encoding="utf-8").read()
t = t.replace("      dashLength: 4,\n      dashGap: 2,\n      strokeWidth: 1.6,", "      dashLength: 3,\n      dashGap: 2.5,\n      strokeWidth: 0.9,")
io.open(BASE + r"\tech-text.js", "w", encoding="utf-8", newline="\n").write(t)
print("虚线：strokeWidth 1.6 → 0.9（更细）")

# home.js：开屏技术字监听 h1（画布 pointer-events:none，鼠标事件由标题接收）
h = io.open(BASE + r"\home.js", encoding="utf-8").read()
h = h.replace("window.__技术字 = new 技术字(字容器, { text: '惊蛰', fontWeight: 800, dashLength: 5, dashGap: 3, strokeWidth: 1.8 });",
              "window.__技术字 = new 技术字(字容器, { text: '惊蛰', fontWeight: 800, dashLength: 3, dashGap: 2.5, strokeWidth: 0.9, 监听: document.getElementById('gateTitle') });")
io.open(BASE, "w", encoding="utf-8", newline="\n").write(h) if False else io.open(BASE + r"\home.js", "w", encoding="utf-8", newline="\n").write(h)
print("开屏技术字：监听标题 + 细虚线")

# 标题技效：监听外层元素 + 细虚线
tt = io.open(BASE + r"\tech-titles.js", encoding="utf-8").read()
tt = tt.replace("      letterSpacing: -0.015,\n      dashLength: 4,\n      dashGap: 3,\n      strokeWidth: 1.5,",
                "      letterSpacing: -0.015,\n      dashLength: 3,\n      dashGap: 2.5,\n      strokeWidth: 0.9,\n      监听: el,")
io.open(BASE + r"\tech-titles.js", "w", encoding="utf-8", newline="\n").write(tt)
print("全站标题：监听外层 + 细虚线")

# 导航图标随主题切换
h = io.open(BASE + r"\home.js", encoding="utf-8").read()
h = h.replace("  link.href = (暗 ? 'assets/icon-dark.png' : 'assets/icon-light.png') + '?v=' + Date.now();",
              "  const 路径 = 暗 ? 'assets/icon-dark.png' : 'assets/icon-light.png';\n  link.href = 路径 + '?v=' + Date.now();\n  const 品牌 = document.getElementById('brandIcon');\n  if (品牌) 品牌.src = 路径;")
io.open(BASE + r"\home.js", "w", encoding="utf-8", newline="\n").write(h)
print("导航图标随主题切换")

# 学习页同步
l = io.open(BASE + r"\学习.html", encoding="utf-8").read()
l = l.replace("  link.href = (暗 ? 'assets/icon-dark.png' : 'assets/icon-light.png') + '?v=' + Date.now();" , "")
l = l.replace("  const 暗 = document.documentElement.dataset.theme === 'dark';\n  link.href = 暗 ? 'assets/icon-dark.png' : 'assets/icon-light.png';",
              "  const 暗 = document.documentElement.dataset.theme === 'dark';\n  const 路径 = 暗 ? 'assets/icon-dark.png' : 'assets/icon-light.png';\n  link.href = 路径;\n  const 品牌 = document.getElementById('brandIcon');\n  if (品牌) 品牌.src = 路径;")
io.open(BASE + r"\学习.html", "w", encoding="utf-8", newline="\n").write(l)
print("学习页图标同步")
