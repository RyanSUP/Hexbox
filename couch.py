"""The Uncomfortable Giant Couch mode for the Hexbox (--mode couch), built Dec 20, 2026 from the approved v2 storyboard.

A tiny cream low-poly person tries to get comfortable on a giant terraced purple velvet amphitheater couch
(purple side ledge, blazing crimson center pit), drawn as flat-shaded low-poly facets
in the same style as the storyboard. Full-circle story loop 0.00 -> 1.60 (== 0.00), scrubbed by K1:
  0.00  Sitting Pretty    sits politely upright on the back top rim
  0.28  Awkward Slouch    slips sideways down onto the middle tier, leaning over, one arm propped
  0.58  Rolling the Tiers flops and rolls clumsily across the lowest tier toward the pit
  1.00  Total Defeat      sprawled upside-down in the crimson pit, legs propped up the velvet wall, arms flopped wide
  1.35  The Climb Back    rolls over and crawls on hands and knees back up the tiers, step by step
  1.60  Sitting Pretty    back on the top rim, pixel-identical to 0.00
Idle life (time-based, smooth): the purple cloud glow breathes, the figure breathes / fidgets.
Controls, timer, chrome, LED and sound architecture are shared with snakewine.py / ufo.py / galaxy.py.

    python3 app.py --mode couch --sound --sound-vol 0.25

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
Controls (all variants):
  K1 turn  wake: silence -> warm hum -> fuller hum with a slow beat; the wine glows, refraction rings rise slowly,
           the serpent (once it is in) sways and breathes in 3D
  K2 turn  the story in four beats:  0      the jar of wine, cap on, no snake
                                     0-.35  the cap lifts, the viper is lowered tail-first into the wine and coils (slow ripples)
                                     .35-.70 the camera glides in; the jar and cap slide past the frame edges; scales, head, fangs up close
                                     .70-1  immersed: it circles and swishes around the calm inner timer ring in slow currents
  K3 turn  A, C: pitch (5 pentatonic steps) + coil tightness, paired: low = loose (in the jar ~1.3 turns, an open S with the head
           higher; circling, a wide lazy arc), middle = the resting coil, high = tight (in the jar ~3.3 turns, a dense spiral
           with the head tucked low; circling, snug around the timer ring, almost an ouroboros). Slimmer body when higher.
  K3 turn  B: mood (Amber -> Plum -> Jade); the snake keeps its middle coil
  K1 / K2 / K3 press  fixed low / middle / high note for the current spot, played the instant the knob goes down,
           with a slow glow swell (0.35 s up, 1.5 s fade): K1 the spirit / core, K2 a refraction ring, K3 the head's scales
  Hold K1+K3 1 s  switch to the other top-level mode (galaxy <-> snakewine)
  Hold K1+K2 1 s  next variant A -> B -> C -> A (its name fades in where the minutes are)
  Hold K2+K3 1 s  start / pause the focus timer; keep holding and turn K1 to set the minutes
  HAT tap  a visitor (soft bell, slow ring).   HAT hold (0.5 s+)  everything folds back to the quiet jar of wine (~4 s)
  Lid closed: fades dark.  Lid open: sunrise.
A second knob going down within 0.25 s of the first counts as a combo and plays no note of its own; the first note is never delayed.
Comfort: no flashes, flicker, twinkle, grain or noise; slow eased motion; fixed 30 fps clock; glows are pre-rendered sprites.
Testing: HEXBOX_SHOTS='dir:t1,t2' saves frames; SIGUSR1 saves the current frame to /tmp/hexbox-shots/.
"""
import math, os, sys, time, threading, queue, signal
import numpy as np
import pygame
import pygame.gfxdraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import shapeshifter as SS
import lididle as LI          # Dec 22, 2026: true lid-closed idle
import knobux as KX          # Dec 20, 2026: approved 3-knob layout + subtle UI indicators
import cues as CU            # Dec 22, 2026: K1 story-dial flare + timer finish glow
from shapeshifter import W, H, clamp, FONT, LENGTHS, STAGE_ROWS

TAU = 2 * math.pi
CX, CY, R = 120, 122, 100
RING_R, RING_W = 111, 8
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
RETURN_LEN = 0.6         # loop-closing return arc 1.00 -> 1.60 (Golden Turn -> Pulling Out to Jar -> Seamless Return), wraps to 0.0
CYCLE_LEN = 1.0 + RETURN_LEN   # 1.6: endless full-circle loop, like galaxy / ufo (Dec 20, 2026)
PAL_CYCLE = 3.0          # 0=Amber Habushu, 1=Plum Talisman, 2=Jade Spirit, 2.5=Spirit Rise -> 3.0==0.0
def story_phase(x): return x % CYCLE_LEN
def story_ret(x):
    p = x % CYCLE_LEN
    return 0.0 if p <= 1.0 else (p - 1.0) / RETURN_LEN
def story_wake(k1):
    """Cyclic wake 0..1: story rest (the calm coiled snake in amber) is awake and warm, dips gently toward 1.6 == 0."""
    p = k1 % CYCLE_LEN
    return .5 + .5 * math.sin(math.pi * p / CYCLE_LEN) ** 2
# palette / LED accent position along the couch story: Velvet Plum .00 -> Crimson Lounge ~.5 -> Lilac Halo .60..1.00 -> back to Velvet Plum 1.60==0
OURO_PAL = ((0.00, 0.00), (0.18, 0.36), (0.42, 0.84), (0.60, 2.00), (1.00, 2.00), (1.20, 1.30), (1.40, 0.50), (1.60, 0.00))
def _ouro_track(keys, p):
    for i in range(len(keys) - 1):
        p0, v0 = keys[i]; p1, v1 = keys[i + 1]
        if p <= p1 or i == len(keys) - 2:
            return v0 + (v1 - v0) * ss((p - p0) / (p1 - p0))
    return keys[-1][1]
def palette_pos(k1): return _ouro_track(OURO_PAL, k1 % CYCLE_LEN)
def bed_pos(k1):
    p = k1 % CYCLE_LEN
    return p if p <= 1.0 else 1.0 - ss((p - 1.0) / RETURN_LEN)
def ease_mod(cur, tgt, dt, tau, mod):
    d = (tgt - cur + mod * 0.5) % mod - mod * 0.5
    return (cur + d * (1.0 - math.exp(-dt / tau))) % mod
def vol_gain(st): return KX.vol_gain(st)   # K3 software volume x eased mute, never above the old ceiling
VNAME = {'A': 'The Uncomfortable Giant Couch', 'B': 'The Uncomfortable Giant Couch', 'C': 'The Uncomfortable Giant Couch'}
def hx(h): n = int(h.lstrip('#'), 16); return ((n >> 16) & 255, (n >> 8) & 255, n & 255)
FRAME, GOLD, WARM = hx('#C9A45C'), hx('#F1D79A'), (232, 214, 176)
def ss(x): x = clamp(x, 0.0, 1.0); return x * x * (3 - 2 * x)
def mixc(a, b, f):
    f = clamp(f, 0.0, 1.0); return (int(a[0] + (b[0] - a[0]) * f), int(a[1] + (b[1] - a[1]) * f), int(a[2] + (b[2] - a[2]) * f))
def ease(cur, tgt, dt, tau): return tgt + (cur - tgt) * math.exp(-dt / tau)

# ------------------------------------------------------------------ OKLab (vectorised) + precomputed palette blends
def _lin(c): c = np.asarray(c, float) / 255.0; return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
def _gam(c): c = np.clip(c, 0, 1); return np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055) * 255
def to_ok(rgb):
    c = _lin(rgb); r, g, b = c[..., 0], c[..., 1], c[..., 2]
    l = np.cbrt(.4122214708 * r + .5363325363 * g + .0514459929 * b)
    m = np.cbrt(.2119034982 * r + .6806995451 * g + .1073969566 * b)
    s = np.cbrt(.0883024619 * r + .2817188376 * g + .6299787005 * b)
    return np.stack([.2104542553 * l + .7936177850 * m - .0040720468 * s, 1.9779984951 * l - 2.4285922050 * m + .4505937099 * s,
                     .0259040371 * l + .7827717662 * m - .8086757660 * s], -1)
def from_ok(o):
    L, a, b = o[..., 0], o[..., 1], o[..., 2]
    l = (L + .3963377774 * a + .2158037573 * b) ** 3; m = (L - .1055613458 * a - .0638541728 * b) ** 3; s = (L - .0894841775 * a - 1.2914855480 * b) ** 3
    rgb = np.stack([4.0767416621 * l - 3.3077115913 * m + .2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - .3413193965 * s,
                    -.0041960863 * l - .7034186147 * m + 1.7076147010 * s], -1)
    return np.clip(np.round(_gam(rgb)), 0, 255).astype(np.uint8)
def okmix_v(a, b, f):   # arrays of OKLab, f broadcastable
    return a + (b - a) * f

