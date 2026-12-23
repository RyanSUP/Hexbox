"""Galaxy mode for the Hexbox (--mode galaxy): one dark crystal -> wireframe mesh ball -> galaxy (Dec 16, 2026).

Built from the round 6 design (panel/crystal-galaxy-round6/). Three variants, flipped live:
  A  Crystal to Galaxy  - the palette follows the stage: Deep Space crystal, Bioluminescent mesh ball, Ember & Frost galaxy.
  B  Mood Dial Orrery   - K3 is a mood dial that blends the three palettes (each with its own sound); galaxy = calm orrery.
  C  Focus Sunset       - the palette drifts with the focus timer; one planet earned per 5 focus minutes; K2 shows them.

    python3 app.py --mode galaxy --variant A --sound --sound-vol 0.25     (or env HEXBOX_GALAXY_VARIANT=B)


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
  K1 turn  hum: silence -> soft hum -> fuller hum with a slow beat; slow rings slide along the crystal, a gentle sway
  K2 turn  first half: corners pull in to a wireframe mesh ball (the hum narrows to one round tone);
           second half: the ball shrinks to a core and planets spin out (each planet adds a soft voice)
  K3 turn  A, C: pitch (higher = taller, slimmer crystal, smaller ball).  B: mood (Deep Space -> Bioluminescent -> Ember)
  K1 / K2 / K3 press  fixed low / middle / high note for the current spot, played the instant the knob goes down,
           with a slow glow swell (0.35 s up, 1.5 s fade): K1 the core, K2 a vibration ring, K3 the planets / crystal tips
  Hold K1+K3 1 s  switch to the other top-level mode (galaxy <-> snakewine)
  Hold K1+K2 1 s  next variant A -> B -> C -> A (its name fades in where the minutes are)
  Hold K2+K3 1 s  start / pause the focus timer; keep holding and turn K1 to set the minutes
  HAT tap  a visitor (soft bell, slow ring).   HAT hold (0.5 s+)  the galaxy folds back into the sleeping crystal (~4 s)
  Lid closed: fades dark.  Lid open: sunrise.
A second knob going down within 0.25 s of the first counts as a combo and plays no note of its own; the first note is never delayed.
Comfort: no flashes, flicker, twinkle, grain or noise; slow eased motion; fixed 30 fps clock; glows are pre-rendered sprites.
Testing: HEXBOX_SHOTS='dir:t1,t2' saves frames; SIGUSR1 saves the current frame to /tmp/hexbox-shots/.
"""
import math, os, sys, time, threading, queue, signal, collections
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
MCX, MCY = 76, 86       # centre of the small mesh layer
GTINT_BUDGET = int(os.environ.get('HEXBOX_GLOW_CACHE_MB', '6')) * 1024 * 1024   # tinted-glow cache cap (bytes)
MESH_STEPS = 180        # mesh-ball wireframe cached every 2 degrees of turn (the ball turns ~12 degrees a second)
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
PAL_CYCLE = 3.0          # 0=Deep Space, 1=Bio, 2=Ember, 2.5=Nebula Cool-Down -> 3.0==0.0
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
VNAME = {'A': 'A  Crystal to Galaxy', 'B': 'B  Mood Dial Orrery', 'C': 'C  Focus Sunset'}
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

PAL_HEX = [dict(bg='#07080F', c1='#3E3A7A', c2='#6A4FA3', vib='#7FD6E0', mesh='#8C7FD0', p1='#E8A65A', p2='#D98A9A'),   # 0: Deep Space
           dict(bg='#141618', c1='#1F8A8A', c2='#2E6BE6', vib='#BFF26B', mesh='#E8FFE0', p1='#D94FB0', p2='#E6B93C'),   # 1: Bioluminescent Night
           dict(bg='#140D0A', c1='#EEF3F7', c2='#A9C6E0', vib='#F2A070', mesh='#F27F6E', p1='#C8463C', p2='#C9CED6'),   # 2: Ember & Frost
           dict(bg='#0B0912', c1='#6A4FA3', c2='#C08A9A', vib='#F2A070', mesh='#8C6A9E', p1='#C08A9A', p2='#8C6A9E')]   # 3: Nebula Cool-Down (return midpoint)
PKEYS = list(PAL_HEX[0])
NM = 385                                    # cyclic palette steps: 0 (Deep) .. 1 (Bio) .. 2 (Ember) .. 2.5 (Cool-Down) .. 3==0
NV, NSH = 24, 32                            # face visibility x shading steps
def m_to_w(m):
    m = m % PAL_CYCLE
    if m <= 1.0: f = ss(m); return [1.0 - f, f, 0.0, 0.0]
    if m <= 2.0: f = ss(m - 1.0); return [0.0, 1.0 - f, f, 0.0]
    if m <= 2.5: f = ss((m - 2.0) * 2.0); return [0.0, 0.0, 1.0 - f, f]
    f = ss((m - 2.5) * 2.0); return [f, 0.0, 0.0, 1.0 - f]
def _build_luts():
    ms = np.linspace(0, PAL_CYCLE, NM); Wt = np.array([m_to_w(m) for m in ms])   # (NM, 4)
    ok = {k: np.array([to_ok(np.array(hx(PAL_HEX[i][k]), float)) for i in range(4)]) for k in PKEYS}   # (4, 3)
    P = {k: Wt @ ok[k] for k in PKEYS}                                           # (NM, 3) OKLab, weighted blend
    white = to_ok(np.array([255., 255., 255.])); black = to_ok(np.array([0., 0., 0.])); star = to_ok(np.array([255., 250., 235.]))
    D = {k: P[k] for k in PKEYS}
    D['lift'] = okmix_v(P['bg'], P['c1'], .22)
    D['out'] = okmix_v(P['bg'], black, .35)
    D['edge'] = okmix_v(P['c2'], white, .35)
    D['arm'] = okmix_v(P['mesh'], P['vib'], .35)
    D['armdot'] = okmix_v(D['arm'], white, .4)
    D['star'] = okmix_v(P['mesh'], star, .6)
    D['meshdot'] = okmix_v(P['mesh'], white, .3)
    for pk in ('p1', 'p2'):
        D[pk + 'd'] = okmix_v(P[pk], P['bg'], .55); D[pk + 'h'] = okmix_v(P[pk], white, .45)
        D[pk + 'r'] = okmix_v(P[pk], P['mesh'], .5)
    rgb = {k: from_ok(v) for k, v in D.items()}
    pals = [{k: tuple(int(x) for x in rgb[k][i]) for k in rgb} for i in range(NM)]
    # faces: shade c1 -> c2 (sh^1.4), a soft white sheen on the lit faces, then towards the background by visibility
    sh = np.linspace(0, 1, NSH); vv = np.linspace(0, 1, NV)
    base = okmix_v(P['c1'][:, None, :], P['c2'][:, None, :], (sh ** 1.4)[None, :, None])            # (NM, NSH, 3)
    base = base[:, None, :, :].repeat(NV, 1)                                                           # (NM, NV, NSH, 3)
    hl = (np.clip(sh - .82, 0, None) * .9)[None, None, :, None] * vv[None, :, None, None]
    base = okmix_v(base, white, hl)
    face = okmix_v(P['bg'][:, None, None, :], base, vv[None, :, None, None])
    return pals, from_ok(face), Wt
PALS, FACE, PALW = _build_luts()
def midx(m): return int(round((m % PAL_CYCLE) / PAL_CYCLE * (NM - 1))) % (NM - 1)

# ------------------------------------------------------------------ the 3D crystal / mesh ball (vectorised round6.body_grid)
NL, NR = 18, 12
TILT = .32
TJ = np.arange(NL) * TAU / NL
HEXR = math.cos(math.pi / 6) / np.cos((TJ % (math.pi / 3)) - math.pi / 6)
TI = np.arange(NR + 1) / NR
SIN_T = np.sin(math.pi * TI)
COS_J, SIN_J, SIN3J = np.cos(TJ), np.sin(TJ), np.sin(3 * TJ)
LIGHT = np.array([-.5, .55, .66]); LIGHT = LIGHT / np.linalg.norm(LIGHT)
CRYSTAL_LIFT = .92      # Dec 22, 2026 (Ryan): resting opening crystal was near-black (face visibility .35); lift it
CRYSTAL_HOLD = .30      # Dec 19, 2026 (Ryan): the opening stays a faceted crystal from story 0.0 to 0.30,
                        # waking from calm rest into a smooth in-place harmonic resonance, before it morphs.
VIB_TUNE = 1.35         # resonance hum phase rate (x ph): slow, ~0.2-0.3 Hz, never a fast jitter
def crystal_vib(story, lid_open=1.0):
    """Opening crystal resonance envelope 0..1: 0 at calm rest (story 0), swells through the hold, eases out as the
    crystal starts morphing (gone by ~0.40). A function of story only, so stills and scrubs are smooth and repeatable."""
    p = story % CYCLE_LEN
    if p >= .40: return 0.0
    return ss(p / .13) * (1.0 - ss((p - .28) / .12)) * lid_open
