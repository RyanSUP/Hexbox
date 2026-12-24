"""Hexbox knob UX + UI indicators.

Shared by galaxy.py, snakewine.py, ufo.py and couch.py so all four scenes behave identically.

  K1 turn   story + synchronized soundscape (unchanged)
  K1 click  next scene on release: galaxy -> snakewine -> ufo -> couch -> galaxy (RYA-14, Dec 23, 2026;
            no chime / flourish / flare; a long press switches once on release; press within the
            turn-guard after turning K1 is ignored)
  K1 hold   nothing extra (no longer switches; the release switches once)
  K2 turn   timer preset (locked while the timer is started)            (unchanged)
  K2 click  start / pause                                              (unchanged)
  K2 hold   reset + unlock                                             (unchanged)
  K3 turn   software volume, smooth (eased), capped at the safe ceiling (gain 1.0 = old maximum);
            turning up while muted unmutes
  K3 click  mute / unmute (unmute restores the previous volume)
  K3 hold   unassigned: does nothing

UI (Dec 23, 2026, Ryan-approved design drafts RYA-4 / 5 / 6 / 7):
  RYA-4  no scene-name label on scene switches (the old "scene whisper" is removed; the smooth switch is unchanged)
  RYA-5  centred 196x120 translucent dark card on knob turns (the old thin 64x2 bottom bar is removed):
           K3 turn         bold speaker, large gold %, gold level bar (mute toggle shows the card at 0 % / restored %)
           K2 turn (idle)  bold timer, large "25 min", 8 preset dots (5..60)
           K2 turn (locked, mid-run)  LOCKED + "Hold K2 to reset & change"
         fades in 0.18 s, stays while turning, fades out by ~1.3 s after the last detent
  RYA-6  persistent coral MUTED pill right of the timer digits while muted
  RYA-7  persistent gold PAUSED pill left of the timer digits while paused; elapsed gold ring + digits dim to ~50 %
         (eased ~0.35 s). Both: PAUSED left, digits centred, MUTED right, no overlap.
  Timer ring stays empty-to-full: elapsed = gold, remaining = theme background.
"""
import math, os
import pygame

K1_HOLD_S = 0.8          # legacy (RYA-14): K1 no longer has a hold action; a click switches on release
K3_HOLD_S = 0.8          # K3 held longer than this = hold = no-op; released earlier = click (mute toggle)
VOL_DEFAULT_NEW = 0.55   # software volume at launch: ~55 % of the safe ceiling, room to go up and down
VOL_STEP = 20.0          # detents from 0 to full

TIMER_PRESETS = [5, 10, 15, 20, 25, 30, 45, 60]
SCENE_NAMES = {'galaxy': 'Crystal Galaxy', 'snakewine': 'Ouroboros', 'ufo': 'UFO', 'couch': 'Giant Couch'}   # kept for tooling; no longer drawn
GOLD = (0xF1, 0xD7, 0x9A)
CREAM = (234, 219, 190)
CORAL = (255, 122, 102)
CORAL_EDGE = (255, 196, 182)
DARK_INK = (28, 12, 10)
PAUSE_INK = (20, 16, 6)
LABEL_DIM = (200, 192, 172)

OV_IN_S = 0.18           # overlay fade-in
OV_HOLD_S = 0.92         # full opacity until this long after the last detent ...
OV_OUT_S = 0.38          # ... then fades out, gone by ~1.3 s
OV_KIND_FADE_S = 0.16    # content crossfade if the knob changes while the card is showing
PILL_FADE_S = 0.22       # mute / pause pill ease in-out
PAUSE_DIM = 0.5          # paused: elapsed ring + digits kept at ~50 %

# RYA-13 (Dec 23, 2026): end-of-timer volume fade. Last END_FADE_S seconds of a running focus timer the software
# gain eases 1 -> 0 (smoothstep on the seconds left), hits 0 exactly at 0:00 and stays silent while idle afterwards
# until the user interacts (knob turn / click / hold, HAT, lid) -> smooth ease back to 1. Pause / reset mid-fade
# returns the multiplier to 1. Pure software gain on top of K3 volume x mute; never touches the hardware mixer.
END_FADE_S = 3.0
END_RESTORE_TAU = 0.45   # ~1.5 s smooth return to the user's volume

