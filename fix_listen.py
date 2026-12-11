import io
P = r"D:\Thunder_正式\网页\站\tech-text.js"
s = io.open(P, encoding="utf-8").read()
# 同时在画布容器与外层元素上监听（画布 pointer-events:none 时事件落到外层）
s = s.replace("const c = this.设置.监听 || this.容器;", "const c = this.容器;\n    const 外 = this.设置.监听;")
s = s.replace("    c.addEventListener('pointermove', (e) => { 定位(e); this.指针.在内 = true; this.唤醒(); }, { passive: true });",
              "    const 进 = (e) => { 定位(e); this.指针.在内 = true; this.唤醒(); };\n    c.addEventListener('pointermove', 进, { passive: true });\n    if (外 && 外 !== c) 外.addEventListener('pointermove', 进, { passive: true });")
s = s.replace("    c.addEventListener('pointerenter', (e) => { 定位(e); this.指针.在内 = true; this.唤醒(); }, { passive: true });",
              "    c.addEventListener('pointerenter', 进, { passive: true });\n    if (外 && 外 !== c) 外.addEventListener('pointerenter', 进, { passive: true });")
io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("监听：容器 + 外层双绑定")
