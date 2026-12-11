import io
P = r"D:\Thunder_正式\网页\站\学习.html"
h = io.open(P, encoding="utf-8").read()
h = h.replace("启动轮盘().catch((e) => console.error('轮盘启动失败', e));",
              "启动轮盘().catch((e) => { console.error('轮盘启动失败', e); window.__err = '轮盘: ' + ((e && e.message) || e); });")
io.open(P, "w", encoding="utf-8", newline="\n").write(h)
print("已捕获轮盘错误")