def body_grid(c, hum, pitch, ph, scale, vib=0.0):
    cc = ss(c)
    hr, cap, rad = 30 * (.85 + .3 * pitch), 32 * (.85 + .3 * pitch), 27 * (1.1 - .2 * pitch)
    Rs = 46 * (1.0 - .12 * pitch)
    yc = np.where(TI <= .25, -(hr + cap) + cap * TI / .25, np.where(TI < .75, -hr + 2 * hr * (TI - .25) / .5, hr + cap * (TI - .75) / .25))
    sc = np.where(TI <= .25, TI / .25, np.where(TI < .75, 1.0, (1 - TI) / .25))
    ys, sr = -np.cos(math.pi * TI) * Rs, SIN_T * Rs
    rc = rad * sc[:, None] * HEXR[None, :]
    r = rc + (sr[:, None] - rc) * cc
    y = yc + (ys - yc) * cc
    r = r + hum * 1.6 * SIN_T[:, None] * np.sin(3 * TJ + ph)[None, :] * (1 - .5 * cc)
    r = r * (1 + hum * .025 * math.sin(ph * .5)) * scale
    if vib > 0.0:                                           # opening crystal: smooth facet ripple + breathing girth
        vp = ph * VIB_TUNE; vv = vib * (1 - cc)
        r = r + vv * 3.4 * SIN_T[:, None] * np.sin(3 * TJ + vp)[None, :]
        r = r + vv * 1.4 * np.sin(2 * math.pi * TI - .8 * vp)[:, None] * (1 - .5 * SIN_T)[:, None]
        r = r * (1 + vv * .035 * math.sin(vp * .5))
    G = np.empty((NR + 1, NL, 3))
    G[..., 0] = r * COS_J[None, :]; G[..., 1] = (y * scale)[:, None]; G[..., 2] = r * SIN_J[None, :]
    return G
def xform(P, a, b):
    ca, sa, cb, sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b)
    x, y, z = P[..., 0], P[..., 1], P[..., 2]
    x2, z2 = x * ca + z * sa, -x * sa + z * ca
    y3, z3 = y * cb - z2 * sb, y * sb + z2 * cb
    return np.stack([x2, y3, z3], -1)

# ------------------------------------------------------------------ galaxy layout (round6)
PLANETS = [(30, .6, 3.4, 'p1'), (44, 2.5, 5.2, 'p2'), (58, 4.2, 4.0, 'p1'), (72, 5.6, 6.4, 'p2'), (88, 1.4, 4.4, 'p1')]
FLAT, GROT = .42, -.22
CG, SG = math.cos(GROT), math.sin(GROT)
def gpos(cen, r, th):
    x, y = r * math.cos(th), r * math.sin(th) * FLAT
    return (cen[0] + x * CG - y * SG, cen[1] + x * SG + y * CG)
ORB_T = np.linspace(0, TAU, 73)
STARS = [(-.78, -.52, 1.0), (-.55, -.80, 1.3), (-.30, -.66, .9), (.22, -.84, 1.0), (.58, -.72, 1.3), (.82, -.40, .9),
         (-.86, .10, .9), (.86, .18, 1.0), (-.70, .58, .9), (.66, .62, 1.0), (-.12, .86, .9), (.40, .80, .9)]

def swell(t_since):
    """Press glow envelope: 0.35 s smooth rise, 1.5 s smooth fade. Never a flash."""
    if t_since < 0 or t_since > 1.85: return 0.0
    if t_since < .35: return ss(t_since / .35)
    return 1 - ss((t_since - .35) / 1.5)

