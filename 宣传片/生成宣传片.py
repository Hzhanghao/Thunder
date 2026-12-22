"""《惊蛰》30 秒宣传片 · 本地程序化渲染（纯 Python + ffmpeg）"""
import os
import sys
import math
import glob
import json
import subprocess

import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.dirname(os.path.abspath(__file__))
W, H = 1920, 1080
FPS = 30
DUR = 30.0
N = int(FPS * DUR)

FONT_DISPLAY = r"C:\Windows\Fonts\YouSheBiaoTiHei-2 1.ttf"
FONT_SERIF = r"C:\Windows\Fonts\NotoSerifSC-VF.ttf"
FONT_SANS = r"C:\Windows\Fonts\msyh.ttc"
FONT_SANS_BD = r"C:\Windows\Fonts\msyhbd.ttc"
FONT_KAI = r"C:\Windows\Fonts\simkai.ttf"

CYAN = np.array([0.486, 0.906, 0.878], np.float32)
VIOLET = np.array([0.718, 0.612, 1.0], np.float32)
GOLD = np.array([1.0, 0.722, 0.42], np.float32)
PALEGOLD = np.array([1.0, 0.88, 0.65], np.float32)
ICE = np.array([0.75, 0.92, 1.0], np.float32)
WHITE = np.array([0.95, 0.97, 1.0], np.float32)
INK = np.array([0.16, 0.13, 0.10], np.float32)


def clamp01(x):
    return max(0.0, min(1.0, float(x)))


def smooth(x):
    x = clamp01(x)
    return x * x * (3 - 2 * x)


def ease_out(x):
    x = clamp01(x)
    return 1 - (1 - x) ** 3


def ramp(t, a, b):
    return clamp01((t - a) / max(1e-6, b - a))


def lerp(a, b, k):
    return a + (b - a) * k


# ============================================================
# 低分辨率噪声 / 背景
# ============================================================
def lowres_noise(seed, gw, gh, w, h):
    rng = np.random.default_rng(seed)
    g = rng.random((gh, gw)).astype(np.float32)
    g = cv2.resize(g, (w, h), interpolation=cv2.INTER_CUBIC)
    g = (g - g.min()) / (g.max() - g.min() + 1e-6)
    return g


def make_sky(top, mid, hor, mid_stop=0.55):
    ys = np.linspace(0, 1, H, dtype=np.float32)
    out = np.empty((H, W, 3), np.float32)
    for c in range(3):
        col = np.interp(ys, [0.0, mid_stop, 1.0], [top[c], mid[c], hor[c]]).astype(np.float32)
        out[:, :, c] = col[:, None]
    return out


SKY_NIGHT = make_sky((0.012, 0.024, 0.082), (0.035, 0.066, 0.170), (0.075, 0.140, 0.300))
SKY_DAWN = make_sky((0.110, 0.090, 0.240), (0.360, 0.220, 0.360), (1.000, 0.700, 0.400), 0.72)
SKY_WARM = make_sky((1.000, 0.975, 0.930), (1.000, 0.915, 0.780), (1.000, 0.830, 0.640), 0.6)


def add_aurora(canvas, t, amount=1.0):
    if amount <= 0.001:
        return
    w, h = 192, 108
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    xx = np.linspace(0, 1, w, dtype=np.float32)[None, :]
    a = np.zeros((h, w), np.float32)
    ribbons = [(0.20, 0.055, 4.0, 0.22, 0.062), (0.30, 0.045, 3.0, -0.16, 0.050), (0.13, 0.035, 5.2, 0.36, 0.034)]
    for i, (yb, amp, freq, speed, width) in enumerate(ribbons):
        center = yb + amp * np.sin(2 * np.pi * (freq * xx + speed * t) + i * 1.7) \
            + 0.028 * np.sin(2 * np.pi * (2.3 * xx - 0.28 * t + i))
        band = np.exp(-((yy - center) / width) ** 2)
        ripple = 0.55 + 0.45 * np.sin(2 * np.pi * (7 * xx + 1.3 * yy + 0.45 * t) + i * 2.0)
        curtain = 0.55 + 0.45 * np.sin(2 * np.pi * (17 * xx + 0.7 * t) + i)
        a = np.maximum(a, band * (0.5 + 0.5 * ripple * curtain))
    mixc = (0.5 + 0.5 * np.sin(2 * np.pi * (0.8 * xx + 0.03 * t)))[..., None]
    col = CYAN[None, None, :] * 0.62 + VIOLET[None, None, :] * 0.38
    col = col * (1 - mixc) + (CYAN[None, None, :] * 0.25 + VIOLET[None, None, :] * 0.75) * mixc
    a = cv2.resize(a, (W, H), interpolation=cv2.INTER_CUBIC) * amount
    col = cv2.resize(col, (W, H), interpolation=cv2.INTER_CUBIC)
    canvas += a[..., None] * col * 0.78


_rng_star = np.random.default_rng(11)
STARS = []
for _ in range(430):
    STARS.append((
        _rng_star.uniform(0, 1), _rng_star.uniform(0, 0.72), _rng_star.uniform(0.6, 1.8),
        _rng_star.uniform(0, 6.28), _rng_star.uniform(0.6, 2.2), _rng_star.uniform(0.35, 1.0),
        _rng_star.choice([0, 1, 2], p=[0.62, 0.25, 0.13]),
    ))
STAR_COLS = [WHITE, CYAN, PALEGOLD]


def add_stars(canvas, t, amount=1.0):
    if amount <= 0.001:
        return
    for x, y, r, ph, tw, base, ci in STARS:
        b = base * (0.55 + 0.45 * math.sin(t * tw * 2.2 + ph)) * amount
        px, py = x * W, y * H
        rad = max(1.0, r * 1.6)
        add_dot(canvas, px, py, rad, STAR_COLS[ci], b * 0.9, mode="add")
        if r > 1.45:
            add_dot(canvas, px, py, rad * 3.2, STAR_COLS[ci], b * 0.16, mode="add")


_rng_snow = np.random.default_rng(5)
SNOW = []
for _ in range(260):
    depth = _rng_snow.random()
    SNOW.append((
        _rng_snow.uniform(0, 1), _rng_snow.uniform(0, 1),
        _rng_snow.uniform(0.018, 0.075) * (0.45 + depth),
        _rng_snow.uniform(0.006, 0.03), _rng_snow.uniform(0, 6.28),
        _rng_snow.uniform(0.9, 3.4) * (0.6 + depth * 0.9),
        _rng_snow.uniform(0.25, 0.85), depth,
    ))


def add_snow(canvas, t, amount=1.0, upward=False, wind=0.0, warm=0.0):
    if amount <= 0.001:
        return
    col = (WHITE * (1 - warm) + PALEGOLD * warm).astype(np.float32)
    for x0, y0, sp, drift, ph, rad, base, depth in SNOW:
        if upward:
            y = (y0 - sp * t * 1.2) % 1.0
        else:
            y = (y0 + sp * t) % 1.0
        x = (x0 + drift * math.sin(t * 0.8 + ph) + wind * t * (0.5 + depth)) % 1.0
        a = base * amount * (0.35 + 0.65 * depth)
        add_dot(canvas, x * W, y * H, rad, col, a, mode="alpha")


def add_dot(canvas, x, y, r, color, a, mode="add"):
    if a <= 0.002:
        return
    R = int(r * 3) + 1
    x0, x1 = max(0, int(x) - R), min(W, int(x) + R + 1)
    y0, y1 = max(0, int(y) - R), min(H, int(y) + R + 1)
    if x1 <= x0 or y1 <= y0:
        return
    xs = np.arange(x0, x1, dtype=np.float32)[None, :] - x
    ys = np.arange(y0, y1, dtype=np.float32)[:, None] - y
    k = np.exp(-(xs * xs + ys * ys) / (2 * r * r + 1e-6)) * a
    c = color if isinstance(color, np.ndarray) else np.array(color, np.float32)
    if mode == "add":
        canvas[y0:y1, x0:x1] += k[..., None] * c
    else:
        k = k[..., None]
        canvas[y0:y1, x0:x1] = canvas[y0:y1, x0:x1] * (1 - k) + c * k


