#!/usr/bin/env python3
"""Hexbox synchronized 4-stage full-circle soundscapes (pure numpy, 22.05 kHz mono).

Four themes, each with 4 synchronized 16.0 s seamless looping stems driven by the cyclic story loop:
  ufo       (Direction A - Warm Analog Terminal to Deep-Space Synth, D Lydian / Dmaj9):
            Stage 0 Code Terminal -> Stage 1 Dome & Liftoff -> Stage 2 Deep Space -> Stage 3 Warp Return
  galaxy    (Direction A - Singing Crystal Bowls to Warm Cosmic Strings, A Lydian / Amaj9):
            Stage 0 Crystal Bowls -> Stage 1 Harp Mesh -> Stage 2 Cosmic Strings -> Stage 3 Gravity Re-Form
  snakewine (Direction C - Midnight Lantern Lo-Fi & Bowed String, D minor / Dm9):
            Stage 0 Midnight Lantern -> Stage 1 Bowed Drop -> Stage 2 Circling Swirl -> Stage 3 Uncork & Leap

All stems are mastered for the small mono Whisplay speaker (120 Hz - 4.5 kHz focus, mono-safe,
matched loudness ~ -15.3 LUFS, peak <= -1.6 dBFS, zero clipping, exact loop-periodic wrap) and cached
in sndcache/<mode>-<src-hash>-22050.npz.
"""
import hashlib, math, os, time
import numpy as np

RATE = 22050
LOOP_S = 16.0
N = int(RATE * LOOP_S)
TAU = 2 * np.pi
HERE = os.path.dirname(os.path.abspath(__file__))

TARGET_LUFS = -15.3
PEAK_CEIL_DB = -1.6

STAGE_NAMES = {
    'couch': ('Sitting Pretty Lounge', 'Awkward Shuffle', 'Total Defeat Sigh', 'Climb Back Home'),
    'ufo': ('Code Terminal', 'Dome & Liftoff', 'Deep Space', 'Warp Return'),
    'galaxy': ('Crystal Bowls', 'Harp Mesh', 'Cosmic Strings', 'Gravity Re-Form'),
    'snakewine': ('Midnight Lantern', 'Bowed Drop', 'Circling Swirl', 'Uncork & Leap'),
}
NAMES = {
    'couch': ('Cozy Lounge Rhodes', 'Playful Plucked Lounge'),
    'ufo': ('Warm Analog Terminal', 'Deep-Space Synth'),
    'galaxy': ('Singing Crystal Bowls', 'Warm Cosmic Strings'),
    'snakewine': ('Midnight Lantern Lo-Fi', 'Bowed String'),
}

# Cyclic story phase (0.0 .. 1.6 wrapping to 0.0) -> 4-stage cyclic coordinate u in [0, 4)
#   0.00 -> Stage 0, 0.45 -> Stage 1, 0.95 -> Stage 2, 1.30 -> Stage 3, 1.60 == 0.00 -> Stage 0
STAGE_ANCHORS = (0.0, 0.45, 0.95, 1.30, 1.60)

def story_to_stage(story, cycle_len=1.6):
    """Map live cyclic story position onto 4-stage cyclic coordinate u in [0, 4)."""
    p = (story % cycle_len) * (1.6 / cycle_len)
    for i in range(4):
        a, b = STAGE_ANCHORS[i], STAGE_ANCHORS[i + 1]
        if p <= b or i == 3:
            return (i + (p - a) / (b - a)) % 4.0
    return 0.0

def xfade4(u):
    """Equal-power cyclic crossfade across 4 stages (u in [0, 4), wraps 3 -> 0 seamlessly).
    Returns 4-tuple (g0, g1, g2, g3) with sum(g_i ** 2) == 1.0 everywhere."""
    u = u % 4.0
    i = int(u) % 4
    f = u - int(u)
    j = (i + 1) % 4
    g = [0.0, 0.0, 0.0, 0.0]
    g[i] = math.cos(f * math.pi * 0.5)
    g[j] = math.sin(f * math.pi * 0.5)
    return (g[0], g[1], g[2], g[3])

def xfade(phase):
    """Equal-power (cosine) crossfade gains for 2-bank voices (phase in [0, 1])."""
    p = min(1.0, max(0.0, phase))
    return math.cos(p * math.pi * 0.5), math.sin(p * math.pi * 0.5)

def voice_blend(u):
    """Smooth cyclic 2-bank blend for button press voices from 4-stage coordinate u in [0, 4)."""
    p = 0.5 - 0.5 * math.cos((u % 4.0) * math.pi * 0.5)
    return xfade(p)

# ---------------------------------------------------------------- DSP helpers
def mtof(m): return 440.0 * 2.0 ** ((m - 69.0) / 12.0)
def qf(f): return round(f * LOOP_S) / LOOP_S
def tl(): return np.arange(N, dtype=np.float64) / RATE
def tarr(d): return np.arange(int(round(RATE * d)), dtype=np.float64) / RATE
def smooth(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)
def soft_env(t, dur, attack, rel):
    return np.sin(0.5 * np.pi * np.clip(t / max(attack, 1e-4), 0.0, 1.0)) ** 2 * smooth((dur - t) / max(rel, 1e-4))
def rms(y): return float(np.sqrt(np.mean(y * y)))
def rn(y, ref=None): return y / (rms(y if ref is None else ref) + 1e-12)
def norm(y): return y / (float(np.max(np.abs(y))) + 1e-12)

def fftf(y, lo=None, hi=None, order=4):
    n = len(y); fr = np.fft.rfftfreq(n, 1.0 / RATE); H = np.ones_like(fr)
    if hi: H /= np.sqrt(1.0 + (fr / hi) ** (2 * order))
    if lo: H *= 1.0 - 1.0 / np.sqrt(1.0 + (fr / np.maximum(lo, 1e-6)) ** (2 * order))
    return np.fft.irfft(np.fft.rfft(y) * H, n)

def svf(x, fc, res=0.0, mode='lp', chunk=128):
    """Time-varying Chamberlin state-variable filter."""
    n = len(x); fc = np.broadcast_to(np.asarray(fc, dtype=np.float64), (n,))
    F = 2.0 * np.sin(np.pi * np.clip(fc, 20.0, 0.14 * RATE) / RATE)
    Q = 1.0 - 0.90 * float(np.clip(res, 0.0, 1.0))
    y = np.empty(n, dtype=np.float64); lp = 0.0; bp = 0.0
    for s in range(0, n, chunk):
        e = min(n, s + chunk); Fc = F[s:e]; xs = x[s:e]; out = np.empty(e - s, dtype=np.float64)
        for i in range(e - s):
            lp += Fc[i] * bp
            hp = xs[i] - lp - Q * bp
            bp += Fc[i] * hp
            out[i] = lp if mode == 'lp' else (bp if mode == 'bp' else hp)
        y[s:e] = out
    return y

def svf_circ(x, fc, res=0.0, mode='lp'):
    """Circular SVF: pre-roll once around the loop so filter state matches at wrap."""
    fc_a = np.broadcast_to(np.asarray(fc, dtype=np.float64), (len(x),))
    y = svf(np.concatenate([x, x]), np.concatenate([fc_a, fc_a]), res, mode)
    return y[len(x):]

