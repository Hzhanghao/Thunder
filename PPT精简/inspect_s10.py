# -*- coding: utf-8 -*-
import io, zipfile, re
src = r"D:\files\xwechat_files\wxid_nmu2ga3p2vih29_c722\msg\file\2026-12\观行知意_338方案_技术报告_三色答辩PPT_20页_文本同步版_可编辑_20261212(1).pptx"
z = zipfile.ZipFile(src)
out=[]
xml = z.read('ppt/slides/slide10.xml').decode('utf-8')
for t in re.findall(r'<a:t>([^<]*)</a:t>', xml):
    out.append("TEXT: " + t)
out.append(f"has oMath: {'oMath' in xml}; pic: {'<p:pic' in xml}; graphicFrame: {'graphicFrame' in xml}")
for i in range(1,21):
    x = z.read(f'ppt/slides/slide{i}.xml').decode('utf-8')
    tags = sorted(set(re.findall(r'<p:(graphicFrame|oleObj|pic|grpSp|sp|math)\b', x)))
    out.append(f"slide{i}: {tags}")
io.open(r"C:\Users\seabot\Desktop\Thunder\PPT精简\s10.txt","w",encoding="utf-8").write("\n".join(out))
print("ok")
