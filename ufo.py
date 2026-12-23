#!/usr/bin/env python3
"""Code -> UFO -> Space mode for the Hexbox (Dec 17, 2026).

Smooth, liquid 4-beat morph with zero flicker, zero strobing, zero twinkling stars, and zero grain:
  Beat 1 (Code, K2 0.00):    Luminous indented code lines, < > and { } brackets, and a soft cursor block.
  Beat 2 (Morph, K2 0.35):   Code lines bend into the glass dome & saucer rim, { } become rim caps, cursor becomes core.
  Beat 3 (Liftoff, K2 0.70): Finished saucer hovers with a translucent lift beam over a glowing curved horizon.
  Beat 4 (Space, K2 1.00):   UFO climbs into deep space above a curved planet limb with nebula arcs, steady stars & trail.

Variants (hold K1 + K2 for 1 s to cycle, or --variant / HEXBOX_UFO_VARIANT):
  A  Code to Space  (default: Palette A Phosphor Emerald; K2 morphs scene & audio, K3 = lift beam/glow + 5 pitch steps)
  B  Mood Dial      (K3 crossfades Palettes A Phosphor Emerald <-> B Amber Terminal <-> C Cyber Cyan & Violet + audio blend)
  C  Focus Launch   (Palette A Phosphor Emerald; focus timer earns 5 calm orbital beacons, 1 per 5 minutes)


Timer-driven story + timer UX (Dec 18, 2026, later iteration), identical in galaxy / snakewine / ufo:
  K1 turn   sound & mood sculptor 0 -> 1 (NO story): crossfades the two beds (bed 0 -> bed 1), sweeps the palette
            through all 3 palettes, wakes glow / ambient energy and the RGB LED (LED tracks the palette).
  Story     0 -> 1 follows the focus timer clock: elapsed / focus length during focus (0 at idle/reset), eases back
            toward 0 through the break, smoothly eased everywhere (reset, mode switch).
  K2 turn   focus duration dial, only while idle/reset (not running and elapsed 0): [5, 10, 15, 20, 25, 30, 45, 60] min,
            default 25, starts idle/ready at 25. Locked once started (running or paused mid-run).
  K2 tap    (release before 0.8 s, 0.35 s post-turn wobble guard)   start (idle or paused) / pause (running)
  K2 hold   (0.8 s or longer)   reset: stops, elapsed 0, back to focus-ready, unlocks the duration, story eases to 0
  K3 turn   software volume 0 -> 1 (default 0.85), on top of --sound-vol.
  K1 / K2 / K3 press   gentle low / middle / high chime (scaled by K3 volume)
  Timer ring   elapsed = gold, remaining = background colour (running or paused mid-run).
  Hold K1+K3 1 s   next mode (galaxy -> snakewine -> ufo -> galaxy).   Hold K1+K2   no-op.   K2+K3   no-op (removed).
  HAT tap   visitor + soft bell.   HAT hold (0.5 s+)   ~4 s reverse fold of the story (timer + K1 untouched).
Simplified controls (Dec 18, 2026), identical in galaxy / snakewine / ufo. Variants A/B/C are retired (--variant is accepted, ignored):
  K1 turn   story 0 -> 1: scrubs the narrative arc; the same position crossfades the two beds (bed 0 -> bed 1), sweeps the
            palette through all 3 palettes, and wakes visuals, glow, motion and sound from rest at 0.
  K2 turn   focus timer dial: presets [0, 5, 10, 15, 20, 25, 30, 45, 60] min, one per detent; 0 = off/paused. Starts at 25.
  K3 turn   software volume 0 -> 1 (default 0.85), on top of --sound-vol.
  K1 / K2 / K3 press   gentle low / middle / high chime (scaled by K3 volume; 0.35 s wobble guard)
  Hold K1+K3 1 s   next mode (galaxy -> snakewine -> ufo -> galaxy)
  Hold K1+K2 1 s   no-op (variants retired)
  Hold K2+K3 1 s   pause / resume the focus timer
  HAT tap   visitor + soft bell.   HAT hold (0.5 s+)   ~4 s reverse fold: the story knob returns to rest.
  Lid closed: fades dark.  Lid open: sunrise.
Hardware controls (identical to galaxy.py / snakewine.py):
  K1        wake / brightness & soundscape volume
  K2        Code -> Morph -> Liftoff -> Space sweep
  K3        beam/glow & pitch steps (A/C) or palette & soundscape mood dial (B)
  K1+K3 1s  cycle mode (galaxy -> snakewine -> ufo -> galaxy)
  K1+K2 1s  cycle variant (A -> B -> C)
  K2+K3 1s  pause / resume focus timer
  HAT tap   soft visitor comet + visitor chime
  HAT hold  ~4 s smooth reverse fold back to Code at rest
"""
import math, os, queue, signal, sys, threading, time
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')
import numpy as np
import pygame
import pygame.gfxdraw

import shapeshifter as SS
import lididle as LI          # Dec 22, 2026: true lid-closed idle
import knobux as KX          # Dec 20, 2026: approved 3-knob layout + subtle UI indicators
import cues as CU            # Dec 22, 2026: K1 story-dial flare + timer finish glow

W, H = 240, 280
STAGE_ROWS = 244
CX, CY, R = 120, 122, 100
RING_R, RING_W = 111, 8
TAU = 2 * math.pi
HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, 'SpaceGrotesk-520.ttf')
FRAME, GOLD, WARM = (0xC9, 0xA4, 0x5C), (0xF1, 0xD7, 0x9A), (232, 214, 176)
LENGTHS = [10, 15, 20, 25, 30, 45, 60]
VARIANTS = ['A', 'B', 'C']

# --- Simplified model (Dec 18, 2026, approved by Ryan): identical knob mapping in galaxy / snakewine / ufo ---
# K1 = story (0..1): scrubs the theme's narrative arc, and the same position drives the equal-power bed crossfade
#      (bed_pos = story), the palette sweep (palette_pos = 2 * story, through all 3 palettes) and the wake from rest.
# K2 = focus timer dial: each detent steps TIMER_PRESETS; 0 = timer off / paused, any other value selects and runs it.
# K3 = software volume (0..1), default VOL_DEFAULT, multiplied on top of the --sound-vol ceiling (never above it).
# Variants A/B/C are retired: --variant is still accepted but no longer changes behaviour or palette.
TIMER_PRESETS = [5, 10, 15, 20, 25, 30, 45, 60]
VOL_DEFAULT = KX.VOL_DEFAULT_NEW   # was 0.85; ~55 % of the safe ceiling leaves room both ways
K2_HOLD_S = 0.8          # K2 held this long = reset; released earlier = tap (start / pause)
STORY_TAU = 1.2          # story easing (seconds): liquid even on reset or mode switch
RETURN_LEN = 0.6         # 3-beat loop-closing return arc length (1.0 -> 1.6 wraps seamlessly to 0.0)
CYCLE_LEN = 1.0 + RETURN_LEN
PAL_CYCLE = 3.0          # 0=Phosphor Emerald, 1=Amber Terminal, 2=Cyber Cyan, 2.5=Hyper-Phosphor Blur -> 3.0==0.0
def story_phase(x): return x % CYCLE_LEN
def story_ret(x):
    p = x % CYCLE_LEN
    return 0.0 if p <= 1.0 else (p - 1.0) / RETURN_LEN
def story_wake(k1):
    p = k1 % CYCLE_LEN
    return p if p <= 1.0 else 1.0 - ss((p - 1.0) / RETURN_LEN)
def palette_pos(k1):
    p = k1 % CYCLE_LEN
    return 2.0 * p if p <= 1.0 else 2.0 + (p - 1.0) / RETURN_LEN
def bed_pos(k1):
    p = k1 % CYCLE_LEN
    return p if p <= 1.0 else 1.0 - ss((p - 1.0) / RETURN_LEN)
def ease_mod(cur, tgt, dt, tau, mod):
    d = (tgt - cur + mod * 0.5) % mod - mod * 0.5
    return (cur + d * (1.0 - math.exp(-dt / tau))) % mod
def vol_gain(st): return KX.vol_gain(st)   # K3 software volume x eased mute, never above the old ceiling
VARIANT_LABELS = {'A': 'Code to Space', 'B': 'Mood Dial', 'C': 'Focus Launch'}

def hx(h): n = int(h.lstrip('#'), 16); return ((n >> 16) & 255, (n >> 8) & 255, n & 255)
def clamp(x, a=0.0, b=1.0): return a if x < a else (b if x > b else x)
def ss(x): x = clamp(x, 0.0, 1.0); return x * x * (3 - 2 * x)
def lerp(a, b, f): return a + (b - a) * f
def mixc(a, b, f):
    f = clamp(f, 0.0, 1.0)
    return (int(a[0] + (b[0] - a[0]) * f), int(a[1] + (b[1] - a[1]) * f), int(a[2] + (b[2] - a[2]) * f))
def ease(cur, tgt, dt, tau): return tgt + (cur - tgt) * math.exp(-dt / tau)

# ------------------------------------------------------------------ OKLab palette crossfade LUTs (A <-> B <-> C)
def _lin(c): c = np.asarray(c, float) / 255.0; return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
def _gam(c): c = np.clip(c, 0, 1); return np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055) * 255
def to_ok(rgb):
    r, g, b = _lin(rgb)[..., 0], _lin(rgb)[..., 1], _lin(rgb)[..., 2]
    l = np.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    m = np.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    s = np.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    return np.stack([0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
                     1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
                     0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s], -1)
def from_ok(o):
    L, a, b = o[..., 0], o[..., 1], o[..., 2]
    l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    rgb = np.stack([+4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
                    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
                    -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s], -1)
    return np.clip(np.round(_gam(rgb)), 0, 255).astype(np.uint8)

PAL_NAMES = ['Phosphor Emerald', 'Amber Terminal', 'Cyber Cyan & Violet']
PAL_HEX = [
    dict(bg='#060D14', neb='#102938', code='#38F59D', hi='#9BFFCF', accent='#6CE5FF',
         hull='#1B6A52', rim='#5BF7B0', dome='#6CE5FF', star='#D6F6FF', planet='#0E2A3A'),
    dict(bg='#0D0714', neb='#26123B', code='#FFB84D', hi='#FFE09A', accent='#FF7A59',
         hull='#8E5A22', rim='#FFC766', dome='#FFD98A', star='#FFEFD2', planet='#2A1440'),
    dict(bg='#050816', neb='#1A1240', code='#56E0FF', hi='#C7F7FF', accent='#D96BFF',
         hull='#2C4F8C', rim='#7BE8FF', dome='#9FD8FF', star='#E6E9FF', planet='#1B1346'),
    dict(bg='#060B15', neb='#0E2438', code='#6FE8D0', hi='#C7F7FF', accent='#7BE8FF',
         hull='#22607A', rim='#7BE8FF', dome='#6FE8D0', star='#C7F7FF', planet='#0C2236'),
]
NM = 385
def _m_to_w(m):
    m = m % PAL_CYCLE
    if m <= 1.0: f = ss(m); return (1.0 - f, f, 0.0, 0.0)
    if m <= 2.0: f = ss(m - 1.0); return (0.0, 1.0 - f, f, 0.0)
    if m <= 2.5: f = ss((m - 2.0) * 2.0); return (0.0, 0.0, 1.0 - f, f)
    f = ss((m - 2.5) * 2.0); return (f, 0.0, 0.0, 1.0 - f)

