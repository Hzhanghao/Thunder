import io
L = r"D:\Thunder_正式\网页\站\学习.html"
h = io.open(L, encoding="utf-8").read()
# 轮盘先启动，不等模型（模型加载慢时轮盘不该空白）
h = h.replace("""(async () => {
  await 启动舞台().catch((e) => { console.error('舞台启动失败', e); window.__err = '舞台: ' + (e && (e.stack || e.message) || e); $('#skeleton')?.classList.add('off'); });
  await 启动轮盘();
})();""",
"""启动轮盘().catch((e) => console.error('轮盘启动失败', e));
启动舞台().catch((e) => {
  console.error('舞台启动失败', e);
  window.__err = '舞台: ' + ((e && (e.stack || e.message)) || e);
  $('#skeleton')?.classList.add('off');
});""")
io.open(L, "w", encoding="utf-8", newline="\n").write(h)
print("学习页：轮盘先启动，不再等模型")
