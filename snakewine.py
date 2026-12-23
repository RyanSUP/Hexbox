"""Snake wine mode for the Hexbox (--mode snakewine): wine jar -> snake put in -> zoom in -> it circles the inner timer ring (Dec 17, 2026).

Built in the same style as galaxy.py, from Ryan's photo of Okinawan habushu: a pale-gold coiled viper in amber spirit,
a glass jar with a purple serrated silk cap and a paper talisman tag. Hexagons live in the scales (a six-sided body,
staggered facets), the talisman seal and C's crystal beads. Three variants, flipped live:
  A  Serpent to Spirit  - the palette follows the stage: Amber Habushu jar & entry, Plum Talisman zoom, Jade & Crystal circling.
  B  Mood Dial Vessel   - K3 is a mood dial that blends the three palettes (each with its own sound), at any stage.
  C  Focus Elixir       - the palette drifts with the focus timer; one glowing crystal bead on the inner ring per 5 focus minutes.

    python3 app.py --mode snakewine --variant A --sound --sound-vol 0.25     (or env HEXBOX_SNAKEWINE_VARIANT=B)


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
RETURN_LEN = 0.6         # Ouroboros return arc 1.00 -> 1.60 (Golden Turn -> Pulling Out to Jar -> Seamless Return), wraps to 0.0
CYCLE_LEN = 1.0 + RETURN_LEN   # 1.6: endless full-circle loop, like galaxy / ufo (Dec 20, 2026: Ouroboros loop replaces the 2.0 spin & fade)
PAL_CYCLE = 3.0          # 0=Amber Habushu, 1=Plum Talisman, 2=Jade Spirit, 2.5=Spirit Rise -> 3.0==0.0
def story_phase(x): return x % CYCLE_LEN
def story_ret(x):
    p = x % CYCLE_LEN
    return 0.0 if p <= 1.0 else (p - 1.0) / RETURN_LEN
def story_wake(k1):
    """Cyclic wake 0..1: story rest (the calm coiled snake in amber) is awake and warm, dips gently toward 1.6 == 0."""
    p = k1 % CYCLE_LEN
    return .5 + .5 * math.sin(math.pi * p / CYCLE_LEN) ** 2
# palette position along the approved Ouroboros storyboard: Amber .00 -> Plum ~.45 -> Jade .60..1.00 -> Plum 1.20 -> Amber 1.60==0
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
VNAME = {'A': 'A  Serpent to Spirit', 'B': 'B  Mood Dial Vessel', 'C': 'C  Focus Elixir'}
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
PAL_NAMES = ['Amber Habushu', 'Plum Talisman', 'Jade & Crystal Spirit']
PAL_HEX = [dict(bg='#0D0906', c1='#6E4E26', c2='#EAD5A4', vib='#E6AE58', glass='#D2C4A4', liq='#A8701E', silk='#5E3C8E', paper='#E9DFC6', p1='#E2A245', p2='#D2E6EC'),   # 0: Amber Habushu
           dict(bg='#110A19', c1='#4A2C69', c2='#C2A6E0', vib='#E5C67A', glass='#CBB8E4', liq='#6E3F86', silk='#7442A6', paper='#F1E6CC', p1='#E9C66C', p2='#B58CE2'),   # 1: Plum Talisman
           dict(bg='#06110F', c1='#1E5548', c2='#D3EADB', vib='#9CD4B6', glass='#BFE2D4', liq='#2A6E58', silk='#41507E', paper='#E7ECDD', p1='#D2C46E', p2='#A2E4C9'),   # 2: Jade & Crystal Spirit
           dict(bg='#0A0E0A', c1='#5B6B38', c2='#C7E3C4', vib='#D2C46E', glass='#D8DFC2', liq='#6B7238', silk='#584688', paper='#EAE4CF', p1='#E6AE58', p2='#C7E3C4')]   # 3: Spirit Rise -> Amber Calm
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

# ------------------------------------------------------------------ the 3D serpent: a hexagonal tube on a moving spine
NSIDE = 6                                                    # hexagonal cross-section: every facet is a hex scale
SU = np.concatenate([np.linspace(0, .86, 34, endpoint=False), np.linspace(.86, 1, 11)])   # tail 0 .. head 1 (denser at the head)
NP = len(SU)
STAG = np.where(np.arange(NP) % 2 == 1, math.pi / NSIDE, 0.0)   # every other ring turned half a facet: staggered scales
ANG = np.arange(NSIDE)[None, :] * TAU / NSIDE + STAG[:, None]
COSA, SINA = np.cos(ANG)[..., None], np.sin(ANG)[..., None]
PROF = np.interp(SU, [0, .18, .84, .885, .925, .96, 1], [.18, 1, .95, .78, 1.5, 1.25, .25])   # tail taper, neck, viper head, snout
SEGU = (SU[:-1] + SU[1:]) / 2
PAT = np.where((SEGU > .18) & (SEGU < .86) & (np.arange(NP - 1) % 5 < 2), 4, 0)[:, None]   # soft darker saddles (habu blotches)
TUBE_R = 7.0
TILT = .22
LIGHT = np.array([-.5, .6, .62]); LIGHT = LIGHT / np.linalg.norm(LIGHT)
def _bez(P0, P1, P2, P3, v):
    v = v[:, None]; return (1 - v) ** 3 * P0 + 3 * (1 - v) ** 2 * v * P1 + 3 * (1 - v) * v ** 2 * P2 + v ** 3 * P3
def _lerp3(p, a, m, c): return a + (m - a) * (p / .5) if p <= .5 else m + (c - m) * ((p - .5) / .5)
def _coil(pitch):
    """K3 coil tightness: the resting coil S0 in the jar, wound by pitch (0 loose ~1.3 turns, .5 the original 2.3 turns, 1 tight ~3.3 turns).
    The neck / head Bezier is placed in the coil end's own frame, so it leaves the coil smoothly at every pitch."""
    p = clamp(pitch, 0.0, 1.0); u = SU
    turns = _lerp3(p, LOOSE_T, 2.3, TIGHT_T)
    r0 = _lerp3(p, LOOSE_R0, 40., TIGHT_R0); r1 = _lerp3(p, LOOSE_R1, 25., TIGHT_R1)
    y0 = _lerp3(p, LOOSE_Y0, -66., TIGHT_Y0); y1 = _lerp3(p, LOOSE_Y1, -38., TIGHT_Y1)
    S0 = np.empty((NP, 3)); k = u <= .70; v = u[k] / .70
    th = .4 + v * turns * TAU; rc = r0 + (r1 - r0) * v
    S0[k, 0] = rc * np.cos(th); S0[k, 1] = y0 + (y1 - y0) * v; S0[k, 2] = rc * np.sin(th)
    te = .4 + turns * TAU; ct, stn = math.cos(te), math.sin(te)
    P0 = np.array([r1 * ct, y1, r1 * stn])
    T = np.array([-stn, 0., ct]); Rd = np.array([ct, 0., stn]); Up = np.array([0., 1., 0.])
    def bez(off):
        t_, r_, u_ = off; return P0 + t_ * T + r_ * Rd + u_ * Up
    P1 = bez((16., 0., 6.))
    hy = _lerp3(p, LOOSE_HEADY, 1., TIGHT_HEADY)              # neck rise: a bit higher and more open when loose, lower and tucked when tight
    P2 = bez((5.84, -22.58, 68. * hy)); P3 = bez((-24.48, -30.34, 63. * hy))
    S0[~k] = _bez(P0, P1, P2, P3, (u[~k] - .70) / .30)
    return S0
