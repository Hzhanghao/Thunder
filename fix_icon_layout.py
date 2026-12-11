import io, re
BASE = r"D:\Thunder_正式\网页\站"

# ① 图标接入三个页面（浅/深两种，跟随系统）
for f in ("index.html","演示.html","学习.html"):
    p = BASE + "\\" + f
    t = io.open(p, encoding="utf-8").read()
    if "icon-light.png" not in t:
        t = t.replace("</head>", '  <link rel="icon" href="assets/icon-light.png" sizes="512x512">\n'
                                 '  <link rel="icon" href="assets/icon-dark.png" sizes="512x512" media="(prefers-color-scheme: dark)">\n'
                                 '  <link rel="apple-touch-icon" href="assets/icon-light.png">\n</head>')
        io.open(p, "w", encoding="utf-8", newline="\n").write(t)
        print("图标已接入:", f)

# ② 演示页：把字幕挪进 controls，舞台独占第一行（消除中间空白）
h = io.open(BASE + r"\演示.html", encoding="utf-8").read()
读 = re.search(r'\s*<div class="readout">[\s\S]*?</div>\n', h)
if 读:
    h = h.replace(读.group(0), "\n")
    # 把字幕 + 解释卡插到 controls 里第一行
    h = h.replace('<section class="controls">\n    <div class="input-row">',
                  '<section class="controls">\n    <p class="subtitle" id="subtitle">点一张话题卡，或者按下说话</p>\n'
                  '    <div class="explain" id="explain" hidden></div>\n    <div class="input-row">')
    io.open(BASE + r"\演示.html", "w", encoding="utf-8", newline="\n").write(h)
    print("字幕已挪入输入区（舞台独占一行）")

# ③ CSS：两行 grid，舞台吃满，控件紧凑
c = io.open(BASE + r"\demo.css", encoding="utf-8").read()
c += """

/* ===== 最终：两行（舞台 / 字幕+输入），中间无空白 ===== */
.demo-main{display:grid !important; grid-template-rows:minmax(0,1fr) auto !important;
  height:calc(100vh - var(--nav-h)) !important; margin-top:var(--nav-h) !important;
  padding:8px 0 10px !important; gap:10px !important; overflow:hidden !important; box-sizing:border-box}
.stage-wrap{display:block !important; min-height:0 !important; height:auto !important; margin:0 !important}
.stage{height:100% !important; min-height:0 !important}
.controls{display:flex !important; flex-direction:column !important; gap:8px !important; margin:0 !important}
.subtitle{margin:0 !important}
"""
io.open(BASE + r"\demo.css", "w", encoding="utf-8", newline="\n").write(c)
print("CSS：两行 grid 已应用")
