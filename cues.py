"""Hexbox story-dial flare + timer finish glow (Dec 22, 2026), shared by galaxy, snakewine, ufo and couch.

  K1 short-click   soft luminous bloom + ring in the world's current palette colour, swelling in over
                   ~0.18 s and easing out smoothly while the ring expands (ease-out), ~1.1 s total.
  timer finish     calm warm golden glow over the stage that rises over ~0.9 s, breathes once very
                   slowly, and fades away over ~4.5 s.

Motion-safe: every brightness curve is a smoothstep / raised cosine, never a jump, flash or strobe.
Cheap: soft glow sprites are built once per colour (small, upscaled smoothly) and cached; each frame
costs at most two scaled additive blits, and nothing at all while no cue is active.
"""
import math
import pygame

FLARE_S = 1.1
FINISH_S = 4.5
STAGE_BOTTOM = 244          # stage area only; the bottom strip (timer digits, indicators) stays clear
GOLD = (241, 215, 154)

_SPR = {}


def _ss(u):
    u = 0.0 if u < 0.0 else 1.0 if u > 1.0 else u
    return u * u * (3.0 - 2.0 * u)


def _sprite(kind, col):
    key = (kind, tuple(col))
    sp = _SPR.get(key)
    if sp is not None: return sp
    n = 48; c = (n - 1) / 2.0
    small = pygame.Surface((n, n), pygame.SRCALPHA)
    r, g, b = (int(col[0]), int(col[1]), int(col[2]))
    for y in range(n):
        for x in range(n):
            d = math.hypot(x - c, y - c) / c
            if d >= 1.0: a = 0.0
            elif kind == 'bloom': a = (1.0 - d) ** 2.2
            else:                                   # soft ring: gaussian band near the edge
                a = math.exp(-((d - 0.82) / 0.11) ** 2) * _ss((1.0 - d) / 0.12)
            small.set_at((x, y), (r, g, b, int(round(255 * a))))
    sp = pygame.transform.smoothscale(small, (232, 232))
    if len(_SPR) > 24: _SPR.clear()
    _SPR[key] = sp
    return sp


def _blit(su, sp, cx, cy, size, alpha):
    if alpha <= 0.004 or size < 4: return
    size = int(size)
    img = pygame.transform.smoothscale(sp, (size, size))
    # BLEND_RGB_ADD ignores per-pixel alpha, so bake the sprite's alpha into its RGB (premultiply),
    # then scale by the cue brightness. Result: a soft round glow, never a square.
    rgb = img.convert(24)
    a = pygame.surfarray.pixels_alpha(img)
    pygame.surfarray.pixels3d(rgb)[:] = (pygame.surfarray.pixels3d(rgb).astype('uint16') * a[..., None] // 255).astype('uint8')
    del a
    v = int(round(255 * min(1.0, alpha)))
    rgb.fill((v, v, v), special_flags=pygame.BLEND_RGB_MULT)
    su.blit(rgb, (int(round(cx - size / 2.0)), int(round(cy - size / 2.0))), special_flags=pygame.BLEND_RGB_ADD)


def _mix(a, b, f):
    return tuple(int(round(a[i] + (b[i] - a[i]) * f)) for i in range(3))


def palette_colour(P):
    """Bright accent of the world's current palette."""
    for k in ('star', 'hi', 'paper', 'edge', 'c2'):
        c = P.get(k) if isinstance(P, dict) else None
        if isinstance(c, tuple) and len(c) == 3: return c
    return (236, 226, 206)


def trigger_flare(st):
    st.cue_flare_t = st.t


def trigger_finish(st):
    st.cue_finish_t = st.t


def draw(su, st, P, cx=120, cy=122):
    """Draw active cues onto the finished frame (before the lid/fade dimming)."""
    ft = getattr(st, 'cue_finish_t', None)
    if ft is not None:
        u = (st.t - ft) / FINISH_S
        if u >= 1.0: st.cue_finish_t = None
        elif u >= 0.0:
            rise = _ss(u / 0.20)                                  # ~0.9 s smooth rise
            fall = 1.0 - _ss((u - 0.42) / 0.58)                    # long gentle fade
            breath = 1.0 - 0.18 * (0.5 - 0.5 * math.cos(2.0 * math.pi * u * 1.5))   # one slow, shallow breath
            a = 0.34 * rise * fall * breath
            col = _mix(GOLD, palette_colour(P), 0.18)
            clip = su.get_clip(); su.set_clip(pygame.Rect(0, 0, su.get_width(), STAGE_BOTTOM))
            _blit(su, _sprite('bloom', col), cx, cy, 250 + 30 * _ss(u), a)
            _blit(su, _sprite('ring', col), cx, cy, 236, a * 0.9)
            su.set_clip(clip)
    kt = getattr(st, 'cue_flare_t', None)
    if kt is not None:
        u = (st.t - kt) / FLARE_S
        if u >= 1.0: st.cue_flare_t = None
        elif u >= 0.0:
            a = _ss(u / 0.24) * (1.0 - _ss((u - 0.24) / 0.76)) ** 1.3
            e = 1.0 - (1.0 - u) ** 3                               # ease-out expansion
            col = palette_colour(P)
            clip = su.get_clip(); su.set_clip(pygame.Rect(0, 0, su.get_width(), STAGE_BOTTOM))
            _blit(su, _sprite('bloom', _mix(col, (255, 255, 255), 0.25)), cx, cy, 90 + 150 * e, 0.34 * a)
            _blit(su, _sprite('ring', col), cx, cy, 60 + 180 * e, 0.55 * a)
            su.set_clip(clip)