clamp = lambda v, a, b: max(a, min(b, v))
def ss(x): x = clamp(x, 0.0, 1.0); return x * x * (3 - 2 * x)
def mixc(a, b, f): return tuple(int(round(a[j] + (b[j] - a[j]) * f)) for j in range(3))

# ------------------------------------------------------------------ state
def init_state(st, ctx, mode):
    """Call once per scene start, after the scene restored ctx['vol'] / ctx['timer']."""
    ctx = ctx or {}
    st.kx_mode = mode
    st.muted = bool(ctx.get('muted', False))
    st.mg = 0.0 if st.muted else 1.0                  # eased mute gain (no clicks when muting)
    st.kx_t = 0.0
    st.whisper_t = None                               # RYA-4: no scene-name label after a switch
    # overlay card (RYA-5)
    st.ov_kind = None; st.ov_last = -99.0; st.ov_a = 0.0
    st.ov_prev = None; st.ov_mix = 1.0
    st.ov_vol = clamp(getattr(st, 'tk3', VOL_DEFAULT_NEW), 0.0, 1.0)
    st.ov_len = getattr(st, 'length', 25); st.ov_locked_running = True
    # badges
    st.mute_a = 1.0 if st.muted else 0.0
    st.pause_a = 1.0 if paused(st) else 0.0
    # RYA-13 end-of-timer fade (carried across scene switches)
    st.end_g = clamp(float(ctx.get('end_g', 1.0)), 0.0, 1.0)
    st.end_hold = bool(ctx.get('end_hold', False))

def save_ctx(st, ctx):
    if ctx is not None:
        ctx['muted'] = bool(getattr(st, 'muted', False))
        ctx['end_g'] = float(getattr(st, 'end_g', 1.0)); ctx['end_hold'] = bool(getattr(st, 'end_hold', False))

def vol_gain(st):
    """Software gain 0..1 (x the --sound-vol ceiling), including the eased mute."""
    return (clamp(getattr(st, 'k3', VOL_DEFAULT_NEW), 0.0, 1.0) * clamp(getattr(st, 'mg', 1.0), 0.0, 1.0)
            * clamp(getattr(st, 'end_g', 1.0), 0.0, 1.0))      # RYA-13: x end-of-timer fade

def end_gain(st):
    return clamp(getattr(st, 'end_g', 1.0), 0.0, 1.0)

def end_finished(st):
    """Focus timer reached 0:00: hold silence (gain 0) until the user interacts."""
    st.end_g = 0.0; st.end_hold = True

def end_release(st):
    """User interaction (or pause / reset): leave the silent hold; tick() eases the gain smoothly back to 1.
    Never touches st.muted, so an explicit K3 mute stays muted."""
    st.end_hold = False

def _show(st, kind):
    a = getattr(st, 'ov_a', 0.0)
    cur = getattr(st, 'ov_kind', None)
    if cur != kind:
        if a > 0.02 and cur is not None:
            st.ov_prev = cur; st.ov_mix = 0.0          # crossfade content, card stays put
        else:
            st.ov_prev = None; st.ov_mix = 1.0
        st.ov_kind = kind
    st.ov_last = st.t

def k3_turn(st, n):
    st.tk3 = clamp(st.tk3 + n / VOL_STEP, 0.0, 1.0)
    end_release(st)                                   # RYA-13
    if n > 0 and getattr(st, 'muted', False): st.muted = False      # turning up while muted unmutes
    st.ov_vol = st.tk3
    _show(st, 'vol')

def k3_click(st):
    st.muted = not getattr(st, 'muted', False)
    end_release(st)                                   # RYA-13
    st.ov_vol = 0.0 if st.muted else clamp(getattr(st, 'tk3', VOL_DEFAULT_NEW), 0.0, 1.0)
    _show(st, 'vol')                                  # brief card: 0 % when muting, restored % when unmuting
    return st.muted

