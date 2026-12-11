import io
W = r"D:\Thunder_正式\网页\站\option-wheel.js"
s = io.open(W, encoding="utf-8").read()
# 拖拽区域可指定（默认轮盘自身；学习页传整个左侧面板，鼠标在标题/底部空白上也能拖）
s = s.replace("      soundVolume: 0.5,\n    }, 选项);",
              "      soundVolume: 0.5,\n      dragArea: null,\n    }, 选项);")
s = s.replace("  绑定() {\n    const 根 = this.根;",
              "  绑定() {\n    const 根 = this.根;\n    const 拖区 = this.设.dragArea || 根;")
s = s.replace("    根.addEventListener('pointerdown', (e) => {", "    拖区.addEventListener('pointerdown', (e) => {")
s = s.replace("    根.addEventListener('pointermove', (e) => {", "    拖区.addEventListener('pointermove', (e) => {")
s = s.replace("    根.addEventListener('pointerup', 结束);\n    根.addEventListener('pointercancel', 结束);",
              "    拖区.addEventListener('pointerup', 结束);\n    拖区.addEventListener('pointercancel', 结束);")
io.open(W, "w", encoding="utf-8", newline="\n").write(s)
print("轮盘：拖拽区域可配置")

L = r"D:\Thunder_正式\网页\站\学习.html"
h = io.open(L, encoding="utf-8").read()
h = h.replace("    inset: 26,", "    inset: 26,\n    dragArea: document.querySelector('.wheel-pane'),")
io.open(L, "w", encoding="utf-8", newline="\n").write(h)
print("学习页：整个左侧面板都能拖动轮盘")

C = r"D:\Thunder_正式\网页\站\option-wheel.css"
c = io.open(C, encoding="utf-8").read()
if "cursor:grab" not in c.split(".wheel-pane")[1][:200] if ".wheel-pane" in c else True:
    c += "\n.wheel-pane{cursor:grab}\n.wheel-pane:active{cursor:grabbing}\n"
    io.open(C, "w", encoding="utf-8", newline="\n").write(c)
    print("CSS：面板显示抓手光标")