def add_glow_big(canvas, x, y, radius, color, intensity):
    if intensity <= 0.002:
        return
    R = int(radius * 2.2)
    x0, x1 = max(0, int(x) - R), min(W, int(x) + R + 1)
    y0, y1 = max(0, int(y) - R), min(H, int(y) + R + 1)
    if x1 <= x0 or y1 <= y0:
        return
    xs = np.arange(x0, x1, dtype=np.float32)[None, :] - x
    ys = np.arange(y0, y1, dtype=np.float32)[:, None] - y
    d2 = (xs * xs + ys * ys) / (radius * radius + 1e-6)
    k = np.exp(-d2 * 1.4) * intensity
    c = color if isinstance(color, np.ndarray) else np.array(color, np.float32)
    canvas[y0:y1, x0:x1] += k[..., None] * c


# ============================================================
# 文字精灵
# ============================================================
_FONT_CACHE = {}


def get_font(path, size, index=0):
    key = (path, size, index)
    if key not in _FONT_CACHE:
        _FONT_CACHE[key] = ImageFont.truetype(path, size, index=index)
    return _FONT_CACHE[key]


class Sprite:
    __slots__ = ("rgb", "a", "add")

    def __init__(self, rgb, a, add):
        self.rgb = rgb
        self.a = a
        self.add = add

    @property
    def shape(self):
        return self.a.shape

    def draw(self, canvas, cx, cy, opacity=1.0, scale=1.0, rot=0.0, align="center"):
        if opacity <= 0.002:
            return
        rgb, a, add = self.rgb, self.a, self.add
        if abs(scale - 1.0) > 1e-3:
            nw, nh = max(1, int(rgb.shape[1] * scale)), max(1, int(rgb.shape[0] * scale))
            rgb = cv2.resize(rgb, (nw, nh), interpolation=cv2.INTER_LINEAR)
            a = cv2.resize(a, (nw, nh), interpolation=cv2.INTER_LINEAR)
            if add is not None:
                add = cv2.resize(add, (nw, nh), interpolation=cv2.INTER_LINEAR)
        if abs(rot) > 1e-3:
            h, w = a.shape
            M = cv2.getRotationMatrix2D((w / 2, h / 2), rot, 1.0)
            rgb = cv2.warpAffine(rgb, M, (w, h), flags=cv2.INTER_LINEAR)
            a = cv2.warpAffine(a, M, (w, h), flags=cv2.INTER_LINEAR)
            if add is not None:
                add = cv2.warpAffine(add, M, (w, h), flags=cv2.INTER_LINEAR)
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
        dx0, dy0 = x0 + sx0, y0 + sy0
        dx1, dy1 = x0 + sx1, y0 + sy1
        aa = a[sy0:sy1, sx0:sx1, None] * opacity
        region = canvas[dy0:dy1, dx0:dx1]
        region *= (1 - aa)
        region += rgb[sy0:sy1, sx0:sx1] * opacity
        if add is not None:
            region += add[sy0:sy1, sx0:sx1] * opacity


def text_sprite(text, font_path, size, color=(1, 1, 1), gradient=None, glow=None,
                glow_radius=22, glow_gain=0.85, spacing=0, stroke=0, stroke_color=None,
                glow2=None, glow2_radius=46, glow2_gain=0.55):
    font = get_font(font_path, size)
    widths = [font.getlength(ch) for ch in text]
    pad = max(8, glow_radius * 2, glow2_radius * 2)
    total_w = int(sum(widths) + spacing * max(0, len(text) - 1)) + pad * 2
    asc, desc = font.getmetrics()
    h = asc + desc + pad * 2
    mask = Image.new("L", (total_w, h), 0)
    d = ImageDraw.Draw(mask)
    x = pad
    for ch, w in zip(text, widths):
        d.text((x, pad), ch, font=font, fill=255)
        x += w + spacing
    m = np.asarray(mask, dtype=np.float32) / 255.0
    rgb = np.empty((h, total_w, 3), np.float32)
    if gradient is not None:
        top, bot = np.array(gradient[0], np.float32), np.array(gradient[1], np.float32)
        k = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
        rgb[:] = top * (1 - k) + bot * k
    else:
        rgb[:] = np.array(color, np.float32)
    rgb *= m[..., None]
    add = None
    if glow is not None:
        g = np.asarray(mask.filter(ImageFilter.GaussianBlur(glow_radius)), dtype=np.float32) / 255.0
        add = g[..., None] * np.array(glow, np.float32) * glow_gain
    if glow2 is not None:
        g2 = np.asarray(mask.filter(ImageFilter.GaussianBlur(glow2_radius)), dtype=np.float32) / 255.0
        extra = g2[..., None] * np.array(glow2, np.float32) * glow2_gain
        add = extra if add is None else add + extra
    return Sprite(rgb, m, add)


# ============================================================
# 预渲染的静态场景元素
# ============================================================
def make_silhouette():
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # 远山两层
    for seed, base_y, amp, col in ((21, 0.70, 0.06, (10, 20, 46, 255)), (22, 0.74, 0.045, (7, 14, 34, 255))):
        rng = np.random.default_rng(seed)
        n = 60
        ridge = base_y + amp * (cv2.resize(rng.random((1, 8)).astype(np.float32), (n, 1)).ravel() - 0.5) * 2
        pts = [(0, H)] + [(i / (n - 1) * W, float(ridge[i]) * H) for i in range(n)] + [(W, H)]
        d.polygon(pts, fill=col)
        # 雪顶高光
        for i in range(1, n - 1):
            if ridge[i] < ridge[i - 1] and ridge[i] < ridge[i + 1]:
                px, py = i / (n - 1) * W, float(ridge[i]) * H
                d.polygon([(px, py), (px - 34, py + 26), (px + 30, py + 30)], fill=(120, 160, 220, 34))
    # 冰晶教堂剪影
    dark = (7, 13, 32, 255)
    edge = (34, 58, 104, 255)
    # 主体
    d.rectangle([420, 640, 760, 860], fill=dark)
    # 中央尖塔
    d.polygon([(540, 640), (590, 360), (640, 640)], fill=dark)
    d.line([(540, 640), (590, 360), (640, 640)], fill=edge, width=2)
    d.line([(590, 360), (590, 300)], fill=dark, width=5)
    # 两侧尖塔
    d.polygon([(430, 660), (465, 470), (500, 660)], fill=dark)
    d.polygon([(680, 660), (715, 470), (750, 660)], fill=dark)
    d.line([(430, 660), (465, 470), (500, 660)], fill=edge, width=2)
    d.line([(680, 660), (715, 470), (750, 660)], fill=edge, width=2)
    # 侧廊
    d.rectangle([330, 720, 420, 860], fill=dark)
    d.polygon([(330, 720), (375, 640), (420, 720)], fill=dark)
    d.rectangle([760, 720, 850, 860], fill=dark)
    d.polygon([(760, 720), (805, 640), (850, 720)], fill=dark)
    # 玫瑰窗
    for r, a in ((40, 120), (26, 200), (12, 255)):
        d.ellipse([590 - r, 610 - r, 590 + r, 610 + r], outline=(124, 231, 224, a), width=3)
    # 小窗
    for wx in (456, 486, 694, 724):
        d.rectangle([wx - 5, 740, wx + 5, 790], fill=(124, 231, 224, 120))
    for wx in (380, 800):
        d.rectangle([wx - 4, 760, wx + 4, 800], fill=(255, 184, 107, 90))
    # 教堂底部的冰雪台地
    d.polygon([(250, 880), (600, 845), (960, 870), (960, 1000), (250, 1000)], fill=(5, 10, 26, 255))
    return img


SILHOUETTE = np.asarray(make_silhouette(), dtype=np.float32) / 255.0


def composite_rgba(canvas, rgba, opacity=1.0):
    a = rgba[:, :, 3:4] * opacity
    canvas *= (1 - a)
    canvas += rgba[:, :, :3] * a


