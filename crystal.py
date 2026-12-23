"""Crystal mode "Achieve Hexellence" for the Hexbox (--mode crystal, the default since Dec 15, 2026).

Ported from the design mockup (panel/crystal/crystal.py) that Ryan picked. The box art's gold hexagon, indigo sky and
amethyst crystals, wrapped around Shapeshifter: the crystal cluster's lengths follow Shapeshifter's morphing profile
(jungle = spiky star cut, lo-fi = tall diamond, dune = wide fan, sea = rounded swell, seams = hybrids, Home = hexagon).

It shares EVERYTHING else with shapeshifter.py (same Engine behaviour, sound engine, Pico input, 3-knob mapping,
timer ring + minutes, sunrise, night tint, demo drift); shapeshifter.run() drives both modes and swaps renderers.

    "vibrating"  = one slow breath at 0.3 Hz (about +-1.5 % size and a gentle brightening), never a shake
    each note    = one soft round resonance ring humming outward from the cluster, fading over ~6.5 s
    connecting   = reaching a corner draws a gold line from the core to that corner's crystal over 2.5 s (then a quiet chime);
                   a seam draws a gold line between its two neighbouring corner crystals; Home joins all six in a gold hexagon

Comfort rules: no flicker, strobe, flashes, twinkle, grain or noise; still stars; slow smooth motion.
"""
import math
import numpy as np
import pygame, pygame.gfxdraw
import shapeshifter as SS
from shapeshifter import (W, H, GOLD, INK, clamp, mix, over, smooth, CX, CY, R, WARM, AMBER, TH, profile, culled,
                          PENTA, TAU, eo)

# ---- palettes (Dec 15, 2026 overnight: colour refinement toward the Achieve Hexellence box art) ----
# Only colours live here; shapes, motion and timings are identical for every palette.
# Select with the PALETTE constant below or the env var HEXBOX_CRYSTAL_PALETTE=original|boxart|teal|lilac.
def hexc(h): n = int(h.lstrip('#'), 16); return ((n >> 16) & 255, (n >> 8) & 255, n & 255)
def _pal(d): return {k: ([hexc(c) for c in v] if isinstance(v, list) else hexc(v)) for k, v in d.items()}
PALETTES = {
    # the palette Ryan saw in the mockups (kept selectable)
    'original': _pal(dict(VOID='#070510', SKY='#181134', SKY_LOW='#181134', SKY_IN='#281C52', STAR='#ECE2C4',
                          AM_L='#CEB4F6', AM_M='#966CD6', AM_D='#583894', AM_C='#7854BC', OUTL='#D6C4FA',
                          LINE_GOLD='#E3B04B', FRAME='#E3B04B', HOME_MID='#AA82BE', HOME_DRK='#6E548C',
                          CORNER_TINT=['#609678', '#BE6EAA', '#C88C50', '#5096AA'])),
    # CHOSEN: indigo-to-violet sky with a teal-blue lower glow, pale warm gold lines, bronze-gold inner frame,
    # warm-white stars, lilac crystals with pink-magenta lit faces
    'boxart': _pal(dict(VOID='#06061A', SKY='#161A4A', SKY_LOW='#1B2A5C', SKY_IN='#3A2A78', STAR='#FFF6E0',
                        AM_L='#E3B4E6', AM_M='#A98BE0', AM_D='#5E4494', AM_C='#9A7AD8', OUTL='#F1D6F4',
                        LINE_GOLD='#F1D79A', FRAME='#C9A45C', HOME_MID='#C4A0C8', HOME_DRK='#7E6A98',
                        CORNER_TINT=['#5FA890', '#C87AB8', '#D09A58', '#58B4C4'])),
    # runner-up: stronger teal/aqua lower sky (the art's water), cooler lavender crystals
    'teal': _pal(dict(VOID='#040A14', SKY='#0E1A44', SKY_LOW='#123E58', SKY_IN='#2C3A80', STAR='#FFF6E0',
                      AM_L='#D8B8EE', AM_M='#9C8AE0', AM_D='#54468E', AM_C='#7E8ED0', OUTL='#E8DCF8',
                      LINE_GOLD='#F1D79A', FRAME='#C9A45C', HOME_MID='#B8A8CC', HOME_DRK='#78709A',
                      CORNER_TINT=['#5FA890', '#C87AB8', '#D09A58', '#58B4C4'])),
    # rejected by the panel: paler, whiter lilac, closest to the art's light crystals but softer facet contrast
    'lilac': _pal(dict(VOID='#07061A', SKY='#191A4C', SKY_LOW='#22245A', SKY_IN='#42307E', STAR='#FFF6E0',
                       AM_L='#EFD2F2', AM_M='#C4A6EA', AM_D='#7A5EAE', AM_C='#B094E4', OUTL='#F8E6FA',
                       LINE_GOLD='#F1D79A', FRAME='#C9A45C', HOME_MID='#D0B4D4', HOME_DRK='#8E7AA8',
                       CORNER_TINT=['#5FA890', '#C87AB8', '#D09A58', '#58B4C4'])),
}
import os as _os
# Shape style (Dec 16, 2026): 'snowflake' = the radial cluster Ryan saw before; 'upright' = upright quartz-style crystal
# cluster (the reference art's language), 'geode' = an upright cluster standing in a ring of outward crystal points.
# Select with SHAPE below or env HEXBOX_CRYSTAL_SHAPE.
# 'morph' (default since Dec 16, 2026, Ryan approved 10:29 AM) = one continuous morph through Geode Burst, Ringed Planet
# and Crystal & Shards, driven by the same DRIFT x/y knobs as before. Revert: HEXBOX_CRYSTAL_SHAPE=upright (or snowflake).
SHAPE = _os.environ.get('HEXBOX_CRYSTAL_SHAPE', 'morph')
if SHAPE not in ('snowflake', 'upright', 'geode', 'morph'): SHAPE = 'morph'
PALETTE = _os.environ.get('HEXBOX_CRYSTAL_PALETTE', 'boxart')
if PALETTE not in PALETTES: PALETTE = 'boxart'
_P = PALETTES[PALETTE]
VOID, SKY, SKY_LOW, SKY_IN, STAR = _P['VOID'], _P['SKY'], _P['SKY_LOW'], _P['SKY_IN'], _P['STAR']
AM_L, AM_M, AM_D, AM_C, OUTL = _P['AM_L'], _P['AM_M'], _P['AM_D'], _P['AM_C'], _P['OUTL']
LINE_GOLD, FRAME, HOME_MID, HOME_DRK = _P['LINE_GOLD'], _P['FRAME'], _P['HOME_MID'], _P['HOME_DRK']
CORNER_TINT = _P['CORNER_TINT']
CORNERS = [(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)]                         # map coords (y up), as app.LAYERS
STARS = [(-.78, -.52, 1), (-.55, -.80, 2), (-.30, -.66, 1), (.22, -.84, 1), (.58, -.72, 2), (.82, -.40, 1),
         (-.86, .10, 1), (.86, .18, 1), (-.70, .62, 1), (.66, .64, 1), (-.12, .86, 1), (.36, .80, 1)]
