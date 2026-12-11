import io
P = r"D:\Thunder_正式\网页\站\demo.css"
d = io.open(P, encoding="utf-8").read()
d += """

/* ===== 最终：三行 grid（舞台 / 字幕 / 输入），舞台占满剩余，输入紧贴 ===== */
.demo-main{grid-template-rows:minmax(0,1fr) auto auto !important; row-gap:8px !important}
.stage-wrap{display:contents !important}
.stage{grid-row:1 !important; min-height:0 !important; height:100% !important}
.readout{grid-row:2 !important; margin:0 !important}
.controls{grid-row:3 !important; margin:0 !important}
"""
io.open(P, "w", encoding="utf-8", newline="\n").write(d)
print("三行 grid 已应用")
