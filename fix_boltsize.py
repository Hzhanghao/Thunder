import io
P = r"D:\Thunder_正式\网页\站\home.js"
s = io.open(P, encoding="utf-8").read()
# size 越小，闪电的形态越大（着色器里坐标被放大）
s = s.replace("        size: 0.75,", "        size: 0.42,")
s = s.replace("        thickness: 1.35,", "        thickness: 1.7,")
io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("闪电：size 0.75 → 0.42（更大）、thickness 1.35 → 1.7（更粗）")
