"""《惊蛰》75 秒版 · 混音：玉扉绕尘歌 BGM + 春雷/转场音效"""
import wave
import numpy as np
from scipy import signal

SR = 48000
DUR = 75.3
N = int(SR * DUR)
rng = np.random.default_rng(20261222)

# ---------- 读取 BGM ----------
w = wave.open(r"C:\Users\seabot\Desktop\Thunder\宣传片\配乐-yufei.wav", "rb")
assert w.getframerate() == SR and w.getnchannels() == 2
raw = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").reshape(-1, 2).astype(np.float64) / 32768.0
w.close()
bgm = np.zeros((N, 2))
m = min(N, len(raw))
bgm[:m] = raw[:m]
# 结尾补齐淡出
tt = np.arange(N) / SR
g = np.ones(N)
fo0, fo1 = int(73.7 * SR), int(75.25 * SR)
g[fo0:fo1] = np.linspace(1, 0, fo1 - fo0) ** 1.4
g[fo1:] = 0
g[: int(0.15 * SR)] *= np.linspace(0, 1, int(0.15 * SR))
bgm *= (0.80 * g)[:, None]

mix = np.zeros((N, 2))


def add(sig, start, gain=1.0, pan=0.0):
    i0 = int(start * SR)
    if i0 >= N:
        return
    i1 = min(N, i0 + len(sig))
    s = sig[: i1 - i0] * gain
    gl = np.cos((pan + 1) * np.pi / 4)
    gr = np.sin((pan + 1) * np.pi / 4)
    mix[i0:i1, 0] += s * gl
    mix[i0:i1, 1] += s * gr


def tvec(dur):
    return np.arange(int(dur * SR)) / SR


def noise_burst(dur, decay, lo=20, hi=12000, brown=False):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = rng.standard_normal(n)
    if brown:
        x = np.cumsum(x) * 0.03
    sos = signal.butter(2, [lo, hi], btype="band", fs=SR, output="sos")
    x = signal.sosfilt(sos, x)
    return x * np.exp(-t * decay)


# ---------- 用户提供的雷声素材（打磨：去毛刺高频 + 补低频体感 + 混响尾巴） ----------
_w = wave.open("C:/Users/seabot/Desktop/Thunder/宣传片/雷声源.wav", "rb")
_sr = _w.getframerate()
THUNDER = np.frombuffer(_w.readframes(_w.getnframes()), dtype="<i2").reshape(-1, 2).astype(np.float64) / 32768.0
_w.close()
THUNDER = THUNDER / (np.max(np.abs(THUNDER)) + 1e-9)
# 淡入，去掉开头可能的咔哒
_fi = int(0.02 * _sr)
THUNDER[:_fi] *= np.linspace(0, 1, _fi)[:, None]
# 频响整形：提升 30–120Hz 的胸腔感，压低 1.6–7kHz 的粗糙毛刺
_n = len(THUNDER)
_freqs = np.fft.rfftfreq(_n, 1.0 / _sr)
_g = np.interp(_freqs, [20, 32, 60, 120, 300, 800, 1600, 2800, 4500, 7000, 12000],
               [0.40, 1.10, 1.30, 1.20, 1.05, 0.98, 0.86, 0.62, 0.46, 0.34, 0.24])
for _c in range(2):
    _S = np.fft.rfft(THUNDER[:, _c])
    _S *= _g
    THUNDER[:, _c] = np.fft.irfft(_S, n=_n)
