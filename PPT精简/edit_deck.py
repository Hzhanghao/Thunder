# -*- coding: utf-8 -*-
"""把 20 页技术报告压缩为 8 页正文（封面 + 8 正文 + 封底 = 10 页）"""
import copy
import io
import os
import shutil
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_THEME_COLOR
from pptx.enum.text import MSO_ANCHOR
from pptx.oxml.ns import qn
from lxml import etree

SRC = r"D:\files\xwechat_files\wxid_nmu2ga3p2vih29_c722\msg\file\2026-12\观行知意_338方案_技术报告_三色答辩PPT_20页_文本同步版_可编辑_20261212(1).pptx"
COPY = r"C:\Users\seabot\Desktop\Thunder\PPT精简\source-20页.pptx"
OUT = r"C:\Users\seabot\Desktop\Thunder\PPT精简\观行知意_338_8页精编.pptx"
if os.path.exists(COPY):
    os.chmod(COPY, 0o666)
    os.remove(COPY)
shutil.copy2(SRC, COPY)
os.chmod(COPY, 0o666)

prs = Presentation(COPY)
slides = list(prs.slides)


def walk(shapes):
    for sh in shapes:
        if sh.shape_type == 6:  # group
            yield from walk(sh.shapes)
        else:
            yield sh


def find(slide, name):
    for sh in walk(slide.shapes):
        if sh.name == name:
            return sh
    raise KeyError(name)


def set_text(shape, lines):
    """整体替换文字：保留第一个 run 的格式，行间用 <a:br/>，不新增段落"""
    tf = shape.text_frame
    paras = list(tf.paragraphs)
    template = None
    for para in paras:
        if para.runs:
            template = copy.deepcopy(para.runs[0]._r)
            break
    if template is None:
        raise RuntimeError(f"{shape.name} 没有可复制的 run")

    # 只保留第一段，清掉其余段落
    for para in paras[1:]:
        para._p.getparent().remove(para._p)

    p = tf.paragraphs[0]
    for child in list(p._p):
        if child.tag != qn("a:pPr"):
            p._p.remove(child)

    for i, line in enumerate(lines):
        if i > 0:
            etree.SubElement(p._p, qn("a:br"))
        r = copy.deepcopy(template)
        t = r.find(qn("a:t"))
        if t is None:
            t = etree.SubElement(r, qn("a:t"))
        t.text = line
        p._p.append(r)


def add_note(slide, x, y, w, h, text, size=12, color=MSO_THEME_COLOR.ACCENT_6, bold=False):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.TOP
    p = tf.paragraphs[0]
    r = p.add_run()
    r.text = text
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.name = "+mn-lt"
    r.font.color.theme_color = color
    rPr = r._r.get_or_add_rPr()
    for tag in ("a:ea", "a:cs"):
        el = rPr.find(qn(tag))
        if el is None:
            el = etree.SubElement(rPr, qn(tag))
        el.set("typeface", "+mn-ea" if tag == "a:ea" else "+mn-cs")
    return tb


# ---------- 逐页修改（按原始页序）----------

# B1 结论（原 3 页）
s_result = slides[2]

# B2 赛题与数据（原 4 页）：并入长尾一句
s_data = slides[3]
add_note(s_data, 0.66, 6.10, 6.4, 0.55,
         "长尾：40 类中最少 3 段、最多 55 段；23 / 40 类不足 10 段。", size=12)

# B3 架构（原 6 页）

# B4 三分支（原 7 页）
s_branch = slides[6]
set_text(find(s_branch, "TextBox 4"), ["方法 / 三分支"])
set_text(find(s_branch, "TextBox 5"), ["三条分支：R34 主判断", "DINO 局部 · S3D 条件"])
find(s_branch, "TextBox 5").width = Inches(7.6)

set_text(find(s_branch, "TextBox 22"), ["R34"])
set_text(find(s_branch, "TextBox 23"), ["32 帧 · 128×128 · 70.39%"])
set_text(find(s_branch, "TextBox 24"), ["DINO"])
set_text(find(s_branch, "TextBox 25"), ["区域视图 · 单独 52.15%"])
set_text(find(s_branch, "TextBox 26"), ["S3D"])
set_text(find(s_branch, "TextBox 27"), ["16 帧 · 160×160 · 49.57%"])

set_text(find(s_branch, "TextBox 30"), ["327 → 338"])
set_text(find(s_branch, "TextBox 31"), ["三支 70.39 / 52.15 / 49.57%，融合 72.53%"])
find(s_branch, "TextBox 31").width = Inches(8.0)
find(s_branch, "TextBox 23").width = Inches(4.37)
find(s_branch, "TextBox 27").width = Inches(4.37)
find(s_branch, "TextBox 30").width = Inches(2.8)

# B5 融合 + 复判（原 10 页）
s_fusion = slides[9]
set_text(find(s_fusion, "TextBox 41"), ["29/35 复判再纠正 3 段（335 → 338）；长度项口径仍待赛事确认。"])
find(s_fusion, "TextBox 41").width = Inches(9.6)

# B6 演进（原 12 页）
s_evo = slides[11]
set_text(find(s_evo, "TextBox 5"), ["从 327 到 338：每一步补什么"])
find(s_evo, "TextBox 5").width = Inches(7.2)

