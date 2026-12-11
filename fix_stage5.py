import io
P = r"D:\Thunder_正式\网页\站\demo.css"
d = io.open(P, encoding="utf-8").read()
if "最终布局覆盖" not in d:
    d += """

/* ===== 最终布局覆盖：一屏、无空白、舞台吃满剩余高度 ===== */
.demo-main{display:flex !important; flex-direction:column !important; gap:8px !important;
  height:calc(100vh - var(--nav-h)) !important; padding:8px 0 6px !important; overflow:hidden}
.stage-wrap{display:flex !important; flex-direction:column !important; gap:6px !important;
  flex:1 1 auto !important; min-height:0 !important; margin:0 !important}
.stage{flex:1 1 auto !important; height:auto !important; min-height:200px !important}
.readout{flex:0 0 auto !important; margin:0 !important}
.controls{flex:0 0 auto !important; margin:0 !important; gap:6px !important}
.chips{max-height:none !important}
"""
    io.open(P, "w", encoding="utf-8", newline="\n").write(d)
    print("已追加最终布局覆盖")
