import io
P = r"D:\Thunder_正式\网页\站\tech-text.js"
s = io.open(P, encoding="utf-8").read()
# 度量线只在文字左右范围内，不要横穿整屏
s = s.replace("    const x1 = Math.round(视图.left - pad);\n    const x2 = Math.round(视图.right + pad);",
              "    const x1 = Math.round(视图.left - pad * 0.6);\n    const x2 = Math.round(视图.right + pad * 0.6);")
s = s.replace("      ctx.fillText(line.label, x2 + 8, line.y);", "      ctx.fillText(line.label, x2 + 6, line.y);")
io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("度量线缩短到文字范围")