# 补一层柔和的低频体感与绵延余震
_tt = np.arange(len(THUNDER)) / _sr
_sub = np.sin(2 * np.pi * (52 * _tt - 1.25 * _tt * _tt)) * np.exp(-_tt * 1.15) * (1 - np.exp(-_tt / 0.035))
_rng_t = np.random.default_rng(404)
_sos = signal.butter(2, [26, 120], btype="band", fs=_sr, output="sos")
_rum = signal.sosfilt(_sos, np.cumsum(_rng_t.standard_normal(len(_tt))) * 0.03)
_rum *= (1 - np.exp(-_tt / 0.09)) * np.exp(-_tt * 0.75)
_rum = _rum / (np.max(np.abs(_rum)) + 1e-9)
THUNDER = THUNDER + (_sub * 0.30 + _rum * 0.34)[:, None]
THUNDER = THUNDER / (np.max(np.abs(THUNDER)) + 1e-9)
# 混响：给雷声加一层柔和的厅堂尾巴
_ir_n = int(2.6 * _sr)
_tir = np.arange(_ir_n) / _sr
_ir = _rng_t.standard_normal(_ir_n) * np.exp(-_tir * 2.4)
_ir[: int(0.02 * _sr)] *= 0.3
_sos_ir = signal.butter(2, [60, 4200], btype="band", fs=_sr, output="sos")
_ir = signal.sosfilt(_sos_ir, _ir)
_ir /= np.sqrt(np.sum(_ir ** 2))
_wet = np.stack([signal.fftconvolve(THUNDER[:, c], _ir) for c in range(2)], axis=1)
_dry = np.zeros((len(_wet), 2))
_dry[:_n] = THUNDER * 0.86
THUNDER = _dry + _wet * 0.30
THUNDER = THUNDER / (np.max(np.abs(THUNDER)) + 1e-9)


def thunder(start, amp=1.0, keep=5.0, fade=1.0):
    """放置打磨后的雷声：取前 keep 秒，尾部 fade 秒平滑淡出"""
    n = int(min(keep, len(THUNDER) / _sr) * SR)
    seg = THUNDER[:n].copy()
    f0 = max(0, int((keep - fade) * SR))
    seg[f0:] *= (np.linspace(1, 0, n - f0) ** 1.6)[:, None]
    i0 = int(start * SR)
    i1 = min(N, i0 + n)
    if i0 < N:
        mix[i0:i1] += seg[: i1 - i0] * amp


def whoosh(start, dur=0.7, amp=0.25):
    n = int(dur * SR)
    t = np.arange(n) / SR
    p = t / dur
    x = rng.standard_normal(n)
    sos = signal.butter(2, [180, 1800], btype="band", fs=SR, output="sos")
    x = signal.sosfilt(sos, x) * (np.sin(np.pi * p) ** 2) * 0.6
    gl = np.sin(2 * np.pi * (60 + 20 * p) * t) * (np.sin(np.pi * p) ** 2) * 0.15
    add(x + gl, start, amp, 0.0)


def shimmer(start, dur=1.2, amp=0.2):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = rng.standard_normal(n) * np.exp(-t * 3.2) * (1 - np.exp(-t / 0.04))
    sos = signal.butter(2, [2600, 9000], btype="band", fs=SR, output="sos")
    add(signal.sosfilt(sos, x), start, amp, 0.1)


# 闪电时刻：6.25（序→第一幕过渡）、12.15（进入 seg02）、13.6（seg02 主闪电）、14.95（seg02 余闪）
# 闪电时刻（对齐画面白闪）：6.16 序→第一幕、12.10 / 12.82 / 14.86 春雷
# 闪电时刻（对齐画面白闪）：6.16 序→第一幕、12.10 / 12.82 / 14.84 春雷
thunder(6.16, 0.48, keep=5.2, fade=2.0)
thunder(12.08, 0.34, keep=1.9, fade=1.0)
thunder(12.82, 0.60, keep=3.5, fade=1.7)
thunder(14.84, 0.44, keep=2.8, fade=1.3)
# 转场
whoosh(25.10, 0.8, 0.28)
whoosh(40.80, 0.6, 0.18)
whoosh(61.55, 0.8, 0.2)
# 落版
shimmer(68.0, 1.6, 0.20)
shimmer(70.25, 1.8, 0.16)

out = bgm + mix
peak = np.max(np.abs(out))
out = np.tanh(out / peak * 1.15) / np.tanh(1.15)
out = out / np.max(np.abs(out)) * 0.88
pcm = (np.clip(out, -1, 1) * 32767).astype("<i2")
with wave.open(r"C:\Users\seabot\Desktop\Thunder\宣传片\混音75.wav", "wb") as f:
    f.setnchannels(2)
    f.setsampwidth(2)
    f.setframerate(SR)
    f.writeframes(pcm.tobytes())
print("混音完成 混音75.wav", out.shape, "peak", float(np.max(np.abs(out))))