def draw_windmill(canvas, t):
    cx, cy, r = 1500.0, 690.0, 62.0
    mask = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(mask)
    d.polygon([(cx - 22, cy + 140), (cx - 12, cy - 8), (cx + 12, cy - 8), (cx + 22, cy + 140)], fill=255)
    ang = t * 0.55
    for k in range(4):
        a = ang + k * math.pi / 2
        ex, ey = cx + math.cos(a) * r, cy + math.sin(a) * r
        px, py = -math.sin(a) * 7, math.cos(a) * 7
        d.polygon([(cx, cy), (ex + px, ey + py), (ex - px, ey - py)], fill=255)
    m = np.asarray(mask, dtype=np.float32) / 255.0 * 0.92
    canvas *= (1 - m[..., None])
    canvas += m[..., None] * np.array([0.03, 0.05, 0.13], np.float32)


# 冰晶
CRYSTAL_POLY = [(0, -250), (100, -120), (126, 55), (42, 240), (-52, 232), (-120, 40), (-92, -125)]
CRYSTAL_FACETS = [
    ([(0, -250), (0, 20), (-92, -125)], 0.20),
    ([(0, -250), (100, -120), (0, 20)], 0.32),
    ([(100, -120), (126, 55), (0, 20)], 0.16),
    ([(0, 20), (126, 55), (42, 240)], 0.26),
    ([(0, 20), (42, 240), (-52, 232)], 0.14),
    ([(0, 20), (-52, 232), (-120, 40)], 0.24),
    ([(0, 20), (-120, 40), (-92, -125)], 0.12),
]
CRYSTAL_MASK = None


def crystal_mask():
    global CRYSTAL_MASK
    if CRYSTAL_MASK is None:
        img = Image.new("L", (W, H), 0)
        pts = [(960 + x, 640 + y) for x, y in CRYSTAL_POLY]
        ImageDraw.Draw(img).polygon(pts, fill=255)
        CRYSTAL_MASK = np.asarray(img, dtype=np.float32) / 255.0
    return CRYSTAL_MASK


def draw_crystal(canvas, cx, cy, scale, t, glow=1.0, opacity=1.0):
    pulse = 0.82 + 0.18 * math.sin(t * 2.2)
    add_glow_big(canvas, cx, cy, 340 * scale, CYAN, 0.34 * glow * pulse * opacity)
    add_glow_big(canvas, cx, cy, 170 * scale, VIOLET, 0.16 * glow * opacity)
    # 晶体本体
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for pts, fa in CRYSTAL_FACETS:
        pp = [(cx + x * scale, cy + y * scale) for x, y in pts]
        d.polygon(pp, fill=(150, 220, 255, int(255 * fa * opacity)))
        d.line(pp + [pp[0]], fill=(220, 245, 255, int(200 * opacity)), width=2)
    pp = [(cx + x * scale, cy + y * scale) for x, y in CRYSTAL_POLY]
    d.line(pp + [pp[0]], fill=(235, 250, 255, int(230 * opacity)), width=3)
    rgba = np.asarray(img, dtype=np.float32) / 255.0
    composite_rgba(canvas, rgba, 1.0)
    # 内部冻结的声波
    poly_img = Image.new("L", (W, H), 0)
    ImageDraw.Draw(poly_img).polygon(pp, fill=255)
    pm = np.asarray(poly_img, dtype=np.float32) / 255.0
    wav = Image.new("L", (W, H), 0)
    wd = ImageDraw.Draw(wav)
    for k, (amp, freq, sp, wd_) in enumerate([(52, 0.045, 2.0, 5), (30, 0.075, -2.8, 4), (16, 0.11, 3.8, 3)]):
        pts = []
        for xi in range(-100, 101, 3):
            yy = amp * math.sin(xi * freq + t * sp + k * 1.3) * math.exp(-(xi * xi) / 9000)
            pts.append((cx + xi * scale * 0.95, cy + 20 * scale + yy * scale))
        wd.line(pts, fill=255, width=wd_)
    wm = np.asarray(wav, dtype=np.float32) / 255.0
    wg = np.asarray(wav.filter(ImageFilter.GaussianBlur(8)), dtype=np.float32) / 255.0
    wave_a = np.clip((wm * 1.0 + wg * 1.4) * pm, 0, 1.4) * opacity * pulse
    canvas += wave_a[..., None] * (CYAN * 0.45 + WHITE * 0.55) * 0.9


# ============================================================
# 闪电
# ============================================================
def bolt_points(x0, y0, x1, y1, seed, displace=0.16, depth=5):
    rng = np.random.default_rng(seed)
    pts = [(x0, y0), (x1, y1)]
    for d in range(depth):
        new = []
        for a, b in zip(pts[:-1], pts[1:]):
            mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
            dx, dy = b[0] - a[0], b[1] - a[1]
            L = math.hypot(dx, dy) + 1e-6
            nx, ny = -dy / L, dx / L
            off = rng.normal(0, displace * L / (1.65 ** d))
            new += [a, (mx + nx * off, my + ny * off)]
        new.append(pts[-1])
        pts = new
    return pts


def draw_bolt(canvas, pts, color, intensity=1.0, width=4, glow_radius=20):
    if intensity <= 0.002:
        return
    mask = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(mask)
    d.line(pts, fill=255, width=width, joint="curve")
    core = np.asarray(mask, dtype=np.float32) / 255.0
    glow = np.asarray(mask.filter(ImageFilter.GaussianBlur(glow_radius)), dtype=np.float32) / 255.0
    glow2 = np.asarray(mask.filter(ImageFilter.GaussianBlur(glow_radius * 2.8)), dtype=np.float32) / 255.0
    c = color if isinstance(color, np.ndarray) else np.array(color, np.float32)
    canvas += (glow[..., None] * 1.6 + glow2[..., None] * 0.9) * c * intensity
    canvas += core[..., None] * (WHITE * 0.65 + c * 0.35) * intensity * 1.15


# ============================================================
# 粒子
# ============================================================
def explosion_particles(seed=3, n=260):
    rng = np.random.default_rng(seed)
    ps = []
    for i in range(n):
        ang = rng.uniform(0, 2 * math.pi)
        sp = rng.uniform(160, 1150) * (0.5 + 0.5 * rng.random())
        col = [CYAN, GOLD, VIOLET, WHITE][rng.choice(4, p=[0.42, 0.24, 0.22, 0.12])]
        ps.append((ang, sp, rng.uniform(1.2, 5.0), rng.uniform(0.9, 2.6), col, rng.uniform(0, 0.12)))
    return ps


EXPLOSION_PARTICLES = explosion_particles()


def shards(seed=9, n=36):
    rng = np.random.default_rng(seed)
    out = []
    for i in range(n):
        ang = rng.uniform(0, 2 * math.pi)
        sp = rng.uniform(240, 900)
        size = rng.uniform(14, 70)
        out.append((ang, sp, size, rng.uniform(0, 6.28), rng.uniform(-3.5, 3.5), rng.uniform(0.55, 1.0)))
    return out


SHARDS = shards()


# ============================================================
# 场景 1：冰封的沉默（0–4s）
# ============================================================
S1_SUB = text_sprite("在提瓦特最北的雪国，声音被冻成了冰。", FONT_SERIF, 58,
                     color=(0.92, 0.96, 1.0), glow=(0.3, 0.55, 0.9), glow_radius=18, glow_gain=0.35, spacing=2)
S1_TAG = text_sprite("惊蛰 · THUNDER IN THE NIGHT", FONT_SANS, 24,
                     color=(0.75, 0.86, 1.0), glow=None, spacing=3)


def scene1(canvas, t):
    canvas[:] = SKY_NIGHT
    add_aurora(canvas, t, 0.72)
    add_stars(canvas, t, 0.9)
    composite_rgba(canvas, SILHOUETTE, 1.0)
    draw_windmill(canvas, t)
    add_snow(canvas, t, 0.9)
    push = 1.0 + 0.09 * smooth(t / 4.0)
    draw_crystal(canvas, 960, 655 + 8 * math.sin(t * 0.8), push, t, glow=0.9)
    a = smooth(ramp(t, 0.9, 1.6)) * (1 - smooth(ramp(t, 3.35, 3.85)))
    S1_SUB.draw(canvas, 960, 985 + 14 * (1 - ease_out(ramp(t, 0.9, 1.6))), opacity=a, scale=1.0)
    S1_TAG.draw(canvas, 110, 92, opacity=0.55, align="left")


