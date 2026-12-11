import io
P = r"D:\Thunder_正式\网页\站\demo.css"
d = io.open(P, encoding="utf-8").read()
# 用确定的高度计算：舞台吃掉除控件外的全部高度，避免弹性布局留白
d = d.replace("  flex:1 1 auto;min-height:260px;height:auto;",
              "  height:calc(100vh - 300px);min-height:260px;")
d = d.replace(".stage-wrap{display:flex;flex-direction:column;gap:10px;flex:1 1 auto;min-height:0}",
              ".stage-wrap{display:flex;flex-direction:column;gap:10px;flex:0 0 auto}")
d = d.replace(".demo-main{padding-top:calc(var(--nav-h) + 10px);height:100vh;overflow:hidden;",
              ".demo-main{padding-top:calc(var(--nav-h) + 6px);height:100vh;overflow:hidden;justify-content:flex-start;")
io.open(P, "w", encoding="utf-8", newline="\n").write(d)
print("舞台高度改为 calc(100vh - 300px)")
