"""《惊蛰》30 秒宣传片 · 配乐与音效合成（纯代码，无外部素材）"""
import wave
import numpy as np
from scipy import signal

SR = 48000
DUR = 30.0
N = int(SR * DUR)
mix = np.zeros((N, 2), dtype=np.float64)
rng = np.random.default_rng(20261222)


def mf(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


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


def env_asr(n, attack, release, shape=1.0):
    a = max(1, int(attack * SR))
    r = max(1, int(release * SR))
    e = np.ones(n)
    a = min(a, n)
    e[:a] = np.linspace(0, 1, a) ** shape
    r = min(r, n)
    e[-r:] *= np.linspace(1, 0, r) ** shape
    return e


# ---------- 乐器 ----------
def piano(freq, dur, amp=1.0, bright=1.0):
    t = tvec(dur)
    sig = np.zeros_like(t)
    for k in range(1, 9):
        fk = freq * k * np.sqrt(1 + 0.00035 * k * k)
        if fk > 15000:
            break
        a = (1.0 / k ** (1.5 / bright)) * np.exp(-t * (1.1 + 0.55 * k))
        sig += a * np.sin(2 * np.pi * fk * t + 0.15 * k)
    sig *= 1 - np.exp(-t / 0.006)
    sig *= np.exp(-t * 0.35)
    return sig * amp * 0.5


def harp(freq, dur, amp=1.0):
    t = tvec(dur)
    sig = np.zeros_like(t)
    for k in range(1, 11):
        fk = freq * k
        if fk > 14000:
            break
        sig += (1.0 / k ** 1.15) * np.sin(2 * np.pi * fk * t + 0.25 * k) * np.exp(-t * (2.6 + 1.5 * k))
    n = min(len(t), int(0.025 * SR))
    pluck = rng.standard_normal(n) * np.linspace(0, 1, n) * 0.25
    sig[:n] += pluck
    sig *= 1 - np.exp(-t / 0.003)
    return sig * amp * 0.45


def pad(freqs, dur, amp=1.0, attack=1.2, release=1.5, bright=0.35):
    t = tvec(dur)
    sig = np.zeros_like(t)
    for f in freqs:
        for det in (-0.0025, 0.0, 0.0025):
            ff = f * (1 + det)
            vib = 0.0015 * np.sin(2 * np.pi * 0.23 * t + rng.uniform(0, 6))
            ph = 2 * np.pi * ff * t + vib * ff
            sig += np.sin(ph) + bright * 0.5 * np.sin(2 * ph) + bright * 0.25 * np.sin(3 * ph)
    sig /= max(1, len(freqs)) * 3
    e = env_asr(len(t), attack, release) * (0.85 + 0.15 * np.sin(2 * np.pi * 0.13 * t))
    return sig * e * amp


def bell(freq, dur=4.0, amp=1.0):
    t = tvec(dur)
    sig = np.zeros_like(t)
    partials = [(1, 1.0, 1.1), (2.0, 0.55, 1.6), (2.4, 0.4, 2.2), (3.0, 0.3, 2.8), (4.5, 0.2, 3.6), (5.33, 0.12, 4.5)]
    for r, a, d in partials:
        sig += a * np.sin(2 * np.pi * freq * r * t + 0.4 * r) * np.exp(-t * d)
    sig *= 1 - np.exp(-t / 0.004)
    return sig * amp * 0.35


def noise_burst(dur, decay, lo=20, hi=12000, brown=False):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = rng.standard_normal(n)
    if brown:
        x = np.cumsum(x) * 0.03
    sos = signal.butter(2, [lo, hi], btype="band", fs=SR, output="sos")
    x = signal.sosfilt(sos, x)
    return x * np.exp(-t * decay)


def thunder(start, amp=1.0, dur=4.5):
    crack = noise_burst(0.5, 9.0, 500, 6000) * 0.9
    crack *= 1 - np.exp(-tvec(0.5) / 0.002)
    rumble = noise_burst(dur, 0.9, 25, 110, brown=True) * 1.6
    t = tvec(dur)
    sub = np.sin(2 * np.pi * (48 * t - 1.2 * t * t)) * np.exp(-t * 1.1) * (1 - np.exp(-t / 0.03))
    add(crack, start, amp * 0.55, 0.05)
    add(rumble, start, amp * 1.15, -0.05)
    add(sub, start, amp * 0.85, 0.0)
    add(crack * 0.4, start + 0.09, amp * 0.5, -0.25)


def heartbeat(start, amp=1.0):
    for off, a in ((0.0, 1.0), (0.34, 0.72)):
        t = tvec(0.35)
        s = np.sin(2 * np.pi * (58 * t - 30 * t * t)) * np.exp(-t * 16) * (1 - np.exp(-t / 0.006))
        add(s, start + off, amp * a * 0.9, 0.0)


def riser(start, dur, amp=1.0):
    t = tvec(dur)
    p = t / dur
    n = rng.standard_normal(len(t))
    sos = signal.butter(2, [200, 5000], btype="band", fs=SR, output="sos")
    x = signal.sosfilt(sos, n) * p ** 2
    f = 110 * 2 ** (2.6 * p ** 1.6)
    gl = np.sin(2 * np.pi * np.cumsum(f) / SR) * p ** 2.2
    add(x * 0.5 + gl * 0.12, start, amp, 0.0)


# ---------- 和声 ----------
D = [38, 45, 50, 54, 57]       # D2 A2 D3 F#3 A3
Bm = [35, 42, 47, 50, 54]      # B1 F#2 B2 D3 F#3
G = [43, 50, 55, 59, 62]       # G2 D3 G3 B3 D4
A = [45, 52, 57, 61, 64]       # A2 E3 A3 C#4 E4
Fsm = [42, 49, 54, 57, 61]     # F#2 C#3 F#3 A3 C#4
Em = [40, 47, 52, 55, 59]      # E2 B2 E3 G3 B3
Dadd9 = [38, 45, 50, 57, 64, 66]

# ---------- 环境风声（全程铺底，前段明显、后段淡出） ----------
wind = noise_burst(DUR, 0.0, 120, 900, brown=True)
wind = wind / (np.max(np.abs(wind)) + 1e-9)
tt = np.arange(len(wind)) / SR
lfo = 0.5 + 0.5 * np.sin(2 * np.pi * 0.11 * tt + 0.6)
env_w = np.interp(tt, [0, 1.2, 4.0, 4.3, 7.0, 16.5, 18.0, 28.0, 30.0], [0, 0.55, 0.5, 0.15, 0.16, 0.14, 0.06, 0.04, 0.0])
add(wind * lfo * env_w, 0, 0.5, -0.15)
add(np.roll(wind, 3311) * (1 - lfo) * env_w, 0, 0.45, 0.2)

# ---------- 0–4s 冰封的沉默 ----------
add(pad([mf(38), mf(45), mf(50)], 4.6, amp=0.28, attack=1.5, release=0.8, bright=0.15), 0.0, 1.0, 0.0)
heartbeat(0.95, 0.5)
heartbeat(2.1, 0.36)
for tm, m, a in ((1.1, 62, 0.5), (2.2, 69, 0.42), (3.15, 66, 0.34)):
    add(piano(mf(m), 2.2, a), tm, 0.8, rng.uniform(-0.3, 0.3))
riser(3.35, 0.82, 0.55)

# ---------- 4–7s 春雷惊蛰 ----------
thunder(4.12, 1.0, 4.5)
t = tvec(2.2)
shimmer = rng.standard_normal(len(t)) * np.exp(-t * 2.6)
sos = signal.butter(2, [2500, 9000], btype="band", fs=SR, output="sos")
add(signal.sosfilt(sos, shimmer), 4.14, 0.35, 0.0)
add(pad([mf(38), mf(50), mf(57), mf(62)], 3.2, amp=0.34, attack=0.03, release=1.8, bright=0.5), 4.65, 1.0, 0.0)
add(piano(mf(38), 2.6, 0.85, bright=1.3), 4.68, 1.0, 0.0)
add(piano(mf(50), 2.6, 0.6, bright=1.2), 4.68, 1.0, -0.2)
add(bell(mf(74), 3.0, 0.5), 4.7, 1.0, 0.15)
thunder(5.02, 0.35, 2.5)
arp_D = [62, 66, 69, 74, 78, 81, 86, 90]
for i, m in enumerate(arp_D):
    add(harp(mf(m), 2.0, 0.85 * (1 - i * 0.05)), 4.75 + i * 0.12, 0.8, -0.25 + i * 0.07)

# ---------- 7–12.5s 冰之女皇 · 以手为语 ----------
seq = [
    (7.0, Bm, [59, 62, 66, 71, 66, 62], [78, 76, 74, 71]),
    (9.4, G, [55, 59, 62, 67, 62, 59], [71, 74, 79, 74]),
    (11.8, A, [57, 61, 64, 69, 64, 61], [76, 73, 69]),
]
for start, ch, arp, mel in seq:
    dur = 2.4 if start < 11.8 else 1.0
    add(pad([mf(m) for m in ch[:4]], dur + 0.8, amp=0.22, attack=0.7, release=0.9, bright=0.25), start - 0.05, 1.0, 0.0)
    arp_freqs = [mf(m) for m in arp]
    step = dur / len(arp)
    for i, f in enumerate(arp_freqs):
        add(harp(f, 1.6, 0.62), start + i * step, 0.75, -0.3 + 0.6 * (i / max(1, len(arp) - 1)))
    for j, m in enumerate(mel):
        add(piano(mf(m), 1.6, 0.48), start + 0.25 + j * 0.55, 0.85, rng.uniform(-0.15, 0.15))

# ---------- 12.5–17s 光之手语点亮夜空（推进） ----------
seq2 = [
    (12.6, D, 2.1, [62, 66, 69, 74, 78, 81]),
    (14.7, A, 2.1, [57, 61, 64, 69, 73, 76]),
]
for start, ch, dur, arp in seq2:
    add(pad([mf(m) for m in ch], dur + 0.5, amp=0.26, attack=0.5, release=0.7, bright=0.35), start, 1.0, 0.0)
    for i, m in enumerate(arp):
        add(harp(mf(m), 1.6, 0.6), start + i * (dur / len(arp)), 0.72, -0.3 + 0.6 * i / (len(arp) - 1))
add(piano(mf(78), 1.4, 0.45), 12.9, 0.85, 0.1)
add(piano(mf(81), 1.4, 0.45), 13.7, 0.85, -0.1)
add(piano(mf(83), 1.4, 0.46), 14.5, 0.85, 0.1)
add(piano(mf(81), 1.4, 0.5), 15.3, 0.85, -0.1)
add(piano(mf(86), 1.6, 0.55), 16.0, 0.9, 0.1)
add(pad([mf(62), mf(66), mf(69), mf(74), mf(78)], 2.0, amp=0.3, attack=1.3, release=0.25, bright=0.55), 15.3, 1.0, 0.0)
riser(15.6, 1.4, 0.45)

# ---------- 17–24s 回到现实（温暖） ----------
seq3 = [
    (17.0, G, 2.2, [55, 59, 62, 67], [71, 74, 79, 78]),
    (19.2, Fsm, 2.2, [54, 57, 61, 66], [76, 73, 74, 78]),
    (21.4, A, 2.2, [57, 61, 64, 69], [73, 76, 81, 76]),
    (23.6, Dadd9, 0.9, [62, 66, 69, 74], [78, 74]),
]
for start, ch, dur, arp, mel in seq3:
    add(pad([mf(m) for m in ch], dur + 0.6, amp=0.24, attack=0.5, release=0.8, bright=0.22), start, 1.0, 0.0)
    for i, m in enumerate(arp):
        add(harp(mf(m), 1.8, 0.52), start + i * (dur / len(arp)), 0.65, -0.25 + 0.5 * i / max(1, len(arp) - 1))
    for j, m in enumerate(mel):
        add(piano(mf(m), 1.8, 0.52), start + 0.2 + j * 0.5, 0.9, rng.uniform(-0.12, 0.12))

# ---------- 24–30s 落版 ----------
add(pad([mf(38), mf(45), mf(50), mf(57), mf(62), mf(66)], 5.2, amp=0.3, attack=0.2, release=2.8, bright=0.3), 24.0, 1.0, 0.0)
add(bell(mf(74), 4.5, 0.6), 24.0, 1.0, 0.0)
add(piano(mf(38), 3.0, 0.7), 24.02, 1.0, 0.0)
for i, m in enumerate([62, 66, 69, 74, 78, 81, 86]):
    add(harp(mf(m), 2.6, 0.7 - i * 0.04), 24.25 + i * 0.15, 0.72, -0.25 + i * 0.08)
for tm, m, a in ((24.6, 74, 0.5), (25.35, 81, 0.45), (26.2, 78, 0.42), (27.0, 74, 0.38)):
    add(piano(mf(m), 2.4, a), tm, 0.85, rng.uniform(-0.2, 0.2))
add(bell(mf(86), 3.5, 0.28), 26.75, 1.0, 0.25)
thunder(27.25, 0.28, 3.0)

# ---------- 混响 ----------
ir_len = int(2.4 * SR)
t_ir = np.arange(ir_len) / SR
ir = rng.standard_normal(ir_len) * np.exp(-t_ir * 2.8)
ir[: int(0.012 * SR)] *= 0.2
sos = signal.butter(2, [200, 6500], btype="band", fs=SR, output="sos")
ir = signal.sosfilt(sos, ir)
ir /= np.sqrt(np.sum(ir ** 2))
wet = np.stack([signal.fftconvolve(mix[:, c], ir)[:N] for c in range(2)], axis=1)
# 雷声也带混响会让低频发浑，整体给 22% 湿声
out = mix * 0.88 + wet * 0.22

# 结尾淡出
fade = np.ones(N)
f0, f1 = int(28.4 * SR), int(29.95 * SR)
fade[f0:f1] = np.linspace(1, 0, f1 - f0) ** 1.5
fade[f1:] = 0
out *= fade[:, None]

peak = np.max(np.abs(out))
# 轻微压缩：抬高音乐段响度，同时压住雷声瞬态峰值
out = np.tanh(out / peak * 1.9) / np.tanh(1.9)
out = out / np.max(np.abs(out)) * 0.92

pcm = (np.clip(out, -1, 1) * 32767).astype("<i2")
with wave.open(r"C:\Users\seabot\Desktop\Thunder\宣传片\配乐.wav", "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print("配乐已生成：宣传片/配乐.wav", out.shape, "peak", float(np.max(np.abs(out))))