# ============================================================
# 场景 2：春雷惊蛰（4–7s）
# ============================================================
S2_TITLE = text_sprite("惊蛰", FONT_DISPLAY, 340, gradient=((1.0, 1.0, 1.0), (0.62, 0.90, 1.0)),
                       glow=(0.55, 0.85, 1.0), glow_radius=26, glow_gain=1.0,
                       glow2=(0.62, 0.48, 1.0), glow2_radius=70, glow2_gain=0.7, spacing=30)
S2_SLOGAN = text_sprite("惊蛰初醒，默然有声", FONT_SERIF, 76, gradient=((1.0, 0.95, 0.82), (1.0, 0.74, 0.44)),
                        glow=(1.0, 0.62, 0.28), glow_radius=20, glow_gain=0.55, spacing=14)
S2_EN = text_sprite("T H U N D E R   I N   T H E   N I G H T", FONT_SANS, 26,
                    color=(0.82, 0.92, 1.0), glow=(0.4, 0.6, 1.0), glow_radius=12, glow_gain=0.35)

BOLT_MAIN = bolt_points(1290, -30, 960, 610, seed=42, displace=0.17, depth=6)
BOLT_BR1 = bolt_points(1140, 240, 1280, 420, seed=7, displace=0.2, depth=4)
BOLT_BR2 = bolt_points(1050, 330, 820, 470, seed=13, displace=0.22, depth=4)
BOLT_BR3 = bolt_points(1180, 180, 1460, 330, seed=19, displace=0.2, depth=4)


def scene2(canvas, t):
    p = t - 4.0
    canvas[:] = SKY_NIGHT
    add_aurora(canvas, t, 0.55)
    add_stars(canvas, t, 0.7)
    composite_rgba(canvas, SILHOUETTE, 1.0)
    draw_windmill(canvas, t)
    add_snow(canvas, t, 0.85)

    # 闪电强度（多次闪烁）
    fl = 0.0
    for ts, w, a in ((4.12, 0.05, 1.0), (4.24, 0.04, 0.55), (4.55, 0.05, 0.5), (5.08, 0.06, 0.34), (6.2, 0.06, 0.16)):
        if t >= ts:
            fl += a * math.exp(-(t - ts) / (w * 2.4))
    fl = min(1.2, fl)
    if fl > 0.01:
        add_glow_big(canvas, 1060, 260, 900, (0.55, 0.55, 1.0), 0.5 * fl)
        draw_bolt(canvas, BOLT_MAIN, VIOLET * 0.85 + WHITE * 0.15, fl, width=5, glow_radius=22)
        draw_bolt(canvas, BOLT_BR1, CYAN * 0.6 + VIOLET * 0.4, fl * 0.8, width=3, glow_radius=14)
        draw_bolt(canvas, BOLT_BR2, VIOLET, fl * 0.7, width=3, glow_radius=14)
        draw_bolt(canvas, BOLT_BR3, VIOLET, fl * 0.6, width=2, glow_radius=12)
        canvas += fl * np.array([0.16, 0.17, 0.30], np.float32)

    # 冰晶：4.32s 前存在，之后碎裂
    dt = t - 4.32
    if dt < 0:
        draw_crystal(canvas, 960, 640, 1.0, t, glow=1.0 + 1.2 * fl)
    else:
        # 冲击环
        rr = 140 + 1050 * dt
        fade = math.exp(-dt * 2.1)
        if fade > 0.02:
            ring = Image.new("L", (W, H), 0)
            ImageDraw.Draw(ring).ellipse([960 - rr, 640 - rr * 0.72, 960 + rr, 640 + rr * 0.72],
                                         outline=255, width=max(2, int(16 * fade)))
            rm = np.asarray(ring.filter(ImageFilter.GaussianBlur(12)), dtype=np.float32) / 255.0
            canvas += rm[..., None] * (CYAN * 0.5 + WHITE * 0.5) * fade * 0.8
        # 碎片
        overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(overlay)
        for ang, sp, size, rot0, vr, br in SHARDS:
            x = 960 + math.cos(ang) * sp * dt
            y = 640 + math.sin(ang) * sp * dt * 0.8 + 430 * dt * dt
            rot = rot0 + vr * dt * 2.4
            aalpha = int(255 * max(0.0, 1 - dt / 1.7) * 0.9)
            if aalpha <= 4:
                continue
            pts = []
            for k in range(3):
                aa = rot + k * 2.094
                rad = size * (1.0 if k == 0 else 0.62)
                pts.append((x + math.cos(aa) * rad, y + math.sin(aa) * rad))
            od.polygon(pts, fill=(190, 235, 255, int(aalpha * 0.55)), outline=(240, 250, 255, aalpha))
        composite_rgba(canvas, np.asarray(overlay, dtype=np.float32) / 255.0, 1.0)
        # 光粒
        for ang, sp, rad, life, col, delay in EXPLOSION_PARTICLES:
            d2 = dt - delay
            if d2 <= 0 or d2 > life:
                continue
            x = 960 + math.cos(ang) * sp * d2
            y = 640 + math.sin(ang) * sp * d2 * 0.85 + 260 * d2 * d2
            a = (1 - d2 / life) ** 1.2
            add_dot(canvas, x, y, rad, col, a * 0.95, mode="add")
            if rad > 3.2:
                add_dot(canvas, x, y, rad * 3.0, col, a * 0.25, mode="add")
        # 爆发闪光
        add_glow_big(canvas, 960, 640, 560, CYAN * 0.5 + WHITE * 0.5, 0.85 * math.exp(-dt * 3.2))

    # 标题
    ta = smooth(ramp(t, 4.62, 4.95))
    if ta > 0.01:
        sc = 1.16 - 0.16 * ease_out(ramp(t, 4.62, 5.12))
        jit = 3.0 * fl * math.sin(t * 90)
        S2_TITLE.draw(canvas, 960 + jit, 438, opacity=ta, scale=sc)
        canvas += fl * 0.08 * np.array([0.45, 0.55, 1.0], np.float32)
    sa = smooth(ramp(t, 5.28, 5.72))
    if sa > 0.01:
        S2_SLOGAN.draw(canvas, 960, 682, opacity=sa)
    ea = smooth(ramp(t, 5.72, 6.1))
    if ea > 0.01:
        S2_EN.draw(canvas, 960, 798, opacity=ea)


# ============================================================
# 场景 3：冰之女皇 · 以手为语（7–12.5s）
# ============================================================
AVATAR_DIR = os.path.join(ROOT, "素材", "女皇")
AVATAR_FRAMES = []
AVATAR_FPS = 10.0
if os.path.isdir(AVATAR_DIR):
    AVATAR_FRAMES = sorted(glob.glob(os.path.join(AVATAR_DIR, "*.png")))
    meta = os.path.join(AVATAR_DIR, "meta.json")
    if os.path.exists(meta):
        AVATAR_FPS = json.load(open(meta, encoding="utf-8")).get("fps", 10.0)
_avatar_cache = {}


def get_avatar(idx, target_h):
    key = (idx % max(1, len(AVATAR_FRAMES)), target_h)
    if key not in _avatar_cache:
        im = Image.open(AVATAR_FRAMES[key[0]]).convert("RGB")
        w = int(im.width * target_h / im.height)
        im = im.resize((w, target_h), Image.LANCZOS)
        arr = np.asarray(im, dtype=np.float32) / 255.0
        _avatar_cache[key] = arr
    return _avatar_cache[key]