LOOSE_SPAN, TIGHT_SPAN = 1.1, 2.2
LOOSE_RR, TIGHT_RR = 41., 27.5
LOOSE_WAVE, TIGHT_WAVE = 5.0, 2.5
LOOSE_WF, TIGHT_WF = 1.4, 2.6
LOOSE_T, TIGHT_T = 1.3, 3.3
LOOSE_R0, TIGHT_R0 = 46., 33.
LOOSE_R1, TIGHT_R1 = 34., 17.
LOOSE_Y0, TIGHT_Y0 = -66., -66.
LOOSE_Y1, TIGHT_Y1 = -30., -46.
LOOSE_HEADY, TIGHT_HEADY = 1.05, .85
S0 = _coil(.5)

FOC = 15 * math.cos(TILT)                                    # zoom focus: the coil's middle (screen offset below the centre)
ZOOM = .75                                                    # beat 3 zooms the camera in to 1.75x
def spine(e, g, hum, ph, pitch, swim, yc4):
    """Beat 2: lowered tail-first into the wine and coiling (e). Beat 4: circling the inner ring with a slow S-wave (g)."""
    u = SU
    fe = ssv((e * 1.25 - .25 - .7 * u) / .3)                       # the tail lands first, the head last
    SH = np.empty((NP, 3)); SH[:, 0] = 5 * np.sin(3 * u + .5); SH[:, 1] = 115 + 150 * u - 140 * e; SH[:, 2] = 3 * np.sin(2 * u)
    sp = SH + (_coil(pitch) - SH) * fe[:, None]
    if g > 0:
        span = _lerp3(pitch, LOOSE_SPAN, 1.6, TIGHT_SPAN) * math.pi
        th = swim - (1 - u) * span                                   # head leads around the ring
        r4 = _lerp3(pitch, LOOSE_RR, 31., TIGHT_RR); wav = _lerp3(pitch, LOOSE_WAVE, 4.0, TIGHT_WAVE); wf = _lerp3(pitch, LOOSE_WF, 2.0, TIGHT_WF)
        rr = r4 + wav * np.sin(TAU * wf * u - ph * 1.1) * (.35 + .65 * (1 - u))   # the slow swish (a travelling S-wave)
        SC = np.stack([rr * np.cos(th), yc4 + 2.0 * np.sin(TAU * 1.5 * u - ph * .9), rr * np.sin(th)], -1)
        fg = ssv(g * 1.6 - (1 - u) * .6)
        sp = sp + (SC - sp) * fg[:, None]
    k = 1 - ss(g)
    if hum > .001:
        sp[:, 0] += hum * 3.2 * np.sin(ph + SU * 6) * (.3 + .7 * SU) * k   # a slow sway / breath, a few pixels
        sp[:, 2] += hum * 2.0 * np.cos(ph * .8 + SU * 5) * SU * k
    return sp
def spine_leap(leap, hum, ph, pitch):
    """Return beat +2: glowing serpent arches gracefully up and out through the open jar neck (head-first)."""
    u = SU
    base = _coil(pitch)
    # Head (u=1) leads up through neck (y=+64..+180 in 3D where +Y is screen-up), tail (u=0) trails smoothly
    fl = ssv((leap * 1.35 - (1.0 - u) * .45) / .55)
    arch = np.empty((NP, 3))
    rise = -20.0 + 255.0 * fl + 75.0 * u * fl
    arch[:, 0] = 16.0 * np.sin(math.pi * fl + 2.6 * u) * (1.0 - .35 * fl) + 4.0 * np.sin(ph + 5.0 * u)
    arch[:, 1] = rise
    arch[:, 2] = 10.0 * np.cos(math.pi * fl + 2.0 * u) * (1.0 - .4 * fl)
    sp = base + (arch - base) * fl[:, None]
    if hum > .001:
        sp[:, 0] += hum * 2.4 * np.sin(ph + u * 5.0)
    return sp
def cross3(u, v):
    a0, a1, a2 = u[..., 0], u[..., 1], u[..., 2]; b0, b1, b2 = v[..., 0], v[..., 1], v[..., 2]
    return np.stack([a1 * b2 - a2 * b1, a2 * b0 - a0 * b2, a0 * b1 - a1 * b0], -1)
def tube(sp, rad):
    """Vertices (NP, NSIDE, 3) of the tube; frames by parallel transport (no popping as the spine moves)."""
    T = np.gradient(sp, axis=0); T = T / (np.linalg.norm(T, axis=1, keepdims=True) + 1e-9)
    Tl = T.tolist(); t = Tl[0]
    d = t[0]; nx, ny, nz = 1 - d * t[0], -d * t[1], -d * t[2]
    L = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0; nx, ny, nz = nx / L, ny / L, nz / L
    N = []
    for t in Tl:
        d = nx * t[0] + ny * t[1] + nz * t[2]; nx, ny, nz = nx - d * t[0], ny - d * t[1], nz - d * t[2]
        L = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0; nx, ny, nz = nx / L, ny / L, nz / L
        N.append((nx, ny, nz))
    N = np.array(N); B = cross3(T, N)
    return sp[:, None, :] + rad[:, None, None] * (COSA * N[:, None, :] + SINA * B[:, None, :])
def xform(P, a, b):
    ca, sa, cb, sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b)
    x, y, z = P[..., 0], P[..., 1], P[..., 2]
    x2, z2 = x * ca + z * sa, -x * sa + z * ca
    y3, z3 = y * cb - z2 * sb, y * sb + z2 * cb
    return np.stack([x2, y3, z3], -1)