# ------------------------------------------------------------------ renderer
class Renderer:
    def __init__(s):
        s.su = pygame.Surface((W, H), 0, 32)
        s.bgc = {}; s.ovc = {}; s.glc = {}; s.txc = {}
        try: s.fnum = pygame.font.Font(FONT, 34); s.flab = pygame.font.Font(FONT, 19)
        except Exception: s.fnum = pygame.font.Font(None, 40); s.flab = pygame.font.Font(None, 22)
        n = 128; yy, xx = np.mgrid[0:n, 0:n].astype(np.float32); d = np.hypot(xx - (n - 1) / 2, yy - (n - 1) / 2) / ((n - 1) / 2)
        g = np.exp(-(d / .42) ** 2 * 1.0) * np.clip(1 - d, 0, 1) ** .5
        a = np.clip(g * 255, 0, 255).astype(np.uint8)
        s.mjob = None; s.mstop = False
        threading.Thread(target=s._mesh_worker, daemon=True).start()
        s.mlayer = None; s.mgeo = None; s.mhist = []; s.mtint = {}; s.steady = False; s.gsig = None
        s.glow_master = pygame.surfarray.make_surface(np.repeat(a.T[:, :, None], 3, 2))
        s.gtint = collections.OrderedDict(); s.gtint_bytes = 0     # tinted glow sprites (LRU, byte budget)
        s.gcache = None; s.ridge_cache = None
        s.ret_layer = None; s.spc = {}; s.main_su = None; s.cline = None
        n2 = 212; yy, xx = np.mgrid[0:n2, 0:n2].astype(np.float32); d2 = np.hypot(xx - n2 / 2, yy - n2 / 2)
        la = np.clip(1 - d2 / 105, 0, 1) ** 1.5
        s.lift_master = np.repeat(la.T[:, :, None], 3, 2)        # float, used per palette step (cached)
    # ---- cached layers ----
    def bg(s, mi):
        sf = s.bgc.get(mi)
        if sf is None:
            P = PALS[mi]; sf = pygame.Surface((W, H), 0, 32); sf.fill(P['bg'])
            delta = np.clip(np.array(P['lift'], float) - np.array(P['bg'], float), 0, 255)
            arr = (s.lift_master * delta[None, None, :]).astype(np.uint8)
            sf.blit(pygame.surfarray.make_surface(arr), (CX - 106, CY - 106), special_flags=pygame.BLEND_RGB_ADD)
            for sx, sy, rr in STARS:                                   # still stars, never twinkle
                x, y = CX + sx * R * .93, CY + sy * R * .93
                pygame.gfxdraw.filled_circle(sf, int(round(x)), int(round(y)), 1, mixc(P['bg'], P['star'], .5 * rr))
            s.bgc[mi] = sf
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
    def glow(s, col, a, cen, rad):
        """Additive pre-rendered soft glow (a tinted sprite), capped and never full white."""
        if a <= .01 or rad < 2: return
        r = int(rad); spr = s.glc.get(r)
        if spr is None:
            spr = pygame.transform.smoothscale(s.glow_master, (2 * r, 2 * r)); s.glc[r] = spr
        a = clamp(a, 0, .6)
        tint = (int(col[0] * a), int(col[1] * a), int(col[2] * a))
        # Dec 22, 2026 (stutter fix): the tinted glow depends only on (radius, tint), and those repeat on ~94% of draws,
        # so keep the tinted sprites instead of copy + RGB_MULT every frame. Same pixels: identical output.
        key = (r,) + tint; tc = s.gtint; t = tc.get(key)
        if t is None:
            t = spr.copy()
            t.fill(tint, special_flags=pygame.BLEND_RGB_MULT)
            nb = 4 * (2 * r) * (2 * r)
            while tc and s.gtint_bytes + nb > GTINT_BUDGET:
                ok, ov = tc.popitem(last=False); s.gtint_bytes -= ov[1]
            tc[key] = (t, nb); s.gtint_bytes += nb
        else:
            tc.move_to_end(key); t = t[0]
        s.su.blit(t, (int(cen[0]) - r, int(cen[1]) - r), special_flags=pygame.BLEND_RGB_ADD)
    def text(s, font, txt, col):
        k = (id(font), txt, col); t = s.txc.get(k)
        if t is None:
            t = font.render(txt, True, col)
            if len(s.txc) > 64: s.txc.clear()
            s.txc[k] = t
        return t
    def line(s, pts, col, halo=None, hw=0, thick=True):
        if len(pts) < 2: return
        su = s.su
        if halo is not None and hw > 1: pygame.draw.lines(su, halo, False, pts, hw)
        pygame.draw.aalines(su, col, False, pts)
        if thick: pygame.draw.aalines(su, col, False, [(x + .5, y + .5) for x, y in pts])
    # ---- one frame ----
    def frame(s, st):
        mi = midx(st.m); P = PALS[mi]; su = s.su; bgc = P['bg']
        bi = ((mi + 4) // 8 * 8) % (NM - 1)          # background + chrome use 48 cyclic palette steps (cached once each)
        su.blit(s.bg(bi), (0, 0)); s.msh = None
        sun = st.sun()
        mood = story_wake(st.k1)                     # K1 = sound & mood: glow / ambient energy (wraps smoothly)
        sp_ = story_phase(st.story)                  # cyclic story phase 0..1 (forward) -> 1..1.6 (3-beat return arc)
        ret = 0.0 if sp_ <= 1.0 else (sp_ - 1.0) / RETURN_LEN
        pitch = .5                                   # fixed middle pitch (K3 is volume now)
        if ret <= 0.0:
            k1 = sp_
            # opening crystal hold 0..CRYSTAL_HOLD (c = g = 0), then the old 0..1 arc (crystal -> mesh ball -> galaxy)
            # is replayed smoothly across CRYSTAL_HOLD..1, so story 1.0 is exactly the old story 1.0.
            u = 0.0 if k1 <= CRYSTAL_HOLD else (k1 - CRYSTAL_HOLD) / (1.0 - CRYSTAL_HOLD)
            c = clamp(u / .5, 0, 1); g = clamp((u - .5) / .5, 0, 1); gg = ss(g)
            scale = (1 - .55 * gg) * (1 - .12 * (pitch - .5) * ss(c))
            ang_off = g * 2.0
            pull = 0.0; cond = 0.0; k_body = u
        else:
            # 3-beat return arc (Nebula Cool-Down): +1 Gravity Pull -> +2 Stardust Condensation -> +3 Crystal Re-Form
            t1 = ss(ret / .38)
            t2 = ss((ret - .28) / .44)
            t3 = ss((ret - .66) / .34)
            pull = t1
            cond = math.sin(math.pi * t2) * (1.0 - .35 * t3)
            # Return arc (storyboard beats +1 Gravity Pull, +2 Stardust Condensation, +3 Crystal Re-Form):
            # the mesh ball collapses into a small hex crystal core early in beat +1 (done by ret .28), the core
            # stays small through +1/+2 and grows to the full tall crystal across beat +3.
            # Return arc (Ryan, Dec 18): +1 Zoom Out to Galaxy -> +2 Crystal Constellation -> +3 Materialize.
            # The planetary system keeps its exact story-1.0 shape (mesh ball + orbits + planets) and is drawn on a
            # layer that the camera zooms out; the tall crystal comes back in beat +3 (drawn separately below).
            c = 1.0; g = 1.0; gg = ss(g)
            scale = 1 - .55                          # = story 1.0 scale at fixed middle pitch
            ang_off = 2.0                            # = story 1.0 orientation (yaw keeps turning slowly)
            k_body = 1.0
        lift = (1 - sun) * R * 1.1
        cen = (CX, CY - 2 + lift)
        t = st.t
        a = .55 + st.yaw
        sway = .05 * ss(mood) * math.sin(t * .45)
        b = TILT + sway
        vib = crystal_vib(st.story, sun) if ret <= 0.0 else 0.0
        vp = st.ph * VIB_TUNE
        if vib > 0.0:                                   # gentle in-place lateral sway, tilt resonance and vertical bob
            cen = (cen[0] + 2.2 * vib * math.sin(vp * .5), cen[1] + 1.8 * vib * math.sin(vp * .7 + 1.0))
            b = b + .045 * vib * math.sin(vp * .6 + .5)
            a = a + .06 * vib * math.sin(vp * .45)
        ph = st.ph
        vg = 1 - .4 * PALW[mi][1]                                  # Bioluminescent lime stays faint
        pr = {k: swell(t - st.press_t[k]) for k in 'xyg'}
        style = 'spiral'
        nplan = st.nplan()
        spin = st.spin
        # galaxy, back half (with inward gravity pull during return beat +1)
        if g > 0.005 and ret <= 0.0: s.galaxy(P, cen, g, spin, style, nplan, pr['g'], back=True, vg=vg, pull=pull)
        if ret > 0.0:
            s.ret_space(bi, ret, sun)                    # deep-space starfield + soft nebula band opens up as we zoom out
            lay = s.ret_layer
            if lay is None: lay = s.ret_layer = pygame.Surface((W, H), pygame.SRCALPHA, 32)
            lay.blit(s.bg(bi), (0, 0))
            s.main_su = su; s.su = lay                   # the story-1.0 planetary system is drawn on its own layer
            s.galaxy(P, cen, g, spin, style, nplan, pr['g'], back=True, vg=vg, pull=0.0)
        hum = mood * (1 - .4 * g)
        rad = 30 * scale * (1 + .5 * ss(c)); height = 52 * scale
        nring = 0 if hum < .04 else int(round(1 + 3 * hum))
        if pr['y'] > 0 and nring == 0: nring = 1
        if nring: s.rings(P, cen, b, hum, ph, rad, height, nring, pr['y'], False, vg)
        s.mstep = int(round((st.yaw % TAU) / TAU * MESH_STEPS)) % MESH_STEPS
        sig = (round(c, 3), round(pitch, 3), round(scale, 3), round(k_body, 3), round(b, 3), round(g, 2))
        s.g_ = g; s.steady = sig == s.gsig; s.gsig = sig; s.pitch_ = pitch; s.scale_ = scale; s.b_ = b; s.ph_ = ph
        G = body_grid(c, k_body, pitch, ph, scale, vib)
        gp = (round(pitch, 4), round(c, 4))
        if s.gcache is not None and s.gcache[0] == gp and abs(hum - s.gcache[1]) < .004: G = s.gcache[2]
        T = xform(G, a + ang_off, b)
        s.body(P, mi, T, c, k_body, cen, sun)
        if s.msh is not None and g <= 0.005: s.su.blit(s.msh, (int(round(cen[0])) - s.msh_off[0], int(round(cen[1])) - s.msh_off[1]), special_flags=pygame.BLEND_RGB_ADD)
        if nring: s.rings(P, cen, b, hum, ph, rad, height, nring, pr['y'], True, vg)
        if s.msh is not None and g > 0.005: s.su.blit(s.msh, (int(round(cen[0])) - s.msh_off[0], int(round(cen[1])) - s.msh_off[1]), special_flags=pygame.BLEND_RGB_ADD)     # galaxy stage: the core sits in front of the orbits
        if g > 0.005 and ret <= 0.0: s.galaxy(P, cen, g, spin, style, nplan, pr['g'], back=False, vg=vg, pull=pull)
        elif ret > 0.0:
            s.galaxy(P, cen, g, spin, style, nplan, pr['g'], back=False, vg=vg, pull=0.0)
        # glows (pre-rendered sprites, additive, slow)
        if mood > .05: s.glow(P['vib'], .10 * mood * vg, cen, 40 * scale + 14)
        if vib > .01: s.crystal_resonance(P, cen, vib, vp, vg, sun)
        if pr['x'] > 0: s.glow(P['vib'], .42 * pr['x'] * (.6 + .4 * vg), cen, 34 * scale + 10)
        if pr['g'] > 0 and g < .25:                                 # K3 before the galaxy: the crystal tips swell
            top = T[NR].mean(0); bot = T[0].mean(0); f = pr['g'] * (1 - g / .25)
            for p in (top, bot): s.glow(P['c2'], .45 * f, (cen[0] + p[0], cen[1] - p[1]), 16)
        if ret > 0.0:
            s.su = s.main_su
            s.ret_compose(bi, ret, cen)                  # zoom the planetary system out into a distant star, then let it fade
            mat = ss((ret - .66) / .30)                  # beat +3: the dark faceted crystal materializes
            Tc = None
            if mat > .003:
                ang_c = 2.0 + (TAU - 2.0) * ss(ret)     # keeps turning forward smoothly; lands on exact 0-rad orientation
                Tc = xform(body_grid(0.0, 0.0, pitch, ph, 1.0), a + ang_c, b)
                if mat < .997:
                    under = s.su.copy()
                    s.body(P, mi, Tc, 0.0, 0.0, cen, sun)
                    under.set_alpha(int(round(255 * (1.0 - mat))))
                    s.su.blit(under, (0, 0)); del under
                else:
                    s.body(P, mi, Tc, 0.0, 0.0, cen, sun)
            s.ret_constellation(P, cen, ret, a, b, pitch, ph, sun)   # beat +2: the crystal as a glowing star constellation
        for v in st.visitors:                                       # HAT tap: one slow ring outwards
            u = (t - v) / 6.0
            if 0 <= u < 1:
                rr = 20 + 72 * ss(u); al = .5 * math.sin(math.pi * u) ** 1.5
                pts = [(cen[0] + rr * math.cos(q), cen[1] + rr * .9 * math.sin(q)) for q in np.linspace(0, TAU, 61)]
                s.line(pts, mixc(P['lift'], P['mesh'], al), thick=False)
        # chrome
        su.blit(s.overlay(bi), (0, 0))
        prog = st.timer_frac()
        if prog > 0.002: s.arc(prog, KX.ring_gold(st, GOLD, PALS[bi]['out']))   # elapsed = gold; ~50 % dimmed while paused (RYA-7)
        pygame.gfxdraw.filled_circle(su, CX, CY - RING_R, 5, mixc(FRAME, (0, 0, 0), .5))
        pygame.gfxdraw.aacircle(su, CX, CY - RING_R, 5, KX.ring_gold(st, GOLD, PALS[bi]['out']))
        # bottom strip: minutes, or the variant name fading in and out (crossfade, never a flash)
        PO = PALS[bi]; su.fill(PO['out'], (0, STAGE_ROWS, W, H - STAGE_ROWS))
        la = st.label_amt(); ma, lb = 1 - ss(la * 2), ss(la * 2 - 1)     # minutes fade out, then the name fades in
        if ma > .01:
            tx = s.text(s.fnum, st.minutes_text(), KX.soften_paused(mixc(PO['out'], WARM, ma), PO['out'], st))
            su.blit(tx, (CX - tx.get_width() // 2, 241))
        if lb > .01:
            tx = s.text(s.flab, VNAME[st.variant], mixc(PO['out'], WARM, lb))
            su.blit(tx, (CX - tx.get_width() // 2, 251))
        KX.draw_ui(su, st, PO['out'], label_amt=lb)
        return su
    def arc(s, frac, col):
        a0 = -math.pi / 2; n = max(2, int(90 * frac) + 1); th = np.linspace(a0, a0 + TAU * frac, n)
        r0, r1 = RING_R - 3, RING_R + 3
        outer = list(zip((CX + r1 * np.cos(th)).tolist(), (CY + r1 * np.sin(th)).tolist()))
        inner = list(zip((CX + r0 * np.cos(th[::-1])).tolist(), (CY + r0 * np.sin(th[::-1])).tolist()))
        pygame.draw.polygon(s.su, col, outer + inner)
        pygame.draw.aalines(s.su, col, False, outer); pygame.draw.aalines(s.su, col, False, inner)
    def body(s, P, mi, T, c, hum, cen, sun):
        su = s.su; cc = ss(c); bgc = P['bg']
        aura = (1 - cc) * (1 - ss(hum / .6))
        if aura > .01:                                             # soft ambient aura behind the resting crystal
            s.glow(P['c2'], .34 * aura, cen, 84)
            s.glow(mixc(P['c1'], P['vib'], .35), .20 * aura, cen, 58)
            s.glow(mixc(P['c2'], GOLD, .30), .10 * aura, cen, 36)
        X = cen[0] + T[..., 0]; Y = cen[1] - T[..., 1]; Z = T[..., 2]
        q0 = T[:-1]; q1 = np.roll(T[:-1], -1, 1); q2 = np.roll(T[1:], -1, 1); q3 = T[1:]
        n = np.cross(q2 - q0, q3 - q1); ctr = (q0 + q1 + q2 + q3) / 4
        nn = np.linalg.norm(n, axis=-1); ok = nn > 1e-6
        n = n / np.where(ok, nn, 1)[..., None]
        flip = np.sum(n * ctr, -1) < 0; n[flip] *= -1
        vis = ok & (n[..., 2] > 0)
        wake = .35 + .65 * ss(hum / .6)
        cryst = (1 - cc) * (1 - ss(hum / .6))          # opening / re-formed resting crystal (Dec 22: lift its lighting)
        wake = wake + max(0.0, CRYSTAL_LIFT - wake) * cryst
        fa = 1 - .82 * ss((c - .12) / .38)
        vi = int(round(clamp(wake * fa, 0, 1) * (NV - 1)))
        shv = np.clip(n @ LIGHT * .5 + .5, 0, 1)
        si = np.clip(np.round(shv * (NSH - 1)), 0, NSH - 1).astype(int)
        ii, jj = np.nonzero(vis)
        order = np.argsort(ctr[ii, jj, 2])
        F = FACE[mi, vi]
        Xl, Yl = X.tolist(), Y.tolist()
        for o in order.tolist():
            i, j = int(ii[o]), int(jj[o]); j1 = (j + 1) % NL
            col = F[si[i, j]]
            pygame.draw.polygon(su, (int(col[0]), int(col[1]), int(col[2])),
                                ((Xl[i][j], Yl[i][j]), (Xl[i][j1], Yl[i][j1]), (Xl[i + 1][j1], Yl[i + 1][j1]), (Xl[i + 1][j], Yl[i + 1][j])))
        under = tuple(int(v) for v in F[NSH // 2])
        ea = (1 - cc) * (.35 + .5 * wake)
        if ea > .01:                                               # hex ridges + shoulders, fading as it collapses
            ec = mixc(under, P['edge'], ea); s.ridge_cache_col = ec
            rid = []
            for j in range(0, NL, 3):
                pts = [(Xl[i][j], Yl[i][j]) for i in range(NR + 1) if Z[i, j] > -3]
                if len(pts) > 1: rid.append(pts)
            for i in (3, NR - 3):
                for j in range(NL):
                    j1 = (j + 1) % NL
                    if Z[i, j] + Z[i, j1] > 0: rid.append([(Xl[i][j], Yl[i][j]), (Xl[i][j1], Yl[i][j1])])
            if cryst > .01:                                        # luminous facet edges on the resting crystal
                rc = mixc(ec, mixc(P['edge'], (255, 255, 255), .45), .75 * cryst)
                for pts in rid:
                    if len(pts) > 2: pygame.draw.aalines(su, rc, False, pts)
                    else: pygame.draw.aaline(su, rc, pts[0], pts[1])
        ma = ss(c / .45)
        if ma > .01:                                               # the wireframe mesh ball: back lines faint, front clear
            geo = (int(round(c * 96)), int(round(s.pitch_ * 40)), int(round(s.scale_ * 80)), int(round(hum * 20)))
            tint = tuple(int(max(0, P['mesh'][q] - P['lift'][q]) * ma) for q in range(3))
            dtint = tuple(int(max(0, P['meshdot'][q] - P['lift'][q]) * ma) for q in range(3))
            if s.mgeo is None or s.mgeo[0] != geo:
                if s.mgeo is not None: s.mhist = ([s.mgeo] + [h for h in s.mhist if h[0] != s.mgeo[0]])[:3]
                hit = [h for h in s.mhist if h[0] == geo]
                s.mgeo = hit[0] if hit else (geo, [{}, {}])
            cur = s.mgeo[1]
            near = [h for h in s.mhist if h[0] != geo and h[1][0]]
            step = s.mstep
            gray = cur[0].get(step)
            if gray is None and near: gray = near[0][1][0].get(step)      # shape changed: borrow the nearest earlier shape's wireframe for this angle
            s.mapprox = gray is None
            if gray is None:
                gray = s.mesh_gray(Xl, Yl, Z, cen, ma)
                if len(cur[0]) < MESH_STEPS: cur[0][step] = gray
            ck = (geo, step, tint, dtint)
            ent = s.mtint.get(ck)
            if ent is None:
                if len(s.mtint) > 6: s.mtint.clear()
                lay = gray.copy(); lay.fill(tint + (255,), special_flags=pygame.BLEND_RGB_MULT)
                ent = lay; s.mtint[ck] = ent
            s.msh = ent; s.msh_off = (MCX, MCY)
            s.mjob = (cur[0], c, hum, s.pitch_, s.ph_, s.scale_, s.b_, s.g_, step)   # the worker thread fills the other steps
    def _mesh_worker(s):
        """Pre-renders the mesh-ball wireframe for the other rotation steps, off the frame loop."""
        while not s.mstop:
            job = s.mjob
            if job is None or not s.steady: time.sleep(.03); continue     # while the shape is changing, leave the CPU to drawing
            cache, c, hum, pitch, ph, scale, b, g, step = job
            todo = None
            for d in range(0, MESH_STEPS):
                nx = (step + d) % MESH_STEPS
                if nx not in cache: todo = nx; break
            if todo is None: time.sleep(.05); continue
            try:
                yaw = .55 + todo * TAU / MESH_STEPS + 2.0 * g
                G = body_grid(c, hum, pitch, ph, scale)
                T = xform(G, yaw, b)
                img = s.mesh_gray((MCX + T[..., 0]).tolist(), (MCY - T[..., 1]).tolist(), T[..., 2], (MCX, MCY), ss(c / .45))
                if s.mjob is job: cache[todo] = img
            except Exception:
                time.sleep(.1)
            time.sleep(.002)
    def mesh_gray(s, Xl, Yl, Z, cen, ma):
        """White-intensity wireframe on a small black layer centred at (MCX, MCY); tinted later."""
        ox, oy = cen[0] - MCX, cen[1] - MCY
        msh = pygame.Surface((2 * MCX, 2 * MCY), 0, 32); msh.fill((0, 0, 0))
        front_c = (int(255 * .85),) * 3; back_c = (int(255 * .22),) * 3
        for i in range(1, NR):
            s._runs(msh, [(Xl[i][j] - ox, Yl[i][j] - oy) for j in range(NL)] + [(Xl[i][0] - ox, Yl[i][0] - oy)],
                    np.append(Z[i], Z[i, 0]), front_c, back_c)
        for j in range(0, NL, 2):
            s._runs(msh, [(Xl[i][j] - ox, Yl[i][j] - oy) for i in range(NR + 1)], Z[:, j], front_c, back_c)
        dc = (int(255 * .8),) * 3
        for i in range(1, NR):
            for j in range(0, NL, 2):
                if Z[i, j] > 0: pygame.gfxdraw.filled_circle(msh, int(round(Xl[i][j] - ox)), int(round(Yl[i][j] - oy)), 1, dc)
        return msh
    def mesh_gray_at(s, c, hum, pitch, ph, scale, step, b):
        yaw = .55 + step * TAU / MESH_STEPS + 2.0 * s.g_
        g = 0.0
        G = body_grid(c, hum, pitch, ph, scale)
        T = xform(G, yaw, b)
        X = MCX + T[..., 0]; Y = MCY - T[..., 1]
        return s.mesh_gray(X.tolist(), Y.tolist(), T[..., 2], (MCX, MCY), ss(c / .45))
    def _runs(s, tgt, pts, z, fc, bc):
        """Split a polyline into front (z > 0) and back runs; front drawn a bit thicker."""
        zs = (z[:-1] + z[1:]) > 0
        start = 0
        for k in range(1, len(zs) + 1):
            if k == len(zs) or zs[k] != zs[start]:
                seg = pts[start:k + 1]
                if zs[start]:
                    pygame.draw.aalines(tgt, fc, False, seg)          # one anti-aliased pass (cheaper on the Pi; still smooth)
                else: pygame.draw.aalines(tgt, bc, False, seg)
                start = k
    def crystal_resonance(s, P, cen, vib, vp, vg, sun):
        """Opening crystal hold: soft resonance halo + a slow glow that breathes with the crystal, and two shimmering
        halos that swell outward and melt away in turn. Brightness follows the story envelope; motion is slow sine
        motion only (no flashes, no twinkle). Uses pre-rendered glow sprites and antialiased ellipses."""
        k = vib * (.45 + .55 * sun)
        breath = .5 + .5 * math.sin(vp * .5)
        s.glow(P['vib'], (.10 + .08 * breath) * k * vg, cen, 62)
        s.glow(P['c2'], .10 * k * breath, cen, 30)
        for j in range(2):
            u = (vp * .045 + j * .5) % 1.0                   # very slow outward swell per ring
            al = .42 * k * vg * math.sin(math.pi * u) ** 1.5
            if al <= .012: continue
            rx = 40 + 52 * ss(u); ry = 70 + 30 * ss(u)
            col = mixc(P['lift'], P['vib'], clamp(al, 0, .7))
            pts = [(cen[0] + rx * math.cos(q), cen[1] + ry * math.sin(q)) for q in np.linspace(0, TAU, 73)]
            pygame.draw.aalines(s.su, col, True, pts)
            pygame.draw.aalines(s.su, mixc(P['lift'], P['vib'], clamp(al * .55, 0, .7)), True, [(x + .6, y) for x, y in pts])
    def rings(s, P, cen, b, hum, ph, rad, height, n, press, front, vg):
        cb, sb = math.cos(b), math.sin(b)
        for k in range(n):
            frac = ((k + .5) / n + ph * .03) % 1
            y0 = -height + 2 * height * frac
            r = rad * (1.25 + .25 * math.sin(math.pi * frac)) + 10 * press
            al = ((.18 + .45 * ss(hum)) * math.sin(math.pi * frac) + .55 * press) * vg
            al = clamp(al, 0, .85)
            # a horizontal circle, tilted: x = r cos q, screen y = -(y0 cb - r sin q sb), z = y0 sb + r sin q cb
            q = np.linspace(0, math.pi, 37) if front else np.linspace(math.pi, TAU, 37)
            xs = cen[0] + r * np.cos(q); ys = cen[1] - (y0 * cb - r * np.sin(q) * sb)
            # z = y0*sb + r*sin(q)*cb > 0 is the front; with small tilt the front is sin(q) > 0 (q in 0..pi)
            pts = list(zip(xs.tolist(), ys.tolist()))
            s.line(pts, mixc(P['lift'], P['vib'], al), thick=front)   # over the lifted centre, so a faint ring never reads as a dark band
    def planet(s, P, p, rad, ck, a, ring, press, vg):
        bgc = P['bg']; x, y = int(round(p[0])), int(round(p[1]))
        rr = max(1, int(round(rad)))
        if press > 0: s.glow(P[ck], .45 * press, p, rad * 2.6 + 4)
        pygame.gfxdraw.filled_circle(s.su, x, y, rr, mixc(bgc, P[ck + 'd'], a)); pygame.gfxdraw.aacircle(s.su, x, y, rr, mixc(bgc, P[ck + 'd'], a))
        r2 = max(1, int(round(rad * .78))); ox = int(round(rad * .22))
        pygame.gfxdraw.filled_circle(s.su, x - ox, y - ox, r2, mixc(bgc, P[ck], a)); pygame.gfxdraw.aacircle(s.su, x - ox, y - ox, r2, mixc(bgc, P[ck], a))
        if rad > 3: pygame.gfxdraw.filled_circle(s.su, x - int(rad * .38), y - int(rad * .38), max(1, int(rad * .3)), mixc(bgc, P[ck + 'h'], a * .8))
        if ring:
            pts = [(p[0] + rad * 1.9 * math.cos(q), p[1] + rad * .55 * math.sin(q) - rad * .2 * math.cos(q)) for q in np.linspace(0, TAU, 33)]
            pygame.draw.aalines(s.su, mixc(bgc, P[ck + 'r'], a * .7), False, pts)
    def galaxy(s, P, cen, g, spin, style, nplan, press, back, vg, pull=0.0):
        bgc = P['bg']; G6 = ss(g / .6)
        rad_k = 1.0 - .58 * pull                                      # beat +1 gravity pull draws arms & orbits inward
        if back and style == 'spiral':
            for k in range(2):
                Lm = (.6 + 3.2 * ss(g)) * (1.0 - .25 * pull); pts = []
                for qi in range(48):
                    u = Lm * qi / 47; r = 10 * math.exp(.36 * u) * rad_k
                    if r > 96: break
                    pts.append(gpos(cen, r, u + k * math.pi + spin + 1.9 * pull))
                if len(pts) > 1:
                    s.line(pts, mixc(bgc, P['arm'], .34 * G6), halo=mixc(bgc, P['arm'], .12 * G6), hw=6, thick=False)
                    dc = mixc(bgc, P['armdot'], .5 * G6)
                    for idx in range(2, len(pts), 3): pygame.gfxdraw.filled_circle(s.su, int(round(pts[idx][0])), int(round(pts[idx][1])), 1, dc)
        if back:
            for i, (Rr, th0, sz, ck) in enumerate(PLANETS[:nplan]):
                q = ss((g - (.12 + .15 * i)) / .28) * (1.0 - .65 * pull)
                if q <= 0: continue
                xo, yo = (Rr * rad_k) * np.cos(ORB_T), (Rr * rad_k) * np.sin(ORB_T) * FLAT
                pts = list(zip((cen[0] + xo * CG - yo * SG).tolist(), (cen[1] + xo * SG + yo * CG).tolist()))
                if style == 'orrery': s.line(pts, mixc(bgc, P['vib'], .42 * q * vg), thick=True)
                else: pygame.draw.aalines(s.su, mixc(bgc, P['vib'], .16 * q * vg), False, pts)
        for i, (Rr, th0, sz, ck) in enumerate(PLANETS[:nplan]):
            q = ss((g - (.12 + .15 * i)) / .28)
            if q <= 0: continue
            th = th0 + spin * (1.4 - Rr / 100) + 2.4 * (1 - q) + 2.6 * pull   # spirals inward smoothly on gravity pull
            if (math.sin(th) < 0) != back: continue
            s.planet(P, gpos(cen, Rr * q * rad_k, th), sz * (.35 + .65 * q) * (1.0 - .45 * pull), ck, (.35 + .65 * q) * (1.0 - .3 * pull), i == 3, press, vg)

    def _ell(s, cen, a, flat, rot, q0, q1, n=44):
        q = np.linspace(q0, q1, n); cr, sr = math.cos(rot), math.sin(rot)
        x, y = a * np.cos(q), a * flat * np.sin(q)
        return list(zip((cen[0] + x * cr - y * sr).tolist(), (cen[1] + x * sr + y * cr).tolist()))
    def ret_halo(s, P, cen, ret, sun):
        sd = ss((ret - .28) / .20) * (1.0 - ss((ret - .62) / .22))
        if sd > .01: s.glow(hx('#5E4CA8'), .34 * sd * sun, cen, 62)
        warm = ss((ret - .08) / .18) * (1.0 - ss((ret - .34) / .18))      # beat +1: warm amber-rose glow in the core
        if warm > .01: s.glow(hx('#D9A08A'), .22 * warm * sun, cen, 30)
    def ret_galaxy(s, P, cen, ret, spin, nplan, press, back, vg):
        """Return arc only (ret > 0): the full-swing galaxy is pulled inward by gravity into rich tilted orbit rings
        around the small crystal core (beat +1), tightens into a bright double stardust ring (beat +2), and leaves
        one faint waist ring that melts away as the tall crystal re-forms (beat +3). Continuous with galaxy() at ret = 0."""
        su = s.su; bgc = P['bg']
        q0, q1 = (math.pi, TAU) if back else (0.0, math.pi)
        t_pull = ss(ret / .36)
        arms_a = 1.0 - ss(ret / .26)                                   # spiral arms wind in and dissolve early
        warm_k = ss(ret / .20)                                         # orbits warm up to rose / lavender as they pull in
        if back and arms_a > .01:
            for k in range(2):
                Lm = 3.8 * (1.0 - .35 * t_pull); pts = []
                for qi in range(48):
                    u = Lm * qi / 47; r = 10 * math.exp(.36 * u) * (1.0 - .55 * t_pull)
                    if r > 96: break
                    pts.append(gpos(cen, r, u + k * math.pi + spin + 1.9 * t_pull))
                if len(pts) > 1:
                    s.line(pts, mixc(bgc, P['arm'], .34 * arms_a), halo=mixc(bgc, P['arm'], .12 * arms_a), hw=6, thick=False)
                    dc = mixc(bgc, P['armdot'], .5 * arms_a)
                    for idx in range(2, len(pts), 3): pygame.gfxdraw.filled_circle(su, int(round(pts[idx][0])), int(round(pts[idx][1])), 1, dc)
        # beat +1 orbit rings: the 5 galaxy orbits (alpha .16 at ret 0) brighten, warm, and draw inward
        into2 = ss((ret - .34) / .20)                                   # -> become the tight stardust ring pair
        gone2 = 1.0 - ss((ret - .60) / .16)                             # -> dissolve as the crystal grows (beat +3)
        rose = mixc(P['vib'], hx('#E3A08E'), warm_k); lav = mixc(P['vib'], hx('#B3A6EA'), warm_k)
        sd_col = hx('#CFC4FF')
        SD = {1: (50.0, .80), 2: (44.0, .52)}                           # orbit index -> stardust ring (radius, alpha)
        for i, (Rr, th0, sz, ck) in enumerate(PLANETS[:nplan]):
            k_in = 1.0 - (.46 + .03 * i) * t_pull
            a_r = Rr * k_in
            al = .16 + (.62 if i % 2 == 0 else .50) * warm_k
            col = rose if i % 2 == 0 else lav
            if i in SD:
                a_sd, al_sd = SD[i]
                a_r = a_r + (a_sd - a_r) * into2
                al = al * (1.0 - into2) + al_sd * into2
                col = mixc(col, sd_col, into2)
                al *= gone2
            else:
                al *= 1.0 - ss((ret - .30) / .22)                       # outer / extra rings fade through beat +2
            if al <= .01: continue
            flat = FLAT * (1.0 + .22 * into2) if i in SD else FLAT
            pts = s._ell(cen, a_r, flat, GROT - .06 * into2, q0, q1)
            halo = mixc(bgc, col, .22 * al) if (i in SD and into2 > .05) else None
            s.line(pts, mixc(bgc, col, al), halo=halo, hw=4 if halo else 0, thick=True)
        # a couple of soft companion arcs between the orbits in beat +1 (layered look), gone by beat +2
        comp = ss((ret - .04) / .22) * (1.0 - ss((ret - .30) / .20))
        if comp > .01:
            for a_c, fl, ro, col in ((40.0, 1.10, -.10, lav), (62.0, .95, .06, rose)):
                pts = s._ell(cen, a_c - 6.0 * t_pull, FLAT * fl, GROT + ro, q0, q1)
                s.line(pts, mixc(bgc, col, .40 * comp), thick=False)
        # beat +3: one last faint tilted ring around the waist of the tall crystal
        waist_a = ss((ret - .56) / .16) * (1.0 - ss((ret - .80) / .20))
        if waist_a > .01:
            pts = s._ell(cen, 68.0 - 4.0 * ss((ret - .6) / .4), FLAT * 1.05, GROT - .06, q0, q1)
            s.line(pts, mixc(bgc, hx('#A99BE0'), .42 * waist_a), thick=True)
            pts = s._ell(cen, 74.0 - 4.0 * ss((ret - .6) / .4), FLAT * 1.0, GROT - .02, q0, q1)
            s.line(pts, mixc(bgc, hx('#A99BE0'), .18 * waist_a), thick=False)
        # planets ride their orbits inward, shrink a little and dissolve before beat +2 ends
        pl_a = 1.0 - ss((ret - .30) / .26)
        if pl_a > .01:
            for i, (Rr, th0, sz, ck) in enumerate(PLANETS[:nplan]):
                k_in = 1.0 - (.46 + .03 * i) * t_pull
                th = th0 + spin * (1.4 - Rr / 100) + 2.6 * t_pull
                if (math.sin(th) < 0) != back: continue
                s.planet(P, gpos(cen, Rr * k_in, th), sz * (1.0 - .35 * t_pull) * (.55 + .45 * pl_a), ck, pl_a * (1.0 - .2 * t_pull), i == 3, press, vg)
        # stardust motes: drift slowly along the condensation ring, steady brightness (never twinkle)
        if not back:
            sd = ss((ret - .32) / .16) * (1.0 - ss((ret - .62) / .16))
            if sd > .01:
                swirl = spin * 1.3 + ret * 1.2
                for j in range(16):
                    ang = j * TAU / 16.0 + swirl + .37 * (j % 4)
                    mr = 47.0 + 5.0 * (((j * 5) % 7) / 6.0 - .5) * 2.0
                    x, y = mr * math.cos(ang), mr * FLAT * 1.22 * math.sin(ang); cr, sr = math.cos(GROT - .06), math.sin(GROT - .06)
                    px, py = cen[0] + x * cr - y * sr, cen[1] + x * sr + y * cr
                    mc = mixc(bgc, hx('#E6DEFF') if j % 3 else hx('#F2C9A0'), .80 * sd)
                    pygame.gfxdraw.filled_circle(su, int(round(px)), int(round(py)), 1, mc)
    def ret_core(s, P, mi, T, cen, ret, sun):
        """Return arc only: luminous facet ridges + outline of the re-forming crystal. Fades in as the mesh ball
        collapses (beat +1), gleams lavender-white in beat +2, stays a bright violet outline through beat +3 and
        melts away over ret .84..1 so the loop lands on the calm sleeping crystal at story 0."""
        su = s.su
        rise = ss((ret - .06) / .22)
        fade = 1.0 - ss((ret - .84) / .16)
        amt = rise * fade
        if amt <= .01: return
        white_k = math.sin(math.pi * clamp((ret - .22) / .56, 0, 1))        # brightest / whitest in beat +2
        X = cen[0] + T[..., 0]; Y = cen[1] - T[..., 1]; Z = T[..., 2]
        Xl, Yl = X.tolist(), Y.tolist()
        warm_e = 1.0 - ss((ret - .22) / .20)                                # beat +1 core: warm amber-rose edges
        base = mixc(mixc(hx('#9D8CE0'), hx('#EDE6FF'), .25 + .65 * white_k), hx('#F0BFA0'), .70 * warm_e)
        halo_c = hx('#7A66C8')
        if white_k > .05: s.glow(hx('#6F5CC0'), .30 * white_k * amt * sun, cen, 46)
        def seg(pts, front):
            al = amt * (1.0 if front else .38)
            col = mixc(P['bg'], base, al * (.95 if front else .8))
            if front and white_k > .05:
                pygame.draw.lines(su, mixc(P['bg'], halo_c, .35 * amt * white_k), False, pts, 3)
            pygame.draw.aalines(su, col, False, pts)
            if front: pygame.draw.aalines(su, col, False, [(x + .5, y + .5) for x, y in pts])
        for j in range(0, NL, 3):                                           # 6 vertical hex ridges
            run = []; state = None
            for i in range(NR + 1):
                f = Z[i, j] > -2
                if state is None: state = f
                if f != state and run:
                    run.append((Xl[i][j], Yl[i][j])); seg(run, state); run = []; state = f
                run.append((Xl[i][j], Yl[i][j]))
            if len(run) > 1: seg(run, state)
        for i in (3, NR - 3):                                              # shoulder rings
            run = []; state = None
            for j in range(NL + 1):
                jj = j % NL; f = Z[i, jj] > 0
                if state is None: state = f
                if f != state and run:
                    run.append((Xl[i][jj], Yl[i][jj])); seg(run, state); run = []; state = f
                run.append((Xl[i][jj], Yl[i][jj]))
            if len(run) > 1: seg(run, state)

    # ---- return arc (story 1.0 -> 1.6): Zoom Out to Galaxy -> Crystal Constellation -> Materialize ----
    def ret_space(s, bi, ret, sun):
        """Deep-space layer: dozens of calm steady stars + a soft diagonal nebula / milky-way band, cached per palette
        step as an additive image. Brightness follows ret only (smooth eased fades), never time: no twinkle."""
        amt = ss((ret - .02) / .34) * (1.0 - ss((ret - .74) / .26))
        if amt <= .004: return
        img = s.spc.get(bi)
        if img is None:
            yy, xx = np.mgrid[0:W, 0:H].astype(np.float32)
            u = ((xx - CX) * .62 + (yy - CY) * .78)
            v = (-(xx - CX) * .78 + (yy - CY) * .62)
            band = np.exp(-(v / 34.0) ** 2) * np.exp(-(u / 120.0) ** 2)
            wide = np.exp(-(v / 70.0) ** 2) * np.exp(-(u / 150.0) ** 2)
            neb = np.zeros(base_shape := (W, H, 3), np.float32)
            vio = np.array(hx('#6A4FA3'), np.float32); lav = np.array(hx('#9C8AD8'), np.float32); rose = np.array(hx('#C08A9A'), np.float32)
            neb += wide[..., None] * vio[None, None, :] * .30
            neb += band[..., None] * lav[None, None, :] * .26
            neb += (band * np.clip(.5 + u / 200.0, 0, 1))[..., None] * rose[None, None, :] * .16
            rr = np.hypot(xx - CX, yy - CY)
            neb *= np.clip((R + 2 - rr) / 14.0, 0, 1)[..., None]
            img_sf = pygame.surfarray.make_surface(np.clip(neb, 0, 255).astype(np.uint8))
            rng = np.random.default_rng(1812)
            placed = 0; tries = 0
            while placed < 64 and tries < 2000:
                tries += 1
                x = float(rng.uniform(CX - R + 4, CX + R - 4)); y = float(rng.uniform(CY - R + 4, CY + R - 4))
                if math.hypot(x - CX, y - CY) > R - 5: continue
                depth = float(rng.uniform(0, 1)); tint = float(rng.uniform(0, 1)); placed += 1
                br = .30 + .55 * depth
                col = hx('#E8E2FF') if tint < .55 else (hx('#F4DCE6') if tint < .8 else hx('#D8CCFF'))
                c = tuple(int(q * br) for q in col)
                xi, yi = int(round(x)), int(round(y))
                if depth > .82:
                    halo = tuple(int(q * br * .22) for q in col)
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        img_sf.set_at((xi + dx, yi + dy), tuple(min(255, img_sf.get_at((xi + dx, yi + dy))[q] + halo[q]) for q in range(3)))
                img_sf.set_at((xi, yi), tuple(min(255, img_sf.get_at((xi, yi))[q] + c[q]) for q in range(3)))
            img = img_sf
            s.spc[bi] = img
        k = amt * (.55 + .45 * sun)
        t = img.copy(); t.fill((int(255 * k),) * 3, special_flags=pygame.BLEND_RGB_MULT)
        s.su.blit(t, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    def ret_compose(s, bi, ret, cen):
        """Key the planetary-system layer against its background, zoom it out around the stage centre (1.0 -> ~0.06)
        and fade the distant star gently into the starfield before the crystal materializes."""
        lay = s.ret_layer; su = s.su
        zoom = 1.0 - .94 * ss(ret / .44)
        fade = 1.0 - ss((ret - .50) / .22)
        if fade > .004:
            rgb = pygame.surfarray.pixels3d(lay); bg = pygame.surfarray.pixels3d(s.bg(bi))
            same = np.all(rgb == bg, axis=2)
            del rgb, bg
            al = pygame.surfarray.pixels_alpha(lay); al[same] = 0; del al
            zw = max(2, int(round(W * zoom))); zh = max(2, int(round(H * zoom)))
            small = lay if (zw == W and zh == H) else pygame.transform.smoothscale(lay, (zw, zh))
            if fade < .996: small.set_alpha(int(round(255 * fade)))
            px = cen[0] - cen[0] * zw / W; py = cen[1] - cen[1] * zh / H
            su.blit(small, (int(round(px)), int(round(py))))
            if fade < .996: small.set_alpha(255)
        star = ss((ret - .26) / .16) * (1.0 - ss((ret - .52) / .22))
        if star > .01:
            s.glow(hx('#CFC4FF'), .42 * star, cen, 16)
            s.glow(hx('#F2E8FF'), .30 * star, cen, 7)
    def ret_constellation(s, P, cen, ret, a, b, pitch, ph, sun):
        """Beat +2: bright star nodes at the tall crystal's 14 key vertices (top apex, bottom apex, 6 shoulders, 6 hips)
        joined by delicate luminous violet-white lines, so the upright crystal reads as a constellation. Nodes and lines
        sit exactly on the crystal vertices of body() at c = 0, scale = 1 with the return rotation; all fades eased."""
        node_a = ss((ret - .32) / .16) * (1.0 - ss((ret - .78) / .20))
        line_a = ss((ret - .38) / .18) * (1.0 - ss((ret - .76) / .22))
        if node_a <= .01 and line_a <= .01: return
        dst = s.su
        if s.cline is None: s.cline = pygame.Surface((W, H), 0, 32)
        su = s.cline; su.fill((0, 0, 0)); bgc = (0, 0, 0)      # drawn on black, added: lines only ever brighten
        ang_c = 2.0 + (TAU - 2.0) * ss(ret)
        T = xform(body_grid(0.0, 0.0, pitch, ph, 1.0), a + ang_c, b)
        def sp(i, j):
            return (cen[0] + float(T[i, j, 0]), cen[1] - float(T[i, j, 1]), float(T[i, j, 2]))
        top = sp(0, 0); bot = sp(NR, 0)
        sho = [sp(3, j) for j in range(0, NL, 3)]
        hip = [sp(NR - 3, j) for j in range(0, NL, 3)]
        lc = hx('#D9D0FF')
        def ln(p, q, al):
            if al <= .01: return
            back = (p[2] + q[2]) < -6.0
            col = mixc(bgc, lc, al * (.55 if back else .92))
            if not back: pygame.draw.line(su, mixc(bgc, hx('#7A66C8'), .30 * al), (p[0], p[1]), (q[0], q[1]), 3)
            pygame.draw.aaline(su, col, (p[0], p[1]), (q[0], q[1]))
        if line_a > .01:
            for k in range(6):
                ln(top, sho[k], line_a)
                ln(bot, hip[k], line_a)
                ln(sho[k], hip[k], line_a)
                ln(sho[k], sho[(k + 1) % 6], line_a * .85)
                ln(hip[k], hip[(k + 1) % 6], line_a * .85)
        if node_a > .01:
            for p, big in [(top, True), (bot, True)] + [(q, False) for q in sho] + [(q, False) for q in hip]:
                dep = .78 + .22 * clamp((p[2] + 30.0) / 60.0, 0, 1)
                al = node_a * dep
                x, y = int(round(p[0])), int(round(p[1]))
                s.glow(hx('#A99BE0'), .34 * al, (p[0], p[1]), 9 if big else 7)
                halo = mixc(bgc, hx('#B9AEF0'), .55 * al)
                pygame.gfxdraw.filled_circle(su, x, y, 2, halo); pygame.gfxdraw.aacircle(su, x, y, 2, halo)
                core = mixc(bgc, hx('#FBF8FF'), al)
                pygame.gfxdraw.filled_circle(su, x, y, 1, core)
                if big: pygame.gfxdraw.filled_circle(su, x, y, 2, mixc(halo, core, .7))
        dst.blit(su, (0, 0), special_flags=pygame.BLEND_RGB_ADD)

# ------------------------------------------------------------------ state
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
        return palette_pos(s.k1)        # K1 story 0..1 sweeps palette position 0..2 through all 3 palettes
    def nplan(s):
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
        return 0 if p < .25 else (1 if p < .75 else 2)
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
        s.yaw += dt * .20                                             # the crystal turns slowly in 3D
        sp_ = story_phase(s.story)
        g_spin = clamp((sp_ - .5) / .5, 0, 1) if sp_ <= 1.0 else 1.0 - ss((sp_ - 1.0) / RETURN_LEN)
        s.spin += dt * (.06 + .10 * ss(g_spin))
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
STEP_MIDI = [55, 57, 60, 62, 64]          # A / C pitch steps (K3), hum fundamentals 196-330 Hz
TIMBRE_MIDI = {'deep': 50, 'bio': 62, 'ember': 52}
NOTE_OFFS = [[12, 19, 24], [16, 21, 28], [14, 19, 26]]   # low / middle / high per stage (crystal, ball, galaxy), pentatonic

# --- focus soundscapes (Dec 17, 2026): two pre-rendered seamless beds, equal-power crossfade (soundscape.py)
try: import soundscape as SC
except Exception: SC = None
SC_MODE = 'galaxy'
BED_GAIN = 2.0          # bed channel volume = sound_vol * BED_GAIN * lid * K1 wake * crossfade gain
HUM_MIX = 0.0            # Dec 22, 2026: legacy hum layer retired (Ryan approved); v3 soundscape beds play alone
def scape_phase(st):
    """4-stage cyclic soundscape coordinate u in [0, 4) driven by live story loop (K1 + focus timer)."""
    return SC.story_to_stage(st.story, CYCLE_LEN) if SC is not None else 0.0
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
    """8 seamless 8 s loops: core (pure tone), body (harmonics), beat (fifth + slow beating), 5 planet voices."""
    f0 = mtof(midi); t = _tt()
    if timbre == 'deep':
        H1 = [(2 * f0, .55), (3 * f0, .3), (4 * f0, .12), (2 * f0 + .25, .3)]
        brightness = 1600.0
    elif timbre == 'bio':
        H1 = [(2.76 * f0, .22), (2 * f0, .25), (5.4 * f0 / 2, .08), (f0 + .25, .35)]
        brightness = 4200.0
    elif timbre == 'ember':
        H1 = [(2 * f0, .6), (3 * f0, .35), (4 * f0, .2), (5 * f0, .08)]
        brightness = 2000.0
    else:                                   # 'crystal' (A, C)
        H1 = [(2 * f0, .45), (3 * f0, .18), (4 * f0, .07)]
        brightness = 2600.0
    core = _hp_lp(_sines([(f0, 1.0)]), hi=brightness)
    body = _hp_lp(_sines(H1), hi=brightness)
    am = 1 - .35 * (.5 - .5 * np.cos(TAU * .5 * t))                       # slow gentle beat, 2 s
    beat = _hp_lp(_sines([(1.5 * f0, .6), (f0 + .25, .45), (2 * f0 + .375, .2)]) * am, hi=brightness)
    if timbre == 'ember':                                                  # warm low with soft bell tones
        for k, (st, m) in enumerate(((0.0, midi + 24), (4.0, midi + 31))):
            fb = mtof(m); tt = (t - st) % LOOP_S; env = np.exp(-tt / 1.6) * (1 - np.exp(-tt / .006))
            beat = beat + .5 * env * (np.sin(TAU * fb * tt) + .3 * np.sin(TAU * fb * 2.4 * tt)) * (np.abs(beat).max() + 1e-9)
    out = [_i16(core), _i16(body), _i16(beat)]
    for i, semi in enumerate(VOICE_SEMIS):
        fv = f0 * 2 ** (semi / 12); swl = 1 - .45 * (.5 + .5 * np.cos(TAU * t / LOOP_S + i * 1.3))   # slow airy swell, 8 s
        parts = [(fv, 1.0), (2 * fv, .12)] if timbre != 'bio' else [(fv, 1.0), (2.76 * fv, .1)]
        out.append(_i16(_hp_lp(_sines(parts) * swl, hi=brightness), 16000))
    return out
NOTE_P = {'crystal': (3.2, [(1, 1, 1.9), (2.76, .18, .6), (5.4, .05, .3)], .008),
          'deep': (3.0, [(1, 1, 1.6), (2, .25, .7), (3, .08, .4)], .012),
          'bio': (2.8, [(1, 1, 1.5), (2.76, .25, .5), (5.4, .08, .25)], .005),
          'ember': (4.0, [(1, 1, 2.6), (2.4, .4, 1.4), (3.9, .18, .8), (5.4, .08, .5)], .004),
          'chime': (3.5, [(1, 1, 2.2), (2, .35, 1.2), (3, .15, .7), (4.2, .06, .4)], .004)}
def make_note(kind, midi):
    dur, parts, att = NOTE_P[kind]; n = int(RATE * dur); t = np.arange(n) / RATE; f0 = mtof(midi); y = np.zeros(n)
    for ratio, amp, tau in parts: y += amp * np.exp(-t / tau) * np.sin(TAU * f0 * ratio * t)
    y *= 1 - np.exp(-t / att); y *= np.clip((n - np.arange(n)) / (RATE * .03), 0, 1)
    pk = np.abs(y).max() + 1e-9
    fr = np.fft.rfftfreq(n, 1 / RATE); y = np.fft.irfft(np.fft.rfft(y) / np.sqrt(1 + (fr / 4000) ** 4) * (1 - 1 / np.sqrt(1 + (fr / 150) ** 4)), n)
    return np.clip(y / pk * 22000, -32767, 32767).astype('<i2').tobytes()

def bank_keys():
    return [('crystal', m) for m in STEP_MIDI] + [(k, v) for k, v in TIMBRE_MIDI.items()]
def note_keys():
    out = set()
    for tb, m in bank_keys():
        for offs in NOTE_OFFS:
            for o in offs: out.add((tb, m + o))
    out.add(('chime', 79)); out.add(('chime', 84)); out.add(('ember', 72))
    return sorted(out, key=lambda k: (k[0] != 'crystal', k))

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
                    if k == ('crystal', STEP_MIDI[2]) or k == bank_keys()[-1]: s.ready = True
            for k in note_keys():
                if not s.alive: return
                if k not in _NOTE_BUFS: _NOTE_BUFS[k] = make_note(*k)
            s.log('galaxy sound: %d loop banks + %d notes ready in %.1f s' % (len(_BUFS), len(_NOTE_BUFS), time.perf_counter() - t0))
        except Exception as e: s.log('galaxy sound build failed (%s)' % e)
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
        want = {('crystal', STEP_MIDI[2]): 1.0}
        for k, v in want.items():
            if v > .01: s._slot_for(k)
        h = story_wake(st.k1); c = clamp(h / .5, 0, 1); cc = ss(c); g = clamp((h - .5) / .5, 0, 1)
        soft = ss(h / .45); full = ss((h - .4) / .6)
        lv = [0.0] * 8
        lv[0] = soft * .55 * (1 - cc) + cc * (.35 + .55 * soft) * (1 - .35 * g)   # core: the hum, then the one round tone
        lv[1] = soft * .40 * (1 - cc)                     # body: harmonics of the hum, deepening with Y
        lv[2] = full * .50 * (1 - cc)                                             # beat: fuller, slow beat
        np_ = st.nplan()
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
        tb = 'crystal'; base = STEP_MIDI[2]                   # fixed middle pitch (K3 is volume now)
        m = base + NOTE_OFFS[st.stage()][key_i]; s.note(tb, m, .8); return f'{tb} {m}'
# ------------------------------------------------------------------ run
COMBO_WIN = 0.25         # a second knob down within this = a combo (it plays no note); the first note is never delayed
HOLD_S = 1.0
MIDTURN_S = 0.35         # a press this soon after turning the same knob is the encoder wobbling: no note
def run(a, board, spi, ctx=None):
    """Galaxy mode. With ctx (app.run_modes) it returns the next top-level mode ('snakewine') or None when it stops."""
    pygame.init()
    logf = os.path.expanduser('~/hexbox/galaxy.log')
    def log(msg):
        line = f'{time.strftime("%Y-%m-%d %H:%M:%S")} {msg}'; print(line, flush=True)
        try:
            with open(logf, 'a') as f: f.write(line + '\n')
        except OSError: pass
    managed = ctx is not None; ctx = ctx if managed else {}
    variant = (ctx.get('galaxy_variant') or getattr(a, 'variant', None) or os.environ.get('HEXBOX_GALAXY_VARIANT') or 'A').upper()
    if variant not in VARIANTS: variant = 'A'
    st = State(variant, fade_in=bool(ctx.get('fade_in')))
    E = ctx.get('engine')                            # share the focus timer with the other modes
    if E is not None:
        away = time.perf_counter() - ctx.get('away_t', time.perf_counter())
        st.length = E.length; st.running = E.running
        st.elapsed = min(E.elapsed + (away * E.speed / 60 if E.running else 0), E.length); st.speed = E.speed
    gstate = ctx.get('galaxy_state')
    if gstate: st.tk1 = st.k1 = gstate[0]; st.m = st.target_m()      # restore this theme's story position only
    # shared across mode switches: focus timer (K2) and software volume (K3)
    if 'timer' in ctx: st.load_timer(ctx['timer'], time.perf_counter() - ctx.get('away_t', time.perf_counter()))
    st.story = st.story_target()
    if 'vol' in ctx: st.tk3 = st.k3 = clamp(ctx['vol'], 0.0, 1.0)
    KX.init_state(st, ctx, 'galaxy')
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
    log(f'galaxy mode started: variant {variant} lcd={"yes" if board else "no"} sound={"yes" if snd else "no"} vol={a.sound_vol} fps={a.fps}')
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
    lid_idle = LI.LidIdle(board, log, 'galaxy')
    try:
        while True:
            now = time.perf_counter(); dt = clamp(now - last, 0, .1); last = now
            if deadline and now > deadline: break
            if lid_idle.idle:                                   # lid shut and dark: do nothing except listen for LID OPEN
                r_ = lid_idle.wait(pico, taps, deadline)
                if r_ == 'stop': break
                if r_ == 'open':
                    lid_idle.wake(st)
                    if snd: snd.note('ember', 72, .5)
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
                    if k == 'open' and snd: snd.note('ember', 72, .5)
            if combo and not combo['fired'] and now - combo['start'] >= HOLD_S and not leaving:
                combo['fired'] = True; p = combo['pair']
                if p == frozenset('xg'):
                    leaving = True; phase = ('out', now); ctl('K1+K3 held -> next mode (snakewine)')
                    try: pygame.mixer.fadeout(int(SS.FADE_OUT_S * 1000))
                    except Exception: pass
                elif p == frozenset('xy'):
                    ctl('K1+K2 held -> no-op (variants retired)')
                elif p == frozenset('yg'):
                    ctl('K2+K3 held -> no-op (timer control lives on K2: tap start/pause, hold reset)')
                    if snd: snd.note('chime', 79, .4)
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
                KX.end_release(st); hat_folded = True; st.start_fold(); ctl('HAT hold -> fold back to the sleeping crystal')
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
            if phase and phase[0] == 'out' and now - phase[1] >= SS.FADE_OUT_S: nxt = 'snakewine'; break
            elif phase and phase[0] == 'in' and now - phase[1] >= SS.FADE_IN_S: phase = None
            a4 = time.perf_counter()
            dd = a2 - a1; dmax = max(dmax, dd); t_draw += dd; t_conv += a3 - a2; t_send += a4 - a3; n += 1
            if snap[0]:
                snap[0] = False; os.makedirs('/tmp/hexbox-shots', exist_ok=True)
                p = '/tmp/hexbox-shots/galaxy-%s-%s.png' % (st.variant, time.strftime('%H%M%S')); pygame.image.save(su, p); log('snapshot ' + p)
            for v in list(shot_ts):
                if st.t >= v:
                    shot_ts.remove(v); pygame.image.save(su, os.path.join(shot_dir, 'galaxy-%s-%05.1f.png' % (st.variant, v)))
            if now - last_report >= 5:
                el = time.perf_counter() - last_report
                print(f't={st.t:6.1f}s  {n / el:5.1f} fps   draw {1000 * t_draw / n:5.1f} ms (max {1000 * dmax:5.1f})  565 {1000 * t_conv / n:4.1f} ms  '
                      f'send {1000 * send_ms[0] / n:5.1f} ms (wait {1000 * t_send / n:4.1f})  late {late}  same {skipped}  '
                      f'variant {st.variant} k1 {st.k1:.2f} k2 {st.k2:.2f} k3 {st.k3:.2f} m {st.m:.2f} planets {st.nplan()}  '
                      f'pico {"on" if pico.connected else "off"} ev {evn}  timer {st.phase} {st.elapsed:5.2f}/{st.length}{"" if st.running else " paused"}  '
                      f'sound {"ready" if (snd and snd.ready) else "off"}', flush=True)
                last_report = time.perf_counter(); n = 0; t_draw = t_conv = t_send = 0.0; late = skipped = 0; send_ms[0] = 0.0; dmax = 0.0
            if budget:
                tick += 1; due_t = t0 + tick * budget; spare = due_t - time.perf_counter()
                if spare > 0: time.sleep(spare)
                else: late += 1; tick = int((time.perf_counter() - t0) / budget)
    except KeyboardInterrupt: pass
    finally:
        log('galaxy mode stopped' + (f' (switching to {nxt})' if nxt else ''))
        try: q.put(None, timeout=1); sth.join(timeout=2)
        except Exception: pass
        if snd: snd.close()
        if managed:
            ctx['galaxy_variant'] = st.variant; ctx['galaxy_state'] = (st.tk1, st.tk2, st.tk3); ctx['timer'] = st.timer_state(); ctx['vol'] = st.tk3; KX.save_ctx(st, ctx)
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