def draw_avatar(canvas, t, t_start, cx, cy, target_h, opacity=1.0, edge_fade=0.22, mode="screen", zoom=1.0, idx_offset=0):
    if not AVATAR_FRAMES:
        return False
    idx = int((t - t_start) * AVATAR_FPS) + idx_offset
    img = get_avatar(max(0, idx), target_h)
    h, w = img.shape[:2]
    if zoom > 1.001:
        ch, cw = int(h / zoom), int(w / zoom)
        ox, oy = (w - cw) // 2, int((h - ch) * 0.45)
        img = img[oy:oy + ch, ox:ox + cw]
        h, w = img.shape[:2]
    x0 = int(cx - w / 2)
    y0 = int(cy - h / 2)
    sx0, sy0 = max(0, -x0), max(0, -y0)
    sx1, sy1 = min(w, W - x0), min(h, H - y0)
    if sx1 <= sx0 or sy1 <= sy0:
        return True
    sub = img[sy0:sy1, sx0:sx1]
    hh, ww = sub.shape[:2]
    xs = (np.arange(sx0, sx1, dtype=np.float32) / w)[None, :]
    ys = (np.arange(sy0, sy1, dtype=np.float32) / h)[:, None]
    ax = np.clip(np.minimum(xs, 1 - xs) / edge_fade, 0, 1)
    ay_top = np.clip(ys / (edge_fade * 0.8), 0, 1)
    ay_bot = np.clip((1 - ys) / (edge_fade * 0.7), 0, 1)
    alpha = (ax * ax * (3 - 2 * ax)) * (ay_top * ay_top * (3 - 2 * ay_top)) * (ay_bot * ay_bot * (3 - 2 * ay_bot))
    alpha = (alpha * opacity)[..., None]
    region = canvas[y0 + sy0:y0 + sy1, x0 + sx0:x0 + sx1]
    if mode == "screen":
        region[:] = 1 - (1 - region) * (1 - sub * alpha)
    else:
        region *= (1 - alpha)
        region += sub * alpha
    return True


S3_LABEL = text_sprite("冰 之 女 皇   ·   三 维 手 语 数 字 人", FONT_SANS, 27, color=CYAN, glow=CYAN, glow_radius=10, glow_gain=0.3)
S3_L1 = text_sprite("不必出声，", FONT_SERIF, 88, color=(0.95, 0.97, 1.0), glow=(0.35, 0.5, 0.9), glow_radius=18, glow_gain=0.35)
S3_L2 = text_sprite("也能被听见。", FONT_SERIF, 88, color=(0.95, 0.97, 1.0), glow=(0.35, 0.5, 0.9), glow_radius=18, glow_gain=0.35)
S3_BIG = text_sprite("让声音看得见", FONT_DISPLAY, 128, gradient=((1.0, 0.96, 0.84), (1.0, 0.72, 0.40)),
                     glow=(1.0, 0.6, 0.25), glow_radius=24, glow_gain=0.6, glow2=(0.4, 0.85, 1.0), glow2_radius=60, glow2_gain=0.25, spacing=6)
S3_CHIPS = [("实时字幕", 10.35), ("三维手语", 10.7), ("本地离线", 11.05)]
S3_CHIP_SPR = {txt: text_sprite(txt, FONT_SANS, 30, color=(0.9, 0.96, 1.0)) for txt, _ in S3_CHIPS}
S3_FLOAT = [
    ("你好", 8.5, 1660, 400),
    ("谢谢", 9.55, 1700, 510),
    ("我听见了", 10.65, 1670, 330),
]
S3_FLOAT_SPR = {w: text_sprite(w, FONT_SERIF, 54, color=(1.0, 0.92, 0.75), glow=GOLD, glow_radius=16, glow_gain=0.65) for w, *_ in S3_FLOAT}


def scene3(canvas, t):
    canvas[:] = SKY_NIGHT
    canvas *= 0.92
    add_aurora(canvas, t, 0.62)
    add_stars(canvas, t, 0.75)
    add_snow(canvas, t, 0.55)
    # 背景光环
    ring = Image.new("L", (W, H), 0)
    rd = ImageDraw.Draw(ring)
    cx, cy = 1280, 520
    for r, wd, a in ((430, 2, 90), (470, 1, 60), (330, 1, 45)):
        rd.ellipse([cx - r, cy - r, cx + r, cy + r], outline=a, width=wd)
    for k in range(12):
        aa = t * 0.15 + k * math.pi / 6
        rd.line([(cx + math.cos(aa) * 455, cy + math.sin(aa) * 455), (cx + math.cos(aa) * 485, cy + math.sin(aa) * 485)], fill=120, width=2)
    rm = np.asarray(ring.filter(ImageFilter.GaussianBlur(2)), dtype=np.float32) / 255.0
    canvas += rm[..., None] * (CYAN * 0.55 + VIOLET * 0.45) * 0.55
    add_glow_big(canvas, cx, cy - 40, 520, CYAN * 0.5 + VIOLET * 0.5, 0.22)

    # 人物
    if AVATAR_FRAMES:
        draw_avatar(canvas, t, 7.0, cx, cy + 30, 1010, opacity=smooth(ramp(t, 7.0, 7.5)), mode="screen", zoom=1.12, edge_fade=0.2)
    else:
        # 无截图时的抽象替换
        add_glow_big(canvas, cx, cy, 330, CYAN, 0.32)
        add_glow_big(canvas, cx, cy - 20, 160, VIOLET, 0.28)

    # 漂浮的手语词
    for word, t0, x, y in S3_FLOAT:
        prog = (t - t0) / 2.3
        if 0 < prog < 1:
            a = smooth(prog / 0.16) * (1 - smooth((prog - 0.72) / 0.28))
            yy = y - 70 * ease_out(prog)
            add_glow_big(canvas, x, yy, 110, GOLD, 0.16 * a)
            S3_FLOAT_SPR[word].draw(canvas, x, yy, opacity=a * 0.95)

    # 左侧文字
    S3_LABEL.draw(canvas, 150, 382, opacity=smooth(ramp(t, 7.3, 7.8)) * 0.9, align="left")
    a1 = smooth(ramp(t, 7.55, 8.05))
    a2 = smooth(ramp(t, 7.95, 8.45))
    S3_L1.draw(canvas, 140, 490 + 18 * (1 - ease_out(a1)), opacity=a1, align="left")
    S3_L2.draw(canvas, 140, 600 + 18 * (1 - ease_out(a2)), opacity=a2, align="left")
    ab = smooth(ramp(t, 9.25, 9.85))
    S3_BIG.draw(canvas, 128, 748, opacity=ab, align="left")
    # chips
    for i, (txt, tc) in enumerate(S3_CHIPS):
        ac = smooth(ramp(t, tc, tc + 0.4))
        if ac <= 0.01:
            continue
        bx = 140 + i * 190
        by = 880
        w_chip = 164
        mask = Image.new("L", (W, H), 0)
        md = ImageDraw.Draw(mask)
        md.rounded_rectangle([bx, by - 30, bx + w_chip, by + 30], radius=30, outline=255, width=2, fill=28)
        mm = np.asarray(mask, dtype=np.float32) / 255.0 * ac
        canvas *= (1 - mm[..., None] * 0.75)
        canvas += mm[..., None] * (CYAN * 0.35 + WHITE * 0.35)
        S3_CHIP_SPR[txt].draw(canvas, bx + w_chip // 2, by, opacity=ac, scale=0.95)


# ============================================================
# 场景 4：光之手语点亮夜空（12.5–17s）
# ============================================================
S4_TITLE = text_sprite("手语，是看得见的声音", FONT_DISPLAY, 138, gradient=((1.0, 1.0, 1.0), (0.68, 0.92, 1.0)),
                       glow=(0.4, 0.8, 1.0), glow_radius=24, glow_gain=0.75, glow2=(0.62, 0.45, 1.0), glow2_radius=60, glow2_gain=0.45, spacing=8)
S4_SUB = text_sprite("每一个手势，都是一句被看见的话。", FONT_SERIF, 48, color=(1.0, 0.93, 0.8),
                     glow=GOLD, glow_radius=14, glow_gain=0.35, spacing=3)
S4_WORDS = [
    ("你好", 13.0, 0.22, 0.44),
    ("谢谢", 13.7, 0.50, 0.42),
    ("我听见了", 14.4, 0.78, 0.46),
    ("让声音看得见", 15.5, 0.46, 0.42),
]
S4_WORDS_SPR = {w: text_sprite(w, FONT_SERIF, 92, gradient=((1.0, 0.98, 0.9), (1.0, 0.74, 0.42)), glow=GOLD, glow_radius=22, glow_gain=0.7) for w, *_ in S4_WORDS}


def scene4(canvas, t):
    d = smooth(ramp(t, 14.5, 16.9))
    canvas[:] = SKY_NIGHT * (1 - d) + SKY_DAWN * d
    add_aurora(canvas, t, 0.55 * (1 - d * 0.75))
    add_stars(canvas, t, 0.8 * (1 - d))
    # 晨光
    if d > 0.01:
        add_glow_big(canvas, 960, 1160, 900, GOLD, 0.55 * d)
        add_glow_big(canvas, 960, 1050, 420, PALEGOLD, 0.5 * d * d)
    add_snow(canvas, t, 0.35, wind=0.02, warm=0.5 * d + 0.3)

    # 光带（丝带）
    xs = np.linspace(-60, W + 60, 160)
    phase = (t - 12.5) * 0.55
    ys = 600 + 120 * np.sin(0.0052 * xs + phase * 1.3) + 70 * np.sin(0.011 * xs - phase * 0.9 + 1.0)
    ys -= 110 * d  # 晨起时抬向天空
    pts = list(zip(xs.tolist(), ys.tolist()))
    mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask)
    for wd, a in ((26, 60), (14, 120), (7, 200), (3, 255)):
        md.line(pts, fill=a, width=wd, joint="curve")
    m = np.asarray(mask, dtype=np.float32) / 255.0
    mg = np.asarray(mask.filter(ImageFilter.GaussianBlur(14)), dtype=np.float32) / 255.0
    xgrad = np.clip((xs / W), 0, 1)
    y_idx = np.arange(H)[:, None]
    # 颜色：左青 → 右金
    col_left = CYAN * 0.5 + VIOLET * 0.5
    col = col_left[None, None, :] * (1 - d * 0.7) + GOLD[None, None, :] * (d * 0.7)
    canvas += (m[..., None] * 0.6 + mg[..., None] * 1.1) * col * (0.9 - 0.25 * d)

    # 沿光带流动的光点
    for k in range(46):
        u = (k / 46 + (t - 12.5) * 0.06) % 1.0
        px = u * W
        py = 600 + 120 * math.sin(0.0052 * px + phase * 1.3) + 70 * math.sin(0.011 * px - phase * 0.9 + 1.0) - 110 * d
        c = CYAN if u < 0.5 else GOLD
        add_dot(canvas, px, py + math.sin(t * 3 + k) * 8, 3.2, c, 0.85, mode="add")
        add_dot(canvas, px, py + math.sin(t * 3 + k) * 8, 10, c, 0.18, mode="add")

    # 浮空词
    for word, t0, fx, fy in S4_WORDS:
        prog = (t - t0) / 1.85
        if 0 < prog < 1:
            a = smooth(prog / 0.18) * (1 - smooth((prog - 0.68) / 0.32))
            x = fx * W + 24 * math.sin(t * 1.3 + fx * 9)
            y = fy * H - 90 * ease_out(prog)
            add_glow_big(canvas, x, y, 230, GOLD, 0.16 * a)
            S4_WORDS_SPR[word].draw(canvas, x, y, opacity=a * 0.96, scale=0.82 + 0.08 * ease_out(prog))

    # 标题
    ta = smooth(ramp(t, 12.65, 13.15)) * (1 - smooth(ramp(t, 15.7, 16.25)))
    S4_TITLE.draw(canvas, 960, 158, opacity=ta)
    sa = smooth(ramp(t, 13.55, 14.05)) * (1 - smooth(ramp(t, 15.7, 16.25)))
    S4_SUB.draw(canvas, 960, 264, opacity=sa)


