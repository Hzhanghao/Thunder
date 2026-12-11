import io
P = r"D:\Thunder_正式\网页\站\tech-text.js"
s = io.open(P, encoding="utf-8").read()
s = s.replace("const c = this.设.监听 || this.容器;", "const c = this.设置.监听 || this.容器;")
io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("修正 this.设 → this.设置")
