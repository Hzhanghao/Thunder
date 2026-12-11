import io
P = r"D:\Thunder_正式\网页\站\学习.html"
h = io.open(P, encoding="utf-8").read()
h = h.replace("  当前词文本 = 词们[0];\n  $('#当前词').textContent = 词们[0];\n  轮盘.设置主题?.(根.dataset.theme === 'dark');",
              "  当前词文本 = 词们[0];\n  $('#当前词').textContent = 词们[0];\n  轮盘.设置主题?.(根.dataset.theme === 'dark');\n  window.__轮盘 = 轮盘;")
io.open(P, "w", encoding="utf-8", newline="\n").write(h)
print("已暴露 window.__轮盘 便于验证")