# ============================================================
# 场景 5：回到现实（17–24s）
# ============================================================
SITE_SHOT = os.path.join(ROOT, "素材", "演示页截图.png")
S5_TOP = text_sprite("但在现实里，沉默不是传说", FONT_SERIF, 44, color=(0.33, 0.22, 0.14), glow=None, spacing=4)
S5_N1 = text_sprite("2000万+", FONT_DISPLAY, 150, gradient=((0.95, 0.50, 0.18), (0.85, 0.32, 0.10)), glow=(1.0, 0.7, 0.4), glow_radius=14, glow_gain=0.25)
S5_N1L = text_sprite("听障人士", FONT_SERIF, 52, color=(0.28, 0.20, 0.14), spacing=6)
S5_N2 = text_sprite("1万余", FONT_DISPLAY, 140, gradient=((0.24, 0.44, 0.62), (0.12, 0.28, 0.44)), glow=(0.5, 0.7, 0.9), glow_radius=14, glow_gain=0.25)
S5_N2L = text_sprite("专业手语翻译", FONT_SERIF, 52, color=(0.28, 0.20, 0.14), spacing=6)
S5_LINE = text_sprite("大多数人能读字，却很少遇到会手语的人。", FONT_SERIF, 54, color=(0.26, 0.19, 0.13), glow=None, spacing=2)
S5_B_TITLE = text_sprite("三件事，同时发生", FONT_DISPLAY, 92, gradient=((0.18, 0.14, 0.10), (0.35, 0.24, 0.16)), glow=None)
S5_FEATS = [
    ("01", "字幕先行", "无论有没有手语，文字永远在。", 20.55),
    ("02", "三维手语", "动作、词、句子三层合成，本地运行。", 20.85),
    ("03", "缺词标注", "没有对应手语时，明确显示「暂无手语」。", 21.15),
]
S5_FEAT_SPR = [(text_sprite(n, FONT_DISPLAY, 54, color=(0.86, 0.42, 0.16)),
                text_sprite(h, FONT_SANS_BD, 46, color=(0.20, 0.15, 0.11)),
                text_sprite(p, FONT_SANS, 30, color=(0.38, 0.30, 0.24))) for n, h, p, _ in S5_FEATS]
S5_STATS = text_sprite("1419 个手语词条  ·  1002 段三维动作  ·  40 句日常会话  ·  100% 本地离线运行", FONT_SANS, 28, color=(0.36, 0.28, 0.22))


def warm_bg(t):
    c = SKY_WARM.copy()
    # 太阳光晕
    add_glow_big(c, 1620, 120, 760, PALEGOLD, 0.5)
    add_glow_big(c, 1620, 120, 300, (1.0, 1.0, 0.95), 0.6)
    return c