# ------------------------------------------------------------------ palettes (from the habushu photo), precomputed OKLab blends
PAL_NAMES = ['Velvet Plum', 'Crimson Lounge', 'Lilac Halo']
# Giant Couch keeps the deep purple-black room of the approved v2 storyboard in every palette, so the timer ring's
# remaining track (background colour) stays crisp and consistent; only the LED accent (c2) drifts gently.
PAL_HEX = [dict(bg='#0E0814', c1='#4A2C69', c2='#C7A6EA', vib='#E5C67A', glass='#CBB8E4', liq='#3A1F55', silk='#7442A6', paper='#F1E6CC', p1='#E9C66C', p2='#B58CE2'),   # 0: Velvet Plum
           dict(bg='#0E0814', c1='#5A2440', c2='#EE8E9E', vib='#E6AE58', glass='#E0B8C8', liq='#3E1C4E', silk='#8E3A5E', paper='#F1E6CC', p1='#E6AE58', p2='#EA4A62'),   # 1: Crimson Lounge
           dict(bg='#0E0814', c1='#4A3A6C', c2='#E3D3F4', vib='#F3E6C4', glass='#D8CCEA', liq='#3A2458', silk='#6A5A96', paper='#F1E6CC', p1='#F3E6C4', p2='#D2C8DC'),   # 2: Lilac Halo
           dict(bg='#0E0814', c1='#4E3050', c2='#E8C2D8', vib='#EBCB90', glass='#DCC4DE', liq='#3C2154', silk='#7E4E80', paper='#F1E6CC', p1='#EBCB90', p2='#D8B0D8')]   # 3: back toward Velvet Plum
PKEYS = list(PAL_HEX[0])
NM = 385                                    # cyclic palette steps: 0 (Amber) .. 1 (Plum) .. 2 (Jade) .. 2.5 (Spirit Rise) .. 3==0
NV, NSH = 24, 32                            # face visibility x shading steps
def m_to_w(m):
    m = m % PAL_CYCLE
    if m <= 1.0: f = ss(m); return [1.0 - f, f, 0.0, 0.0]
    if m <= 2.0: f = ss(m - 1.0); return [0.0, 1.0 - f, f, 0.0]
    if m <= 2.5: f = ss((m - 2.0) * 2.0); return [0.0, 0.0, 1.0 - f, f]
    f = ss((m - 2.5) * 2.0); return [f, 0.0, 0.0, 1.0 - f]
def _build_luts():
    ms = np.linspace(0, PAL_CYCLE, NM); Wt = np.array([m_to_w(m) for m in ms])   # (NM, 4)
    ok = {k: np.array([to_ok(np.array(hx(PAL_HEX[i][k]), float)) for i in range(4)]) for k in PKEYS}
    P = {k: Wt @ ok[k] for k in PKEYS}                                           # (NM, 3) OKLab, weighted blend
    white = to_ok(np.array([255., 255., 255.])); black = to_ok(np.array([0., 0., 0.]))
    D = {k: P[k] for k in PKEYS}
    D['lift'] = okmix_v(P['bg'], P['liq'], .22)
    D['out'] = okmix_v(P['bg'], black, .35)
    D['edge'] = okmix_v(P['c2'], white, .35)
    D['arm'] = okmix_v(P['liq'], P['vib'], .45)
    D['liqs'] = okmix_v(P['liq'], P['vib'], .6)
    D['silkd'] = okmix_v(P['silk'], P['bg'], .45); D['silkh'] = okmix_v(P['silk'], white, .15)
    D['ink'] = okmix_v(P['paper'], P['bg'], .72); D['seal'] = okmix_v(P['silk'], P['vib'], .35)
    D['fang'] = okmix_v(P['paper'], white, .25)
    D['cored'] = okmix_v(P['c1'], P['bg'], .2)
    for pk in ('p1', 'p2'):
        D[pk + 'd'] = okmix_v(P[pk], P['bg'], .55); D[pk + 'h'] = okmix_v(P[pk], white, .45)
    rgb = {k: from_ok(v) for k, v in D.items()}
    pals = [{k: tuple(int(x) for x in rgb[k][i]) for k in rgb} for i in range(NM)]
    # scale faces: shade c1 -> c2 (sh^1.4), a soft sheen on the lit facets, then towards the background by visibility
    sh = np.linspace(0, 1, NSH); vv = np.linspace(0, 1, NV)
    base = okmix_v(P['c1'][:, None, :], P['c2'][:, None, :], (sh ** 1.4)[None, :, None])
    base = base[:, None, :, :].repeat(NV, 1)
    hl = (np.clip(sh - .80, 0, None) * 1.0)[None, None, :, None] * vv[None, :, None, None]
    base = okmix_v(base, white, hl)
    face = okmix_v(P['bg'][:, None, None, :], base, vv[None, :, None, None])
    return pals, from_ok(face), Wt
PALS, FACE, PALW = _build_luts()
def midx(m): return int(round((m % PAL_CYCLE) / PAL_CYCLE * (NM - 1))) % (NM - 1)
def ssv(x): x = np.clip(x, 0.0, 1.0); return x * x * (3 - 2 * x)

# ------------------------------------------------------------------ Giant Couch scene (low-poly terraced velvet amphitheater)
D = math.radians

def hxa(h): n = int(h.lstrip('#'), 16); return np.array([(n >> 16) & 255, (n >> 8) & 255, n & 255], float)

BG      = hxa('#0E0814'); BG_LIFT = hxa('#3A1F55'); OUT = hxa('#09050D')
V_DARK  = hxa('#3B2159'); V_MID = hxa('#6A3F9C'); V_LIT = hxa('#A97BD8')
R_DARK  = hxa('#6E0F24'); R_MID = hxa('#B8163A'); R_LIT = hxa('#EA4A62')
F_DARK  = hxa('#6A5F78'); F_MID = hxa('#9C8EB0'); F_LIT = hxa('#D2C8DC')
MOS_D   = hxa('#1E1626'); MOS_L = hxa('#4A3A5C')
HALO    = hxa('#F3E6C4'); WOOD = hxa('#8A4A24')
CREAM   = hxa('#F1E3BF'); CREAM_D = hxa('#B9A67C'); GOLD = hxa('#F1D79A')
LIGHT = np.array([-0.45, 0.80, 0.40]); LIGHT /= np.linalg.norm(LIGHT)

def lathe(profile, nth, th0=0.0, th1=TAU):
    closed = abs((th1 - th0) - TAU) < 1e-9
    n = nth if closed else nth + 1
    ths = th0 + (th1 - th0) * np.arange(n) / nth
    P = np.stack([np.stack([r * np.cos(ths), np.full(n, y), r * np.sin(ths)], -1) for r, y in profile])
    return [np.stack([P[i, j], P[i, (j + 1) % n], P[i + 1, (j + 1) % n], P[i + 1, j]]) for i in range(len(profile) - 1) for j in range(nth)]

def cushion_profile(r_in, r_out, y0, y1, roll=0.0):
    k = roll
    return [(r_in, y0), (r_in, y1 - k * .5), (r_in + k * .6, y1), (r_out - k, y1), (r_out, y1 - k * .8), (r_out, y0 + k * .3)]

TIERS = [(27.0, 37.0, 7.0), (37.0, 48.0, 13.0), (48.0, 60.0, 19.0)]
RUG_R, FLOOR_R, SKIRT_TOP = 27.0, 66.0, 6.0

def build_static():
    """Static geometry: list of (quads(list of 4x3), dark, mid, lit, kind)."""
    parts = []; nth = 40
    parts.append((lathe([(FLOOR_R, 0.0), (FLOOR_R, SKIRT_TOP - 1.0)], nth), MOS_D, MOS_L, MOS_L + (V_LIT - MOS_L) * .3, 'skirt'))
    # outer couch ring: purple velvet family, a shade deeper than the tiers so the step still reads (Dec 20 tweak)
    parts.append((lathe([(FLOOR_R, SKIRT_TOP - 1.0), (60.0, SKIRT_TOP)], nth), V_DARK + (BG - V_DARK) * .18, V_MID + (V_DARK - V_MID) * .22, V_LIT + (V_MID - V_LIT) * .18, 'floor'))
    for k, (ri, ro, yt) in enumerate(TIERS):
        prof = cushion_profile(ri, ro, SKIRT_TOP - 6.0 if k == 0 else TIERS[k - 1][2], yt, roll=3.2)
        parts.append((lathe(prof, nth), V_DARK, V_MID, V_LIT, 'velvet'))
    prof_b = [(58.0, 19.0), (58.0, 26.0), (60.0, 29.0), (63.0, 29.5), (65.0, 27.0), (65.0, 19.0)]
    parts.append((lathe(prof_b, 24, th0=D(195), th1=D(345)), V_DARK, V_MID + (V_DARK - V_MID) * .25, V_MID, 'back'))
    parts.append((lathe([(0.0, 0.6)] + [(RUG_R * i / 5, 0.6) for i in range(1, 6)], nth), R_DARK, R_MID, R_LIT, 'rug'))
    prof_l = cushion_profile(48.5, 59.5, 19.0, 22.5, roll=2.4)
    # side ledge: purple velvet family, a touch lighter than the tier it sits on (Dec 20 tweak: was brown leather)
    parts.append((lathe(prof_l, 8, th0=D(118), th1=D(168)), V_DARK + (V_MID - V_DARK) * .25, V_MID + (V_LIT - V_MID) * .18, V_LIT + (CREAM - V_LIT) * .12, 'ledge'))
    GROUND = lathe([(0.0, 0.0), (FLOOR_R, 0.0)], nth)
    return parts, GROUND

# ---------------------------------------------------------------- figure
def _basis_along(d):
    d = np.asarray(d, float); d = d / (np.linalg.norm(d) or 1.0)
    up = np.array([0.0, 1.0, 0.0]) if abs(d[1]) < 0.95 else np.array([0.0, 0.0, 1.0])
    x = np.cross(up, d); x /= np.linalg.norm(x); z = np.cross(x, d)
    return np.stack([x, d, z], 1)