def k2_turn(st, changed):
    """Called by each scene's timer_step on a K2 detent. changed=True if the preset moved (idle),
    False if the duration is locked (timer started) -> LOCKED hint instead of a silent no-op."""
    if changed:
        st.ov_len = getattr(st, 'length', 25)
        _show(st, 'timer')
    else:
        st.ov_locked_running = bool(getattr(st, 'running', False))
        _show(st, 'locked')

def paused(st):
    return (not st.running) and st.elapsed > 0 and st.phase in ('focus', 'break')

def _ease(cur, tgt, dt, tau):
    v = tgt + (cur - tgt) * math.exp(-dt / tau) if dt > 0 else cur
    return tgt if abs(v - tgt) < 0.003 else v

def tick(st, dt):
    """Per-frame easing of the mute gain, pause dim, badges and the overlay card."""
    st.kx_t = getattr(st, 'kx_t', 0.0) + dt
    tgt = 0.0 if getattr(st, 'muted', False) else 1.0
    st.mg = _ease(getattr(st, 'mg', tgt), tgt, dt, 0.18)
    pt = 1.0 if paused(st) else 0.0
    st.pause_a = _ease(getattr(st, 'pause_a', pt), pt, dt, 0.35)   # slow, gentle dim / restore of ring + digits
    st.mute_a = _ease(getattr(st, 'mute_a', 1.0 if tgt == 0.0 else 0.0), 1.0 - tgt, dt, PILL_FADE_S)
    # overlay card
    a = getattr(st, 'ov_a', 0.0)
    if getattr(st, 'ov_kind', None) is not None:
        u = st.t - st.ov_last
        if u < OV_HOLD_S:
            a = min(1.0, a + dt / OV_IN_S) if dt > 0 else a
        else:
            a = max(0.0, a - dt / OV_OUT_S) if dt > 0 else a
        if a <= 0.0 and u >= OV_HOLD_S:
            st.ov_kind = None; st.ov_prev = None; st.ov_mix = 1.0
    st.ov_a = a
    m = getattr(st, 'ov_mix', 1.0)
    if m < 1.0:
        m = min(1.0, m + dt / OV_KIND_FADE_S) if dt > 0 else m
        if m >= 1.0: st.ov_prev = None
    st.ov_mix = m
    end_tick(st, dt)

def end_tick(st, dt):
    """RYA-13: end-of-timer software fade multiplier (st.end_g)."""
    g = clamp(getattr(st, 'end_g', 1.0), 0.0, 1.0)
    running = bool(getattr(st, 'running', False))
    phase = getattr(st, 'phase', 'idle')
    if running and phase == 'focus':
        st.end_hold = False
        speed = max(float(getattr(st, 'speed', 1.0)), 1e-6)
        rem = max(0.0, (float(st.length) - float(st.elapsed)) * 60.0 / speed)     # seconds left
        if rem < END_FADE_S:
            st.end_g = ss(rem / END_FADE_S)            # 1 at 3 s left -> 0 at 0:00, smooth and monotonic
            return
    elif getattr(st, 'end_hold', False):
        st.end_g = 0.0                                 # finished: stay silent until the user interacts
        return
    elif not running and float(getattr(st, 'elapsed', 0.0)) > 0.0 and phase == 'focus':
        st.end_g = 1.0                                 # paused mid-fade: back to full
        return
    st.end_g = _ease(g, 1.0, dt, END_RESTORE_TAU)      # otherwise ease smoothly back to full

def pause_amt(st):
    p = getattr(st, 'pause_a', None)
    return (1.0 if paused(st) else 0.0) if p is None else p

def ring_gold(st, gold, out_col):
    """Elapsed-arc colour: full gold, eased to ~50 % toward the strip background while paused."""
    return mixc(gold, out_col, PAUSE_DIM * pause_amt(st))

# ------------------------------------------------------------------ drawing helpers
_fonts = {}
_icons = {}
_surfs = {}
SS = 4

def _font(size):
    f = _fonts.get(size)
    if f is None:
        try:
            from shapeshifter import FONT
            f = pygame.font.Font(FONT if os.path.exists(FONT) else None, size)
        except Exception:
            f = pygame.font.Font(None, size + 3)
        _fonts[size] = f
    return f

