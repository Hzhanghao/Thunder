import io
P = r"D:\Thunder_正式\网页\站\lightning.js"
s = io.open(P, encoding="utf-8").read()
s = s.replace("float warp = warpField(q, pin.x == pin.x ? p.x - pin : p.x, 1.3 * max(1.0, uGlow), octaves) - pin;",
              "float warp = warpField(q, p.x - pin, 1.3 * max(1.0, uGlow), octaves) - pin;")
io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("已修复着色器第 128 行（pin 是 float，不能 .x）")
