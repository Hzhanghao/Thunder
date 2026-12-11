import io
P = r"D:\Thunder_正式\网页\站\demo.css"
d = io.open(P, encoding="utf-8").read()
# 适度收紧（不做测高）：舞台 46vh、间距减半、内边距减小
d = d.replace(".stage{height:clamp(340px,56vh,620px) !important}",
              ".stage{height:clamp(300px,46vh,520px) !important}")
d = d.replace(".demo-main{padding-top:calc(var(--nav-h) + 18px);min-height:100vh;display:flex;flex-direction:column;gap:clamp(14px,2vh,22px);",
              ".demo-main{padding-top:calc(var(--nav-h) + 8px);min-height:100vh;display:flex;flex-direction:column;gap:10px;")
d = d.replace("padding-bottom:clamp(20px,4vh,44px)}", "padding-bottom:10px}")
d = d.replace(".controls{display:flex;flex-direction:column;gap:clamp(10px,1.6vh,16px)}",
              ".controls{display:flex;flex-direction:column;gap:8px}")
d = d.replace(".subtitle{margin:0;min-height:1.6em;font-size:clamp(19px,2.4vw,30px)",
              ".subtitle{margin:0;min-height:1.3em;font-size:clamp(17px,2vw,24px)")
io.open(P, "w", encoding="utf-8", newline="\n").write(d)
print("已适度收紧（舞台 46vh + 间距 10/8px）")
