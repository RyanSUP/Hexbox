"""Heart mode for the Hexbox (--mode heart). Morph mode in app.py is untouched.

A heart sits in the middle of the round stage, softly breathing at rest. Each press of the
Whisplay HAT button makes it beat (a slow "lub-dub") and sends out soft heart-shaped ripples
that grow and fade over about 4.5 s. Presses stack. Each press moves on to the next corner
palette: jungle greens, lo-fi mauve, dune-dusk oranges, night-sea blues.

    python3 app.py --mode heart [--no-led] [--sound] [--sound-vol 0.3] [--dim 1.0]
                   [--press-at 2,4,6]   (simulated presses, for testing)

No noise, grain or fast flashes: every change is a smooth ramp.

Hold-to-play soundscape (added Dec 15):
  * short tap (released within HOLD_S = 0.4 s): the heartbeat, ripples and palette cycle, as before
    (the tap now fires when the button is released, at most 0.4 s later than before)
  * press and hold (0.4 s or longer): a random point in the Morph soundscape is picked (four corner
    loops mixed by the blend position), fades in over ~0.8 s and keeps playing while held; on release
    it fades out over ~1.3 s. Each new hold picks a new random point.
  * while it plays, the heart swells, glows and sends soft slow ripples with the loudness of the
    playing mix, and its colour drifts toward the palette of the chosen point.
"""
import math, os, sys, time, threading, queue
import numpy as np
import pygame
import pygame.gfxdraw

W, H = 240, 280
CX, CY, SR, RING = 120, 140, 100, 112
def hexc(h): n = int(h[1:], 16); return ((n >> 16) & 255, (n >> 8) & 255, n & 255)
BG, LINE, INK, GOLD = hexc('#120D09'), hexc('#4A3E31'), hexc('#EADBBE'), hexc('#E3B04B')
PALETTES = [  # name, heart colour, ripple colours
    ('JUNGLE', hexc('#7DBA6A'), [hexc('#7DBA6A'), hexc('#A9D39A'), hexc('#5E9E52')]),
    ('LO-FI',  hexc('#D08BB8'), [hexc('#D08BB8'), hexc('#E3B9D0'), hexc('#9D7BB5')]),
    ('DUSK',   hexc('#E39A55'), [hexc('#E39A55'), hexc('#E8B98A'), hexc('#9A6FB0')]),
    ('SEA',    hexc('#5FA8B8'), [hexc('#5FA8B8'), hexc('#93C6D2'), hexc('#4C7FA8')]),
]
BREATH_S = 5.0          # one slow breath every 5 s
RIPPLE_S = 4.5          # a ripple lives this long
BEAT_S = 1.1            # the lub-dub takes this long
NPTS = 96
LOG = os.path.expanduser('~/hexbox/heart-presses.log')

clamp = lambda v, a, b: max(a, min(b, v))
def mix(a, b, f): return tuple(a[j] + (b[j] - a[j]) * f for j in range(3))
def over(c, alpha, base=BG):
    alpha = clamp(alpha, 0, 1); return tuple(int(clamp(base[j] + (c[j] - base[j]) * alpha, 0, 255)) for j in range(3))
def smooth(x): x = clamp(x, 0, 1); return x * x * (3 - 2 * x)

# classic heart curve, normalised so it spans about -1..1 and is centred on its bounding box
_raw = []
for i in range(NPTS):
    th = 2 * math.pi * i / NPTS
    _raw.append((16 * math.sin(th) ** 3, 13 * math.cos(th) - 5 * math.cos(2 * th) - 2 * math.cos(3 * th) - math.cos(4 * th)))
_xs = [p[0] for p in _raw]; _ys = [p[1] for p in _raw]
_cx, _cy, _s = (max(_xs) + min(_xs)) / 2, (max(_ys) + min(_ys)) / 2, max(max(_xs) - min(_xs), max(_ys) - min(_ys)) / 2
HEART = [((x - _cx) / _s, -(y - _cy) / _s) for x, y in _raw]

def heart_pts(cx, cy, size): return [(cx + hx * size, cy + hy * size) for hx, hy in HEART]

def fill_poly(surf, col, pts):
    pygame.gfxdraw.filled_polygon(surf, pts, col); pygame.gfxdraw.aapolygon(surf, pts, col)

