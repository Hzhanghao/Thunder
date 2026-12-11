import io, re
P = r"D:\Thunder_正式\网页\站\demo.js"
s = io.open(P, encoding="utf-8").read()

# 1) 用「自选词」替换 chips + manual 两段
i = s.find("  // 话题卡")
j = s.find("  try {\n    const d = await (await fetch('../api/动作块列表'")
if i >= 0 and j > i:
    新 = '''  // 自选词：优先词库（已存的词），没有就用句子表
  const 自选 = document.getElementById('自选词');
  if (自选) {
    自选.innerHTML = '<option value="">自选词（选一个直接播）</option>';
    const 用词库 = 词库.length > 0;
    const 列表 = 用词库 ? 词库.map((w) => w['名称']) : 句子.map((x) => x.text);
    列表.forEach((名) => {
      const o = document.createElement('option');
      o.value = 名; o.textContent = 名;
      自选.appendChild(o);
    });
    自选.onchange = () => { if (自选.value) 处理(自选.value); };
  }

'''
    s = s[:i] + 新 + s[j:]
    print("已替换 chips/manual → 自选词")

# 2) 词库要先于自选词加载：把词库读取提到句子之后（确保 读数据 时已有）
s = s.replace("  // 自选词：优先词库（已存的词），没有就用句子表", "  // 词库先读（自选词要用）\n  try {\n    const dd = await (await fetch('../api/动作块列表', { cache: 'no-store' })).json();\n    词库 = (dd['块'] || []).filter((b) => (b['分类'] || '') === '词');\n  } catch (e) { 词库 = []; }\n\n  // 自选词：优先词库（已存的词），没有就用句子表")

# 3) 清掉对已删元素的引用
s = re.sub(r"\n\s*\$\('#echo'\)\.innerHTML = [^\n]*\n", "\n", s)
s = re.sub(r"\n\s*\$\('#testClip'\)\.onclick = [^\n]*\n", "\n", s)
s = re.sub(r"\n  // 试播手指动作\n\s*\$\('#testClip'\)\.onclick = [^\n]*\n", "\n", s)
# 兜底：任何 $('#talk') / $('#report') / $('#manual') / $('#chips') 行加保护删除
for sel in ["talk", "report", "manual", "chips", "echo", "testClip"]:
    s = re.sub(r"\n\s*\$\('#%s'\)[^\n]*\n" % sel, "\n", s)
io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("已清理残留引用")
