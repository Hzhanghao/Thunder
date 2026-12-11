import io
P = r"D:\Thunder_正式\网页\站\学习.html"
s = io.open(P, encoding="utf-8").read()
s = s.replace('<div id="stage" style="position:absolute;inset:0"></div>',
              '<div id="stage" style="position:absolute;inset:0"><canvas></canvas></div>')
io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("已补 canvas 节点")