def thick_loop(surf, col, pts, w):
    n = len(pts); cx = sum(p[0] for p in pts) / n; cy = sum(p[1] for p in pts) / n
    outer, inner = [], []
    for x, y in pts:
        dx, dy = x - cx, y - cy; L = math.hypot(dx, dy) or 1; nx, ny = dx / L * w / 2, dy / L * w / 2
        outer.append((x + nx, y + ny)); inner.append((x - nx, y - ny))
    for i in range(n):
        j = (i + 1) % n
        quad = [outer[i], outer[j], inner[j], inner[i]]
        pygame.gfxdraw.filled_polygon(surf, quad, col)
    pygame.gfxdraw.aapolygon(surf, outer, col); pygame.gfxdraw.aapolygon(surf, inner, col)

def make_lubdub(rate=44100, vol=.3):
    """Two soft low thumps, about 0.9 s in all; peak amplitude capped by vol."""
    dur = .95; t = np.arange(int(rate * dur)) / rate; y = np.zeros_like(t)
    for start, f, amp, tau in ((0.0, 196, 1.0, .09), (.26, 165, .75, .11)):
        u = t - start; env = np.where(u >= 0, (1 - np.exp(-u / .012)) * np.exp(-np.maximum(u, 0) / tau), 0)
        y += amp * env * (np.sin(2 * np.pi * f * np.maximum(u, 0)) + .35 * np.sin(4 * np.pi * f * np.maximum(u, 0)))
    fade = np.clip((dur - t) / .08, 0, 1); y *= fade
    y = y / (np.abs(y).max() + 1e-9) * clamp(vol, 0, .3) * 30000
    return pygame.mixer.Sound(buffer=np.repeat(y.astype('<i2'), 2).tobytes())


HOLD_S = 0.4            # pressed this long = a hold, shorter = a tap
FADE_IN_S = 0.8
FADE_OUT_S = 1.3
LOOP_S = 12.0
RATE = 44100
TRIM = [1, 1, 0.6, 1]   # same corner trims as Morph
CORNERS = [(0, 1), (1, 1), (1, 0), (0, 0)]   # jungle TL, lo-fi TR, dusk BR, sea BL
SIGMA2 = 2 * 0.36 * 0.36
PULSE_HZ = 0.8          # gentle swell of the soundscape, ~1.25 s per swell
PULSE_DEPTH = 0.35
LEVEL = 2.2             # soundscape level relative to Morph channel volume at the same --sound-vol (peak stays below the lub-dub)

def weights_at(x, y):
    """Same corner blend as Morph (app.weights_at)."""
    g = [math.exp(-((x - cx) ** 2 + (y - cy) ** 2) / SIGMA2) for cx, cy in CORNERS]; s = sum(g)
    return [v / s for v in g]

def bilinear(x, y):
    return [(1 - x) * y, x * y, x * (1 - y), (1 - x) * (1 - y)]

_LOOPS = {}
def corner_loops(rate=RATE, loop_s=LOOP_S, glow=.6, small=True):
    """Cached: built once per process, so coming back to heart mode by a mode switch is instant."""
    key = (rate, loop_s, glow, small)
    if key not in _LOOPS: _LOOPS[key] = _corner_loops(rate, loop_s, glow, small)
    return _LOOPS[key]
def make_chime(rate=RATE, vol=.25, midi=79):
    """The one soft chime of a mode change (same recipe as Shapeshifter's 'chime', at this mode's mixer rate)."""
    f0 = 440 * 2 ** ((midi - 69) / 12); n = int(rate * 3.5); t = np.arange(n) / rate; y = np.zeros(n)
    for ratio, amp, tau in ((1, 1, 2.2), (2, .35, 1.2), (3, .15, .7), (4.2, .06, .4)): y += amp * np.exp(-t / tau) * np.sin(2 * np.pi * f0 * ratio * t)
    y *= (1 - np.exp(-t / .003)) * np.clip((n - np.arange(n)) / (rate * .03), 0, 1)
    y = np.clip(y / np.abs(y).max() * 22000 * clamp(vol, 0, .3) * .6, -32767, 32767).astype(np.int16)
    return pygame.mixer.Sound(buffer=np.repeat(y, 2).tobytes())