N = 24                                                   # crystal directions round the cluster
CTH = np.array([-math.pi / 2 + TAU * k / N for k in range(N)]); CCOS, CSIN = np.cos(CTH), np.sin(CTH)
HEX_V = [k * N // 6 for k in range(6)]                    # the 6 main crystals sit on the hexagon vertices
MORPH_GAIN = 2.0                                          # the profile's variation, pushed so the morph reads at 26 mm
HEXPROF = np.array([math.cos(TAU / 12) / math.cos(((a + math.pi / 2) % (TAU / 6)) - TAU / 12) for a in CTH])
_IDX = ((CTH - TH[0]) / TAU * len(TH)) % len(TH); _I0 = np.floor(_IDX).astype(int); _FR = _IDX - _I0
_I0a, _I0b = _I0 % len(TH), (_I0 + 1) % len(TH)
CORNER_V = [5, 1, 2, 4]                                   # jungle TL, lo-fi TR, dune BR, sea BL -> main crystal index
SEAM_V = {'N': (5, 1), 'E': (1, 2), 'S': (2, 4), 'W': (4, 5)}
RES_LIFE = 6.5

def _mix(a, b, f): return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f)
def _over(c, a, base):
    if a < 0: a = 0.0
    elif a > 1: a = 1.0
    return (int(base[0] + (c[0] - base[0]) * a), int(base[1] + (c[1] - base[1]) * a), int(base[2] + (c[2] - base[2]) * a))

class Engine(SS.Engine):
    """Shapeshifter's Engine plus the constellation: which corners and seams have been reached (and when)."""
    def __init__(s, *a, **k):
        super().__init__(*a, **k); s.links = {}; s.crystal = True
    def sound(s, kind, midi=60, gain=1.0, delay=0.0):
        if getattr(s, 'crystal', False) and kind in ('marimba', 'rhodes', 'glass', 'sonar'):
            kind, gain = 'crystal', gain * .85            # musician: notes become soft crystal rings
        super().sound(kind, midi, gain, delay)
    def step(s, dt):
        super().step(dt)
        if not (s.lid and s.t - s.lid_t > 1.0): return
        for ci, (mx, my) in enumerate(CORNERS):
            if ci not in s.links and math.hypot(s.x - mx, s.y - my) < .16:
                s.links[ci] = s.t
                if s.crystal: s.sound('chime', 88 + PENTA[ci], .25, 2.5)      # quiet chime as the gold line finishes
        for nm in s.found:
            if nm not in s.links: s.links[nm] = s.t

def fillpoly(su, pts, col): pygame.gfxdraw.filled_polygon(su, pts, col)
def line(su, p, q, col, wdt=1):
    if wdt <= 1: pygame.draw.aaline(su, col, p, q); return
    dx, dy = q[0] - p[0], q[1] - p[1]; L = math.hypot(dx, dy) or 1
    nx, ny = -dy / L * wdt / 2, dx / L * wdt / 2
    pygame.gfxdraw.filled_polygon(su, [(p[0] + nx, p[1] + ny), (q[0] + nx, q[1] + ny), (q[0] - nx, q[1] - ny), (p[0] - nx, p[1] - ny)], col)
def hexagon(cx, cy, r, rot=-math.pi / 2): return [(cx + r * math.cos(rot + TAU * k / 6), cy + r * math.sin(rot + TAU * k / 6)) for k in range(6)]


# ==== continuous crystal morph (Ryan approved Dec 16, 2026 10:29 AM; from panel/crystal-morph/morph.py) ====
# Seven shared crystal prisms re-arrange between Geode Burst (left of the DRIFT map), Ringed Planet (top right) and
# Crystal & Shards (bottom right). The same DRIFT x/y and the same morph profile (tipr) drive it as the old cluster.
def _sstep(a, b, x):
    u = min(1.0, max(0.0, (x - a) / (b - a))); return u * u * (3 - 2 * u)

def morph_weights(x, y):
    r = _sstep(.16, .86, x)                # 0 on the left (geode), 1 on the right
    up = _sstep(.22, .78, y)               # 1 at the top (planet), 0 at the bottom (shards)
    return [1 - r, r * up, r * (1 - up)]