def _build_luts():
    ok = [{k: to_ok(np.array(hx(v), float)) for k, v in p.items()} for p in PAL_HEX]
    pals, palw = [], []
    for i in range(NM):
        m = PAL_CYCLE * i / (NM - 1)
        w = _m_to_w(m); palw.append(w)
        p = {}
        for k in PAL_HEX[0]:
            o = w[0] * ok[0][k] + w[1] * ok[1][k] + w[2] * ok[2][k] + w[3] * ok[3][k]
            p[k] = tuple(int(v) for v in from_ok(o))
        p['out'] = mixc(p['bg'], (0, 0, 0), .35)
        p['lift'] = mixc(p['bg'], p['neb'], .85)
        pals.append(p)
    return pals, palw

PALS, PALW = _build_luts()
def midx(m): return int(round((m % PAL_CYCLE) / PAL_CYCLE * (NM - 1))) % (NM - 1)

# ------------------------------------------------------------------ geometry helpers
def _bez_pts(p0, p1, p2, p3, n=18):
    t = np.linspace(0.0, 1.0, n)
    mt = 1.0 - t
    x = mt**3 * p0[0] + 3 * mt**2 * t * p1[0] + 3 * mt * t**2 * p2[0] + t**3 * p3[0]
    y = mt**3 * p0[1] + 3 * mt**2 * t * p1[1] + 3 * mt * t**2 * p2[1] + t**3 * p3[1]
    return list(zip(x.tolist(), y.tolist()))

def _earc_pts(cx, cy, rx, ry, a0, a1, n=28):
    a = np.linspace(math.radians(a0), math.radians(a1), n)
    return list(zip((cx + rx * np.cos(a)).tolist(), (cy + ry * np.sin(a)).tolist()))

def _brace_pts(x, y, h=14.0, w=5.6, left=True):
    q = h / 2.0
    s = 1.0 if left else -1.0
    pts = [
        (x + s * .42 * w, y - q),
        (x - s * .14 * w, y - .88 * q),
        (x - s * .22 * w, y - .50 * q),
        (x - s * .34 * w, y - .16 * q),
        (x - s * .92 * w, y),
        (x - s * .34 * w, y + .16 * q),
        (x - s * .22 * w, y + .50 * q),
        (x - s * .14 * w, y + .88 * q),
        (x + s * .42 * w, y + q),
    ]
    return pts

def _angle_pts(x, y, h=11.0, w=5.2, left=True):
    if left: return [(x + w / 2, y - h / 2), (x - w / 2, y), (x + w / 2, y + h / 2)]
    return [(x - w / 2, y - h / 2), (x + w / 2, y), (x - w / 2, y + h / 2)]

def _lerp_pts(a, b, f):
    return [(a[i][0] + (b[i][0] - a[i][0]) * f, a[i][1] + (b[i][1] - a[i][1]) * f) for i in range(len(a))]

def _line_pts(x0, y0, x1, y1, n=18):
    t = np.linspace(0.0, 1.0, n)
    return list(zip((x0 + (x1 - x0) * t).tolist(), (y0 + (y1 - y0) * t).tolist()))

# Deterministic steady stars (no twinkle!) in the circular stage
def _make_stars():
    rng = np.random.default_rng(77)
    out = []
    for _ in range(30):
        ang = rng.uniform(0, TAU)
        rad = math.sqrt(rng.uniform(.18, .92)) * (R - 6)
        x = CX + rad * math.cos(ang); y = CY + rad * math.sin(ang)
        if y > CY + 54: continue   # keep clear of the planet limb
        r = float(rng.choice([1.0, 1.3, 1.6], p=[.55, .32, .13]))
        a = float(rng.uniform(.35, .82))
        out.append((x, y, r, a))
    return out
STARS = _make_stars()

# Fixed rim light angles on the saucer
RIM_ANGLES = (206, 232, 256, 284, 308, 334)

def swell(t_since):
    """Slow liquid button-press swell (~0.35 s rise, ~1.5 s fade): never a flash."""
    if t_since < 0 or t_since > 2.0: return 0.0
    if t_since < .35: return ss(t_since / .35)
    return 1.0 - ss((t_since - .35) / 1.55)

