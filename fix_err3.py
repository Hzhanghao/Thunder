import io
P = r"D:\Thunder_正式\网页\站\home.js"
s = io.open(P, encoding="utf-8").read()
s = s.replace("  } catch (e) { console.warn('技术字启动失败', e); }",
              "  } catch (e) { console.warn('技术字启动失败', e); window.__err = '技术字: ' + ((e && (e.stack || e.message)) || e); }")
io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("已捕获技术字错误")