BOXV = np.array([[x, y, z] for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)])
BOXF = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
def seg_box(a, b, w, h=None, ext=0.0):
    a = np.asarray(a, float); b = np.asarray(b, float); h = w if h is None else h
    d = b - a; L = np.linalg.norm(d)
    if L < 1e-6: return []
    u = d / L; a2 = a - u * ext; b2 = b + u * ext
    R = _basis_along(u); c = (a2 + b2) / 2; Ln = np.linalg.norm(b2 - a2)
    V = BOXV * np.array([w, Ln, h]) @ R.T + c
    return [V[list(f)] for f in BOXF]

def ball(c, r, n=8, m=4):
    out = []
    for i in range(m):
        p0 = -math.pi / 2 + math.pi * i / m; p1 = -math.pi / 2 + math.pi * (i + 1) / m
        for j in range(n):
            t0 = TAU * j / n; t1 = TAU * (j + 1) / n
            out.append(np.array([np.asarray(c) + r * np.array([math.cos(p) * math.cos(t), math.sin(p), math.cos(p) * math.sin(t)]) for p, t in ((p0, t0), (p0, t1), (p1, t1), (p1, t0))]))
    return out

def _pose(hips, chest, neck, head, sh, el, ha, hp, kn, ft):
    d = dict(hips=hips, chest=chest, neck=neck, head=head)
    for k, v in (('sh', sh), ('el', el), ('ha', ha), ('hp', hp), ('kn', kn), ('ft', ft)):
        d[k + 'L'] = v['L']; d[k + 'R'] = v['R']
    return d
JK = ['hips', 'chest', 'neck', 'head', 'shL', 'elL', 'haL', 'shR', 'elR', 'haR', 'hpL', 'knL', 'ftL', 'hpR', 'knR', 'ftR']
POSES = {
    'sit': _pose((0, 0, 0), (0, 4.6, -0.2), (0, 6.2, -0.2), (0, 8.6, -0.1),
                 {'L': (2.0, 5.4, -0.2), 'R': (-2.0, 5.4, -0.2)}, {'L': (2.5, 2.8, 0.8), 'R': (-2.5, 2.8, 0.8)},
                 {'L': (1.8, 1.6, 3.6), 'R': (-1.8, 1.6, 3.6)}, {'L': (1.2, 0, 0), 'R': (-1.2, 0, 0)},
                 {'L': (1.4, 0.2, 4.6), 'R': (-1.4, 0.2, 4.6)}, {'L': (1.5, -3.8, 5.0), 'R': (-1.5, -3.8, 5.0)}),
    'slouch': _pose((0, 0, 0), (-0.6, 3.8, -1.8), (-0.9, 5.2, -2.6), (-1.0, 7.4, -3.2),
                    {'L': (1.4, 4.6, -1.6), 'R': (-2.4, 4.6, -1.8)}, {'L': (3.6, 2.4, -0.4), 'R': (-4.2, 1.2, -2.6)},
                    {'L': (3.2, 1.4, 2.4), 'R': (-5.2, 0.2, -0.6)}, {'L': (1.2, 0, 0), 'R': (-1.2, 0, 0)},
                    {'L': (2.2, 2.2, 3.6), 'R': (-1.8, 0.6, 4.4)}, {'L': (3.0, -0.6, 6.2), 'R': (-3.2, -0.2, 6.4)}),
    'roll': _pose((0, 0, 0), (0, 0.2, 4.4), (0, 0.3, 6.0), (0, 0.6, 8.0),
                  {'L': (1.9, 0.2, 4.6), 'R': (-1.9, 0.2, 4.6)}, {'L': (3.4, 0.0, 6.4), 'R': (-3.2, 0.4, 5.4)},
                  {'L': (3.0, -0.2, 8.8), 'R': (-4.4, 0.2, 3.6)}, {'L': (1.1, 0, 0), 'R': (-1.1, 0, 0)},
                  {'L': (1.6, 0.2, -3.8), 'R': (-1.8, 1.6, -3.2)}, {'L': (2.4, 0.0, -7.0), 'R': (-3.0, 3.2, -5.6)}),
    'defeat': _pose((0, 0, 0), (0, 0.0, -4.4), (0, 0.0, -6.0), (0, 0.4, -8.0),
                    {'L': (1.9, 0.0, -4.6), 'R': (-1.9, 0.0, -4.6)}, {'L': (4.6, 0.0, -5.4), 'R': (-4.6, 0.0, -5.4)},
                    {'L': (7.0, 0.2, -6.4), 'R': (-7.0, 0.2, -6.4)}, {'L': (1.1, 0, 0), 'R': (-1.1, 0, 0)},
                    {'L': (1.2, 3.8, 0.4), 'R': (-1.2, 3.8, 0.4)}, {'L': (1.3, 7.6, 0.8), 'R': (-1.3, 7.6, 0.8)}),
    'crawl': _pose((0, 3.6, -2.6), (0, 3.8, 1.8), (0, 4.0, 3.2), (0, 3.8, 5.2),
                   {'L': (1.8, 3.8, 1.8), 'R': (-1.8, 3.8, 1.8)}, {'L': (2.0, 1.8, 2.4), 'R': (-2.0, 2.0, 3.0)},
                   {'L': (2.0, 0.0, 2.6), 'R': (-2.0, 0.0, 5.0)}, {'L': (1.2, 3.6, -2.6), 'R': (-1.2, 3.6, -2.6)},
                   {'L': (1.4, 0.0, -3.2), 'R': (-1.4, 0.0, -3.6)}, {'L': (1.6, 0.6, -5.8), 'R': (-1.6, 0.4, -6.2)}),
}
PARR = {k: np.array([POSES[k][j] for j in JK], float) for k in POSES}
PN = ['sit', 'slouch', 'roll', 'defeat', 'crawl']
SKIN_D, SKIN = CREAM_D, CREAM
LIMB_D, LIMB = CREAM_D + (hxa('#8C6A3E') - CREAM_D) * .35, CREAM + (CREAM_D - CREAM) * .35
TOR_D, TOR_L = CREAM_D + (hxa('#B08A4A') - CREAM_D) * .25, CREAM + (GOLD - CREAM) * .25

def figure_mesh(J, scale=2.6):
    """J: (16,3) joint array -> list of (quad, dark, lit)"""
    s = scale; P = {k: J[i] * s for i, k in enumerate(JK)}; out = []
    out += [(q, TOR_D, TOR_L) for q in seg_box(P['hips'] + [0, -0.6 * s, 0], P['chest'], 3.6 * s, 2.4 * s)]
    out += [(q, SKIN_D, SKIN) for q in seg_box(P['chest'], P['neck'], 1.2 * s)]
    out += [(q, SKIN_D, CREAM + (255 - CREAM) * .35) for q in ball(P['head'], 2.3 * s, 8, 4)]
    for sd in 'LR':
        sh, el, ha = P['sh' + sd], P['el' + sd], P['ha' + sd]
        out += [(q, LIMB_D, LIMB) for q in seg_box(P['chest'] * [0, 1, 1] + sh * [1, 0, 0], sh, 1.3 * s)]
        out += [(q, LIMB_D, LIMB) for q in seg_box(sh, el, 1.25 * s, ext=.3 * s)]
        out += [(q, LIMB_D, LIMB) for q in seg_box(el, ha, 1.05 * s, ext=.2 * s)]
        out += [(q, SKIN_D, SKIN) for q in ball(ha, 0.85 * s, 6, 3)]
        hp, kn, ft = P['hp' + sd], P['kn' + sd], P['ft' + sd]
        out += [(q, LIMB_D, LIMB) for q in seg_box(hp, kn, 1.6 * s, ext=.3 * s)]
        out += [(q, LIMB_D, LIMB) for q in seg_box(kn, ft, 1.3 * s, ext=.2 * s)]
        fd = ft - kn; fd = fd / (np.linalg.norm(fd) or 1)
        out += [(q, SKIN_D, SKIN + (CREAM_D - SKIN) * .3) for q in ball(ft + fd * 0.4 * s, 0.95 * s, 6, 3)]
    return out

def orient(Q, lean, roll, yaw):
    Q = np.array(Q, float)
    cx_, sx_ = math.cos(lean), math.sin(lean)
    y = Q[..., 1] * cx_ - Q[..., 2] * sx_; z = Q[..., 1] * sx_ + Q[..., 2] * cx_; Q[..., 1], Q[..., 2] = y, z
    cz_, sz_ = math.cos(roll), math.sin(roll)
    x = Q[..., 0] * cz_ - Q[..., 1] * sz_; y = Q[..., 0] * sz_ + Q[..., 1] * cz_; Q[..., 0], Q[..., 1] = x, y
    cy_, sy_ = math.cos(yaw), math.sin(yaw)
    x = Q[..., 0] * cy_ + Q[..., 2] * sy_; z = -Q[..., 0] * sy_ + Q[..., 2] * cy_; Q[..., 0], Q[..., 2] = x, z
    return Q

# ---------------------------------------------------------------- story keyframes
def on_ring(r, deg, y):
    t = D(deg); return np.array([r * math.cos(t), y, r * math.sin(t)])
def face_in(deg): return -D(deg) - math.pi / 2
def face_out(deg): return -D(deg) + math.pi / 2

