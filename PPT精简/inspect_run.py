# -*- coding: utf-8 -*-
import io
from pptx import Presentation
src = r"D:\files\xwechat_files\wxid_nmu2ga3p2vih29_c722\msg\file\2026-12\观行知意_338方案_技术报告_三色答辩PPT_20页_文本同步版_可编辑_20261212(1).pptx"
prs = Presentation(src)
out=[]
def walk(shapes):
    for sh in shapes:
        if sh.shape_type == 6:
            yield from walk(sh.shapes)
        else:
            yield sh
targets = [(2,'TextBox 5'),(2,'TextBox 13'),(3,'TextBox 30'),(5,'TextBox 5'),(6,'TextBox 22'),(9,'TextBox 41')]
for si,name in targets:
    for sh in walk(prs.slides[si].shapes):
        if sh.name==name and sh.has_text_frame:
            out.append(f"--- slide{si+1} {name} ---")
            for p in sh.text_frame.paragraphs:
                for r in p.runs:
                    col=None
                    try: col=str(r.font.color.rgb)
                    except Exception: pass
                    out.append(f"  run text={r.text!r} font={r.font.name} size={r.font.size.pt if r.font.size else None} bold={r.font.bold} color={col}")
                    out.append("  rPr=" + r._r.xml[:600].replace("\n"," "))
            break
io.open(r"C:\Users\seabot\Desktop\Thunder\PPT精简\run-style.txt","w",encoding="utf-8").write("\n".join(out))
print("ok")
