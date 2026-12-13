# -*- coding: utf-8 -*-
import pymupdf, io
pdf = r"C:\Users\seabot\.dsh\office-kit\outputs\session-3314d95acb0245e7cffd58a9\e79d494c-d1c4-46fa-8b22-7b92c8ccdb64\观行知意_338方案_技术报告_三色答辩PPT_20页_文本同步版_可编辑_20261212(1).pdf"
d = pymupdf.open(pdf)
out=[]
for pno in [6,7,10,12,14,18]:
    page=d[pno-1]
    out.append(f"===== 原第 {pno} 页 =====")
    for b in page.get_text("blocks"):
        if b[6]==0 and b[4].strip():
            out.append(f"  [{b[0]:6.1f},{b[1]:6.1f}-{b[2]:6.1f},{b[3]:6.1f}] {b[4].replace(chr(10),' / ').strip()[:100]}")
io.open(r"C:\Users\seabot\Desktop\Thunder\PPT精简\pdf-source.txt","w",encoding="utf-8").write("\n".join(out))
print("ok")
