# -*- coding: utf-8 -*-
import io
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

src = r"D:\files\xwechat_files\wxid_nmu2ga3p2vih29_c722\msg\file\2026-12\观行知意_338方案_技术报告_三色答辩PPT_20页_文本同步版_可编辑_20261212(1).pptx"
prs = Presentation(src)
out=[]
def walk(shapes, depth):
    for sh in shapes:
        pad="  "*depth
        if sh.shape_type == MSO_SHAPE_TYPE.GROUP:
            out.append(f"{pad}[GROUP {sh.name}] ({sh.left/914400:.2f},{sh.top/914400:.2f}) {sh.width/914400:.2f}x{sh.height/914400:.2f}")
            walk(sh.shapes, depth+1)
            continue
        txt=""
        if sh.has_text_frame:
            txt=" / ".join(p.text for p in sh.text_frame.paragraphs if p.text.strip())
        sizes=[]
        if sh.has_text_frame:
            for p in sh.text_frame.paragraphs:
                for r in p.runs:
                    if r.font.size: sizes.append(round(r.font.size.pt,1))
        out.append(f"{pad}{sh.shape_type} {sh.name!r} ({sh.left/914400:.2f},{sh.top/914400:.2f}) {sh.width/914400:.2f}x{sh.height/914400:.2f} sizes={sorted(set(sizes))} :: {txt[:220]}")
for i,s in enumerate(prs.slides,1):
    out.append("="*100); out.append(f"[Slide {i}]")
    walk(s.shapes,1)
m = prs.slide_masters[0]
out.append("="*100)
out.append(f"master: {m.name}")
out.append("layouts: " + ", ".join(l.name for l in prs.slide_layouts))
io.open(r"C:\Users\seabot\Desktop\Thunder\PPT精简\deck-deep.txt","w",encoding="utf-8").write("\n".join(out))
print("ok", len(out))
