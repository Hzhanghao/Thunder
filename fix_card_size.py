import io
P = r"D:\Thunder_正式\网页\站\common.css"
c = io.open(P, encoding="utf-8").read()
if "卡片默认更紧凑" not in c:
    c += """

/* 卡片默认更紧凑（hover 时再放大 2.2 倍） */
.entries.home-first .entry-grid{max-width:900px;margin-inline:auto}
.entry-card{min-height:clamp(170px,24vh,240px) !important;padding:clamp(16px,2vw,26px)}
.entry-card .entry-body h4{font-size:clamp(22px,2.6vw,34px)}
.entry-card .entry-body p{font-size:calc(13px*var(--fs))}
"""
    io.open(P, "w", encoding="utf-8", newline="\n").write(c)
    print("卡片尺寸已收紧")
