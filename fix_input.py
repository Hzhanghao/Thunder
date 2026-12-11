# -*- coding: utf-8 -*-
"""① 舞台恢复原高度 ② 重写输入区：只留「文本框 + 自选词」"""
import io
import re

BASE = r"D:\Thunder_正式\网页\站"
DEMO = BASE + r"\演示.html"
DCSS = BASE + r"\demo.css"
DJS = BASE + r"\demo.js"

# ---------------- ① 恢复舞台高度、清掉我加的布局覆盖 ----------------
c = io.open(DCSS, encoding="utf-8").read()
# 删除"最终布局覆盖"整段
c = re.sub(r"\n/\* ===== 最终布局覆盖[\s\S]*$", "\n", c)
# 恢复舞台原高度
c = re.sub(r"\.stage\{[^}]*\}", ".stage{height:clamp(340px,56vh,620px)}", c, count=1)
# 恢复容器为基础 flex（不再压高度，允许正常滚动）
c = c.replace(".demo-main{padding-top:calc(var(--nav-h) + 6px);height:100vh;overflow:hidden;display:block !important;",
              ".demo-main{padding-top:calc(var(--nav-h) + 18px);min-height:100vh;display:flex;flex-direction:column;gap:clamp(14px,2vh,22px);")
c += """

/* ===== 新输入区：文本框 + 自选词 ===== */
.controls{display:flex;flex-direction:column;gap:10px}
.input-row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.input-row .input{flex:1;min-width:240px}
.self-pick{min-width:220px;max-width:320px}
"""
io.open(DCSS, "w", encoding="utf-8", newline="\n").write(c)
print("① 舞台高度已恢复、布局覆盖已清")

# ---------------- ② 重写输入区 HTML ----------------
h = io.open(DEMO, encoding="utf-8").read()
新控件 = '''  <section class="controls">
    <div class="input-row">
      <input class="input" id="typed" type="text" placeholder="在这里输入一句话，回车确认" aria-label="输入一句话">
      <select class="input self-pick" id="自选词" aria-label="自选词"></select>
    </div>
  </section>
'''
h2 = re.sub(r'  <section class="controls">[\s\S]*?</section>\n', 新控件, h, count=1)
if h2 != h:
    io.open(DEMO, "w", encoding="utf-8", newline="\n").write(h2)
    print("② 输入区已重写（文本框 + 自选词）")
else:
    print("② FAIL：未找到 controls 段")

# ---------------- ③ demo.js 绑定同步 ----------------
j = io.open(DJS, encoding="utf-8").read()

# 话题卡：改成填「自选词」下拉（词库优先，其次句子）
旧卡 = re.search(r'  // 话题卡\n[\s\S]*?  \}\n\n  // 手动选句[\s\S]*?\n  \}\n', j)
新卡 = '''  // 自选词：优先词库，其次句子表
  const 自选 = $('#自选词');
  if (自选) {
    自选.innerHTML = '';
    const 占位 = document.createElement('option');
    占位.value = '';
    占位.textContent = '自选词（选一个直接播）';
    自选.appendChild(占位);
    if (词库.length) {
      词库.forEach((w) => {
        const o = document.createElement('option');
        o.value = w['名称'];
        o.textContent = w['名称'];
        自选.appendChild(o);
      });
    } else {
      句子.forEach((s) => {
        const o = document.createElement('option');
        o.value = s.text;
        o.textContent = s.text;
        自选.appendChild(o);
      });
    }
    自选.onchange = () => { if (自选.value) 处理(自选.value); };
  }
'''
if 旧卡:
    j = j[:旧卡.start()] + 新卡 + j[旧卡.end():]
    print("③ 话题卡 → 自选词下拉")
else:
    print("③ 话题卡段未匹配")

# 删除已移除控件的绑定（说话/上报/试播/对准手保留镜头那两个仍在）
import re as _re
for 片段 in [
    r"\n  // 说话按钮（浏览器语音识别）[\s\S]*?\n  \}\n",
    r"\n  // 上报缺词\n[\s\S]*?\n  \};\n",
    r"\n  // 试播手指动作\n[\s\S]*?\n  \};\n",
    r"\n  // 对准手 / 跟随手\n[\s\S]*?\n  \};\n",
]:
    j = _re.sub(片段, "\n", j, count=1)

io.open(DJS, "w", encoding="utf-8", newline="\n").write(j)
print("③ demo.js 绑定已清理")
