import io, re
BASE = r"D:\Thunder_正式\网页\站"
P = BASE + r"\tech-text.js"
s = io.open(P, encoding="utf-8").read()
s = s.replace("this.设置.监听", "this.设.监听")
io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("修正属性名：本类用 this.设")

# 版本号提升，避免浏览器缓存旧 home.js
for f in ("index.html", "演示.html", "学习.html"):
    p = BASE + "\\" + f
    t = io.open(p, encoding="utf-8").read()
    t = re.sub(r'home\.js\?v=\d+', 'home.js?v=20', t)
    t = re.sub(r'tech-text\.js\?v=\d+', 'tech-text.js?v=20', t)
    io.open(p, "w", encoding="utf-8", newline="\n").write(t)
print("脚本版本已提到 v=20")
