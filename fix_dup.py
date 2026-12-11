import io
P = r"D:\Thunder_正式\网页\站\home.js"
s = io.open(P, encoding="utf-8").read()
s = s.replace("dashLength: 2, dashGap: 2, sweepSpeed: 0.9, dashLength: 3, dashGap: 2.5, strokeWidth: 0.9, 监听:",
              "dashLength: 2, dashGap: 2, sweepSpeed: 0.9, 监听:")
io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("去掉重复参数（strokeWidth 以 0.5 为准）")
