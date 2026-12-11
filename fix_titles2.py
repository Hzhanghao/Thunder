import io
P = r"D:\Thunder_正式\网页\站\home.js"
s = io.open(P, encoding="utf-8").read()
# 在开屏 ready 之后真正初始化一次（之前误插到切主题里了）
s = s.replace("  setTimeout(() => $('#gate').classList.add('ready'), 80);",
              "  setTimeout(() => $('#gate').classList.add('ready'), 80);\n  setTimeout(() => 挂标题技效(), 500);")
io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("已在初始化时挂载标题技效")
