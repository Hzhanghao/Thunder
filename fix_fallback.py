import io
BASE = r"D:\Thunder_正式\网页\站"

# 1) **闪失败时用 CSS 兜底背景，并提示原因
h = io.open(BASE + r"\home.js", encoding="utf-8").read()
h = h.replace("  } catch (e) { console.warn('闪电启动失败', e); }",
"""  } catch (e) {
    console.error('[闪电启动失败]', e);
    window.__err = '闪电: ' + (e && e.message || e);
    document.getElementById('gate')?.classList.add('gate--fallback');
  }""")
io.open(BASE + r"\home.js", "w", encoding="utf-8", newline="\n").write(h)
print("home.js：加了兜底类名与错误记录")

# 2) 提示文案改掉"液态"
for f in ("index.html",):
    p = BASE + "\\" + f
    t = io.open(p, encoding="utf-8").read()
    t = t.replace("拖动鼠标，液态会随你流动", "拖动鼠标，雷电会跟着你走")
    io.open(p, "w", encoding="utf-8", newline="\n").write(t)
    print("文案已改:", f)

# 3) CSS 兜底：没有 WebGL 也能看到暗色光雾
c = io.open(BASE + r"\common.css", encoding="utf-8").read()
if "gate--fallback" not in c:
    c += """

/* WebGL 不可用时的开屏兜底：暗色光雾 + 缓慢呼吸 */
.gate--fallback{background:
  radial-gradient(60% 45% at 32% 12%, rgba(120,150,220,.22), transparent 70%),
  radial-gradient(50% 40% at 72% 78%, rgba(90,200,200,.16), transparent 72%),
  #0a0b10 !important;
  animation: gateBreathe 9s ease-in-out infinite}
@keyframes gateBreathe{
  0%,100%{filter:brightness(1)}
  50%{filter:brightness(1.35)}
}
"""
    io.open(BASE + r"\common.css", "w", encoding="utf-8", newline="\n").write(c)
    print("CSS：兜底光雾已加")
