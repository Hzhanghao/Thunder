import io
BASE = r"D:\Thunder_正式\网页\站"
p = BASE + r"\index.html"
t = io.open(p, encoding="utf-8").read()
t = t.replace('>v12</span>', '>v55·闪电</span>')
io.open(p, "w", encoding="utf-8", newline="\n").write(t)
print("版本号改为 v55·闪电")
