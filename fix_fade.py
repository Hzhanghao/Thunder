import io
BASE = r"D:\Thunder_正式\网页\站"

# ① 回车后淡入 1s → 0.6s
c = io.open(BASE + r"\common.css", encoding="utf-8").read()
c = c.replace("transition:opacity 1s linear}", "transition:opacity .6s linear}")
io.open(BASE + r"\common.css", "w", encoding="utf-8", newline="\n").write(c)
j = io.open(BASE + r"\home.js", encoding="utf-8").read()
j = j.replace("    幕.classList.add('curtain--out');       // 1s 淡出\n    setTimeout(() => 幕.remove(), 1100);",
              "    幕.classList.add('curtain--out');       // 0.6s 淡出\n    setTimeout(() => 幕.remove(), 700);")
io.open(BASE + r"\home.js", "w", encoding="utf-8", newline="\n").write(j)
print("① 淡入改为 0.6s")

# ② 文字浮现稍慢：1.12s → 1.45s，位移 45 → 54
c = io.open(BASE + r"\common.css", encoding="utf-8").read()
c = c.replace(".reveal{opacity:.04;transform:translateY(45px);filter:blur(18px);transition:opacity 1.12s var(--ease),transform 1.12s var(--ease),filter 1.12s var(--ease);",
              ".reveal{opacity:.03;transform:translateY(54px);filter:blur(20px);transition:opacity 1.45s var(--ease),transform 1.45s var(--ease),filter 1.45s var(--ease);")
io.open(BASE + r"\common.css", "w", encoding="utf-8", newline="\n").write(c)
print("② 浮现 1.12s → 1.45s、位移 45 → 54px")
