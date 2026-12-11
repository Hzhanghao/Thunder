import io
P = r"D:\Thunder_正式\网页\站\demo.css"
d = io.open(P, encoding="utf-8").read()
d = d.replace(".demo-main{padding-top:calc(var(--nav-h) + 6px);height:100vh;overflow:hidden;justify-content:flex-start;",
              ".demo-main{padding-top:calc(var(--nav-h) + 6px);height:100vh;overflow:hidden;display:block !important;")
d = d.replace("  height:calc(100vh - 300px);min-height:260px;", "  height:calc(100vh - 330px);min-height:260px;")
d = d.replace(".readout{display:grid;gap:6px;flex:0 0 auto}", ".readout{display:grid;gap:6px;margin:0 0 10px}")
d = d.replace(".controls{display:grid;gap:8px;flex:0 0 auto}", ".controls{display:grid;gap:8px}")
d = d.replace(".stage-wrap{display:flex;flex-direction:column;gap:10px;flex:0 0 auto}", ".stage-wrap{display:block;margin-bottom:10px}")
io.open(P, "w", encoding="utf-8", newline="\n").write(d)
print("演示页改为块级流式布局，消除弹性留白")
