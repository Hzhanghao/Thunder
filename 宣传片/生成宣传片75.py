"""《惊蛰》75 秒宣传片 · 新版渲染（至冬 4K 空镜 + AI 视频段落 + 女皇实机截取 + 官网实机录屏）"""
import os
import sys
import json
import math
import bisect
import subprocess

import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.dirname(os.path.abspath(__file__))
W, H = 1920, 1080
FPS = 30
DUR = 75.3
N = int(round(FPS * DUR))

F_BRUSH = os.path.join(ROOT, "字体", "MaShanZheng.ttf")
F_SERIF = os.path.join(ROOT, "字体", "ZCOOLXiaoWei.ttf")
F_SANS = r"C:\Windows\Fonts\msyh.ttc"
F_SANS_BD = r"C:\Windows\Fonts\msyhbd.ttc"
F_SANS_L = r"C:\Windows\Fonts\msyhl.ttc"

IVORY = np.array([0.953, 0.925, 0.875], np.float32)
GOLD = np.array([0.847, 0.706, 0.463], np.float32)
MUTED = np.array([0.74, 0.80, 0.87], np.float32)
ICE = np.array([0.70, 0.885, 0.90], np.float32)
VERM = np.array([0.68, 0.24, 0.17], np.float32)
INK = np.array([0.02, 0.03, 0.05], np.float32)


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def smooth(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def ease_out(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def ramp(t, a, b):
    return clamp((t - a) / max(1e-6, b - a))


def lerp(a, b, k):
    return a + (b - a) * k


# ============================================================
# 文字精灵（柔影，无霓虹）
# ============================================================
_FONT = {}


def font(path, size):
    k = (path, size)
    if k not in _FONT:
        _FONT[k] = ImageFont.truetype(path, size)
    return _FONT[k]


class Sprite:
    __slots__ = ("rgb", "a", "w", "h")

    def __init__(self, rgb, a):
        self.rgb, self.a = rgb, a
        self.h, self.w = a.shape

    def draw(self, canvas, cx, cy, opacity=1.0, scale=1.0, align="center"):
        if opacity <= 0.004:
            return
        rgb, a = self.rgb, self.a
        if abs(scale - 1.0) > 1e-3:
            nw, nh = max(1, int(rgb.shape[1] * scale)), max(1, int(rgb.shape[0] * scale))
            rgb = cv2.resize(rgb, (nw, nh), interpolation=cv2.INTER_LINEAR)
            a = cv2.resize(a, (nw, nh), interpolation=cv2.INTER_LINEAR)
        h, w = a.shape
        if align == "center":
            x0, y0 = int(round(cx - w / 2)), int(round(cy - h / 2))
        elif align == "left":
            x0, y0 = int(round(cx)), int(round(cy - h / 2))
        else:
            x0, y0 = int(round(cx - w)), int(round(cy - h / 2))
        sx0, sy0 = max(0, -x0), max(0, -y0)
        sx1, sy1 = min(w, W - x0), min(h, H - y0)
        if sx1 <= sx0 or sy1 <= sy0:
            return
        aa = a[sy0:sy1, sx0:sx1, None] * opacity
        region = canvas[y0 + sy0:y0 + sy1, x0 + sx0:x0 + sx1]
        region *= (1 - aa)
        region += rgb[sy0:sy1, sx0:sx1] * opacity


def make_text(text, font_path, size, color=IVORY, gradient=None, spacing=0,
              shadow=10, shadow_alpha=0.55, shadow_dy=4, stroke=0):
    f = font(font_path, size)
    widths = [f.getlength(ch) for ch in text]
    pad = max(12, int(shadow * 2.4))
    tw = int(sum(widths) + spacing * max(0, len(text) - 1)) + pad * 2
    asc, desc = f.getmetrics()
    h = asc + desc + pad * 2
    mask = Image.new("L", (tw, h), 0)
    d = ImageDraw.Draw(mask)
    x = pad
    for ch, w in zip(text, widths):
        d.text((x, pad), ch, font=f, fill=255, stroke_width=stroke, stroke_fill=255)
        x += w + spacing
    t = np.asarray(mask, dtype=np.float32) / 255.0
    if gradient is not None:
        top, bot = np.array(gradient[0], np.float32), np.array(gradient[1], np.float32)
        k = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
        col = np.broadcast_to(top * (1 - k) + bot * k, (h, tw, 3))
        rgb = col * t[..., None]
    else:
        rgb = np.array(color, np.float32)[None, None, :] * t[..., None]
    a = t
    if shadow > 0.5:
        blurred = np.asarray(mask.filter(ImageFilter.GaussianBlur(shadow)), dtype=np.float32) / 255.0 * shadow_alpha
        s = np.zeros_like(blurred)
        dy = int(shadow_dy)
        if dy > 0:
            s[dy:, :] = blurred[:-dy, :]
        elif dy < 0:
            s[:dy, :] = blurred[-dy:, :]
        else:
            s = blurred
        a = 1 - (1 - s) * (1 - t)
    return Sprite(rgb.astype(np.float32), a.astype(np.float32))


_SPR = {}


def T(text, font_path, size, color=IVORY, gradient=None, spacing=0, shadow=10, shadow_alpha=0.55, shadow_dy=4):
    key = (text, font_path, size, tuple(np.round(np.asarray(color, np.float32), 3)) if gradient is None else None,
           gradient, spacing, shadow, shadow_alpha, shadow_dy)
    if key not in _SPR:
        _SPR[key] = make_text(text, font_path, size, color=color, gradient=gradient, spacing=spacing,
                              shadow=shadow, shadow_alpha=shadow_alpha, shadow_dy=shadow_dy)
    return _SPR[key]


def make_seal(text="惊蛰", size=76):
    f = font(F_BRUSH, int(size * 0.44))
    pad = 12
    img = Image.new("RGBA", (size + pad * 2, size + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([pad, pad, pad + size, pad + size], radius=9, fill=(173, 61, 44, 235))
    d.rounded_rectangle([pad + 5, pad + 5, pad + size - 5, pad + size - 5], radius=5, outline=(242, 228, 212, 170), width=2)
    tw = f.getlength(text)
    asc, desc = f.getmetrics()
    d.text((pad + (size - tw) / 2, pad + (size - (asc + desc)) / 2 + 2), text, font=f, fill=(245, 236, 224, 255))
    arr = np.asarray(img, dtype=np.float32) / 255.0
    a = arr[:, :, 3]
    rgb = arr[:, :, :3] * a[..., None]
    return Sprite(rgb, a)


_SEAL = None


def seal():
    global _SEAL
    if _SEAL is None:
        _SEAL = make_seal()
    return _SEAL


# ============================================================
# 基础绘制
# ============================================================
def show_image(canvas, img, zoom=1.0, cx=0.5, cy=0.5):
    ih, iw = img.shape[:2]
    cw, ch = iw / zoom, ih / zoom
    x0 = min(max(0.0, cx * iw - cw / 2), iw - cw)
    y0 = min(max(0.0, cy * ih - ch / 2), ih - ch)
    x0, y0 = int(round(x0)), int(round(y0))
    crop = img[y0:y0 + int(round(ch)), x0:x0 + int(round(cw))]
    interp = cv2.INTER_AREA if cw > W else cv2.INTER_LINEAR
    canvas[:] = cv2.resize(crop, (W, H), interpolation=interp)


def fill_rect(canvas, x0, y0, x1, y1, color, alpha):
    if alpha <= 0.003:
        return
    x0, y0, x1, y1 = int(max(0, x0)), int(max(0, y0)), int(min(W, x1)), int(min(H, y1))
    if x1 <= x0 or y1 <= y0:
        return
    reg = canvas[y0:y1, x0:x1]
    reg *= (1 - alpha)
    reg += np.asarray(color, np.float32) * alpha


def draw_line(canvas, x0, y0, x1, y1, color, alpha, width=2):
    if alpha <= 0.003:
        return
    mask = np.zeros((H, W), np.float32)
    cv2.line(mask, (int(x0), int(y0)), (int(x1), int(y1)), 1.0, width, cv2.LINE_AA)
    m = (mask * alpha)[..., None]
    canvas *= (1 - m)
    canvas += np.asarray(color, np.float32) * m


def add_dot(canvas, x, y, r, color, a, mode="add"):
    if a <= 0.003:
        return
    R = int(r * 3) + 1
    x0, x1 = max(0, int(x) - R), min(W, int(x) + R + 1)
    y0, y1 = max(0, int(y) - R), min(H, int(y) + R + 1)
    if x1 <= x0 or y1 <= y0:
        return
    xs = np.arange(x0, x1, dtype=np.float32)[None, :] - x
    ys = np.arange(y0, y1, dtype=np.float32)[:, None] - y
    k = np.exp(-(xs * xs + ys * ys) / (2 * r * r + 1e-6)) * a
    if mode == "add":
        canvas[y0:y1, x0:x1] += k[..., None] * np.asarray(color, np.float32)
    else:
        k = k[..., None]
        canvas[y0:y1, x0:x1] = canvas[y0:y1, x0:x1] * (1 - k) + np.asarray(color, np.float32) * k


# 渐变遮罩
def _lin_grad(y_from, y_to, strength, power=1.4):
    yy = np.linspace(0, 1, H, dtype=np.float32)
    span = y_to - y_from
    if abs(span) < 1e-6:
        g = np.zeros_like(yy)
    else:
        g = np.clip((yy - y_from) / span, 0, 1) ** power * strength
    return g[:, None, None].astype(np.float32)


SCRIM_BOTTOM = _lin_grad(0.70, 1.0, 0.74)
SCRIM_BOTTOM_UI = _lin_grad(0.855, 1.0, 0.95, power=1.0)
SCRIM_TOP = _lin_grad(0.36, 0.0, 0.55)


def _tl_scrim():
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    xx = np.linspace(0, 1, W, dtype=np.float32)[None, :]
    a = np.clip((0.55 - yy) / 0.55, 0, 1) ** 1.5 * np.clip((0.62 - xx) / 0.62, 0, 1) ** 1.2 * 0.78
    return a[..., None].astype(np.float32)


SCRIM_TL = _tl_scrim()


def _center_tone():
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    xx = np.linspace(0, 1, W, dtype=np.float32)[None, :]
    m = np.exp(-(((xx - 0.5) ** 2) / (2 * 0.42 ** 2) + ((yy - 0.47) ** 2) / (2 * 0.30 ** 2)))
    return m[..., None].astype(np.float32)


CENTER_TONE = _center_tone()


def _vignette():
    yy = np.linspace(-1, 1, H, dtype=np.float32)[:, None]
    xx = np.linspace(-1, 1, W, dtype=np.float32)[None, :]
    return (1 - 0.24 * np.clip((xx * xx + yy * yy) / 1.7, 0, 1) ** 1.6)[..., None].astype(np.float32)


VIGNETTE = _vignette()

# 飘雪
_rng_s = np.random.default_rng(5)
SNOW = []
for _ in range(150):
    d = _rng_s.random()
    SNOW.append((_rng_s.uniform(0, 1), _rng_s.uniform(0, 1), _rng_s.uniform(0.012, 0.05) * (0.45 + d),
                 _rng_s.uniform(0.004, 0.02), _rng_s.uniform(0, 6.28), _rng_s.uniform(0.8, 2.8) * (0.6 + d * 0.9),
                 _rng_s.uniform(0.18, 0.6), d))


def add_snow(canvas, t, amount=0.8, wind=0.0):
    if amount <= 0.01:
        return
    for x0, y0, sp, drift, ph, rad, base, depth in SNOW:
        y = (y0 + sp * t) % 1.0
        x = (x0 + drift * math.sin(t * 0.7 + ph) + wind * t * (0.4 + depth)) % 1.0
        add_dot(canvas, x * W, y * H, rad, IVORY, base * amount * (0.35 + 0.65 * depth), mode="alpha")


# ============================================================
# 素材加载
# ============================================================
def load_img(path, target_w=2400):
    im = Image.open(path).convert("RGB")
    if im.width != target_w:
        im = im.resize((target_w, int(im.height * target_w / im.width)), Image.LANCZOS)
    # 只存 float32 到 1920x1080 级别太大，改存 uint8，展示时再转
    return np.asarray(im, dtype=np.float32) / 255.0


IMG = {}


def img(name):
    if name not in IMG:
        IMG[name] = load_img(os.path.join(ROOT, "素材", "至冬_2k", name + ".jpg"))
    return IMG[name]


class ScreenRec:
    def __init__(self, name):
        d = os.path.join(ROOT, "素材", "实机", name)
        meta = json.load(open(os.path.join(d, "meta.json"), encoding="utf-8"))
        ts = meta["timestamps"]
        t0 = ts[0]
        self.rel = [x - t0 for x in ts]
        self.files = [os.path.join(d, f"f_{i:05d}.jpg") for i in range(len(self.rel))]
        self.last_idx = -1
        self.last = None

    def frame(self, t):
        idx = bisect.bisect_right(self.rel, t) - 1
        idx = max(0, min(len(self.rel) - 1, idx))
        if idx == self.last_idx:
            return self.last
        fr = cv2.imdecode(np.fromfile(self.files[idx], dtype=np.uint8), cv2.IMREAD_COLOR)
        if fr is None:
            return self.last
        self.last_idx = idx
        self.last = cv2.cvtColor(fr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
        return self.last

    def show(self, canvas, t, zoom=1.0, cx=0.5, cy=0.5):
        show_image(canvas, self.frame(t), zoom, cx, cy)


_RECS = {}


def rec(name):
    if name not in _RECS:
        _RECS[name] = ScreenRec(name)
    return _RECS[name]


# 女皇逐帧截取
AVATAR_FILES = sorted(
    os.path.join(ROOT, "素材", "女皇", f) for f in os.listdir(os.path.join(ROOT, "素材", "女皇"))
    if f.startswith("f_") and f.endswith(".png")
)
_AV_CACHE = {}


def avatar_frame(i):
    i = max(0, min(len(AVATAR_FILES) - 1, i))
    if i not in _AV_CACHE:
        if len(_AV_CACHE) > 4:
            _AV_CACHE.clear()
        _AV_CACHE[i] = np.asarray(Image.open(AVATAR_FILES[i]).convert("RGB"), dtype=np.float32) / 255.0
    return _AV_CACHE[i]


def screen_avatar(canvas, img_arr, cx, cy, target_h, opacity=1.0, edge_fade=0.18):
    if opacity <= 0.004:
        return
    im = img_arr
    h, w = im.shape[:2]
    tw = int(round(w * target_h / h))
    if (tw, target_h) != (w, h):
        im = cv2.resize(im, (tw, target_h), interpolation=cv2.INTER_LINEAR)
        h, w = im.shape[:2]
    x0 = int(cx - w / 2)
    y0 = int(cy - h / 2)
    sx0, sy0 = max(0, -x0), max(0, -y0)
    sx1, sy1 = min(w, W - x0), min(h, H - y0)
    if sx1 <= sx0 or sy1 <= sy0:
        return
    sub = im[sy0:sy1, sx0:sx1]
    xs = (np.arange(sx0, sx1, dtype=np.float32) / w)[None, :]
    ys = (np.arange(sy0, sy1, dtype=np.float32) / h)[:, None]
    ax = np.clip(np.minimum(xs, 1 - xs) / edge_fade, 0, 1)
    ay = np.clip(ys / (edge_fade * 0.8), 0, 1) * np.clip((1 - ys) / (edge_fade * 0.7), 0, 1)
    al = (ax * ax * (3 - 2 * ax)) * (ay * ay * (3 - 2 * ay)) * opacity
    region = canvas[y0 + sy0:y0 + sy1, x0 + sx0:x0 + sx1]
    region[:] = 1 - (1 - region) * (1 - sub * al[..., None])


def make_night_bg():
    top = np.array([0.012, 0.024, 0.082], np.float32)
    mid = np.array([0.035, 0.066, 0.170], np.float32)
    hor = np.array([0.075, 0.140, 0.300], np.float32)
    ys = np.linspace(0, 1, H, dtype=np.float32)
    bg = np.empty((H, W, 3), np.float32)
    for i in range(3):
        bg[:, :, i] = np.interp(ys, [0, 0.55, 1.0], [top[i], mid[i], hor[i]])[:, None]
    # 柔和极光
    w, h = 192, 108
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    xx = np.linspace(0, 1, w, dtype=np.float32)[None, :]
    a = np.zeros((h, w), np.float32)
    for i, (yb, amp, freq, width) in enumerate([(0.24, 0.05, 3.2, 0.06), (0.34, 0.04, 2.4, 0.05)]):
        center = yb + amp * np.sin(2 * np.pi * (freq * xx) + i * 1.7)
        band = np.exp(-((yy - center) / width) ** 2)
        ripple = 0.55 + 0.45 * np.sin(2 * np.pi * (6 * xx + 1.3 * yy) + i * 2.0)
        a = np.maximum(a, band * (0.45 + 0.4 * ripple))
    a = cv2.resize(a, (W, H), interpolation=cv2.INTER_CUBIC)
    col = (ICE * 0.45 + np.array([0.55, 0.5, 0.95], np.float32) * 0.55)
    bg += a[..., None] * col * 0.55
    # 星点
    rng = np.random.default_rng(11)
    for _ in range(320):
        x, y = rng.uniform(0, W), rng.uniform(0, H * 0.75)
        r = rng.uniform(1.0, 2.2)
        b = rng.uniform(0.25, 0.8)
        add_dot(bg, x, y, r, IVORY, b, mode="add")
    return bg


NIGHT_BG = make_night_bg()


# ============================================================
# 标题块与界面覆盖元素
# ============================================================
def title_block(canvas, t, t_in, t_out, kicker, title, sub=None, x=104, y=88, size=150):
    a = smooth(ramp(t, t_in, t_in + 0.7)) * (1 - smooth(ramp(t, t_out - 0.45, t_out)))
    if a <= 0.004:
        return
    slide = 16 * (1 - ease_out(ramp(t, t_in, t_in + 0.8)))
    # kicker
    kp = ease_out(ramp(t, t_in, t_in + 0.55))
    draw_line(canvas, x, y + 16, x + 58 * kp, y + 16, GOLD, a * 0.85, width=2)
    T(kicker, F_SANS, 26, color=MUTED, spacing=5, shadow=8, shadow_alpha=0.5).draw(
        canvas, x + 76, y + 16, opacity=a * kp * 0.95, align="left")
    # 标题
    tspr = T(title, F_BRUSH, size, color=IVORY, spacing=10, shadow=16, shadow_alpha=0.62, shadow_dy=6)
    ty = y + 46 + slide
    tspr.draw(canvas, x - 4, ty + size * 0.46, opacity=a, align="left")
    if sub:
        T(sub, F_SERIF, 40, color=GOLD, spacing=4, shadow=10, shadow_alpha=0.55).draw(
            canvas, x + 2, y + size * 1.24 + 26 + slide, opacity=a * 0.96, align="left")
    # 印章
    sx = x + tspr.w - 40 + 14
    seal().draw(canvas, sx, ty + size * 0.52, opacity=a * 0.92, scale=0.82)


def caption(canvas, t, t_in, t_out, text, y=1002, size=32, color=IVORY, opacity=0.94):
    a = smooth(ramp(t, t_in, t_in + 0.45)) * (1 - smooth(ramp(t, t_out - 0.35, t_out)))
    if a <= 0.004:
        return
    yy = y + 10 * (1 - ease_out(ramp(t, t_in, t_in + 0.6)))
    T(text, F_SANS, size, color=color, spacing=1, shadow=8, shadow_alpha=0.7, shadow_dy=3).draw(canvas, W / 2, yy, opacity=a * opacity)


def sub_block(canvas, t, t_in, t_out, lines, x=110, y=420, size=78, color=IVORY, line_gap=1.28):
    """左侧衬线大字块（带金色短线）"""
    a = smooth(ramp(t, t_in, t_in + 0.7)) * (1 - smooth(ramp(t, t_out - 0.45, t_out)))
    if a <= 0.004:
        return
    slide = 18 * (1 - ease_out(ramp(t, t_in, t_in + 0.8)))
    lp = ease_out(ramp(t, t_in + 0.1, t_in + 0.7))
    draw_line(canvas, x, y - 54, x + 64 * lp, y - 54, GOLD, a * 0.9, width=2)
    for i, ln in enumerate(lines):
        spr = T(ln, F_SERIF, size, color=color, spacing=4, shadow=14, shadow_alpha=0.6, shadow_dy=5)
        spr.draw(canvas, x + slide, y + i * size * line_gap + size * 0.45, opacity=a, align="left")


def pill_rec(canvas, opacity=1.0):
    """右下角「● 实机画面」标记"""
    if opacity <= 0.004:
        return
    spr = T("实机画面", F_SANS, 22, color=IVORY, spacing=2, shadow=0)
    tw = spr.w - 24
    total = 44 + tw + 22
    x1, y1 = W - 60, 1054
    x0, y0 = x1 - total, y1 - 42
    mask = np.zeros((H, W), np.float32)
    cv2.rectangle(mask, (int(x0), int(y0)), (int(x1), int(y1)), 1.0, -1, cv2.LINE_AA)
    m = (mask * 0.55 * opacity)[..., None]
    canvas *= (1 - m)
    canvas += np.array([0.03, 0.04, 0.07], np.float32) * m
    add_dot(canvas, x0 + 22, y0 + 21, 5.2, np.array([0.92, 0.32, 0.26], np.float32), opacity, mode="alpha")
    spr.draw(canvas, x0 + 40, y0 + 21, opacity=opacity, scale=0.86, align="left")


def flash_overlay(canvas, t, events):
    """events: [(t0, amp, decay)] → 白闪"""
    f = 0.0
    for t0, amp, dec in events:
        if t >= t0:
            f += amp * math.exp(-(t - t0) / dec)
    if f > 0.004:
        f = min(f, 0.9)
        canvas[:] = canvas * (1 - f * 0.55) + f * np.array([0.88, 0.93, 1.0], np.float32)


# ============================================================
# 各场景（局部时间 = 全局时间 - 场景起点）
# ============================================================
# ---- S0 序 · 雪国（0.0–6.3） ----
def scene_s0(c, t):
    tl = clamp(t, 0, 6.299)
    p = tl / 6.3
    z = lerp(1.06, 1.15, p)
    show_image(c, img("sz_moon"), z, 0.5, lerp(0.46, 0.50, p))
    c *= 0.96
    c *= (1 - 0.40 * CENTER_TONE)
    add_snow(c, tl, 0.75)
    c *= (1 - 0.30 * SCRIM_TOP)
    # 居中标题
    a1 = smooth(ramp(tl, 0.85, 1.5))
    a2 = smooth(ramp(tl, 1.25, 2.0))
    a3 = smooth(ramp(tl, 1.9, 2.65))
    a4 = smooth(ramp(tl, 2.45, 3.15))
    slide = 20 * (1 - ease_out(ramp(tl, 0.85, 2.0)))
    T("— 至 冬 · 雪 国 —", F_SANS, 28, color=IVORY, spacing=6, shadow=12, shadow_alpha=0.72).draw(c, 960, 300, opacity=a1 * 0.92)
    tt = T("惊蛰", F_BRUSH, 236, color=IVORY, spacing=34, shadow=24, shadow_alpha=0.65, shadow_dy=8)
    tt.draw(c, 960, 462 + slide, opacity=a2)
    seal().draw(c, 960 + tt.w / 2 - 30, 540 + slide, opacity=a2 * 0.95, scale=0.95)
    T("惊蛰初醒，默然有声", F_SERIF, 52, color=GOLD, spacing=16, shadow=14, shadow_alpha=0.72, shadow_dy=5).draw(c, 960, 648 + slide * 0.6, opacity=a3)
    lp = ease_out(ramp(tl, 2.3, 2.9))
    draw_line(c, 960 - 130 * lp, 706, 960 + 130 * lp, 706, GOLD, a4 * 0.8, width=1)
    T("T H U N D E R   I N   T H E   N I G H T", F_SANS, 22, color=IVORY, spacing=4, shadow=12, shadow_alpha=0.72).draw(c, 960, 740, opacity=a4 * 0.86)


# ---- S1 章一 · 雪落无声（6.3–11.6） ----
def scene_s1(c, t):
    # 两段：train 6.3–9.0 (2.7s)，cliff 9.0–11.6 (2.6s)，0.5s 叠化
    b = 9.0
    def shot_a(canvas, tt):
        p = clamp((tt - 6.3) / 2.7)
        show_image(canvas, img("sz_train"), lerp(1.06, 1.15, p), lerp(0.52, 0.46, p), 0.5)
        canvas *= 0.90
    def shot_b(canvas, tt):
        p = clamp((tt - 9.0) / 2.6)
        show_image(canvas, img("sz_cliff"), lerp(1.05, 1.14, p), 0.5, lerp(0.48, 0.54, p))
        canvas *= 0.86
    f = 0.5
    if t < b - f / 2:
        shot_a(c, t)
    elif t < b + f / 2:
        w = smooth((t - (b - f / 2)) / f)
        ca = np.empty_like(c); shot_a(ca, t)
        cb = np.empty_like(c); shot_b(cb, t)
        c[:] = ca * (1 - w) + cb * w
    else:
        shot_b(c, t)
    add_snow(c, t, 0.7)
    c *= (1 - SCRIM_TL)
    c *= (1 - SCRIM_BOTTOM)
    title_block(c, t, 6.75, 11.45, "至冬 · 雪原", "雪落无声", "在至冬，有些声音被冻住了")
    caption(c, t, 7.5, 11.2, "不是没有话要说，只是很少有人听得见。")


# ---- 程序化闪电 / 光晕 / 圆角卡片工具 ----
_GLOW_PATCH = {}


def add_glow(canvas, x, y, radius, color, intensity):
    if intensity <= 0.004:
        return
    key = (x, y, radius)
    if key not in _GLOW_PATCH:
        R = int(radius * 2.1)
        x0, x1 = max(0, int(x) - R), min(W, int(x) + R + 1)
        y0, y1 = max(0, int(y) - R), min(H, int(y) + R + 1)
        if x1 <= x0 or y1 <= y0:
            _GLOW_PATCH[key] = None
        else:
            xs = np.arange(x0, x1, dtype=np.float32)[None, :] - x
            ys = np.arange(y0, y1, dtype=np.float32)[:, None] - y
            k = np.exp(-((xs * xs + ys * ys) / (radius * radius + 1e-6)) * 1.4).astype(np.float32)
            _GLOW_PATCH[key] = (x0, x1, y0, y1, k)
    patch = _GLOW_PATCH[key]
    if patch is None:
        return
    x0, x1, y0, y1, k = patch
    canvas[y0:y1, x0:x1] += k[..., None] * (np.asarray(color, np.float32) * intensity)


def bolt_points(x0, y0, x1, y1, seed, displace=0.16, depth=5):
    rng = np.random.default_rng(seed)
    pts = [(x0, y0), (x1, y1)]
    for d in range(depth):
        new = []
        for a_, b_ in zip(pts[:-1], pts[1:]):
            mx, my = (a_[0] + b_[0]) / 2, (a_[1] + b_[1]) / 2
            dx, dy = b_[0] - a_[0], b_[1] - a_[1]
            L = math.hypot(dx, dy) + 1e-6
            nx, ny = -dy / L, dx / L
            off = rng.normal(0, displace * L / (1.65 ** d))
            new += [a_, (mx + nx * off, my + ny * off)]
        new.append(pts[-1])
        pts = new
    return pts


def draw_bolt(canvas, pts, color, intensity, width=4, glow_radius=18):
    if intensity <= 0.01:
        return
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).line(pts, fill=255, width=width, joint="curve")
    core = np.asarray(mask, dtype=np.float32) / 255.0
    g1 = np.asarray(mask.filter(ImageFilter.GaussianBlur(glow_radius)), dtype=np.float32) / 255.0
    g2 = np.asarray(mask.filter(ImageFilter.GaussianBlur(glow_radius * 2.6)), dtype=np.float32) / 255.0
    col = np.asarray(color, np.float32)
    canvas += (g1[..., None] * 1.5 + g2[..., None] * 0.8) * col * intensity
    canvas += core[..., None] * (IVORY * 0.6 + col * 0.4) * intensity * 1.1


def rounded_mask(w, h, r):
    img = Image.new("L", (w, h), 0)
    ImageDraw.Draw(img).rounded_rectangle([0, 0, w - 1, h - 1], radius=r, fill=255)
    return np.asarray(img, dtype=np.float32) / 255.0


def fill_round_rect(canvas, x0, y0, w, h, r, color, opacity=1.0):
    if opacity <= 0.003:
        return
    m = rounded_mask(w, h, r) * opacity
    sx0, sy0 = max(0, -x0), max(0, -y0)
    sx1, sy1 = min(w, W - x0), min(h, H - y0)
    if sx1 <= sx0 or sy1 <= sy0:
        return
    mm = m[sy0:sy1, sx0:sx1, None]
    reg = canvas[y0 + sy0:y0 + sy1, x0 + sx0:x0 + sx1]
    reg *= (1 - mm)
    if color is not None:
        reg += np.asarray(color, np.float32) * mm


def blit_rounded(canvas, img_arr, x0, y0, radius, opacity=1.0):
    h, w = img_arr.shape[:2]
    m = rounded_mask(w, h, radius) * opacity
    sx0, sy0 = max(0, -x0), max(0, -y0)
    sx1, sy1 = min(w, W - x0), min(h, H - y0)
    if sx1 <= sx0 or sy1 <= sy0:
        return
    mm = m[sy0:sy1, sx0:sx1, None]
    region = canvas[y0 + sy0:y0 + sy1, x0 + sx0:x0 + sx1]
    region *= (1 - mm)
    region += img_arr[sy0:sy1, sx0:sx1] * mm


# ---- S2 章二 · 春雷惊蛰（11.6–16.3） ----
def make_bolt_set(seed, x0, y0, x1, y1, n_forks=5, main_w=(4.6, 1.4), br_w=(2.0, 0.6)):
    rng = np.random.default_rng(seed + 100)
    main = bolt_points(x0, y0, x1, y1, seed=seed, displace=0.105, depth=7)
    specs = [(main, main_w[0], main_w[1])]
    for k in range(n_forks):
        idx = int(rng.uniform(0.16, 0.82) * (len(main) - 1))
        px, py = main[idx]
        base_ang = math.atan2(y1 - y0, x1 - x0)
        ang = base_ang + rng.choice([-1, 1]) * rng.uniform(0.45, 1.0)
        L = rng.uniform(0.16, 0.36) * math.hypot(x1 - x0, y1 - y0)
        ex = px + math.cos(ang) * L
        ey = min(y1 + 30, py + math.sin(ang) * L * 0.7 + rng.uniform(20, 90))
        br = bolt_points(px, py, ex, ey, seed=seed * 131 + k + 7, displace=0.15, depth=5)
        specs.append((br, br_w[0] * rng.uniform(0.8, 1.1), br_w[1]))
        # 极细的支梢
        if k < 3:
            j = int(rng.uniform(0.3, 0.7) * (len(br) - 1))
            qx, qy = br[j]
            a2 = ang + rng.choice([-1, 1]) * rng.uniform(0.5, 1.1)
            L2 = L * rng.uniform(0.3, 0.5)
            tw = bolt_points(qx, qy, qx + math.cos(a2) * L2, qy + math.sin(a2) * L2 * 0.7, seed=seed * 977 + k + 3, displace=0.18, depth=4)
            specs.append((tw, 1.2, 0.5))

    scale = 2

    def layer(blur, color, gain):
        img = Image.new("L", (W * scale, H * scale), 0)
        d = ImageDraw.Draw(img)
        for pts, w0, w1 in specs:
            n = len(pts) - 1
            for i in range(n):
                w = max(1, int(round(lerp(w0, w1, i / max(1, n - 1)) * scale)))
                ax, ay = pts[i][0] * scale, pts[i][1] * scale
                bx, by = pts[i + 1][0] * scale, pts[i + 1][1] * scale
                d.line([(ax, ay), (bx, by)], fill=255, width=w)
                r = w // 2
                d.ellipse([bx - r, by - r, bx + r, by + r], fill=255)
        img = img.resize((W, H), Image.LANCZOS)
        if blur > 0:
            img = img.filter(ImageFilter.GaussianBlur(blur))
        m = np.asarray(img, dtype=np.float32) / 255.0
        return m[..., None] * (np.asarray(color, np.float32) * gain)

    halo = layer(30, (0.40, 0.32, 0.95), 0.62)
    glow = layer(9, (0.58, 0.50, 1.0), 0.85)
    core = layer(1.6, (0.93, 0.95, 1.0), 1.55)
    return halo + glow + core


_BOLT_LAYERS = None


def get_bolt_layers():
    global _BOLT_LAYERS
    if _BOLT_LAYERS is None:
        set_a = make_bolt_set(42, 1270, -30, 805, 760, n_forks=5)
        set_b = make_bolt_set(77, 1520, -30, 1165, 700, n_forks=5)
        set_c = make_bolt_set(23, 520, -30, 760, 640, n_forks=4)
        _BOLT_LAYERS = (set_a, set_b, set_c)
    return _BOLT_LAYERS


# (时间, 强度, 衰减, 使用哪组闪电)
S2_EVENTS = [(12.10, 0.50, 0.09, 0), (12.82, 1.00, 0.15, 0), (12.98, 0.38, 0.06, 0),
             (14.84, 0.88, 0.14, 1), (15.00, 0.30, 0.06, 1), (15.35, 0.32, 0.09, 2)]


def s2_flash(t):
    fl, pick = 0.0, 0
    for i, (t0, amp, dec, _) in enumerate(S2_EVENTS):
        if t >= t0:
            v = amp * math.exp(-(t - t0) / dec)
            if v > fl:
                fl, pick = v, S2_EVENTS[i][3]
    return min(fl, 1.15), pick


def scene_s2(c, t):
    b = 13.35
    f = 0.5

    def shot_a(canvas, tt):
        p = clamp((tt - 11.6) / 2.2)
        show_image(canvas, img("sz_gate"), lerp(1.05, 1.12, p), 0.5, lerp(0.45, 0.42, p))
        canvas *= np.array([0.42, 0.49, 0.72], np.float32)

    def shot_b(canvas, tt):
        p = clamp((tt - 13.35) / 2.95)
        show_image(canvas, img("sz_cliff"), lerp(1.05, 1.14, p), 0.5, lerp(0.46, 0.52, p))
        canvas *= np.array([0.48, 0.54, 0.76], np.float32)

    if t < b - f / 2:
        shot_a(c, t)
    elif t < b + f / 2:
        w = smooth((t - (b - f / 2)) / f)
        ca = np.empty_like(c); shot_a(ca, t)
        cb = np.empty_like(c); shot_b(cb, t)
        c[:] = ca * (1 - w) + cb * w
    else:
        shot_b(c, t)

    fl, pick = s2_flash(t)
    if fl > 0.01:
        layers = get_bolt_layers()
        gx = (980, 1330, 660)[pick]
        add_glow(c, gx, 180, 980, (0.52, 0.46, 1.0), 0.22 * fl)
        add_glow(c, gx, 420, 520, (0.72, 0.68, 1.0), 0.11 * fl)
        c += layers[pick] * fl
        c += fl * np.array([0.028, 0.032, 0.068], np.float32)
    add_snow(c, t, 0.95, wind=0.03)
    c *= (1 - SCRIM_TL)
    c *= (1 - SCRIM_BOTTOM)
    title_block(c, t, 11.85, 15.85, "春雷 · 惊蛰", "春雷惊蛰", "一声春雷，冰裂成光", size=158)
    caption(c, t, 12.6, 15.75, "惊蛰，是春雷唤醒万物的节气。")


# ---- S3 章三 · 以手为语（16.3–25.4，女皇实机逐帧 + 程序化夜空） ----
def ambient_gold(canvas, t, cx, cy, amount=1.0):
    rng = np.random.default_rng(19)
    for k in range(46):
        bx = rng.uniform(-210, 210)
        by = rng.uniform(-160, 180)
        sp = rng.uniform(18, 62)
        ph = rng.uniform(0, 6.28)
        rad = rng.uniform(1.6, 4.6)
        life = rng.uniform(0.25, 0.7)
        x = cx + bx + 26 * math.sin(t * 0.5 + ph)
        y = cy + by - sp * ((t * 0.32 + life) % 1.0) * 2.2
        a = amount * (0.35 + 0.35 * math.sin(t * 1.3 + ph)) * (0.5 + 0.5 * math.sin(math.pi * ((t * 0.32 + life) % 1.0)))
        add_dot(canvas, x, y, rad, GOLD, max(0.0, a) * 0.9, mode="add")
        if rad > 3.4:
            add_dot(canvas, x, y, rad * 3.2, GOLD, max(0.0, a) * 0.22, mode="add")


def scene_s3(c, t):
    tl = clamp(t, 16.3, 25.4)
    c[:] = NIGHT_BG
    add_snow(c, tl, 0.42)
    ae = smooth(ramp(tl, 16.35, 16.95)) * (1 - smooth(ramp(tl, 24.85, 25.38)))
    idx = int((tl - 16.3) * 10)
    screen_avatar(c, avatar_frame(idx), 1238, 555, 1020, opacity=ae, edge_fade=0.16)
    ambient_gold(c, tl, 1238, 630, amount=0.85 * ae)
    c *= (1 - 0.80 * SCRIM_BOTTOM)
    title_block(c, t, 16.5, 19.4, "冰之女皇 · 三维手语数字人", "以手为语", "指尖的光，是看得见的声音", size=150)
    caption(c, t, 17.0, 19.15, "在提瓦特，有一种语言不必出声。")
    sub_block(c, tl, 19.5, 24.9, ["不必出声，", "也能被听见。"], x=116, y=452, size=84)
    T("冰之女皇 · 三维手语数字人", F_SANS, 26, color=MUTED, spacing=4, shadow=8, shadow_alpha=0.5).draw(
        c, 118, 720,
        opacity=smooth(ramp(tl, 19.9, 20.5)) * 0.95 * (1 - smooth(ramp(tl, 24.85, 25.3))), align="left")
    words = [("你", 16.55, 18.05, 1650, 390), ("好", 18.4, 20.3, 1650, 480), ("谢谢", 20.75, 23.3, 1632, 395)]
    for wtext, a0, a1, wx, wy in words:
        if a0 <= tl <= a1:
            p = clamp((tl - a0) / (a1 - a0))
            a = smooth(p / 0.16) * (1 - smooth((p - 0.72) / 0.28))
            spr = T(wtext, F_SERIF, 86, color=IVORY, spacing=10, shadow=14, shadow_alpha=0.6, shadow_dy=5)
            spr.draw(c, wx, wy - 24 * ease_out(p), opacity=a * 0.96)
            draw_line(c, wx - 30, wy + 52, wx + 30, wy + 52, GOLD, a * 0.75, width=2)
    c *= (1 - 0.25 * SCRIM_TOP)


# ---- 实机展示通用覆盖 ----
def rec_base(c, rec_name, src_t, zoom=1.0, cx=0.5, cy=0.5):
    rec(rec_name).show(c, max(0.0, src_t), zoom, cx, cy)
    c *= 0.97


# ---- S5 实机 01 开屏 · 首页（25.4–32.2） ----
def scene_s5(c, t):
    segs = [
        dict(out0=25.4, out1=27.75, src0=0.55, src1=2.90, rec="home", zoom=1.03, cx=0.5, cy=0.5),
        dict(out0=27.75, out1=30.35, src0=3.25, src1=5.85, rec="home", zoom=1.0, cx=0.5, cy=0.5),
        dict(out0=30.35, out1=32.2, src0=6.60, src1=8.45, rec="home", zoom=1.0, cx=0.5, cy=0.5),
    ]

    def draw_seg(s, canvas, tt):
        st = s["src0"] + (clamp(tt, s["out0"] - 0.2, s["out1"] + 0.2) - s["out0"])
        z = s["zoom"]
        rec_base(canvas, s["rec"], st, z, s["cx"], s["cy"])

    run_sequence(c, t, segs, draw_seg, fade=0.24)
    c *= (1 - 0.5 * SCRIM_TOP)
    c *= (1 - SCRIM_BOTTOM_UI)
    pill_rec(c, opacity=smooth(ramp(t, 25.55, 25.95)) * (1 - smooth(ramp(t, 31.95, 32.2))))
    title_block(c, t, 25.65, 31.95, "实机展示 01", "开屏与首页", None, x=84, y=726, size=92)
    caption(c, t, 25.75, 27.55, "开屏 · 闪电与「惊蛰」同步闪烁", size=30)
    caption(c, t, 27.95, 30.15, "首页 · 让声音看得见", size=30)
    caption(c, t, 30.55, 32.0, "从这里开始 · 手语翻译 / 手语学习", size=30)


def run_sequence(c, t, segs, draw_fn, fade=0.2):
    # 在相邻片段边界做交叉淡化
    for i, s in enumerate(segs):
        a, b = s["out0"], s["out1"]
        is_last = i == len(segs) - 1
        if t < a - fade / 2 or (t >= b + fade / 2 and not is_last):
            continue
        if t > b + fade / 2 and is_last:
            continue
        if i > 0 and t < a + fade / 2:
            w = smooth((t - (a - fade / 2)) / fade)
            ca = np.empty_like(c); draw_fn(segs[i - 1], ca, min(t, a + fade / 2))
            cb = np.empty_like(c); draw_fn(s, cb, max(t, a - fade / 2))
            c[:] = ca * (1 - w) + cb * w
        elif not is_last and t >= b - fade / 2:
            w = smooth((t - (b - fade / 2)) / fade)
            ca = np.empty_like(c); draw_fn(s, ca, min(t, b + fade / 2))
            cb = np.empty_like(c); draw_fn(segs[i + 1], cb, max(t, b - fade / 2))
            c[:] = ca * (1 - w) + cb * w
        else:
            draw_fn(s, c, t)
        return


# ---- S6 实机 02 关于 · 数据（32.2–41.0） ----
def scene_s6(c, t):
    segs = [
        dict(out0=32.2, out1=35.6, src0=9.05, src1=11.45, rec="home", zoom=1.22, cx=0.5, cy=0.54),
        dict(out0=35.6, out1=38.1, src0=12.05, src1=13.45, rec="home", zoom=1.18, cx=0.5, cy=0.50),
        dict(out0=38.1, out1=41.0, src0=13.75, src1=15.75, rec="home", zoom=1.30, cx=0.5, cy=0.60),
    ]

    def draw_seg(s, canvas, tt):
        st = s["src0"] + (clamp(tt, s["out0"] - 0.2, s["out1"] + 0.2) - s["out0"])
        rec_base(canvas, s["rec"], st, s["zoom"], s["cx"], s["cy"])

    run_sequence(c, t, segs, draw_seg, fade=0.24)
    c *= (1 - 0.55 * SCRIM_TOP)
    c *= (1 - SCRIM_BOTTOM_UI)
    c *= (1 - 0.35 * SCRIM_BOTTOM)
    pill_rec(c, opacity=1 - smooth(ramp(t, 40.75, 41.0)))
    title_block(c, t, 32.35, 35.45, "实机展示 02", "关于惊蛰", None, x=84, y=726, size=92)
    title_block(c, t, 35.72, 37.95, "实机展示 02", "三件事", "同时发生", x=84, y=712, size=92)
    title_block(c, t, 38.22, 40.75, "实机展示 02", "真实数据", None, x=84, y=726, size=92)
    caption(c, t, 32.6, 35.3, "科技日新月异的未来，社会将变得更加平等与美好。", size=30)
    caption(c, t, 35.9, 37.85, "字幕先行 · 三维手语 · 缺词标注 — 三件事，同时发生", size=30)
    caption(c, t, 38.45, 40.7, "1419 个手语词条 · 1002 段三维动作 · 40 句日常会话 · 100% 本地离线运行", size=29)


# ---- S7 实机 03 手语翻译（41.0–52.6） ----
def scene_s7(c, t):
    # 打字 41.0–43.0；播放 43.0–52.6
    b = 43.0
    def shot_a(canvas, tt):
        st = 1.0 + (clamp(tt, 40.8, 43.2) - 41.0)
        rec_base(canvas, "demo", st, 1.60, 0.40, 0.82)
    def shot_b(canvas, tt):
        st = 3.15 + (clamp(tt, 42.8, 52.8) - 43.0) * 0.744
        rec_base(canvas, "demo", st, 1.08, 0.5, 0.46)
    f = 0.36
    if t < b - f / 2:
        shot_a(c, t)
    elif t < b + f / 2:
        w = smooth((t - (b - f / 2)) / f)
        ca = np.empty_like(c); shot_a(ca, t)
        cb = np.empty_like(c); shot_b(cb, t)
        c[:] = ca * (1 - w) + cb * w
    else:
        shot_b(c, t)
    c *= (1 - 0.5 * SCRIM_TOP)
    c *= (1 - SCRIM_BOTTOM_UI)
    pill_rec(c, opacity=1 - smooth(ramp(t, 52.35, 52.6)))
    title_block(c, t, 41.15, 52.35, "实机展示 03", "手语翻译", None, x=104, y=128, size=96)
    caption(c, t, 41.2, 42.85, "输入一句话，回车确认。", size=30)
    caption(c, t, 43.25, 52.3, "动作、词、句子：三层数据合成一段三维手语", size=30)
    # 左侧当前手势大字
    words = [("你", 43.25, 45.35), ("好", 45.65, 48.2), ("谢谢", 48.6, 52.15)]
    for wtxt, a0, a1 in words:
        if a0 <= t <= a1:
            a = smooth(ramp(t, a0, a0 + 0.3)) * (1 - smooth(ramp(t, a1 - 0.3, a1)))
            spr = T(wtxt, F_BRUSH, 150, color=IVORY, spacing=14, shadow=16, shadow_alpha=0.62, shadow_dy=6)
            spr.draw(c, 286, 470, opacity=a, align="center")
            draw_line(c, 286 - 34, 566, 286 + 34, 566, GOLD, a * 0.8, width=2)
            T("当 前 手 势", F_SANS, 22, color=MUTED, spacing=4, shadow=8, shadow_alpha=0.5).draw(c, 286, 604, opacity=a * 0.9)


# ---- S8 实机 04 手语学习（52.6–61.8） ----
def scene_s8(c, t):
    tl = clamp(t, 52.6, 61.8)
    st = 2.55 + (tl - 52.6) * 0.76
    rec_base(c, "learn", st, 1.05, 0.5, 0.48)
    c *= (1 - 0.5 * SCRIM_TOP)
    c *= (1 - SCRIM_BOTTOM_UI)
    pill_rec(c, opacity=1 - smooth(ramp(t, 61.55, 61.8)))
    title_block(c, t, 52.76, 61.55, "实机展示 04", "手语学习", None, x=84, y=726, size=92)
    caption(c, t, 52.85, 54.85, "转动轮盘，选一个日常词。", size=30)
    caption(c, t, 55.1, 61.5, "「请」 — 三维示范与动作说明同步出现", size=30)
    caption(c, t, 57.7, 61.5, "58 个日常词汇 · 7 类生活场景 · 离线可用", size=27, y=1048, color=GOLD, opacity=0.95)


# ---- S9 默然有声（61.8–68.0）：暖色产品展示 ----
_SHOT = None


def get_shot():
    global _SHOT
    if _SHOT is None:
        im = Image.open(os.path.join(ROOT, "素材", "演示页截图.png")).convert("RGB")
        im = im.resize((900, 506), Image.LANCZOS)
        _SHOT = np.asarray(im, dtype=np.float32) / 255.0
    return _SHOT


def scene_s9(c, t):
    tl = clamp(t, 61.8, 68.0)
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    top = np.array([0.070, 0.055, 0.048], np.float32)
    bot = np.array([0.165, 0.115, 0.080], np.float32)
    c[:] = top * (1 - yy) + bot * yy
    add_glow(c, 1520, 150, 820, (1.0, 0.78, 0.50), 0.30)
    add_glow(c, 240, 1020, 760, (0.92, 0.62, 0.36), 0.20)
    for k in range(30):
        x = (k * 0.381) % 1 * W + 30 * math.sin(tl * 0.3 + k)
        y = ((k * 0.613) % 1 * H - (tl - 61.8) * 16 * (0.3 + (k % 5) * 0.1)) % H
        add_dot(c, x, y, 4 + (k % 4) * 2.2, (1.0, 0.85, 0.62), 0.10 + 0.06 * math.sin(tl * 0.8 + k), mode="add")
    ac = smooth(ramp(tl, 62.0, 62.65))
    if ac > 0.01:
        slide = 24 * (1 - ease_out(ramp(tl, 62.0, 62.8)))
        x0, y0 = int(984 + slide), 292
        cw, ch = 900, 506
        fill_round_rect(c, x0 - 35, y0 - 28, cw + 70, ch + 80, 34, None, 0.55 * ac)
        fill_round_rect(c, x0 - 10, y0 - 10, cw + 20, ch + 20, 22, (0.10, 0.085, 0.07), ac)
        blit_rounded(c, get_shot(), x0, y0, 16, ac)
        draw_line(c, x0 + 24, y0 - 10, x0 + cw - 24, y0 - 10, GOLD, ac * 0.55, width=2)
    title_block(c, t, 62.0, 67.6, "现实 · 让声音看得见", "默然有声", None, x=92, y=94, size=124)
    sub_block(c, tl, 62.4, 64.85, ["中国有超过两千万听障人士，", "却只有一万余专业手语翻译。"], x=96, y=468, size=50, line_gap=1.42)
    sub_block(c, tl, 65.0, 67.7, ["当字幕、手语与解释", "同时出现在同一块屏幕上，", "沉默才真正被听见。"], x=96, y=430, size=46, line_gap=1.42)
    caption(c, t, 62.3, 67.6, "惊蛰 · 手语翻译 · 字幕 / 手语 / 解释同步呈现", size=26, color=GOLD, opacity=0.92)


# ---- S10 落版（68.0–75.3） ----
def scene_s10(c, t):
    b = 70.3
    f = 0.6

    def shot_a(canvas, tt):
        canvas[:] = NIGHT_BG
        add_snow(canvas, tt, 0.42)
        idx = 46 + int((clamp(tt, 68.0, 70.6) - 68.0) * 10)
        screen_avatar(canvas, avatar_frame(idx), 1320, 555, 1030, opacity=1.0, edge_fade=0.16)
        ambient_gold(canvas, tt, 1320, 640, amount=0.7)
        a = smooth(ramp(tt, 68.2, 68.85))
        draw_line(canvas, 112, 372, 112 + 84 * ease_out(ramp(tt, 68.2, 68.8)), 372, GOLD, a * 0.9, width=2)
        T("谢谢", F_BRUSH, 168, color=IVORY, spacing=18, shadow=16, shadow_alpha=0.6, shadow_dy=6).draw(
            canvas, 104, 478, opacity=a, align="left")
        T("每一个手势，都是一句话。", F_SERIF, 48, color=GOLD, spacing=6, shadow=10, shadow_alpha=0.5).draw(
            canvas, 112, 610, opacity=a, align="left")
        T("让声音看得见。", F_SANS, 30, color=MUTED, spacing=8, shadow=8, shadow_alpha=0.5).draw(
            canvas, 112, 688, opacity=a, align="left")

    def shot_b(canvas, tt):
        p = clamp((tt - 70.3) / 5.0)
        show_image(canvas, img("sz_moon"), lerp(1.12, 1.2, p), 0.5, 0.46)
        canvas *= 0.52
        add_snow(canvas, tt, 0.55, wind=-0.004)
        canvas *= (1 - 0.35 * SCRIM_TOP)

    if t < b - f / 2:
        shot_a(c, t)
    elif t < b + f / 2:
        w = smooth((t - (b - f / 2)) / f)
        ca = np.empty_like(c); shot_a(ca, t)
        cb = np.empty_like(c); shot_b(cb, t)
        c[:] = ca * (1 - w) + cb * w
    else:
        shot_b(c, t)
    if t >= 70.45:
        a = smooth(ramp(t, 70.5, 71.25))
        a2 = smooth(ramp(t, 70.95, 71.6))
        a3 = smooth(ramp(t, 71.35, 72.0))
        a4 = smooth(ramp(t, 71.7, 72.35))
        T("—  惊 蛰  ·  THUNDER IN THE NIGHT  —", F_SANS, 26, color=MUTED, spacing=5, shadow=10, shadow_alpha=0.5).draw(c, 960, 286, opacity=a * 0.95)
        tt = T("惊蛰", F_BRUSH, 228, color=IVORY, spacing=30, shadow=22, shadow_alpha=0.6, shadow_dy=8)
        tt.draw(c, 960, 432, opacity=a)
        seal().draw(c, 960 + tt.w / 2 - 28, 512, opacity=a * 0.95, scale=0.92)
        T("惊蛰初醒，默然有声", F_SERIF, 50, color=GOLD, spacing=16, shadow=12, shadow_alpha=0.55, shadow_dy=4).draw(c, 960, 606, opacity=a2)
        lp = ease_out(ramp(t, 71.3, 71.9))
        draw_line(c, 960 - 150 * lp, 654, 960 + 150 * lp, 654, GOLD, a3 * 0.75, width=1)
        T("让 声 音 看 得 见   ·   LET  EVERY  VOICE  BE  SEEN", F_SANS, 23, color=MUTED, spacing=4, shadow=8, shadow_alpha=0.5).draw(c, 960, 688, opacity=a3 * 0.92)
        T("1419 个手语词条   ·   1002 段三维手语动作   ·   40 句日常会话   ·   100% 本地离线运行", F_SANS, 26, color=IVORY, spacing=1, shadow=8, shadow_alpha=0.55).draw(c, 960, 792, opacity=a4 * 0.86)
        T("东南大学  ·  惊蛰团队", F_SANS, 31, color=IVORY, spacing=8, shadow=10, shadow_alpha=0.55).draw(c, 960, 872, opacity=a4)


# ============================================================
# 时间线与总合成
# ============================================================
SCENES = [
    ("s0", 0.0, 6.3, scene_s0),
    ("s1", 6.3, 11.6, scene_s1),
    ("s2", 11.6, 16.3, scene_s2),
    ("s3", 16.3, 25.4, scene_s3),
    ("s5", 25.4, 32.2, scene_s5),
    ("s6", 32.2, 41.0, scene_s6),
    ("s7", 41.0, 52.6, scene_s7),
    ("s8", 52.6, 61.8, scene_s8),
    ("s9", 61.8, 68.0, scene_s9),
    ("s10", 68.0, 75.3, scene_s10),
]

CROSS = {
    6.3: 0.0,
    11.6: 0.42,
    16.3: 0.5,
    25.4: 0.0,
    32.2: 0.28,
    41.0: 0.32,
    52.6: 0.32,
    61.8: 0.6,
    68.0: 0.5,
}

FLASHES = [(5.9, 0.22, 0.07), (6.16, 0.55, 0.10)] + [(t0, amp * 0.21, dec) for t0, amp, dec, _ in S2_EVENTS]


def draw_scene(idx, c, t):
    name, a, b, fn = SCENES[idx]
    c[:] = 0
    fn(c, t)


def render_frame(t):
    c = np.zeros((H, W, 3), np.float32)
    # 找当前场景
    idx = len(SCENES) - 1
    for i, (_, a, b, fn) in enumerate(SCENES):
        if a <= t < b:
            idx = i
            break
    # 场景交叉淡化（居中于边界）
    cur_a = SCENES[idx][1]
    if idx > 0 and cur_a in CROSS and CROSS[cur_a] > 0 and t < cur_a + CROSS[cur_a] / 2:
        d = CROSS[cur_a]
        w = smooth((t - (cur_a - d / 2)) / d)
        ca = np.empty_like(c); SCENES[idx - 1][3](ca, t)
        cb = np.empty_like(c); SCENES[idx][3](cb, t)
        c[:] = ca * (1 - w) + cb * w
    elif idx < len(SCENES) - 1:
        nxt_a = SCENES[idx + 1][1]
        if nxt_a in CROSS and CROSS[nxt_a] > 0 and t >= nxt_a - CROSS[nxt_a] / 2:
            d = CROSS[nxt_a]
            w = smooth((t - (nxt_a - d / 2)) / d)
            ca = np.empty_like(c); SCENES[idx][3](ca, t)
            cb = np.empty_like(c); SCENES[idx + 1][3](cb, t)
            c[:] = ca * (1 - w) + cb * w
        else:
            SCENES[idx][3](c, t)
    else:
        SCENES[idx][3](c, t)

    # 黑场淡入淡出（S4→S5 之间，以及片头片尾）
    if t < 0.9:
        c *= smooth(t / 0.9)
    if 25.12 <= t < 25.42:
        c *= 1 - smooth(ramp(t, 25.12, 25.4))
    if 25.4 <= t < 25.75:
        c *= smooth(ramp(t, 25.4, 25.75))
    if t >= 74.25:
        c *= 1 - smooth(ramp(t, 74.25, 75.0))

    flash_overlay(c, t, FLASHES)

    # 收尾
    c *= VIGNETTE
    c = np.clip(c, 0, 1)
    return (c * 255 + 0.5).astype(np.uint8)


def _render_chunk(args):
    f0, f1 = args
    out = bytearray()
    for f in range(f0, f1):
        out += render_frame(f / FPS).tobytes()
    return bytes(out)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "full"
    if mode == "preview":
        times = [float(x) for x in sys.argv[2:]]
        outdir = os.path.join(ROOT, "预览", "帧75")
        os.makedirs(outdir, exist_ok=True)
        for i in range(0, len(times), 12):
            chunk = times[i:i + 12]
            imgs = []
            for tt in chunk:
                im = render_frame(tt)
                imgs.append(cv2.resize(im, (640, 360), interpolation=cv2.INTER_AREA))
            while len(imgs) % 3:
                imgs.append(np.zeros_like(imgs[0]))
            rows = [np.concatenate(imgs[j:j + 3], axis=1) for j in range(0, len(imgs), 3)]
            sheet = np.concatenate(rows, axis=0)
            path = os.path.join(outdir, f"contact_{i // 12}.png")
            Image.fromarray(sheet).save(path)
            print("wrote", path, chunk)
        return

    from concurrent.futures import ProcessPoolExecutor
    import time
    workers = int(os.environ.get("PROMO_WORKERS", "10"))
    chunk = int(os.environ.get("PROMO_CHUNK", "12"))
    out_mp4 = os.path.join(ROOT, "预览", "成片75_母版.mp4")
    wav = os.path.join(ROOT, "混音75.wav")
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", wav,
        "-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "19", "-b:v", "24M", "-maxrate", "50M", "-bufsize", "100M",
        "-profile:v", "high", "-pix_fmt", "yuv420p", "-g", "60",
        "-c:a", "aac", "-b:a", "256k", "-shortest", "-movflags", "+faststart",
        out_mp4,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    chunks = [(i, min(i + chunk, N)) for i in range(0, N, chunk)]
    t0 = time.time()
    print(f"parallel render: {workers} workers, {len(chunks)} chunks, {N} frames", flush=True)
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for k, data in enumerate(ex.map(_render_chunk, chunks)):
            proc.stdin.write(data)
            if (k + 1) % 12 == 0 or k == len(chunks) - 1:
                done = min(N, (k + 1) * chunk)
                print(f"frames {done}/{N}  {time.time() - t0:.1f}s", flush=True)
    proc.stdin.close()
    rc = proc.wait()
    print("done rc=", rc, f"{time.time() - t0:.1f}s", out_mp4)


if __name__ == "__main__":
    main()
