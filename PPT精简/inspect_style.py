# -*- coding: utf-8 -*-
import io, re, zipfile
from pptx import Presentation

src = r"D:\files\xwechat_files\wxid_nmu2ga3p2vih29_c722\msg\file\2026-12\观行知意_338方案_技术报告_三色答辩PPT_20页_文本同步版_可编辑_20261212(1).pptx"
prs = Presentation(src)
# 主题色
theme = prs.slide_masters[0].part.package.part_related_by  # not used
z = zipfile.ZipFile(src)
names = [n for n in z.namelist() if n.startswith('ppt/theme/')]
out=[]
for n in names[:1]:
    xml = z.read(n).decode('utf-8')
    for m in re.finditer(r'<a:(dk1|lt1|dk2|lt2|accent[1-6])>\s*<a:(srgbClr val="([0-9A-Fa-f]{6})"|sysClr[^/]*lastClr="([0-9A-Fa-f]{6})")', xml):
        out.append(f"{m.group(1)} = {m.group(3) or m.group(4)}")
    fonts = re.findall(r'<a:latin typeface="([^"]*)"', xml)
    out.append("theme fonts: " + ", ".join(fonts[:6]))
out.append("--- slide 10 shapes xml tags ---")
s = prs.slides[9]
for sh in s.shapes:
    xml = sh._element.xml
    tag = sh._element.tag.split('}')[-1]
    has_math = 'oMath' in xml or 'a14:m' in xml
    out.append(f"{tag} name={sh.name} math={has_math} len={len(xml)}")
    if has_math:
        out.append(xml[:1500])
out.append("--- sample run formatting ---")
for idx in [2,3,6,9,11,13,17]:
    sl = prs.slides[idx]
    for sh in sl.shapes:
        if sh.has_text_frame and sh.text_frame.text.strip():
            r = sh.text_frame.paragraphs[0].runs[0] if sh.text_frame.paragraphs[0].runs else None
            if r is not None:
                c = None
                try:
                    c = r.font.color.rgb
                except Exception:
                    pass
                out.append(f"slide{idx+1} {sh.name!r} font={r.font.name} size={r.font.size.pt if r.font.size else None} bold={r.font.bold} color={c} :: {sh.text_frame.text[:30]!r}")
            break
io.open(r"C:\Users\seabot\Desktop\Thunder\PPT精简\deck-style.txt","w",encoding="utf-8").write("\n".join(out))
print("done")
