# -*- coding: utf-8 -*-
"""① 淡化 1s ② 卡片改 flex-grow 挤压（非等比缩放）③ 删滚动文字条 ④ 演示页压到一屏"""
import io
import re

BASE = r"D:\Thunder_正式\网页\站"
IDX = BASE + r"\index.html"
CSS = BASE + r"\common.css"
HO = BASE + r"\home.js"
DEMO_CSS = BASE + r"\demo.css"

# ---------- ① 淡化 2s → 1s ----------
c = io.open(CSS, encoding="utf-8").read()
c = c.replace("transition:opacity 2s linear}", "transition:opacity 1s linear}")
io.open(CSS, "w", encoding="utf-8", newline="\n").write(c)
j = io.open(HO, encoding="utf-8").read()
j = j.replace("    幕.classList.add('curtain--out');       // 2s 淡出\n    setTimeout(() => 幕.remove(), 2100);",
              "    幕.classList.add('curtain--out');       // 1s 淡出\n    setTimeout(() => 幕.remove(), 1100);")
io.open(HO, "w", encoding="utf-8", newline="\n").write(j)
print("① 淡化改为 1s")

# ---------- ② 卡片：flex-grow 挤压 ----------
c = io.open(CSS, encoding="utf-8").read()
# 去掉等比缩放规则
c = re.sub(r"\n/\* 两张入口卡：默认小、悬停放大 2\.2 倍 \*/[\s\S]*?\n\.entry-grid\{min-height:[^}]*\}\n", "\n", c)
c = c.replace("""
/* 卡片默认更紧凑（hover 时再放大 2.2 倍） */
.entries.home-first .entry-grid{max-width:900px;margin-inline:auto}
.entry-card{min-height:clamp(170px,24vh,240px) !important;padding:clamp(16px,2vw,26px)}
.entry-card .entry-body h4{font-size:clamp(22px,2.6vw,34px)}
.entry-card .entry-body p{font-size:calc(13px*var(--fs))}
""", "")
c += """

/* ===== 入口卡：flex-grow 挤压（鼠标在哪张，哪张变宽，另一张被挤窄）===== */
.entries .entry-grid{display:flex;gap:clamp(14px,2vw,22px);align-items:stretch;min-height:clamp(220px,34vh,360px)}
.entries .entry-card{flex:1 1 0%;min-width:0;transition:flex-grow .55s var(--ease),background .3s,box-shadow .3s;
  transform:none !important}
.entries .entry-card:hover,.entries .entry-card.is-hover{flex-grow:2.3;box-shadow:0 24px 70px rgba(0,0,0,.45)}
.entries .entry-card .entry-body h4{font-size:clamp(22px,2.4vw,34px);white-space:nowrap}
.entries .entry-card .entry-body p{font-size:calc(13px*var(--fs))}
.entries .entry-card:hover .entry-body h4,.entries .entry-card.is-hover .entry-body h4{font-size:clamp(26px,3vw,44px)}
.entries .entry-card:hover .entry-body p{max-width:34ch}
"""
io.open(CSS, "w", encoding="utf-8", newline="\n").write(c)
print("② 卡片改为 flex-grow 挤压")

# ---------- ③ 删滚动文字条 ----------
h = io.open(IDX, encoding="utf-8").read()
h2 = re.sub(r'\s*<div class="hero-marquee"[\s\S]*?</div>\n', "\n", h, count=1)
if h2 != h:
    io.open(IDX, "w", encoding="utf-8", newline="\n").write(h2)
    print("③ 滚动文字条已删")
else:
    print("③ 未找到滚动文字条")

# ---------- ④ 演示页压到一屏 ----------
d = io.open(DEMO_CSS, encoding="utf-8").read()
d = d.replace(".demo-main{padding-top:calc(var(--nav-h) + 18px);min-height:100vh;display:flex;flex-direction:column;gap:clamp(14px,2vh,22px);",
              ".demo-main{padding-top:calc(var(--nav-h) + 10px);height:100vh;overflow:hidden;display:flex;flex-direction:column;gap:8px;")
d = d.replace("padding-bottom:clamp(20px,4vh,44px)}", "padding-bottom:12px}")
d = d.replace("  height:clamp(340px,56vh,620px);", "  height:clamp(240px,46vh,460px);")
d = d.replace(".readout{display:grid;gap:8px}", ".readout{display:grid;gap:6px}")
d = d.replace(".subtitle{margin:0;min-height:1.6em;font-size:clamp(19px,2.4vw,30px)",
              ".subtitle{margin:0;min-height:1.4em;font-size:clamp(17px,2vw,24px)")
d = d.replace(".controls{display:grid;gap:12px}", ".controls{display:grid;gap:8px;flex:0 0 auto}")
d = d.replace(".chips{display:flex;flex-wrap:wrap;gap:8px}", ".chips{display:flex;flex-wrap:wrap;gap:6px;overflow:hidden;max-height:74px}")
d = d.replace(".chip{padding:9px 16px;", ".chip{padding:7px 13px;")
d = d.replace(".input{padding:12px 18px;", ".input{padding:10px 16px;")
io.open(DEMO_CSS, "w", encoding="utf-8", newline="\n").write(d)
print("④ 演示页压缩到一屏")