# story, pose weights (sit, slouch, roll, defeat, crawl), position, yaw, lean, roll, spin(about body axis), camera(az, el, zoom, cy)
KEYS = [
    dict(s=0.00, w=(1, 0, 0, 0, 0), pos=on_ring(53.0, 238, 19.2), yaw=face_in(238) + D(70), lean=0, roll=0, spin=0, cam=(-18, 30, 1.38, CY + 14)),
    dict(s=0.28, w=(0, 1, 0, 0, 0), pos=on_ring(42.5, 318, 13.2), yaw=face_in(318) + D(25), lean=D(-12), roll=D(-30), spin=0, cam=(-14, 33, 1.42, CY + 14)),
    dict(s=0.58, w=(0, 0, 1, 0, 0), pos=on_ring(33.0, 20, 8.4), yaw=D(150), lean=0, roll=0, spin=0, cam=(-30, 56, 1.36, CY + 14)),
    dict(s=1.00, w=(0, 0, 0, 1, 0), pos=np.array([0.0, 2.2, -4.0]), yaw=D(180), lean=0, roll=0, spin=0, cam=(-8, 40, 1.55, CY + 8)),
    dict(s=1.35, w=(0, 0, 0, 0, 1), pos=on_ring(42.5, 250, 13.4), yaw=face_out(250) + D(90), lean=D(-16), roll=0, spin=0, cam=(-16, 34, 1.42, CY + 14)),
    dict(s=1.60, w=(1, 0, 0, 0, 0), pos=on_ring(53.0, 238, 19.2), yaw=face_in(238) + D(70), lean=0, roll=0, spin=0, cam=(-18, 30, 1.38, CY + 14)),
]
def _ang(a, b):
    d = (b - a + math.pi) % TAU - math.pi
    return d

SPIN_TURNS = 1.0
FIG_SCALE = 2.6
def story_state(story, t=0.0):
    p = story % CYCLE_LEN
    i = max(k for k in range(len(KEYS) - 1) if KEYS[k]['s'] <= p)
    A, B = KEYS[i], KEYS[i + 1]
    u = (p - A['s']) / (B['s'] - A['s']); f = ss(u)
    w = np.array(A['w']) * (1 - f) + np.array(B['w']) * f
    pos = A['pos'] * (1 - f) + B['pos'] * f
    # travel along the tiers: arc the path around the couch between keys (polar interpolation) where both are on the ring
    yaw = A['yaw'] + _ang(A['yaw'], B['yaw']) * f
    lean = A['lean'] + (B['lean'] - A['lean']) * f
    roll = A['roll'] + _ang(A['roll'], B['roll']) * f
    cam = [D(A['cam'][0]) + D(B['cam'][0] - A['cam'][0]) * f, D(A['cam'][1]) + D(B['cam'][1] - A['cam'][1]) * f,
           A['cam'][2] + (B['cam'][2] - A['cam'][2]) * f, A['cam'][3] + (B['cam'][3] - A['cam'][3]) * f]
    # rolling spin: one full turn over the slouch -> rolling -> defeat stretch (zero at the keys 0.28 and 1.00)
    spin = 0.0
    if 0.28 < p < 1.00:
        uu = (p - 0.28) / 0.72
        spin = TAU * math.sin(math.pi * uu) ** 2 * SPIN_TURNS      # 0 at the slouch & defeat keys, full turn(s) mid-roll
    J = sum(w[k] * PARR[PN[k]] for k in range(5))
    # idle life: tiny breathing / fidget (time-based, never story-dependent jumps)
    br = math.sin(t * 1.1)
    J = J.copy(); J[3] = J[3] + [0, 0.10 * br, 0]; J[1] = J[1] + [0, 0.06 * br, 0]
    return dict(p=p, w=w, pos=pos, yaw=yaw, lean=lean, roll=roll, spin=spin, cam=cam, J=J, seg=i, u=u)

class Cam:
    def __init__(s, az, el, zoom, cy):
        s.az, s.el, s.zoom, s.cy = az, el, zoom, cy
        s.t = np.array([0, 12, 0], float)
    def view(s, P):
        P = np.asarray(P, float) - s.t
        ca, sa = math.cos(s.az), math.sin(s.az)
        x = P[..., 0] * ca + P[..., 2] * sa; z = -P[..., 0] * sa + P[..., 2] * ca; y = P[..., 1]
        ce, se = math.cos(s.el), math.sin(s.el)
        return np.stack([x, y * ce - z * se, y * se + z * ce], -1)
    def proj(s, P):
        V = s.view(P)
        return np.stack([CX + V[..., 0] * s.zoom, s.cy - V[..., 1] * s.zoom], -1), V[..., 2]

def shade_col(n, dark, mid, lit):
    sh = clamp(float(n @ LIGHT) * .5 + .5)
    if n[1] < -0.3: sh *= .6
    return dark + (mid - dark) * ss(sh / .55) if sh < .55 else mid + (lit - mid) * ss((sh - .55) / .45)



# ------------------------------------------------------------------ packed static geometry (built once)
def _pack_static():
    parts, ground = build_static()
    Q, Dd, Mm, Ll = [], [], [], []
    for quads, d_, m_, l_, kind in parts:
        for q in quads:
            Q.append(q); Dd.append(d_); Mm.append(m_); Ll.append(l_)
    return np.array(Q, float), np.array(Dd, float), np.array(Mm, float), np.array(Ll, float), np.array(ground, float)
SQ, SD, SM, SL, GQ = _pack_static()
SNRM = np.cross(SQ[:, 2] - SQ[:, 0], SQ[:, 3] - SQ[:, 1]); SNRM /= np.linalg.norm(SNRM, axis=1, keepdims=True) + 1e-12
SCEN = SQ.mean(1)
# outer gray couch ring / base platform: purple velvet family, deeper than the tiers (Dec 20 tweak)
GCOL = tuple(int(v) for v in (V_DARK + (V_MID - V_DARK) * .42))
GEDGE = tuple(int(GCOL[j] + (BG[j] - GCOL[j]) * .28) for j in range(3))
BGL = BG.tolist()

def _basis_batch(Dv):
    L = np.linalg.norm(Dv, axis=1); u = Dv / np.where(L < 1e-6, 1, L)[:, None]
    up = np.where((np.abs(u[:, 1]) < 0.95)[:, None], np.array([0., 1., 0.]), np.array([0., 0., 1.]))
    x = np.cross(up, u); x /= np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-12)
    z = np.cross(x, u)
    return np.stack([x, u, z], 2)

def _seg_boxes(A, B, w, h, ext):
    A = np.asarray(A, float).reshape(-1, 3); B = np.asarray(B, float).reshape(-1, 3)
    d = B - A; L = np.linalg.norm(d, axis=1); ok = L >= 1e-6
    u = d / np.where(ok, L, 1)[:, None]
    a2 = A - u * ext; b2 = B + u * ext
    R = _basis_batch(d); c = (a2 + b2) / 2; Ln = np.linalg.norm(b2 - a2, axis=1)
    V = BOXV[None] * np.stack([np.full(len(A), w), Ln, np.full(len(A), h)], 1)[:, None, :]
    V = np.einsum('nvc,nkc->nvk', V, R) + c[:, None, :]
    return V[:, np.array(BOXF)].reshape(-1, 4, 3)[np.repeat(ok, 6)]

def _ball_tmpl(n, m):
    out = []
    for i in range(m):
        p0 = -math.pi / 2 + math.pi * i / m; p1 = -math.pi / 2 + math.pi * (i + 1) / m
        for j in range(n):
            t0 = TAU * j / n; t1 = TAU * (j + 1) / n
            out.append([[math.cos(p) * math.cos(t), math.sin(p), math.cos(p) * math.sin(t)] for p, t in ((p0, t0), (p0, t1), (p1, t1), (p1, t0))])
    return np.array(out)
BALL8 = _ball_tmpl(8, 4); BALL6 = _ball_tmpl(6, 3)
def _balls(C, r, tmpl):
    C = np.asarray(C, float).reshape(-1, 3)
    return (C[:, None, None, :] + r * tmpl[None]).reshape(-1, 4, 3)

HEAD_L = CREAM + (255 - CREAM) * .35
FOOT_L = SKIN + (CREAM_D - SKIN) * .3

def figure_fast(J, scale=2.6):
    """Vectorised twin of the storyboard figure: list of (quads array, dark, lit), identical geometry."""
    s = scale; P = {k: J[i] * s for i, k in enumerate(JK)}
    parts = [(  _seg_boxes([P['hips'] + [0, -0.6 * s, 0]], [P['chest']], 3.6 * s, 2.4 * s, 0), TOR_D, TOR_L),
             (_seg_boxes([P['chest']], [P['neck']], 1.2 * s, 1.2 * s, 0), SKIN_D, SKIN),
             (_balls([P['head']], 2.3 * s, BALL8), SKIN_D, HEAD_L)]
    A1, B1, A2, B2, A3, B3, HC, A4, B4, A5, B5, FC = [], [], [], [], [], [], [], [], [], [], [], []
    for sd in 'LR':
        sh, el, ha = P['sh' + sd], P['el' + sd], P['ha' + sd]
        A1.append(P['chest'] * [0, 1, 1] + sh * [1, 0, 0]); B1.append(sh)
        A2.append(sh); B2.append(el); A3.append(el); B3.append(ha); HC.append(ha)
        hp, kn, ft = P['hp' + sd], P['kn' + sd], P['ft' + sd]
        A4.append(hp); B4.append(kn); A5.append(kn); B5.append(ft)
        fd = ft - kn; fd = fd / (np.linalg.norm(fd) or 1); FC.append(ft + fd * 0.4 * s)
    parts.append((np.concatenate([_seg_boxes(A1, B1, 1.3 * s, 1.3 * s, 0), _seg_boxes(A2, B2, 1.25 * s, 1.25 * s, .3 * s),
                                  _seg_boxes(A3, B3, 1.05 * s, 1.05 * s, .2 * s), _seg_boxes(A4, B4, 1.6 * s, 1.6 * s, .3 * s),
                                  _seg_boxes(A5, B5, 1.3 * s, 1.3 * s, .2 * s)]), LIMB_D, LIMB))
    parts.append((_balls(HC, 0.85 * s, BALL6), SKIN_D, SKIN))
    parts.append((_balls(FC, 0.95 * s, BALL6), SKIN_D, FOOT_L))
    return parts

