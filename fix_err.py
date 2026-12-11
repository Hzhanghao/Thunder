import io
P = r"D:\Thunder_正式\网页\站\学习.html"
s = io.open(P, encoding="utf-8").read()
s = s.replace("  await 启动舞台().catch((e) => { console.warn('舞台启动失败', e); $('#skeleton')?.classList.add('off'); });",
              "  await 启动舞台().catch((e) => { console.error('舞台启动失败', e); window.__err = '舞台: ' + (e && (e.stack || e.message) || e); $('#skeleton')?.classList.add('off'); });")
io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("已加错误捕获")