def place(dst, src, at, gain=1.0):
    """Add src into circular loop dst at time 'at' seconds (wraps cleanly across seam)."""
    i = int(round(at * RATE)) % len(dst)
    n = len(dst); m = len(src)
    j = min(n, i + m)
    dst[i:j] += gain * src[:j - i]
    rem = m - (j - i)
    if rem > 0:
        dst[:rem] += gain * src[j - i:j - i + rem]
    return dst

def noise_loop(rng, lo=None, hi=None, order=2):
    y = fftf(rng.standard_normal(N), lo, hi, order)
    return y / (float(np.std(y)) + 1e-9)

def reverb_ir(dur, decay, rng, damp=3200, lo=120, pre=0.02):
    n = int(RATE * dur); t = np.arange(n, dtype=np.float64) / RATE
    ir = fftf(rng.standard_normal(n) * np.exp(-6.9 * t / decay), lo=lo, hi=damp, order=3)
    ir[:int(pre * RATE)] = 0.0
    for d, a in ((0.023, 0.42), (0.037, 0.34), (0.053, 0.27), (0.071, 0.22), (0.097, 0.16)):
        idx = int(d * RATE * rng.uniform(0.9, 1.1))
        if idx < n: ir[idx] += a * rng.choice([-1.0, 1.0])
    return ir / (float(np.sqrt(np.sum(ir * ir))) + 1e-12)

def circ_conv(x, ir):
    return np.fft.irfft(np.fft.rfft(x) * np.fft.rfft(ir, len(x)), len(x))

def circ_delay(x, delay_s, fb=0.30, mix=0.20, damp=2400):
    """Loop-exact circular feedback delay via FFT."""
    n = len(x); fr = np.fft.rfftfreq(n, 1.0 / RATE)
    lp = 1.0 / np.sqrt(1.0 + (fr / damp) ** 4)
    z = np.exp(-1j * TAU * fr * delay_s) * lp
    X = np.fft.rfft(x)
    Y = X * (1.0 - mix + mix * z / (1.0 - fb * z))
    return np.fft.irfft(Y, n)

def wow_flutter(y, cents=4.0, wow_cycles=2, flut_cycles=31):
    """Gentle tape wow/flutter via loop-periodic fractional delay modulation."""
    t = tl(); n = len(y)
    mod = cents / 1200.0 * math.log(2.0)
    fw = wow_cycles / LOOP_S; ff = flut_cycles / LOOP_S
    dly = mod / (TAU * fw) * np.sin(TAU * fw * t) + 0.18 * mod / (TAU * ff) * np.sin(TAU * ff * t + 1.0)
    dly = (dly - float(dly.min())) * RATE + 2.0
    idx = np.arange(n, dtype=np.float64) - dly
    i0 = np.floor(idx).astype(np.int64); fr = idx - i0
    return y[i0 % n] * (1.0 - fr) + y[(i0 + 1) % n] * fr

_KW_H = None
def _k_weight_curve(n):
    """Approximate ITU-R BS.1770 K-weighting magnitude response for exact LUFS matching."""
    global _KW_H
    if _KW_H is not None and len(_KW_H) == n // 2 + 1:
        return _KW_H
    fr = np.fft.rfftfreq(n, 1.0 / RATE)
    g_hi = 10.0 ** (4.0 / 20.0)
    shelf = np.sqrt((1.0 + (g_hi * fr / 1500.0) ** 2) / (1.0 + (fr / 1500.0) ** 2))
    hpf = (fr / 38.0) ** 2 / np.sqrt(1.0 + (fr / 38.0) ** 4)
    _KW_H = shelf * hpf
    return _KW_H

def est_lufs(y):
    """Integrated K-weighted loudness estimate (matches ffmpeg ebur128 within ~0.3 LU)."""
    Y = np.fft.rfft(y) * _k_weight_curve(len(y))
    yk = np.fft.irfft(Y, len(y))
    p = float(np.mean(yk * yk))
    return -0.691 + 10.0 * math.log10(max(p, 1e-12))

def master_loop(dry, wet_src, ir, wet=0.34, lofi=False):
    """Master one 16 s mono loop for the Whisplay speaker: 120 Hz - 4.5 kHz, tape warmth, -15.3 LUFS."""
    y = dry + wet * circ_conv(wet_src, ir)
    y = fftf(y, lo=120.0, hi=4500.0, order=3)
    y = norm(y)
    drive = 1.35 if lofi else 1.10
    y = np.tanh(y * drive) / math.tanh(drive)
    y = fftf(y, lo=120.0, hi=4500.0, order=3)
    y -= float(np.mean(y))
    ceil = 10.0 ** (PEAK_CEIL_DB / 20.0)
    y = y * (10.0 ** (-3.0 / 20.0) / (float(np.max(np.abs(y))) + 1e-12))
    for _ in range(4):
        lu = est_lufs(y)
        y = y * (10.0 ** ((TARGET_LUFS - lu) / 20.0))
        pk = float(np.max(np.abs(y)))
        if pk > ceil:
            thr = ceil * 0.80
            a = np.abs(y); over = a > thr
            a2 = np.where(over, thr + (ceil - thr) * np.tanh((a - thr) / (ceil - thr)), a)
            y = np.sign(y) * a2
    return y

# ---------------------------------------------------------------- shared instruments
def pad_sines(ms, amps=None, harm=((1, 1.0), (2, 0.12), (3, 0.04)), det_cents=5, rng=None):
    t = tl(); y = np.zeros(N, dtype=np.float64)
    amps = amps or [1.0] * len(ms)
    for i, (m, a) in enumerate(zip(ms, amps)):
        f = mtof(m)
        for h, ha in harm:
            fh = qf(f * h)
            if fh > 4800: continue
            y += a * ha * np.sin(TAU * fh * t + (rng.uniform(0, TAU) if rng is not None else i))
        if det_cents:
            for sgn in (-1, 1):
                fd = qf(f * 2.0 ** (sgn * det_cents / 1200.0))
                if fd <= 4800:
                    y += a * 0.35 * np.sin(TAU * fd * t + (rng.uniform(0, TAU) if rng is not None else i * 2))
    return y / max(1, len(ms)) ** 0.5

def rhodes_note(m, dur=3.6, vel=1.0, bright=1.0):
    f = mtof(m); t = tarr(dur)
    y = np.sin(TAU * f * t) * np.exp(-t / 2.4)
    y += 0.10 * bright * np.sin(TAU * 2.0 * f * t + 0.3) * np.exp(-t / 1.1)
    y += 0.22 * bright * np.sin(TAU * 1.003 * f * t) * np.exp(-t / 2.0)
    tine_f = min(f * 7.0, 4200.0)
    y += 0.16 * bright * vel * np.sin(TAU * tine_f * t) * np.exp(-t / 0.16)
    y += 0.06 * np.sin(TAU * 3.0 * f * t) * np.exp(-t / 0.5)
    return y * soft_env(t, dur, 0.018 + 0.012 * (1.0 - vel), 0.5) * vel

