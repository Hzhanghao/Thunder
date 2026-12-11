import io, re
P = r"D:\Thunder_正式\网页\站\index.html"
h = io.open(P, encoding="utf-8").read()

def 抓(cls):
    m = re.search(r'    <section class="%s">[\s\S]*?</section>\n' % cls, h)
    return m.group(0) if m else None

ab = 抓("abilities")
st = 抓("stats")
if ab and st:
    h = h.replace(ab, "").replace(st, "")
    块 = ab + st
    # 插到「关于我们」页脚之前，让图标与数据归到关于我们这一块
    h = h.replace('    <footer class="footer" id="about-us">', 块 + '    <footer class="footer" id="about-us">')
    io.open(P, "w", encoding="utf-8", newline="\n").write(h)
    print("已把 abilities + stats 移到「关于我们」之前")
else:
    print("FAIL: 找不到区块", bool(ab), bool(st))

# 顺序确认
for m in re.finditer(r'<section class="([^"]+)"', h):
    print("  section:", m.group(1))
