import io, re
P = r"D:\Thunder_正式\网页\站\demo.css"
d = io.open(P, encoding="utf-8").read()
# 去掉我之前所有 .stage 高度覆盖
d = re.sub(r"\.stage\{[^}]*\}\n", "", d)
d += """

/* ===== 一屏布局（grid：舞台吃掉剩余高度，输入框紧贴其下）===== */
.demo-main{display:grid !important; grid-template-rows:minmax(0,1fr) auto !important;
  height:calc(100vh - var(--nav-h)) !important; gap:10px !important;
  padding:8px 0 10px !important; overflow:hidden !important}
.stage-wrap{min-height:0 !important; height:100% !important; display:flex !important;
  flex-direction:column !important; gap:8px !important; margin:0 !important}
.stage{flex:1 1 auto !important; height:auto !important; min-height:0 !important}
.readout{flex:0 0 auto !important; margin-top:auto !important}
.controls{display:flex !important; flex-direction:column !important; gap:8px !important; margin:0 !important}
"""
io.open(P, "w", encoding="utf-8", newline="\n").write(d)
print("已改为 grid 一屏布局")
