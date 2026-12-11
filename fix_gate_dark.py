import io
BASE = r"D:\Thunder_正式\网页\站"

# ① 开屏不再跟随主题：固定深色底 + 白字
c = io.open(BASE + r"\common.css", encoding="utf-8").read()
if "开屏固定深色" not in c:
    c += """

/* 开屏固定深色（不区分深浅色主题），保证雷的观感统一 */
.gate{background:#08080A !important}
.gate, .gate p, .gate h1, .gate span{color:#F2F2F2 !important}
.gate .tbtn{border-color:rgba(255,255,255,.22) !important;color:#F2F2F2 !important;background:transparent !important}
.gate .tbtn:hover{background:rgba(255,255,255,.12) !important}
"""
    io.open(BASE + r"\common.css", "w", encoding="utf-8", newline="\n").write(c)
    print("① 开屏固定深色 + 白字")

# ② 闪电：不再按主题切参数，统一用深色那套（粗、亮）
p = BASE + r"\lightning.js"
s = io.open(p, encoding="utf-8").read()
s = s.replace("""    this.设置.lightMode = !暗;
    if (暗) {
      // 深色：完全按用户给定的默认参数
      this.设置.color = '#3f445f';
      this.设置.size = 0.75;
      this.设置.thickness = 1.35;
      this.设置.glow = 1;
      this.设置.intensity = 1;
      this.设置.opacity = 1;
    } else {
      // 浅色：墨蓝 + 更高强度，白底上清晰
      this.设置.color = '#2b3350';
      this.设置.size = 0.42;
      this.设置.thickness = 1.7;
      this.设置.glow = 1.25;
      this.设置.intensity = 2.2;
      this.设置.opacity = 0.95;
    }""",
"""    // 开屏统一：不区分主题，固定使用深色那套粗亮参数
    this.设置.lightMode = false;
    this.设置.color = '#3f445f';
    this.设置.size = 0.75;
    this.设置.thickness = 1.35;
    this.设置.glow = 1;
    this.设置.intensity = 1;
    this.设置.opacity = 1;""")
io.open(p, "w", encoding="utf-8", newline="\n").write(s)
print("② 闪电统一为深色参数")

# ③ home.js 切主题时不再改闪电
h = io.open(BASE + r"\home.js", encoding="utf-8").read()
h = h.replace("""      if (液态 && !液态.已停) {
        if (typeof 液态.设置主题 === 'function') 液态.设置主题(next === 'dark');
      }""", """      // 开屏闪电不随主题变化，保持统一观感""")
io.open(BASE + r"\home.js", "w", encoding="utf-8", newline="\n").write(h)
print("③ 切主题不再影响闪电")