# ------------------------------------------------------------------ the glass jar (screen space, drawn from a profile)
JY = np.array([-64, -56, -50, -44, -39, -34, -20, 0, 20, 40, 62, 67, 72, 76, 78.])
JW = np.array([42, 42, 46, 53, 58, 61, 61.5, 62, 62, 61.5, 61, 60, 57, 53, 50.])
SURF = -38.0                                                  # spirit level (screen offset from the centre)
CIRC_T = np.linspace(0, math.pi, 19)
COS_H, SIN_H = np.cos(CIRC_T), np.sin(CIRC_T)
DOME_T = np.linspace(0, math.pi, 17); DOME_C, DOME_S = np.cos(DOME_T), np.sin(DOME_T)
TOP_T = np.linspace(.15, math.pi - .15, 13); TOP_C, TOP_S = np.cos(TOP_T), np.sin(TOP_T)
FOLD_T = np.linspace(.5, 2.0, 9); FOLD_C, FOLD_S = np.cos(FOLD_T), np.sin(FOLD_T)
HEX6 = [(math.cos(k * TAU / 6), math.sin(k * TAU / 6)) for k in range(6)]
TEETH = 18
NZ = 48                                                       # liquid mask cached at 48 zoom steps
def liquid_mask(zf):
    """Grey mask of the wine inside the jar at camera zoom zf (bright under the surface, soft at the walls); tinted per frame.
    Returns (surface, (x0, y0)) cropped to its lit area; (x0, y0) is relative to the frame with the centre at (CX, CY + 1)."""
    Z = 1 + ZOOM * zf; Fy = FOC * zf
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32) + .5
    px = (xx - CX) / Z; py = (yy - CY - 1) / Z + Fy
    top, bot = SURF - 70 * ss((zf - .75) / .25), 78.0         # fully zoomed in we are under the surface: wine fills the frame
    wd = np.interp(py, JY, JW)
    wd = np.where(py < SURF, JW.max(), wd)
    edge = np.clip((wd - np.abs(px)) * Z / 4.0, 0, 1) * (py < bot)
    v = (1 - .45 * np.clip((py - SURF) / (bot - SURF), 0, 1)) * (1 - .35 * np.clip(np.abs(px) / wd, 0, 1) ** 4) * edge
    v *= np.clip((py - top) * Z / 3.0, 0, 1)
    a = np.clip(v * 255, 0, 255).astype(np.uint8)
    rows = np.nonzero(a.max(1))[0]; cols = np.nonzero(a.max(0))[0]
    if len(rows) == 0: return None, (0, 0)
    y0, y1, x0, x1 = rows[0], rows[-1] + 1, cols[0], cols[-1] + 1
    a = a[y0:y1, x0:x1]
    return pygame.surfarray.make_surface(np.repeat(a.T[:, :, None], 3, 2)), (int(x0), int(y0))
RING_T = np.linspace(0, TAU, 61); RING_C, RING_S = np.cos(RING_T), np.sin(RING_T)
ARC_T = np.linspace(0, 1.5, 16)

CHARMS = [(48, .6, 4.2, 'p1'), (60, 2.5, 5.4, 'p2'), (72, 4.2, 4.4, 'p1'), (84, 5.6, 6.2, 'p2'), (92, 1.4, 4.6, 'p1')]
FLAT = math.sin(TILT + .2)
def gpos(cen, r, th): return (cen[0] + r * math.cos(th), cen[1] + r * math.sin(th) * FLAT)
ORB_T = np.linspace(0, TAU, 49)

def swell(t_since):
    """Press glow envelope: 0.35 s smooth rise, 1.5 s smooth fade. Never a flash."""
    if t_since < 0 or t_since > 1.85: return 0.0
    if t_since < .35: return ss(t_since / .35)
    return 1 - ss((t_since - .35) / 1.5)

# ------------------------------------------------------------------ Ouroboros full-circle loop (Dec 20, 2026, approved storyboard)
# story 0.00  Coiled in Amber (snake resting coiled, head lowered)  -> 0.18 Awakening (head lifts, resonance rings wake)
#       0.42  Rising & Zooming (S-curve rise, cap lifts away, camera glides in, Amber -> Plum)
#       0.72  Circling the Center (top-down jade, open arc circling the glowing inner ring)
#       1.00  Ouroboros (head meets tail, closed ring, harmonic halo rings)
#       1.20  Golden Turn (ring turns + tightens, Jade -> Plum)  -> 1.40 Pulling Out to Jar (jar returns, spiral settles)
#       1.60  Seamless Return == 0.00 (pixel-identical; everything is a function of story % 1.6)
# Every pose is built from the same fixed key spines, so the loop closes exactly; idle life comes from slow time-based
# undulation, breathing, sway and ring drift that fade to zero at the closed Ouroboros and are continuous everywhere.
OURO_TH = 2.2
OURO_TURN = 1.0          # Golden Turn: extra slow ring rotation from story 1.00 -> 1.40 (radians); net 0 over the circle part
def _ouro_coil():
    return spine(1.0, 0.0, 0.0, 0.0, .5, 0.0, -FOC / math.cos(TILT))
def _ouro_neck(sp, dy, start=.66):
    sp = sp.copy(); k = ssv((SU - start) / (1 - start)); sp[:, 1] += dy * k
    return sp
def _ouro_swave(neck_k, amp, top=30, phs=0.0):
    u = SU
    rise = np.stack([amp * np.sin(TAU * u + phs + 1.2), -66 + (top + 66) * (u ** 1.15), 10 * np.cos(TAU * u + phs)], -1)
    w = neck_k * ssv((u - .25) / .75) ** .9
    return OURO_C + (rise - OURO_C) * w[:, None]
def _ouro_ring(sweep, R0, th0):
    u = SU; yc4 = -FOC / math.cos(TILT + .85)
    th = th0 + u * TAU * sweep
    return np.stack([R0 * np.cos(th), yc4 + 0 * u, R0 * np.sin(th)], -1)
def _ouro_helix(turns, r_tail, r_head, y_tail, y_head, th0):
    u = SU; th = th0 + u * turns * TAU; rc = r_tail + (r_head - r_tail) * u
    return np.stack([rc * np.cos(th), y_tail + (y_head - y_tail) * u, rc * np.sin(th)], -1)
