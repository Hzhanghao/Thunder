import io
W = r"D:\Thunder_正式\网页\站\option-wheel.js"
s = io.open(W, encoding="utf-8").read()
# 颜色不再写内联（内联会盖掉 CSS 主题），交给样式表 + 设置主题()
s = s.replace("    this.根.style.setProperty('--ow-text-color', s.textColor);\n    this.根.style.setProperty('--ow-active-color', s.activeColor);\n", "")
s = s.replace("  构建() {", """  设置主题(暗) {
    this.根.style.setProperty('--ow-text-color', 暗 ? '#7d828d' : '#9a9ea8');
    this.根.style.setProperty('--ow-active-color', 暗 ? '#ffffff' : '#0d0d0d');
  }

  构建() {""", 1)
io.open(W, "w", encoding="utf-8", newline="\n").write(s)
print("轮盘：颜色改由主题函数控制")

# 学习页：切主题后同步轮盘颜色 + 首屏初始化
L = r"D:\Thunder_正式\网页\站\学习.html"
h = io.open(L, encoding="utf-8").read()
h = h.replace("const 切 = () => { 根.dataset.theme = 下一个; localStorage.setItem('主题', 下一个); 舞台?.背景色?.(); };",
              "const 切 = () => { 根.dataset.theme = 下一个; localStorage.setItem('主题', 下一个); 舞台?.背景色?.(); 轮盘?.设置主题?.(下一个 === 'dark'); };")
h = h.replace("  当前词文本 = 词们[0];\n  $('#当前词').textContent = 词们[0];",
              "  当前词文本 = 词们[0];\n  $('#当前词').textContent = 词们[0];\n  轮盘.设置主题?.(根.dataset.theme === 'dark');")
io.open(L, "w", encoding="utf-8", newline="\n").write(h)
print("学习页：轮盘颜色已接主题")
