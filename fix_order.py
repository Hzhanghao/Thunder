import io, re
P = r"D:\Thunder_正式\网页\站\index.html"
h = io.open(P, encoding="utf-8").read()
# 按要求：只留 4 屏（让声音看得见 → 开始使用 → 关于惊蛰 → 关于我们）
# 把「三件事」「数字带」两段先注释掉（可随时恢复，不删除）
for 标签 in ["abilities", "stats"]:
    m = re.search(r'    <section class="%s">[\s\S]*?</section>\n' % 标签, h)
    if m:
        h = h.replace(m.group(0), "    <!-- 暂按用户要求隐藏，恢复时去掉注释即可\n" + m.group(0) + "    -->\n")
        print("已注释:", 标签)
io.open(P, "w", encoding="utf-8", newline="\n").write(h)