def saw_stack(m, det_cents=(-9, 0, 9), nh=28, rng=None):
    t = tl(); f = mtof(m); y = np.zeros(N, dtype=np.float64)
    for d in det_cents:
        fd = qf(f * 2.0 ** (d / 1200.0)); ph0 = rng.uniform(0, TAU) if rng is not None else 0.0
        kmax = int(min(nh, 4800.0 / max(fd, 1.0)))
        for k in range(1, kmax + 1):
            y += np.sin(TAU * k * fd * t + k * ph0) / k
    return y * (2.0 / np.pi) / len(det_cents)

def bowl_loop(m, rng, beat_cycles=(2, 3, 2, 4),
              partials=((1.0, 1.0), (2.0, 0.28), (2.71, 0.34), (4.08, 0.08), (5.15, 0.06))):
    t = tl(); f = qf(mtof(m)); y = np.zeros(N, dtype=np.float64)
    for i, (r, a) in enumerate(partials):
        fr = qf(f * r)
        if fr > 4600: continue
        b = beat_cycles[i % len(beat_cycles)] / LOOP_S
        ph = rng.uniform(0, TAU)
        y += a * (np.sin(TAU * fr * t + ph) + 0.22 * np.sin(TAU * (fr + b) * t + ph + 1.3))
        y += 0.10 * a * np.sin(TAU * (fr - 2.0 * b) * t + ph + 0.4)
    return y

def harp_note(m, dur=3.2, vel=1.0, bright=1.0):
    f = mtof(m); t = tarr(dur); y = np.zeros_like(t)
    for k, a, d in ((1, 1.0, 1.0), (2, 0.38 * bright, 0.55), (3, 0.16 * bright, 0.38),
                    (4, 0.07 * bright, 0.26), (5, 0.03 * bright, 0.20)):
        if f * k > 4800: continue
        y += a * np.sin(TAU * f * k * t) * np.exp(-t / (1.5 * d))
    return y * soft_env(t, dur, 0.006, 0.35) * vel

def strings_loop(ms, rng, amps=None, bright=0.45):
    t = tl(); y = np.zeros(N, dtype=np.float64); amps = amps or [1.0] * len(ms)
    for m, a in zip(ms, amps):
        f = mtof(m)
        for d in (-7, 0, 7):
            fd = qf(f * 2.0 ** (d / 1200.0)); ph = rng.uniform(0, TAU)
            for k in range(1, 14):
                if fd * k > 4600: break
                y += a * np.sin(TAU * k * fd * t + k * ph) / (k ** (1.6 - 0.5 * bright))
    return y / max(1, len(ms)) ** 0.5

def bowed_note(m_from, m_to, dur, rng, vel=1.0, attack=0.35, release=0.45, vib_cents=18, vib_hz=5.0,
               glide=0.30, harm=(1.0, 0.50, 0.28, 0.16, 0.09, 0.05)):
    """Soft erhu-like bowed midrange voice with slow bow attack, portamento, and vibrato."""
    t = tarr(dur)
    u = smooth(t / max(glide, 1e-3))
    mm = m_from + (m_to - m_from) * u
    vib_on = smooth((t - 0.30) / 0.60)
    f = mtof(mm) * (1.0 + vib_cents / 1200.0 * math.log(2.0) * vib_on * np.sin(TAU * vib_hz * t + 0.5))
    ph = TAU * np.cumsum(f) / RATE
    y = sum(a * np.sin((k + 1) * ph) for k, a in enumerate(harm))
    y += 0.08 * np.sin(3.0 * ph + 0.4)
    bow = fftf(rng.standard_normal(len(t)), lo=800.0, hi=3000.0, order=2)
    bow /= float(np.std(bow)) + 1e-9
    y += 0.025 * bow
    env = soft_env(t, dur, attack, release) * (0.90 + 0.10 * np.sin(np.pi * np.clip(t / dur, 0.0, 1.0)))
    return y * env * vel

def wood_tap(m, dur=0.70, vel=1.0):
    f = mtof(m); t = tarr(dur)
    y = np.sin(TAU * f * t) * np.exp(-t / 0.12) + 0.30 * np.sin(TAU * f * 2.7 * t) * np.exp(-t / 0.05)
    return y * soft_env(t, dur, 0.003, 0.10) * vel

def room_tone(rng, lo=150.0, hi=1200.0, cycles=2):
    t = tl()
    return noise_loop(rng, lo, hi) * (0.80 + 0.20 * np.sin(TAU * cycles * t / LOOP_S))

# ---------------------------------------------------------------- v3 remix helpers (Dec 22, 2026)
def db(x): return 10.0 ** (x / 20.0)
def _couch_taps_v3(every_nth_soft=4, soft=0.45, level_db=-3.0):
    tp = np.zeros(N, dtype=np.float64)
    for i in range(16):
        v = 0.6 if i % 2 == 0 else 0.38
        if i % every_nth_soft == every_nth_soft - 1: v *= soft
        place(tp, wood_tap(55 if i % 2 == 0 else 60, 0.6, v), i * 1.0 + 0.05)
    return rn(fftf(tp, lo=120.0, hi=2400.0, order=3)) * 0.12 * db(level_db)

def _snake_taps_v3(every_nth_soft=4, soft=0.45, level_db=-3.0):
    tp = np.zeros(N, dtype=np.float64)
    for i in range(20):
        v = 0.70 if i % 2 == 0 else 0.45
        if i % every_nth_soft == every_nth_soft - 1: v *= soft
        place(tp, wood_tap(57 if i % 2 == 0 else 62, 0.70, v), i * 0.80 + 0.10)
    return rn(fftf(tp, lo=120.0, hi=2500.0, order=3)) * 0.16 * db(level_db)


# ===================================================================== UFO (Direction A)
def _ufo_hum(rng):
    t = tl(); hum = np.zeros(N, dtype=np.float64)
    for m, a in ((50, 0.70), (57, 0.45), (62, 0.18)):
        f = qf(mtof(m))
        hum += a * (np.sin(TAU * f * t) + 0.25 * np.sin(TAU * 2.0 * f * t + 0.5))
    hum += 0.10 * noise_loop(rng, 150.0, 900.0) * (0.80 + 0.20 * np.sin(TAU * 2.0 * t / LOOP_S))
    return rn(hum)

