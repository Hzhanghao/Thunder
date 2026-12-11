import io
P = r"D:\Thunder_正式\网页\站\home.js"
s = io.open(P, encoding="utf-8").read()
s = s.replace('''      if (液态 && !液态.已停) {
        if (typeof 液态.设置主题 === 'function') 液态.设置主题(next === 'dark');
      }''',
'''      if (液态 && !液态.已停) {
        if (typeof 液态.设置主题 === 'function') 液态.设置主题(next === 'dark');
      }
      更新图标();''')
io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("切换主题时已同步图标")