OURO_C = _ouro_coil()                                        # the resting coil (head raised), as drawn before
OURO_REST = _ouro_neck(OURO_C, -30)                           # calm coiled rest: head lowered onto the coil
OURO_S = _ouro_swave(.85, 20, top=34)                         # rising S-curve
OURO_ARC = _ouro_ring(.76, 41, OURO_TH - .5)                  # open arc circling the centre
OURO_RING = _ouro_ring(1.05, 40, OURO_TH)                     # closed Ouroboros
OURO_RING2 = _ouro_ring(1.08, 36, OURO_TH + 1.1)              # Golden Turn: turned + tightened
OURO_SETTLE = .5 * _ouro_helix(1.7, 34, 20, -62, -34, 2.0) + .5 * OURO_C   # spiral settling back to the jar base
# pose keys: story, spine, zf, ja, gg, pitch, cap lift, mood, ring hum, halo, wake glow, currents
OURO_MOOD = ((0.00, .50), (0.18, .60), (0.42, .80), (0.60, 1.00), (1.00, 1.00), (1.20, .65), (1.40, .55), (1.60, .50))
def ouro_pose(p, spin, ph):
    """Continuous Ouroboros pose for cyclic phase p in [0, 1.6). Returns dict of camera / palette-independent amounts + spine."""
    u = SU
    rest_w = 1.0 - ss(p / .18) if p < .18 else (ss((p - 1.40) / .20) if p > 1.40 else 0.0)   # 1 at the resting coil
    # idle life (slow, smooth, time based)
    rest = OURO_REST.copy()
    kw = ssv((u - .55) / .45)
    rest[:, 1] += 2.2 * np.sin(ph * .55) * kw                                   # slow breath of the lowered head
    rest[:, 0] += 1.2 * np.sin(ph * .40 + 1.0) * kw
    coil = OURO_C.copy()
    coil[:, 0] += 1.6 * np.sin(ph + u * 6) * (.3 + .7 * u)
    coil[:, 2] += 1.0 * np.cos(ph * .8 + u * 5) * u
    coil[:, 1] += 1.2 * np.sin(ph * .6) * kw
    sw = OURO_S.copy()
    sw[:, 0] += 2.2 * np.sin(ph * .9 + u * 5) * u
    sw[:, 2] += 1.6 * np.cos(ph * .7 + u * 4) * u
    swim = 1.5 * spin
    arc = _ouro_ring(.76, 41, OURO_TH - .5 + .35 * swim)                         # keeps circling while idle
    arc[:, 0] += 1.6 * np.sin(TAU * 2.0 * u - ph * 1.0) * np.cos(OURO_TH - .5 + .35 * swim - (1 - u) * .76 * TAU)
    arc[:, 2] += 1.6 * np.sin(TAU * 2.0 * u - ph * 1.0) * np.sin(OURO_TH - .5 + .35 * swim - (1 - u) * .76 * TAU)
    ring = OURO_RING
    ring2 = _ouro_ring(1.08, 36, OURO_TH + 1.1 + .35 * swim)
    settle = OURO_SETTLE.copy()
    settle[:, 0] += 1.4 * np.sin(ph * .8 + u * 5) * u
    settle[:, 1] += 1.0 * np.sin(ph * .6) * kw
    K = [  # story, spine, zf, ja, gg, pitch, cap, halo, wake_glow, currents, ring_hum(None -> mood)
        (0.00, rest,   0.0, 1.0, 0.0,  .5, 0.0, 0.0, 0.0, 0.0, None),
        (0.18, coil,   0.0, 1.0, 0.0,  .5, 0.0, 0.0, 0.0, 0.0, .60),
        (0.42, sw,     .45, 1.0, 0.0,  .4, 1.0, 0.0, 0.0, 0.0, None),
        (0.72, arc,    1.0, 0.0, 1.0, 1.0, 1.0, 0.0, 0.0, 1.0, None),
        (1.00, ring,   1.0, 0.0, 1.0, 1.0, 1.0, .8, .5, 1.0, None),
        (1.20, ring2,  1.0, 0.0, 1.0, 1.0, 1.0, .5, .6, 1.0, None),
        (1.40, settle, .20, 1.0, .08, .5, 0.0, 0.0, 0.0, .08, None),
        (1.60, rest,   0.0, 1.0, 0.0,  .5, 0.0, 0.0, 0.0, 0.0, None),
    ]
    for i in range(len(K) - 1):
        if p <= K[i + 1][0] or i == len(K) - 2:
            A_, B_ = K[i], K[i + 1]
            break
    f = ss((p - A_[0]) / (B_[0] - A_[0]))
    sp = A_[1] + (B_[1] - A_[1]) * f
    vals = [A_[j] + (B_[j] - A_[j]) * f for j in range(2, 10)]
    zf, ja, gg, pitch, cap, halo, wake_glow, currents = vals
    mood = _ouro_track(OURO_MOOD, p)
    rh_a = mood if A_[10] is None else A_[10]; rh_b = mood if B_[10] is None else B_[10]
    ring_hum = rh_a + (rh_b - rh_a) * f
    return dict(sp=sp, zf=zf, ja=ja, gg=gg, pitch=pitch, cap=cap, mood=mood, ring_hum=ring_hum,
                halo=halo, wake_glow=wake_glow, currents=currents, rest_w=rest_w)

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
        s.glow_master = pygame.surfarray.make_surface(np.repeat(a.T[:, :, None], 3, 2))
        n2 = 212; yy, xx = np.mgrid[0:n2, 0:n2].astype(np.float32); d2 = np.hypot(xx - n2 / 2, yy - n2 / 2)
        la = np.clip(1 - d2 / 105, 0, 1) ** 1.5
        s.lift_master = np.repeat(la.T[:, :, None], 3, 2)
        s.lmask = {}; s.inner = None; s.mtint = {}
        s.head = None; s.spin_ = 0.0; s.fcache = {}; s.gtint = {}
        threading.Thread(target=s._prewarm, daemon=True).start()
    def _prewarm(s):
        """Builds the 33 background / chrome layers and the 48 wine-mask zoom steps off the frame loop, so the first sweep never stalls."""
        for bi in range(0, NM - 1, 8):
            try: s.bg(bi); s.overlay(bi)
            except Exception: return
            time.sleep(.01)
        for q in range(NZ):                                         # and the wine mask for every zoom step
            try:
                if q not in s.lmask: s.lmask[q] = liquid_mask(q / (NZ - 1))
            except Exception: return
            time.sleep(.005)
    # ---- cached layers ----
    def bg(s, mi):
        sf = s.bgc.get(mi)
        if sf is None:
            P = PALS[mi]; sf = pygame.Surface((W, H), 0, 32); sf.fill(P['bg'])
            delta = np.clip(np.array(P['lift'], float) - np.array(P['bg'], float), 0, 255)
            arr = (s.lift_master * delta[None, None, :]).astype(np.uint8)
            sf.blit(pygame.surfarray.make_surface(arr), (CX - 106, CY - 106), special_flags=pygame.BLEND_RGB_ADD)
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
        a = clamp(a, 0, .6); tint = (int(col[0] * a), int(col[1] * a), int(col[2] * a))
        k = (r, tint); t = s.gtint.get(k)                         # tinted sprites cached: a steady glow costs one blit
        if t is None:
            t = spr.copy(); t.fill(tint, special_flags=pygame.BLEND_RGB_MULT)
            if len(s.gtint) > 48: s.gtint.clear()
            s.gtint[k] = t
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
    def arc(s, frac, col):
        a0 = -math.pi / 2; n = max(2, int(90 * frac) + 1); th = np.linspace(a0, a0 + TAU * frac, n)
        r0, r1 = RING_R - 3, RING_R + 3
        outer = list(zip((CX + r1 * np.cos(th)).tolist(), (CY + r1 * np.sin(th)).tolist()))
        inner = list(zip((CX + r0 * np.cos(th[::-1])).tolist(), (CY + r0 * np.sin(th[::-1])).tolist()))
        pygame.draw.polygon(s.su, col, outer + inner)
        pygame.draw.aalines(s.su, col, False, outer); pygame.draw.aalines(s.su, col, False, inner)
    # ---- one frame ----
    def stage_mask(s):
        m = getattr(s, '_smask', None)
        if m is None:                                   # soft-edged mask of the story stage circle (inside the timer ring)
            xx, yy = np.meshgrid(np.arange(W) + .5, np.arange(H) + .5, indexing='ij')
            d = np.hypot(xx - CX, yy - CY)
            m = np.clip(R + .5 - d, 0.0, 1.0).astype(np.float32)[:, :, None]
            s._smask = m
        return m
    def fade_stage(s, ref, k, keep):
        """Inside the stage circle only: su = ref + k * (su - ref) + keep * (other - ref). Outside (frame, timer ring, strip) untouched."""
        m = s.stage_mask()
        a = pygame.surfarray.pixels3d(s.su).astype(np.float32)
        r = pygame.surfarray.pixels3d(ref).astype(np.float32)
        out = r + k * (a - r)
        if keep is not None:
            o, ka = keep
            out = out + ka * (pygame.surfarray.pixels3d(o).astype(np.float32) - r)
        res = a + m * (out - a)
        pygame.surfarray.pixels3d(s.su)[:] = np.clip(np.rint(res), 0, 255).astype(np.uint8)
    def frame(s, st, _scene=None):
        sun = st.sun(); t = st.t
        sp_ = story_phase(st.story)                  # cyclic Ouroboros phase 0..1.6 (1.6 == 0.0, seamless)
        pose = ouro_pose(sp_, st.spin, st.ph)
        mi = midx(st.m); P = PALS[mi]; su = s.su; bgc = P['bg']
        bi = ((mi + 4) // 8 * 8) % (NM - 1)          # background + chrome use 48 cyclic palette steps (cached once each)
        su.blit(s.bg(bi), (0, 0))
        mood = pose['mood']
        zf, ja, gg, pitch = pose['zf'], pose['ja'], pose['gg'], pose['pitch']
        cap_lift = pose['cap']; e = 1.0
        Z = 1 + ZOOM * zf; Fy = FOC * zf                             # camera glides in / pulls back out
        lift = (1 - sun) * R * 1.1
        cen = (CX, CY + 1 + lift)
        a = -.15 + .35 * math.sin(t * .09) * (1 - gg)                # head kept mostly in profile
        b = TILT + .05 * ss(mood) * math.sin(t * .45) * (1 - gg) + .85 * gg
        ph = st.ph; hum = mood
        wake = .35 + .65 * ss(mood / .6)
        vg = 1 - .35 * PALW[mi][2]                                  # Jade accents stay faint
        pr = {k: swell(t - st.press_t[k]) for k in 'xyg'}
        spin = st.spin; swim = 1.5 * spin
        yc4 = -FOC / math.cos(b)
        ringpos = (cen[0], cen[1] + (-yc4 * math.cos(b) - Fy) * Z)
        if ja > .01: s.jar(P, cen, ja, e, b, hum, ph, Z, Fy, back=True, cap_lift=cap_lift, rip_ov=0.0)
        # the wine: a pre-rendered mask for this zoom step, tinted
        la = .30 + .30 * wake + .25 * pr['x']
        rbase = tuple(min(255, bgc[q] + max(0, P['liq'][q] - bgc[q]) * la * .8) for q in range(3))
        msk, off = s.lmask_at(zf)
        if msk is not None:
            col = tuple(int(max(0, P['liq'][q] - bgc[q]) * la) for q in range(3))
            mk = (id(msk), col); m = s.mtint.get(mk)
            if m is None:
                m = msk.copy(); m.fill(col, special_flags=pygame.BLEND_RGB_MULT)
                if len(s.mtint) > 12: s.mtint.clear()
                s.mtint[mk] = m
            su.blit(m, (off[0], off[1] + int(round(lift))), special_flags=pygame.BLEND_RGB_ADD)
        bloom = .14 * zf + .10 * gg
        if bloom > .01: s.glow(P['liq'], bloom * (.7 + .3 * wake), ringpos, 70)
        if pose['currents'] > .01: s.currents(P, ringpos, pose['currents'], swim, rbase, vg)
        rh = pose['ring_hum']
        nring = 0 if rh < .04 else int(round(1 + 3 * rh))
        if pr['y'] > 0 and nring == 0: nring = 1
        yc = 20 * (1 - zf)
        rc0 = (cen[0], cen[1] + (yc - Fy) * Z)
        ringc = (rc0[0], rc0[1] + (ringpos[1] - rc0[1]) * gg)
        rad = 34 + 2 * zf; height = 44 * (1 - .5 * gg)
        if nring: s.rings(P, ringc, b, rh, ph, rad, height, nring, pr['y'], False, vg, rbase)
        # Ouroboros: soft golden glow in the centre + thin harmonic halo rings (slow breathing, never a flash)
        wg = pose['wake_glow']
        if wg > .01: s.glow(GOLD, .16 * wg, ringpos, 64)
        halo = pose['halo']
        if halo > .01:
            br = 1.0 + .06 * math.sin(ph * .5)
            for k, rr in enumerate((62, 76, 90)):
                al = (.30 - .07 * k) * halo * vg
                pts = list(zip((ringpos[0] + rr * br * RING_C).tolist(), (ringpos[1] + rr * br * RING_S).tolist()))
                s.line(pts, mixc(bgc, P['vib'], al), thick=False)
        s.head = None
        sp = pose['sp']
        rs = TUBE_R * PROF * (1.1 - .2 * pitch * (1 - gg)) * (1 - .32 * gg) * (1 + .04 * hum * math.sin(ph * .5))
        s.inner = (ringpos, gg, st.timer_frac(), 0, pr['g'], spin, rbase)
        s.serpent(P, mi, sp, rs, a, b, cen, wake, zf, max(gg, 1.0 if gg > .02 else 0.0), pr, Z, Fy, yc4 * math.sin(b))
        if nring: s.rings(P, ringc, b, rh, ph, rad, height, nring, pr['y'], True, vg, rbase)
        if ja > .01: s.jar(P, cen, ja, e, b, hum, ph, Z, Fy, back=False, cap_lift=cap_lift, rip_ov=0.0)
        # glows (pre-rendered sprites, additive, slow)
        if mood > .05: s.glow(P['vib'], .09 * mood * vg, ringc, 44)
        if pr['x'] > 0: s.glow(P['vib'], .40 * pr['x'] * (.6 + .4 * vg), ringc, 36 + 6 * gg)
        if pr['g'] > 0 and s.head is not None: s.glow(P['c2'], .42 * pr['g'], s.head, 18 + 6 * zf)   # K3: the head's scales swell
        for v in st.visitors:                                       # HAT tap: one slow ring outwards
            u = (t - v) / 6.0
            if 0 <= u < 1:
                rr = 20 + 72 * ss(u); al = .5 * math.sin(math.pi * u) ** 1.5
                pts = list(zip((cen[0] + rr * RING_C).tolist(), (cen[1] + rr * .9 * RING_S).tolist()))
                s.line(pts, mixc(P['lift'], P['vib'], al), thick=False)
        # chrome
        su.blit(s.overlay(bi), (0, 0))
        prog = st.timer_frac()
        if prog > 0.002: s.arc(prog, KX.ring_gold(st, GOLD, PALS[bi]['out']))   # elapsed = gold; ~50 % dimmed while paused (RYA-7)
        pygame.gfxdraw.filled_circle(su, CX, CY - RING_R, 5, mixc(FRAME, (0, 0, 0), .5))
        pygame.gfxdraw.aacircle(su, CX, CY - RING_R, 5, KX.ring_gold(st, GOLD, PALS[bi]['out']))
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
    def lmask_at(s, zf):
        q = int(round(clamp(zf, 0, 1) * (NZ - 1))); ent = s.lmask.get(q)
        if ent is None: ent = liquid_mask(q / (NZ - 1)); s.lmask[q] = ent
        return ent
    # ---- parts ----
    def jar(s, P, cen, ja, e, b, hum, ph, Z, Fy, back, cap_lift=None, rip_ov=None):
        su = s.su; bgc = P['lift']; sb = math.sin(b); cx, cy = cen
        def X(x): return cx + x * Z
        def Y(y): return cy + (y - Fy) * Z
        if back:
            # back halves of the rim and the wine surface (upper half on screen), faint
            for yy, rx, al in ((-64, 42, .22), (SURF, 61, .30)):
                ry = rx * sb
                pts = list(zip(X(rx * COS_H).tolist(), Y(yy - ry * SIN_H).tolist()))
                s.line(pts, mixc(bgc, P['liqs'] if yy == SURF else P['glass'], al * ja), thick=False)
            return
        # walls
        wc = mixc(bgc, P['glass'], .42 * ja)
        for sg in (-1, 1):
            s.line(list(zip(X(sg * JW).tolist(), Y(JY).tolist())), wc, thick=True)
        # front halves: bottom, wine surface (with a slow gentle tilt from the current), rim
        tl = .9 * hum * math.sin(ph * .6)
        for yy, rx, al, key in ((78, 50, .30, 'glass'), (SURF, 61, .55, 'liqs'), (-64, 42, .55, 'glass')):
            ry = rx * sb; xs = rx * COS_H
            ys = yy + ry * SIN_H + (tl * COS_H if key == 'liqs' else 0)
            s.line(list(zip(X(xs).tolist(), Y(ys).tolist())), mixc(bgc, P[key], al * ja), thick=key != 'glass' or yy < 0)
        # ripples on the surface while the serpent slips in: two slow widening rings
        ra = rip_ov if rip_ov is not None else math.sin(math.pi * ss((e - .2) / .7))
        if ra > .02:
            for k in range(2):
                fr = (ph * .045 + k * .5) % 1; rx = 8 + 40 * fr; al = .45 * ra * math.sin(math.pi * fr)
                ry = rx * sb
                pts = list(zip(X(rx * RING_C).tolist(), Y(SURF + ry * RING_S).tolist()))
                s.line(pts, mixc(bgc, P['liqs'], al * ja), thick=False)
        # glass highlights: two still streaks
        s.line([(X(-49), Y(-26)), (X(-50), Y(50))], mixc(bgc, P['glass'], .20 * ja), thick=False)
        s.line([(X(53), Y(-20)), (X(54), Y(8))], mixc(bgc, P['glass'], .12 * ja), thick=False)
        # purple silk cap with a serrated hem; at the start of beat 2 it lifts straight up and out of the frame (no fade, no ghost)
        cl = cap_lift if cap_lift is not None else ss(e / .25)
        if cl < .999:
            y0 = -64 - 80 * cl
            dome = list(zip(X(46 * DOME_C).tolist(), Y(y0 + 2 - 15 * DOME_S).tolist()))
            hem = [(X(47 - 94 * k / TEETH), Y(y0 + 9 + (3.5 if k % 2 == 0 else 0) + 2.0 * math.sin(math.pi * k / TEETH))) for k in range(TEETH + 1)]
            poly = dome + hem
            dcol, ucol = P['silkd'], P['silk']
            pygame.gfxdraw.filled_polygon(su, poly, dcol); pygame.gfxdraw.aapolygon(su, poly, dcol)
            top = list(zip(X(44 * TOP_C).tolist(), Y(y0 + 1 - 14 * TOP_S).tolist()))
            pygame.gfxdraw.filled_polygon(su, top, ucol); pygame.gfxdraw.aapolygon(su, top, ucol)
            s.line(list(zip(X(33 * FOLD_C).tolist(), Y(y0 - 9 - 6 * FOLD_S).tolist())), mixc(bgc, P['silkh'], .5), thick=False)
            s.line(list(zip(X(45 * DOME_C).tolist(), Y(y0 + 4 + 4 * DOME_S).tolist())), mixc(bgc, FRAME, .55), thick=True)
        # the paper talisman tag, tied at the neck, hanging on the left (abstract ink strokes and a small hex seal)
        tx, ty = X(-55), Y(-12); sc = Z
        s.line([(X(-40), Y(-60)), (X(-54), Y(-33))], mixc(bgc, FRAME, .4 * ja), thick=False)
        ang = -.08; ca_, sa_ = math.cos(ang) * sc, math.sin(ang) * sc
        def rp(x, y): return (tx + x * ca_ - y * sa_, ty + x * sa_ + y * ca_)
        quad = [rp(-8, -21), rp(8, -21), rp(8, 21), rp(-8, 21)]
        pcol = mixc(mixc(P['bg'], bgc, .3), P['paper'], .78 * ja)
        pygame.gfxdraw.filled_polygon(su, quad, pcol); pygame.gfxdraw.aapolygon(su, quad, pcol)
        icol = mixc(pcol, P['ink'], .85)
        for (x0, y0, x1, y1) in ((-4, -17, 3, -17), (-1, -19, -2, -12), (2, -15, 4, -12), (-4, -8, 4, -8), (0, -10, -3, -3), (1, -6, 4, -3), (-3, 0, 3, 0), (-3, 0, -3, 6), (3, 0, 3, 6), (-3, 6, 3, 6)):
            pygame.draw.aaline(su, icol, rp(x0, y0), rp(x1, y1))
        hs = [rp(3.2 * hx_, 14 + 3.2 * hy_) for hx_, hy_ in HEX6]
        pygame.gfxdraw.aapolygon(su, hs, mixc(pcol, P['seal'], .9))
    def rings(s, P, cen, b, hum, ph, rad, height, n, press, front, vg, base):
        cb, sb = math.cos(b), math.sin(b)
        for k in range(n):
            frac = ((k + .5) / n + ph * .03) % 1                          # slow rising refraction rings
            y0 = -height + 2 * height * frac
            r = rad * (1.25 + .25 * math.sin(math.pi * frac)) + 8 * press
            al = ((.16 + .40 * ss(hum)) * math.sin(math.pi * frac) + .5 * press) * vg
            al = clamp(al, 0, .8)
            q = CIRC_T if front else CIRC_T + math.pi
            xs = cen[0] + r * np.cos(q); ys = cen[1] - (y0 * cb - r * np.sin(q) * sb)
            s.line(list(zip(xs.tolist(), ys.tolist())), mixc(base, P['vib'], al), thick=front)   # over the wine's own colour: never a dark band
    def currents(s, P, pos, gg, swim, base, vg):
        """Beat 4: four faint arcs of slow liquid current turning with the serpent."""
        for rr, off in ((46, 0.0), (46, math.pi), (88, .8), (88, .8 + math.pi)):
            th = off + swim * (.9 if rr < 60 else .6) + ARC_T
            al = (.20 if rr < 60 else .14) * gg * vg
            pts = list(zip((pos[0] + rr * np.cos(th)).tolist(), (pos[1] + rr * .96 * np.sin(th)).tolist()))
            s.line(pts, mixc(base, P['arm'], al), thick=False)
    def inner_ring(s, P):
        """Beat 4: the calm inner timer ring (progress from the top, clockwise), with C's earned crystal beads on it."""
        pos, gg, frac, nb, press, spin, base = s.inner
        if gg <= .02: return
        r = 30
        s.glow(P['vib'], (.08 + .14 * press) * gg, pos, 46)
        idle = frac <= .002
        pts = list(zip((pos[0] + r * RING_C).tolist(), (pos[1] + r * RING_S).tolist()))
        s.line(pts, base, thick=True)                                   # remaining = background (wine) colour
        if not idle:
            th = -math.pi / 2 + np.linspace(0, TAU * frac, max(2, int(60 * frac) + 1))
            for rr in (r - .5, r + .5):
                s.line(list(zip((pos[0] + rr * np.cos(th)).tolist(), (pos[1] + rr * np.sin(th)).tolist())), mixc(base, GOLD, gg), thick=True)   # elapsed = gold
        for k in range(nb):
            q = -math.pi / 2 + k * TAU / 5
            s.charm(P, (pos[0] + r * math.cos(q), pos[1] + r * math.sin(q)), 4.2, 'p2' if k % 2 else 'p1', gg, spin + k, press)
    def serpent(s, P, mi, sp, rs, a, b, cen, wake, zf, gg, pr, Z, Fy, split_z):
        su = s.su
        V = tube(sp, rs)
        T = xform(V, a, b); C = xform(sp, a, b)
        q0 = T[:-1]; q1 = np.roll(q0, -1, 1); q3 = T[1:]; q2 = np.roll(q3, -1, 1)
        n = cross3(q2 - q0, q3 - q1); ctr = (q0 + q1 + q2 + q3) * .25
        nn = np.linalg.norm(n, axis=-1); ok = nn > 1e-6
        n = n / np.where(ok, nn, 1)[..., None]
        mid = ((C[:-1] + C[1:]) * .5)[:, None, :]
        flip = np.sum(n * (ctr - mid), -1) < 0; n[flip] *= -1
        vis = ok & (n[..., 2] > -.02)
        vi = int(round(clamp(.25 + .75 * wake + .15 * zf, 0, 1) * (NV - 1)))
        lit = int(round(4 * zf + 3 * pr['g']))                                     # close up, the hex scales catch the light
        shv = np.clip(n @ LIGHT * .5 + .5, 0, 1)
        si = np.clip(np.round(shv * (NSH - 1)).astype(int) - PAT + lit, 0, NSH - 1)
        ii, jj = np.nonzero(vis)
        zc = ctr[ii, jj, 2]; order = np.argsort(zc)
        F = FACE[mi, vi]
        SX = np.empty(T.shape[:2] + (2,)); SX[..., 0] = cen[0] + T[..., 0] * Z; SX[..., 1] = cen[1] - (T[..., 1] + Fy) * Z
        s0 = SX[:-1]; s3 = SX[1:]
        Q = np.stack([s0, np.roll(s0, -1, 1), np.roll(s3, -1, 1), s3], -2)       # (NP-1, NSIDE, 4, 2) screen quads
        ccol = s.fcache.get((mi, vi))
        if ccol is None:
            ccol = [tuple(int(v) for v in F[k]) for k in range(NSH)]
            if len(s.fcache) > 512: s.fcache.clear()
            s.fcache[(mi, vi)] = ccol
        oi, oj = ii[order], jj[order]
        Ql = Q[oi, oj].tolist(); sil = si[oi, oj].tolist()
        split = int(np.searchsorted(zc[order], split_z)) if gg > .02 else -1     # the inner ring sits between the back and front coils
        draw = pygame.draw.polygon
        if split < 0:
            for q, k in zip(Ql, sil): draw(su, ccol[k], q)
        else:
            for kk, (q, k) in enumerate(zip(Ql, sil)):
                if kk == split: s.inner_ring(P)
                draw(su, ccol[k], q)
            if split >= len(Ql): s.inner_ring(P)
        # the head: two pale fangs when it faces us; position kept for the K3 swell
        Cs = C.tolist(); hc = Cs[-4]; sn = Cs[-1]
        def sp_(p): return (cen[0] + p[0] * Z, cen[1] - (p[1] + Fy) * Z)
        s.head = sp_(hc)
        fa = .45 + .4 * wake
        if sn[2] >= hc[2] - 2:
            dn = xform(np.array([0., -1., 0.]), a, b).tolist()
            hx_, hy_ = sn[0] - hc[0], -(sn[1] - hc[1]); hl = math.hypot(hx_, hy_) or 1.0
            px, py = -hy_ / hl * 2.2 * Z, hx_ / hl * 2.2 * Z
            bx, by = sp_(Cs[-3])
            fl = 6.5 * float(rs[-4]) / TUBE_R * Z
            fc = mixc(ccol[NSH // 2], P['fang'], fa)
            for sg in (-1, 1):
                x0, y0 = bx + sg * px, by + sg * py
                pygame.draw.aaline(su, fc, (x0, y0), (x0 + dn[0] * fl, y0 - dn[1] * fl))
            ex, ey = (px, py) if py < 0 else (-px, -py)                    # a small dark eye on the upper side of the head
            hr = float(rs[-5]) * .55 / 2.2
            er = 1 if Z < 1.4 else 2
            pygame.gfxdraw.filled_circle(su, int(round(s.head[0] + ex * hr)), int(round(s.head[1] + ey * hr)), er, mixc(ccol[2], P['bg'], .4 * fa))
    def charm(s, P, p, rad, ck, a, rot, press):
        """A small hexagonal amber / crystal charm: a dark rim, a lit face, a soft highlight."""
        bgc = P['bg']
        if press > 0: s.glow(P[ck], .45 * press, p, rad * 2.6 + 4)
        def hexp(r, ox=0.0, oy=0.0, rr=rot * .3):
            return [(p[0] + ox + r * math.cos(rr + k * TAU / 6), p[1] + oy + r * math.sin(rr + k * TAU / 6)) for k in range(6)]
        o = hexp(rad + .6); cd = mixc(bgc, P[ck + 'd'], a)
        pygame.gfxdraw.filled_polygon(s.su, o, cd); pygame.gfxdraw.aapolygon(s.su, o, cd)
        i_ = hexp(rad * .72, -rad * .12, -rad * .12); cl = mixc(bgc, P[ck], a)
        pygame.gfxdraw.filled_polygon(s.su, i_, cl); pygame.gfxdraw.aapolygon(s.su, i_, cl)
        if rad > 3: pygame.gfxdraw.filled_circle(s.su, int(p[0] - rad * .35), int(p[1] - rad * .35), max(1, int(rad * .25)), mixc(bgc, P[ck + 'h'], a * .8))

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
        return palette_pos(s.story)     # the palette follows the cyclic Ouroboros story (K1 + focus timer)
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
SC_MODE = 'snakewine'
BED_GAIN = 2.0          # bed channel volume = sound_vol * BED_GAIN * lid * K1 wake * crossfade gain
HUM_MIX = 0.0            # Dec 22, 2026: legacy hum layer retired (Ryan approved); v3 soundscape beds play alone
# Snake Wine soundscape on the 1.6 Ouroboros loop (Dec 20, 2026): the shared 1.6 anchors of soundscape.py,
#   0.00 Stage 0, 0.45 Stage 1, 0.95 Stage 2 (circling / Ouroboros), 1.30 Stage 3 (return arc), 1.60 == 0.00 Stage 0.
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
            s.log('snakewine sound: %d loop banks + %d notes ready in %.1f s' % (len(_BUFS), len(_NOTE_BUFS), time.perf_counter() - t0))
        except Exception as e: s.log('snakewine sound build failed (%s)' % e)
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
    """Snake wine mode. With ctx (app.run_modes) it returns the next top-level mode ('galaxy') or None when it stops."""
    pygame.init()
    logf = os.path.expanduser('~/hexbox/snakewine.log')
    def log(msg):
        line = f'{time.strftime("%Y-%m-%d %H:%M:%S")} {msg}'; print(line, flush=True)
        try:
            with open(logf, 'a') as f: f.write(line + '\n')
        except OSError: pass
    managed = ctx is not None; ctx = ctx if managed else {}
    variant = (ctx.get('snakewine_variant') or getattr(a, 'variant', None) or os.environ.get('HEXBOX_SNAKEWINE_VARIANT') or 'A').upper()
    if variant not in VARIANTS: variant = 'A'
    st = State(variant, fade_in=bool(ctx.get('fade_in')))
    E = ctx.get('engine')                            # share the focus timer with the other modes
    if E is not None:
        away = time.perf_counter() - ctx.get('away_t', time.perf_counter())
        st.length = E.length; st.running = E.running
        st.elapsed = min(E.elapsed + (away * E.speed / 60 if E.running else 0), E.length); st.speed = E.speed
    gstate = ctx.get('snakewine_state')
    if gstate: st.tk1 = st.k1 = gstate[0]; st.m = st.target_m()      # restore this theme's story position only
    # shared across mode switches: focus timer (K2) and software volume (K3)
    if 'timer' in ctx: st.load_timer(ctx['timer'], time.perf_counter() - ctx.get('away_t', time.perf_counter()))
    st.story = st.story_target()
    if 'vol' in ctx: st.tk3 = st.k3 = clamp(ctx['vol'], 0.0, 1.0)
    KX.init_state(st, ctx, 'snakewine')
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
    log(f'snakewine mode started: variant {variant} lcd={"yes" if board else "no"} sound={"yes" if snd else "no"} vol={a.sound_vol} fps={a.fps}')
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
    lid_idle = LI.LidIdle(board, log, 'snakewine')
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
                KX.end_release(st); hat_folded = True; st.start_fold(); ctl('HAT hold -> fold back to the quiet wine jar')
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
                p = '/tmp/hexbox-shots/snakewine-%s-%s.png' % (st.variant, time.strftime('%H%M%S')); pygame.image.save(su, p); log('snapshot ' + p)
            for v in list(shot_ts):
                if st.t >= v:
                    shot_ts.remove(v); pygame.image.save(su, os.path.join(shot_dir, 'snakewine-%s-%05.1f.png' % (st.variant, v)))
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
        log('snakewine mode stopped' + (f' (switching to {nxt})' if nxt else ''))
        try: q.put(None, timeout=1); sth.join(timeout=2)
        except Exception: pass
        if snd: snd.close()
        if managed:
            ctx['snakewine_variant'] = st.variant; ctx['snakewine_state'] = (st.tk1, st.tk2, st.tk3); ctx['timer'] = st.timer_state(); ctx['vol'] = st.tk3; KX.save_ctx(st, ctx)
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
