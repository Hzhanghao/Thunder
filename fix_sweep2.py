import io
P = r"D:\Thunder_正式\网页\站\tech-text.js"
s = io.open(P, encoding="utf-8").read()
s = s.replace("""        const cx = (g.盒.x1 + g.盒.x2) / 2;
        const 距 = Math.abs(cx - this.镜头.x) / Math.max(60, this.设.reach);
        目标 = Math.max(目标, Math.max(0, 1 - 距) * this.出现);""",
"""        const cx = (g.盒.x1 + g.盒.x2) / 2;
        const 距 = Math.abs(cx - this.镜头.x) / Math.max(80, this.设.reach);
        // 镜头扫过时整字干净地变成虚线（而不是半透明混叠）
        const t = Math.min(1, Math.max(0, (1.15 - 距) / 0.55));
        目标 = Math.max(目标, t * t * (3 - 2 * t) * this.出现);""")
io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("扫掠轮廓改为整字清晰过渡")