def ufo_stage0_code():
    rng = np.random.default_rng(501)
    hum = _ufo_hum(rng) * 0.26 * db(-3.0)                   # terminal hum -3 dB
    rh = np.zeros(N, dtype=np.float64)
    notes = ((0.30, 74, 0.80), (1.60, 78, 0.62), (2.85, 81, 0.70), (4.15, 76, 0.60),
             (5.45, 73, 0.72), (6.75, 78, 0.62), (8.05, 69, 0.58), (9.35, 74, 0.76),
             (10.65, 78, 0.64), (11.95, 81, 0.68), (13.25, 76, 0.60), (14.60, 73, 0.66))
    phrase = (1.00, 0.90, 0.96, 0.88)                          # 12 even pulses: gentle 4-phrase accent shape
    for k, (at, m, v) in enumerate(notes):
        g = phrase[k // 3]
        place(rh, rhodes_note(m, 3.8, v * g), at, 0.90)
        if m >= 73: place(rh, rhodes_note(m - 12, 3.8, v * 0.55 * g, 0.70), at + 0.02, 0.50)
    rh = rn(rh) * 0.44
    rhd = circ_delay(rh, 0.50, fb=0.26, mix=0.18, damp=2400.0)
    return master_loop(hum + rhd, 0.85 * rhd + 0.30 * hum, reverb_ir(3.4, 3.0, rng, 3000.0), wet=0.32)

def ufo_stage1_liftoff():
    rng = np.random.default_rng(502); t = tl()
    hum = _ufo_hum(rng) * 0.14 * db(-2.0)                   # hum -2 dB
    saws = np.zeros(N, dtype=np.float64)
    for m, a in ((50, 0.80), (57, 0.70), (61, 0.60), (64, 0.60), (66, 0.50), (69, 0.38)):
        saws += a * saw_stack(m, rng=rng)
    swell = 0.5 - 0.5 * np.cos(TAU * 2.0 * t / LOOP_S)
    fc = 420.0 + 1650.0 * (swell ** 1.2)
    pad = rn(svf_circ(saws, fc, res=0.36)) * 0.48          # brassy liftoff swell untouched
    rh = np.zeros(N, dtype=np.float64)
    for at, m, v in ((0.6, 76, 0.58), (2.5, 81, 0.55), (4.6, 78, 0.58), (6.8, 74, 0.54),
                     (8.9, 81, 0.52), (11.1, 76, 0.56), (13.3, 78, 0.55)):
        place(rh, rhodes_note(m, 4.8, v, 0.60), at, 0.55)
    rh = rn(rh) * 0.24
    return master_loop(hum + pad + rh, 0.90 * pad + 0.85 * rh + 0.25 * hum, reverb_ir(4.0, 3.6, rng, 3200.0), wet=0.36)

def ufo_stage2_space():
    rng = np.random.default_rng(503); t = tl()
    space = pad_sines((50, 57, 61, 64, 66, 69, 73), rng=rng, det_cents=6)
    drift = 0.82 + 0.18 * np.sin(TAU * 1.0 * t / LOOP_S + 0.4)
    space = rn(space) * drift * 0.52 * db(-2.0)             # floating space pad -2 dB
    shim = np.zeros(N, dtype=np.float64)
    for i, (m, c) in enumerate(((81, 2), (85, 3), (88, 1), (90, 2), (78, 1))):
        f = qf(mtof(m))
        if f > 4600: continue
        shim += (0.50 / (i + 1)) * np.sin(TAU * f * t + i) * (0.5 + 0.5 * np.sin(TAU * c * t / LOOP_S + i * 1.7)) ** 2
    shim = rn(shim) * 0.16
    return master_loop(space + shim, space + 1.1 * shim, reverb_ir(4.8, 4.2, rng, 3200.0), wet=0.40)

def ufo_stage3_warp():
    rng = np.random.default_rng(504); t = tl()
    sweep = np.zeros(N, dtype=np.float64)
    for offset, g in ((0.0, 1.0), (8.0, db(-2.0))):            # second 8 s warp sweep -2 dB
        u = ((t - offset) % LOOP_S) / LOOP_S
        win = np.sin(np.pi * u) ** 2
        glide = 5.0 * u
        wv = np.zeros(N, dtype=np.float64)
        for m, a in ((62, 0.58), (66, 0.50), (69, 0.50), (73, 0.44), (76, 0.34), (78, 0.28), (81, 0.22)):
            f = mtof(m) * (2.0 ** (glide / 12.0))
            ph = TAU * np.cumsum(f) / RATE
            wv += a * (np.sin(ph + m) + 0.32 * np.sin(2.0 * ph + m * 0.7) + 0.10 * np.sin(3.0 * ph))
        sweep += wv * win * g
    sw_fc = 850.0 + 2100.0 * (0.5 - 0.5 * np.cos(TAU * 2.0 * t / LOOP_S))
    sweep = rn(svf_circ(sweep, sw_fc, res=0.25)) * 0.42
    rush = svf_circ(noise_loop(rng, 300.0, 3000.0), 650.0 + 1800.0 * (0.5 - 0.5 * np.cos(TAU * 2.0 * t / LOOP_S)),
                      res=0.40, mode='bp')
    rush = rn(rush) * 0.08
    rh = np.zeros(N, dtype=np.float64)
    for at, m, v in ((1.0, 69, 0.52), (5.0, 74, 0.62), (9.0, 78, 0.54), (13.0, 81, 0.56)):
        place(rh, rhodes_note(m, 3.8, v, 0.75), at, 0.75)
    rh = rn(rh) * 0.20
    hum = _ufo_hum(rng) * 0.15 * db(-2.0)                   # hum -2 dB
    return master_loop(hum + sweep + rush + rh, 0.90 * sweep + 0.80 * rh + 0.50 * rush + 0.25 * hum,
                         reverb_ir(4.2, 3.8, rng, 3200.0), wet=0.38)

# ===================================================================== CRYSTAL GALAXY (Direction A)
def _galaxy_bowls(rng):
    t = tl()
    b1 = bowl_loop(57, rng)                                                               # A3
    b2 = bowl_loop(64, rng, beat_cycles=(3, 4, 2, 3),
                   partials=((1.0, 0.70), (2.0, 0.18), (2.72, 0.25), (4.10, 0.05)))       # E4 fifth
    bw = rn(b1 + 0.45 * b2)
    return bw * (0.88 + 0.12 * np.sin(TAU * 2.0 * t / LOOP_S + 0.3))

def galaxy_stage0_crystal():
    rng = np.random.default_rng(801)
    bw = _galaxy_bowls(rng) * 0.50 * db(-3.0)                 # bowls drone -3 dB
    halo = pad_sines((69, 73), amps=(0.6, 0.4), harm=((1, 1.0), (2, 0.10)), det_cents=3, rng=rng)
    halo = rn(halo) * 0.12
    return master_loop(bw + halo, 0.75 * bw + halo, reverb_ir(4.6, 4.0, rng, 3200.0), wet=0.36)

def galaxy_stage1_mesh():
    rng = np.random.default_rng(802)
    bw = _galaxy_bowls(rng) * 0.28 * db(-2.0)                 # bowls drone -2 dB
    hp = np.zeros(N, dtype=np.float64)
    up = (69, 73, 76, 78, 81, 78, 76, 73)
    step = LOOP_S / 24.0
    pass_gain = (1.00, 0.86, 0.93)                            # the 8-note figure repeats 3x: vary each pass
    pass_nudge = (0.0, 0.035, -0.025)
    for i in range(24):
        p = i // 8
        at = i * step + 0.10 + pass_nudge[p]
        m = up[i % len(up)]
        place(hp, harp_note(m, 3.4, (0.75 if i % 2 == 0 else 0.55) * pass_gain[p]), at)
        if i % 2 == 1:
            m2 = m - 5 if m - 5 < 70 else m - 12
            place(hp, harp_note(m2, 3.4, 0.42 * pass_gain[p]), at + 0.33)
    hp = rn(hp) * 0.42
    return master_loop(bw + hp, 0.70 * bw + 0.95 * hp, reverb_ir(4.6, 4.0, rng, 3300.0), wet=0.38)

def galaxy_stage2_galaxy():
    rng = np.random.default_rng(803); t = tl()
    chords = ((57, 61, 64, 68, 71), (54, 57, 61, 66, 69), (56, 59, 63, 66, 71))
    st_ = np.zeros(N, dtype=np.float64)
    for j, ms in enumerate(chords):
        v = strings_loop(ms, rng, bright=0.45)
        ph = TAU * (t / LOOP_S - j / 3.0)
        w = np.clip(0.5 + 0.5 * np.cos(ph), 0.0, 1.0) ** 2
        st_ += v * w
    velvet = pad_sines((57, 61, 64, 68, 71), det_cents=6, rng=rng)
    st_ = rn(st_) * 0.44 + rn(velvet) * 0.18             # strings + velvet: untouched
    bw = _galaxy_bowls(rng) * 0.12 * db(-2.0)                 # bowls drone -2 dB
    return master_loop(st_ + bw, st_ + 0.70 * bw, reverb_ir(5.0, 4.4, rng, 3200.0), wet=0.40)

def galaxy_stage3_reform():
    rng = np.random.default_rng(804); t = tl()
    bw = _galaxy_bowls(rng) * 0.34 * db(-2.0)                 # bowls drone -2 dB
    pull = np.zeros(N, dtype=np.float64)
    target = 69.0
    for offset, g in ((0.0, 1.0), (8.0, db(-2.0))):           # second 8 s pull -2 dB (less cloned repeat)
        u = ((t - offset) % LOOP_S) / LOOP_S
        win = np.sin(np.pi * u) ** 2
        wv = np.zeros(N, dtype=np.float64)
        for j, m0 in enumerate((61, 66, 73, 76, 78, 64)):
            mm = m0 + (target + (0.0 if j % 2 == 0 else 7.0) - m0) * smooth(u)
            f = mtof(mm)
            ph = TAU * np.cumsum(f) / RATE
            wv += (0.60 / (1.0 + 0.25 * j)) * (np.sin(ph + j) + 0.30 * np.sin(2.0 * ph + j))
        pull += wv * win * g
    pull = rn(pull) * 0.32
    hp = np.zeros(N, dtype=np.float64)
    for at, m, v in ((1.5, 76, 0.45), (5.5, 73, 0.42), (9.5, 76, 0.40), (13.5, 69, 0.48)):
        place(hp, harp_note(m, 3.6, v, 0.80), at)
    hp = rn(hp) * 0.14
    return master_loop(bw + pull + hp, 0.75 * bw + 0.90 * pull + 0.90 * hp, reverb_ir(4.8, 4.2, rng, 3200.0), wet=0.38)

# ===================================================================== SNAKE WINE (Direction C)
def _snake_hum(rng, shift_bb=0.0):
    t = tl()
    h1 = pad_sines((50, 57, 62, 65, 69), rng=rng, harm=((1, 1.0), (2, 0.16), (3, 0.07), (4, 0.03)), det_cents=5)
    if shift_bb > 0.0:
        h2 = pad_sines((46, 53, 58, 62, 65), rng=rng, det_cents=5)
        w = shift_bb * (0.5 - 0.5 * np.cos(TAU * 1.0 * t / LOOP_S))
        hum = h1 * (1.0 - w) + h2 * w
    else:
        hum = h1
    hum = wow_flutter(hum, cents=4.0, wow_cycles=2, flut_cycles=31)
    hum = fftf(hum, lo=120.0, hi=1350.0, order=2)
    hum += 0.04 * room_tone(rng, 200.0, 1400.0, 2) * float(np.max(np.abs(hum))) * 3.0
    return rn(hum) * (0.92 + 0.08 * np.sin(TAU * 2.0 * t / LOOP_S + 0.5))

def snake_stage0_jar():
    rng = np.random.default_rng(1301)
    hum = _snake_hum(rng, shift_bb=0.0) * 0.48 * db(-3.0)   # Dm9 hum -3 dB
    sh = pad_sines((69, 74), amps=(0.6, 0.4), harm=((1, 1.0), (2, 0.10)), det_cents=4, rng=rng)
    sh = rn(fftf(sh, hi=1800.0, order=2)) * 0.10
    return master_loop(hum + sh, 0.65 * hum + sh, reverb_ir(4.0, 3.4, rng, 2600.0), wet=0.30, lofi=True)

def snake_stage1_drop():
    rng = np.random.default_rng(1302)
    hum = _snake_hum(rng, shift_bb=0.18) * 0.34 * db(-2.0)  # hum -2 dB
    er = np.zeros(N, dtype=np.float64)
    line = ((0.40, 62, 62, 2.5, 0.60), (2.90, 62, 65, 2.4, 0.62), (5.30, 69, 69, 2.3, 0.60),
            (7.70, 69, 70, 2.6, 0.58), (10.40, 67, 65, 2.5, 0.54), (13.00, 65, 62, 2.6, 0.56))
    for at, a, b, d, v in line:                               # bowed line untouched
        place(er, bowed_note(a, b, d, rng, v), at)
    er = rn(fftf(er, lo=180.0, hi=4200.0, order=3)) * 0.40
    return master_loop(hum + er, 0.60 * hum + er, reverb_ir(4.4, 3.8, rng, 2800.0), wet=0.32, lofi=True)

def snake_stage2_swirl():
    rng = np.random.default_rng(1303)
    hum = _snake_hum(rng, shift_bb=0.45) * 0.30 * db(-2.0)  # hum -2 dB
    er = np.zeros(N, dtype=np.float64)
    motif = ((0.20, 74, 74, 1.35, 0.50), (1.55, 72, 70, 1.35, 0.48), (2.90, 69, 69, 1.35, 0.50),
             (4.25, 70, 72, 1.35, 0.46), (5.60, 74, 74, 1.35, 0.50), (6.95, 75, 74, 1.40, 0.46),
             (8.40, 74, 72, 1.35, 0.48), (9.75, 70, 69, 1.35, 0.50), (11.10, 69, 70, 1.35, 0.46),
             (12.45, 72, 74, 1.35, 0.48), (13.80, 75, 74, 1.40, 0.46), (15.10, 72, 74, 1.15, 0.44))
    for k, (at, a, b, d, v) in enumerate(motif):
        vv = v * (0.92 if k >= 6 else 1.0)                     # second half of the circling motif eased ~0.7 dB
        place(er, bowed_note(a, b, d, rng, vv, attack=0.18, release=0.30, glide=0.15), at)
    er = rn(fftf(er, lo=180.0, hi=4200.0, order=3)) * 0.36
    tp = _snake_taps_v3()                                         # wood taps -3 dB, every 4th softened
    return master_loop(hum + er + tp, 0.60 * hum + er + 0.50 * tp, reverb_ir(4.4, 3.8, rng, 2800.0), wet=0.32, lofi=True)

def snake_stage3_leap():
    rng = np.random.default_rng(1304); t = tl()
    hum = _snake_hum(rng, shift_bb=0.20) * 0.34 * db(-2.0)  # hum -2 dB
    er = np.zeros(N, dtype=np.float64)
    rise = ((0.50, 69, 70, 2.0, 0.50), (2.50, 70, 74, 2.1, 0.54), (4.60, 74, 77, 2.2, 0.55),
            (6.80, 77, 81, 2.6, 0.46), (10.00, 74, 72, 2.2, 0.44), (12.40, 69, 65, 2.6, 0.46))
    for at, a, b, d, v in rise:
        place(er, bowed_note(a, b, d, rng, v, attack=0.30, release=0.60), at)
    er = rn(fftf(er, lo=180.0, hi=4200.0, order=3)) * 0.34
    ht = np.zeros(N, dtype=np.float64)
    for m, a in ((86, 0.50), (89, 0.32), (93, 0.20)):
        f = qf(mtof(m))
        if f > 4600: continue
        ht += a * np.sin(TAU * f * t + m) * (0.5 + 0.5 * np.sin(TAU * 2.0 * t / LOOP_S + m))
    ht = rn(ht) * 0.14
    return master_loop(hum + er + ht, 0.60 * hum + er + ht, reverb_ir(4.6, 4.0, rng, 2800.0), wet=0.34, lofi=True)

# ===================================================================== GIANT COUCH (warm, playful, cozy lounge)
def _couch_pad(rng, chord, swell_cycles=2):
    t = tl()
    hum = pad_sines(chord, rng=rng, harm=((1, 1.0), (2, 0.14), (3, 0.05)), det_cents=6)
    hum = wow_flutter(hum, cents=3.0, wow_cycles=2, flut_cycles=23)
    hum = fftf(hum, lo=120.0, hi=1400.0, order=2)
    return rn(hum) * (0.94 + 0.06 * np.sin(TAU * swell_cycles * t / LOOP_S + 0.4))

def _couch_keys(notes, bright=0.8):
    y = np.zeros(N, dtype=np.float64)
    for at, m, d, v in notes:
        place(y, rhodes_note(m, d, v, bright), at)
    return y

def couch_stage0_pretty():
    rng = np.random.default_rng(1501)
    hum = _couch_pad(rng, (53, 57, 60, 64, 67)) * 0.46 * db(-3.0)   # lounge pad -3 dB
    ks = _couch_keys(((0.5, 69, 3.4, 0.45), (0.5, 72, 3.4, 0.35), (4.5, 67, 3.4, 0.42), (4.5, 72, 3.4, 0.32),
                        (8.5, 65, 3.4, 0.44), (8.5, 69, 3.4, 0.34), (12.5, 64, 3.4, 0.42), (12.5, 67, 3.4, 0.32)), 0.7)
    ks = rn(fftf(ks, lo=150.0, hi=3200.0, order=3)) * 0.22
    return master_loop(hum + ks, 0.65 * hum + ks, reverb_ir(4.2, 3.6, rng, 2600.0), wet=0.32)

def couch_stage1_slouch():
    rng = np.random.default_rng(1502)
    hum = _couch_pad(rng, (53, 57, 60, 64, 67), 3) * 0.34 * db(-2.0)  # pad -2 dB
    pl = np.zeros(N, dtype=np.float64)
    line = ((0.3, 72, .55), (1.3, 69, .45), (2.1, 74, .55), (3.3, 72, .45), (4.3, 67, .55), (5.1, 69, .45),
            (6.3, 72, .55), (7.3, 76, .45), (8.3, 74, .55), (9.1, 72, .45), (10.3, 69, .55), (11.3, 67, .45),
            (12.3, 65, .55), (13.1, 67, .45), (14.3, 69, .55), (15.2, 72, .45))
    for k, (at, m, v) in enumerate(line):
        vv = v * (1.0, 0.93, 1.0, 0.90)[k // 4]                # playful plucks: gentle 4-bar accent shape
        place(pl, harp_note(m, 1.6, vv, 0.8), at)
    pl = rn(fftf(pl, lo=180.0, hi=3800.0, order=3)) * 0.30
    tp = _couch_taps_v3()                                         # wood taps -3 dB, every 4th softened
    return master_loop(hum + pl + tp, 0.6 * hum + pl + 0.5 * tp, reverb_ir(4.0, 3.4, rng, 2800.0), wet=0.30)

def couch_stage2_defeat():
    rng = np.random.default_rng(1503)
    hum = _couch_pad(rng, (50, 53, 57, 60, 64), 1) * 0.48 * db(-3.0)  # low sigh pad -3 dB
    ks = _couch_keys(((0.8, 65, 4.2, 0.42), (0.8, 69, 4.2, 0.30), (5.8, 62, 4.2, 0.42), (5.8, 65, 4.2, 0.30),
                        (10.8, 60, 4.4, 0.40), (10.8, 64, 4.4, 0.30)), 0.55)
    ks = rn(fftf(ks, lo=140.0, hi=2600.0, order=3)) * 0.22
    return master_loop(hum + ks, 0.7 * hum + ks, reverb_ir(4.8, 4.2, rng, 2400.0), wet=0.36)

def couch_stage3_climb():
    rng = np.random.default_rng(1504)
    hum = _couch_pad(rng, (53, 57, 60, 64, 67), 2) * 0.38 * db(-2.0)  # pad -2 dB
    ks = _couch_keys(((0.4, 60, 2.2, 0.46), (2.0, 64, 2.2, 0.48), (3.6, 65, 2.2, 0.48), (5.2, 69, 2.2, 0.50),
                        (6.8, 72, 2.4, 0.50), (8.8, 69, 2.2, 0.46), (10.4, 67, 2.2, 0.44), (12.0, 65, 2.2, 0.44),
                        (13.8, 64, 2.4, 0.42)), 0.75)
    ks = rn(fftf(ks, lo=150.0, hi=3200.0, order=3)) * 0.28
    return master_loop(hum + ks, 0.65 * hum + ks, reverb_ir(4.4, 3.8, rng, 2700.0), wet=0.32)

BEDS = {
    'ufo': (ufo_stage0_code, ufo_stage1_liftoff, ufo_stage2_space, ufo_stage3_warp),
    'galaxy': (galaxy_stage0_crystal, galaxy_stage1_mesh, galaxy_stage2_galaxy, galaxy_stage3_reform),
    'snakewine': (snake_stage0_jar, snake_stage1_drop, snake_stage2_swirl, snake_stage3_leap),
    'couch': (couch_stage0_pretty, couch_stage1_slouch, couch_stage2_defeat, couch_stage3_climb),
}

# ---------------------------------------------------------------- press voices (in-key with locked directions)
SCALES = {
    'couch': ([60, 62, 64, 65, 67, 69, 71, 72, 74, 76, 77],          # C / F major (cozy lounge)
              [65, 67, 69, 71, 72, 74, 76, 77, 79, 81, 83]),     # Fmaj9 upper
    'ufo': ([62, 64, 66, 69, 71, 73, 74, 76, 78, 81, 83],            # D Lydian / Dmaj9
            [57, 61, 62, 64, 66, 69, 71, 73, 74, 76, 78]),           # A / Dmaj9 space
    'galaxy': ([57, 59, 61, 64, 66, 69, 71, 73, 76, 78, 81],         # A Lydian
               [61, 63, 64, 66, 68, 69, 71, 73, 75, 76, 81]),        # A Lydian upper
    'snakewine': ([62, 65, 67, 69, 72, 74, 77, 79, 81, 84, 86],      # D minor pentatonic
                  [58, 62, 65, 67, 69, 70, 74, 77, 79, 81, 86]),     # Dm9 / Bbmaj7
}
TIMBRES = {
    'couch': (('felt', 'felt', 'chime'), ('glass', 'glass', 'cbowl')),
    'ufo': (('tpulse', 'tpulse', 'tping'), ('theremin', 'theremin', 'cchime')),
    'galaxy': (('felt', 'felt', 'chime'), ('glass', 'glass', 'cbowl')),
    'snakewine': (('sanshin', 'sanshin', 'koto'), ('guzheng', 'guzheng', 'tbowl')),
}
VISITOR = {
    'couch': (('chime', 81), ('cbowl', 77)),
    'ufo': (('tping', 78), ('cchime', 81)),
    'galaxy': (('chime', 81), ('cbowl', 76)),
    'snakewine': (('bronze', 69), ('tbell', 74)),
}
KEY_OFF = (0, 3, 6)

def _koto_note(f, dur, tau, bright=1.0):
    t = tarr(dur); y = np.zeros_like(t)
    for k, a, d in ((1, 1.0, 1.0), (2, 0.42 * bright, 0.6), (3, 0.22 * bright, 0.4), (4, 0.10 * bright, 0.25)):
        if f * k > 4500: continue
        y += a * np.sin(TAU * f * k * t + 0.2 * k) * np.exp(-t / (tau * d))
    return y * soft_env(t, dur, 0.008, 0.35)

def _bowl_note(f, dur, tau=2.4):
    t = tarr(dur); y = np.zeros_like(t)
    for r, a, d in ((1.0, 1.0, 1.0), (2.0, 0.26, 0.7), (2.71, 0.28, 0.55)):
        if f * r > 4500: continue
        y += a * np.sin(TAU * f * r * t) * np.exp(-t / (tau * d))
    return y * soft_env(t, dur, 0.025, 0.8)

def _glass_note(f, dur, tau=2.2):
    t = tarr(dur); y = np.zeros_like(t)
    for r, a, d in ((1.0, 1.0, 1.0), (2.0, 0.20, 0.65), (3.01, 0.08, 0.45)):
        if f * r > 4500: continue
        y += a * np.sin(TAU * f * r * t) * np.exp(-t / (tau * d))
    return y * soft_env(t, dur, 0.015, 0.6)

def voice(timbre, midi):
    f = mtof(midi)
    if timbre in ('sanshin', 'koto', 'guzheng'): return _koto_note(f, 3.0, 1.3, 0.9 if timbre != 'sanshin' else 0.7)
    if timbre in ('tbowl', 'bronze', 'tbell'): return _bowl_note(f, 4.5, 2.5)
    if timbre in ('felt', 'tpulse'): return rhodes_note(midi, 3.2, 0.9, 0.85)
    if timbre in ('chime', 'tping', 'cchime'): return _glass_note(f, 3.5, 2.0)
    if timbre in ('glass', 'cbowl'): return _bowl_note(f, 4.0, 2.2)
    if timbre == 'theremin':
        t = tarr(2.6)
        ph = TAU * np.cumsum(f * (1.0 + 0.010 * np.sin(TAU * 4.8 * t))) / RATE
        return (np.sin(ph) + 0.14 * np.sin(2.0 * ph)) * soft_env(t, 2.6, 0.18, 0.7)
    return _glass_note(f, 3.0, 1.8)

def note_name(bed, key_i, step, mode):
    return '%s_%d' % (TIMBRES[mode][bed][key_i], SCALES[mode][bed][int(step) + KEY_OFF[key_i]])

def visitor_name(bed, mode):
    return '%s_%d' % VISITOR[mode][bed]

def all_voices(mode):
    out = set()
    for b in (0, 1):
        for k in range(3):
            for s in range(5): out.add(note_name(b, k, s, mode))
        out.add(visitor_name(b, mode))
    return sorted(out)

_VH = {}
def render_voice(name):
    """One press voice: dry + short baked room, band-limited 150 Hz - 3.8 kHz, in one FFT pass."""
    tb, m = name.rsplit('_', 1); y = voice(tb, int(m))
    L = 1 << (len(y) + int(1.2 * RATE) - 1).bit_length()
    H = _VH.get(L)
    if H is None:
        fr = np.fft.rfftfreq(L, 1.0 / RATE)
        bp = (1.0 - 1.0 / np.sqrt(1.0 + (fr / 150.0) ** 4)) / np.sqrt(1.0 + (fr / 3800.0) ** 4)
        H = _VH[L] = bp * (1.0 + 0.22 * np.fft.rfft(reverb_ir(1.2, 1.0, np.random.default_rng(5), 3000.0), L))
    z = np.fft.irfft(np.fft.rfft(y, L) * H, L)[:len(y) + int(0.8 * RATE)]
    z *= np.clip((len(z) - np.arange(len(z))) / (RATE * 0.25), 0.0, 1.0)
    return norm(z) * 0.70

# ---------------------------------------------------------------- K1 flourish + timer-end chime (Dec 22, 2026)
# cue_flourish: K1 short-click, a short rising in-key twiddle in the world's own timbre (~0.5-0.65 s)
# cue_finish:   focus timer done, a warm resolving cadence in the world's key and timbre (~2.0-2.6 s)
# Each note: (start s, midi, length s, velocity, timbre)
CUES = {
    'galaxy': {   # A Lydian: crystalline glass / bowl sparkle
        'flourish': [(0.00, 69, 0.42, 0.70, 'glass'), (0.07, 73, 0.42, 0.72, 'glass'), (0.14, 76, 0.44, 0.76, 'glass'),
                     (0.21, 81, 0.50, 0.85, 'glass'), (0.21, 85, 0.42, 0.35, 'cbowl')],
        'finish':   [(0.00, 69, 1.6, 0.70, 'glass'), (0.28, 73, 1.6, 0.66, 'glass'), (0.56, 76, 1.7, 0.70, 'glass'),
                     (0.90, 81, 1.9, 0.80, 'cbowl'), (0.90, 69, 1.9, 0.45, 'cbowl'), (0.90, 57, 1.9, 0.35, 'cbowl')],
    },
    'snakewine': {   # D minor pentatonic: plucked koto with a soft temple bowl at the end
        'flourish': [(0.00, 62, 0.40, 0.70, 'koto'), (0.065, 65, 0.40, 0.72, 'koto'), (0.13, 69, 0.42, 0.76, 'koto'),
                     (0.195, 74, 0.50, 0.85, 'koto'), (0.26, 77, 0.42, 0.55, 'guzheng')],
        'finish':   [(0.00, 74, 1.3, 0.66, 'koto'), (0.30, 72, 1.3, 0.62, 'koto'), (0.60, 69, 1.4, 0.66, 'koto'),
                     (0.95, 62, 1.9, 0.80, 'tbowl'), (0.95, 69, 1.7, 0.40, 'koto'), (0.95, 65, 1.7, 0.35, 'koto')],
    },
    'ufo': {   # D Lydian: warm terminal Rhodes twiddle with a soft glass ping on top
        'flourish': [(0.00, 74, 0.42, 0.72, 'tpulse'), (0.07, 78, 0.42, 0.74, 'tpulse'), (0.14, 81, 0.44, 0.78, 'tpulse'),
                     (0.21, 85, 0.48, 0.82, 'tpulse'), (0.21, 90, 0.40, 0.30, 'tping')],
        'finish':   [(0.00, 66, 1.6, 0.60, 'theremin'), (0.00, 69, 1.5, 0.62, 'tpulse'), (0.32, 73, 1.5, 0.64, 'tpulse'),
                     (0.64, 76, 1.6, 0.66, 'tpulse'), (1.00, 74, 1.9, 0.80, 'tpulse'), (1.00, 62, 1.9, 0.50, 'tpulse'),
                     (1.00, 69, 1.9, 0.45, 'tpulse'), (1.00, 85, 1.6, 0.28, 'cchime')],
    },
    'couch': {   # F major: cozy felted Rhodes twiddle settling on a warm Fmaj9
        'flourish': [(0.00, 65, 0.42, 0.70, 'felt'), (0.07, 69, 0.42, 0.72, 'felt'), (0.14, 72, 0.44, 0.76, 'felt'),
                     (0.21, 77, 0.50, 0.85, 'felt'), (0.21, 81, 0.40, 0.30, 'chime')],
        'finish':   [(0.00, 69, 1.6, 0.64, 'felt'), (0.30, 72, 1.6, 0.64, 'felt'), (0.60, 76, 1.7, 0.66, 'felt'),
                     (0.95, 77, 1.9, 0.78, 'felt'), (0.95, 65, 1.9, 0.50, 'felt'), (0.95, 72, 1.9, 0.42, 'felt'),
                     (0.95, 64, 1.9, 0.36, 'felt')],
    },
}
CUE_NAMES = ('cue_flourish', 'cue_finish')

def _cue_note(timbre, midi, dur, vel):
    """Cue note in a press-voice timbre, with a soft release so nothing clicks at the end."""
    f = mtof(midi)
    if timbre in ('sanshin', 'koto', 'guzheng'): y = _koto_note(f, dur, min(1.3, dur * 0.55), 0.9)
    elif timbre in ('tbowl', 'cbowl'): y = _bowl_note(f, dur, min(2.2, dur * 0.8))
    elif timbre in ('felt', 'tpulse'): y = rhodes_note(midi, dur, vel, 0.85)
    elif timbre == 'theremin':
        t = tarr(dur)
        ph = TAU * np.cumsum(f * (1.0 + 0.010 * np.sin(TAU * 4.8 * t))) / RATE
        y = (np.sin(ph) + 0.14 * np.sin(2.0 * ph)) * soft_env(t, dur, 0.18, 0.6)
    else: y = _glass_note(f, dur, min(2.0, dur * 0.8))
    n = len(y); rel = int(0.06 * RATE)
    y = np.array(y, dtype=np.float64); y[n - rel:] *= np.linspace(1.0, 0.0, rel) ** 2
    return y * (1.0 if timbre in ('felt', 'tpulse') else vel)

def render_cue(mode, which):
    """Mono cue: notes on a timeline, short baked room, band-limited 150 Hz - 3.8 kHz (Whisplay mono-safe)."""
    notes = CUES[mode][which]
    total = max(at + d for at, _, d, _, _ in notes) + 0.35
    y = np.zeros(int(total * RATE) + 1, dtype=np.float64)
    for at, m, d, v, tb in notes:
        z = _cue_note(tb, m, d, v); i = int(at * RATE)
        y[i:i + len(z)] += z[:len(y) - i]
    L = 1 << (len(y) + int(0.9 * RATE) - 1).bit_length()
    fr = np.fft.rfftfreq(L, 1.0 / RATE)
    bp = (1.0 - 1.0 / np.sqrt(1.0 + (fr / 150.0) ** 4)) / np.sqrt(1.0 + (fr / 3800.0) ** 4)
    wet = 0.18 if which == 'flourish' else 0.26
    H = bp * (1.0 + wet * np.fft.rfft(reverb_ir(0.9, 0.8, np.random.default_rng(7), 3000.0), L))
    z = np.fft.irfft(np.fft.rfft(y, L) * H, L)[:len(y) + int(0.5 * RATE)]
    z *= np.clip((len(z) - np.arange(len(z))) / (RATE * 0.20), 0.0, 1.0)
    na = int(0.004 * RATE); z[:na] *= np.linspace(0.0, 1.0, na)
    return norm(z) * (0.62 if which == 'flourish' else 0.70)


# ---------------------------------------------------------------- build / cache
def to_i16(y): return np.clip(np.round(y * 32767.0), -32767, 32767).astype('<i2')

def _src_hash():
    try:
        with open(os.path.abspath(__file__), 'rb') as f: return hashlib.sha1(f.read()).hexdigest()[:10]
    except Exception:
        return 'nohash'

_MEM = {}
def build(mode, log=None, on_beds=None):
    """-> dict(beds=[4 x int16 arrays], voices={name: int16 array}, secs, cached). Cached in memory and on disk."""
    if mode in _MEM: return _MEM[mode]
    t0 = time.perf_counter()
    cdir = os.environ.get('HEXBOX_SND_CACHE', os.path.join(HERE, 'sndcache'))
    path = None if cdir == 'off' else os.path.join(cdir, '%s-%s-%d.npz' % (mode, _src_hash(), RATE))
    res = None
    if path and os.path.exists(path):
        try:
            z = np.load(path)
            if all('bed%d' % i in z.files for i in range(4)):
                beds = [z['bed%d' % i] for i in range(4)]
                voices = {k[2:]: z[k] for k in z.files if k.startswith('v_')}
                if set(voices) == set(all_voices(mode)) | set(CUE_NAMES) and all(len(b) == N for b in beds):
                    res = dict(beds=beds, voices=voices, cached=True)
        except Exception:
            res = None
        if res and on_beds: on_beds(res['beds'])
    if res is None:
        beds = [to_i16(fn()) for fn in BEDS[mode]]
        if on_beds: on_beds(beds)
        voices = {nm: to_i16(render_voice(nm)) for nm in all_voices(mode)}
        for c in CUE_NAMES: voices[c] = to_i16(render_cue(mode, c[4:]))
        res = dict(beds=beds, voices=voices, cached=False)
        if path:
            try:
                os.makedirs(cdir, exist_ok=True); tmp = path + '.tmp.npz'
                bed_kw = {'bed%d' % i: b for i, b in enumerate(beds)}
                np.savez(tmp, **bed_kw, **{'v_' + k: v for k, v in voices.items()})
                os.replace(tmp, path)
            except Exception as e:
                if log: log('soundscape cache not saved (%s)' % e)
    res['secs'] = time.perf_counter() - t0; _MEM[mode] = res
    if log:
        log('%s soundscapes (%s / %s): 4 stages x %.0f s + %d voices %s in %.2f s' % (
            mode, NAMES[mode][0], NAMES[mode][1], LOOP_S, len(res['voices']),
            'loaded' if res['cached'] else 'rendered', res['secs']))
    return res
