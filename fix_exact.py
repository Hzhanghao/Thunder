import io, re
BASE = r"D:\Thunder_正式\网页\站"
# 撤掉我自己加的一切"审美"改动：混合模式、纯黑底（保留最中性）也不额外加装饰
c = io.open(BASE + r"\common.css", encoding="utf-8").read()
c = re.sub(r"\n/\* 闪电画布用 screen 混合[\s\S]*?\n\}\n", "", c)
c = re.sub(r"\n/\* 开屏：纯黑底[\s\S]*?\n\}\n", "", c)
c = c.replace(".gate{background:#000;position:fixed", ".gate{position:fixed")
io.open(BASE + r"\common.css", "w", encoding="utf-8", newline="\n").write(c)
print("已撤掉 mix-blend-mode 与自加背景")

# home.js 参数逐项核对成你最后发的那份
h = io.open(BASE + r"\home.js", encoding="utf-8").read()
新参 = """      color: '#3f445f',
      bolts: 1,
      spread: 1.5,
      branches: 0.5,
      xOffset: -0.1,
      angle: -44,
      size: 0.75,
      thickness: 1.35,
      glow: 1,
      intensity: 1,
      speed: 0.75,
      flicker: 0.65,
      mouseInteraction: true,
      mouseStrength: 1,
      clickStrike: true,
      intro: true,
      fade: 0,
      opacity: 1,
      lightMode: false,"""
h2 = re.sub(r"    \{\s*color: '#[0-9a-fA-F]{6}',[\s\S]*?lightMode: false,\s*\}", "    {\n" + 新参 + "\n    }", h, count=1)
if h2 != h:
    io.open(BASE + r"\home.js", "w", encoding="utf-8", newline="\n").write(h2)
    print("参数已按你最后发的逐项写入")
else:
    print("参数块未匹配，保留现状")