def _text(size, txt, col):
    key = ('t', size, txt, tuple(col))
    im = _surfs.get(key)
    if im is None:
        im = _font(size).render(txt, True, col)
        _surfs[key] = im
    return im

def _blit_c(su, im, cx, cy, alpha=1.0):
    if alpha <= .01: return
    if alpha < .999:
        im = im.copy(); im.set_alpha(int(round(255 * clamp(alpha, 0, 1))))
    su.blit(im, (int(round(cx - im.get_width() / 2)), int(round(cy - im.get_height() / 2))))

def _blit_a(su, im, xy, alpha=1.0):
    if alpha <= .01: return
    if alpha < .999:
        im = im.copy(); im.set_alpha(int(round(255 * clamp(alpha, 0, 1))))
    su.blit(im, (int(round(xy[0])), int(round(xy[1]))))

def _icon(name, size, col):
    """Supersampled icons (same geometry as the approved draft), cached."""
    key = (name, size, tuple(col))
    g = _icons.get(key)
    if g is not None: return g
    n = SS; s = size * n; c = tuple(col) + (255,)
    big = pygame.Surface((s, s), pygame.SRCALPHA)
    u = s / 24.0
    if name in ('speaker', 'speaker_x'):
        pygame.draw.rect(big, c, pygame.Rect(int(2 * u), int(9 * u), int(5.5 * u), int(6 * u)))
        pygame.draw.polygon(big, c, [(7 * u, 9 * u), (13 * u, 3.5 * u), (13 * u, 20.5 * u), (7 * u, 15 * u)])
        if name == 'speaker':
            for r in (4.2, 7.2):
                pygame.draw.arc(big, c, pygame.Rect(13 * u - r * u, 12 * u - r * u, 2 * r * u, 2 * r * u),
                                math.radians(-50), math.radians(50), max(1, int(1.8 * u)))
        else:
            w = max(1, int(2.2 * u))
            pygame.draw.line(big, c, (16 * u, 8.5 * u), (21.5 * u, 15.5 * u), w)
            pygame.draw.line(big, c, (21.5 * u, 8.5 * u), (16 * u, 15.5 * u), w)
    elif name == 'speaker_0':                      # muted: speaker with no waves
        pygame.draw.rect(big, c, pygame.Rect(int(2 * u), int(9 * u), int(5.5 * u), int(6 * u)))
        pygame.draw.polygon(big, c, [(7 * u, 9 * u), (13 * u, 3.5 * u), (13 * u, 20.5 * u), (7 * u, 15 * u)])
    elif name == 'timer':
        pygame.draw.circle(big, c, (12 * u, 13.5 * u), 9 * u, max(1, int(2.0 * u)))
        pygame.draw.line(big, c, (12 * u, 1.5 * u), (12 * u, 4 * u), max(1, int(2.2 * u)))
        pygame.draw.line(big, c, (9.5 * u, 1.5 * u), (14.5 * u, 1.5 * u), max(1, int(2.2 * u)))
        pygame.draw.line(big, c, (12 * u, 13.5 * u), (12 * u, 8 * u), max(1, int(2.0 * u)))
        pygame.draw.line(big, c, (12 * u, 13.5 * u), (16 * u, 15.5 * u), max(1, int(2.0 * u)))
        pygame.draw.arc(big, GOLD + (255,), pygame.Rect(3 * u, 4.5 * u, 18 * u, 18 * u),
                        math.radians(-30), math.radians(90), max(1, int(2.6 * u)))
    elif name == 'lock':
        pygame.draw.rect(big, c, pygame.Rect(int(4.5 * u), int(10.5 * u), int(15 * u), int(11 * u)), border_radius=int(2.5 * u))
        pygame.draw.arc(big, c, pygame.Rect(7.5 * u, 3 * u, 9 * u, 10 * u), 0, math.pi, max(1, int(2.2 * u)))
        pygame.draw.line(big, c, (7.5 * u, 8 * u), (7.5 * u, 11 * u), max(1, int(2.2 * u)))
        pygame.draw.line(big, c, (16.5 * u, 8 * u), (16.5 * u, 11 * u), max(1, int(2.2 * u)))
    g = pygame.transform.smoothscale(big, (size, size))
    _icons[key] = g
    return g

