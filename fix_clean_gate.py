# -*- coding: utf-8 -*-
"""① 开屏去掉闪电，改成干净深色渐变（闪电不好看，先撤）
   ② 进站后强制显示首屏内容（窄窗口也保证有东西）"""
import io

BASE = r"D:\Thunder_正式\网页\站"
HO = BASE + r"\home.js"
CSS = BASE + r"\common.css"

h = io.open(HO, encoding="utf-8").read()

# ① 不再初始化闪电/液态，改成纯 CSS 背景
旧 = """  try {
    // 开屏背景：闪电（惊蛰=春雷）。想换回液态，把下面这行改成 new 液态背景(...)
    液态 = new 闪电背景($('#liquid'));
    液态.设置主题?.(document.documentElement.dataset.theme === 'dark');
  } catch (e) {
    console.warn('液态着色器启动失败，用渐变兜底', e);
    $('#liquid').style.background = 'radial-gradient(60% 60% at 30% 20%,#1d3b45,#0b0d12 70%)';
  }"""
新 = """  // 开屏背景：暂时用干净的深色渐变（闪电/液态都先撤下，等确定风格再加）
  液态 = null;
  const 画布 = document.getElementById('liquid');
  if (画布) 画布.style.display = 'none';"""
if 旧 in h:
    h = h.replace(旧, 新)
    print("开屏：闪电已撤，改纯 CSS 渐变")
else:
    print("锚点未命中（可能已改过）")

# ② 进站时强制显示首屏内容
h = h.replace("  toast('欢迎来到惊蛰');",
"""  // 强制显示首屏内的内容（窄窗口/观察器未触发时的保险）
  requestAnimationFrame(() => {
    const 首屏范围 = innerHeight * 1.2;
    [...document.querySelectorAll('.reveal')].forEach((el, i) => {
      const r = el.getBoundingClientRect();
      if (r.top < 首屏范围) setTimeout(() => el.classList.add('in'), Math.min(i * 60, 600));
    });
    window.__reveal?.检查?.();
  });
  toast('欢迎来到惊蛰');""")

io.open(HO, "w", encoding="utf-8", newline="\n").write(h)
print("home.js：进站强制显示首屏")

# ③ CSS：开屏背景
c = io.open(CSS, encoding="utf-8").read()
if "干净渐变" not in c:
    c += """

/* 开屏：干净深色渐变 + 极淡的光斑，不做花哨动效 */
.gate{background:
  radial-gradient(120% 80% at 50% 0%, rgba(120,140,190,.16) 0%, transparent 55%),
  radial-gradient(90% 70% at 80% 100%, rgba(124,231,224,.08) 0%, transparent 60%),
  #08080A}
"""
    io.open(CSS, "w", encoding="utf-8", newline="\n").write(c)
    print("CSS：开屏渐变已加")
