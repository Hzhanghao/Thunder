# -*- coding: utf-8 -*-
"""5 项改动：
① 开屏删掉「点击进入/Enter」按钮与提示，只保留回车进站
② 进站：黑幕 1.35s → 2s 淡入「让声音看得见」
③ 顺序：让声音看得见 → 开始使用 → 关于惊蛰 → 关于我们
④ 按钮文案：开始使用 / 关于惊蛰 / 关于我们
⑤ 两卡默认更小、hover 放大 2.2 倍；文字浮现位移 +50%
"""
import io
import re

BASE = r"D:\Thunder_正式\网页\站"
IDX = BASE + r"\index.html"
HO = BASE + r"\home.js"
CSS = BASE + r"\common.css"

# ---------------- ① 删按钮与提示 ----------------
h = io.open(IDX, encoding="utf-8").read()
h = re.sub(r'\s*<p class="gate-hint"[\s\S]*?</p>', "", h, count=1)
h = re.sub(r'\s*<button class="enter-btn" id="enterBtn"[\s\S]*?</button>', "", h, count=1)
h = re.sub(r'\s*<p class="gate-meta"[\s\S]*?</p>', "", h, count=1)
print("① 开屏按钮与提示已删")

# ---------------- ③ 顺序：hero 提到 entries 前 ----------------
hero = re.search(r'    <section class="hero">[\s\S]*?</section>\n', h)
entries = re.search(r'    <section class="entries home-first" id="entries">[\s\S]*?</section>\n', h)
if hero and entries:
    hd, ed = hero.group(0), entries.group(0)
    # 先都删掉，再按 新顺序 插回：hero → entries
    h = h.replace(hd, "@@H@@").replace(ed, "@@E@@")
    h = h.replace("@@H@@", hd).replace("@@E@@", ed)
    # 若当前是 entries 在前，交换
    if h.find('id="entries"') < h.find('class="hero"'):
        h = h.replace(hd, "@@X@@").replace(ed, hd).replace("@@X@@", ed)
    print("③ 顺序：hero（让声音看得见）在前")
else:
    print("③ FAIL：找不到 hero/entries")

# 入口区标题改为「开始使用」
h = h.replace('<p class="eyebrow reveal">惊蛰 · 手语辅助</p>', '<p class="eyebrow reveal">开始使用</p>')
h = h.replace('<h3 class="sec-title reveal home-title">选择你要去的地方</h3>', '<h3 class="sec-title reveal home-title">从这里开始</h3>')

# ---------------- ④ hero 三个按钮 ----------------
h = re.sub(
    r'<div class="hero-actions reveal">[\s\S]*?</div>',
    '''<div class="hero-actions reveal">
          <a class="btn btn-solid" href="#entries">开始使用</a>
          <a class="btn btn-ghost" href="#about">关于惊蛰</a>
          <a class="btn btn-ghost" href="#about-us">关于我们</a>
        </div>''',
    h, count=1)
print("④ 按钮改为：开始使用 / 关于惊蛰 / 关于我们")

# ---------------- ③ 页脚改成「关于我们」区块 ----------------
h = h.replace('<footer class="footer" id="contact">', '<footer class="footer" id="about-us">')
h = h.replace('<p class="foot-brand">惊蛰</p>', '<h3 class="sec-title" style="margin:0 0 8px">关于我们</h3>\n          <p class="foot-brand">惊蛰</p>')
print("③ 页脚改为「关于我们」区块")

# 页脚导航更新
h = h.replace('<a href="index.html">手语翻译</a>', '<a href="演示.html">手语翻译</a>')
h = h.replace('<a href="学习.html">手语学习</a>', '<a href="学习.html">手语学习</a>')

io.open(IDX, "w", encoding="utf-8", newline="\n").write(h)

# ---------------- ② 黑幕 + 回车进站 ----------------
j = io.open(HO, encoding="utf-8").read()
j = re.sub(r"  const 进站 = \(\) => 进入站点\(\);\n  document\.getElementById\('enterBtn'\)\.addEventListener\('click', 进站\);",
           "  const 进站 = () => 进入站点();", j)
if "黑幕" not in j:
    j = j.replace("function 进入站点() {", '''function 进入站点() {''')
    黑幕函数 = '''
/** 黑幕：先纯黑 1.35 秒，再用 2 秒淡入「让声音看得见」 */
function 播放黑幕过渡(回稳) {
  const 幕 = document.createElement('div');
  幕.className = 'curtain';
  document.body.appendChild(幕);
  setTimeout(() => {
    幕.classList.add('curtain--out');       // 2s 淡出
    setTimeout(() => 幕.remove(), 2100);
    回稳 && 回稳();
  }, 1350);
}
'''
    j = j.replace("function 进入站点() {", 黑幕函数 + "\nfunction 进入站点() {", 1)
    # 进站时启动黑幕
    j = j.replace("  toast('欢迎来到惊蛰');", "  播放黑幕过渡(() => window.__reveal?.检查?.());\n  toast('欢迎来到惊蛰');", 1)
    print("② 黑幕过渡已加（1.35s 黑 → 2s 淡入）")
else:
    print("② 已有黑幕")

io.open(HO, "w", encoding="utf-8", newline="\n").write(j)

# ---------------- ⑤ CSS ----------------
c = io.open(CSS, encoding="utf-8").read()

# 文字浮现位移 30 → 45（+50%）
c = c.replace(".reveal{opacity:.04;transform:translateY(30px);filter:blur(18px);",
              ".reveal{opacity:.04;transform:translateY(45px);filter:blur(18px);")
c = c.replace("transform:translateY(26px)", "transform:translateY(39px)")

# 黑幕样式
if ".curtain{" not in c:
    c += """

/* 进站黑幕：1.35s 纯黑 → 2s 淡出 */
.curtain{position:fixed;inset:0;z-index:70;background:#000;opacity:1;pointer-events:none;
  transition:opacity 2s linear}
.curtain--out{opacity:0}

/* 两张入口卡：默认小、悬停放大 2.2 倍 */
.entry-grid{align-items:center}
.entry-card{transform:scale(.86);transform-origin:center;transition:transform .45s var(--ease),background .3s,box-shadow .3s;
  position:relative;z-index:1}
.entry-card:hover{transform:scale(2.2);z-index:30;box-shadow:0 30px 80px rgba(0,0,0,.55)}
.entry-grid{min-height:clamp(260px,38vh,420px)}
"""
    print("⑤ CSS：黑幕 + 卡片缩放 + 位移 +50%")

io.open(CSS, "w", encoding="utf-8", newline="\n").write(c)
print("完成")
