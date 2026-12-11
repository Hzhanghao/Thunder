import io
P = r"D:\Thunder_正式\网页\站\demo.css"
d = io.open(P, encoding="utf-8").read()
d = d.replace(".stage{flex:1 1 auto !important; height:auto !important; min-height:200px !important}",
              ".stage{flex:1 1 auto !important; min-height:200px !important}")
io.open(P, "w", encoding="utf-8", newline="\n").write(d)
print("移除 height:auto !important（它压掉了 JS 设置的高度）")
