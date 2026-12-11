import io
P = r"D:\Thunder_正式\网页\站\home.js"
lines = io.open(P, encoding="utf-8").read().split("\n")
out = []
done = False
for ln in lines:
    out.append(ln)
    if (not done) and 'localStorage.setItem("惊蛰-主题", next);' in ln:
        indent = ln[:len(ln) - len(ln.lstrip())]
        out.append(indent + "更新图标();")
        done = True
io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(out))
print("切换主题后调用更新图标:", done)