# B7 逐类 + 错例 + 人物（原 14 页）
s_class = slides[13]
add_note(s_class, 0.66, 6.26, 11.9, 0.3,
         "错例集中在倒饮料与搅拌（4 次）；user1 / user16 / user23 准确率 65.1% / 80.7% / 69.5%。", size=12)

# B8 总结 + 合规 + 边界（原 18 页）
s_sum = slides[17]
stray = find(s_sum, "TextBox 44")
stray._element.getparent().remove(stray._element)
add_note(s_sum, 0.66, 6.02, 11.9, 0.55,
         "合规：仅用深度 + 红外 · 93.15M 参数 · 466/466 CPU 复验一致；"
         "边界：历史日志缺失、长度项口径待确认、替代候选最高 332。",
         size=13.5, color=MSO_THEME_COLOR.TEXT_1)

# ---------- 删除多余页 ----------
keep_idx = [0, 2, 3, 5, 6, 9, 11, 13, 17, 19]
to_delete = [i for i in range(len(slides)) if i not in keep_idx]
xml_slides = prs.slides._sldIdLst
ids = list(xml_slides)
for i in sorted(to_delete, reverse=True):
    rId = ids[i].get(qn("r:id"))
    prs.part.drop_rel(rId)
    xml_slides.remove(ids[i])

assert len(prs.slides) == 10, len(prs.slides)

# ---------- 页码：封面无、正文 01/08 - 08/08、封底无 ----------
footer_names = ["footer"]
for new_i, s in enumerate(prs.slides):
    nums = []
    for sh in walk(s.shapes):
        if sh.has_text_frame and "/ 20" in sh.text_frame.text:
            nums.append(sh)
    for sh in nums:
        if 1 <= new_i <= 8:
            set_text(sh, [f"{new_i:02d} / 08"])
        else:
            set_text(sh, [""])

# ---------- 讲稿备注 ----------
notes = {
    1: "各位评委好，我们是咕咕嘎嘎队，提交的是“观行知意”人体日常行为识别方案。封面上的 338，是公开验证 466 段里答对的段数。接下来八分钟，我用八页正文先给结论，再说明这个数字怎么来的、边界在哪。",
    2: "先看结论：封存权重在 466 段公开验证上答对 338 段，准确率 72.53%，宏平均 F1 65.50%，比 327 段版本净增 11 段。模型总参数 9315 万，低于一亿上限；RTX 3080 Ti 上初始化加整批推理 113.9 秒；提交的匿名输入版在 CPU 上复跑，466 个预测逐条一致。",
    3: "赛题输入只有两路图像：深度伪彩按 RGB、红外只读灰度，按帧号对齐成四通道片段，最多 32 对、单帧 304×228，输出 40 类。数据按人物切分：1995 训练、466 公开验证、470 隐藏测试，同一人物不跨集合。难点在长尾：40 类中最少 3 段、最多 55 段，23 类不足 10 段。",
    4: "整体是三分支加两次条件处理：R34 主判断，DINO 看运动区域局部，S3D 补短时序；三支概率先融合得 Q，只有 S3D 上界可能改变第一名时才按 0.8Q 加 0.2P_S 写入；若第一名是深蹲或弓步，再交给动作对复判。所有组件封在同一份权重文件里。",
    5: "三条分支各有分工：R34 用 32 帧、128 见方，三尺度推理，单独 70.39%，是底座；DINOv2-S 取四个运动区域视图，单独 52.15%，错误分布与 R34 不重合，所以保留；S3D 读 16 帧 160 见方，单独 49.57%，只在可能改变 top-1 时执行，466 段里 396 段直接跳过。",
    6: "融合不是简单投票：Q 由 P_R 的 0.75 次方、P_D 的 0.25 次方、P_L 的 0.5 次方相乘再归一化；未剪枝时最终用 0.8Q 加 0.2P_S。长度项实际描述片段长度，正式口径仍待赛事确认。之后 29/35 复判把 3 段弓步纠正，335 升到 338，其他正确答案不减少。",
    7: "这条线是最终版采用的主线路：历史 R34 soup 327 段，全景重训 328，加 DINO 332，改加权几何融合 333，加长度项 334，加 20% S3D 335，最后深蹲弓步复判到 338，准确率 72.53%。相邻结果来自不同阶段检查点，不能把差值当成单模块的独立贡献。",
    8: "逐类看，动作稳定或方向明确的类别表现最好，Wash face、Lie down 的 F1 都是 1.000，Walk 0.952；短板集中在静态、远距离和手部小动作，手机、电视、游戏 F1 为 0，共 15 段。错例集中在倒饮料与搅拌 4 次；按人物看，user1、user16、user23 准确率分别是 65.1%、80.7%、69.5%，人物差异没有被总体指标掩盖。",
    9: "总结一句：这次提升来自补缺口，不是换大模型。固定主分支加四个针对性模块，把公开验证从 327 推到 338。合规上只用深度与红外、参数 9315 万、466 条 CPU 复验一致；边界也要说清：历史日志缺失、长度项口径待确认、替代候选最高 332，338 只对应封存权重。下一轮先处理零 F1 类、复制局部判别器、降低部署开销。",
    10: "我的汇报到这里，谢谢各位评委，欢迎提问和批评指正。",
}
for i, s in enumerate(prs.slides, 1):
    if i in notes:
        s.notes_slide.notes_text_frame.text = notes[i]

if os.path.exists(OUT):
    os.chmod(OUT, 0o666)
prs.save(OUT)
print("saved", OUT, len(prs.slides))


