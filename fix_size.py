import io
P = r"D:\Thunder_正式\网页\站\lightning.js"
s = io.open(P, encoding="utf-8").read()
# 尺寸兜底：canvas 没拿到 CSS 尺寸时用窗口尺寸（避免 300x150 拉伸模糊）
s = s.replace("""  调整尺寸() {
    const r = this.canvas.getBoundingClientRect();
    const ratio = Math.min(this.设置.dpr ?? window.devicePixelRatio ?? 1, 2);
    this.视图.width = Math.max(1, r.width);
    this.视图.height = Math.max(1, r.height);
    const w = Math.max(1, Math.round(r.width * ratio));
    const h = Math.max(1, Math.round(r.height * ratio));""",
"""  调整尺寸() {
    const r = this.canvas.getBoundingClientRect();
    const ratio = Math.min(this.设置.dpr ?? window.devicePixelRatio ?? 1, 2);
    // 画布没有 CSS 尺寸时退回窗口尺寸，避免 300x150 被拉伸变糊
    const vw = r.width > 20 ? r.width : innerWidth;
    const vh = r.height > 20 ? r.height : innerHeight;
    this.视图.width = Math.max(1, vw);
    this.视图.height = Math.max(1, vh);
    const w = Math.max(1, Math.round(vw * ratio));
    const h = Math.max(1, Math.round(vh * ratio));""")
io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("尺寸兜底已加")
