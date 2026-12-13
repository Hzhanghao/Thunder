# -*- coding: utf-8 -*-
import io
from pptx import Presentation
p = r"C:\Users\seabot\Desktop\Thunder\PPT精简\观行知意_338_8页精编.pptx"
prs = Presentation(p)
out=[]
out.append(f"slides={len(prs.slides)}  size={prs.slide_width/914400:.2f}x{prs.slide_height/914400:.2f}in")
pics=charts=0
def walk(shapes):
    for sh in shapes:
        if sh.shape_type == 6:
            yield from walk(sh.shapes)
        else:
            yield sh
for i,s in enumerate(prs.slides,1):
    texts=[]; pcount=0; ccount=0
    for sh in walk(s.shapes):
        if sh.shape_type == 13: pcount+=1
        if sh.has_chart: ccount+=1
        if sh.has_text_frame and sh.text_frame.text.strip():
            texts.append(sh.text_frame.text.replace("\n"," / "))
    pics+=pcount; charts+=ccount
    note=s.notes_slide.notes_text_frame.text.strip()
    out.append(f"[{i}] pics={pcount} charts={ccount} notes={len(note)} :: " + " | ".join(texts[:6]))
out.append(f"TOTAL pics={pics} charts={charts}")
alltext="".join(s.notes_slide.notes_text_frame.text for s in prs.slides)
for bad in ["/ 20","20 页","十二分钟"]:
    out.append(f"残留 {bad!r}: {bad in alltext}")
# 检查页脚
for i,s in enumerate(prs.slides,1):
    foot=[sh.text_frame.text for sh in walk(s.shapes) if sh.has_text_frame and ("/ 08" in sh.text_frame.text or "08 /" in sh.text_frame.text)]
    if i in (1,10):
        out.append(f"第{i}页 页脚: {foot}")
io.open(r"C:\Users\seabot\Desktop\Thunder\PPT精简\final-check.txt","w",encoding="utf-8").write("\n".join(out))
print("ok")
