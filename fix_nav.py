import io
P = r"D:\Thunder_正式\网页\站\demo.css"
d = io.open(P, encoding="utf-8").read()
d += """

/* 让内容从固定导航下方开始（避免舞台顶到导航下） */
.demo-main{height:calc(100vh - var(--nav-h)) !important; margin-top:var(--nav-h) !important;
  padding-top:8px !important; box-sizing:border-box}
"""
io.open(P, "w", encoding="utf-8", newline="\n").write(d)
print("已修正导航遮挡")
