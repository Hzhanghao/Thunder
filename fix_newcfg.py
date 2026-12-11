import io
BASE = r"D:\Thunder_正式\网页\站"
# 1) 用最新参数
h = io.open(BASE + r"\home.js", encoding="utf-8").read()
旧 = """      color: '#3f445f', bolts: 1, spread: 1.1, branches: 0.5, xOffset: 0.05,
      angle: -29, size: 0.4, thickness: 0.55, glow: 1.05, intensity: 1.15,
      speed: 0.3, flicker: 1, mouseStrength: 1.85, clickStrike: true,
      intro: true, fade: 0, opacity: 0.85,"""
新 = """      color: '#3f445f', bolts: 1, spread: 1.5, branches: 0.5, xOffset: -0.1,
      angle: -44, size: 0.75, thickness: 1.35, glow: 1, intensity: 1,
      speed: 0.75, flicker: 0.65, mouseStrength: 1, clickStrike: true,
      intro: true, fade: 0, opacity: 1,"""
if 旧 in h:
    h = h.replace(旧, 新)
    io.open(BASE + r"\home.js", "w", encoding="utf-8", newline="\n").write(h)
    print("参数已更新为新配置")

# 2) 记录"是否进站"便于排查
s = io.open(BASE + r"\home.js", encoding="utf-8").read()
if "window.__entered" not in s:
    s = s.replace("function 进入站点() {\n  const gate = $('#gate');", "function 进入站点() {\n  window.__entered = (window.__entered || 0) + 1;\n  const gate = $('#gate');")
    s = s.replace("window.__ready = true;", "window.__ready = true;\nconsole.log('[gate] init done, entered=' + (window.__entered||0));")
    io.open(BASE + r"\home.js", "w", encoding="utf-8", newline="\n").write(s)
    print("已加进站计数")

# 3) 绘制：按新参数（粗线 + 白芯 + 光晕），但不过度
p = BASE + r"\lightning.js"
l = io.open(p, encoding="utf-8").read()
l = l.replace("    描(线宽 * 10, p.color, 46 * p.glow, alpha * 0.07 * p.intensity);", "    描(线宽 * 12, p.color, 60 * p.glow, alpha * 0.10 * p.intensity);")
l = l.replace("    描(线宽 * 4.2, p.color, 26 * p.glow, alpha * 0.16 * p.intensity);", "    描(线宽 * 4.6, p.color, 30 * p.glow, alpha * 0.22 * p.intensity);")
l = l.replace("    描(线宽 * 1.8, p.color, 16 * p.glow, alpha * 0.5 * p.intensity);", "    描(线宽 * 2.2, p.color, 20 * p.glow, alpha * 0.55 * p.intensity);")
l = l.replace("    描(Math.max(0.9, 线宽 * 0.45), 'rgba(235,240,255,0.62)', 6 * p.glow, alpha * 0.75);", "    描(Math.max(1.1, 线宽 * 0.55), 'rgba(255,255,255,0.9)', 8 * p.glow, alpha * 0.95);")
l = l.replace("      const 线宽 = Math.max(1.1, p.thickness * 2.4 * (0.8 + p.size));", "      const 线宽 = Math.max(1.6, p.thickness * 3.0 * (0.8 + p.size));")
io.open(p, "w", encoding="utf-8", newline="\n").write(l)
print("绘制按新参数调整")
