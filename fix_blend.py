import io
P = r"D:\Thunder_正式\网页\站\common.css"
c = io.open(P, encoding="utf-8").read()
if "mix-blend-mode: screen" not in c:
    c += """

/* 闪电画布用 screen 混合：参数不变，但暗色底上能看见光（否则深蓝 alpha 叠加到近黑=看不见） */
.gate canvas{ mix-blend-mode: screen; opacity: 1 }
"""
    io.open(P, "w", encoding="utf-8", newline="\n").write(c)
    print("已加 screen 混合")
