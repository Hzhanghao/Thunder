import io
P = r"D:\Thunder_正式\网页\站\demo.css"
d = io.open(P, encoding="utf-8").read()
if "padding:0 !important" not in d:
    d += """

/* 清掉多余上下内边距（这就是舞台与输入框之间空隙的来源） */
.demo-main .stage-wrap{padding:0 !important; margin:0 !important}
.demo-main .controls{padding:0 !important; margin:0 !important}
"""
    io.open(P, "w", encoding="utf-8", newline="\n").write(d)
    print("已清零控件区/舞台容器内边距")
