import io
P = r"D:\Thunder_正式\网页\站\demo.css"
d = io.open(P, encoding="utf-8").read()
d += "\n/* 舞台恢复原本正常高度 */\n.stage{height:clamp(340px,56vh,620px) !important}\n"
io.open(P, "w", encoding="utf-8", newline="\n").write(d)
print("舞台高度已强制恢复 56vh")