def _vview(cam, P):
    P = P - cam.t
    ca, sa = math.cos(cam.az), math.sin(cam.az)
    x = P[..., 0] * ca + P[..., 2] * sa; z = -P[..., 0] * sa + P[..., 2] * ca; y = P[..., 1]
    ce, se = math.cos(cam.el), math.sin(cam.el)
    return np.stack([x, y * ce - z * se, y * se + z * ce], -1)

def _vproj(cam, V):
    return np.stack([CX + V[..., 0] * cam.zoom, cam.cy - V[..., 1] * cam.zoom], -1)

def _shade_arr(nrm, Dd, Mm, Ll):
    sh = np.clip(nrm @ LIGHT * .5 + .5, 0, 1)
    sh = np.where(nrm[:, 1] < -0.3, sh * .6, sh)
    lo = (sh < .55)[:, None]
    return np.where(lo, Dd + (Mm - Dd) * ssv(sh / .55)[:, None], Mm + (Ll - Mm) * ssv((sh - .55) / .45)[:, None])

class Renderer:
    def __init__(s):
        s.su = pygame.Surface((W, H), 0, 32)
        s.bgc = {}; s.ovc = {}; s.txc = {}; s.liftc = {}
        try: s.fnum = pygame.font.Font(FONT, 34); s.flab = pygame.font.Font(FONT, 19)
        except Exception: s.fnum = pygame.font.Font(None, 40); s.flab = pygame.font.Font(None, 22)
        n2 = 212; yy, xx = np.mgrid[0:n2, 0:n2].astype(np.float32); d2 = np.hypot(xx - n2 / 2, yy - n2 / 2)
        s.lift_master = np.clip(1 - d2 / 105, 0, 1) ** 1.5
    def bg(s, mi):
        sf = s.bgc.get(mi)
        if sf is None:
            P = PALS[mi]; sf = pygame.Surface((W, H), 0, 32); sf.fill(P['bg'])
            delta = np.clip(np.array(P['lift'], float) - np.array(P['bg'], float), 0, 255)
            arr = (s.lift_master.T[:, :, None] * delta[None, None, :]).astype(np.uint8)
            sf.blit(pygame.surfarray.make_surface(arr), (CX - 106, CY - 106), special_flags=pygame.BLEND_RGB_ADD)
            s.bgc[mi] = sf
        return sf
    def lift(s, mi, k):
        """Extra soft purple-cloud breath: additive lift layer scaled by k (quantised, cached)."""
        q = int(round(k * 64))
        key = (mi, q); sf = s.liftc.get(key)
        if sf is None:
            P = PALS[mi]
            delta = np.clip(np.array(P['lift'], float) - np.array(P['bg'], float), 0, 255) * (q / 64.0)
            arr = (s.lift_master.T[:, :, None] * delta[None, None, :]).astype(np.uint8)
            sf = pygame.surfarray.make_surface(arr); s.liftc[key] = sf
        return sf
    def overlay(s, mi):
        sf = s.ovc.get(mi)
        if sf is None:
            P = PALS[mi]; key = (255, 0, 255)
            sf = pygame.Surface((W, STAGE_ROWS), 0, 32); sf.fill(P['out'])
            pygame.gfxdraw.filled_circle(sf, CX, CY, RING_R + RING_W // 2, P['out'])
            pygame.gfxdraw.aacircle(sf, CX, CY, RING_R + RING_W // 2, P['out'])
            pygame.gfxdraw.filled_circle(sf, CX, CY, RING_R - RING_W // 2, P['out'])
            pygame.gfxdraw.aacircle(sf, CX, CY, RING_R - RING_W // 2, P['out'])
            pygame.gfxdraw.filled_circle(sf, CX, CY, R, key)
            sf.set_colorkey(key)
            s.ovc[mi] = sf
        return sf
    def text(s, font, txt, col):
        k = (id(font), txt, col); t = s.txc.get(k)
        if t is None:
            t = font.render(txt, True, col)
            if len(s.txc) > 64: s.txc.clear()
            s.txc[k] = t
        return t
    def arc(s, frac, col):
        a0 = -math.pi / 2; n = max(2, int(90 * frac) + 1); th = np.linspace(a0, a0 + TAU * frac, n)
        r0, r1 = RING_R - 3, RING_R + 3
        outer = list(zip((CX + r1 * np.cos(th)).tolist(), (CY + r1 * np.sin(th)).tolist()))
        inner = list(zip((CX + r0 * np.cos(th[::-1])).tolist(), (CY + r0 * np.sin(th[::-1])).tolist()))
        pygame.draw.polygon(s.su, col, outer + inner)
        pygame.draw.aalines(s.su, col, False, outer); pygame.draw.aalines(s.su, col, False, inner)
    # ---- one frame ----
    def frame(s, st, _scene=None):
        sun = st.sun(); t = st.t
        mi = midx(st.m); su = s.su
        bi = ((mi + 4) // 8 * 8) % (NM - 1)          # background + chrome use 48 cyclic palette steps (cached once each)
        su.blit(s.bg(bi), (0, 0))
        # idle life: slow purple-cloud breathing (time-based, smooth)
        breath = .5 + .5 * math.sin(t * .42)
        su.blit(s.lift(bi, .16 * breath), (CX - 106, CY - 106), special_flags=pygame.BLEND_RGB_ADD)
        S = story_state(st.story, t)
        cam = Cam(*S['cam'])
        gp = _vproj(cam, _vview(cam, GQ))
        for p in gp:
            pts = p.tolist(); pygame.draw.polygon(su, GCOL, pts); pygame.draw.polygon(su, GEDGE, pts, 1)
        nv = _vview(cam, SCEN + SNRM) - _vview(cam, SCEN)
        vis = nv[:, 2] > 0
        nrm = np.where((nv[:, 2] < 0)[:, None], -SNRM, SNRM)
        col = _shade_arr(nrm, SD, SM, SL)
        idx = np.nonzero(vis)[0]
        VP = _vview(cam, SQ[idx]); SP = _vproj(cam, VP); DEP = VP[..., 2].mean(1); COL = col[idx]
        items = list(zip(DEP.tolist(), SP.tolist(), COL.tolist()))
        # the little person
        parts = figure_fast(S['J'], FIG_SCALE)
        FQ = np.concatenate([p[0] for p in parts])
        FD = np.concatenate([np.tile(p[1], (len(p[0]), 1)) for p in parts]); FL = np.concatenate([np.tile(p[2], (len(p[0]), 1)) for p in parts])
        if S['spin']:
            cs, sn = math.cos(S['spin']), math.sin(S['spin'])
            x = FQ[..., 0] * cs - FQ[..., 1] * sn; y = FQ[..., 0] * sn + FQ[..., 1] * cs
            FQ = FQ.copy(); FQ[..., 0], FQ[..., 1] = x, y
        FQ = orient(FQ, S['lean'], S['roll'], S['yaw']) + S['pos']
        fn = np.cross(FQ[:, 2] - FQ[:, 0], FQ[:, 3] - FQ[:, 1]); fn /= np.linalg.norm(fn, axis=1, keepdims=True) + 1e-12
        fc = FQ.mean(1)
        fv = _vview(cam, fc + fn) - _vview(cam, fc)
        fn = np.where((fv[:, 2] < 0)[:, None], -fn, fn)
        fcol = _shade_arr(fn, FD, FD + (FL - FD) * .5, FL)
        FVP = _vview(cam, FQ); FSP = _vproj(cam, FVP); FDEP = FVP[..., 2].mean(1)
        items += list(zip(FDEP.tolist(), FSP.tolist(), fcol.tolist()))
        items.sort(key=lambda it: it[0])
        for dep, pts, c in items:
            c0 = int(c[0]); c1 = int(c[1]); c2 = int(c[2])
            pygame.draw.polygon(su, (c0, c1, c2), pts)
            pygame.draw.polygon(su, (int(c0 + (BGL[0] - c0) * .28), int(c1 + (BGL[1] - c1) * .28), int(c2 + (BGL[2] - c2) * .28)), pts, 1)
        # visitors (HAT tap): one slow soft ring travelling outwards across the velvet
        for v in st.visitors:
            u = (t - v) / 6.0
            if 0 <= u < 1:
                rr = 8 + 50 * ss(u); al = .45 * math.sin(math.pi * u) ** 1.5
                th = np.linspace(0, TAU, 60)
                P3 = np.stack([rr * np.cos(th), np.full(60, 14.0), rr * np.sin(th)], -1)
                pts = _vproj(cam, _vview(cam, P3)).tolist()
                pygame.draw.aalines(su, tuple(int(V_LIT[j] + (HALO[j] - V_LIT[j]) * al) for j in range(3)), True, pts)
        # sunrise / lid: the scene rises softly into place
        # chrome
        su.blit(s.overlay(bi), (0, 0))
        prog = st.timer_frac()
        if prog > 0.002: s.arc(prog, KX.ring_gold(st, GOLD, PALS[bi]['out']))   # elapsed = gold; ~50 % dimmed while paused (RYA-7)
        pygame.gfxdraw.filled_circle(su, CX, CY - RING_R, 5, mixc(FRAME, (0, 0, 0), .5))
        pygame.gfxdraw.aacircle(su, CX, CY - RING_R, 5, KX.ring_gold(st, GOLD, PALS[bi]['out']))
        PO = PALS[bi]; su.fill(PO['out'], (0, STAGE_ROWS, W, H - STAGE_ROWS))
        la = st.label_amt(); ma, lb = 1 - ss(la * 2), ss(la * 2 - 1)
        if ma > .01:
            tx = s.text(s.fnum, st.minutes_text(), KX.soften_paused(mixc(PO['out'], WARM, ma), PO['out'], st))
            su.blit(tx, (CX - tx.get_width() // 2, 241))
        if lb > .01:
            tx = s.text(s.flab, VNAME[st.variant], mixc(PO['out'], WARM, lb))
            su.blit(tx, (CX - tx.get_width() // 2, 251))
        KX.draw_ui(su, st, PO['out'], label_amt=lb)
        return su

class State(LI.LidFade):
    def __init__(s, variant='A', fade_in=False):
        s.t = 0.0; s.variant = variant
        s.tk1 = s.tk2 = 0.0; s.tk3 = VOL_DEFAULT; s.k1 = s.k2 = 0.0; s.k3 = VOL_DEFAULT   # K1 story, K3 software volume
        s.yaw = 0.0; s.spin = 0.0; s.ph = 0.0
        s.press_t = {'x': -99.0, 'y': -99.0, 'g': -99.0}
        s.visitors = []; s.label_t = -99.0
        s.lid_init(fade_in)          # lid fade (lididle.LidFade): seamless reversals mid-fade
        s.length = 25; s.elapsed = 0.0; s.running = False; s.phase = 'idle'; s.brk = 0.0; s.brk_len = 5.0
        s.earned_base = 0.0; s.speed = float(os.environ.get('HEXBOX_TIMER_SPEED', '1'))
        s.fold = None; s.events = []; s.story = 0.0; s.timer_story = 0.0
        s.m = s.target_m()
    # --- derived ---
    def sun(s):
        return s.lid_level()         # lid fade level (reverses seamlessly if the lid changes mid-fade)
    def target_m(s):
        return palette_pos(s.story)     # the LED accent follows the cyclic couch story (K1 + focus timer)
    def ncharm(s):
        return 5
        return int(min(5, (s.earned_base + (s.elapsed if s.phase == 'focus' else 0)) // 5))
    def timer_frac(s):
        if s.phase == 'off': return 0.0
        if s.phase == 'break': return 1 - clamp(s.brk / s.brk_len, 0, 1)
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
        return 1 - (u - 2.8) / 1.2
    def stage(s):
        p = story_phase(s.story)
        return 0 if p < .35 else (1 if p < .70 else 2)        # jar & entry, zoom, circling
    # --- inputs ---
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
        sp_ = story_phase(s.story)
        gk = ss(clamp((sp_ - .45) / .25, 0, 1)) * (1.0 - ss(clamp((sp_ - 1.20) / .25, 0, 1)))   # circling / Ouroboros: full circling motion
        if gk > .001: s.yaw += dt * .14 * gk                          # the talisman ring turns slowly in 3D
        else: s.yaw = ease(s.yaw, round(s.yaw / TAU) * TAU, dt, 3.0)  # back in the jar: drift home to the profile view
        s.spin += dt * (.06 + .10 * gk)                               # the serpent's lap: ~25 s at full circle
        s.ph += dt * (.5 + .6 * story_wake(s.k1))
        # timer (minutes): advances story smoothly forward around the full circle
        if s.running:
            dmin = dt * s.speed / 60.0
            if s.phase == 'focus':
                before = s.elapsed; s.elapsed = min(s.elapsed + dmin, s.length)
                s.timer_story += (s.elapsed - before) / max(s.length, 1e-6) * CYCLE_LEN
                if int(before // 5) != int(s.elapsed // 5) and s.elapsed < s.length: s.events.append('five')
                if s.elapsed >= s.length:
                    s.events.append('finish'); s.earned_base += s.length
                    # RYA-12: clean end, no auto-break. Idle, elapsed 0 -> empty ring, duration unlocked.
                    # timer_story stays at a whole CYCLE_LEN (the story already closed its loop) so nothing jumps.
                    s.phase = 'idle'; s.running = False; s.elapsed = 0.0; s.brk = 0.0
                    KX.end_finished(s)                           # RYA-13: hold silence until the user interacts
        s.visitors = [v for v in s.visitors if s.t - v < 6.5]

# ------------------------------------------------------------------ sound
RATE = 22050
LOOP_S = 8.0
NLOOP = int(RATE * LOOP_S)
VOICE_SEMIS = [7, 12, 16, 19, 24]
STEP_MIDI = [50, 52, 55, 57, 60]          # A / C pitch steps (K3), pentatonic D E G A C, hum fundamentals 147-262 Hz
TIMBRE_MIDI = {'amber': 48, 'plum': 52, 'jade': 60}
NOTE_OFFS = [[12, 19, 24], [16, 21, 28], [14, 19, 26]]   # low / middle / high per stage (jar & entry, zoom, circling), pentatonic

# --- focus soundscapes (Dec 17, 2026): two pre-rendered seamless beds, equal-power crossfade (soundscape.py)
try: import soundscape as SC
except Exception: SC = None
SC_MODE = 'couch'
BED_GAIN = 2.0          # bed channel volume = sound_vol * BED_GAIN * lid * K1 wake * crossfade gain
HUM_MIX = 0.0            # Dec 22, 2026: legacy hum layer retired (Ryan approved); v3 soundscape beds play alone
# Giant Couch soundscape on the 1.6 Ouroboros loop (Dec 20, 2026): the shared 1.6 anchors of soundscape.py,
#   0.00 Stage 0, 0.45 Stage 1, 0.95 Stage 2 (Total Defeat), 1.30 Stage 3 (return arc), 1.60 == 0.00 Stage 0.
def scape_phase(st):
    """4-stage cyclic soundscape coordinate u in [0, 4) driven by live story loop (K1 + focus timer)."""
    if SC is None: return 0.0
    return SC.story_to_stage(st.story, CYCLE_LEN)
_BUFS = {}                                  # (timbre, midi) -> list of 8 int16 loop buffers (built once per process)
_NOTE_BUFS = {}
def mtof(m): return 440.0 * 2 ** ((m - 69) / 12)
def qf(f): return round(f * LOOP_S) / LOOP_S   # whole cycles per loop: seamless
TT = None
def _tt():
    global TT
    if TT is None: TT = np.arange(NLOOP) / RATE
    return TT
def _sines(parts):
    t = _tt(); y = np.zeros(NLOOP)
    for f, a in parts: y += a * np.sin(TAU * qf(f) * t)
    return y
def _hp_lp(y, lo=150.0, hi=3000.0):
    n = len(y); fr = np.fft.rfftfreq(n, 1 / RATE)
    return np.fft.irfft(np.fft.rfft(y) / np.sqrt(1 + (fr / hi) ** 4) * (1 - 1 / np.sqrt(1 + (fr / lo) ** 4)), n)
def _i16(y, peak=20000):
    y = y / (np.abs(y).max() + 1e-9) * peak; return np.clip(y, -32767, 32767).astype('<i2').tobytes()
def make_bank(timbre, midi):
    """8 seamless 8 s loops: core (pure tone), body (warm harmonics), beat (fifth + slow beating), 5 charm voices."""
    f0 = mtof(midi); t = _tt()
    if timbre == 'amber':                   # deep warm amber pad
        H1 = [(2 * f0, .55), (3 * f0, .32), (4 * f0, .1), (2 * f0 + .25, .3)]
        brightness = 1500.0
    elif timbre == 'jade':                  # airy, glassy
        H1 = [(2.76 * f0, .2), (2 * f0, .25), (5.4 * f0 / 2, .07), (f0 + .25, .35)]
        brightness = 3800.0
    elif timbre == 'plum':                  # warm low with soft bell tones
        H1 = [(2 * f0, .6), (3 * f0, .32), (4 * f0, .16), (5 * f0, .06)]
        brightness = 1900.0
    else:                                   # 'spirit' (A, C): a warm resonant hum
        H1 = [(2 * f0, .5), (3 * f0, .26), (1.5 * f0, .14), (4 * f0, .06), (2 * f0 + .25, .2)]
        brightness = 2200.0
    core = _hp_lp(_sines([(f0, 1.0)]), hi=brightness)
    body = _hp_lp(_sines(H1), hi=brightness)
    am = 1 - .35 * (.5 - .5 * np.cos(TAU * .5 * t))                       # slow gentle beat, 2 s
    beat = _hp_lp(_sines([(1.5 * f0, .6), (f0 + .25, .45), (2 * f0 + .375, .2)]) * am, hi=brightness)
    if timbre == 'plum':
        for k, (st, m) in enumerate(((0.0, midi + 24), (4.0, midi + 31))):
            fb = mtof(m); tt = (t - st) % LOOP_S; env = np.exp(-tt / 1.6) * (1 - np.exp(-tt / .006))
            beat = beat + .45 * env * (np.sin(TAU * fb * tt) + .3 * np.sin(TAU * fb * 2.4 * tt)) * (np.abs(beat).max() + 1e-9)
    out = [_i16(core), _i16(body), _i16(beat)]
    for i, semi in enumerate(VOICE_SEMIS):
        fv = f0 * 2 ** (semi / 12); swl = 1 - .45 * (.5 + .5 * np.cos(TAU * t / LOOP_S + i * 1.3))   # slow airy swell, 8 s
        parts = [(fv, 1.0), (2 * fv, .12)] if timbre != 'jade' else [(fv, 1.0), (2.76 * fv, .1)]
        out.append(_i16(_hp_lp(_sines(parts) * swl, hi=brightness), 16000))
    return out
NOTE_P = {'spirit': (3.4, [(1, 1, 2.0), (2, .22, .8), (3, .08, .4)], .008),
          'amber': (3.0, [(1, 1, 1.6), (2, .25, .7), (3, .08, .4)], .012),
          'plum': (4.0, [(1, 1, 2.6), (2.4, .35, 1.4), (3.9, .15, .8), (5.4, .06, .5)], .004),
          'jade': (2.8, [(1, 1, 1.5), (2.76, .25, .5), (5.4, .08, .25)], .005),
          'chime': (3.5, [(1, 1, 2.2), (2, .35, 1.2), (3, .15, .7), (4.2, .06, .4)], .004)}
def make_note(kind, midi):
    dur, parts, att = NOTE_P[kind]; n = int(RATE * dur); t = np.arange(n) / RATE; f0 = mtof(midi); y = np.zeros(n)
    for ratio, amp, tau in parts: y += amp * np.exp(-t / tau) * np.sin(TAU * f0 * ratio * t)
    y *= 1 - np.exp(-t / att); y *= np.clip((n - np.arange(n)) / (RATE * .03), 0, 1)
    pk = np.abs(y).max() + 1e-9
    fr = np.fft.rfftfreq(n, 1 / RATE); y = np.fft.irfft(np.fft.rfft(y) / np.sqrt(1 + (fr / 4000) ** 4) * (1 - 1 / np.sqrt(1 + (fr / 150) ** 4)), n)
    return np.clip(y / pk * 22000, -32767, 32767).astype('<i2').tobytes()

def bank_keys():
    return [('spirit', m) for m in STEP_MIDI] + [(k, v) for k, v in TIMBRE_MIDI.items()]
def note_keys():
    out = set()
    for tb, m in bank_keys():
        for offs in NOTE_OFFS:
            for o in offs: out.add((tb, m + o))
    out.add(('chime', 79)); out.add(('chime', 84)); out.add(('plum', 72))
    return sorted(out, key=lambda k: (k[0] != 'spirit', k))

class Sound:
    NBANK = 4
    def __init__(s, vol, log):
        s.vol = clamp(vol, 0, .3); s.vg = VOL_DEFAULT; s.log = log; s.alive = True; s.ready = False
        pygame.mixer.init(RATE, -16, 1, 4096); pygame.mixer.set_num_channels(s.NBANK * 8 + 4 + 12); pygame.mixer.set_reserved(s.NBANK * 8 + 4)
        s.sc = None; s.sc_beds = None; s.bed_ch = None; s.bed_last = None; s.ph = None; s.vq = []   # soundscape beds + voices
        s.slots = [None] * s.NBANK            # slot -> dict(key, chans, snds, lv, tgt)
        s.cache = {}                          # pygame Sounds (freed before mixer.quit)
        s.chans = None
        s.jobs = queue.Queue()
        threading.Thread(target=s._build, daemon=True).start()
    def _build(s):
        if SC is not None:
            try:
                r = SC.build(SC_MODE, s.log, on_beds=lambda b: setattr(s, 'sc_beds', b))
                s.sc_beds = r['beds']; s.vq = sorted(r['voices']); s.sc = r
            except Exception as e: s.log('%s soundscape build failed (%s)' % (SC_MODE, e))
        t0 = time.perf_counter()
        try:
            if SC is not None and s.sc_beds is not None and HUM_MIX <= 0.0:
                s.ready = True                          # legacy hum muted: skip building its unused loop banks
            else:
                for k in bank_keys():              # A/C's middle step first, then the rest
                    if not s.alive: return
                    if k not in _BUFS: _BUFS[k] = make_bank(*k)
                    if k == ('spirit', STEP_MIDI[2]) or k == bank_keys()[-1]: s.ready = True
            for k in note_keys():
                if not s.alive: return
                if k not in _NOTE_BUFS: _NOTE_BUFS[k] = make_note(*k)
            s.log('couch sound: %d loop banks + %d notes ready in %.1f s' % (len(_BUFS), len(_NOTE_BUFS), time.perf_counter() - t0))
        except Exception as e: s.log('couch sound build failed (%s)' % e)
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
        if not free:                                            # reuse the quietest bank that is not wanted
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
        want = {('spirit', STEP_MIDI[2]): 1.0}
        for k, v in want.items():
            if v > .01: s._slot_for(k)
        h = story_wake(st.k1); c = clamp(h / .7, 0, 1); cc = ss(c); g = clamp((h - .7) / .3, 0, 1)
        soft = ss(h / .45); full = ss((h - .4) / .6)
        lv = [0.0] * 8
        lv[0] = soft * .55 * (1 - cc) + cc * (.35 + .55 * soft) * (1 - .35 * g)   # core: the hum, then the one round tone
        lv[1] = soft * .40 * (1 - cc)                     # body: harmonics of the hum, deepening with Y
        lv[2] = full * .50 * (1 - cc)                                             # beat: fuller, slow beat
        np_ = st.ncharm()
        for i in range(5):
            q = ss((g - (.12 + .15 * i)) / .28) if i < np_ else 0.0
            lv[3 + i] = q * .30 * (.45 + .55 * soft)
        master = s.vol * vol_gain(st) * 1.1 * sun * (HUM_MIX if s.sc_beds is not None else 1.0)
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
        if s.sc:                                                # soundscape voices: K3 step picks the pitch, the blend picks the timbre
            step = 2; g = s._blend(st); out = []
            for b in (0, 1):
                if g[b] < .08: continue
                nm = SC.note_name(b, key_i, step, SC_MODE); s._voice(nm, .8 * g[b]); out.append(nm)
            return '+'.join(out)
        return s.press_note_old(st, key_i)
    def cue(s, name, gain):
        # Dec 22, 2026: K1 flourish ('cue_flourish') / timer-end chime ('cue_finish'); follows K3 volume + mute.
        if s.sc and name in s.sc['voices']: s._voice(name, gain); return name
        return None
    def visitor(s, st):
        if not s.sc: s.note('chime', 84, .5); return
        g = s._blend(st)
        for b in (0, 1):
            if g[b] >= .08: s._voice(SC.visitor_name(b, SC_MODE), .55 * g[b])
    def press_note_old(s, st, key_i):
        tb = 'spirit'; base = STEP_MIDI[2]                   # fixed middle pitch (K3 is volume now)
        m = base + NOTE_OFFS[st.stage()][key_i]; s.note(tb, m, .8); return f'{tb} {m}'
# ------------------------------------------------------------------ run
COMBO_WIN = 0.25         # a second knob down within this = a combo (it plays no note); the first note is never delayed
HOLD_S = 1.0
MIDTURN_S = 0.35         # a press this soon after turning the same knob is the encoder wobbling: no note
def run(a, board, spi, ctx=None):
    """Giant Couch mode. With ctx (app.run_modes) it returns the next top-level mode ('galaxy') or None when it stops."""
    pygame.init()
    logf = os.path.expanduser('~/hexbox/couch.log')
    def log(msg):
        line = f'{time.strftime("%Y-%m-%d %H:%M:%S")} {msg}'; print(line, flush=True)
        try:
            with open(logf, 'a') as f: f.write(line + '\n')
        except OSError: pass
    managed = ctx is not None; ctx = ctx if managed else {}
    variant = (ctx.get('couch_variant') or getattr(a, 'variant', None) or os.environ.get('HEXBOX_COUCH_VARIANT') or 'A').upper()
    if variant not in VARIANTS: variant = 'A'
    st = State(variant, fade_in=bool(ctx.get('fade_in')))
    E = ctx.get('engine')                            # share the focus timer with the other modes
    if E is not None:
        away = time.perf_counter() - ctx.get('away_t', time.perf_counter())
        st.length = E.length; st.running = E.running
        st.elapsed = min(E.elapsed + (away * E.speed / 60 if E.running else 0), E.length); st.speed = E.speed
    gstate = ctx.get('couch_state')
    if gstate: st.tk1 = st.k1 = gstate[0]; st.m = st.target_m()      # restore this theme's story position only
    # shared across mode switches: focus timer (K2) and software volume (K3)
    if 'timer' in ctx: st.load_timer(ctx['timer'], time.perf_counter() - ctx.get('away_t', time.perf_counter()))
    st.story = st.story_target()
    if 'vol' in ctx: st.tk3 = st.k3 = clamp(ctx['vol'], 0.0, 1.0)
    KX.init_state(st, ctx, 'couch')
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
    sim_hat = []                                     # testing only: HEXBOX_SIM_HAT='start:dur,...' (seconds from launch)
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
    snap = [False]
    try: signal.signal(signal.SIGUSR1, lambda *_: snap.__setitem__(0, True))
    except Exception: pass
    log(f'couch mode started: variant {variant} lcd={"yes" if board else "no"} sound={"yes" if snd else "no"} vol={a.sound_vol} fps={a.fps}')
    shots = os.environ.get('HEXBOX_SHOTS', ''); shot_dir, shot_ts = (shots.split(':')[0], [float(v) for v in shots.split(':')[1].split(',')]) if shots else ('', [])
    t0 = time.perf_counter(); last = t0; last_report = t0; n = 0; t_draw = t_conv = t_send = 0.0; late = 0; skipped = 0; dmax = 0.0; evn = 0
    budget = 1 / a.fps if a.fps > 0 else 0; tick = 0; prev_stage = prev_strip = None
    down = {}; combo = None; k1p = None; k3p = None; last_turn = {'x': -99.0, 'y': -99.0, 'g': -99.0}; hat_down = None; hat_folded = False; k2p = None
    phase = ('in', t0) if ctx.get('fade_in') else None; nxt = None; leaving = False
    deadline = ctx.get('deadline') or ((t0 + a.seconds) if a.seconds else None)
    if ctx.get('fade_in') and snd: snd.note('chime', 79, .4)
    elif snd: pass
    KI = {'x': 0, 'y': 1, 'g': 2}
    def ctl(msg): log('ctl: ' + msg)
    lid_idle = LI.LidIdle(board, log, 'couch')
    try:
        while True:
            now = time.perf_counter(); dt = clamp(now - last, 0, .1); last = now
            if deadline and now > deadline: break
            if lid_idle.idle:                                   # lid shut and dark: do nothing except listen for LID OPEN
                r_ = lid_idle.wait(pico, taps, deadline)
                if r_ == 'stop': break
                if r_ == 'open':
                    lid_idle.wake(st)
                    if snd: snd.note('plum', 72, .5)
                    last = time.perf_counter(); tick = 0; t0 = last
                continue
            for kind, k, v in pico.poll(now):
                evn += 1
                if kind == 'turn':
                    st.turn(k, v); last_turn[k] = now
                    KX.end_release(st)                       # RYA-13: any knob turn brings the sound back
                    if k == 'y': ctl(f'K2 turn {v:+d} -> duration {st.length} min' + (' (locked: timer started)' if st.timer_locked() else ' (idle, ready)'))
                elif kind == 'press':
                    if k == 'y': k2p = dict(t=now, ignore=(now - last_turn['y'] < MIDTURN_S), reset=False, combo=False)
                    others = [o for o in down if o != k]
                    down[k] = now
                    if others:
                        o = max(others, key=lambda z: down[z]); pair = frozenset((k, o))
                        combo = dict(pair=pair, start=now, fired=False)
                        if 'y' in pair and k2p is not None: k2p['combo'] = True
                        if 'x' in pair and k1p is not None: k1p['combo'] = True
                        if 'g' in pair and k3p is not None: k3p['combo'] = True
                        if now - down[o] <= COMBO_WIN: continue                      # a combo: no note of its own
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
                    if k == 'open' and snd: snd.note('plum', 72, .5)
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
                if not hat_ok[0]: st.visitors.append(st.t); continue
                if bk == 'down': hat_down = bt; hat_folded = False
                elif hat_down is not None:
                    held = bt - hat_down; hat_down = None
                    if not hat_folded:
                        st.visitors.append(st.t); ctl(f'HAT tap {held:.2f}s -> visitor')
                        if snd: snd.visitor(st)
            if hat_down is not None and not hat_folded and now - hat_down >= SS.HAT_HOLD_S:
                KX.end_release(st); hat_folded = True; st.start_fold(); ctl('HAT hold -> fold back to the quiet couch')
            if k1p is not None and 'x' in down and not k1p['ignore'] and not k1p['held'] and not k1p['combo'] and now - k1p['t'] >= KX.K1_HOLD_S and not leaving:
                k1p['held'] = True; KX.end_release(st); leaving = True; phase = ('out', now); ctl(f'K1 hold {now - k1p["t"]:.2f}s -> next scene')
                try: pygame.mixer.fadeout(int(SS.FADE_OUT_S * 1000))
                except Exception: pass
            if k2p is not None and 'y' in down and not k2p['ignore'] and not k2p['reset'] and not k2p['combo'] and now - k2p['t'] >= K2_HOLD_S:
                k2p['reset'] = True; st.reset_timer(); KX.end_release(st); ctl(f'K2 hold {now - k2p["t"]:.2f}s -> timer reset (idle, duration {st.length} min unlocked, story -> 0)')
            st.step(dt)
            for ev in st.events:
                ctl(f'timer {ev}')
                if ev == 'finish':                              # Dec 22, 2026: themed completion chime + calm finish glow
                    if snd: snd.cue('cue_finish', .9)
                    CU.trigger_finish(st)
                    ctl('timer finish -> completion chime + finish glow')
                elif snd: snd.note('chime', 79 if ev == 'five' else 84, .4 if ev == 'five' else .55)
            st.events.clear()
            sun = st.sun()
            mf = SS.fade_amt(now, phase) * (.04 + .96 * sun) if (st.lid or sun > 0) else 0.0   # lid closed: fades dark
            if snd and not leaving: snd.update(st, dt, sun)
            P = PALS[midx(st.m)]; led_set(tuple(v * .18 * sun * mf * (.25 + .75 * ss(story_wake(st.k1))) for v in P['c2']))   # dim at story rest, brightens with K1
            a1 = time.perf_counter(); su = rnd.frame(st)
            CU.draw(su, st, PALS[midx(st.m)], CX, CY)   # story-dial flare / timer finish glow (no-op when idle)
            a2 = time.perf_counter(); fb = to565(su, mf)
            a3 = time.perf_counter(); job = []
            stage = fb[:STAGE_ROWS]; strip = fb[STAGE_ROWS:]
            if prev_stage is None or not np.array_equal(stage, prev_stage): job.append((0, 0, W, STAGE_ROWS, stage.tobytes())); prev_stage = stage.copy()
            else: skipped += 1
            if prev_strip is None or not np.array_equal(strip, prev_strip): job.append((0, STAGE_ROWS, W, H, strip.tobytes())); prev_strip = strip.copy()
            if job: q.put(job)
            if not st.lid and sun <= 0.0 and not lid_idle.idle and not leaving:   # fade reached pure black, lid still shut
                lid_idle.enter(q, led_set)
            if phase and phase[0] == 'out' and now - phase[1] >= SS.FADE_OUT_S: nxt = 'galaxy'; break
            elif phase and phase[0] == 'in' and now - phase[1] >= SS.FADE_IN_S: phase = None
            a4 = time.perf_counter()
            dd = a2 - a1; dmax = max(dmax, dd); t_draw += dd; t_conv += a3 - a2; t_send += a4 - a3; n += 1
            if snap[0]:
                snap[0] = False; os.makedirs('/tmp/hexbox-shots', exist_ok=True)
                p = '/tmp/hexbox-shots/couch-%s-%s.png' % (st.variant, time.strftime('%H%M%S')); pygame.image.save(su, p); log('snapshot ' + p)
            for v in list(shot_ts):
                if st.t >= v:
                    shot_ts.remove(v); pygame.image.save(su, os.path.join(shot_dir, 'couch-%s-%05.1f.png' % (st.variant, v)))
            if now - last_report >= 5:
                el = time.perf_counter() - last_report
                print(f't={st.t:6.1f}s  {n / el:5.1f} fps   draw {1000 * t_draw / n:5.1f} ms (max {1000 * dmax:5.1f})  565 {1000 * t_conv / n:4.1f} ms  '
                      f'send {1000 * send_ms[0] / n:5.1f} ms (wait {1000 * t_send / n:4.1f})  late {late}  same {skipped}  '
                      f'variant {st.variant} k1 {st.k1:.2f} k2 {st.k2:.2f} k3 {st.k3:.2f} m {st.m:.2f} charms {st.ncharm()}  '
                      f'pico {"on" if pico.connected else "off"} ev {evn}  timer {st.phase} {st.elapsed:5.2f}/{st.length}{"" if st.running else " paused"}  '
                      f'sound {"ready" if (snd and snd.ready) else "off"}', flush=True)
                last_report = time.perf_counter(); n = 0; t_draw = t_conv = t_send = 0.0; late = skipped = 0; send_ms[0] = 0.0; dmax = 0.0
            if budget:
                tick += 1; due_t = t0 + tick * budget; spare = due_t - time.perf_counter()
                if spare > 0: time.sleep(spare)
                else: late += 1; tick = int((time.perf_counter() - t0) / budget)
    except KeyboardInterrupt: pass
    finally:
        log('couch mode stopped' + (f' (switching to {nxt})' if nxt else ''))
        try: q.put(None, timeout=1); sth.join(timeout=2)
        except Exception: pass
        if snd: snd.close()
        if managed:
            ctx['couch_variant'] = st.variant; ctx['couch_state'] = (st.tk1, st.tk2, st.tk3); ctx['timer'] = st.timer_state(); ctx['vol'] = st.tk3; KX.save_ctx(st, ctx)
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