def _corner_loops(rate=RATE, loop_s=LOOP_S, glow=.6, small=True):
    """The four seamless Morph corner loops (same recipe as app.make_audio), as int16 arrays at `rate`."""
    N = int(rate * loop_s); t = np.arange(N) / rate; rs = np.random.default_rng(3)
    snap = lambda f: max(1, round(f * loop_s)) / loop_s
    fr = np.fft.rfftfreq(N, 1 / rate)
    notes = [[55, 62, 71], [50, 57, 62, 66], [45, 52, 60], [48, 55, 64, 67]]
    def tone(midi, kind):
        f = 440 * 2 ** ((midi - 69) / 12)
        if small and f < 150: f *= 2
        ph = 2 * np.pi * snap(f) * t
        return np.sin(ph) if kind == 'sine' else 2 / np.pi * np.arcsin(np.sin(ph))
    swell = lambda hz, lvl: lvl * (1 + .6 * np.sin(2 * np.pi * snap(hz) * t))
    def noise(shape):
        spec = np.fft.rfft(rs.standard_normal(N)) * shape(fr); x = np.fft.irfft(spec, N); return x / (np.abs(x).max() + 1e-9)
    lowp = lambda fc: 1 / np.sqrt(1 + (fr / fc) ** 4)
    band = lambda fc, q: 1 / (1 + ((fr - fc) / (fc / q)) ** 2)
    out = [sum(tone(m, 'sine') * swell(.05 + i * .02, .05 - i * .01) for i, m in enumerate(notes[0])) + noise(lambda f: band(5200, .6)) * .07 * (1 + .4 * np.sin(2 * np.pi * snap(.23) * t)),
           sum(tone(m, 'tri') * swell(.06 + i * .013, .04) for i, m in enumerate(notes[1])) + noise(lambda f: (f > 3500) * 1.0) * .018,
           sum(tone(m, 'tri') * swell(.04 + i * .011, .05) for i, m in enumerate(notes[2])) + noise(lambda f: band(800 if small else 500, 1.2)) * .25 * (1 + .45 * np.sin(2 * np.pi * snap(.07) * t)),
           sum(tone(m, 'tri') * swell(.05 + i * .01, .048) for i, m in enumerate(notes[3])) + noise(lambda f: lowp(1000 if small else 500)) * .2 * (1 + .6 * np.sin(2 * np.pi * snap(.11) * t))]
    lpf = 600 * 2 ** (glow * 3.6); hpf = 150 if small else 25
    master = lowp(lpf) * (1 - 1 / np.sqrt(1 + (fr / hpf) ** 4))
    ys = [np.fft.irfft(np.fft.rfft(x) * master, N) for x in out]
    peak = max(np.abs(y).max() for y in ys)
    return [np.clip(np.round(y / peak * 12000), -32767, 32767).astype(np.int16) for y in ys]

