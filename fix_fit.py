import io
P = r"D:\Thunder_正式\网页\站\demo.js"
s = io.open(P, encoding="utf-8").read()
if "function 适配一屏" not in s:
    函数 = '''
/** 一屏布局：把剩余高度全部给舞台，避免中间留白（模板里 flex 在某些浏览器不生效） */
function 适配一屏() {
  const 包 = document.querySelector('.stage-wrap');
  const 台 = document.querySelector('.stage');
  const 读 = document.querySelector('.readout');
  if (!包 || !台 || !读) return;
  const 可用 = 包.clientHeight - 读.offsetHeight - 8;
  if (可用 > 160) 台.style.height = 可用 + 'px';
}
window.addEventListener('resize', 适配一屏);
'''
    s = s.replace("async function 启动() {", 函数 + "\nasync function 启动() {", 1)
    s = s.replace("  await 读数据();\n  await 启动舞台();", "  await 读数据();\n  await 启动舞台();\n  适配一屏();\n  setTimeout(适配一屏, 300);\n  setTimeout(适配一屏, 1200);")
    io.open(P, "w", encoding="utf-8", newline="\n").write(s)
    print("已加 JS 一屏高度适配")
else:
    print("已存在")
