# -*- coding: utf-8 -*-
import io, pymupdf, itertools
pdf = r"C:\Users\seabot\.dsh\office-kit\outputs\session-3314d95acb0245e7cffd58a9\1d7154a1-e5cd-445b-8b4e-bde0c2b2aae9\观行知意_338_8页精编.pdf"
d = pymupdf.open(pdf)
out=[]
for pno, page in enumerate(d, 1):
    W,H = page.rect.width, page.rect.height
    blocks = [b for b in page.get_text("blocks") if b[6]==0 and b[4].strip()]
    out.append(f"===== 第 {pno} 页  页面 {W:.0f}x{H:.0f}pt  文本块 {len(blocks)} =====")
    outside=[]
    for b in blocks:
        x0,y0,x1,y1,txt = b[0],b[1],b[2],b[3],b[4].replace("\n"," / ").strip()
        if x0 < 2 or y0 < 2 or x1 > W-2 or y1 > H-2:
            outside.append((x0,y0,x1,y1,txt))
        out.append(f"  [{x0:6.1f},{y0:6.1f} - {x1:6.1f},{y1:6.1f}] {txt[:90]}")
    if outside:
        out.append("  !! 出界块:")
        for o in outside: out.append(f"     {o}")
    # 重叠检测
    def area(r): return max(0,r[2]-r[0])*max(0,r[3]-r[1])
    overlaps=[]
    for a,b in itertools.combinations(blocks,2):
        ix=min(a[2],b[2])-max(a[0],b[0]); iy=min(a[3],b[3])-max(a[1],b[1])
        if ix>3 and iy>3:
            inter=ix*iy
            small=min(area(a),area(b))
            if small>0 and inter/small>0.35:
                overlaps.append((round(inter/small,2), a[4].strip()[:30], b[4].strip()[:30]))
    if overlaps:
        out.append("  !! 文本重叠:")
        for o in overlaps: out.append(f"     {o}")
io.open(r"C:\Users\seabot\Desktop\Thunder\PPT精简\pdf-layout.txt","w",encoding="utf-8").write("\n".join(out))
print("pages", d.page_count)

