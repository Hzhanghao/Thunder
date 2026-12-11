import io
BASE = r"D:\Thunder_正式\网页\站"

# 闪电：深色模式完全回到用户给的默认值；浅色保持当前调好的
p = BASE + r"\lightning.js"
s = io.open(p, encoding="utf-8").read()
s = s.replace("""    this.设置.lightMode = !暗;
    // 浅色：用更深的墨蓝 + 更高强度，保证白底上清晰；深色：冷灰蓝
    this.设置.color = 暗 ? '#8a93b8' : '#2b3350';
    this.设置.intensity = 暗 ? 1.6 : 2.2;
    this.设置.opacity = 暗 ? 1 : 0.95;""",
"""    this.设置.lightMode = !暗;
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
    }""")
io.open(p, "w", encoding="utf-8", newline="\n").write(s)
print("深色闪电已回到默认参数（size .75 / thickness 1.35 / glow 1 / intensity 1）")
