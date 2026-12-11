import io
P = r"D:\Thunder_正式\网页\站\option-wheel.js"
s = io.open(P, encoding="utf-8").read()
s = s.replace("const 拖区 = this.设.dragArea || 根;", "const 拖区 = this.设置.dragArea || 根;")
io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("修正：this.设 → this.设置")