class Soundscape:
    """Four corner loops playing silently in sync; a hold sets their volumes from a random blend point,
    fades them in, adds a gentle swell, and reports the loudness of what is actually playing."""
    def __init__(self, vol, log):
        self.vol = clamp(vol, 0, .3); self.log = log
        self.loops = corner_loops()
        self.N = len(self.loops[0])
        pygame.mixer.set_num_channels(8)
        self.chans = []
        for lp in self.loops:
            snd = pygame.mixer.Sound(buffer=np.repeat(lp, 2).tobytes())
            ch = pygame.mixer.find_channel(True); ch.play(snd, loops=-1); ch.set_volume(0); self.chans.append(ch)
        self.t_start = time.perf_counter()
        self.gains = [0.0] * 4; self.point = None; self.w = [0.25] * 4
        self.level = 0.0; self.env = 0.0; self.active = False
        self.lo, self.hi = 0.0, 1.0
        win = int(RATE * .12); k = self.N // win
        self.ms = [(lp[:k * win].astype(np.float32) ** 2).reshape(k, win).mean(1) for lp in self.loops]
        self.win = win; self.k = k
        self.last_set = None

    def pos(self, now):
        return int((now - self.t_start) * RATE) % self.N

    def mix_rms_curve(self, gains):
        m = sum((g * g) * ms for g, ms in zip(gains, self.ms))
        return np.sqrt(m)

    def start(self, now, rng):
        x, y = float(rng.uniform(0, 1)), float(rng.uniform(0, 1))
        self.point = (x, y); self.w = weights_at(x, y)
        self.gains = [math.sqrt(wi) * tr * self.vol * LEVEL for wi, tr in zip(self.w, TRIM)]
        curve = self.mix_rms_curve(self.gains)
        self.lo, self.hi = float(np.percentile(curve, 10)), float(np.percentile(curve, 90))
        self.active = True
        b = bilinear(x, y)
        self.log('hold: soundscape point x=%.2f y=%.2f  weights jungle/lofi/dusk/sea = %s  (bilinear %s)' % (x, y, '/'.join(str(round(v * 100)) for v in self.w), '/'.join(str(round(v * 100)) for v in b)))

    def update(self, now, dt, held):
        """Move the fade level, apply volumes, return (level 0..1, loudness 0..1)."""
        if held: self.level = min(1.0, self.level + dt / FADE_IN_S)
        else: self.level = max(0.0, self.level - dt / FADE_OUT_S)
        if self.level <= 0 and not held:
            self.active = False
        fade = smooth(self.level)
        swell = 1 - PULSE_DEPTH * (.5 + .5 * math.cos(2 * math.pi * PULSE_HZ * (now - self.t_start)))
        vols = [g * fade * swell for g in self.gains] if self.active else [0.0] * 4
        key = tuple(round(v, 3) for v in vols)
        if key != self.last_set:
            for ch, v in zip(self.chans, vols): ch.set_volume(v)
            self.last_set = key
        if self.active:
            p = self.pos(now); i0 = p // self.win
            idx = [(i0 + j) % self.k for j in (-1, 0, 1)]
            m = sum((v * v) * float(np.mean([self.ms[c][j] for j in idx])) for c, v in enumerate(vols))
            rms = math.sqrt(m)
            ref = max(fade * (1 - PULSE_DEPTH / 2), 1e-6)
            raw = (rms / ref - self.lo) / max(self.hi - self.lo, 1e-6)
            raw = clamp(raw, 0, 1.3) * fade
            tau = .18 if raw > self.env else .35
            self.env += (raw - self.env) * (1 - math.exp(-dt / tau))
        else:
            self.env += (0 - self.env) * (1 - math.exp(-dt / .35))
        return fade, self.env

    def colour(self):
        return tuple(sum(PALETTES[i][1][j] * self.w[i] for i in range(4)) for j in range(3))
    def ripple_colour(self):
        return tuple(sum(PALETTES[i][2][1][j] * self.w[i] for i in range(4)) for j in range(3))

class LedGlow:
    """Soft glow on the HAT's RGB LED, changed only a little each frame (no flashes)."""
    def __init__(self, board):
        self.board = board; self.cur = (0, 0, 0)
    def set(self, rgb):
        rgb = tuple(int(clamp(v, 0, 60)) for v in rgb)
        if rgb != self.cur:
            try: self.board.set_rgb(*rgb); self.cur = rgb
            except Exception: pass
    def off(self): self.set((0, 0, 0))

