import io
BASE = r"D:\Thunder_正式\网页\站"

# ① 惊蛰命中范围放宽 + 覆盖区域改为贴合标题（不再 112% 偏移，避免视觉与判定错位）
t = io.open(BASE + r"\tech-text.js", encoding="utf-8").read()
t = t.replace("    return bestD < 20 ? best : -1;", "    return bestD < 32 ? best : -1;")
io.open(BASE + r"\tech-text.js", "w", encoding="utf-8", newline="\n").write(t)
print("① 命中范围 20 → 32px")

c = io.open(BASE + r"\common.css", encoding="utf-8").read()
c = c.replace(".gate-title .tech-text{position:absolute;left:-6%;top:-8%;width:112%;height:116%;display:block;cursor:crosshair}",
              ".gate-title .tech-text{position:absolute;inset:0;width:100%;height:100%;display:block;cursor:crosshair}")
io.open(BASE + r"\common.css", "w", encoding="utf-8", newline="\n").write(c)
print("① 画布与标题完全重合")

# ② 其他文字：去掉悬停放大（charfx 不再缩放），保留渐入
cf = io.open(BASE + r"\charfx.js", encoding="utf-8").read()
if "最大可放大字号" in cf and "const 最大 = 1.4;" in cf:
    cf = cf.replace("const 最大 = 1.4;", "const 最大 = 1.0;   // 按要求取消悬停放大")
    io.open(BASE + r"\charfx.js", "w", encoding="utf-8", newline="\n").write(cf)
    print("② 其他文字：悬停放大已取消（最大缩放 1.0）")
