"""Shapeshifter mode for the Hexbox (--mode shapeshifter). Morph (v1) and heart modes are untouched.

Round 3 concept "Shapeshifter", ported from panel/round3/concepts.py (renderer) and panel/synthesis/pond.py
(The Pond's behaviour model and chrome). ONE bold flat shape in the round stage whose polar radius is a
weighted mix of four corner signatures:
    jungle (top-left)  = a star of many small points      lo-fi (top-right)   = a rounded diamond with fine grooves
    sea (bottom-left)  = a long swell round the rim       dune (bottom-right) = one wide slow dune
The seams between corners are real hybrids, and Home (the centre) resolves to a still circle.
Pond DNA kept: timer ring on the rim (FLOW, 25 min), minutes left, amber night tint, lid-open sunrise,
note ripples (in the shape's own outline), discovery marks for the four seams.

GLOW sharpens / softens the edges AND is a real low-pass on the sound (three pre-filtered pad beds,
crossfaded phase-locked, so in-between GLOW values are a true in-between filter).

    python3 app.py --mode shapeshifter --sound --sound-vol 0.25
        [--no-led] [--dim 1.0] [--fps 30] [--seconds N] [--no-lcd] [--night auto|on|off]

Input: a Pico on /dev/ttyACM* sending 'KNOB1 TURN +1 pos=N', 'KNOB1 PRESS', 'KNOB1 RELEASE', 'LID OPEN', 'LID CLOSED'.
    3-knob layout (Dec 15, 2026):
    knob1 turn DRIFT x, press Wander;  knob2 turn DRIFT y, press Bloom;
    knob3 turn GLOW, tap (press + release, no turn) Home / return to the saved spot,
    knob3 held down + turn = FLOW (timer length, the old knob 4 turn);
    Testing: HEXBOX_SIM_HAT='start:dur,...' simulates HAT button presses.
    HAT button tap = a visitor (bell + soft ring), HAT button hold (>= 0.5 s) = timer start/pause/reset (the old knob 4 press).
    KNOB4 lines are ignored. Testing: HEXBOX_PICO_GLOB overrides '/dev/ttyACM*' (e.g. a pty symlink).
    The reader is non-blocking, scans for the Pico every 2 s and reconnects if it is unplugged / plugged in later.
    With no Pico (or no knob turns for 90 s) a gentle demo drift glides between the corners and seams,
    holding still at each for ~20 s.

Comfort rules: no flicker, strobe, flashes, grain or moving noise; flat tones; slow motion; fixed 30 fps pace.

Crystal mode (Dec 15, 2026, the default): crystal.py supplies a Renderer + Engine subclass; run() drives both modes.
Mode switch: hold K1 + K2 presses together for 1 s -> fade through dark (0.6 s out, 0.7 s in) to the next mode,
crystal -> shapeshifter -> heart -> crystal, with one soft chime. A lone K1/K2 press now fires 0.18 s after the press
(so a chord never also fires Wander or Bloom). app.run_modes() is the mode manager that owns the board and the Pico.

Testing env vars: HEXBOX_SHOTS='dir:t1,t2,..' saves frames as PNG at those times (s);
                  HEXBOX_TIMER_SPEED=60 runs the timer 60x faster (to hear the 5-minute chimes).
"""
import math, os, sys, time, glob, re, threading, queue, random, colorsys
import numpy as np
import pygame
import pygame.gfxdraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import app as v1                       # colours, weights and helpers only (v1 itself is not run)
from app import W, H, BG, GOLD, INK, LRGB, weights_at, clamp, mix, over, smooth

TAU = 2 * math.pi
# ---- geometry (designer: stage r~100, ring 8 px, minutes in a bottom strip) ----
CX, CY, R = 120, 122, 100
RING_R, RING_W = 111, 8
STRIP_Y = 261
STAGE_ROWS = 244                                   # rows 0..243 = stage + ring; 244..279 = minutes strip
CDIR = [(-1, -1), (1, -1), (1, 1), (-1, 1)]        # jungle TL, lo-fi TR, dusk BR, sea BL (screen directions)
PENTA = [0, 2, 4, 7, 9]                            # C major pentatonic
PADS = [[67, 74, 83], [62, 69, 78], [69, 76, 84], [60, 67, 76]]   # re-voiced into 260-1000 Hz (musician)
WARM = (232, 214, 176)
AMBER = (214, 140, 70)
LENGTHS = [5, 10, 15, 25, 45]
TRIM = [1, 1, 0.6, 1]
SEAMS = {'N': (.5, .92), 'E': (.92, .5), 'S': (.5, .08), 'W': (.08, .5)}   # map coords (y up)
FONT = os.path.join(HERE, 'SpaceGrotesk-520.ttf')

def ease(cur, tgt, dt, tau): return tgt + (cur - tgt) * math.exp(-dt / tau)
def eo(u): u = clamp(u, 0, 1); return 1 - (1 - u) ** 3
def to_screen(x, y): s = R * .74; return CX + (x - .5) * 2 * s, CY - (y - .5) * 2 * s
def culled(x, y):     # musician: mute anything under 5 %, never more than 3 beds
    w = list(weights_at(x, y)); o = sorted(range(4), key=lambda i: -w[i])
    w[o[3]] = 0
    w = [v if v >= .05 else 0 for v in w]; s = sum(w) or 1; return [v / s for v in w]
def blend(w):    # weighted hue, kept saturated so the middle of the map never turns to mud
    c = [sum(LRGB[i][j] * w[i] for i in range(4)) / 255 for j in range(3)]
    h, sat, v = colorsys.rgb_to_hsv(*c); r, g, b = colorsys.hsv_to_rgb(h, max(sat, .42), max(v, .72)); return (r * 255, g * 255, b * 255)
def ang(f): return -math.pi / 2 + 2 * math.pi * f
def rim(f, r): a = ang(f); return CX + r * math.cos(a), CY + r * math.sin(a)

# ------------------------------------------------------------------ the form (concepts.py, faithful)
def spike(th, n, p, ph=0.0): return ((1 + np.cos(n * th + ph)) / 2) ** p
TH = np.linspace(0, TAU, 120, endpoint=False); COS, SIN = np.cos(TH), np.sin(TH)      # one angle table, computed once
COS60, SIN60 = COS[::2], SIN[::2]
_C4, _S4 = np.abs(np.cos(TH + math.pi / 4)), np.abs(np.sin(TH + math.pi / 4))
DIAMOND = .90 / (_C4 ** 5 + _S4 ** 5) ** .2                                         # lo-fi base outline (static, cached)
def profile(th, w, glow, t, home=0.0):
    """Polar radius of the morphing form: a weighted mix of 4 corner signatures (interpolate parameters, never stack drawings)."""
    p = .5 + 7.5 * glow                                             # GLOW = edge sharpness (sharp = bright)
    r = np.zeros_like(th)
    if w[0]: r += w[0] * (.80 + (.16 + .14 * glow) * spike(th, 9, p, t * .05))           # jungle: many small points
    if w[1]: r += w[1] * (DIAMOND * (.94 + .07 * spike(th, 16, 1 + 3 * glow)))          # lo-fi: rounded diamond, fine grooves
    if w[2]: r += w[2] * (1 + .20 * np.cos(2 * th) + .09 * np.sin(th) + .03 * np.sin(3 * th + t * .08))   # dusk: one wide slow dune
    if w[3]: r += w[3] * (1 + (.06 + .06 * glow) * np.sin(5 * th + t * .22))            # sea: a long swell round the rim
    return r * (1 - home) + home                                     # Home: everything resolves to a still circle
