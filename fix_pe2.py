import io
P = r"D:\Thunder_正式\网页\站\common.css"
c = io.open(P, encoding="utf-8").read()
c = c.replace(".gate-title .tech-text{pointer-events:none !important}",
              ".gate-title{pointer-events:auto !important}\n.gate-title .tech-text{pointer-events:none !important}")
io.open(P, "w", encoding="utf-8", newline="\n").write(c)
print("标题本身恢复接收鼠标（画布仍不挡选择）")