def draw_rays(canvas, t, alpha=1.0):
    if alpha <= 0.01:
        return
    w, h = 192, 108
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    xx = np.linspace(0, 1, w, dtype=np.float32)[None, :]
    ang = np.arctan2(yy - 0.08, xx - 0.86)
    rays = 0.5 + 0.5 * np.sin(ang * 22 + t * 0.25)
    a = (rays ** 4) * np.exp(-((xx - 0.86) ** 2 + (yy - 0.08) ** 2) * 2.2)
    a = cv2.resize(a.astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    canvas += a[..., None] * (1.0, 0.95, 0.8) * 0.35 * alpha


def rounded_card(canvas, x0, y0, x1, y1, radius, fill_rgb, alpha=1.0, shadow=0.0):
    if shadow > 0:
        sh = Image.new("L", (W, H), 0)
        ImageDraw.Draw(sh).rounded_rectangle([x0 - 14, y0 + 16, x1 + 14, y1 + 34], radius=radius + 10, fill=255)
        sm = np.asarray(sh.filter(ImageFilter.GaussianBlur(26)), dtype=np.float32) / 255.0 * shadow
        canvas *= (1 - sm[..., None] * 0.55)
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle([x0, y0, x1, y1], radius=radius, fill=255)
    m = np.asarray(mask, dtype=np.float32) / 255.0 * alpha
    c = np.array(fill_rgb, np.float32)
    canvas *= (1 - m[..., None])
    canvas += m[..., None] * c


def draw_ui_mock(canvas, x0, y0, w, h, t):
    """无真实截图时的界面示意：深蓝底 + 字幕条 + 抽象三维人物剪影 + 进度条"""
    rounded_card(canvas, x0, y0, x0 + w, y0 + h, 22, (0.05, 0.09, 0.17), 1.0, shadow=0.7)
    # 舞台区
    sx0, sy0, sw, sh = x0 + 26, y0 + 26, w * 0.62, h - 96
    rounded_card(canvas, sx0, sy0, sx0 + sw, sy0 + sh, 14, (0.09, 0.15, 0.28), 1.0)
    add_glow_big(canvas, sx0 + sw * 0.5, sy0 + sh * 0.42, sw * 0.32, CYAN, 0.3)
    # 人物抽象剪影
    cx, cy = sx0 + sw * 0.5, sy0 + sh * 0.5
    body = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(body)
    bd.ellipse([cx - 42, cy - 190, cx + 42, cy - 106], fill=(190, 220, 245, 230))
    bd.polygon([(cx - 90, cy - 96), (cx + 90, cy - 96), (cx + 126, cy + 190), (cx - 126, cy + 190)], fill=(170, 205, 240, 225))
    bd.polygon([(cx - 90, cy - 96), (cx + 90, cy - 96), (cx + 50, cy - 40), (cx - 50, cy - 40)], fill=(205, 230, 250, 235))
    # 手部动作
    sw_ = math.sin(t * 2.4)
    bd.line([(cx - 60, cy - 50), (cx - 120, cy - 20 + 26 * sw_)], fill=(190, 220, 245, 230), width=26)
    bd.line([(cx + 60, cy - 50), (cx + 118, cy - 70 - 22 * sw_)], fill=(190, 220, 245, 230), width=26)
    composite_rgba(canvas, np.asarray(body, dtype=np.float32) / 255.0, 1.0)
    # 右侧字幕条
    lx = x0 + w * 0.67
    for i, (bw, col) in enumerate([(w * 0.26, (0.35, 0.65, 0.80)), (w * 0.20, (0.30, 0.45, 0.62)), (w * 0.24, (0.85, 0.60, 0.35)), (w * 0.16, (0.28, 0.40, 0.55))]):
        yy = sy0 + 50 + i * 56
        rounded_card(canvas, lx, yy, lx + bw, yy + 20, 10, col, 0.85)
    # 底部进度条
    rounded_card(canvas, x0 + 30, y0 + h - 44, x0 + w - 30, y0 + h - 34, 5, (0.16, 0.22, 0.34), 1.0)
    rounded_card(canvas, x0 + 30, y0 + h - 44, x0 + 30 + (w - 60) * (0.35 + 0.3 * (0.5 + 0.5 * math.sin(t * 0.9))), y0 + h - 34, 5, (0.4, 0.85, 0.85), 1.0)


def scene5(canvas, t):
    canvas[:] = warm_bg(t)
    draw_rays(canvas, t, 1.0)
    # 柔光斑
    rng = np.random.default_rng(31)
    for _ in range(18):
        bx, by = rng.uniform(0, W), rng.uniform(0, H)
        rr = rng.uniform(40, 150)
        px = bx + 20 * math.sin(t * 0.3 + bx)
        py = by + 18 * math.cos(t * 0.25 + by)
        add_dot(canvas, px, py, rr * 0.5, PALEGOLD, 0.16, mode="add")

    # ---- 子镜头 A：17.0–20.45 ----
    if t < 20.45:
        a0 = smooth(ramp(t, 17.05, 17.5))
        S5_TOP.draw(canvas, 960, 150, opacity=smooth(ramp(t, 17.0, 17.4)))
        # 左卡：2000万+
        aA = a0 * (1 - smooth(ramp(t, 20.1, 20.4)))
        offA = 40 * (1 - ease_out(ramp(t, 17.05, 17.65)))
        rounded_card(canvas, 150 - offA, 300, 860 - offA, 800, 34, (1.0, 0.98, 0.94), aA * 0.9, shadow=0.35)
        S5_N1.draw(canvas, 485 - offA, 490, opacity=aA, scale=0.92 + 0.08 * ease_out(ramp(t, 17.05, 17.7)))
        S5_N1L.draw(canvas, 505 - offA, 660, opacity=aA)
        # 右卡：1万余
        aB = smooth(ramp(t, 17.5, 17.95)) * (1 - smooth(ramp(t, 20.1, 20.4)))
        offB = 40 * (1 - ease_out(ramp(t, 17.5, 18.1)))
        rounded_card(canvas, 1060 + offB, 300, 1770 + offB, 800, 34, (0.93, 0.96, 1.0), aB * 0.92, shadow=0.35)
        S5_N2.draw(canvas, 1425 + offB, 490, opacity=aB)
        S5_N2L.draw(canvas, 1415 + offB, 660, opacity=aB)
        # 中间 VS / 连接
        av = smooth(ramp(t, 18.0, 18.4)) * (1 - smooth(ramp(t, 20.1, 20.4)))
        add_glow_big(canvas, 960, 550, 120, GOLD, 0.35 * av)
        vs = text_sprite("VS", FONT_DISPLAY, 78, color=(0.9, 0.45, 0.18)) if av > 0.01 else None
        if vs is not None:
            vs.draw(canvas, 960, 545, opacity=av, scale=0.8 + 0.2 * ease_out(ramp(t, 18.0, 18.4)))
        ac = smooth(ramp(t, 18.5, 19.0)) * (1 - smooth(ramp(t, 20.1, 20.4)))
        S5_LINE.draw(canvas, 960, 915 + 12 * (1 - ease_out(ramp(t, 18.5, 19.0))), opacity=ac)

    # ---- 子镜头 B：20.45–24.0 ----
    if t >= 20.4:
        b0 = smooth(ramp(t, 20.4, 20.85))
        # 左侧设备卡片
        slide = 70 * (1 - ease_out(ramp(t, 20.4, 21.0)))
        x0, y0, cw, ch = 120 - slide, 330, 860, 484
        rounded_card(canvas, x0 - 16, y0 - 16, x0 + cw + 16, y0 + ch + 16, 30, (0.13, 0.11, 0.09), b0, shadow=0.55)
        if os.path.exists(SITE_SHOT):
            try:
                shot = Image.open(SITE_SHOT).convert("RGB")
                sw_, sh_ = cw, ch
                shot = shot.resize((sw_, sh_), Image.LANCZOS)
                arr = np.asarray(shot, dtype=np.float32) / 255.0
                # 圆角蒙版
                mask = Image.new("L", (sw_, sh_), 0)
                ImageDraw.Draw(mask).rounded_rectangle([0, 0, sw_ - 1, sh_ - 1], radius=18, fill=255)
                mm = (np.asarray(mask, dtype=np.float32) / 255.0 * b0)[..., None]
                px0, py0 = int(x0), int(y0)
                region = canvas[py0:py0 + sh_, px0:px0 + sw_]
                region *= (1 - mm)
                region += arr * mm
            except Exception:
                draw_ui_mock(canvas, x0, y0, cw, ch, t)
        else:
            draw_ui_mock(canvas, x0, y0, cw, ch, t)
        # 右侧标题与要点
        S5_B_TITLE.draw(canvas, 1070, 390, opacity=b0, align="left")
        for i, (features, spr) in enumerate(zip(S5_FEATS, S5_FEAT_SPR)):
            num, head, desc, tc = features
            a = smooth(ramp(t, tc, tc + 0.4))
            if a <= 0.01:
                continue
            yy = 500 + i * 118 + 14 * (1 - ease_out(ramp(t, tc, tc + 0.4)))
            spr[0].draw(canvas, 1070, yy, opacity=a, scale=0.8, align="left")
            spr[1].draw(canvas, 1150, yy - 4, opacity=a, align="left")
            spr[2].draw(canvas, 1150, yy + 44, opacity=a * 0.9, align="left")
        S5_STATS.draw(canvas, 960, 1000, opacity=smooth(ramp(t, 21.6, 22.1)) * 0.9)


# ============================================================
# 场景 6：落版（24–30s）
# ============================================================
S6_TITLE = text_sprite("惊蛰", FONT_DISPLAY, 250, gradient=((1.0, 1.0, 1.0), (0.62, 0.90, 1.0)),
                       glow=(0.55, 0.85, 1.0), glow_radius=22, glow_gain=0.95,
                       glow2=(0.62, 0.48, 1.0), glow2_radius=64, glow2_gain=0.6, spacing=24)
S6_SLOGAN = text_sprite("惊蛰初醒，默然有声", FONT_SERIF, 78, gradient=((1.0, 0.95, 0.82), (1.0, 0.74, 0.44)),
                        glow=(1.0, 0.62, 0.28), glow_radius=18, glow_gain=0.5, spacing=14)
S6_EN = text_sprite("T H U N D E R   I N   T H E   N I G H T   ·   让 声 音 看 得 见", FONT_SANS, 26,
                    color=(0.82, 0.92, 1.0), glow=(0.4, 0.6, 1.0), glow_radius=10, glow_gain=0.3)
S6_TEAM = text_sprite("东南大学  ·  惊蛰团队", FONT_SERIF, 36, color=(0.90, 0.94, 1.0), glow=None, spacing=4)
S6_STATS = text_sprite("1419 个手语词条   ·   1002 段三维手语动作   ·   40 句日常会话   ·   100% 本地离线运行", FONT_SANS, 26, color=(0.75, 0.84, 0.96))
S6_ICON_BARS = [(0.62, 0.55), (0.44, 0.35), (0.78, 0.82), (0.42, 0.35), (0.58, 0.55)]


def draw_emblem(canvas, t, cx, cy, s, opacity=1.0):
    if opacity <= 0.01:
        return
    sc = s * (0.86 + 0.14 * ease_out(ramp(t, 24.0, 24.8)))
    add_glow_big(canvas, cx, cy, 230 * s, CYAN * 0.5 + VIOLET * 0.5, 0.32 * opacity)
    add_glow_big(canvas, cx, cy, 120 * s, CYAN, 0.26 * opacity)
    # 扩散波纹环
    for k in range(3):
        ph = ((t - 24.0) * 0.45 + k / 3) % 1.0
        if t < 24.0:
            break
        rr = (60 + 150 * ph) * s
        a = (1 - ph) ** 1.6 * 0.55 * opacity
        ring = Image.new("L", (W, H), 0)
        ImageDraw.Draw(ring).ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=int(255 * a), width=3)
        rm = np.asarray(ring.filter(ImageFilter.GaussianBlur(3)), dtype=np.float32) / 255.0
        canvas += rm[..., None] * (CYAN * 0.6 + GOLD * 0.4)
    # 图标五根竖条（呼应惊蛰图标）
    bars = Image.new("L", (W, H), 0)
    bd = ImageDraw.Draw(bars)
    total_w = 5 * 26 + 4 * 18
    bx = cx - total_w / 2
    for i, (hgt, _) in enumerate(S6_ICON_BARS):
        pulse = 1.0 + 0.08 * math.sin(t * 2.6 + i * 0.9)
        bh = 132 * hgt * pulse * s
        bw = 26 * s
        bd.rounded_rectangle([bx, cy - bh / 2, bx + bw, cy + bh / 2], radius=int(13 * s), fill=255)
        bx += (26 + 18) * s
    bm = np.asarray(bars, dtype=np.float32) / 255.0 * opacity
    bg = np.asarray(bars.filter(ImageFilter.GaussianBlur(16)), dtype=np.float32) / 255.0 * opacity
    canvas += bg[..., None] * (CYAN * 0.45 + WHITE * 0.55) * 0.6
    canvas *= (1 - bm[..., None])
    canvas += bm[..., None] * (WHITE * 0.9 + CYAN * 0.1)


