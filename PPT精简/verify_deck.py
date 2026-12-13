# -*- coding: utf-8 -*-
import io, math
from pptx import Presentation
from pptx.util import Emu
p = r"C:\Users\seabot\Desktop\Thunder\PPT精简\观行知意_338_8页精编.pptx"
prs = Presentation(p)
out=[]
W,H = prs.slide_width, prs.slide_height
out.append(f"slides={len(prs.slides)} size={W/914400:.2f}x{H/914400:.2f}")
def walk(shapes, ox=0, oy=0, depth=0):
    for sh in shapes:
        try:
            L=sh.left+ox; T=sh.top+oy; Wd=sh.width; Ht=sh.height
        except Exception:
            continue
        if sh.shape_type == 6:
            yield from walk(sh.shapes, L, T, depth+1)
        else:
            yield sh, L, T, Wd, Ht

def est_lines(text, width_in, pt):
    # 中文按 1em，ASCII/数字按 0.55em
    char_in = pt/72.0
    usable = max(width_in-0.06, 0.2)
    lines=0
    for para in text.split("\n"):
        w=0
        for ch in para:
            w += char_in*(0.55 if ord(ch)<128 else 1.0)
        lines += max(1, math.ceil(w/usable))
    return lines

for i, s in enumerate(prs.slides,1):
    texts=[]
    for sh,L,T,Wd,Ht in walk(s.shapes):
        if sh.has_text_frame and sh.text_frame.text.strip():
            t=sh.text_frame.text.replace("\n"," / ")
            texts.append(t)
            # 越界检查
            if L<0 or T<0 or L+Wd>W+Emu(9144) or T+Ht>H+Emu(9144):
                out.append(f"  [越界] s{i} {sh.name} L={L/914400:.2f} T={T/914400:.2f} R={(L+Wd)/914400:.2f} B={(T+Ht)/914400:.2f}")
            # 粗略溢出检查
            sizes=[r.font.size.pt for para in sh.text_frame.paragraphs for r in para.runs if r.font.size]
            if sizes:
                pt=max(sizes)
                lines=est_lines(sh.text_frame.text, Wd/914400, pt)
                need_h=lines*pt*1.45/72.0
                if need_h > (Ht/914400)*1.25 and (Ht/914400)>0.1:
                    out.append(f"  [疑似溢出] s{i} {sh.name} box={Wd/914400:.2f}x{Ht/914400:.2f} 需≈{need_h:.2f}in {pt}pt :: {t[:40]}")
    out.append(f"[Slide {i}] " + " | ".join(texts[:8]))
    try:
        note=s.notes_slide.notes_text_frame.text.strip()
    except Exception:
        note=""
    out.append(f"   NOTES({len(note)}): {note[:80]}")
io.open(r"C:\Users\seabot\Desktop\Thunder\PPT精简\verify.txt","w",encoding="utf-8").write("\n".join(out))
print("ok")