# ------------------------------------------------------------------ Renderer (pygame, ~1-4 ms/frame)
class Renderer:
    def __init__(s):
        s.su = pygame.Surface((W, H), 0, 32)
        s.bgc = {}; s.ovc = {}; s.glc = {}; s.gtint = {}; s.txc = {}
        try: s.fnum = pygame.font.Font(FONT, 34); s.flab = pygame.font.Font(FONT, 19)
        except Exception: s.fnum = pygame.font.Font(None, 40); s.flab = pygame.font.Font(None, 22)
        # Soft radial glow sprite master (128x128)
        n = 128; yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
        d = np.hypot(xx - (n - 1) / 2, yy - (n - 1) / 2) / ((n - 1) / 2)
        g = np.exp(-(d / .42) ** 2) * np.clip(1 - d, 0, 1) ** .6
        a = np.clip(g * 255, 0, 255).astype(np.uint8)
        s.glow_master = pygame.surfarray.make_surface(np.repeat(a.T[:, :, None], 3, 2))
        # Radial backdrop lift master (212x212)
        n2 = 212; yy, xx = np.mgrid[0:n2, 0:n2].astype(np.float32)
        d2 = np.hypot(xx - n2 / 2, yy - n2 / 2)
        la = np.clip(1 - d2 / 105, 0, 1) ** 1.6
        s.lift_master = np.repeat(la.T[:, :, None], 3, 2)
        # Pre-baked soft vertical beam cone sprite (120x140): smooth edges, zero banding
        bw, bh = 120, 140
        by, bx = np.mgrid[0:bh, 0:bw].astype(np.float32)
        yn = by / (bh - 1)
        halfw = 0.08 + 0.42 * yn
        xn = np.abs(bx / (bw - 1) - 0.5) / np.maximum(halfw, 1e-3)
        horiz = np.clip(1.0 - xn, 0.0, 1.0) ** 1.8
        vert = np.clip(1.0 - yn, 0.0, 1.0) ** 1.35 * np.clip(yn / 0.06, 0.0, 1.0)
        ba = np.clip(horiz * vert * 255, 0, 255).astype(np.uint8)
        s.beam_master = pygame.surfarray.make_surface(np.repeat(ba.T[:, :, None], 3, 2))
        s.beam_cache = {}
        # Pre-baked narrow ion trail sprite (44x120)
        tw, th = 44, 120
        ty, tx = np.mgrid[0:th, 0:tw].astype(np.float32)
        tyn = ty / (th - 1)
        thw = 0.14 + 0.30 * tyn
        txn = np.abs(tx / (tw - 1) - 0.5) / np.maximum(thw, 1e-3)
        ta = np.clip((np.clip(1.0 - txn, 0, 1) ** 2.0) * (np.clip(1.0 - tyn, 0, 1) ** 1.6) * np.clip(tyn / 0.05, 0, 1) * 255, 0, 255).astype(np.uint8)
        s.trail_master = pygame.surfarray.make_surface(np.repeat(ta.T[:, :, None], 3, 2))
        s.trail_cache = {}
        threading.Thread(target=s._prewarm, daemon=True).start()

    def _prewarm(s):
        for bi in range(0, NM - 1, 8):
            try: s.bg(bi); s.overlay(bi)
            except Exception: return
            time.sleep(.008)

    def bg(s, bi):
        sf = s.bgc.get(bi)
        if sf is None:
            P = PALS[bi]; sf = pygame.Surface((W, H), 0, 32); sf.fill(P['bg'])
            delta = np.clip(np.array(P['lift'], float) - np.array(P['bg'], float), 0, 255)
            arr = (s.lift_master * delta[None, None, :]).astype(np.uint8)
            sf.blit(pygame.surfarray.make_surface(arr), (CX - 106, CY - 106), special_flags=pygame.BLEND_RGB_ADD)
            s.bgc[bi] = sf
        return sf

    def overlay(s, bi):
        sf = s.ovc.get(bi)
        if sf is None:
            P = PALS[bi]; key = (255, 0, 255)
            sf = pygame.Surface((W, STAGE_ROWS), 0, 32); sf.fill(P['out'])
            pygame.gfxdraw.filled_circle(sf, CX, CY, RING_R + RING_W // 2, P['out'])
            pygame.gfxdraw.aacircle(sf, CX, CY, RING_R + RING_W // 2, P['out'])
            pygame.gfxdraw.filled_circle(sf, CX, CY, RING_R - RING_W // 2, P['out'])
            pygame.gfxdraw.aacircle(sf, CX, CY, RING_R - RING_W // 2, P['out'])
            pygame.gfxdraw.filled_circle(sf, CX, CY, R, key)
            sf.set_colorkey(key)
            s.ovc[bi] = sf
        return sf

    def glow(s, col, a, cen, rad):
        if a <= .01 or rad < 2: return
        r = int(rad); spr = s.glc.get(r)
        if spr is None:
            spr = pygame.transform.smoothscale(s.glow_master, (2 * r, 2 * r)); s.glc[r] = spr
        a = clamp(a, 0, .65); tint = (int(col[0] * a), int(col[1] * a), int(col[2] * a))
        k = (r, tint); t = s.gtint.get(k)
        if t is None:
            t = spr.copy(); t.fill(tint, special_flags=pygame.BLEND_RGB_MULT)
            if len(s.gtint) > 64: s.gtint.clear()
            s.gtint[k] = t
        s.su.blit(t, (int(cen[0]) - r, int(cen[1]) - r), special_flags=pygame.BLEND_RGB_ADD)

    def _blit_tinted(s, master, cache, col, a, rect_xy, size_wh):
        if a <= .01 or size_wh[0] < 4 or size_wh[1] < 4: return
        w, h = int(size_wh[0]), int(size_wh[1])
        a = clamp(a, 0, .85); tint = (int(col[0] * a), int(col[1] * a), int(col[2] * a))
        k = (w // 4, h // 4, tint[0] // 4, tint[1] // 4, tint[2] // 4)
        spr = cache.get(k)
        if spr is None:
            spr = pygame.transform.smoothscale(master, (w, h))
            spr.fill(tint, special_flags=pygame.BLEND_RGB_MULT)
            if len(cache) > 48: cache.clear()
            cache[k] = spr
        s.su.blit(spr, (int(rect_xy[0]), int(rect_xy[1])), special_flags=pygame.BLEND_RGB_ADD)

    def text(s, font, txt, col):
        k = (id(font), txt, col); t = s.txc.get(k)
        if t is None:
            t = font.render(txt, True, col)
            if len(s.txc) > 64: s.txc.clear()
            s.txc[k] = t
        return t

    def line(s, pts, col, w=2, halo=None, hw=0):
        if len(pts) < 2: return
        su = s.su
        if halo is not None and hw > 1:
            pygame.draw.lines(su, halo, False, pts, hw)
        if w <= 1:
            pygame.draw.aalines(su, col, False, pts)
        else:
            pygame.draw.lines(su, col, False, pts, w)
            pygame.draw.aalines(su, col, False, pts)

    def arc(s, frac, col):
        a0 = -math.pi / 2; n = max(2, int(90 * frac) + 1); th = np.linspace(a0, a0 + TAU * frac, n)
        r0, r1 = RING_R - 3, RING_R + 3
        outer = list(zip((CX + r1 * np.cos(th)).tolist(), (CY + r1 * np.sin(th)).tolist()))
        inner = list(zip((CX + r0 * np.cos(th[::-1])).tolist(), (CY + r0 * np.sin(th[::-1])).tolist()))
        pygame.draw.polygon(s.su, col, outer + inner)
        pygame.draw.aalines(s.su, col, False, outer); pygame.draw.aalines(s.su, col, False, inner)

    def _draw_dot(s, x, y, r, col):
        ix, iy, ir = int(round(x)), int(round(y)), max(1, int(round(r)))
        pygame.gfxdraw.filled_circle(s.su, ix, iy, ir, col)
        pygame.gfxdraw.aacircle(s.su, ix, iy, ir, col)

    # ---- one frame ----
    def frame(s, st):
        mi = midx(st.m); P = PALS[mi]; su = s.su; bgc = P['bg']
        bi = ((mi + 4) // 8 * 8) % (NM - 1)
        su.blit(s.bg(bi), (0, 0))

        sun = st.sun(); t = st.t
        mood = story_wake(st.k1)            # K1 = sound & mood: glow / ambient energy (wraps smoothly)
        sp_ = story_phase(st.story)         # cyclic story phase: 0..1 forward, 1..1.6 return arc
        ret = 0.0 if sp_ <= 1.0 else (sp_ - 1.0) / RETURN_LEN
        wake = (.28 + .72 * ss(mood)) * sun
        beam_k3 = 1.0                       # fixed (K3 is volume now)

        # Button press swells (slow liquid glow, never a flash)
        sw_k1 = swell(t - st.press_t['x'])
        sw_k2 = swell(t - st.press_t['y'])
        sw_k3 = swell(t - st.press_t['g'])
        sw_all = max(sw_k1, sw_k2, sw_k3)

        if ret > 0.0:
            # 3-beat return arc (Hyper-Phosphor Blur):
            #   +1 Warp Acceleration (ret 0.00..0.36)
            #   +2 Light-Speed Blur -> Code Ribbons (ret 0.30..0.72)
            #   +3 Code Crystallization (ret 0.66..1.00) -> lands cleanly on Beat 1 Code (story=0)
            t1 = ss(clamp(ret / .36, 0, 1))
            t2 = ss(clamp((ret - .30) / .42, 0, 1))
            t3 = ss(clamp((ret - .66) / .34, 0, 1))
            bob = 2.2 * math.sin(t * 0.9) * (1.0 - t1)
            ux = CX
            uy = lerp(CY - 32.0, CY - 4.0, ss(clamp(ret / .52, 0, 1))) + bob
            halo_c = mixc(bgc, P['code'], .28 * wake)
            warp_cyan = hx('#56E0FF'); warp_hi = hx('#C7F7FF'); warp_mint = hx('#6FE8D0')

            # 1. Deep space backdrop + stars elongating horizontally into luminous speed streaks
            space_vis = 1.0 - ss(clamp((ret - .42) / .32, 0, 1))
            if space_vis > .01:
                s.glow(P['neb'], .45 * space_vis * wake, (CX - 36, CY - 34), 86)
                s.glow(P['accent'], .14 * space_vis * wake, (CX + 32, CY - 18), 72)
                if t1 < .95:
                    orbit = _earc_pts(CX, CY + 2, 92, 56, 200, 340, 36)
                    s.line(orbit, mixc(bgc, P['accent'], .38 * (1.0 - t1) * wake), 1)
                streak_len = 56.0 * t1 * (1.0 - .35 * t2)
                shift_x = (t * 42.0 * t1 + ret * 95.0) % 210.0
                for idx_s, (sx, sy, sr, sa) in enumerate(STARS):
                    scol = mixc(bgc, mixc(P['star'], warp_hi, .5 * t1), sa * space_vis * wake)
                    if streak_len < 1.2:
                        s._draw_dot(sx, sy, sr, scol)
                    else:
                        px = ((sx - (CX - 105) - shift_x * (.65 + .35 * (idx_s % 3) / 2.0)) % 210.0) + (CX - 105)
                        ll = streak_len * (.45 + .55 * sa)
                        s.line([(px, sy), (px + ll, sy)], scol, 1 if sr < 1.5 else 2)

            # Planet limb drops smoothly away below frame in early Beat +1
            p_vis = 1.0 - ss(clamp(ret / .34, 0, 1))
            if p_vis > .02:
                pa = p_vis * wake
                top_y = CY + 74.0 + 62.0 * (1.0 - p_vis)
                Rp = 245.0; pcy = top_y + Rp
                s.glow(P['accent'], .26 * pa, (CX, top_y + 4), 78)
                p_body = mixc(bgc, mixc(P['planet'], P['accent'], .22), pa)
                p_rim = mixc(bgc, mixc(P['accent'], (255, 255, 255), .35), .9 * pa)
                pygame.gfxdraw.filled_circle(su, int(CX), int(pcy), int(Rp), p_body)
                pygame.gfxdraw.aacircle(su, int(CX), int(pcy), int(Rp), p_rim)

            # Vertical ion trail fades out as horizontal warp glow builds
            trail_a = (1.0 - t1) * wake
            if trail_a > .01:
                tw, th = 36, 108
                s._blit_tinted(s.trail_master, s.trail_cache, P['accent'], .58 * trail_a, (ux - tw // 2, uy + 11), (tw, th))
                s._blit_tinted(s.trail_master, s.trail_cache, P['hi'], .38 * trail_a, (ux - tw // 3, uy + 11), (tw * 2 // 3, int(th * .72)))

            # Ambient core glow
            s.glow(mixc(P['code'], warp_cyan, .5 * t1 * (1.0 - t3)), (.32 - .16 * t3 + .22 * sw_all) * wake, (ux, uy), int(62 + 16 * t1 * (1.0 - t3) + 18 * sw_all))

            # Horizontal warp engine streaks behind accelerating saucer (Beat +1 -> early +2)
            warp_a = math.sin(math.pi * ss(clamp(ret / .58, 0, 1))) * wake
            if warp_a > .02:
                for wy_off, wlen, col_w in ((-10, 88, warp_hi), (-2, 118, warp_cyan), (6, 98, warp_mint), (13, 72, warp_hi)):
                    xl = ux - wlen * (.55 + .45 * t1)
                    xr = ux + 44.0 * (1.0 - .4 * t2)
                    s.line([(xl, uy + wy_off), (xr, uy + wy_off)], mixc(bgc, col_w, .65 * warp_a), 2, mixc(bgc, col_w, .22 * warp_a), 5)

            # Accelerating saucer stretches horizontally & dissolves into speed-blur bands (ret 0..0.52)
            hull_a = 1.0 - ss(clamp((ret - .26) / .28, 0, 1))
            if hull_a > .01:
                sc = 0.94
                sx_k = 1.0 + .34 * t1
                sy_k = 1.0 - .26 * t1
                rx, ry_top, ry_bot = 72 * sc * sx_k, 9 * sc * sy_k, 13 * sc * sy_k
                drx, dry = 27 * sc * (1.0 + .22 * t1), 25 * sc * sy_k
                dome_arc = _earc_pts(ux, uy - 6 * sc * sy_k, drx, dry, 180, 360, 26)
                dome_poly = dome_arc + [(ux + drx, uy - 6 * sc * sy_k), (ux - drx, uy - 6 * sc * sy_k)]
                dfill = mixc(bgc, mixc(P['dome'], P['bg'], .35), .80 * hull_a * wake)
                pygame.draw.polygon(su, dfill, dome_poly)
                spec = _earc_pts(ux - 2 * sc, uy - 7 * sc * sy_k, drx * .72, dry * .74, 215, 290, 14)
                s.line(spec, mixc(dfill, P['hi'], .75 * hull_a * wake), 2)
                top_arc = _earc_pts(ux, uy, rx, ry_top, 180, 360, 26)
                bot_arc = _earc_pts(ux, uy + 2 * sc * sy_k, rx * .97, ry_bot, 0, 180, 26)
                hfill = mixc(bgc, P['hull'], .92 * hull_a * wake)
                pygame.draw.polygon(su, hfill, top_arc + bot_arc)
                s.line(top_arc, mixc(bgc, P['rim'], hull_a * wake), 2)
                s.line(bot_arc, mixc(bgc, P['code'], .92 * hull_a * wake), 2)
                s.line(dome_arc, mixc(bgc, P['hi'], .90 * hull_a * wake), 2)
                ring_arc = _earc_pts(ux, uy + 11.5 * sc * sy_k, 20 * sc * sx_k, 4.2 * sc * sy_k, 10, 170, 18)
                s.line(ring_arc, mixc(bgc, P['accent'], .9 * hull_a * wake), 2)
                s.glow(P['hi'], .60 * hull_a * wake, (ux, uy + 13 * sc * sy_k), 24)
                s._draw_dot(ux, uy + 13 * sc * sy_k, 3.2 * sc, mixc(bgc, P['hi'], hull_a * wake))
                for k_r, ang in enumerate(RIM_ANGLES):
                    lx = ux + 65 * sc * sx_k * math.cos(math.radians(ang))
                    ly = uy + 1.0 * sc * sy_k + 5.6 * sc * sy_k * math.sin(math.radians(ang))
                    lc = mixc(bgc, P['accent'] if k_r % 2 else P['hi'], hull_a * wake)
                    s._draw_dot(lx, ly, 2.0 * sc, lc)

            # Beat +2: Light-Speed Blur -> Staggered Code Ribbons (7 horizontal bands contracting to exact Beat 1 rows)
            blur_in = ss(clamp((ret - .26) / .20, 0, 1))
            blur_out = 1.0 - ss(clamp((ret - .72) / .26, 0, 1))
            blur_a = blur_in * blur_out * wake
            if blur_a > .01:
                snap = ss(clamp((ret - .42) / .38, 0, 1))
                bands = (
                    (63,  57, 127, 'hi'),
                    (80,  58,  76, 'hi'),
                    (97,  79, 171, 'code'),
                    (114, 79, 152, 'code'),
                    (131, 79, 136, 'code'),
                    (148, 58,  76, 'hi'),
                    (165, 64, 108, 'code'),
                )
                for bi_row, (by, tx0, tx1, ck) in enumerate(bands):
                    wx0 = lerp(CX - 94 + (bi_row % 3) * 8, tx0, snap)
                    wx1 = lerp(CX + 94 - ((bi_row + 1) % 3) * 10, tx1, snap)
                    bcol = mixc(bgc, mixc(warp_mint, P[ck], snap), blur_a)
                    bhalo = mixc(bgc, mixc(warp_cyan, P['code'], snap), .36 * blur_a)
                    s.line([(wx0, by), (wx1, by)], bcol, 3, bhalo, int(lerp(8, 4, snap)))

            # Beat +3: Code Crystallization (exact Beat 1 code geometry sharpens cleanly into place, landing on story=0)
            crys_a = t3 * wake
            if crys_a > .01:
                s.line(_line_pts(57, 63, 127, 63, 18), mixc(bgc, P['hi'], crys_a), 3, halo_c, 5)
                s.line(_angle_pts(47, 63, 11, 5.2, True), mixc(bgc, P['hi'], .92 * crys_a), 2)
                s.line(_angle_pts(137, 63, 11, 5.2, False), mixc(bgc, P['hi'], .92 * crys_a), 2)
                s.line(_line_pts(79, 97, 171, 97, 22), mixc(bgc, P['code'], crys_a), 3, halo_c, 5)
                s.line(_line_pts(79, 114, 152, 114, 22), mixc(bgc, P['code'], crys_a), 3, halo_c, 5)
                s.line(_line_pts(79, 131, 136, 131, 18), mixc(bgc, mixc(P['code'], P['hi'], .3), .88 * crys_a), 2)
                s.line(_brace_pts(63, 80, 14, 5.6, True), mixc(bgc, P['hi'], .94 * crys_a), 2)
                s.line(_brace_pts(63, 148, 14, 5.6, False), mixc(bgc, P['hi'], .94 * crys_a), 2)
                s.line(_line_pts(64, 165, 108, 165, 16), mixc(bgc, P['code'], .82 * crys_a), 2)
                s.line(_angle_pts(47, 165, 10, 4.8, True), mixc(bgc, P['hi'], .84 * crys_a), 2)
                s.line(_angle_pts(118, 165, 10, 4.8, False), mixc(bgc, P['hi'], .84 * crys_a), 2)
                s.line([(59, 159), (53, 171)], mixc(bgc, P['hi'], crys_a), 2)
                s.line(_angle_pts(156, 114, 10, 4.8, True), mixc(bgc, P['hi'], crys_a), 2)
                s.line(_angle_pts(185, 114, 10, 4.8, False), mixc(bgc, P['hi'], crys_a), 2)
                s.line([(163, 114), (178, 114)], mixc(bgc, P['code'], crys_a), 3)
                cur_breath = .78 + .22 * math.sin(t * 1.4)
                cur_col = mixc(bgc, P['hi'], cur_breath * crys_a)
                pygame.draw.rect(su, cur_col, pygame.Rect(int(146 - 3), int(131 - 4), 6, 8), border_radius=2)

            for v in st.visitors:
                u = (t - v['t0']) / v['dur']
                if 0 <= u <= 1:
                    vx = lerp(v['x0'], v['x1'], ss(u))
                    vy = lerp(v['y0'], v['y1'], ss(u)) - 14 * math.sin(math.pi * u)
                    va = math.sin(math.pi * u) * wake
                    s.glow(P['hi'], .38 * va, (vx, vy), 14)
                    s._draw_dot(vx, vy, 2.5, mixc(bgc, P['hi'], va))
            if sw_all > .01:
                s.glow(P['accent'], .18 * sw_all * wake, (ux, uy), int(28 + 56 * sw_all))
            su.blit(s.overlay(bi), (0, 0))
            tf = st.timer_frac()
            if tf > .003: s.arc(tf, KX.ring_gold(st, GOLD, P['out']))   # ~50 % dimmed while paused (RYA-7)
            pygame.gfxdraw.filled_circle(su, CX, CY - RING_R, 5, mixc(FRAME, (0, 0, 0), .5))
            pygame.gfxdraw.aacircle(su, CX, CY - RING_R, 5, KX.ring_gold(st, GOLD, P['out']))
            su.fill(P['out'], (0, STAGE_ROWS, W, H - STAGE_ROWS))
            mt = s.text(s.fnum, st.minutes_text(), KX.soften_paused(WARM if st.running else mixc(P['out'], WARM, .55), P['out'], st))
            su.blit(mt, (CX - mt.get_width() // 2, 241))
            KX.draw_ui(su, st, P['out'])
            return su

        k1 = sp_                            # forward story arc 0..1 (100% untouched)
        k2 = k1

        # Smooth 4-beat progression from K2 (0..1):
        #   Beat 1 (Code):    k2 = 0.00
        #   Beat 2 (Morph):   k2 = 0.35
        #   Beat 3 (Liftoff): k2 = 0.70
        #   Beat 4 (Space):   k2 = 1.00
        t_morph = ss(clamp(k2 / .36, 0, 1))
        t_lift  = ss(clamp((k2 - .34) / .36, 0, 1))
        t_space = ss(clamp((k2 - .68) / .32, 0, 1))

        # Saucer center smoothly rises across Beats 2 -> 3 -> 4, with gentle liquid hover bob
        bob = 2.2 * math.sin(t * 0.9) * (0.35 * t_morph + 0.65 * t_lift)
        ux = CX
        uy = lerp(CY + 10.0, CY - 14.0, t_lift) + lerp(0.0, -18.0, t_space) + bob

        code_c = mixc(bgc, P['code'], wake)
        hi_c   = mixc(bgc, P['hi'], wake)
        acc_c  = mixc(bgc, P['accent'], wake)
        rim_c  = mixc(bgc, P['rim'], wake)
        dome_c = mixc(bgc, P['dome'], wake)
        hull_c = mixc(bgc, P['hull'], wake)
        halo_c = mixc(bgc, P['code'], .28 * wake)

        # 1. Deep space backdrop elements (Beat 3 -> Beat 4): steady stars, soft nebula arcs, planet limb
        if t_space > .01:
            # Soft nebula glow & delicate orbit arc
            s.glow(P['neb'], .45 * t_space * wake, (CX - 36, CY - 34), 86)
            s.glow(P['accent'], .14 * t_space * wake, (CX + 32, CY - 18), 72)
            orbit = _earc_pts(CX, CY + 2, 92, 56, 200, 340, 36)
            s.line(orbit, mixc(bgc, P['accent'], .38 * t_space * wake), 1)
            # Steady non-twinkling stars
            for sx, sy, sr, sa in STARS:
                sc = mixc(bgc, P['star'], sa * t_space * wake)
                s._draw_dot(sx, sy, sr, sc)
            # Variant C: earned focus orbital beacons (1 per 5 min, max 5)
            if False:                                   # orbital beacons belonged to retired variant C
                nb = st.nbeacons()
                for j in range(nb):
                    ang = math.radians(218 + j * 26)
                    bx = CX + 92 * math.cos(ang); by = CY + 2 + 56 * math.sin(ang)
                    s.glow(P['hi'], .25 * t_space * wake, (bx, by), 10)
                    s._draw_dot(bx, by, 2.2, hi_c)

        # Curved planet horizon (rises in Beat 3, recedes smoothly as planet limb in Beat 4)
        if t_lift > .02:
            pa = t_lift * wake
            top_y = lerp(CY + 96.0, CY + 65.0, t_lift) + lerp(0.0, 9.0, t_space)
            Rp = 245.0
            pcy = top_y + Rp
            # Atmosphere glow along top of horizon
            s.glow(P['accent'], .26 * pa, (CX, top_y + 4), 78)
            # Planet body (filled circle clipped cleanly by stage overlay later)
            p_body = mixc(bgc, mixc(P['planet'], P['accent'], .22), pa)
            p_rim  = mixc(bgc, mixc(P['accent'], (255, 255, 255), .35), .9 * pa)
            pygame.gfxdraw.filled_circle(su, int(CX), int(pcy), int(Rp), p_body)
            pygame.gfxdraw.aacircle(su, int(CX), int(pcy), int(Rp), p_rim)
            # Secondary atmospheric band
            band_pts = _earc_pts(CX, pcy, Rp - 7, Rp - 7, 252, 288, 24)
            s.line(band_pts, mixc(p_body, P['accent'], .35 * pa), 1)

        # 2. Lift beam (Beat 3) smoothly narrowing into ion trail (Beat 4)
        if t_lift > .03:
            beam_a = t_lift * (1.0 - .78 * t_space) * wake * clamp(beam_k3, .5, 1.35)
            if beam_a > .01:
                bw = int(lerp(86, 126, t_lift) * (0.85 + 0.25 * beam_k3))
                bh = int(lerp(62, 100, t_lift))
                s._blit_tinted(s.beam_master, s.beam_cache, P['accent'], .58 * beam_a, (ux - bw // 2, uy + 11), (bw, bh))
                s._blit_tinted(s.beam_master, s.beam_cache, P['hi'], .28 * beam_a, (ux - bw // 3, uy + 11), (bw * 2 // 3, int(bh * .75)))
            trail_a = t_space * wake * clamp(beam_k3, .5, 1.35)
            if trail_a > .01:
                tw = int(26 + 10 * beam_k3)
                th = int(86 + 22 * t_space)
                s._blit_tinted(s.trail_master, s.trail_cache, P['accent'], .58 * trail_a, (ux - tw // 2, uy + 11), (tw, th))
                s._blit_tinted(s.trail_master, s.trail_cache, P['hi'], .38 * trail_a, (ux - tw // 3, uy + 11), (tw * 2 // 3, int(th * .72)))

        # 3. Ambient core glow behind code / saucer
        s.glow(P['code'], (.16 + .16 * t_lift + .22 * sw_all) * wake, (ux, uy), int(58 + 18 * sw_all))

        # 4. Forming & finished saucer hull + glass dome (fades in smoothly from Beat 2 onward)
        hull_a = ss(clamp((t_morph - .25) / .75, 0, 1))
        if hull_a > .01:
            sc = lerp(1.0, .94, t_space)
            rx, ry_top, ry_bot = 72 * sc, 9 * sc, 13 * sc
            drx, dry = 27 * sc, 25 * sc
            # Glass dome translucent fill
            dome_arc = _earc_pts(ux, uy - 6 * sc, drx, dry, 180, 360, 26)
            dome_poly = dome_arc + [(ux + drx, uy - 6 * sc), (ux - drx, uy - 6 * sc)]
            dfill = mixc(bgc, mixc(P['dome'], P['bg'], .35), (.38 + .42 * t_lift) * hull_a * wake)
            pygame.draw.polygon(su, dfill, dome_poly)
            # Dome specular highlight & calm interior cockpit orbs (Beat 3 -> 4)
            if t_lift > .1:
                spec = _earc_pts(ux - 2 * sc, uy - 7 * sc, drx * .72, dry * .74, 215, 290, 14)
                s.line(spec, mixc(dfill, P['hi'], .75 * t_lift * wake), 2)
                for ox in (-9.5, 9.5):
                    s._draw_dot(ux + ox * sc, uy - 15 * sc, 2.6 * sc, mixc(dfill, P['hi'], .55 * t_lift * wake))
            # Saucer body fill
            top_arc = _earc_pts(ux, uy, rx, ry_top, 180, 360, 26)
            bot_arc = _earc_pts(ux, uy + 2 * sc, rx * .97, ry_bot, 0, 180, 26)
            hfill = mixc(bgc, P['hull'], (.48 + .44 * t_lift) * hull_a * wake)
            pygame.draw.polygon(su, hfill, top_arc + bot_arc)
            # Sleek saucer outlines (sharpen in Beat 3 -> 4)
            if t_lift > .05:
                s.line(top_arc, mixc(bgc, P['rim'], t_lift * wake), 2)
                s.line(bot_arc, mixc(bgc, P['code'], .92 * t_lift * wake), 2)
                s.line(dome_arc, mixc(bgc, P['hi'], .90 * t_lift * wake), 2)
                # Underside ring & core emitter
                ring_arc = _earc_pts(ux, uy + 11.5 * sc, 20 * sc, 4.2 * sc, 10, 170, 18)
                s.line(ring_arc, mixc(bgc, P['accent'], .9 * t_lift * wake), 2)
                s.glow(P['hi'], (.42 + .18 * beam_k3 + .22 * sw_k3) * t_lift * wake, (ux, uy + 13 * sc), int(18 + 8 * beam_k3))
                s._draw_dot(ux, uy + 13 * sc, 3.2 * sc, hi_c)
            # Calm steady rim lights (6 lights along the saucer rim — zero blink/strobe)
            rl_a = ss(clamp((t_morph - .55) / .45, 0, 1)) * wake
            if rl_a > .02:
                for k, ang in enumerate(RIM_ANGLES):
                    lx = ux + 65 * sc * math.cos(math.radians(ang))
                    ly = uy + 1.0 * sc + 5.6 * sc * math.sin(math.radians(ang))
                    lc = mixc(bgc, P['accent'] if k % 2 else P['hi'], rl_a)
                    s._draw_dot(lx, ly, 2.0 * sc, lc)
                    if t_lift > .3:
                        s.glow(P['accent'] if k % 2 else P['hi'], .16 * t_lift * rl_a, (lx, ly), 7)

        # 5. Morphing code lines & brackets (Beat 1 Code -> Beat 2 Morph -> smoothly dissolve into Beat 3 Liftoff)
        code_vis = (1.0 - ss(clamp(t_lift / .75, 0, 1))) * wake
        if code_vis > .01:
            # Top row: < ==== == >  bends smoothly into the dome crown & side brackets
            crown_src = _line_pts(57, 63, 127, 63, 18)
            crown_dst = _bez_pts((ux - 25, uy - 12), (ux - 20, uy - 34), (ux + 20, uy - 34), (ux + 25, uy - 12), 18)
            s.line(_lerp_pts(crown_src, crown_dst, t_morph), mixc(bgc, P['hi'], code_vis), 3, halo_c, 5)

            lt_pos = (lerp(47, ux - 31, t_morph), lerp(63, uy - 19, t_morph))
            rt_pos = (lerp(137, ux + 31, t_morph), lerp(63, uy - 19, t_morph))
            s.line(_angle_pts(lt_pos[0], lt_pos[1], 11, 5.2, True), mixc(bgc, P['hi'], .92 * code_vis), 2)
            s.line(_angle_pts(rt_pos[0], rt_pos[1], 11, 5.2, False), mixc(bgc, P['hi'], .92 * code_vis), 2)

            # Row 3 (y=97) -> upper saucer rim arc
            up_src = _line_pts(79, 97, 171, 97, 22)
            up_dst = _earc_pts(ux, uy, 72, 9, 186, 354, 22)
            s.line(_lerp_pts(up_src, up_dst, t_morph), mixc(bgc, mixc(P['code'], P['rim'], t_morph), code_vis), 3, halo_c, 5)

            # Row 4 (y=114) -> lower saucer rim arc
            lo_src = _line_pts(79, 114, 152, 114, 22)
            lo_dst = _earc_pts(ux, uy + 2, 70, 13, 8, 172, 22)
            s.line(_lerp_pts(lo_src, lo_dst, t_morph), mixc(bgc, P['code'], code_vis), 3, halo_c, 5)

            # Row 5 (y=131) -> underside belly arc
            bel_src = _line_pts(79, 131, 136, 131, 18)
            bel_dst = _earc_pts(ux, uy + 3, 44, 11, 24, 156, 18)
            s.line(_lerp_pts(bel_src, bel_dst, t_morph), mixc(bgc, mixc(P['code'], P['hi'], .3), .88 * code_vis), 2)

            # Curly braces { } (y=80 and y=148) -> saucer rim end caps
            lb_pos = (lerp(63, ux - 80, t_morph), lerp(80, uy + 1, t_morph))
            rb_pos = (lerp(63, ux + 80, t_morph), lerp(148, uy + 1, t_morph))
            s.line(_brace_pts(lb_pos[0], lb_pos[1], 14, 5.6, True), mixc(bgc, P['hi'], .94 * code_vis), 2)
            s.line(_brace_pts(rb_pos[0], rb_pos[1], 14, 5.6, False), mixc(bgc, P['hi'], .94 * code_vis), 2)

            # Closing tag row (y=165): < / === > -> lower port brackets & underside arc
            bot_src = _line_pts(64, 165, 108, 165, 16)
            bot_dst = _bez_pts((ux - 24, uy + 29), (ux - 12, uy + 25), (ux + 12, uy + 25), (ux + 24, uy + 29), 16)
            s.line(_lerp_pts(bot_src, bot_dst, t_morph), mixc(bgc, P['code'], .82 * code_vis), 2)
            la2 = (lerp(47, ux - 44, t_morph), lerp(165, uy + 27, t_morph))
            ra2 = (lerp(118, ux + 44, t_morph), lerp(165, uy + 27, t_morph))
            s.line(_angle_pts(la2[0], la2[1], 10, 4.8, True), mixc(bgc, P['hi'], .84 * code_vis), 2)
            s.line(_angle_pts(ra2[0], ra2[1], 10, 4.8, False), mixc(bgc, P['hi'], .84 * code_vis), 2)
            # Slash fades out gently during morph
            if t_morph < .7:
                sl_a = (1.0 - t_morph / .7) * code_vis
                s.line([(59, 159), (53, 171)], mixc(bgc, P['hi'], sl_a), 2)
            # Inner inline < > on row 4 (Beat 1 detail, fades smoothly during morph)
            if t_morph < .65:
                in_a = (1.0 - t_morph / .65) * code_vis
                s.line(_angle_pts(156, 114, 10, 4.8, True), mixc(bgc, P['hi'], in_a), 2)
                s.line(_angle_pts(185, 114, 10, 4.8, False), mixc(bgc, P['hi'], in_a), 2)
                s.line([(163, 114), (178, 114)], mixc(bgc, P['code'], in_a), 3)

            # Soft cursor block -> glides smoothly to underside core light (gentle slow breath, never blinking!)
            cur_x = lerp(146.0, ux, t_morph)
            cur_y = lerp(131.0, uy + 14.0, t_morph)
            cur_breath = .78 + .22 * math.sin(t * 1.4)
            cur_col = mixc(bgc, P['hi'], cur_breath * code_vis)
            s.glow(P['hi'], .28 * cur_breath * code_vis, (cur_x, cur_y), 12)
            pygame.draw.rect(su, cur_col, pygame.Rect(int(cur_x - 3), int(cur_y - 4), 6, 8), border_radius=2)

        # 6. Visitor comets (HAT tap)
        for v in st.visitors:
            u = (t - v['t0']) / v['dur']
            if 0 <= u <= 1:
                vx = lerp(v['x0'], v['x1'], ss(u))
                vy = lerp(v['y0'], v['y1'], ss(u)) - 14 * math.sin(math.pi * u)
                va = math.sin(math.pi * u) * wake
                s.glow(P['hi'], .38 * va, (vx, vy), 14)
                s._draw_dot(vx, vy, 2.5, mixc(bgc, P['hi'], va))

        # 7. Button press liquid ring swell (subtle, calm)
        if sw_all > .01:
            rr = int(28 + 56 * sw_all)
            s.glow(P['accent'], .18 * sw_all * wake, (ux, uy), rr)

        # 8. Gold ring frame + timer progress arc + minutes strip (exact Hexbox chrome)
        su.blit(s.overlay(bi), (0, 0))
        tf = st.timer_frac()
        if tf > .003:
            s.arc(tf, KX.ring_gold(st, GOLD, P['out']))       # elapsed = gold; ~50 % dimmed while paused (RYA-7)
        pygame.gfxdraw.filled_circle(su, CX, CY - RING_R, 5, mixc(FRAME, (0, 0, 0), .5))
        pygame.gfxdraw.aacircle(su, CX, CY - RING_R, 5, KX.ring_gold(st, GOLD, P['out']))

        # Variant / palette label fade-in
        la = 0.0                                            # variants retired: no variant / palette label
        if la > .01:
            ltxt = PAL_NAMES[int(round(clamp(st.m, 0, 2)))]
            lt = s.text(s.flab, ltxt, mixc(P['out'], WARM, la * .85))
            su.blit(lt, (CX - lt.get_width() // 2, 206))

        # Bottom minutes strip
        su.fill(P['out'], (0, STAGE_ROWS, W, H - STAGE_ROWS))
        mt = s.text(s.fnum, st.minutes_text(), KX.soften_paused(WARM if st.running else mixc(P['out'], WARM, .55), P['out'], st))
        su.blit(mt, (CX - mt.get_width() // 2, 241))
        KX.draw_ui(su, st, P['out'])
        return su

# ------------------------------------------------------------------ State
class State(LI.LidFade):
    def __init__(s, variant='A', fade_in=False):
        s.t = 0.0; s.variant = variant
        s.tk1 = s.tk2 = 0.0; s.tk3 = VOL_DEFAULT; s.k1 = s.k2 = 0.0; s.k3 = VOL_DEFAULT   # K1 story, K3 software volume
        s.press_t = {'x': -99.0, 'y': -99.0, 'g': -99.0}
        s.visitors = []; s.label_t = -99.0
        s.lid_init(fade_in)          # lid fade (lididle.LidFade): seamless reversals mid-fade
        s.length = 25; s.elapsed = 0.0; s.running = False; s.phase = 'idle'; s.brk = 0.0; s.brk_len = 5.0
        s.earned_base = 0.0; s.speed = float(os.environ.get('HEXBOX_TIMER_SPEED', '1'))
        s.fold = None; s.events = []; s.story = 0.0; s.timer_story = 0.0
        s.m = s.target_m()

    def sun(s):
        return s.lid_level()         # lid fade level (reverses seamlessly if the lid changes mid-fade)

    def target_m(s):
        return palette_pos(s.k1)        # K1 story 0..1 sweeps palette position 0..2 through all 3 palettes
    def nbeacons(s):
        return 5
        return int(min(5, (s.earned_base + (s.elapsed if s.phase == 'focus' else 0)) // 5))

    def timer_frac(s):
        if s.phase == 'off': return 0.0
        if s.phase == 'break': return 1.0 - clamp(s.brk / s.brk_len, 0, 1)
        return clamp(s.elapsed / max(s.length, 1), 0, 1)

    def minutes_text(s):
        if s.phase == 'off': return '0'
        if s.phase == 'break': return '%d' % max(0, math.ceil(s.brk_len - s.brk - 1e-6))
        return '%d' % max(0, math.ceil(s.length - s.elapsed - 1e-6))

    def label_amt(s):
        u = s.t - s.label_t
        if u < 0 or u > 4.0: return 0.0
        if u < 1.2: return u / 1.2
        if u < 2.8: return 1.0
        return 1.0 - (u - 2.8) / 1.2

    def stage(s):
        p = story_phase(s.story)
        return 0 if p < .35 else (1 if p < .70 else 2)

    def turn(s, k, n):
        if k == 'x': s.tk1 += n / 36.0                        # K1: endless cyclic story + sound/mood dial (no clamp)
        elif k == 'y': s.timer_step((1 if n > 0 else -1) * max(1, abs(int(n))))   # K2: timer preset dial
        else: KX.k3_turn(s, n)                                               # K3: software volume (unmutes if turned up while muted)
    def timer_locked(s):
        """Duration is locked once the timer is started: running, or paused mid-run (elapsed > 0), or on a break."""
        return bool(s.running or s.elapsed > 0 or s.phase == 'break')
    def timer_step(s, d):
        """K2 detent(s): move the focus duration along TIMER_PRESETS. Only while idle/reset (unlocked). Never starts it."""
        if d == 0: return False
        if s.timer_locked(): KX.k2_turn(s, False); return False   # RYA-5: show LOCKED hint
        j = TIMER_PRESETS.index(s.length) if s.length in TIMER_PRESETS else TIMER_PRESETS.index(25)
        j = int(clamp(j + d, 0, len(TIMER_PRESETS) - 1))
        s.length = TIMER_PRESETS[j]; s.phase = 'idle'; s.elapsed = 0.0; s.brk = 0.0
        KX.k2_turn(s, True)                                  # RYA-5: timer preset overlay
        return True
    def set_minutes(s, d): return s.timer_step(d)        # old name kept for compatibility
    def toggle_timer(s):
        """K2 short tap: start (idle or paused) / pause (running)."""
        if s.running: s.running = False; return 'paused'
        if s.phase in ('idle', 'off'):
            if s.length not in TIMER_PRESETS: s.length = 25
            s.phase = 'focus'; s.elapsed = 0.0; s.brk = 0.0; s.earned_base = 0.0
        s.running = True; return 'running'
    def reset_timer(s):
        """K2 hold (>= 0.8 s): stop, elapsed 0, focus-ready idle, duration unlocked, story eases back to K1."""
        s.running = False; s.elapsed = 0.0; s.brk = 0.0; s.phase = 'idle'; s.fold = None; s.timer_story = 0.0
    def story_target(s):
        return s.tk1 + s.timer_story
    def timer_state(s): return (s.length, s.elapsed, s.running, s.phase, s.brk, s.earned_base)
    def load_timer(s, ts, away=0.0):
        s.length, s.elapsed, s.running, s.phase, s.brk, s.earned_base = ts
        if s.phase == 'off': s.phase = 'idle'; s.running = False      # legacy 'off' (timer dial 0) -> idle/ready
        if s.phase == 'break':                                       # RYA-12: legacy break state -> idle/ready
            s.phase = 'idle'; s.running = False; s.elapsed = 0.0; s.brk = 0.0
        if s.length not in TIMER_PRESETS: s.length = 25
        if s.running and away > 0:
            if s.phase == 'focus': s.elapsed = min(s.elapsed + away * s.speed / 60, s.length)
        if s.phase == 'focus': s.timer_story = CYCLE_LEN * clamp(s.elapsed / max(s.length, 1e-6), 0.0, 1.0)
        else: s.timer_story = 0.0
    def start_fold(s):
        base = math.floor(s.story / CYCLE_LEN) * CYCLE_LEN
        s.fold = (s.t, s.story, base)                                 # reverse fold: story eases back to rest (timer, K1 + vol untouched)

    def add_visitor(s):
        left = (len(s.visitors) % 2 == 0)
        y0 = CY - 45 + (len(s.visitors) * 19) % 70
        s.visitors.append(dict(t0=s.t, dur=3.8, x0=CX - 88 if left else CX + 88,
                               x1=CX + 88 if left else CX - 88, y0=y0, y1=y0 - 12))
        s.visitors = [v for v in s.visitors if s.t - v['t0'] <= v['dur'] + 1.0][-4:]

    def step(s, dt):
        s.t += dt
        if s.fold:
            u = (s.t - s.fold[0]) / 4.0; ff = 1 - ss(u)
            tgt = s.fold[2] + (s.fold[1] - s.fold[2]) * ff
            if u >= 1: s.fold = None
            s.story = ease(s.story, tgt, dt, STORY_TAU)
        else:
            s.story = ease(s.story, s.story_target(), dt, STORY_TAU)  # K1 + timer cyclic story, smoothly eased
        s.k1 = ease(s.k1, s.tk1, dt, .45); s.k2 = ease(s.k2, s.tk2, dt, .55); s.k3 = ease(s.k3, s.tk3, dt, .5); KX.tick(s, dt)
        s.m = ease_mod(s.m, s.target_m(), dt, 1.0, PAL_CYCLE)
        if s.running:
            dmin = dt * s.speed / 60.0
            if s.phase == 'focus':
                before = s.elapsed; s.elapsed = min(s.elapsed + dmin, s.length)
                s.timer_story += (s.elapsed - before) / max(s.length, 1e-6) * CYCLE_LEN
                if int(before // 5) != int(s.elapsed // 5) and s.elapsed < s.length: s.events.append('five')
                if s.elapsed >= s.length:
                    s.events.append('done'); s.earned_base += s.length
                    # RYA-12: clean end, no auto-break. Idle, elapsed 0 -> empty ring, duration unlocked.
                    # timer_story stays at a whole CYCLE_LEN (the story already closed its loop) so nothing jumps.
                    s.phase = 'idle'; s.running = False; s.elapsed = 0.0; s.brk = 0.0
                    KX.end_finished(s)                           # RYA-13: hold silence until the user interacts

# ------------------------------------------------------------------ Sound (soundscape.py + subtle K3 hum underneath)
RATE = 22050
LOOP_S = 8.0
NLOOP = int(RATE * LOOP_S)
STEP_MIDI = [45, 48, 50, 52, 55]     # A2 C3 D3 E3 G3 — matches Warm Terminal / Saucer Drift harmony
VOICE_SEMIS = [0, 7, 12, 16, 19]
NOTE_OFFS = [[0, 7, 12], [0, 7, 14], [0, 7, 16]]
try: import soundscape as SC
except Exception: SC = None
SC_MODE = 'ufo'
BED_GAIN = 2.0
HUM_MIX = 0.0            # Dec 22, 2026: legacy hum layer retired (Ryan approved); v3 soundscape beds play alone

def scape_phase(st):
    """4-stage cyclic soundscape coordinate u in [0, 4) driven by live story loop (K1 + focus timer)."""
    return SC.story_to_stage(st.story, CYCLE_LEN) if SC is not None else 0.0

_BUFS = {}
_NOTE_BUFS = {}
def mtof(m): return 440.0 * 2 ** ((m - 69) / 12)
def qf(f): return round(f * LOOP_S) / LOOP_S
TT = None
def _tt():
    global TT
    if TT is None: TT = np.arange(NLOOP) / RATE
    return TT
def _sines(parts):
    t = _tt(); y = np.zeros(NLOOP)
    for f, a in parts: y += a * np.sin(TAU * qf(f) * t)
    return y
def _hp_lp(y, lo=150.0, hi=2600.0):
    n = len(y); fr = np.fft.rfftfreq(n, 1 / RATE)
    return np.fft.irfft(np.fft.rfft(y) / np.sqrt(1 + (fr / hi) ** 4) * (1 - 1 / np.sqrt(1 + (fr / lo) ** 4)), n)
def _i16(y, peak=18000):
    y = y / (np.abs(y).max() + 1e-9) * peak
    return np.clip(y, -32767, 32767).astype('<i2').tobytes()

def make_bank(timbre, midi):
    f0 = mtof(midi); t = _tt()
    H1 = [(2 * f0, .42), (3 * f0, .18), (f0 + .25, .28)]
    core = _hp_lp(_sines([(f0, 1.0)]), hi=1800.0)
    body = _hp_lp(_sines(H1), hi=2200.0)
    am = 1 - .30 * (.5 - .5 * np.cos(TAU * .5 * t))
    beat = _hp_lp(_sines([(1.5 * f0, .55), (f0 + .25, .40)]) * am, hi=2200.0)
    out = [_i16(core), _i16(body), _i16(beat)]
    for i, semi in enumerate(VOICE_SEMIS):
        fv = f0 * 2 ** (semi / 12)
        swl = 1 - .42 * (.5 + .5 * np.cos(TAU * t / LOOP_S + i * 1.3))
        out.append(_i16(_hp_lp(_sines([(fv, 1.0), (2 * fv, .10)]) * swl, hi=2400.0), 14000))
    return out

def make_note(kind, midi):
    dur = 3.2; n = int(RATE * dur); t = np.arange(n) / RATE; f0 = mtof(midi)
    y = np.exp(-t / 1.8) * np.sin(TAU * f0 * t) + .22 * np.exp(-t / .9) * np.sin(TAU * 2 * f0 * t)
    y *= (1 - np.exp(-t / .012)) * np.clip((n - np.arange(n)) / (RATE * .05), 0, 1)
    return _i16(_hp_lp(y, 150, 3200), 20000)

def bank_keys():
    return [('ufo', m) for m in STEP_MIDI]

def note_keys():
    return [('chime', m) for m in (72, 79, 84)]

class Sound:
    NBANK = 4
    def __init__(s, vol, log):
        s.vol = clamp(vol, 0, .3); s.vg = VOL_DEFAULT; s.log = log; s.alive = True; s.ready = False
        pygame.mixer.init(RATE, -16, 1, 4096)   # Dec 22, 2026: 4096-sample buffer (~186 ms at 22050 Hz) so a slow frame cannot starve the audio
        pygame.mixer.set_num_channels(s.NBANK * 8 + 4 + 12)
        pygame.mixer.set_reserved(s.NBANK * 8 + 4)
        s.sc = None; s.sc_beds = None; s.bed_ch = None; s.bed_last = None; s.ph = None; s.vq = []
        s.slots = [None] * s.NBANK; s.cache = {}
        threading.Thread(target=s._build, daemon=True).start()

    def _build(s):
        if SC is not None:
            try:
                r = SC.build(SC_MODE, s.log, on_beds=lambda b: setattr(s, 'sc_beds', b))
                s.sc_beds = r['beds']; s.vq = sorted(r['voices']); s.sc = r
            except Exception as e: s.log('ufo soundscape build failed (%s)' % e)
        t0 = time.perf_counter()
        try:
            if SC is not None and s.sc_beds is not None and HUM_MIX <= 0.0:
                s.ready = True                          # legacy hum muted: skip building its unused loop banks
            else:
                for k in bank_keys():
                    if not s.alive: return
                    if k not in _BUFS: _BUFS[k] = make_bank(*k)
                    if k == ('ufo', STEP_MIDI[2]) or k == bank_keys()[-1]: s.ready = True
            for k in note_keys():
                if not s.alive: return
                if k not in _NOTE_BUFS: _NOTE_BUFS[k] = make_note(*k)
            s.log('ufo sound: %d loop banks + %d notes ready in %.2f s' % (len(_BUFS), len(_NOTE_BUFS), time.perf_counter() - t0))
        except Exception as e: s.log('ufo sound build failed (%s)' % e)

    def close(s):
        s.alive = False
        try: pygame.mixer.stop()
        except Exception: pass
        s.slots = [None] * s.NBANK; s.cache.clear(); s.bed_ch = None; s.bed_last = None

    def _snd(s, key, buf):
        snd = s.cache.get(key)
        if snd is None: snd = pygame.mixer.Sound(buffer=buf); s.cache[key] = snd
        return snd

    def note(s, kind, midi, gain=.8):
        key = (kind, int(midi)); buf = _NOTE_BUFS.get(key)
        if buf is None:
            try: buf = make_note(*key); _NOTE_BUFS[key] = buf
            except Exception: return
        snd = s._snd(('n',) + key, buf)
        ch = pygame.mixer.find_channel()
        if ch: ch.set_volume(clamp(gain * s.vol * 1.5 * s.vg, 0, 1)); ch.play(snd)

    def _slot_for(s, key):
        for sl in s.slots:
            if sl and sl['key'] == key: return sl
        if key not in _BUFS: return None
        free = [i for i, sl in enumerate(s.slots) if sl is None]
        if not free:
            cands = [i for i, sl in enumerate(s.slots) if sl['tgt'] == 0]
            if not cands: return None
            i = min(cands, key=lambda i: s.slots[i]['lv']); s._stop(i)
        else: i = free[0]
        chans = [pygame.mixer.Channel(i * 8 + j) for j in range(8)]
        snds = [s._snd(('b',) + key + (j,), b) for j, b in enumerate(_BUFS[key])]
        for ch, sd in zip(chans, snds): ch.set_volume(0); ch.play(sd, loops=-1)
        s.slots[i] = dict(key=key, chans=chans, lv=0.0, tgt=0.0, last=None); return s.slots[i]

    def _stop(s, i):
        sl = s.slots[i]
        if sl:
            for ch in sl['chans']: ch.stop()
        s.slots[i] = None

    def _voice(s, name, gain):
        buf = s.sc['voices'].get(name) if s.sc else None
        if buf is None: return
        snd = s._snd(('v', name), buf.tobytes())
        ch = pygame.mixer.find_channel()
        if ch: ch.set_volume(clamp(gain * s.vol * 1.5 * s.vg, 0, 1)); ch.play(snd)

    def _blend(s, st):
        return SC.voice_blend(s.ph if s.ph is not None else scape_phase(st))

    def scape(s, st, dt, sun):
        """Four synchronized looping stems; live work is 4 channel volumes (cyclic equal-power xfade x lid x K3 vol)."""
        beds = s.sc_beds
        if beds is None or not s.alive: return
        if s.bed_ch is None:
            s.bed_ch = [pygame.mixer.Channel(s.NBANK * 8 + j) for j in range(len(beds))]
            snds = [s._snd(('sc', j), beds[j].tobytes()) for j in range(len(beds))]
            for ch, sd in zip(s.bed_ch, snds): ch.set_volume(0); ch.play(sd, loops=-1)
        tgt = scape_phase(st)
        s.ph = tgt if s.ph is None else ease_mod(s.ph, tgt, dt, .35, 4.0)
        gains = SC.xfade4(s.ph)
        lv = s.vol * BED_GAIN * sun * vol_gain(st)
        vols = tuple(round(min(1.0, lv * g), 3) for g in gains)
        if vols != s.bed_last:
            for ch, v in zip(s.bed_ch, vols): ch.set_volume(v)
            s.bed_last = vols
        if s.sc and s.vq:
            for nm in s.vq[:4]: s._snd(('v', nm), s.sc['voices'][nm].tobytes())
            del s.vq[:4]


    def update(s, st, dt, sun):
        s.vg = vol_gain(st)                                     # K3 software volume for one-shot notes / voices
        if SC is not None: s.scape(st, dt, sun)
        if not s.ready: return
        if HUM_MIX <= 0.0 and s.sc_beds is not None: return   # legacy hum muted
        # hum bank: fixed middle pitch step (K3 is volume now; variants retired)
        want = {('ufo', STEP_MIDI[2]): 1.0}
        for k, v in want.items():
            if v > .01: s._slot_for(k)
        h = story_wake(st.k1); c = clamp(h / .7, 0, 1); cc = ss(c); g = clamp((h - .7) / .3, 0, 1)
        soft = ss(h / .45); full = ss((h - .4) / .6)
        lv = [0.0] * 8
        lv[0] = soft * .50 * (1 - cc) + cc * (.32 + .50 * soft) * (1 - .30 * g)
        lv[1] = soft * .35 * (1 - cc)                     # harmonics deepen with Y
        lv[2] = full * .42 * (1 - cc)
        nb = st.nbeacons()
        for i in range(5):
            q = ss((g - (.12 + .15 * i)) / .28) if i < nb else 0.0
            lv[3 + i] = q * .26 * (.45 + .55 * soft)
        master = s.vol * vol_gain(st) * 1.05 * sun * (HUM_MIX if s.sc_beds is not None else 1.0)
        for i, sl in enumerate(s.slots):
            if not sl: continue
            sl['tgt'] = want.get(sl['key'], 0.0)
            sl['lv'] = ease(sl['lv'], sl['tgt'], dt, .7)
            if sl['tgt'] == 0 and sl['lv'] < .003: s._stop(i); continue
            vols = tuple(round(min(1.0, lv[j] * sl['lv'] * master), 3) for j in range(8))
            if vols != sl['last']:
                for ch, v in zip(sl['chans'], vols): ch.set_volume(v)
                sl['last'] = vols

    def press_note(s, st, key_i):
        if s.sc:
            step = 2; g = s._blend(st); out = []
            for b in (0, 1):
                if g[b] < .08: continue
                nm = SC.note_name(b, key_i, step, SC_MODE); s._voice(nm, .8 * g[b]); out.append(nm)
            return '+'.join(out)
        step = 2
        m = STEP_MIDI[step] + 12 + NOTE_OFFS[st.stage()][key_i]
        s.note('chime', m, .7); return f'chime {m}'

    def cue(s, name, gain):
        # Dec 22, 2026: K1 flourish ('cue_flourish') / timer-end chime ('cue_finish'); follows K3 volume + mute.
        if s.sc and name in s.sc['voices']: s._voice(name, gain); return name
        return None
    def visitor(s, st):
        if not s.sc: s.note('chime', 84, .5); return
        g = s._blend(st)
        for b in (0, 1):
            if g[b] >= .08: s._voice(SC.visitor_name(b, SC_MODE), .55 * g[b])

# ------------------------------------------------------------------ run
COMBO_WIN = 0.25
HOLD_S = 1.0
MIDTURN_S = 0.35

def run(a, board, spi, ctx=None):
    """Code -> UFO -> Space mode. With ctx (app.run_modes) returns next top-level mode ('galaxy') or None."""
    pygame.init()
    logf = os.path.expanduser('~/hexbox/ufo.log')
    def log(msg):
        line = f'{time.strftime("%Y-%m-%d %H:%M:%S")} {msg}'; print(line, flush=True)
        try:
            with open(logf, 'a') as f: f.write(line + '\n')
        except OSError: pass
    managed = ctx is not None; ctx = ctx if managed else {}
    variant = (ctx.get('ufo_variant') or getattr(a, 'variant', None) or os.environ.get('HEXBOX_UFO_VARIANT') or 'A').upper()
    if variant not in VARIANTS: variant = 'A'
    st = State(variant, fade_in=bool(ctx.get('fade_in')))
    E = ctx.get('engine')
    if E is not None:
        away = time.perf_counter() - ctx.get('away_t', time.perf_counter())
        st.length = E.length; st.running = E.running
        st.elapsed = min(E.elapsed + (away * E.speed / 60 if E.running else 0), E.length); st.speed = E.speed
    gstate = ctx.get('ufo_state')
    if gstate: st.tk1 = st.k1 = gstate[0]; st.m = st.target_m()      # restore this theme's story position only
    # shared across mode switches: focus timer (K2) and software volume (K3)
    if 'timer' in ctx: st.load_timer(ctx['timer'], time.perf_counter() - ctx.get('away_t', time.perf_counter()))
    st.story = st.story_target()
    if 'vol' in ctx: st.tk3 = st.k3 = clamp(ctx['vol'], 0.0, 1.0)
    KX.init_state(st, ctx, 'ufo')
    rnd = Renderer()
    pico = ctx.get('pico') or SS.PicoInput(log)
    snd = None
    if a.sound:
        try: snd = Sound(a.sound_vol, log)
        except Exception as e: log(f'sound off ({e})')
    taps = queue.Queue()
    hat_ok = [False]
    if board:
        try:
            board.on_button_press(lambda: taps.put(('down', time.perf_counter())))
            board.on_button_release(lambda: taps.put(('up', time.perf_counter())))
            hat_ok[0] = True
        except Exception as e: log(f'button callback failed: {e}')
    sim_hat = []
    for part in filter(None, os.environ.get('HEXBOX_SIM_HAT', '').split(',')):
        try: st0, du = (float(x) for x in part.split(':')); sim_hat += [(st0, 'down'), (st0 + du, 'up')]
        except ValueError: pass
    if sim_hat: hat_ok[0] = True
    sim_t0 = time.perf_counter()
    led_cur = [None]
    def led_set(rgb):
        if not board or getattr(a, 'no_led', False): return
        rgb = tuple(int(clamp(v, 0, 60)) for v in rgb)
        if rgb != led_cur[0]:
            try: board.set_rgb(*rgb); led_cur[0] = rgb
            except Exception: pass
    out16 = pygame.Surface((W, H), 0, 16, (0xF800, 0x07E0, 0x001F, 0))
    def to565(img, mf=1.0):
        kd = a.dim * mf
        if kd < 1:
            img = img.copy(); img.fill((int(round(255 * clamp(kd, 0, 1))),) * 3, special_flags=pygame.BLEND_RGB_MULT)
        out16.blit(img, (0, 0))
        return np.frombuffer(out16.get_buffer().raw, '<u2').byteswap().reshape(H, W)
    sys.setswitchinterval(0.0005)
    q = queue.Queue(maxsize=1); send_ms = [0.0]
    def sender():
        while True:
            job = q.get()
            if job is None: break
            s0 = time.perf_counter()
            for xa, ya, xb, yb, buf in job:
                if board: board.draw_image(xa, ya, xb - xa, yb - ya, buf)
                elif spi: spi.writebytes2(buf)
            send_ms[0] += time.perf_counter() - s0
    sth = threading.Thread(target=sender, daemon=True); sth.start()
    snap = [False]
    try: signal.signal(signal.SIGUSR1, lambda *_: snap.__setitem__(0, True))
    except Exception: pass
    log(f'ufo mode started: variant {variant} lcd={"yes" if board else "no"} sound={"yes" if snd else "no"} vol={a.sound_vol} fps={a.fps}')
    shots = os.environ.get('HEXBOX_SHOTS', '')
    shot_dir, shot_ts = (shots.split(':')[0], [float(v) for v in shots.split(':')[1].split(',')]) if shots else ('', [])
    t0 = time.perf_counter(); last = t0; last_report = t0
    n = 0; t_draw = t_conv = t_send = 0.0; late = 0; skipped = 0; dmax = 0.0; evn = 0
    budget = 1 / a.fps if a.fps > 0 else 0; tick = 0; prev_stage = prev_strip = None
    down = {}; combo = None; k1p = None; k3p = None; last_turn = {'x': -99.0, 'y': -99.0, 'g': -99.0}; hat_down = None; hat_folded = False; k2p = None
    phase = ('in', t0) if ctx.get('fade_in') else None; nxt = None; leaving = False
    deadline = ctx.get('deadline') or ((t0 + a.seconds) if a.seconds else None)
    if ctx.get('fade_in') and snd: snd.note('chime', 79, .4)
    KI = {'x': 0, 'y': 1, 'g': 2}
    def ctl(msg): log('ctl: ' + msg)
    lid_idle = LI.LidIdle(board, log, 'ufo')
    try:
        while True:
            now = time.perf_counter()
            if deadline and now >= deadline: break
            dt = min(now - last, .1); last = now
            if lid_idle.idle:                                   # lid shut and dark: do nothing except listen for LID OPEN
                r_ = lid_idle.wait(pico, taps, deadline)
                if r_ == 'stop': break
                if r_ == 'open':
                    lid_idle.wake(st)
                    if snd: snd.note('chime', 72, .45)
                    last = time.perf_counter(); tick = 0; t0 = last
                continue
            for kind, k, val in pico.poll(now):
                evn += 1
                if kind == 'turn':
                    st.turn(k, val); last_turn[k] = now
                    KX.end_release(st)                       # RYA-13: any knob turn brings the sound back
                    if k == 'y': ctl(f'K2 turn {val:+d} -> duration {st.length} min' + (' (locked: timer started)' if st.timer_locked() else ' (idle, ready)'))
                elif kind == 'press':
                    if k == 'y': k2p = dict(t=now, ignore=(now - last_turn['y'] < MIDTURN_S), reset=False, combo=False)
                    down[k] = now
                    others = [o for o in down if o != k]
                    if others:
                        o = max(others, key=lambda z: down[z]); pair = frozenset((k, o))
                        combo = dict(pair=pair, start=now, fired=False)
                        if 'y' in pair and k2p is not None: k2p['combo'] = True
                        if 'x' in pair and k1p is not None: k1p['combo'] = True
                        if 'g' in pair and k3p is not None: k3p['combo'] = True
                        if now - down[o] <= COMBO_WIN: continue
                    if k == 'x': k1p = dict(t=now, ignore=(now - last_turn['x'] < MIDTURN_S), held=False, combo=bool(others))
                    elif k == 'g': k3p = dict(t=now, ignore=(now - last_turn['g'] < MIDTURN_S), combo=bool(others))
                    if now - last_turn[k] < MIDTURN_S: continue
                    st.press_t[k] = st.t
                    if k == 'x':
                        ctl('K1 press (chime on a short release, next scene on hold)')
                    elif k == 'g':
                        ctl('K3 press (mute toggle on a short release; hold does nothing)')
                    else:
                        ctl('K2 press (tap = start/pause, hold = reset)')
                elif kind == 'release':
                    down.pop(k, None)
                    if k == 'y' and k2p is not None:
                        if not k2p['ignore'] and not k2p['reset'] and not k2p['combo'] and now - k2p['t'] < K2_HOLD_S:
                            res = st.toggle_timer(); KX.end_release(st); ctl(f'K2 tap {now - k2p["t"]:.2f}s -> timer {res} {st.elapsed:.2f}/{st.length} ({st.phase})')
                        k2p = None
                    if k == 'x' and k1p is not None:
                        if not k1p['ignore'] and not k1p['held'] and not k1p['combo'] and now - k1p['t'] < KX.K1_HOLD_S:
                            KX.end_release(st)                       # RYA-13
                            nm = snd.cue('cue_flourish', .85) if snd else None
                            CU.trigger_flare(st)
                            ctl(f'K1 click {now - k1p["t"]:.2f}s -> story-dial flourish {nm} + flare')
                        k1p = None
                    if k == 'g' and k3p is not None:
                        if not k3p['ignore'] and not k3p['combo'] and now - k3p['t'] < KX.K3_HOLD_S:
                            KX.end_release(st); mu = KX.k3_click(st); ctl(f'K3 click {now - k3p["t"]:.2f}s -> {"muted" if mu else "unmuted"} (volume {st.tk3:.2f})')
                        else:
                            ctl(f'K3 hold/ignored {now - k3p["t"]:.2f}s -> no-op')
                        k3p = None
                    if combo and k in combo['pair']: combo = None
                elif kind == 'lid':
                    st.lid_set(k == 'open'); ctl(f'lid {k}')
                    if k == 'open' and snd: snd.note('chime', 72, .45)
            if combo and not combo['fired'] and now - combo['start'] >= HOLD_S and not leaving:
                combo['fired'] = True; p = combo['pair']
                if p == frozenset('xg'):
                    leaving = True; phase = ('out', now); ctl('K1+K3 held -> next mode (galaxy)')
                    try: pygame.mixer.fadeout(int(SS.FADE_OUT_S * 1000))
                    except Exception: pass
                elif p == frozenset('xy'):
                    ctl('K1+K2 held -> no-op (variants retired)')
                elif p == frozenset('yg'):
                    ctl('K2+K3 held -> no-op (timer control lives on K2: tap start/pause, hold reset)')
                    if snd: snd.note('chime', 79, .4)
            while sim_hat and now - sim_t0 >= sim_hat[0][0]:
                sk = sim_hat.pop(0); taps.put((sk[1], sim_t0 + sk[0]))
            while not taps.empty():
                bk, bt = taps.get()
                if not hat_ok[0]: st.add_visitor(); continue
                if bk == 'down': hat_down = bt; hat_folded = False
                elif hat_down is not None:
                    held = bt - hat_down; hat_down = None
                    if not hat_folded:
                        st.add_visitor(); ctl(f'HAT tap {held:.2f}s -> visitor comet')
                        if snd: snd.visitor(st)
            if hat_down is not None and not hat_folded and now - hat_down >= SS.HAT_HOLD_S:
                KX.end_release(st); hat_folded = True; st.start_fold(); ctl('HAT hold -> 4 s reverse fold')
                if snd: snd.note('chime', 72, .4)

            if k1p is not None and 'x' in down and not k1p['ignore'] and not k1p['held'] and not k1p['combo'] and now - k1p['t'] >= KX.K1_HOLD_S and not leaving:
                k1p['held'] = True; KX.end_release(st); leaving = True; phase = ('out', now); ctl(f'K1 hold {now - k1p["t"]:.2f}s -> next scene')
                try: pygame.mixer.fadeout(int(SS.FADE_OUT_S * 1000))
                except Exception: pass
            if k2p is not None and 'y' in down and not k2p['ignore'] and not k2p['reset'] and not k2p['combo'] and now - k2p['t'] >= K2_HOLD_S:
                k2p['reset'] = True; st.reset_timer(); KX.end_release(st); ctl(f'K2 hold {now - k2p["t"]:.2f}s -> timer reset (idle, duration {st.length} min unlocked, story -> 0)')
            st.step(dt)
            for ev in st.events:
                if ev == 'five' and snd: snd.note('chime', 84, .35)
                elif ev == 'done':
                    if snd: snd.cue('cue_finish', .9)
                    CU.trigger_finish(st)
                    ctl('timer done -> completion chime + finish glow')
                elif ev == 'back' and snd: snd.note('chime', 72, .4)
            st.events.clear()

            sun = st.sun()
            if snd and not leaving: snd.update(st, dt, sun)
            P = PALS[midx(st.m)]
            led_c = mixc(P['code'], P['accent'], ss(story_wake(st.k1)))
            lk = sun * (.18 + .82 * story_wake(st.k1)) * .22
            led_set((led_c[0] * lk, led_c[1] * lk, led_c[2] * lk))

            mf = 1.0
            mf *= (.04 + .96 * sun) if (st.lid or sun > 0) else 0.0   # lid closed: the whole UFO frame (background too) fades to pure black
            if phase:
                if phase[0] == 'in':
                    mf = ss((now - phase[1]) / SS.FADE_IN_S)
                    if now - phase[1] >= SS.FADE_IN_S: phase = None
                elif phase[0] == 'out':
                    mf = 1.0 - ss((now - phase[1]) / SS.FADE_OUT_S)
                    if now - phase[1] >= SS.FADE_OUT_S: nxt = 'galaxy'; break

            td0 = time.perf_counter()
            img = rnd.frame(st)
            CU.draw(img, st, PALS[midx(st.m)], CX, CY)   # story-dial flare / timer finish glow (no-op when idle)
            dt_draw = time.perf_counter() - td0; t_draw += dt_draw; dmax = max(dmax, dt_draw)

            if shot_ts and now - t0 >= shot_ts[0]:
                ts_v = shot_ts.pop(0)
                os.makedirs(shot_dir, exist_ok=True)
                pygame.image.save(img, os.path.join(shot_dir, f'ufo-{ts_v:05.1f}s.png'))
            if snap[0]:
                snap[0] = False
                try: pygame.image.save(img, '/tmp/hexbox-ufo-snap.png')
                except Exception: pass

            tc0 = time.perf_counter()
            if board or spi:
                arr = to565(img, mf)
                st_b = arr[:STAGE_ROWS].tobytes(); sp_b = arr[STAGE_ROWS:].tobytes()
                jobs = []
                if st_b != prev_stage: jobs.append((0, 0, W, STAGE_ROWS, st_b)); prev_stage = st_b
                if sp_b != prev_strip: jobs.append((0, STAGE_ROWS, W, H, sp_b)); prev_strip = sp_b
                t_conv += time.perf_counter() - tc0
                if jobs:
                    ts0 = time.perf_counter()
                    try: q.put(jobs, timeout=.05)
                    except queue.Full: pass
                    t_send += time.perf_counter() - ts0
                else: skipped += 1
            else:
                t_conv += time.perf_counter() - tc0
            n += 1
            if not st.lid and sun <= 0.0 and not lid_idle.idle and not leaving:   # fade reached pure black, lid still shut
                lid_idle.enter(q, led_set)

            if now - last_report >= 5.0 and n:
                fps = n / (now - last_report)
                log(f'ufo {fps:5.1f} fps  draw {1000 * t_draw / n:4.1f} ms (max {1000 * dmax:4.1f})  conv {1000 * t_conv / n:4.1f} ms  '
                    f'send {1000 * send_ms[0] / n:5.1f} ms (wait {1000 * t_send / n:4.1f})  late {late}  same {skipped}  '
                    f'variant {st.variant} k1 {st.k1:.2f} k2 {st.k2:.2f} k3 {st.k3:.2f} m {st.m:.2f} beacons {st.nbeacons()}  '
                    f'pico {"on" if pico.connected else "off"} ev {evn}  timer {st.phase} {st.elapsed:5.2f}/{st.length}{"" if st.running else " paused"}  '
                    f'sound {"ready" if (snd and snd.ready) else "off"}')
                last_report = time.perf_counter(); n = 0; t_draw = t_conv = t_send = 0.0
                late = skipped = 0; send_ms[0] = 0.0; dmax = 0.0
            if budget:
                tick += 1; due_t = t0 + tick * budget; spare = due_t - time.perf_counter()
                if spare > 0: time.sleep(spare)
                else: late += 1; tick = int((time.perf_counter() - t0) / budget)
    except KeyboardInterrupt: pass
    finally:
        log('ufo mode stopped' + (f' (switching to {nxt})' if nxt else ''))
        try: q.put(None, timeout=1); sth.join(timeout=2)
        except Exception: pass
        if snd: snd.close()
        if managed:
            ctx['ufo_variant'] = st.variant; ctx['ufo_state'] = (st.tk1, st.tk2, st.tk3); ctx['timer'] = st.timer_state(); ctx['vol'] = st.tk3; KX.save_ctx(st, ctx)
            if E is not None and st.phase == 'focus':
                E.length = st.length; E.elapsed = st.elapsed; E.running = st.running
            ctx['away_t'] = time.perf_counter(); ctx['pico'] = pico
            if snd:
                time.sleep(.3); SS.release_mixer([snd])
            if not nxt: led_set((0, 0, 0))
        else:
            pico.close(); led_set((0, 0, 0))
            if snd: SS.release_mixer([snd])
            if board:
                try: board.fill_screen(0); board.set_backlight(0); board.cleanup()
                except Exception: pass
            pygame.quit()
    return nxt
