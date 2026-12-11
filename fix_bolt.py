# -*- coding: utf-8 -*-
"""闪电重绘：三层（云雾晕 / 光晕 / 白色芯线），按参考图那种粗亮效果
   参数 color 现在只作用于光晕色调，芯线固定白色（与 React Bits 观感一致）"""
import io

P = r"D:\Thunder_正式\网页\站\lightning.js"
s = io.open(P, encoding="utf-8").read()

# 1) 参数默认值：更亮更粗更长
s = s.replace("      opacity: 0.85,", "      opacity: 1,")
s = s.replace("      thickness: 0.55,", "      thickness: 1.1,")
s = s.replace("      intensity: 1.15,", "      intensity: 1.35,")
s = s.replace("      glow: 1.05,", "      glow: 1.6,")
s = s.replace("      spread: 1.1,", "      spread: 1.35,")

# 2) 闪电更粗、分叉更多、寿命更长
s = s.replace("    const 闪电 = { 点们, 分叉: [], 寿命: 1, 衰减: 0.028 + Math.random() * 0.03, 强度 };",
              "    const 闪电 = { 点们, 分叉: [], 寿命: 1, 衰减: 0.012 + Math.random() * 0.012, 强度 };")
s = s.replace("    const 分叉数 = Math.round(p.branches * 4);", "    const 分叉数 = Math.round(p.branches * 7);")

# 3) 绘制：三层叠加（云雾 + 光晕 + 白芯）
旧 = s[s.find("  画一条(点们, alpha, 线宽) {"):]
旧 = 旧[:旧.find("\n  }\n") + 4]
新 = '''  画一条(点们, alpha, 线宽) {
    const ctx = this.ctx;
    const p = this.参数;
    if (alpha <= 0.01) return;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';

    const 描 = (宽度, 颜色, 模糊, 透明度) => {
      ctx.beginPath();
      点们.forEach((pt, i) => (i ? ctx.lineTo(pt.x, pt.y) : ctx.moveTo(pt.x, pt.y)));
      ctx.strokeStyle = 颜色;
      ctx.globalAlpha = Math.min(1, 透明度);
      ctx.lineWidth = 宽度;
      ctx.shadowBlur = 模糊;
      ctx.shadowColor = 颜色;
      ctx.stroke();
    };

    // ① 云雾扩散（大面积柔光，营造参考图的烟云感）
    描(线宽 * 22, p.color, 90 * p.glow, alpha * 0.10 * p.intensity);
    描(线宽 * 9, p.color, 60 * p.glow, alpha * 0.22 * p.intensity);
    // ② 光晕层
    描(线宽 * 3.4, p.color, 34 * p.glow, alpha * 0.55 * p.intensity);
    // ③ 白色芯线（最亮）
    描(Math.max(1.2, 线宽 * 0.9), 'rgba(255,255,255,0.96)', 12 * p.glow, alpha * 1.1);

    ctx.shadowBlur = 0;
    ctx.globalAlpha = 1;
  }
'''
if "画一条(点们, alpha, 线宽) {" in 旧:
    s = s.replace(旧, 新)
    print("绘制改为三层叠加（云晕 + 光晕 + 白芯）")

# 4) intro 更快 + 亮度模型简化
s = s.replace("if (this.初始进度 < 1) this.初始进度 = Math.min(1, this.初始进度 + 0.012);",
              "if (this.初始进度 < 1) this.初始进度 = Math.min(1, this.初始进度 + 0.045);")
s = s.replace("      const 基础 = Math.max(0, l.寿命);\n      const alpha = 基础 * p.opacity * this.初始进度 * Math.min(1.4, 闪烁) * (1 - p.fade * 0.5);",
              "      const 基础 = Math.max(0, Math.min(1, l.寿命 * 1.6));\n      const alpha = 基础 * p.opacity * this.初始进度 * Math.min(1.4, 闪烁) * (1 - p.fade * 0.5);")
s = s.replace("      const 线宽 = Math.max(0.5, p.thickness * 3.2 * (0.6 + p.size));",
              "      const 线宽 = Math.max(1.2, p.thickness * 3.4 * (0.7 + p.size));")

# 5) 浅/深色主题：光晕色调
s = s.replace("    this.参数.color = 暗 ? '#3f445f' : '#5b6178';",
              "    this.参数.color = 暗 ? '#9aa6d8' : '#7286b8';")

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("闪电参数与主题色已调")
