import io, re
BASE = r"D:\Thunder_正式\网页\站"

# ① 默认浅色：三个页面 html 标签 + home.js 的默认主题
for f in ("index.html", "演示.html", "学习.html"):
    p = BASE + "\\" + f
    t = io.open(p, encoding="utf-8").read()
    t = t.replace('<html lang="zh-CN" data-theme="dark"', '<html lang="zh-CN" data-theme="light"')
    io.open(p, "w", encoding="utf-8", newline="\n").write(t)
    print("默认浅色:", f)

h = io.open(BASE + r"\home.js", encoding="utf-8").read()
h = h.replace("document.documentElement.dataset.theme = localStorage.getItem('惊蛰-主题') || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');",
              "document.documentElement.dataset.theme = localStorage.getItem('惊蛰-主题') || 'light';")
h = h.replace("document.documentElement.dataset.theme = localStorage.getItem(\"惊蛰-主题\") || (matchMedia(\"(prefers-color-scheme: dark)\").matches ? \"dark\" : \"light\");",
              "document.documentElement.dataset.theme = localStorage.getItem(\"惊蛰-主题\") || \"light\";")
io.open(BASE + r"\home.js", "w", encoding="utf-8", newline="\n").write(h)
print("home.js 默认浅色")

l = io.open(BASE + r"\学习.html", encoding="utf-8").read()
l = l.replace("根.dataset.theme = 存主题 || (matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark');",
              "根.dataset.theme = 存主题 || 'light';")
io.open(BASE + r"\学习.html", "w", encoding="utf-8", newline="\n").write(l)
print("学习页默认浅色")

# ② 浅色模式的雷：深色描线 + 提高强度，避免发灰看不清
p = BASE + r"\lightning.js"
s = io.open(p, encoding="utf-8").read()
s = s.replace("    this.设置.lightMode = !暗;\n    this.画(performance.now());",
"""    this.设置.lightMode = !暗;
    // 浅色：用更深的墨蓝 + 更高强度，保证白底上清晰；深色：冷灰蓝
    this.设置.color = 暗 ? '#8a93b8' : '#2b3350';
    this.设置.intensity = 暗 ? 1.6 : 2.2;
    this.设置.opacity = 暗 ? 1 : 0.95;
    this.画(performance.now());""")
io.open(p, "w", encoding="utf-8", newline="\n").write(s)
print("浅色闪电配色已调")