_MFAN = [(-78, .50, .075, .78), (-52, .74, .10, .88), (-26, .92, .12, .95), (0, 1.08, .15, 1.0),
         (26, .92, .12, .95), (52, .74, .10, .88), (78, .50, .075, .78)]
_MSHARD = {0: (200, 1.05, .46, .085), 1: (150, 1.02, .52, .095), 2: (262, 1.00, .38, .075),
           4: (-82, 1.05, .38, .075), 5: (-20, 1.02, .50, .09), 6: (26, 1.05, .46, .085)}

def _mlayouts(cx, cy, sc, T):
    G, P, M = [], [], []
    gx, gy = cx, cy + sc * .50
    for deg, lf, hw, dim in _MFAN:
        a = math.radians(deg - 90)
        j = int(round(((a + math.pi / 2) % TAU) / TAU * N)) % N
        L = lf * (T(j) * .75 + T(0) * .25) * 1.25
        G.append(dict(base=(gx + sc * .18 * math.cos(a), gy + sc * .18 * math.sin(a)), dir=a, len=L, hw=sc * hw, dim=dim))
    pr_ = sc * .46
    even = [-90 + 360.0 * k / 7 for k in range(7)]
    slot_of = {3: 0, 4: 1, 5: 2, 6: 3, 0: 4, 1: 5, 2: 6}
    for i in range(7):
        a = math.radians(even[slot_of[i]])
        j = int(round(((a + math.pi / 2) % TAU) / TAU * N)) % N
        main = (i == 3) or (slot_of[i] in (2, 5))
        ln = T(j) * (1.02 if main else .80)
        P.append(dict(base=(cx + pr_ * .85 * math.cos(a), cy + pr_ * .85 * math.sin(a)), dir=a, len=ln - pr_ * .85,
                      hw=sc * (.13 if main else .085), dim=1.0 if main else .82))
    for i in range(7):
        if i == 3:
            avg = sum(T(j) for j in range(N)) / N
            hgt = avg * 1.22 * (.85 + .15 * T(0) / avg)
            M.append(dict(base=(cx, cy + sc * .62), dir=-math.pi / 2, len=hgt, hw=sc * .26, dim=1.0))
        else:
            deg, rr, lf, hw = _MSHARD[i]; a = math.radians(deg)
            j = int(round(((a + math.pi / 2) % TAU) / TAU * N)) % N
            L = lf * T(j) * 1.15
            ox, oy = cx + sc * rr * math.cos(a) * 1.02, cy + sc * rr * math.sin(a) * .9 - sc * .02
            d = -math.pi / 2 + .55 * math.cos(a)
            M.append(dict(base=(ox - L * .5 * math.cos(d), oy - L * .5 * math.sin(d)), dir=d, len=L, hw=sc * hw, dim=.85))
    return G, P, M

def _mblend(gs, ws):
    sx = sum(w * math.cos(g['dir']) for g, w in zip(gs, ws)); sy = sum(w * math.sin(g['dir']) for g, w in zip(gs, ws))
    out = dict(dir=math.atan2(sy, sx))
    for key in ('len', 'hw', 'dim'):
        out[key] = sum(w * g[key] for g, w in zip(gs, ws))
    out['base'] = tuple(sum(w * g['base'][q] for g, w in zip(gs, ws)) for q in (0, 1))
    return out

def _mprism(su, E, base, d, ln, hw, C, dim, ks, bright, tint):
    ln = max(ln, hw * 1.8)
    cd, sd = math.cos(d), math.sin(d); px, py = -sd, cd
    tip = (base[0] + ln * cd, base[1] + ln * sd)
    caph = min(ln * .40, hw * 1.9)
    sh = (base[0] + (ln - caph) * cd, base[1] + (ln - caph) * sd)
    SL = (sh[0] + hw * px, sh[1] + hw * py); SR = (sh[0] - hw * px, sh[1] - hw * py)
    BL = (base[0] + hw * .9 * px, base[1] + hw * .9 * py); BR = (base[0] - hw * .9 * px, base[1] - hw * .9 * py)
    apex = (sh[0] + caph * .30 * cd, sh[1] + caph * .30 * sd)
    litL, midL, drk = C
    left_lit = math.cos(d + 3 * math.pi / 4) > 0
    cA = litL if left_lit else midL; cB = midL if left_lit else drk
    fillpoly(su, [BL, SL, apex, base], tint(cA, (.66 + .30 * bright) * dim * ks))
    fillpoly(su, [base, apex, SR, BR], tint(cB, (.68 + .24 * bright) * dim * ks))
    fillpoly(su, [SL, tip, apex], tint(_mix(cA, OUTL, .22), (.70 + .28 * bright) * dim * ks))
    fillpoly(su, [apex, tip, SR], tint(_mix(cB, midL, .3), (.66 + .26 * bright) * dim * ks))
    ol = tint(OUTL, ((.45 + .40 * E.glow) * bright * dim) * ks + .06)
    pts = [BL, SL, tip, SR, BR]
    for q in range(5): pygame.draw.aaline(su, ol, pts[q], pts[(q + 1) % 5])
    pygame.draw.aaline(su, ol, BL, BR)
    inner = tint(_mix(OUTL, LINE_GOLD, .25), (.30 + .35 * E.glow) * dim * ks)
    pygame.draw.aaline(su, inner, apex, base)
    pygame.draw.aaline(su, inner, SL, apex); pygame.draw.aaline(su, inner, apex, SR)
    return tip

