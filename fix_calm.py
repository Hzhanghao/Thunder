import io
BASE = r"D:\Thunder_正式\网页\站"
# 1) 恢复闪电，但按 preset=calm 走：细线、低透明度、慢速、光晕克制
h = io.open(BASE + r"\home.js", encoding="utf-8").read()
旧 = """  // 开屏背景：暂时用干净的深色渐变（闪电/液态都先撤下，等确定风格再加）
  液态 = null;
  const 画布 = document.getElementById('liquid');
  if (画布) 画布.style.display = 'none';"""
新 = """  // 开屏背景：闪电（preset=calm：细线、低亮度、慢速）
  try {
    液态 = new 闪电背景($('#liquid'), {
      color: '#3f445f',
      bolts: 1,
      spread: 1.1,
      branches: 0.5,
      xOffset: 0.05,
      angle: -29,
      size: 0.4,
      thickness: 0.55,
      glow: 1.05,
      intensity: 1.15,
      speed: 0.3,
      flicker: 1,
      mouseStrength: 1.85,
      clickStrike: true,
      intro: true,
      fade: 0,
      opacity: 0.85,
    });
    液态.设置主题?.(document.documentElement.dataset.theme === 'dark');
  } catch (e) {
    console.warn('闪电启动失败', e);
  }"""
if 旧 in h:
    h = h.replace(旧, 新)
    io.open(BASE + r"\home.js", "w", encoding="utf-8", newline="\n").write(h)
    print("已恢复闪电（calm 参数）")

# 2) 绘制回到克制：细线 + 中等光晕 + 半透明白芯
p = BASE + r"\lightning.js"
s = io.open(p, encoding="utf-8").read()
s = s.replace("    描(线宽 * 22, p.color, 90 * p.glow, alpha * 0.10 * p.intensity);", "    描(线宽 * 10, p.color, 46 * p.glow, alpha * 0.07 * p.intensity);")
s = s.replace("    描(线宽 * 9, p.color, 60 * p.glow, alpha * 0.22 * p.intensity);", "    描(线宽 * 4.2, p.color, 26 * p.glow, alpha * 0.16 * p.intensity);")
s = s.replace("    描(线宽 * 3.4, p.color, 34 * p.glow, alpha * 0.55 * p.intensity);", "    描(线宽 * 1.8, p.color, 16 * p.glow, alpha * 0.5 * p.intensity);")
s = s.replace("    描(Math.max(1.2, 线宽 * 0.9), 'rgba(255,255,255,0.96)', 12 * p.glow, alpha * 1.1);", "    描(Math.max(0.9, 线宽 * 0.45), 'rgba(235,240,255,0.62)', 6 * p.glow, alpha * 0.75);")
s = s.replace("      const 基础 = l.寿命 > 0.18 ? 1 : Math.max(0, l.寿命 / 0.18);", "      const 基础 = Math.max(0, Math.min(1, l.寿命 * 1.25));")
s = s.replace("      bolts: 2,", "      bolts: 1,")
s = s.replace("      衰减: 0.006 + Math.random() * 0.006", "      衰减: 0.01 + Math.random() * 0.008")
s = s.replace("      const 线宽 = Math.max(2.4, p.thickness * 4.2 * (0.8 + p.size));", "      const 线宽 = Math.max(1.1, p.thickness * 2.4 * (0.8 + p.size));")
s = s.replace("    this.参数.color = 暗 ? '#9aa6d8' : '#7286b8';", "    this.参数.color = 暗 ? '#3f445f' : '#5b6178';")
io.open(p, "w", encoding="utf-8", newline="\n").write(s)
print("闪电绘制改为 calm：细线、低亮度")
