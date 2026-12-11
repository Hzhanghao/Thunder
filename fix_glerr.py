import io
P = r"D:\Thunder_正式\网页\站\lightning.js"
s = io.open(P, encoding="utf-8").read()
s = s.replace("      console.error('[闪电] 着色器编译失败', gl.getShaderInfoLog(sh));",
              "      const log = gl.getShaderInfoLog(sh);\n      console.error('[闪电] 着色器编译失败', log);\n      window.__glErr = (window.__glErr || '') + '\\n' + log;")
s = s.replace("      console.error('[闪电] 链接失败', gl.getProgramInfoLog(program));",
              "      const plog = gl.getProgramInfoLog(program);\n      console.error('[闪电] 链接失败', plog);\n      window.__glErr = (window.__glErr || '') + '\\nLINK: ' + plog;")
io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("已加着色器错误采集")
