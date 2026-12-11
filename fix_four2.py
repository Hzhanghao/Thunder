import io, re
BASE = r"D:\Thunder_正式\网页\站"

# ---------- ① 技术字：监听容器可配置（画布不挡鼠标 → 文字可选）----------
t = io.open(BASE + r"\tech-text.js", encoding="utf-8").read()
t = t.replace("      labels: true,\n      frame: true,", "      labels: true,\n      frame: true,\n      监听: null,")
t = t.replace("  绑定() {\n    const c = this.容器;", "  绑定() {\n    const c = this.设.监听 || this.容器;")
io.open(BASE + r"\tech-text.js", "w", encoding="utf-8", newline="\n").write(t)
print("① 技术字：鼠标监听可指向外层元素")

# ---------- ② CSS：画布不接收鼠标（恢复文字选中）+ 虚线更细 + 标题入场 ----------
c = io.open(BASE + r"\common.css", encoding="utf-8").read()
c = c.replace(".gate-title .tech-text{pointer-events:auto !important}", ".gate-title .tech-text{pointer-events:none !important}")
c = c.replace("[data-tech] .tech-text{position:absolute;inset:0;display:block;cursor:crosshair;overflow:visible}",
              "[data-tech] .tech-text{position:absolute;inset:0;display:block;pointer-events:none;overflow:visible}")
if "开屏标题入场" not in c:
    c += """

/* 开屏标题入场：雾化 + 上浮 + 渐显 */
.gate-title{opacity:0;filter:blur(18px);transform:translateY(28px)}
.gate.ready .gate-title{animation:gateTitleIn 1s var(--ease) forwards}
@keyframes gateTitleIn{
  to{opacity:1;filter:blur(0);transform:translateY(0)}
}
/* 文字可选择（画布不挡） */
.gate-title,[data-tech]{user-select:text}
.gate-title .tech-text,[data-tech] .tech-text{user-select:none}
"""
    io.open(BASE + r"\common.css", "w", encoding="utf-8", newline="\n").write(c)
    print("② 入场动画 + 可选中 + 画布不挡鼠标")

# 虚线更细
c = io.open(BASE + r"\common.css", encoding="utf-8").read()
io.open(BASE + r"\common.css", "w", encoding="utf-8", newline="\n").write(c)

# ---------- ③ 淡入 0.6 → 0.5s ----------
c = io.open(BASE + r"\common.css", encoding="utf-8").read()
c = c.replace("transition:opacity .6s linear}", "transition:opacity .5s linear}")
io.open(BASE + r"\common.css", "w", encoding="utf-8", newline="\n").write(c)
h = io.open(BASE + r"\home.js", encoding="utf-8").read()
h = h.replace("    setTimeout(() => 幕.remove(), 700);", "    setTimeout(() => 幕.remove(), 600);")
io.open(BASE + r"\home.js", "w", encoding="utf-8", newline="\n").write(h)
print("③ 淡入 0.5s")

# ---------- ④ 导航图标换成应用图标 ----------
for f in ("index.html", "演示.html", "学习.html"):
    p = BASE + "\\" + f
    s = io.open(p, encoding="utf-8").read()
    s = s.replace('<span class="logo-dot"></span>', '<img class="logo-img" id="brandIcon" src="assets/icon-dark.png" alt="" width="18" height="18">')
    io.open(p, "w", encoding="utf-8", newline="\n").write(s)
    print("④ 导航图标已替换:", f)

c = io.open(BASE + r"\common.css", encoding="utf-8").read()
if ".logo-img" not in c:
    c += "\n.logo-img{width:18px;height:18px;border-radius:5px;display:block}\n"
    io.open(BASE + r"\common.css", "w", encoding="utf-8", newline="\n").write(c)
    print("④ 图标样式已加")
