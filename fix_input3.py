import io
BASE = r"D:\Thunder_正式\网页\站"

# ① 恢复原本间距（撤销我加的压缩规则）
c = io.open(BASE + r"\demo.css", encoding="utf-8").read()
c = c.replace(".demo-main{padding-top:calc(var(--nav-h) + 10px);height:100vh;overflow:hidden;display:flex;flex-direction:column;gap:8px;",
              ".demo-main{padding-top:calc(var(--nav-h) + 18px);min-height:100vh;display:flex;flex-direction:column;gap:clamp(14px,2vh,22px);")
c = c.replace("padding-bottom:12px}", "padding-bottom:clamp(20px,4vh,44px)}")
c = c.replace(".controls{display:flex;flex-direction:column;gap:10px}", ".controls{display:flex;flex-direction:column;gap:clamp(10px,1.6vh,16px)}")
io.open(BASE + r"\demo.css", "w", encoding="utf-8", newline="\n").write(c)
print("① 间距已恢复")

# ② 输入区：输入框 + 自选词，功能行保留（说话/上报/试播）
h = io.open(BASE + r"\演示.html", encoding="utf-8").read()
import re
新 = '''  <section class="controls">
    <div class="input-row">
      <input class="input" id="typed" type="text" placeholder="在这里输入一句话，回车确认" aria-label="输入一句话">
      <select class="input self-pick" id="自选词" aria-label="自选词"></select>
    </div>
    <div class="hint-row">
      <button class="btn btn-ghost talk" id="talk">按住说话</button>
      <button class="link" id="report">上报缺词</button>
      <button class="link" id="testClip">试播手指动作</button>
    </div>
  </section>
'''
h2 = re.sub(r'  <section class="controls">[\s\S]*?</section>\n', 新, h, count=1)
io.open(BASE + r"\演示.html", "w", encoding="utf-8", newline="\n").write(h2)
print("② 输入区：输入框+自选词，功能行保留")
