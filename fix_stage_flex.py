import io
P = r"D:\Thunder_正式\网页\站\demo.css"
d = io.open(P, encoding="utf-8").read()
# 舞台改为弹性填充剩余高度（不再写死 46vh），中间不留白
d = d.replace(".stage-wrap{display:grid;grid-template-columns:1fr;gap:14px}",
              ".stage-wrap{display:flex;flex-direction:column;gap:10px;flex:1 1 auto;min-height:0}")
d = d.replace("  height:clamp(240px,46vh,460px);", "  flex:1 1 auto;min-height:260px;height:auto;")
d = d.replace(".readout{display:grid;gap:6px}", ".readout{display:grid;gap:6px;flex:0 0 auto}")
io.open(P, "w", encoding="utf-8", newline="\n").write(d)
print("舞台改为自适应填满剩余高度")