_MTH = [q / 48 for q in range(49)]
def _mring(su, cx, cy, a, b, tilt, ra, rb, col, wdt):
    ct, st = math.cos(tilt), math.sin(tilt); pts = []
    for q in _MTH:
        th = a + (b - a) * q
        ex, ey = ra * math.cos(th), rb * math.sin(th)
        pts.append((cx + ex * ct - ey * st, cy + ex * st + ey * ct))
    if wdt >= 2: pygame.draw.lines(su, col, False, pts, wdt)
    pygame.draw.aalines(su, col, False, pts)

class Renderer(SS.Renderer):
    VOIDC = VOID
    def __init__(s):
        super().__init__()
        s.sky = pygame.Surface((W, H), 0, 32); s.sky.fill(VOID)
        for yy in range(H):                          # still sky gradient, built once: indigo at the top, SKY_LOW at the bottom
            v = clamp((yy - (CY - R)) / (2.0 * R), 0, 1); pygame.draw.line(s.sky, _mix(SKY, SKY_LOW, smooth(v)), (0, yy), (W, yy))
        glow = pygame.Surface((W, H), pygame.SRCALPHA)   # central nebula glow, fading out smoothly (no edge, no noise)
        for rr in range(R, 0, -1):
            u = 1 - rr / R; pygame.draw.circle(glow, tuple(SKY_IN) + (int(round(255 * .55 * u * u)),), (CX, CY), rr)
        s.sky.blit(glow, (0, 0))
        if PALETTE == 'original':                    # the original look: flat sky disc on the void, as in the mockups
            s.sky.fill(VOID); m = pygame.Surface((W, H), 0, 32); m.fill(VOID)
            for rr in range(R, 0, -1):
                u = 1 - rr / R; pygame.draw.circle(m, _mix(SKY, SKY_IN, .55 * u * u), (CX, CY), rr)
            s.sky = m
        s.back = None; s.back_key = None
    def disc(s, col, x, y, r):
        x, y, r = int(round(x)), int(round(y)), int(round(r))
        if r < 1: return
        pygame.gfxdraw.filled_circle(s.surf, x, y, r, col); pygame.gfxdraw.aacircle(s.surf, x, y, r, col)
    def upright_cluster(s, E, su, cx, cy, sc, tipr, bright, k, sun, night, hk, tint, mains):
        """Upright quartz-style crystals (like the box art): vertical prism bodies with pointed caps, flat facet planes
        lit from the upper left, in a cluster: one tall centre crystal, a medium one each side leaning out a little,
        and smaller ones at the feet. Heights follow the same morph profile as before (tipr), so the morph stays."""
        w = culled(E.x, E.y)
        tc = [sum(CORNER_TINT[i][j] * w[i] for i in range(4)) for j in range(3)]
        litL = _mix(_mix(AM_L, tc, .18), WARM, .40 * hk); midL = _mix(_mix(AM_M, tc, .18), HOME_MID, .40 * hk)
        drk = _mix(_mix(AM_D, tc, .18), HOME_DRK, .40 * hk)
        ks = k * sun
        T = lambda j: float(tipr[j % N])
        base_y = cy + sc * .62
        # (x offset, lean angle deg, height, half-width, dim) ; heights from the profile directions
        spec = [
            (-.62, -24, .62 * (T(15) + T(17)) / 2 + .10 * sc, .075, .78),
            (-.34, -13, .80 * (T(18) + T(19)) / 2 + .10 * sc, .105, .9),
            (0.0, 0, 1.02 * T(0) + .08 * sc, .15, 1.0),
            (.34, 13, .80 * (T(5) + T(6)) / 2 + .10 * sc, .105, .9),
            (.62, 24, .62 * (T(7) + T(9)) / 2 + .10 * sc, .075, .78),
        ]
        order = sorted(range(len(spec)), key=lambda i: (spec[i][4], -abs(spec[i][0])))
        tips_by = {}
        for i in order:
            xo, lean, hgt, hw, dim = spec[i]
            hgt = max(hgt, sc * .25)
            bx, by = cx + xo * sc, base_y
            la = math.radians(lean); ux, uy = math.sin(la), -math.cos(la)       # axis pointing up, leaning out
            px_, py_ = math.cos(la), math.sin(la)                              # across the crystal
            hwp = hw * sc
            tip = (bx + hgt * ux, by + hgt * uy)
            caph = min(hgt * .38, hwp * 1.9)
            sx, sy = bx + (hgt - caph) * ux, by + (hgt - caph) * uy            # shoulder line centre
            SL = (sx + hwp * px_, sy + hwp * py_); SR = (sx - hwp * px_, sy - hwp * py_)
            BL = (bx + hwp * .92 * px_, by + hwp * .92 * py_); BR = (bx - hwp * .92 * px_, by - hwp * .92 * py_)
            apex = (sx + caph * .30 * ux, sy + caph * .30 * uy)                # where the cap facets meet the centre ridge
            bmid = (bx, by)
            # facet planes: left body, right body, left cap, right cap, front cap
            c_lb = tint(litL, (.66 + .30 * bright) * dim * ks)
            c_rb = tint(drk, (.70 + .22 * bright) * dim * ks)
            c_lc = tint(_mix(litL, OUTL, .25), (.70 + .28 * bright) * dim * ks)
            c_rc = tint(midL, (.66 + .26 * bright) * dim * ks)
            c_fc = tint(_mix(midL, litL, .45), (.66 + .28 * bright) * dim * ks)
            fillpoly(su, [BL, SL, apex, bmid], c_lb)
            fillpoly(su, [bmid, apex, SR, BR], c_rb)
            fillpoly(su, [SL, tip, apex], c_lc)
            fillpoly(su, [apex, tip, SR], c_rc)
            tips_by[i] = tip
            ol = tint(OUTL, ((.45 + .40 * E.glow) * bright * dim) * ks + .06 * sun)
            pts = [BL, SL, tip, SR, BR]
            for q in range(5): pygame.draw.aaline(su, ol, pts[q], pts[(q + 1) % 5])
            pygame.draw.aaline(su, ol, BL, BR)
            inner = tint(_mix(OUTL, LINE_GOLD, .25), (.30 + .35 * E.glow) * dim * ks)
            pygame.draw.aaline(su, inner, apex, bmid)
            pygame.draw.aaline(su, inner, SL, apex); pygame.draw.aaline(su, inner, apex, SR)
        # constellation anchors: the six main directions map to cluster tips (top -> centre crystal, etc.)
        anchor = {0: 2, 1: 3, 2: 4, 3: 2, 4: 0, 5: 1}
        for v in range(6):
            mains.append((None, None, None, tips_by[anchor[v]], None, None, None))
        if E.wander: pygame.gfxdraw.aacircle(su, int(round(cx)), int(round(cy)), 14, tint(INK, .25 * sun))
        # Home: the gold hexagon frames the upright cluster (its six vertices), instead of joining the tips
        hcx, hcy, hr = cx, cy + sc * .05, sc * 1.12
        return [(hcx + hr * math.cos(CTH[HEX_V[v]]), hcy + hr * math.sin(CTH[HEX_V[v]])) for v in range(6)]

    # ---- continuous crystal morph (SHAPE == 'morph') ----
    def _mgeode(s, su, E, cx, cy, sc, ks, bright, hum, C, wg, tint):
        if wg < .01: return
        litL, midL, drk = C
        gx, gy = cx, cy + sc * .50 + (1 - wg) * sc * .55          # sinks down as it fades
        k_ = wg; gw, gh = sc * .66 * (.55 + .45 * wg), sc * .40 * (.55 + .45 * wg)
        rock = _mix(AM_D, VOID, .55)
        olg = tint(_mix(FRAME, OUTL, .1), .7 * ks * k_)
        shell = [(gx - gw, gy - gh * .02)]
        for j in range(1, 20):
            a_ = math.pi - math.pi * j / 20
            rr = 1.0 + (.04 if j % 2 else -.03)
            shell.append((gx + gw * rr * math.cos(a_), gy + gh * rr * math.sin(a_)))
        shell.append((gx + gw, gy - gh * .02))
        shell += [(gx + gw * .72, gy - gh * .26), (gx + gw * .46, gy - gh * .08), (gx + gw * .16, gy - gh * .30),
                  (gx - gw * .14, gy - gh * .10), (gx - gw * .44, gy - gh * .28), (gx - gw * .74, gy - gh * .08)]
        fade = lambda c: _mix(SKY_IN, c, k_)
        fillpoly(su, shell, tint(fade(rock), 1.0))
        for q in range(len(shell)): pygame.draw.aaline(su, olg, shell[q], shell[(q + 1) % len(shell)])
        hy = gy + gh * .10
        hollow = [(gx + gw * .60 * math.cos(math.pi * j / 16), hy + gh * .70 * math.sin(math.pi * j / 16)) for j in range(17)]
        fillpoly(su, hollow, tint(fade(_mix(VOID, SKY_IN, .35)), 1.0))
        pygame.draw.line(su, olg, (gx - gw * .60, hy), (gx + gw * .60, hy))
        for j in range(1, 8):
            a_ = math.pi * j / 8
            b0 = (gx + gw * .60 * math.cos(a_), hy + gh * .70 * math.sin(a_))
            L = .40 + .1 * (j % 2)
            tp = (gx + gw * .60 * (1 - L) * math.cos(a_), hy + gh * .70 * (1 - L) * math.sin(a_))
            px, py = -math.sin(a_), math.cos(a_); hwd = gw * .085
            lit = math.cos(a_) < 0
            fillpoly(su, [(b0[0] + hwd * px, b0[1] + hwd * py), tp, (b0[0] - hwd * px, b0[1] - hwd * py)], tint(fade(litL if lit else midL), .95 * ks))
        s.disc(tint(fade(_mix(litL, OUTL, .4)), (.55 + .2 * bright) * ks), gx, hy + gh * .30, gw * (.09 + .012 * hum))

    def _mplanet_geom(s, cx, cy, sc, wg, wp):
        wm_ = max(0.0, 1.0 - wg - wp)
        ms = wm_ / (wp + wm_) if (wp + wm_) > 0 else 0.0
        gs = wg / (wg + wp) if (wg + wp) > 0 else 0.0          # how much the geode is the other partner
        # FIX (stage 2): coming out of the geode the planet swells sooner, so it is never a small dark dot
        grow = wp ** (.55 + .9 * ms - .25 * gs)
        pr_ = sc * .46 * grow
        sink = gs
        pcy = cy + sc * .50 * (1 - grow) * sink
        # FIX (stage 5): the ring grows out later and its gold softens toward the sky as it goes, so no remnant arc
        rg = _sstep(.55, 1.0, wp)
        return grow, pr_, pcy, rg

    def _mplanet(s, su, E, cx, cy, sc, ks, bright, C, wp, tint, front, wg=0.0):
        """Ringed planet: always opaque, grows out of the geode / shrinks behind the central crystal. The planet body is
        drawn on small reusable layers the size of the planet (not full-screen), which keeps the frame cheap."""
        if wp <= .002: return
        litL, midL, drk = C
        grow, pr_, pcy, rg = s._mplanet_geom(cx, cy, sc, wg, wp)
        if pr_ < 1.5: return
        pcx = cx
        icx, icy = int(round(pcx)), int(round(pcy))
        tilt = math.radians(-22)
        ra, rb = pr_ * (1 + .95 * rg), pr_ * (.25 + .27 * rg)
        if rg > .01:
            rc = tint(_mix(_mix(LINE_GOLD, OUTL, .15), SKY_IN, .75 * (1 - rg)), .85 * ks * rg)
            rc2 = tint(_mix(LINE_GOLD, SKY_IN, .75 * (1 - rg)), .45 * ks * rg)
            a0, a1 = (math.pi, TAU) if not front else (0, math.pi)
            _mring(su, pcx, pcy, a0, a1, tilt, ra, rb, rc, 3)
            _mring(su, pcx, pcy, a0, a1, tilt, ra * .84, rb * .84, rc2, 1)
        if not front: return
        rp = int(round(pr_)); side = 2 * rp + 4
        lay = getattr(s, '_mlay', None)
        if lay is None or lay[0].get_width() < side:
            n = max(side, 2 * int(sc * .5) + 8)
            lay = s._mlay = [pygame.Surface((n, n), pygame.SRCALPHA) for _ in range(3)]
        ps, shade, cm = lay
        area = pygame.Rect(0, 0, side, side)
        ps.fill((0, 0, 0, 0), area); shade.fill((0, 0, 0, 0), area); cm.fill((0, 0, 0, 0), area)
        lc = (rp + 2, rp + 2)
        body = tint(_mix(AM_M, AM_L, .25), 1.0)
        pygame.draw.circle(ps, tuple(body) + (255,), lc, rp)
        for yo, hh, col, al in ((-.56, .15, _mix(litL, OUTL, .35), .75), (-.24, .16, drk, .6), (.08, .14, _mix(litL, midL, .3), .7), (.38, .15, drk, .55), (.62, .1, _mix(litL, midL, .4), .5)):
            yc = lc[1] + pr_ * yo
            band = [(lc[0] - pr_ - 2, yc - pr_ * hh / 2), (lc[0] + pr_ + 2, yc - pr_ * hh / 2 + pr_ * .10),
                    (lc[0] + pr_ + 2, yc + pr_ * hh / 2 + pr_ * .10), (lc[0] - pr_ - 2, yc + pr_ * hh / 2)]
            pygame.draw.polygon(ps, tuple(int(v) for v in tint(col, 1.0)) + (int(255 * al),), band)
        pygame.draw.circle(shade, tuple(int(v) for v in drk) + (120,), (int(round(lc[0] + pr_ * .28)), int(round(lc[1] + pr_ * .28))), int(round(pr_ * .92)))
        ps.blit(shade, (0, 0), area)
        pygame.draw.circle(cm, (255, 255, 255, 255), lc, rp)
        ps.blit(cm, (0, 0), area, special_flags=pygame.BLEND_RGBA_MULT)
        su.blit(ps, (icx - rp - 2, icy - rp - 2), area)
        pygame.gfxdraw.aacircle(su, icx, icy, rp, tint(OUTL, .7 * ks))

    def morph_cluster(s, E, su, cx, cy, sc, tipr, bright, k, sun, night, hk, tint, mains, hum):
        w = culled(E.x, E.y)
        tc = [sum(CORNER_TINT[i][q] * w[i] for i in range(4)) for q in range(3)]
        litL = _mix(_mix(AM_L, tc, .18), WARM, .40 * hk); midL = _mix(_mix(AM_M, tc, .18), HOME_MID, .40 * hk)
        drk = _mix(_mix(AM_D, tc, .18), HOME_DRK, .40 * hk)
        ks = k * sun
        C = (litL, midL, drk)
        T = lambda j: float(tipr[j % N])
        wg, wp, wm = morph_weights(E.x, E.y)
        s.disc(tint(AM_C, .15 * bright * ks), cx, cy, sc * .98)
        G, P, M = _mlayouts(cx, cy, sc, T)
        s._mplanet(su, E, cx, cy, sc, ks, bright, C, wp, tint, front=False, wg=wg)
        tips = [None] * 7
        def draw_el(i):
            e = _mblend((G[i], P[i], M[i]), (wg, wp, wm))
            if i == 3 and wm > .01:
                # element 3 becomes the big central crystal: it grows up out of the planet, its base sliding down to
                # the bottom of the planet so the planet ends up hidden behind it
                d3 = _sstep(.05, .85, wm / (wp + wm) if (wp + wm) > 0 else 0.0)
                pr_ = sc * .46 * (wp ** .55)
                bx, by = e['base']
                e['base'] = (bx, by + d3 * (pr_ * .95 - sc * .05))
                e['len'] = e['len'] + d3 * pr_ * .95
            tips[i] = _mprism(su, E, e['base'], e['dir'], e['len'], e['hw'], C, e['dim'], ks, bright, tint)
        for i in (0, 1, 2, 4, 5, 6): draw_el(i)
        s._mgeode(su, E, cx, cy, sc, ks, bright, hum, C, wg, tint)
        s._mplanet(su, E, cx, cy, sc, ks, bright, C, wp, tint, front=True, wg=wg)
        draw_el(3)            # the central crystal is always in front
        pick = [3, 5, 6, 0, 1, 2]
        for v in range(6):
            mains.append((None, None, None, tips[pick[v]], None, None, None))

    def backdrop(s, sun, night, home):
        """Sky + still stars + the gold hexagon frame. Cached while nothing about it changes (most frames)."""
        key = (round(sun, 3), round(night, 3), round(home, 3))
        if key == s.back_key: return s.back
        b = s.sky.copy(); su0 = s.surf; s.surf = b
        tint = lambda c, a, under: _over(_mix(c, AMBER, .30 * night), a, under)
        for sx, sy, sz in STARS: s.disc(tint(STAR, .55 * sun * (1 - .4 * night), SKY), CX + sx * R, CY + sy * R, sz)
        hpts = hexagon(CX, CY, R * .965); hcol = tint(FRAME, (.42 + .45 * home) * sun * (1 - .3 * night), SKY)
        for i in range(6): line(b, hpts[i], hpts[(i + 1) % 6], hcol, 2)
        for p in hpts: s.disc(tint(FRAME, (.55 + .4 * home) * sun, SKY), p[0], p[1], 2)
        s.surf = su0; s.back = b; s.back_key = key
        return b
    def frame(s, E):
        su = s.surf; t = E.t; w = culled(E.x, E.y); night = E.night; sun = E.sun(); hk = E.home
        su.blit(s.backdrop(sun, night, hk), (0, 0))
        k = (.55 + .45 * E.glow) * (1 - .45 * night) * (1 - .3 * E.pause_k)
        if E.finish_t is not None:      # finish: one slow exhale over 8 s, then rest
            u = (t - E.finish_t) / 8; k *= 1 - .35 * math.sin(math.pi * clamp(u, 0, 1))
        nk = .30 * night
        def tint(c, a, under=SKY_IN): return _over(_mix(c, AMBER, nk), a, under)
        # ---- cluster geometry: Shapeshifter's morph profile at 24 directions ----
        lift = (1 - sun) * R * 1.1                                       # sunrise: the crystals rise from below
        cx, cy = CX + (E.x - .5) * 26, CY - (E.y - .5) * 26 + lift
        hum = math.sin(TAU * .3 * t)                                     # the slow hum: 0.3 Hz
        sc = (60 + 4 * E.y) * (1 + .015 * hum)
        pr = profile(TH, w, E.glow, t, hk)
        prc = pr[_I0a] * (1 - _FR) + pr[_I0b] * _FR
        prc = prc * (1 - hk) + HEXPROF * hk
        mean = float(prc.mean()); prc = mean + (MORPH_GAIN * (1 - hk) + hk) * (prc - mean)
        tipr = sc * prc
        bright = (.62 + .30 * (.5 + .5 * hum)) * (.7 + .3 * E.glow)
        # ---- rings: note resonance rings from the cluster, plus Shapeshifter's pluck / visitor / chime rings ----
        icx, icy = int(round(cx)), int(round(cy))
        for r_ in E.ripples:
            age = t - r_['t0']
            if age < 0: continue
            if r_['layer'] is not None:
                life = max(5.5, r_['life']); u = age / life
                if u >= 1: continue
                a = .34 * smooth(clamp(age / 1.2, 0, 1)) * (1 - u) ** 1.3 * k * sun * (1 - .4 * night)
                if a < .02: continue
                rr = sc * .45 + (R * .93 - sc * .45) * eo(u)
                for mul, am in ((1.0, 1.0), (.86, .45)):                   # a ring and its soft echo just behind
                    col = tint(_mix(LINE_GOLD, OUTL, .45), a * am); ir = int(round(rr * mul))
                    if ir < 4: continue
                    pygame.draw.circle(su, col, (icx, icy), ir, 2); pygame.gfxdraw.aacircle(su, icx, icy, ir, col)
            else:
                u = age / r_['life']; fade = min(1, age / .4)
                a = r_['a'] * fade * (1 - u) ** 1.6 * sun * (.55 + .45 * E.glow) * (1 - .4 * night)
                if a < .02: continue
                rad = (r_['maxr'] - (r_['maxr'] - 30) * eo(u)) if r_['inward'] else 5 + (r_['maxr'] - 5) * eo(u)
                col = tint(r_['col'], a); ix, iy, ir = int(round(r_['x'])), int(round(r_['y'])), int(round(rad))
                if ir < r_['w'] + 1: continue
                pygame.draw.circle(su, col, (ix, iy), ir, r_['w'])
                pygame.gfxdraw.aacircle(su, ix, iy, ir, col); pygame.gfxdraw.aacircle(su, ix, iy, ir - r_['w'] + 1, col)
        mains = []
        if SHAPE == 'morph':
            s.morph_cluster(E, su, cx, cy, sc, tipr, bright, k, sun, night, hk, tint, mains, hum)
        elif SHAPE == 'snowflake':
            # ---- amethyst halo (one soft disc, breathing) ----
            s.disc(tint(AM_C, .16 * bright * k * sun), cx, cy, sc * .9)
            # ---- crystals: 6 main ones on the hexagon directions, two shorter ones leaning in beside each ----
            tc = [sum(CORNER_TINT[i][j] * w[i] for i in range(4)) for j in range(3)]
            litL = _mix(_mix(AM_L, tc, .18), WARM, .40 * hk); midL = _mix(_mix(AM_M, tc, .18), HOME_MID, .40 * hk)
            drk = _mix(_mix(AM_D, tc, .18), HOME_DRK, .40 * hk)
            base_r = sc * .17; ks = k * sun
            ea = (.40 + .40 * E.glow) * bright; ridge = tint(_mix(OUTL, LINE_GOLD, .35), (.25 + .35 * E.glow) * ks)
            mains = []; sides = []
            for v in range(6):
                av = CTH[HEX_V[v]]
                for off in (-1, 1, 0):
                    j = (HEX_V[v] + off) % N; aj = CTH[j]
                    if off == 0: d = aj; ln = tipr[j]; wid = sc * .15; b0 = base_r
                    else: d = aj + (av - aj) * .18; ln = tipr[j] * .74; wid = sc * .085; b0 = base_r * 1.3
                    cd, sd = math.cos(d), math.sin(d); px_, py_ = -sd, cd
                    bx, by = cx + b0 * cd, cy + b0 * sd; tp = (cx + ln * cd, cy + ln * sd)
                    sh = .62 * (ln - b0); mx_, my_ = bx + sh * cd, by + sh * sd
                    cr = (d, (bx + wid * .55 * px_, by + wid * .55 * py_), (mx_ + wid * px_, my_ + wid * py_), tp,
                          (mx_ - wid * px_, my_ - wid * py_), (bx - wid * .55 * px_, by - wid * .55 * py_), (bx, by))
                    (mains if off == 0 else sides).append(cr)
            for group, dim in ((sides, .82), (mains, 1.0)):
                ol = tint(OUTL, ea * dim * ks + .06 * sun); rg = ridge if dim == 1.0 else tint(_mix(OUTL, LINE_GOLD, .35), (.25 + .35 * E.glow) * dim * ks)
                for d, bl, sl, tp, sr, br_, mid in group:
                    left_lit = math.cos(d + 3 * math.pi / 4) > 0
                    fillpoly(su, [bl, sl, tp, mid], tint(litL if left_lit else midL, (.62 + .32 * bright) * dim * ks))
                    fillpoly(su, [mid, tp, sr, br_], tint(midL if left_lit else drk, (.62 + .26 * bright) * dim * ks))
                    pts = (bl, sl, tp, sr, br_)
                    for i in range(5): pygame.draw.aaline(su, ol, pts[i], pts[(i + 1) % 5])
                    pygame.draw.aaline(su, rg, mid, tp)
            core = hexagon(cx, cy, 8 + 1.5 * (.5 + .5 * hum))
            fillpoly(su, core, tint(_mix(litL, INK, .3), .92 * sun))
            gl6 = tint(LINE_GOLD, .65 * sun)
            for i in range(6): pygame.draw.aaline(su, gl6, core[i], core[(i + 1) % 6])
            if E.wander: pygame.gfxdraw.aacircle(su, icx, icy, 14, tint(INK, .25 * sun))
        else:
            home_pts = s.upright_cluster(E, su, cx, cy, sc, tipr, bright, k, sun, night, hk, tint, mains)

        # ---- gold constellation ----
        tips = [m[3] for m in mains]
        if SHAPE in ('snowflake', 'morph'): home_pts = tips
        gold_l = lambda a: tint(LINE_GOLD, a * sun * (1 - .3 * night))
        lit = {}; links = getattr(E, 'links', {})
        for ci in range(4):
            if ci not in links: continue
            f = smooth(clamp((t - links[ci]) / 2.5, 0, 1))
            if f <= 0: continue
            p1 = tips[CORNER_V[ci]]
            line(su, (cx, cy), (cx + (p1[0] - cx) * f, cy + (p1[1] - cy) * f), gold_l(.8 * (1 - .9 * hk)), 2)
            lit[CORNER_V[ci]] = max(lit.get(CORNER_V[ci], 0), f)
        for nm, (va, vb) in SEAM_V.items():
            if nm not in links: continue
            f = smooth(clamp((t - links[nm]) / 2.5, 0, 1))
            if f <= 0: continue
            pa, pb = tips[va], tips[vb]
            line(su, pa, (pa[0] + (pb[0] - pa[0]) * f, pa[1] + (pb[1] - pa[1]) * f), gold_l(.85 * (1 - .8 * hk)), 2)
            lit[va] = max(lit.get(va, 0), f); lit[vb] = max(lit.get(vb, 0), f * .6)
        if hk > .3:                                                       # Home: the six crystals join in a gold hexagon
            ah = smooth((hk - .3) / .7)
            for i in range(6): line(su, home_pts[i], home_pts[(i + 1) % 6], gold_l(.85 * ah), 2)
            for v in range(6): lit[v] = max(lit.get(v, 0), ah)
        if home_pts is not tips:
            for v in range(6):
                if hk > .3: p1 = home_pts[v]; s.disc(gold_l(.35 * ah), p1[0], p1[1], 6); s.disc(gold_l(.95 * ah), p1[0], p1[1], 3)
            lit = {v: f for v, f in lit.items()} if hk <= .3 else {}
        for v, f in lit.items():
            p1 = tips[v]; s.disc(gold_l(.35 * f), p1[0], p1[1], 6); s.disc(gold_l(.95 * f), p1[0], p1[1], 3)
        # discovery marks: a found seam leaves a warm dot just inside the rim (as Shapeshifter)
        for nm, (fx, fy) in (('N', (0, -1)), ('E', (1, 0)), ('S', (0, 1)), ('W', (-1, 0))):
            f = E.found_k[nm]; s.disc(tint(WARM, (.14 + .66 * f) * sun, SKY), CX + fx * (R - 9), CY + fy * (R - 9), 2 + 2 * f)
        # ---- chrome: Shapeshifter's timer ring, minutes and strip, over the indigo void ----
        return s.chrome(E, GOLD, 1.25 * sun, night, sun)
    def led(s, E):
        w = culled(E.x, E.y); tc = [sum(CORNER_TINT[i][j] * w[i] for i in range(4)) for j in range(3)]
        c = _mix(_mix(AM_M, tc, .25), WARM, .5 * E.home); c = _mix(c, AMBER, .35 * E.night)
        return tuple(int(v * .2 * E.sun() * (1 - .5 * E.night)) for v in c)
