import io, re
P = r"D:\Thunder_正式\网页\站\index.html"
h = io.open(P, encoding="utf-8").read()

# 1) 去掉注释，恢复 blocks
h = h.replace("    <!-- 暂按用户要求隐藏，恢复时去掉注释即可\n", "")
h = h.replace("    -->\n", "")
print("已恢复被注释的区块")

io.open(P, "w", encoding="utf-8", newline="\n").write(h)

# 2) 检查顺序
import subprocess
for m in re.finditer(r'<section class="([^"]+)"', h):
    print("  section:", m.group(1))
for m in re.finditer(r'<footer class="([^"]+)" id="([^"]+)"', h):
    print("  footer:", m.group(1), m.group(2))