def run(a, board, spi, ctx=None):
    """With ctx (the mode manager in app.py): K1+K2 held 1 s fades out and returns 'crystal' (the next mode)."""
    pygame.init()
    surf = pygame.Surface((W, H), 0, 32)
    out16 = pygame.Surface((W, H), 0, 16, (0xF800, 0x07E0, 0x001F, 0))
    mask = pygame.Surface((W, H), 0, 32); mask.fill(BG)
    pygame.draw.circle(mask, (255, 0, 255), (CX, CY), SR + 4); mask.set_colorkey((255, 0, 255))
    mono = '/usr/share/fonts/truetype/freefont/FreeMono.ttf'
    font = pygame.font.Font(mono if os.path.exists(mono) else None, 14)
    small = pygame.font.Font(None, 12)

    presses = queue.Queue()
    events = queue.Queue()          # ('down'|'up', time) from the button thread
    last_press = [0.0]; count = [0]
    def log(msg):
        line = f'{time.strftime("%Y-%m-%d %H:%M:%S")} {msg}'
        print(line, flush=True)
        try:
            with open(LOG, 'a') as f: f.write(line + '\n')
        except OSError: pass
    def on_press():
        now = time.perf_counter()
        if now - last_press[0] < 0.25: return      # debounce: ignore chatter within 250 ms
        last_press[0] = now; presses.put(now); events.put(('down', now))
    def on_release():
        events.put(('up', time.perf_counter()))
    if board:
        try: board.on_button_press(on_press); board.on_button_release(on_release)
        except Exception as e: log(f'button callback failed: {e}')
    led = LedGlow(board) if (board and not a.no_led) else None
    snd = None
    if a.sound:
        try: pygame.mixer.init(44100, -16, 2, 2048); snd = make_lubdub(vol=a.sound_vol)
        except Exception as e: log(f'sound off ({e})')
    sim = [float(x) for x in a.press_at.split(',')] if a.press_at else []
    # simulated holds for testing: env HEXBOX_SIM_HOLDS="start:dur,start:dur" (seconds from launch)
    sim_holds = []
    for part in filter(None, os.environ.get('HEXBOX_SIM_HOLDS', '').split(',')):
        st, du = part.split(':'); sim_holds += [(float(st), 'down'), (float(st) + float(du), 'up')]
    sim_holds.sort()
    scene = None; rng = np.random.default_rng()
    if snd:
        try: scene = Soundscape(a.sound_vol, log)
        except Exception as e: log(f'soundscape off ({e})')
    down_at = None; holding = False
    taps = queue.Queue()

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
    x0, y0, x1, y1 = 6, 26, 234, 254

    pal = 0; beats = []; ripples = []; glow = 0.0
    hold_began = 0.0; fade = 0.0; loud = 0.0; scene_amt = 0.0; hcol_cur = None; last_frame = time.perf_counter()
    soft_next = 0.0; soft = []; was_active = False; last_scene_log = 0.0
    t0 = time.perf_counter(); last_report = t0; n = 0; t_draw = t_conv = t_send = 0.0
    budget = 1 / a.fps if a.fps > 0 else 0; tick = 0; late = 0; prev_strip = None
    log(f'heart mode started; button {"ready" if board else "NOT available (no LCD driver)"}; led {"on" if led else "off"}; sound {"on" if snd else "off"}; soundscape {"ready" if scene else "off"}; tap = release within {HOLD_S} s, hold = longer')
    managed = ctx is not None; ctx = ctx if managed else {}
    pico = ctx.get('pico'); chord = None; phase = ('in', t0) if ctx.get('fade_in') else None; nxt = None
    if pico:
        import shapeshifter as SS
        chord = SS.Chord(); fade_amt = SS.fade_amt; FADE_OUT_S, FADE_IN_S = SS.FADE_OUT_S, SS.FADE_IN_S
        log('mode switch ready: hold knob 1 + knob 2 for 1 s -> crystal')
    deadline = ctx.get('deadline') or ((t0 + a.seconds) if a.seconds else None)
    if ctx.get('fade_in') and pygame.mixer.get_init():
        try: make_chime(pygame.mixer.get_init()[0], a.sound_vol).play()
        except Exception as e: log(f'chime failed ({e})')
    try:
        while True:
            now = time.perf_counter(); t = now - t0
            if deadline and now > deadline: break
            mf = 1.0
            if pico:      # heart's own controls are the HAT button; the Pico only carries the mode-switch chord here
                for kind, k, v in pico.poll(now):
                    if k in ('x', 'y'):
                        if kind == 'press': chord.press(k, now)
                        elif kind == 'release': chord.release(k, now)
                chord.due(now)                                  # lone K1/K2 presses do nothing in heart mode
                if phase is None and chord.fired(now):
                    phase = ('out', now); log('K1+K2 held 1.0s -> mode heart -> crystal')
                    if pygame.mixer.get_init(): pygame.mixer.fadeout(int(FADE_OUT_S * 1000))
                mf = fade_amt(now, phase)
            while sim and sim[0] <= t: sim.pop(0); taps.put(now); log('simulated press')
            while sim_holds and sim_holds[0][0] <= t: _, kind = sim_holds.pop(0); events.put((kind, now)); log(f'simulated button {kind}')
            while not presses.empty(): presses.get()
            while not events.empty():
                kind, te = events.get()
                if kind == 'down':
                    if down_at is None and not holding: down_at = te
                else:
                    if holding:
                        holding = False; down_at = None
                        log('hold released after %.2f s -> soundscape fading out over %.1f s' % (te - hold_began, FADE_OUT_S))
                    elif down_at is not None:
                        dur = te - down_at; down_at = None
                        if dur < HOLD_S: taps.put(te)
                        else: log('hold released (release seen late, %.2f s)' % dur); holding = False
            if down_at is not None and not holding and now - down_at >= HOLD_S:
                if board is not None and hasattr(board, 'button_pressed') and not board.button_pressed():
                    pass    # release event still on its way; handled next frame
                elif scene:
                    holding = True; hold_began = down_at; scene.start(now, rng)
                    log('hold started (held %.2f s) -> soundscape fading in over %.1f s' % (now - down_at, FADE_IN_S))
                else:
                    down_at = None; taps.put(now)   # no soundscape: behave like a press
            while not taps.empty():
                taps.get(); count[0] += 1; pal = (pal + (1 if count[0] > 1 else 0)) % 4
                beats.append(now); ripples += [(now, pal, 0.0), (now + .3, pal, .0)]   # one ripple per beat of the lub-dub
                if snd:
                    try: snd.play()
                    except Exception: pass
                log(f'press #{count[0]} -> beat + ripples, palette {PALETTES[pal][0]}')
            beats = [b for b in beats if now - b < BEAT_S + .4]
            ripples = [r for r in ripples if now - r[0] < RIPPLE_S]

            # ---- draw
            a1 = time.perf_counter(); su = surf; su.fill(BG)
            dt = clamp(now - last_frame, .001, .1); last_frame = now
            if scene: fade, loud = scene.update(now, dt, holding)
            if scene and was_active and not scene.active: log('soundscape faded out')
            was_active = bool(scene and scene.active)
            scene_amt += ((1.0 if (scene and scene.active) else 0.0) - scene_amt) * (1 - math.exp(-dt / .45))
            name, hcol, rcols = PALETTES[pal]
            if hcol_cur is None: hcol_cur = tuple(float(c) for c in hcol)
            target = mix(hcol, scene.colour(), scene_amt) if scene else hcol
            hcol_cur = tuple(c + (tc - c) * (1 - math.exp(-dt / .5)) for c, tc in zip(hcol_cur, target))
            hcol = hcol_cur
            breath = .5 - .5 * math.cos(2 * math.pi * t / BREATH_S)           # 0..1..0, slow
            if scene and scene.active and fade > .15 and now >= soft_next:
                soft.append((now, min(loud, 1.0))); soft_next = now + 1.6
            if soft_next and not (scene and scene.active) and fade <= .15: soft_next = 0.0
            soft = [q for q in soft if now - q[0] < 5.0]
            thump = 0.0
            for b in beats:   # lub-dub: two smooth bumps
                u = now - b
                thump += .16 * math.exp(-((u - .12) / .11) ** 2) + .10 * math.exp(-((u - .40) / .12) ** 2)
            sw = clamp(loud, 0, 1.2)
            size = 40 * (1 + .045 * breath + thump + .17 * sw)
            glow = glow + ((1.0 if beats else 0.0) - glow) * .08
            sglow = clamp(.25 * fade + .75 * sw, 0, 1.2)
            # soft halo
            halo = mix(BG, hcol, .10 + .05 * breath + .12 * glow + .16 * sglow)
            pygame.draw.circle(su, halo, (CX, CY), SR + 4)
            if sglow > .01:   # extra soft halo that breathes with the sound
                pygame.draw.circle(su, mix(BG, hcol, .05 + .12 * sglow), (CX, CY), int(size * 1.35 + 6))
                pygame.draw.circle(su, halo, (CX, CY), int(size * 1.12 + 3))
            # ripples: oldest first
            for r0, p, _ in sorted(ripples):
                u = (now - r0) / RIPPLE_S
                if u < 0: continue
                rs = 40 + (SR + 4 - 40) * (1 - (1 - u) ** 1.6)
                alpha = smooth(u / .15) * (1 - smooth((u - .35) / .65)) * .75
                pts = heart_pts(CX, CY + 2, rs)
                thick_loop(su, over(PALETTES[p][2][1], alpha), pts, 2.2 + 1.5 * (1 - u))
            # soft soundscape ripples (slow, ~5 s, faint)
            if scene:
                src_col = scene.ripple_colour()
                for r0, lv in soft:
                    u = (now - r0) / 5.0
                    rs = 44 + (SR + 4 - 44) * (1 - (1 - u) ** 1.6)
                    alpha = smooth(u / .25) * (1 - smooth((u - .4) / .6)) * (.30 + .30 * lv) * max(fade, .0)
                    if alpha > .01: thick_loop(su, over(mix(src_col, hcol, .3), alpha), heart_pts(CX, CY + 2, rs), 2.0)
            # the heart itself
            hpts = heart_pts(CX, CY + 2, size)
            fill_poly(su, over(mix(hcol, (255, 255, 255), .08 * breath + .15 * thump + .14 * sw), .88 + .1 * glow + .06 * sglow), hpts)
            inner = heart_pts(CX - size * .28, CY + 2 - size * .3, size * .26)
            fill_poly(su, mix(hcol, (255, 255, 255), .18 + .1 * breath), inner)
            su.blit(mask, (0, 0))
            pygame.draw.circle(su, over(LINE, .45), (CX, CY), RING, 1)
            # top strip
            img = font.render('HEART', True, over(INK, .7), BG); su.blit(img, (120 - img.get_width() / 2, 19 - font.get_ascent()))
            shown = PALETTES[max(range(4), key=lambda i: scene.w[i])][0] if (scene and scene_amt > .5) else name
            img2 = small.render(shown, True, over(hcol, .8), BG); su.blit(img2, (166, 17 - small.get_ascent()))

            if led:
                lvl = 18 + 10 * breath + 45 * clamp(thump / .16, 0, 1) + 22 * sglow
                led.set(tuple(c / 255 * lvl * mf for c in hcol))

            a2 = time.perf_counter()
            kd = a.dim * mf
            if kd < 1: surf2 = su.copy(); surf2.fill((int(round(255 * clamp(kd, 0, 1))),) * 3, special_flags=pygame.BLEND_RGB_MULT)
            else: surf2 = su
            out16.blit(surf2, (0, 0))
            fb = np.frombuffer(out16.get_buffer().raw, '<u2').byteswap().reshape(H, W)
            a3 = time.perf_counter(); job = []
            strip = fb[:y0]
            if prev_strip is None or not np.array_equal(strip, prev_strip): job.append((0, 0, W, y0, strip.tobytes())); prev_strip = strip.copy()
            if phase is not None: job = [(0, 0, W, H, fb.tobytes())]; prev_strip = None    # mode fade: push the whole screen
            else: job.append((x0, y0, x1, y1, fb[y0:y1, x0:x1].tobytes()))
            q.put(job)
            if phase and phase[0] == 'out' and now - phase[1] >= FADE_OUT_S: nxt = 'crystal'; break
            if phase and phase[0] == 'in' and now - phase[1] >= FADE_IN_S: phase = None
            a4 = time.perf_counter()
            t_draw += a2 - a1; t_conv += a3 - a2; t_send += a4 - a3; n += 1
            if a.png and tick == 30: pygame.image.save(su, a.png)
            shots = os.environ.get('HEXBOX_SHOTS', '')   # testing only: 'dir:t1,t2,..'
            if shots:
                sd, ts_ = shots.split(':'); tl = [float(v) for v in ts_.split(',')]
                for v in tl:
                    if t >= v and not os.path.exists(os.path.join(sd, 'shot-%05.2f.png' % v)): pygame.image.save(su, os.path.join(sd, 'shot-%05.2f.png' % v))
            if os.environ.get('HEXBOX_TRACE') and scene and scene.active and n % 3 == 0:
                print('trace t=%.2f fade %.2f loud %.2f size %.1f' % (t, fade, loud, size), flush=True)
            if now - last_report >= 5:
                el = time.perf_counter() - last_report
                print(f't={t:5.1f}s  {n / el:5.1f} fps   draw {1000 * t_draw / n:5.1f} ms  565 {1000 * t_conv / n:4.1f} ms  send {1000 * send_ms[0] / n:5.1f} ms (wait {1000 * t_send / n:4.1f})  '
                      f'late {late}  presses {count[0]}  ripples {len(ripples)}  hold {"yes" if holding else "no"}  fade {fade:.2f}  loud {loud:.2f}', flush=True)
                last_report = time.perf_counter(); n = 0; t_draw = t_conv = t_send = 0.0; late = 0; send_ms[0] = 0.0
            if budget:
                tick += 1; due = t0 + tick * budget; spare = due - time.perf_counter()
                if spare > 0: time.sleep(spare)
                else: late += 1; tick = int((time.perf_counter() - t0) / budget)
    except KeyboardInterrupt: pass
    finally:
        log(f'heart mode stopped after {count[0]} presses' + (f' (switching to {nxt})' if nxt else ''))
        try: q.put(None, timeout=1); sth.join(timeout=2)
        except Exception: pass
        if led: led.off()
        if managed:                  # the mode manager owns the board and pygame
            ctx['mode'] = 'heart'
            import shapeshifter as SS
            if scene is not None: scene.chans = None
            snd = scene = None
            SS.release_mixer()
        else:
            if board:
                try: board.fill_screen(0); board.set_backlight(0); board.cleanup()
                except Exception: pass
            pygame.quit()
    return nxt