def poly(cx, cy, rr, cos=COS, sin=SIN): return list(zip((cx + rr * cos).tolist(), (cy + rr * sin).tolist()))
def froll(a, s):   # roll by a fractional number of samples (smooth, no 3-degree jumps)
    n = int(math.floor(s)); f = s - n
    return np.roll(a, n) * (1 - f) + np.roll(a, n + 1) * f

# ------------------------------------------------------------------ behaviour (pond.Engine, plus seams, night, demo)
class Engine:
    def __init__(s, seed=7, x=.1, y=.9, glow=.85, length=25, night_mode='auto'):
        s.rng = random.Random(seed); s.t = 0.0
        s.tx, s.ty, s.x, s.y = x, y, x, y; s.tglow = s.glow = glow; s.tau = .3
        s.length = length; s.elapsed = 0.0; s.running = False; s.speed = 1.0
        s.lid = True; s.lid_t = -100.0
        s.last_touch = -100.0; s.fb = dict(x=-100.0, y=-100.0, g=-100.0, f=-100.0)
        s.wander = False; s.wc = (x, y); s.wt0 = 0.0; s.home = 0.0; s.linger = 0.0; s.away = None
        s.ripples = []; s.audio = []; s.last_ring = -9.0; s.pending = []
        s.chimed = []; s.finish_t = None; s.next_home = 0.0; s.visitor_done = False
        s.fv = dict(x=0.0, y=0.0, g=0.0, f=0.0)
        s.mb_next = None; s.pause_k = 0.0; s.press_t = dict(x=-100.0, y=-100.0, g=-100.0, f=-100.0)
        s.found = set(); s.found_k = {k: 0.0 for k in 'NESW'}
        s.night_mode = night_mode; s.clock_night = s._clock_night(); s.night = 0.0
        s.knob_t = -1e9                      # last real knob turn (demo pauses for 90 s after one)
    def _clock_night(s):
        if s.night_mode == 'on': return 1.0
        if s.night_mode == 'off': return 0.0
        h = time.localtime().tm_hour; return 1.0 if (h >= 22 or h < 6) else 0.0
    # ---------- sound+picture events ----------
    def ring(s, col, x, y, maxr, life, alpha=1.0, inward=False, w=4, delay=0.0, layer=None):
        s.ripples.append(dict(t0=s.t + delay, col=col, x=x, y=y, maxr=maxr, life=life, a=alpha, inward=inward, w=w, layer=layer))
        if len(s.ripples) > 12: s.ripples.pop(0)
    def sound(s, kind, midi=60, gain=1.0, delay=0.0): s.audio.append((s.t + delay, kind, midi, gain))
    def note(s, layer, delay=0.0, force=False):
        top = PADS[layer]; hi = s.y > .55
        cands = [72 + p + (7 if hi else 0) for p in PENTA]
        cands = [m for m in cands if all(min((m - q) % 12, (q - m) % 12) > 1 for q in top[-1:])] or cands
        m = s.rng.choice(cands)
        s.sound(['marimba', 'rhodes', 'glass', 'sonar'][layer], m, 1.0, delay)
        if force or s.t + delay - s.last_ring > .6:
            px, py = to_screen(s.x, s.y); life = 6.2 - 2.0 * s.y
            s.ring(LRGB[layer], px, py, 88 + 18 * s.glow, life, 1.0, delay=delay, layer=layer); s.last_ring = s.t + delay
    # ---------- inputs ----------
    def touch(s, k): s.last_touch = s.t; s.fb[k] = s.t; s.mb_next = None; s.visitor_done = False
    def turn(s, k, n):
        s.knob_t = s.t
        for i in range(abs(n)):
            d = 1 if n > 0 else -1; dl = i * .07
            if k in 'xy':
                if s.wander: s.wander = False
                s.tau = .3; s.away = None
                if k == 'x': s.tx = clamp(s.tx + d / 24, 0, 1); pos = s.tx
                else: s.ty = clamp(s.ty + d / 24, 0, 1); pos = s.ty
                idx = int(round(pos * 10)); m = 67 + PENTA[idx % 5] + 12 * (idx // 5)
                s.sound('pluck', m, .45, dl)
                if i % 2 == 0:
                    px, py = to_screen(s.tx, s.ty); s.ring(WARM, px, py, 26, 1.8, .55, w=4, delay=dl)
            elif k == 'g':
                old = s.tglow; s.tglow = clamp(s.tglow + d / 20, 0, 1)
                if (old - .5) * (s.tglow - .5) <= 0 and old != s.tglow: s.sound('tick', 79, .3, dl)
            elif k == 'f':
                if not s.running and s.elapsed == 0:
                    j = LENGTHS.index(s.length) if s.length in LENGTHS else 3
                    s.length = LENGTHS[clamp(j + d, 0, len(LENGTHS) - 1)]
                else: s.length = max(int(s.elapsed) + 5, s.length + 5 * d)
                s.sound('chime', 72 + PENTA[LENGTHS.index(s.length) % 5] if s.length in LENGTHS else 79, .5, dl)
            s.touch(k)
    def press(s, k):
        s.knob_t = s.t
        if k != 'g' and s.t - s.fb[k] < .6: return False   # ignore a press that lands mid-turn (K3 checks this on its PRESS)
        s.press_t[k] = s.t
        if k == 'x':
            s.wander = not s.wander; s.wc = (s.tx, s.ty); s.wt0 = s.t; s.tau = 2.0
            s.sound('pluck', 79 if s.wander else 72, .5)
        elif k == 'y':
            w = culled(s.x, s.y)
            for j in range(4):
                lay = max(range(4), key=lambda i: w[i] * (1 if j % 2 == 0 else s.rng.random()))
                s.pending.append((s.t + .38 * j, lay))
        elif k == 'g':
            if math.hypot(s.tx - .5, s.ty - .5) > .07: s.away = (s.tx, s.ty); s.tx, s.ty = .5, .5
            elif s.away: s.tx, s.ty = s.away; s.away = None
            s.tau = 1.4; s.wander = False; s.sound('glide', 72, .5)
        elif k == 'f':
            if s.finish_t is not None: s.finish_t = None; s.elapsed = 0; s.chimed = []
            else: s.running = not s.running
            s.sound('pluck', 84 if s.running else 76, .4)
        s.last_touch = s.t; s.mb_next = None
        return True
    def button(s):   # HAT button tap = a visitor
        s.sound('bell', 79, .9); s.ring(WARM, CX, CY, R + 6, 7.0, .8, w=5); s.last_touch = s.t
    def lid_open(s): s.lid = True; s.lid_t = s.t; s.sound('bell', 60, .7, 1.0)
    def lid_close(s): s.lid = False; s.lid_t = s.t; s.sound('exhale', 60, 1.0)
    # ---------- time ----------
    def sun(s):
        if s.lid: return smooth(clamp((s.t - s.lid_t - 1.0) / 5.0, 0, 1))
        return 1 - smooth(clamp((s.t - s.lid_t) / 2.5, 0, 1))
    def step(s, dt):
        s.t += dt; t = s.t
        if s.wander:
            u = (t - s.wt0) * 2 * math.pi / 95
            s.tx = clamp(s.wc[0] + .32 * math.sin(u) * (1 - math.exp(-(t - s.wt0) / 8)), .04, .96)
            s.ty = clamp(s.wc[1] + .26 * math.sin(1.37 * u + .6) * (1 - math.exp(-(t - s.wt0) / 8)), .04, .96)
        for k in s.fv: s.fv[k] = ease(s.fv[k], 1.0 if t - s.fb[k] < 1.3 else 0.0, dt, .22 if t - s.fb[k] < 1.3 else .35)
        s.x = ease(s.x, s.tx, dt, s.tau); s.y = ease(s.y, s.ty, dt, s.tau); s.glow = ease(s.glow, s.tglow, dt, .8)
        s.pause_k = ease(s.pause_k, 1.0 if (s.elapsed > 0 and not s.running and s.finish_t is None) else 0.0, dt, .6)
        if int(t * 2) != int((t - dt) * 2): s.clock_night_tgt = s._clock_night()
        s.clock_night = ease(s.clock_night, getattr(s, 'clock_night_tgt', s.clock_night), dt, 40.0)   # dusk falls over ~2 min
        s.night = max(s.clock_night, clamp((.1 - s.glow) / .1, 0, 1))
        audible = s.lid and t - s.lid_t > 1.0
        still = t - s.last_touch
        lt = 1.0 if (still > 8 and audible) else 0.0
        s.linger = ease(s.linger, lt, dt, 2.0 if lt > s.linger else .35)
        s.home = ease(s.home, 1.0 if math.hypot(s.x - .5, s.y - .5) < .07 else 0.0, dt, 1.2)
        # discovery: the four seams (a hybrid you can't see at either corner)
        for nm, (sx, sy) in SEAMS.items():
            if nm not in s.found and math.hypot(s.x - sx, s.y - sy) < .09 and audible:
                s.found.add(nm); s.sound('glass', 84 + PENTA[len(s.found) % 5], .55)
                fx, fy = {'N': (0, -1), 'E': (1, 0), 'S': (0, 1), 'W': (-1, 0)}[nm]
                s.ring(WARM, CX + fx * (R - 9), CY + fy * (R - 9), 22, 2.6, .7, w=3)
            s.found_k[nm] = ease(s.found_k[nm], 1.0 if nm in s.found else 0.0, dt, .8)
        dens = 1.0
        if s.running:
            s.elapsed += dt * s.speed / 60
            for m in range(5, s.length + 1, 5):
                if s.elapsed >= m and m not in s.chimed:
                    s.chimed.append(m); n = len(s.chimed) - 1
                    s.sound('chime', 72 + PENTA[n % 5] + 12 * (n // 5), .9)
                    s.ring(GOLD, CX, CY, RING_R - 6, 5.0, .9, inward=True, w=5)
            if s.elapsed >= s.length:
                s.running = False; s.finish_t = t; s.elapsed = s.length
                s.sound('finish', 60, 1.0)
                for j in range(len(s.chimed)): s.sound('chime', 72 + PENTA[j % 5] + 12 * (j // 5), .6, 2.5 + .45 * j)
            e = s.elapsed
            dens = .15 if e < 2 else 1.0 - .5 * clamp((e - 2) / 18, 0, 1)
        if audible and s.home < .5:
            w = culled(s.x, s.y)
            for i in range(4):
                rate = (1 / 5.0) * (.35 + .9 * s.y) * w[i] * dens * (1 - .6 * s.linger)
                if w[i] > 0 and s.rng.random() < rate * dt: s.note(i)
        if audible and s.home > .6 and t >= s.next_home:
            s.next_home = t + 9.0; s.sound('home', 60, 1.0); px, py = to_screen(s.x, s.y)
            for i in range(4): s.ring(LRGB[i], px, py, R + 10, 7.0, .9, delay=i * .9, layer=i)
        if s.linger > .35:
            if s.mb_next is None: s.mb_next = [t + .5, t + 2.9, t + 5.3]
            for k, P in enumerate((17.0, 23.0, 29.0)):
                if t >= s.mb_next[k]:
                    s.mb_next[k] += P / 2; m = 84 + [PENTA[(k * 2 + int(t / P)) % 5], PENTA[(k + 3) % 5], PENTA[(k * 3 + 1) % 5]][k]
                    s.sound('musicbox', m, .7 * s.linger)
        if still > 45 and audible and not s.visitor_done: s.visitor_done = True; s.button()
        for p in [p for p in s.pending if p[0] <= t]: s.pending.remove(p); s.note(p[1], force=True)
        s.ripples = [r for r in s.ripples if t - r['t0'] < r['life']]

class Demo:
    """No knobs yet: glide between the corners and seams, holding still at each (lava lamp, not screensaver)."""
    STOPS = [('jungle', .1, .9, .85), ('seam N', .5, .92, .6), ('lo-fi', .9, .9, .55), ('seam E', .92, .5, .45),
             ('dune', .9, .1, .35), ('seam S', .5, .08, .5), ('sea', .1, .1, .6), ('seam W', .08, .5, .75), ('home', .5, .5, .5)]
    HOLD = 20.0
    def __init__(s): s.i = -1; s.next = 0.0; s.on = False
    def step(s, E):
        idle = E.t - E.knob_t > 90
        if not idle: s.on = False; return
        if not s.on: s.on = True; s.next = E.t + 2.0
        if E.t >= s.next:
            s.i = (s.i + 1) % len(s.STOPS); _, x, y, g = s.STOPS[s.i]
            E.wander = False; E.tx, E.ty, E.tglow, E.tau = x, y, g, 2.6; s.next = E.t + s.HOLD
        if E.finish_t is not None and E.t - E.finish_t > 120:      # demo: start a fresh timer after resting
            E.finish_t = None; E.elapsed = 0; E.chimed = []; E.running = True
    def label(s): return s.STOPS[s.i][0] if s.on and s.i >= 0 else '-'

# ------------------------------------------------------------------ renderer (concepts.Shapeshifter + Pond chrome)
class Renderer:
    VOIDC = BG                      # colour outside the stage and behind the minutes (crystal mode: deep indigo-black)
    def __init__(s):
        s.surf = pygame.Surface((W, H), 0, 32)
        s.mask = pygame.Surface((W, H), 0, 32); s.mask.fill(s.VOIDC)
        pygame.draw.circle(s.mask, (255, 0, 255), (CX, CY), R); s.mask.set_colorkey((255, 0, 255))
        fp = FONT if os.path.exists(FONT) else '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
        s.font = pygame.font.Font(fp if os.path.exists(fp) else None, 40)
        s.glyph = {}
        cap = s.font.render('0', True, INK).get_bounding_rect()
        for col_name, col in (('ink', INK), ('gold', GOLD)):
            for ch in '0123456789:':
                a = s.font.render(ch, True, col); g = pygame.Surface((a.get_width(), cap.h)); g.fill(s.VOIDC)
                g.blit(a, (0, -cap.y)); s.glyph[(col_name, ch)] = g
        s.adv = max(s.glyph[('ink', d)].get_width() for d in '0123456789')
    def digits(s, txt, col_name, alpha, cy=STRIP_Y):
        if alpha <= .01: return
        ws = [s.adv if ch != ':' else s.glyph[(col_name, ':')].get_width() for ch in txt]; x = CX - sum(ws) / 2
        for ch, wd in zip(txt, ws):
            g = s.glyph[(col_name, ch)]; g.set_alpha(int(255 * clamp(alpha, 0, 1)))
            s.surf.blit(g, (x + (wd - g.get_width()) / 2, cy - g.get_height() / 2)); x += wd
    def arc(s, col, r, f0, f1, w):
        if f1 - f0 < 1e-4: return
        n = max(3, int((f1 - f0) * 90)); h = w / 2
        out = [rim(f0 + (f1 - f0) * i / n, r + h) for i in range(n + 1)]
        inn = [rim(f0 + (f1 - f0) * i / n, r - h) for i in range(n, -1, -1)]
        pts = out + inn; pygame.gfxdraw.filled_polygon(s.surf, pts, col); pygame.gfxdraw.aapolygon(s.surf, pts, col)
        for f in (f0, f1):
            x, y = rim(f, r); pygame.gfxdraw.filled_circle(s.surf, int(round(x)), int(round(y)), int(h), col)
            pygame.gfxdraw.aacircle(s.surf, int(round(x)), int(round(y)), int(h), col)
    def disc(s, col, x, y, r):
        x, y, r = int(round(x)), int(round(y)), int(round(r))
        if r < 1: return
        pygame.gfxdraw.filled_circle(s.surf, x, y, r, col); pygame.gfxdraw.aacircle(s.surf, x, y, r, col)
    def shores(s, w, k, base):
        for i, (dx, dy) in enumerate(CDIR):
            gx, gy = CX + dx * R * .82, CY + dy * R * .82; b = .6 + .8 * w[i]
            for rr, a in ((44, .10), (30, .17)): s.disc(over(LRGB[i], a * k * b, base), gx, gy, rr)
    def marks(s, E, under, sun):
        # discovery: the 4 seams at the edge midpoints of the map; a found seam leaves a warm mark just inside the rim
        for nm, (fx, fy) in (('N', (0, -1)), ('E', (1, 0)), ('S', (0, 1)), ('W', (-1, 0))):
            f = E.found_k[nm]; x, y = CX + fx * (R - 9), CY + fy * (R - 9)
            s.disc(over(WARM, (.14 + .66 * f) * sun, under), x, y, 2 + 2 * f)
    def frame(s, E):
        su = s.surf; su.fill(BG); t = E.t
        w = culled(E.x, E.y); night = E.night; sun = E.sun()
        c = mix(blend(w), WARM, .5 * E.home); c = mix(c, AMBER, .35 * night)
        k = (.55 + .45 * E.glow) * (1 - .5 * night) * (1 - .3 * E.pause_k)
        if E.finish_t is not None:      # finish: the form exhales once over 8 s, then rests
            u = (t - E.finish_t) / 8; k *= 1 - .35 * math.sin(math.pi * clamp(u, 0, 1))
        k *= sun
        base = over(c, .08 * k); s.disc(base, CX, CY, R + 2); s.shores(w, k, base)
        lift = (1 - sun) * R * 1.1                                     # sunrise: the form rises from below the disc
        cx, cy = CX + (E.x - .5) * 30, CY - (E.y - .5) * 30 + lift     # the form leans toward where you are
        br = 1 + .018 * math.sin(TAU * t / 10)                         # untouched: one slow breath per 10 s, ~1 px
        sc = (50 + 6 * E.y) * br
        pr = profile(TH, w, E.glow, t, E.home); pr60 = pr[::2]         # one profile per frame
        for r_ in E.ripples:
            age = t - r_['t0']
            if age < 0: continue
            u = age / r_['life']; fade = min(1, age / .4)
            if r_['layer'] is not None:                                # note ripples, in the form's own shape
                a = (1 - u) ** 1.6 * .9 * k * r_['a'] * fade * (1 - .4 * night)
                if a < .02: continue
                rr = sc * (1.05 + 1.0 * (1 - (1 - u) ** 3)) * (1.0 if r_['maxr'] < R else 1.25)
                pts = poly(cx, cy, rr * pr60, COS60, SIN60); col = over(LRGB[r_['layer']], a, base)
                pygame.draw.polygon(su, col, pts, 3); pygame.gfxdraw.aapolygon(su, pts, col)
            else:                                                      # pluck / chime / visitor rings (The Pond's)
                a = r_['a'] * fade * (1 - u) ** 1.6 * sun * (.55 + .45 * E.glow) * (1 - .4 * night)
                if a < .02: continue
                rad = (r_['maxr'] - (r_['maxr'] - 30) * eo(u)) if r_['inward'] else 5 + (r_['maxr'] - 5) * eo(u)
                col = over(r_['col'], a, base); ix, iy, ir = int(round(r_['x'])), int(round(r_['y'])), int(round(rad))
                if ir < r_['w'] + 1: continue
                pygame.draw.circle(su, col, (ix, iy), ir, r_['w'])
                pygame.gfxdraw.aacircle(su, ix, iy, ir, col); pygame.gfxdraw.aacircle(su, ix, iy, ir - r_['w'] + 1, col)
        wob = 2 * math.sin(t * .05)
        for f_, sh, col in ((1.0, 0, over(c, .34 * k, base)), (.70, 3, over(c, .58 * k, base)), (.42, -2, over(mix(c, WARM, .35), .86 * k, base))):
            pts = poly(cx, cy, sc * f_ * (pr if sh == 0 else froll(pr, sh + wob)))   # inner layers offset a few samples: depth
            pygame.gfxdraw.filled_polygon(su, pts, col); pygame.gfxdraw.aapolygon(su, pts, col)
        s.disc(over(INK, .9 * (1 - .4 * night) * sun, base), cx, cy, 5)
        if E.home > .05: pygame.draw.circle(su, over(GOLD, .6 * E.home * sun, base), (int(cx), int(cy)), int(sc * 1.12), 4)
        if E.wander: pygame.gfxdraw.aacircle(su, int(cx), int(cy), 9, over(INK, .25 * sun, base))
        s.marks(E, base, sun)
        return s.chrome(E, c, k, night, sun)
    def chrome(s, E, c, k, night, sun):
        """The Pond chrome: mask, rim, timer ring with sunrise trace, chime notes, minutes strip (shared with crystal mode)."""
        su = s.surf; t = E.t; V = s.VOIDC
        def ov(col, a, base=None): return over(col, a, V if base is None else base)
        # ---- chrome (The Pond): mask, rim, timer ring with sunrise trace, chime notes, minutes strip ----
        su.blit(s.mask, (0, 0)); pygame.gfxdraw.aacircle(su, CX, CY, R, ov(c, .08 * k))
        rk = sun * (1 - .5 * night)
        rimsun = clamp((t - E.lid_t - 1.0) / 1.5, 0, 1) if E.lid else rk
        gold = mix(GOLD, AMBER, .5 * night)
        track = ov(gold, .13 * rimsun * (1 - .4 * night))
        if rimsun > .99 or not E.lid:
            pygame.draw.circle(su, track, (CX, CY), RING_R + RING_W // 2, RING_W)
            pygame.gfxdraw.aacircle(su, CX, CY, RING_R + RING_W // 2, track); pygame.gfxdraw.aacircle(su, CX, CY, RING_R - RING_W // 2, track)
        else: s.arc(track, RING_R, 0, smooth(rimsun) * .999, RING_W)
        f = E.elapsed / E.length if E.length else 0
        on = .85 if E.running else (.42 if E.elapsed > 0 else .3)
        if E.finish_t is not None: on = .6 + .15 * math.sin(math.pi * clamp((t - E.finish_t) / 8, 0, 1))
        acol = ov(gold, on * rk)
        if f < .999: s.arc(acol, RING_R, f, .999, RING_W)
        elif E.finish_t is not None: s.arc(acol, RING_R, 0, .999, RING_W)
        if E.elapsed > 0 and f < .999:
            bx, by = rim(f, RING_R); s.disc(ov(gold, .35 * rk), bx, by, 9); s.disc(ov(WARM, .9 * rk), bx, by, 5)
        for m in range(5, E.length + 1, 5):
            if m in E.chimed and m < E.length:
                nx, ny = rim(m / E.length, RING_R); s.disc(ov(WARM, .85 * rk), nx, ny, 3)
        fb = max(E.fv['g'], E.fv['f']); out_a = clamp(1 - 2 * fb, 0, 1); in_a = clamp(2 * fb - 1, 0, 1)
        fbg = in_a if E.fv['g'] >= E.fv['f'] else 0.0; fbf = in_a if E.fv['f'] > E.fv['g'] else 0.0
        strip_a = sun * (1 - .6 * night)
        left = max(0, E.length - E.elapsed); mins = int(math.ceil(left - 1e-6)) if E.elapsed > 0 else E.length
        if E.finish_t is not None:
            n = len(E.chimed); song = t - E.finish_t - 2.5
            for j in range(n):
                lit = clamp((song - .45 * j) / .3, 0, 1); dx = CX + (j - (n - 1) / 2) * 22
                s.disc(ov(WARM, (.25 + .6 * lit) * strip_a), dx, STRIP_Y, 5)
        else:
            s.digits('%d' % mins, 'ink', (.85 if E.running else .5) * strip_a * out_a)
            s.digits('%d' % E.length, 'gold', fbf * strip_a)
            if fbg > .01:
                lv = E.tglow * 5
                for j in range(5):
                    on_ = clamp(lv - j, 0, 1); x0 = CX - 66 + j * 27
                    pygame.draw.rect(su, ov(INK, (.18 + .67 * on_) * fbg * strip_a), (x0, STRIP_Y - 5, 24, 10), border_radius=5)
        return su
    def led(s, E):
        c = mix(blend(culled(E.x, E.y)), WARM, .5 * E.home); c = mix(c, AMBER, .35 * E.night)
        return tuple(int(v * .2 * E.sun() * (1 - .5 * E.night)) for v in c)

# ------------------------------------------------------------------ sound
RATE = 22050
GLOW_LEVELS = (0.0, .5, 1.0)          # three pre-filtered brightness beds: low-pass 600 Hz, 2.5 kHz, 10.8 kHz
BED = 1.1                             # bed level relative to --sound-vol (lowered Dec 15: Ryan asked for quieter)
def lpf_hz(glow): return 600 * 2 ** (glow * 3.6)
_BED_BUFS = None
def _make_beds():
    """The 12 pad beds (4 corners x 3 GLOW low-pass levels) as int16 stereo buffers."""
    loop_s = 12.0; N = int(RATE * loop_s); t = np.arange(N) / RATE; rs = np.random.default_rng(3)
    snap = lambda f: max(1, round(f * loop_s)) / loop_s
    fr = np.fft.rfftfreq(N, 1 / RATE)
    def tone(midi, kind):
        ph = 2 * np.pi * snap(440 * 2 ** ((midi - 69) / 12)) * t
        return np.sin(ph) if kind == 'sine' else 2 / np.pi * np.arcsin(np.sin(ph))
    swell = lambda hz, lvl: lvl * (1 + .6 * np.sin(2 * np.pi * snap(hz) * t))
    def noise(shape):
        spec = np.fft.rfft(rs.standard_normal(N)) * shape(fr); x = np.fft.irfft(spec, N); return x / (np.abs(x).max() + 1e-9)
    lowp = lambda fc: 1 / np.sqrt(1 + (fr / fc) ** 4)
    band = lambda fc, q: 1 / (1 + ((fr - fc) / (fc / q)) ** 2)
    P = PADS
    out = [sum(tone(m, 'sine') * swell(.05 + i * .02, .05 - i * .01) for i, m in enumerate(P[0])) + noise(lambda f: band(5200, .6)) * .05 * (1 + .4 * np.sin(2 * np.pi * snap(.23) * t)),
           sum(tone(m, 'tri') * swell(.06 + i * .013, .04) for i, m in enumerate(P[1])) + noise(lambda f: (f > 3500) * 1.0) * .015,
           sum(tone(m, 'tri') * swell(.04 + i * .011, .05) for i, m in enumerate(P[2])) + noise(lambda f: band(800, 1.2)) * .18 * (1 + .45 * np.sin(2 * np.pi * snap(.07) * t)),
           sum(tone(m, 'sine') * swell(.05 + i * .01, .048) for i, m in enumerate(P[3])) + noise(lambda f: lowp(1000)) * .15 * (1 + .6 * np.sin(2 * np.pi * snap(.11) * t))]
    hp = 1 - 1 / np.sqrt(1 + (fr / 150) ** 4)                   # small-speaker high-pass
    specs = [np.fft.rfft(x) for x in out]; beds = []; peak = 1e-9
    for g in GLOW_LEVELS:
        m = lowp(lpf_hz(g)) * hp; ys = [np.fft.irfft(sp * m, N) for sp in specs]
        beds.append(ys); peak = max(peak, max(float(np.abs(y).max()) for y in ys))
    return [[np.repeat(np.clip(y / peak * 12000, -32767, 32767).astype('<i2'), 2).tobytes() for y in ys] for ys in beds]
class Sound:
    def __init__(s, vol, log):
        s.vol = clamp(vol, 0, .3); s.log = log; s.ready = False; s.cache = {}; s.last = None; s.chans = None
        pygame.mixer.init(RATE, -16, 2, 2048); pygame.mixer.set_num_channels(28); pygame.mixer.set_reserved(12)
        s.alive = True
        threading.Thread(target=s._build, daemon=True).start()
        s.jobs = queue.Queue(); threading.Thread(target=s._worker, daemon=True).start()
    def close(s): s.alive = False          # mode switch: stop the worker (the mixer is shut down by the caller)
    def _worker(s):   # notes are synthesised off the frame loop, so a first-time note never delays a frame
        while s.alive:
            try: job = s.jobs.get(timeout=.5)
            except queue.Empty: continue
            if not s.alive: break
            try: s._play_now(*job)
            except Exception as e: s.log(f'sound event failed ({job[0]}: {e})')
    def play(s, kind, midi, gain, glow):
        if s.jobs.qsize() < 16: s.jobs.put((kind, midi, gain, glow))
    def _build(s):
        global _BED_BUFS
        try:
            t0 = time.perf_counter()
            if _BED_BUFS is None:      # built once per process; a mode switch back here reuses them (instant)
                _BED_BUFS = _make_beds()
            if not s.alive: return
            snds = [[pygame.mixer.Sound(buffer=bb) for bb in row] for row in _BED_BUFS]
            chans = [[pygame.mixer.Channel(li * 4 + i) for i in range(4)] for li in range(len(GLOW_LEVELS))]
            pygame.mixer.pause()
            for li in range(len(GLOW_LEVELS)):              # start all 12 beds phase-locked (paused, then one resume)
                for i in range(4): ch = chans[li][i]; ch.set_volume(0); ch.play(snds[li][i], loops=-1); ch.pause()
            pygame.mixer.unpause()
            s.chans = chans; s.ready = True
            s.log('sound: 12 beds ready (4 corners x 3 GLOW low-pass levels) in %.1f s' % (time.perf_counter() - t0))
        except Exception as e:
            s.log('sound beds off (%s)' % e)
    def update(s, E):
        if not s.ready: return
        w = culled(E.x, E.y); pos = clamp(E.glow, 0, 1) * (len(GLOW_LEVELS) - 1)
        i = min(int(pos), len(GLOW_LEVELS) - 2); f = pos - i
        lv = [0.0] * len(GLOW_LEVELS); lv[i] = 1 - f; lv[i + 1] = f
        a = E.sun() * (1 - .25 * E.home)
        vols = [[math.sqrt(w[c]) * TRIM[c] * s.vol * BED * lv[li] * a for c in range(4)] for li in range(len(GLOW_LEVELS))]
        key = tuple(round(v, 3) for row in vols for v in row)
        if key != s.last:
            for li, row in enumerate(vols):
                for c, v in enumerate(row): s.chans[li][c].set_volume(min(1.0, v))
            s.last = key
    def synth(s, kind, midi, level):
        key = (kind, midi, level)
        if key in s.cache: return s.cache[key]
        f0 = 440 * 2 ** ((midi - 69) / 12)
        P = {'pluck': (1.2, [(1, 1, .35), (2, .35, .18), (3, .15, .1)], .004),
             'marimba': (1.0, [(1, 1, .4), (4, .25, .08)], .003),
             'rhodes': (2.0, [(1, 1, 1.1), (2, .2, .5), (3, .06, .3)], .006),
             'glass': (2.5, [(1, 1, 1.4), (2.76, .25, .5), (5.4, .08, .25)], .004),
             'crystal': (3.2, [(1, 1, 1.9), (2.76, .18, .6), (5.4, .05, .3)], .008),   # crystal mode: glass, longer + softer
             'sonar': (3.0, [(1, 1, 1.6), (2, .12, .8)], .03),
             'chime': (3.5, [(1, 1, 2.2), (2, .35, 1.2), (3, .15, .7), (4.2, .06, .4)], .003),
             'bell': (4.0, [(1, 1, 2.6), (2.4, .4, 1.4), (3.9, .18, .8), (5.4, .08, .5)], .004),
             'tick': (.15, [(1, 1, .04)], .002),
             'musicbox': (1.6, [(1, 1, .8), (3, .18, .25)], .002)}
        if kind in P:
            dur, parts, att = P[kind]; n = int(RATE * dur); t = np.arange(n) / RATE; y = np.zeros(n)
            bend = (1 - .003 * (1 - np.exp(-t / .5))) if kind == 'sonar' else 1.0
            for ratio, amp, tau in parts: y += amp * np.exp(-t / tau) * np.sin(2 * np.pi * f0 * ratio * bend * t)
            y *= 1 - np.exp(-t / att)
        elif kind == 'glide':
            n = int(RATE * .9); t = np.arange(n) / RATE; ff = f0 * (1 + .5 * (t / .9) ** 1.5)
            y = np.sin(2 * np.pi * np.cumsum(ff) / RATE) * np.sin(np.pi * t / .9) ** 2
        elif kind in ('home', 'finish'):
            dur = 4.5 if kind == 'home' else 6.0; n = int(RATE * dur); t = np.arange(n) / RATE; y = np.zeros(n)
            for j, iv in enumerate((4, 7, 12, 16)):        # C-major chord voiced 330-660 Hz (E4 G4 C5 E5)
                ff = 440 * 2 ** ((midi + iv - 69) / 12); y += .6 * np.sin(2 * np.pi * ff * t) * np.exp(-t / (dur * .45))
            y *= 1 - np.exp(-t / .4)
        elif kind == 'exhale':
            n = int(RATE * 2.2); t = np.arange(n) / RATE; rs = np.random.default_rng(5)
            sp = np.fft.rfft(rs.standard_normal(n)); fr = np.fft.rfftfreq(n, 1 / RATE)
            y = np.fft.irfft(sp / np.sqrt(1 + (fr / 500) ** 4), n); y = y / (np.abs(y).max() + 1e-9) * .5 * np.sin(np.pi * t / 2.2) ** 2
        else:
            return None
        n = len(y); y *= np.clip((n - np.arange(n)) / (RATE * .03), 0, 1)          # 30 ms tail fade, no clicks
        pk = float(np.abs(y).max()) + 1e-9
        fr = np.fft.rfftfreq(n, 1 / RATE)                                           # GLOW low-pass (and speaker high-pass) on every note too
        y = np.fft.irfft(np.fft.rfft(y) / np.sqrt(1 + (fr / lpf_hz(level)) ** 4) * (1 - 1 / np.sqrt(1 + (fr / 150) ** 4)), n)
        y = np.clip(y / pk * 22000, -32767, 32767).astype('<i2')
        snd = pygame.mixer.Sound(buffer=np.repeat(y, 2).tobytes()); s.cache[key] = snd
        return snd
    def _play_now(s, kind, midi, gain, glow):
        level = round(clamp(glow, 0, 1) * 4) / 4                                    # 5 note brightness steps
        snd = s.synth(kind, int(midi), level)
        if snd is None: return
        ch = pygame.mixer.find_channel()
        if ch: ch.set_volume(clamp(gain * s.vol * 1.5, 0, 1)); ch.play(snd)

# ------------------------------------------------------------------ Pico input (non-blocking, hot-plug)
LINE_RE = re.compile(r'KNOB\s*([1-9])\s+(TURN|PRESS|RELEASE)\s*([+-]?\d+)?', re.I)
LID_RE = re.compile(r'LID\s+(OPEN|CLOSED?)', re.I)
KMAP = {'1': 'x', '2': 'y', '3': 'g'}          # 3 knobs; knob 4 (old FLOW) is gone and its lines are ignored
HAT_HOLD_S = 0.5                               # HAT button held this long = timer start/pause/reset, shorter = visitor tap
MIDTURN_S = 0.6                                # a K3 press within this long after turning K3 is treated as accidental
class PicoInput:
    PATTERN = os.environ.get('HEXBOX_PICO_GLOB', '/dev/ttyACM*')
    def __init__(s, log): s.log = log; s.fds = {}; s.bufs = {}; s.next_scan = 0.0; s.failed = set(); s.lines = 0
    @property
    def connected(s): return bool(s.fds)
    def _close(s, p, why):
        try: os.close(s.fds.pop(p))
        except Exception: s.fds.pop(p, None)
        s.bufs.pop(p, None); s.log(f'pico: {p} closed ({why}); will keep looking')
    def poll(s, now):
        ev = []
        if now >= s.next_scan:
            s.next_scan = now + 2.0
            for p in list(s.fds):
                if not os.path.exists(p): s._close(p, 'unplugged')
            for p in sorted(glob.glob(s.PATTERN)):
                if p in s.fds: continue
                try:
                    fd = os.open(p, os.O_RDONLY | os.O_NONBLOCK | os.O_NOCTTY)
                    try:
                        import tty; tty.setraw(fd)
                    except Exception: pass
                    s.fds[p] = fd; s.bufs[p] = b''; s.failed.discard(p); s.log(f'pico: listening on {p}')
                except OSError as e:
                    if p not in s.failed: s.failed.add(p); s.log(f'pico: cannot open {p} ({e})')
        for p, fd in list(s.fds.items()):
            try:
                for _ in range(8):
                    chunk = os.read(fd, 1024)
                    if not chunk: raise OSError('end of stream')
                    s.bufs[p] += chunk
                    if len(chunk) < 1024: break
            except BlockingIOError: pass
            except OSError as e: s._close(p, e); continue
            buf = s.bufs[p]
            if len(buf) > 8192: buf = buf[-4096:]
            *lines, s.bufs[p] = buf.split(b'\n')
            for raw in lines:
                line = raw.decode('utf-8', 'replace').strip(); s.lines += 1
                m = LINE_RE.search(line)
                if m:
                    if m.group(1) not in KMAP: continue          # KNOB4 or anything else: ignore
                    k, act, n = KMAP[m.group(1)], m.group(2).upper(), m.group(3)
                    if act == 'TURN': ev.append(('turn', k, int(n) if n else 1))
                    else: ev.append((act.lower(), k, 0))
                    continue
                m = LID_RE.search(line)
                if m: ev.append(('lid', 'open' if m.group(1).upper() == 'OPEN' else 'closed', 0))
        return ev
    def close(s):
        for p in list(s.fds): s._close(p, 'exit')

# ------------------------------------------------------------------ mode switching (crystal -> shapeshifter -> heart -> crystal)
NEXT_MODE = {'crystal': 'shapeshifter', 'shapeshifter': 'heart', 'heart': 'crystal'}
CHORD_S = 1.0          # hold knob 1 AND knob 2 presses this long = next mode
CHORD_WIN = 0.18       # a single K1/K2 press waits this long before firing, so a chord never also fires Wander or Bloom
FADE_OUT_S, FADE_IN_S = 0.6, 0.7      # mode change = a slow fade through dark (1.3 s in all), never a flash
class Chord:
    """K1 + K2 pressed together and held CHORD_S = next mode. A lone press fires CHORD_WIN later (via due()),
    unless the other knob goes down first, which cancels both single presses."""
    def __init__(s): s.down = {}; s.pending = {}; s.start = None; s.done = False
    def press(s, k, now):
        s.down[k] = now; o = 'y' if k == 'x' else 'x'
        if o in s.down:
            s.pending.pop(o, None); s.pending.pop(k, None); s.start = now; s.done = False
        else: s.pending[k] = now + CHORD_WIN
    def release(s, k, now):
        s.down.pop(k, None); s.start = None; s.done = False
    def due(s, now):
        out = [k for k, t in s.pending.items() if now >= t]
        for k in out: del s.pending[k]
        return out
    def fired(s, now):
        if s.start is not None and not s.done and now - s.start >= CHORD_S: s.done = True; return True
        return False
def release_mixer(holders=()):
    """Shut the mixer down for a mode switch. Every pygame Sound must be freed BEFORE mixer.quit(),
    or freeing it later (on a re-opened mixer) crashes SDL_mixer."""
    import gc
    try:
        if pygame.mixer.get_init():
            pygame.mixer.stop(); pygame.mixer.set_reserved(0); pygame.mixer.set_num_channels(8)   # SDL_mixer keeps these across a re-open
        for h in holders:
            for att in ('cache', 'chans'):
                v = getattr(h, att, None)
                if isinstance(v, dict): v.clear()
                elif v is not None: setattr(h, att, None)
        gc.collect()
        pygame.mixer.quit()
    except Exception: pass
def fade_amt(now, phase):
    """Brightness multiplier for a mode change: phase = None | ('out', t0) | ('in', t0)."""
    if phase is None: return 1.0
    kind, t0 = phase; u = clamp((now - t0) / (FADE_OUT_S if kind == 'out' else FADE_IN_S), 0, 1)
    return 1 - smooth(u) if kind == 'out' else smooth(u)

# ------------------------------------------------------------------ run
def run(a, board, spi, mode='shapeshifter', ctx=None):
    """Runs crystal or shapeshifter mode (they share the Engine and sound, so switching between them happens in this loop).
    With ctx (the mode manager in app.py) it returns the next mode to run ('heart'), or None when it stops."""
    pygame.init()
    logf = os.path.expanduser('~/hexbox/shapeshifter.log')
    def log(msg):
        line = f'{time.strftime("%Y-%m-%d %H:%M:%S")} {msg}'; print(line, flush=True)
        try:
            with open(logf, 'a') as f: f.write(line + '\n')
        except OSError: pass
    try: import crystal
    except Exception as e: crystal = None; log(f'crystal mode not available ({e})')
    if mode == 'crystal' and crystal is None: mode = 'shapeshifter'
    rnds = {}
    def renderer(m):
        if m not in rnds: rnds[m] = crystal.Renderer() if m == 'crystal' else Renderer()
        return rnds[m]
    rnd = renderer(mode)
    managed = ctx is not None; ctx = ctx if managed else {}
    E = ctx.get('engine'); demo = ctx.get('demo')
    if E is None:
        E = crystal.Engine(night_mode=getattr(a, 'night', 'auto')) if crystal else Engine(night_mode=getattr(a, 'night', 'auto'))
        demo = Demo()
        E.speed = float(os.environ.get('HEXBOX_TIMER_SPEED', '1'))
        E.running = True                 # the 25-minute FLOW timer runs from launch (HAT hold pauses it)
        if ctx.get('fade_in'): E.lid = True; E.lid_t = E.t - 100.0     # arrived by a mode switch: no sunrise, just the fade in
        else: E.lid_open()               # lid-open sunrise intro
    else:                                # back from heart mode: the timer kept going while we were away
        away = time.perf_counter() - ctx.get('away_t', time.perf_counter())
        if E.running and away > 0:
            E.elapsed = min(E.elapsed + away * E.speed / 60, E.length)
            E.chimed = sorted(set(E.chimed) | {m for m in range(5, E.length + 1, 5) if m <= E.elapsed and m < E.length})
    E.crystal = (mode == 'crystal')
    pico = ctx.get('pico') or PicoInput(log)
    snd = None
    if a.sound:
        try: snd = Sound(a.sound_vol, log)
        except Exception as e: log(f'sound off ({e})')
    taps = queue.Queue()             # HAT button events: ('down'|'up', time)
    hat_release_ok = [False]
    if board:
        try:
            board.on_button_press(lambda: taps.put(('down', time.perf_counter())))
            board.on_button_release(lambda: taps.put(('up', time.perf_counter())))
            hat_release_ok[0] = True
        except Exception as e: log(f'button callback failed: {e}')
    led_cur = [None]
    def led_set(rgb):
        if not board or a.no_led: return
        rgb = tuple(int(clamp(v, 0, 60)) for v in rgb)
        if rgb != led_cur[0]:
            try: board.set_rgb(*rgb); led_cur[0] = rgb
            except Exception: pass
    out16 = pygame.Surface((W, H), 0, 16, (0xF800, 0x07E0, 0x001F, 0))
    def to565(img, mf=1.0):
        kd = a.dim * mf
        if kd < 1: img = img.copy(); img.fill((int(round(255 * clamp(kd, 0, 1))),) * 3, special_flags=pygame.BLEND_RGB_MULT)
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
    log(f'{mode} mode started: lcd={"yes" if board else "no"} sound={"yes" if snd else "no"} vol={a.sound_vol} fps={a.fps}')
    shots = os.environ.get('HEXBOX_SHOTS', ''); shot_dir, shot_ts = (shots.split(':')[0], [float(v) for v in shots.split(':')[1].split(',')]) if shots else ('', [])
    t0 = time.perf_counter(); last = t0; last_report = t0; n = 0; t_draw = t_conv = t_send = 0.0; late = 0; skipped = 0
    budget = 1 / a.fps if a.fps > 0 else 0; tick = 0; prev_strip = prev_stage = None; dmax = 0.0; evn = 0
    # K3 hold state: its tap (Home) fires on RELEASE, and only if K3 was not turned while held
    k3 = dict(down=False, used=False, armed=False)
    hat_down = None
    def ctl(msg): log('ctl: ' + msg)
    sim_hat = []                  # testing only: HEXBOX_SIM_HAT="start:dur,start:dur" (seconds from launch)
    t_launch = ctx.get('t_launch', t0)
    for part in filter(None, os.environ.get('HEXBOX_SIM_HAT', '').split(',')):
        st, du = part.split(':'); sim_hat += [(float(st), 'down'), (float(st) + float(du), 'up')]
    sim_hat = sorted(v for v in sim_hat if v[0] >= t0 - t_launch)    # (times are from launch, across mode switches)
    chord = Chord(); phase = ('in', t0) if ctx.get('fade_in') else None; nxt = None; leaving = None
    deadline = ctx.get('deadline') or ((t0 + a.seconds) if a.seconds else None)
    if ctx.get('fade_in') and snd: snd.play('chime', 79, .4, E.glow)       # the one soft chime of a mode change
    if sim_hat: hat_release_ok[0] = True
    try:
        while True:
            now = time.perf_counter(); dt = clamp(now - last, 0, .1); last = now
            if deadline and now > deadline: break
            for kind, k, v in pico.poll(now):
                evn += 1
                if kind == 'turn':
                    if k == 'g' and k3['down'] and k3['armed']:      # K3 held + turn = FLOW
                        k3['used'] = True; E.turn('f', v); ctl(f'K3 hold+turn {v:+d} -> FLOW length {E.length} min')
                    else:
                        E.turn(k, v)
                        if k == 'g' and k3['down'] and not k3['armed']: k3['used'] = True   # accidental press mid-turn: stay GLOW
                elif kind == 'press':
                    if k == 'g':
                        k3['down'] = True; k3['used'] = False
                        k3['armed'] = E.t - E.fb['g'] >= MIDTURN_S
                        E.knob_t = E.t
                    else:
                        chord.press(k, now); E.knob_t = E.t
                elif kind == 'release':
                    if k in 'xy': chord.release(k, now)
                    if k == 'g' and k3['down']:
                        if k3['armed'] and not k3['used']:
                            E.press('g'); ctl(f'K3 tap -> Home (away={"yes" if E.away else "no"} target {E.tx:.2f},{E.ty:.2f})')
                        k3['down'] = k3['used'] = k3['armed'] = False
                elif kind == 'lid': E.lid_open() if k == 'open' else E.lid_close(); ctl(f'lid {k}')
            for k in chord.due(now):                      # lone K1/K2 press, no chord: Wander / Bloom
                if E.press(k): ctl(f'K{"1" if k == "x" else "2"} press -> {"Wander " + ("on" if E.wander else "off") if k == "x" else "Bloom"}')
            if chord.fired(now) and leaving is None:
                leaving = NEXT_MODE[mode]
                if leaving == 'heart' and not managed: leaving = 'crystal' if mode != 'crystal' else 'shapeshifter'
                phase = ('out', now); ctl(f'K1+K2 held {CHORD_S:.1f}s -> mode {mode} -> {leaving}')
                if leaving == 'heart':
                    try: pygame.mixer.fadeout(int(FADE_OUT_S * 1000))
                    except Exception: pass
            while sim_hat and sim_hat[0][0] <= now - t_launch:
                _, bk = sim_hat.pop(0); taps.put((bk, now)); ctl('simulated HAT ' + bk)
            while not taps.empty():
                bk, bt = taps.get()
                if not hat_release_ok[0]: E.button(); continue          # no release events: old behaviour (visitor on press)
                if bk == 'down': hat_down = bt
                elif hat_down is not None:
                    held = bt - hat_down; hat_down = None
                    if held >= HAT_HOLD_S:
                        E.press('f'); ctl(f'HAT hold {held:.2f}s -> timer {"running" if E.running else "paused/stopped"} {E.elapsed:.2f}/{E.length}')
                    else:
                        E.button(); ctl(f'HAT tap {held:.2f}s -> visitor')
            demo.step(E); E.step(dt)
            due = [ev for ev in E.audio if ev[0] <= E.t]
            if due:
                E.audio = [ev for ev in E.audio if ev[0] > E.t]
                if snd and leaving != 'heart':
                    for _, kind, midi, gain in due:
                        try: snd.play(kind, midi, gain, E.glow)
                        except Exception as e: log(f'sound event failed ({kind}: {e})')
            mf = fade_amt(now, phase)
            if snd and leaving != 'heart': snd.update(E)
            led_set(tuple(v * mf for v in rnd.led(E)))
            a1 = time.perf_counter(); su = rnd.frame(E)
            a2 = time.perf_counter(); fb = to565(su, mf)
            a3 = time.perf_counter(); job = []
            stage = fb[:STAGE_ROWS]; strip = fb[STAGE_ROWS:]
            if prev_stage is None or not np.array_equal(stage, prev_stage): job.append((0, 0, W, STAGE_ROWS, stage.tobytes())); prev_stage = stage.copy()
            else: skipped += 1
            if prev_strip is None or not np.array_equal(strip, prev_strip): job.append((0, STAGE_ROWS, W, H, strip.tobytes())); prev_strip = strip.copy()
            if job: q.put(job)
            if phase and phase[0] == 'out' and now - phase[1] >= FADE_OUT_S:     # dark now: swap the picture
                if leaving == 'heart': nxt = 'heart'; break
                log(f'mode switch: {mode} -> {leaving}')
                mode = leaving; rnd = renderer(mode); E.crystal = (mode == 'crystal'); leaving = None
                phase = ('in', now); prev_stage = prev_strip = None
                if snd: snd.play('chime', 79, .4, E.glow)
            elif phase and phase[0] == 'in' and now - phase[1] >= FADE_IN_S: phase = None
            a4 = time.perf_counter()
            dd = a2 - a1; dmax = max(dmax, dd); t_draw += dd; t_conv += a3 - a2; t_send += a4 - a3; n += 1
            if a.png and n == 30 and not os.path.exists(a.png): pygame.image.save(su, a.png)
            for v in list(shot_ts):     # testing only (HEXBOX_SHOTS): one frame per listed engine time, named by mode
                if E.t >= v:
                    shot_ts.remove(v); pygame.image.save(su, os.path.join(shot_dir, '%s-%05.1f.png' % ('crystal' if mode == 'crystal' else 'shape', v)))
            if now - last_report >= 5:
                el = time.perf_counter() - last_report
                print(f't={E.t:6.1f}s  {n / el:5.1f} fps   draw {1000 * t_draw / n:5.1f} ms (max {1000 * dmax:5.1f})  565 {1000 * t_conv / n:4.1f} ms  '
                      f'send {1000 * send_ms[0] / n:5.1f} ms (wait {1000 * t_send / n:4.1f})  late {late}  same {skipped}  '
                      f'pos {E.x:.2f},{E.y:.2f} glow {E.glow:.2f} night {E.night:.2f}  demo {demo.label()}  pico {"on" if pico.connected else "off"} ev {evn}  '
                      f'mode {mode}  timer {E.elapsed:5.2f}/{E.length}  found {"".join(sorted(E.found)) or "-"}  sound {"ready" if (snd and snd.ready) else "off"}', flush=True)
                last_report = time.perf_counter(); n = 0; t_draw = t_conv = t_send = 0.0; late = skipped = 0; send_ms[0] = 0.0; dmax = 0.0
            if budget:   # fixed clock: frame k goes out at t0 + k/fps; a late frame skips its slot instead of bursting
                tick += 1; due_t = t0 + tick * budget; spare = due_t - time.perf_counter()
                if spare > 0: time.sleep(spare)
                else: late += 1; tick = int((time.perf_counter() - t0) / budget)
    except KeyboardInterrupt: pass
    finally:
        log(f'{mode} mode stopped' + (f' (switching to {nxt})' if nxt else ''))
        try: q.put(None, timeout=1); sth.join(timeout=2)
        except Exception: pass
        if snd: snd.close()
        if managed:                      # the mode manager owns the board, the Pico and pygame
            ctx['mode'] = mode; ctx['engine'] = E; ctx['demo'] = demo; ctx['away_t'] = time.perf_counter(); ctx['pico'] = pico
            if snd:
                time.sleep(.6)           # let the note worker finish any synth in flight
                release_mixer([snd])
            snd = None
            if not nxt: led_set((0, 0, 0))
        else:
            pico.close()
            led_set((0, 0, 0))
            if board:
                try: board.fill_screen(0); board.set_backlight(0); board.cleanup()
                except Exception: pass
            pygame.quit()
    return nxt
