import io
BASE = r"D:\Thunder_正式\网页\站"

# ① 指针事件：开屏文字层默认 pointer-events:none，导致鼠标根本到不了画布
c = io.open(BASE + r"\common.css", encoding="utf-8").read()
if "pointer-events:auto !important" not in c:
    c += """

/* 开屏技术字必须能接收鼠标（[data-g] 曾设为 none） */
.gate-title .tech-text{pointer-events:auto !important}
"""
    io.open(BASE + r"\common.css", "w", encoding="utf-8", newline="\n").write(c)
    print("① 已恢复开屏画布的鼠标事件")

# ② 闪电更粗更亮：intensity 1 → 1.6，glow 1 → 1.25（观感更明显）
h = io.open(BASE + r"\home.js", encoding="utf-8").read()
h = h.replace("        glow: 1,\n        intensity: 1,", "        glow: 1.25,\n        intensity: 1.6,")
io.open(BASE + r"\home.js", "w", encoding="utf-8", newline="\n").write(h)
print("② 闪电 intensity 1.6 / glow 1.25")