def _pause_bars(h, col):
    key = ('pb', h, tuple(col))
    g = _icons.get(key)
    if g is None:
        n = SS; bw = max(2, int(round(h * 0.28))); gap = max(2, int(round(h * 0.24))); wpx = bw * 2 + gap
        big = pygame.Surface((wpx * n, h * n), pygame.SRCALPHA); c = tuple(col) + (255,)
        pygame.draw.rect(big, c, pygame.Rect(0, 0, bw * n, h * n), border_radius=int(bw * n * 0.4))
        pygame.draw.rect(big, c, pygame.Rect((bw + gap) * n, 0, bw * n, h * n), border_radius=int(bw * n * 0.4))
        g = pygame.transform.smoothscale(big, (wpx, h))
        _icons[key] = g
    return g

def _rrect_a(size, radius, fill, outline=None, ow=1.5):
    """Supersampled rounded rect with alpha fill/outline."""
    n = SS; w, h = int(size[0]), int(size[1])
    big = pygame.Surface((w * n, h * n), pygame.SRCALPHA)
    pygame.draw.rect(big, fill, pygame.Rect(0, 0, w * n, h * n), border_radius=int(radius * n))
    if outline is not None:
        pygame.draw.rect(big, outline, pygame.Rect(0, 0, w * n, h * n), width=max(1, int(ow * n)), border_radius=int(radius * n))
    return pygame.transform.smoothscale(big, (w, h))

def _rrect(su, col, rect, r):
    pygame.draw.rect(su, col, pygame.Rect(*[int(round(v)) for v in rect]), border_radius=int(r))

