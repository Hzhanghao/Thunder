import io, re
BASE = r"D:\Thunder_正式\网页\站"

# ① 删掉整屏点击进站（只留 Enter 按钮 / 键盘回车）
h = io.open(BASE + r"\home.js", encoding="utf-8").read()
旧 = """  const 进站 = () => 进入站点();
  document.getElementById('enterBtn').addEventListener('click', 进站);
  document.getElementById('gate').addEventListener('click', (e) => {
    if (e.target.closest('.tbtn')) return;   // 主题/语言按钮不触发进站
    进站();
  });"""
新 = """  const 进站 = () => 进入站点();
  document.getElementById('enterBtn').addEventListener('click', 进站);"""
if 旧 in h:
    h = h.replace(旧, 新)
    io.open(BASE + r"\home.js", "w", encoding="utf-8", newline="\n").write(h)
    print("已删掉整屏点击进站")

# ② 开屏背景去掉我加的所有渐变/光雾，回到纯黑
c = io.open(BASE + r"\common.css", encoding="utf-8").read()
c = re.sub(r"/\* 开屏：干净深色渐变[\s\S]*?\n\}\n", "", c)
c = re.sub(r"/\* WebGL 不可用时的开屏兜底[\s\S]*?@keyframes gateBreathe\{[\s\S]*?\n\}\n", "", c)
c = c.replace(".gate{position:fixed", ".gate{background:#000;position:fixed")
if "开屏：纯黑" not in c:
    c += "\n/* 开屏：纯黑底，闪电完全交给组件着色器 */\n.gate{background:#000}\n"
io.open(BASE + r"\common.css", "w", encoding="utf-8", newline="\n").write(c)
print("开屏背景已改纯黑")