def scene6(canvas, t):
    p = t - 24.0
    canvas[:] = SKY_NIGHT
    add_aurora(canvas, t, 0.7)
    add_stars(canvas, t, 0.95)
    add_snow(canvas, t, 0.38, upward=True, warm=0.5)
    # 底部光晕
    add_glow_big(canvas, 960, 1120, 820, VIOLET * 0.4 + CYAN * 0.6, 0.3)

    # 人物在左侧淡入（若有截图）
    if AVATAR_FRAMES:
        draw_avatar(canvas, t, 24.0, 250, 640, 980, opacity=0.34 * smooth(ramp(t, 24.6, 25.6)), edge_fade=0.3)

    a_in = smooth(ramp(t, 24.05, 24.6))
    draw_emblem(canvas, t, 960, 232, 1.0, opacity=a_in)
    S6_TITLE.draw(canvas, 960, 470, opacity=a_in, scale=0.9 + 0.1 * ease_out(ramp(t, 24.05, 24.75)))
    S6_SLOGAN.draw(canvas, 960, 668, opacity=smooth(ramp(t, 24.6, 25.15)), scale=1.0)
    S6_EN.draw(canvas, 960, 760, opacity=smooth(ramp(t, 25.0, 25.5)) * 0.9)
    # 分隔线
    al = smooth(ramp(t, 25.3, 25.9))
    if al > 0.01:
        lw = int(520 * al)
        ln = Image.new("L", (W, H), 0)
        ImageDraw.Draw(ln).line([(960 - lw, 822), (960 + lw, 822)], fill=140, width=2)
        lm = np.asarray(ln, dtype=np.float32) / 255.0
        canvas += lm[..., None] * (CYAN * 0.4 + GOLD * 0.4 + WHITE * 0.2)
    S6_TEAM.draw(canvas, 960, 890, opacity=smooth(ramp(t, 25.5, 26.05)))
    S6_STATS.draw(canvas, 960, 956, opacity=smooth(ramp(t, 25.9, 26.4)) * 0.85)
    # 尾雷
    fl = 0.0
    if t >= 27.2:
        fl = 0.38 * math.exp(-(t - 27.2) / 0.16)
    if fl > 0.01:
        add_glow_big(canvas, 1500, 200, 520, VIOLET, 0.5 * fl)
        draw_bolt(canvas, bolt_points(1640, 40, 1320, 420, seed=77, displace=0.16, depth=5), VIOLET, fl * 1.6, width=3, glow_radius=16)


# ============================================================
# 总合成
# ============================================================
_rng_grain = np.random.default_rng(99)
GRAIN = [(_rng_grain.standard_normal((H, W, 1)).astype(np.float32) * 0.018) for _ in range(6)]
VIGNETTE = None


def get_vignette():
    global VIGNETTE
    if VIGNETTE is None:
        yy = np.linspace(-1, 1, H, dtype=np.float32)[:, None]
        xx = np.linspace(-1, 1, W, dtype=np.float32)[None, :]
        VIGNETTE = (1 - 0.28 * np.clip((xx * xx + yy * yy) / 1.6, 0, 1) ** 1.5)[..., None].astype(np.float32)
    return VIGNETTE


def render_frame(t):
    canvas = np.zeros((H, W, 3), np.float32)
    if t < 4.0:
        scene1(canvas, t)
    elif t < 7.0:
        scene2(canvas, t)
    elif t < 12.5:
        scene3(canvas, t)
    elif t < 17.0:
        scene4(canvas, t)
    elif t < 24.0:
        scene5(canvas, t)
    else:
        scene6(canvas, t)

    # 全局收尾
    canvas *= get_vignette()
    # 片头淡入 / 片尾淡出
    fade = 1.0
    if t < 0.7:
        fade *= smooth(t / 0.7)
    if t > 29.15:
        fade *= 1 - smooth((t - 29.15) / 0.8)
    # 17.0 转场暖闪
    if 16.82 <= t < 17.25:
        fade_w = math.exp(-abs(t - 17.02) / 0.1)
        canvas = canvas * (1 - 0.35 * fade_w) + 0.35 * fade_w * np.array([1.0, 0.95, 0.86], np.float32)
    canvas *= fade
    # 轻微颗粒
    gi = int(t * 30) % len(GRAIN)
    canvas += GRAIN[gi] * fade
    canvas = np.clip(canvas, 0, 1)
    return (canvas * 255 + 0.5).astype(np.uint8)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "full"
    if mode == "preview":
        times = [float(x) for x in sys.argv[2:]] or [0.5, 2.0, 4.25, 4.5, 5.6, 6.6, 7.6, 9.8, 11.5, 13.5, 15.6, 16.7, 18.5, 20.0, 22.5, 25.5, 28.0, 29.2]
        outdir = os.path.join(ROOT, "预览", "帧")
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

    out_mp4 = os.path.join(ROOT, "惊蛰宣传片-本地版.mp4")
    wav = os.path.join(ROOT, "配乐.wav")
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", wav,
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
        out_mp4,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(N):
        t = f / FPS
        frame = render_frame(t)
        proc.stdin.write(frame.tobytes())
        if f % 30 == 0:
            print(f"frame {f}/{N} t={t:.1f}s", flush=True)
    proc.stdin.close()
    rc = proc.wait()
    print("done rc=", rc, out_mp4)


if __name__ == "__main__":
    main()