# ------------------------------------------------------------------ overlay circle (RYA-5, Dec 23: Ryan asked for circles instead of rectangles)
CIR_CX, CIR_CY = 120, 122       # stage centre
CIR_D = 160                    # 160 px diameter: sits inside the stage circle (R 100) with ~20 px breathing room
CIR_PAD = 10                   # shadow margin around the circle
CARD = (CIR_CX - CIR_D // 2, CIR_CY - CIR_D // 2, CIR_D, CIR_D)   # kept for tooling

def _circle_base():
    g = _surfs.get('circle')
    if g is None:
        n = SS; D = CIR_D; pad = CIR_PAD; size = D + 2 * pad
        big = pygame.Surface((size * n, size * n), pygame.SRCALPHA)
        c = size * n / 2
        # soft shadow: stacked translucent circles, slightly dropped
        for grow, al in ((8, 26), (5, 34), (2, 44)):
            pygame.draw.circle(big, (0, 0, 0, al), (c, c + 3 * n), (D / 2 + grow) * n)
        pygame.draw.circle(big, (6, 7, 12, int(255 * 0.86)), (c, c), D / 2 * n)
        pygame.draw.circle(big, GOLD + (120,), (c, c), D / 2 * n, int(1.5 * n))
        g = pygame.transform.smoothscale(big, (size, size))
        _surfs['circle'] = g
    return g

def _vol_arc(pct):
    """Volume level as a gold arc hugging the inside of the circle rim: starts at the top, runs clockwise.
    Supersampled; rounded caps. Cached per percent."""
    key = ('varc', pct)
    g = _surfs.get(key)
    if g is None:
        import numpy as np
        n = SS; D = CIR_D; pad = CIR_PAD; size = D + 2 * pad
        big = pygame.Surface((size * n, size * n), pygame.SRCALPHA)
        c = size * n / 2.0
        rr = (D / 2 - 7) * n; wdt = 5 * n
        # faint full track
        pygame.draw.circle(big, CREAM + (50,), (c, c), int(round(rr + wdt / 2)), int(round(wdt)))
        if pct > 0:
            frac = pct / 100.0
            steps = max(2, int(180 * frac) + 2)
            th = np.linspace(-math.pi / 2, -math.pi / 2 + 2 * math.pi * frac, steps)
            outer = [(c + (rr + wdt / 2) * math.cos(t), c + (rr + wdt / 2) * math.sin(t)) for t in th]
            inner = [(c + (rr - wdt / 2) * math.cos(t), c + (rr - wdt / 2) * math.sin(t)) for t in th[::-1]]
            pygame.draw.polygon(big, GOLD + (255,), outer + inner)
            for t in (th[0], th[-1]):
                pygame.draw.circle(big, GOLD + (255,), (c + rr * math.cos(t), c + rr * math.sin(t)), wdt / 2)
        g = pygame.transform.smoothscale(big, (size, size))
        _surfs[key] = g
    return g

def _dot(kind):
    """Preset dot, supersampled: selected = big gold, passed = small soft gold, upcoming = small cream ring."""
    g = _surfs.get(('dot', kind))
    if g is None:
        n = SS; r = 6 if kind == 'sel' else 3.5; size = int(2 * r + 2)
        big = pygame.Surface((size * n, size * n), pygame.SRCALPHA); c = size * n / 2
        if kind == 'sel': pygame.draw.circle(big, GOLD + (255,), (c, c), r * n)
        elif kind == 'past': pygame.draw.circle(big, GOLD + (170,), (c, c), r * n)
        else: pygame.draw.circle(big, CREAM + (120,), (c, c), r * n, max(1, int(1.0 * n)))
        g = pygame.transform.smoothscale(big, (size, size))
        _surfs[('dot', kind)] = g
    return g

def _content(kind, st):
    """Render one overlay's content (circle + icons + text) at full opacity; cached by its shown values."""
    if kind == 'vol':
        pct = int(round(clamp(getattr(st, 'ov_vol', VOL_DEFAULT_NEW), 0.0, 1.0) * 100))
        key = ('c', 'vol', pct)
    elif kind == 'timer':
        mins = int(getattr(st, 'ov_len', 25))
        key = ('c', 'timer', mins)
    else:
        run = bool(getattr(st, 'ov_locked_running', True))
        key = ('c', 'locked', run)
    g = _surfs.get(key)
    if g is not None: return g
    pad = CIR_PAD
    ccx, ccy = pad + CIR_D / 2, pad + CIR_D / 2          # circle centre inside the cached surface
    g = _circle_base().copy()
    def T(size, txt, col, dx=0, dy=0, left=None):
        im = _text(size, txt, col)
        x = (ccx + left) if left is not None else (ccx + dx - im.get_width() / 2)
        g.blit(im, (int(round(x)), int(round(ccy + dy - im.get_height() / 2))))
        return im.get_width()
    def icon(name, size, dx, dy):
        ic = _icon(name, size, CREAM)
        g.blit(ic, (int(round(ccx + dx - size / 2)), int(round(ccy + dy - size / 2))))
    if kind == 'vol':
        pct = key[2]
        g.blit(_vol_arc(pct), (0, 0))
        icon('speaker' if pct > 0 else 'speaker_0', 30, 0, -44)
        T(46, f"{pct}%", GOLD, dy=-2)
        T(12, "VOLUME", LABEL_DIM, dy=38)
    elif kind == 'timer':
        mins = key[2]
        icon('timer', 30, 0, -46)
        num = _text(46, f"{mins}", GOLD); mn = _text(20, "min", CREAM)
        total = num.get_width() + 6 + mn.get_width(); lx = -total / 2
        T(46, f"{mins}", GOLD, dy=-4, left=lx)
        g.blit(mn, (int(round(ccx + lx + num.get_width() + 6)), int(round(ccy - 4 + 8 - mn.get_height() / 2))))
        npr = len(TIMER_PRESETS); R_DOTS = 58
        a0, a1 = math.radians(52), math.radians(128)       # shallow arc along the lower curve
        for i, p in enumerate(TIMER_PRESETS):
            a = a1 - (a1 - a0) * i / (npr - 1)              # left (5 min) -> right (60 min)
            dot = _dot('sel' if p == mins else ('past' if p < mins else 'next'))
            dx, dy = R_DOTS * math.cos(a), R_DOTS * math.sin(a)
            g.blit(dot, (int(round(ccx + dx - dot.get_width() / 2)), int(round(ccy + dy - dot.get_height() / 2))))
    else:
        run = key[2]
        icon('lock', 30, 0, -44)
        T(32, "LOCKED", GOLD, dy=-6)
        T(14, "Timer is running" if run else "Timer is paused", CREAM, dy=24)
        T(13, "Hold K2 to", LABEL_DIM, dy=42)
        T(13, "reset & change", LABEL_DIM, dy=57)
    if len(_surfs) > 400:                      # bound the cache (percent/preset variants are few anyway)
        for k in [k for k in _surfs if isinstance(k, tuple) and k and k[0] == 'c'][:100]: _surfs.pop(k, None)
    _surfs[key] = g
    return g

def _draw_overlay(su, st):
    a = getattr(st, 'ov_a', 0.0)
    kind = getattr(st, 'ov_kind', None)
    if kind is None or a <= .01: return
    a = ss(a)
    pos = (CIR_CX - CIR_D / 2 - CIR_PAD, CIR_CY - CIR_D / 2 - CIR_PAD)
    prev = getattr(st, 'ov_prev', None); m = getattr(st, 'ov_mix', 1.0)
    if prev is not None and m < 1.0:
        _blit_a(su, _content(prev, st), pos, a * (1.0 - ss(m)))
        _blit_a(su, _content(kind, st), pos, a * ss(m))
    else:
        _blit_a(su, _content(kind, st), pos, a)

# ------------------------------------------------------------------ badges (RYA-6 / RYA-7)
PILL_CY = 263
LEFT_CX, RIGHT_CX = 52, 188

def _pill(label, which):
    key = ('pill', which)
    g = _surfs.get(key)
    if g is not None: return g
    h, padx, gap, fsize = 26, 8, 5, 13
    if which == 'mute':
        icon = _icon('speaker_x', 17, DARK_INK); fill = CORAL + (242,); fg = DARK_INK; border = CORAL_EDGE + (255,)
    else:
        icon = _pause_bars(12, PAUSE_INK); fill = GOLD + (245,); fg = PAUSE_INK; border = (255, 240, 200, 255)
    tx = _text(fsize, label, fg)
    w = int(round(padx * 2 + icon.get_width() + gap + tx.get_width()))
    g = _rrect_a((w, h), h / 2, fill, outline=border, ow=1.5)
    g.blit(icon, (padx, int(round(h / 2 - icon.get_height() / 2))))
    g.blit(tx, (padx + icon.get_width() + gap, int(round(h / 2 - tx.get_height() / 2))))
    _surfs[key] = g
    return g

def draw_ui(su, st, out_col, label_amt=0.0):
    """Overlay the card + badges on the finished 240x280 frame. out_col = the strip background colour."""
    # --- badges in the bottom strip (RYA-6 mute right, RYA-7 paused left)
    pa = clamp(getattr(st, 'pause_a', 1.0 if paused(st) else 0.0), 0.0, 1.0)
    mua = clamp(getattr(st, 'mute_a', 1.0 if getattr(st, 'muted', False) else 0.0), 0.0, 1.0)
    if pa > .01:
        g = _pill("PAUSED", 'pause'); _blit_a(su, g, (LEFT_CX - g.get_width() / 2, PILL_CY - g.get_height() / 2), ss(pa))
    if mua > .01:
        g = _pill("MUTED", 'mute'); _blit_a(su, g, (RIGHT_CX - g.get_width() / 2, PILL_CY - g.get_height() / 2), ss(mua))
    # --- RYA-4: no scene-name label on scene switches
    # --- RYA-5: centred overlay circle (volume / timer / locked)
    _draw_overlay(su, st)
    return su

def soften_paused(col, out_col, st, amt=1.0 - PAUSE_DIM):
    """Digit colour: eased to ~50 % toward the strip background while paused."""
    return mixc(col, out_col, (1 - amt) * pause_amt(st))
