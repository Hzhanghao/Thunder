import io
P = r"D:\Thunder_正式\网页\站\lightning.js"
s = io.open(P, encoding="utf-8").read()
# 亮度不再随寿命衰减到很小：保持高亮，只在末尾快速消失
s = s.replace("      const 基础 = Math.max(0, Math.min(1, l.寿命 * 1.6));",
              "      const 基础 = l.寿命 > 0.18 ? 1 : Math.max(0, l.寿命 / 0.18);")
s = s.replace("      const alpha = 基础 * p.opacity * this.初始进度 * Math.min(1.4, 闪烁) * (1 - p.fade * 0.5);",
              "      const alpha = 基础 * p.opacity * this.初始进度 * (0.92 + 0.08 * 闪烁) * (1 - p.fade * 0.5);")
s = s.replace("      const 线宽 = Math.max(1.2, p.thickness * 3.4 * (0.7 + p.size));",
              "      const 线宽 = Math.max(2.4, p.thickness * 4.2 * (0.8 + p.size));")
s = s.replace("      bolts: 1,", "      bolts: 2,")
s = s.replace("      衰减: 0.012 + Math.random() * 0.012", "      衰减: 0.006 + Math.random() * 0.006")
io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("亮度与粗细已加")
