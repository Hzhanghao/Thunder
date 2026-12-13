# -*- coding: utf-8 -*-
import sys, io, json
from pptx import Presentation
from pptx.util import Emu

src = r"D:\files\xwechat_files\wxid_nmu2ga3p2vih29_c722\msg\file\2026-12\观行知意_338方案_技术报告_三色答辩PPT_20页_文本同步版_可编辑_20261212(1).pptx"
prs = Presentation(src)
out = []
out.append(f"slide size: {prs.slide_width} x {prs.slide_height}  ({prs.slide_width/914400:.2f} x {prs.slide_height/914400:.2f} in)")
out.append(f"slides: {len(prs.slides)}")
for i, s in enumerate(prs.slides, 1):
    out.append("="*90)
    out.append(f"[Slide {i}] layout={s.slide_layout.name}  shapes={len(s.shapes)}")
    try:
        notes = s.notes_slide.notes_text_frame.text.strip()
    except Exception:
        notes = ""
    if notes:
        out.append("  NOTES: " + notes.replace("\n", " | ")[:400])
    for sh in s.shapes:
        t = sh.shape_type
        name = sh.name
        geom = ""
        try:
            geom = f"({sh.left/914400:.2f},{sh.top/914400:.2f}) {sh.width/914400:.2f}x{sh.height/914400:.2f}in"
        except Exception:
            pass
        if sh.has_text_frame:
            txt = " / ".join(p.text for p in sh.text_frame.paragraphs if p.text.strip())
            sizes = set()
            for p in sh.text_frame.paragraphs:
                for r in p.runs:
                    if r.font.size: sizes.add(r.font.size.pt)
            out.append(f"  TEXT {name!r} {geom} size={sorted(sizes)} :: {txt[:300]}")
        elif sh.has_table:
            rows = len(sh.table.rows); cols = len(sh.table.columns)
            cell_txt = " | ".join(c.text.replace("\n"," ") for c in sh.table.rows[0].cells)
            out.append(f"  TABLE {name!r} {geom} {rows}x{cols} :: {cell_txt[:200]}")
        elif sh.has_chart:
            out.append(f"  CHART {name!r} {geom}")
        elif sh.shape_type == 13:
            out.append(f"  PICTURE {name!r} {geom}")
        else:
            out.append(f"  {t} {name!r} {geom}")
io.open(r"C:\Users\seabot\Desktop\Thunder\PPT精简\deck-structure.txt", "w", encoding="utf-8").write("\n".join(out))
print("done", len(prs.slides))
