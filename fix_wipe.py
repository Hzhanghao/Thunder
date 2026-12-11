import io, re
P = r"D:\Thunder_正式\网页\站\tech-text.js"
s = io.open(P, encoding="utf-8").read()

# 用「从左到右横扫填充」替换原来的分段填充
旧 = s[s.find("  画填充(字, 视图, 进度, 序号, 总数) {"):]
旧 = 旧[:旧.find("\n  }\n") + 4]
新 = '''  画填充(字, 视图, 进度, 序号, 总数) {
    const ctx = this.ctx;
    const p = Math.min(1, Math.max(0, (进度 - 0.12) / 0.62));   // 0.12→0.74 之间完成横扫
    const eased = p * p * (3 - 2 * p);
    const 前沿 = 视图.left + (视图.right - 视图.left) * eased;
    const 宽 = 字.盒.x2 - 字.盒.x1;
    const 可见 = Math.min(宽, Math.max(0, 前沿 - 字.盒.x1));
    const pad = 4;
    const top = Math.round((字.盒.y1 - pad) * this.dpr);
    const h = Math.round((字.盒.y2 - 字.盒.y1 + pad * 2) * this.dpr);
    // 未填充部分：虚线轮廓
    ctx.globalAlpha = 0.9;
    ctx.drawImage(字.虚线.img, Math.round(字.虚线.left * this.dpr), Math.round(字.虚线.top * this.dpr));
    // 已填充部分：从左往右裁剪实心字
    if (可见 > 0.5) {
      ctx.save();
      ctx.beginPath();
      ctx.rect(Math.round((字.盒.x1 - pad) * this.dpr), top, Math.round((可见 + pad * 2) * this.dpr), h);
      ctx.clip();
      ctx.globalAlpha = 1;
      ctx.drawImage(字.实心.img, Math.round(字.实心.left * this.dpr), Math.round(字.实心.top * this.dpr));
      ctx.restore();
    }
    ctx.globalAlpha = 1;
  }
'''
s = s.replace(旧, 新)
io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("填充改为从左到右横扫")
