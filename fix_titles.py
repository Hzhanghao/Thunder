import io
BASE = r"D:\Thunder_正式\网页\站"

# ① CSS：画布覆盖 + 底字隐藏
c = io.open(BASE + r"\common.css", encoding="utf-8").read()
if ".tech-base" not in c:
    c += """

/* 标题技术感悬停：画布盖在文字上，文字隐藏（画布自己绘制） */
[data-tech]{position:relative}
[data-tech] .tech-base{display:inline-block}
[data-tech].tech-on .tech-base{opacity:0}
[data-tech] .tech-text{position:absolute;inset:0;display:block;cursor:crosshair;overflow:visible}
[data-tech] .tech-text canvas{display:block;width:100%;height:100%}
"""
io.open(BASE + r"\common.css", "w", encoding="utf-8", newline="\n").write(c)
print("① 标题技效样式已加")

# ② home.js：首页挂载
h = io.open(BASE + r"\home.js", encoding="utf-8").read()
if "挂标题技效" not in h:
    h = h.replace("import { 技术字 } from './tech-text.js';",
                  "import { 技术字 } from './tech-text.js';\nimport { 挂标题技效 } from './tech-titles.js';")
    h = h.replace("  更新图标();", "  更新图标();\n  setTimeout(() => 挂标题技效(), 400);", 1)
    io.open(BASE + r"\home.js", "w", encoding="utf-8", newline="\n").write(h)
    print("② 首页已挂载")

# ③ 学习页
l = io.open(BASE + r"\学习.html", encoding="utf-8").read()
if "挂标题技效" not in l:
    l = l.replace("import { 选项轮盘 } from './option-wheel.js';",
                  "import { 选项轮盘 } from './option-wheel.js';\nimport { 挂标题技效 } from './tech-titles.js';")
    l = l.replace("  轮盘.设置主题?.(根.dataset.theme === 'dark');",
                  "  轮盘.设置主题?.(根.dataset.theme === 'dark');\n  setTimeout(() => 挂标题技效(), 300);")
    io.open(L, "w", encoding="utf-8", newline="\n").write(l) if False else io.open(BASE + r"\学习.html", "w", encoding="utf-8", newline="\n").write(l)
    print("③ 学习页已挂载")

# ④ 实心按钮悬停反色（提高选择器权重）
c = io.open(BASE + r"\common.css", encoding="utf-8").read()
c = c.replace(".btn-solid:hover{background:transparent !important;color:var(--ink) !important;border-color:var(--ink) !important}",
              "a.btn-solid:hover,button.btn-solid:hover,.btn-solid:hover{background:transparent !important;color:var(--ink) !important;border-color:var(--ink) !important}")
io.open(BASE + r"\common.css", "w", encoding="utf-8", newline="\n").write(c)
print("④ 实心按钮反色权重提高")
