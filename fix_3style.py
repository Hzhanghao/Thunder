# -*- coding: utf-8 -*-
"""① 轮盘深浅色反色 ② 舞台用原比例等比放大占满 ③ 输入框 Apple 风格"""
import io
import re

BASE = r"D:\Thunder_正式\网页\站"
WCSS = BASE + r"\option-wheel.css"
DCSS = BASE + r"\demo.css"
DJS = BASE + r"\demo.js"

# ---------- ① 轮盘主题色 ----------
w = io.open(WCSS, encoding="utf-8").read()
w += """

/* 深浅色反色：浅色模式用深字、选中更黑；深色模式白字 */
.option-wheel{--ow-text-color:#7d828d;--ow-active-color:#ffffff}
[data-theme="light"] .option-wheel{--ow-text-color:#9a9ea8;--ow-active-color:#0d0d0d}
"""
io.open(WCSS, "w", encoding="utf-8", newline="\n").write(w)
print("① 轮盘已支持深浅色反色")

# ---------- ② 舞台：原比例（约 1.9:1）等比放大，占满宽度、边距很小 ----------
j = io.open(DJS, encoding="utf-8").read()
旧 = re.search(r"/\*\* 16:9 画幅[\s\S]*?new ResizeObserver\(适配一屏\)\.observe\(控\);\n\}\n", j)
新 = '''/** 舞台：按改造前的原始比例（约 1.9:1）等比放大，尽量占满，边距很小 */
function 适配一屏() {
  const 主 = document.querySelector('.demo-main');
  const 台 = document.querySelector('.stage');
  const 控 = document.querySelector('.controls');
  if (!主 || !台 || !控) return;
  const 比例 = 1.9;                     // 改造前的原始宽高比
  const 可用宽 = innerWidth - 24;        // 左右各留 12px
  const 顶 = 主.getBoundingClientRect().top;
  const 可用高 = innerHeight - 顶 - 控.offsetHeight - 24;
  if (可用高 < 160 || 可用宽 < 200) return;
  let 宽 = 可用宽;
  let 高 = 宽 / 比例;
  if (高 > 可用高) { 高 = 可用高; 宽 = 高 * 比例; }
  台.style.width = Math.round(宽) + 'px';
  台.style.height = Math.round(高) + 'px';
  台.style.marginInline = 'auto';
}
window.addEventListener('resize', 适配一屏);
if (window.ResizeObserver) {
  const 控 = document.querySelector('.controls');
  if (控) new ResizeObserver(适配一屏).observe(控);
}
'''
if 旧:
    j = j[:旧.start()] + 新 + j[旧.end():]
    io.open(DJS, "w", encoding="utf-8", newline="\n").write(j)
    print("② 舞台改为原比例等比放大")

# ---------- ③ 输入框 Apple 风格 ----------
d = io.open(DCSS, encoding="utf-8").read()
d += """

/* ===== 输入区：Apple 风格（圆角、细边、轻背景、无重阴影） ===== */
.demo-main .controls{padding:0 !important}
.input-row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.demo-main .input{
  flex:1 1 320px;min-width:220px;height:44px;padding:0 14px;
  border-radius:12px;border:1px solid var(--line);
  background:var(--surface-2);color:var(--ink);
  font-size:calc(14px*var(--fs));letter-spacing:.01em;
  outline:none;appearance:none;box-shadow:none;
  transition:border-color .2s ease,background .2s ease;
}
.demo-main .input::placeholder{color:var(--ink-3)}
.demo-main .input:focus{border-color:var(--ink-3);background:var(--surface-3)}
.demo-main .input.self-pick{
  flex:0 0 240px;max-width:280px;
  background-image:linear-gradient(45deg,transparent 50%,var(--ink-3) 50%),linear-gradient(135deg,var(--ink-3) 50%,transparent 50%);
  background-position:calc(100% - 18px) 19px,calc(100% - 13px) 19px;
  background-size:5px 5px,5px 5px;background-repeat:no-repeat;
  padding-right:34px;
}
.hint-row{display:flex;gap:16px;align-items:center;padding:2px 2px 0}
.hint-row .link{background:none;border:0;padding:0;color:var(--ink-3);font-size:calc(12px*var(--fs));cursor:pointer}
.hint-row .link:hover{color:var(--ink)}
.hint-row .talk{height:40px;padding:0 18px;border-radius:10px}
"""
io.open(DCSS, "w", encoding="utf-8", newline="\n").write(d)
print("③ 输入框已改 Apple 风格")
