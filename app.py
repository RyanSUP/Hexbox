#!/usr/bin/env python3
"""Hexbox on the Pi.

Modes (Dec 17, 2026, trimmed):  python3 app.py --sound --sound-vol 0.25   starts in GALAXY (galaxy.py), variant A.
  Only two modes: galaxy and snakewine. Hold knob 1 + knob 2 presses together for 1 s to fade to the other one:
  galaxy <-> snakewine.
  --mode galaxy|snakewine picks the starting mode; --mode morph runs the locked v1 below (no mode switching).
  Galaxy mode (Dec 16, 2026, galaxy.py): crystal -> mesh ball -> galaxy, variants A/B/C (--variant, or hold K1 + K3 for 1 s).
  Snake wine mode (Dec 16, 2026, snakewine.py): wine jar -> snake put in -> zoom in -> circling the inner timer ring, variants A/B/C
  (--variant or HEXBOX_SNAKEWINE_VARIANT, or hold K1 + K3 for 1 s).

Morph (locked v1), the original first test build:

Port of the LOCKED v1 prototype Page ("Hexbox prototype: play the woven sky"):
one round stage that morphs between jungle fireflies, lo-fi weave, dune-dusk shapes and night-sea waves
by the sound blend, the 25-minute focus timer as a ring on its rim, and the time left in the top strip.
No noise or grain visuals anywhere (by design).

The knobs are simulated: DRIFT x/y wander slowly round the sky, GLOW and FLOW sit at fixed values,
and the timer starts running at launch.

    python3 app.py                    # draw to the Whisplay screen, print fps every 5 s
    python3 app.py --dev              # also show the mix readout and the crystal
    python3 app.py --audio            # ambient pads + wind/surf, mixed by the blend (quiet by default)
    python3 app.py --no-lcd --seconds 20 --png /tmp/hexbox.png   # headless timing test
    python3 app.py --ss 2             # draw at 2x and scale down (smoother lines, costs more)

Pi screen tuning (v1.1, for the real LCD; the locked Page itself is unchanged):
  * backlight held steady on (the driver's software PWM flickered under load), dim in software with --dim
  * frames pushed on a fixed 30 fps clock; only the stage window is sent each frame, the top strip only when it changes
  * constellation mesh and curves drawn at least 2 px, anti-aliased, with more contrast against the dark background
  * --motion scales every animation speed (default 0.75, calmer than the browser prototype)
"""
import argparse, math, os, sys, time
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')
import numpy as np
import pygame
import pygame.gfxdraw

W, H = 240, 280
def hexc(h): n = int(h[1:], 16); return ((n >> 16) & 255, (n >> 8) & 255, n & 255)
GOLD, BG, LINE, INK = hexc('#E3B04B'), hexc('#120D09'), hexc('#4A3E31'), hexc('#EADBBE')
# id, short, colour, ax, ay, pad notes (MIDI)
LAYERS = [
    ('jungle', 'JUNGLE', hexc('#7DBA6A'), 0, 1, [55, 62, 71]),
    ('lofi',   'LO-FI',  hexc('#D08BB8'), 1, 1, [50, 57, 62, 66]),
    ('dusk',   'DUSK',   hexc('#E39A55'), 1, 0, [45, 52, 60]),
    ('sea',    'SEA',    hexc('#5FA8B8'), 0, 0, [48, 55, 64, 67]),
]
LRGB = [l[2] for l in LAYERS]
TRIM = [1, 1, 0.6, 1]
SIGMA2 = 2 * 0.36 * 0.36
FOCUS = 25 * 60
CX, CY, SR, RING, KC, NS = 120, 140, 100, 112, 5, 48
HALF, CN = NS // 2, 18
FREE = [(CX + SR * .9 * math.sqrt((i + .5) / CN) * math.cos(i * 2.39996), CY + SR * .9 * math.sqrt((i + .5) / CN) * math.sin(i * 2.39996),
         .6 + (i % 5) * .23, i * 1.7) for i in range(CN)]
SLOT = [4 + ((n * 7) % (HALF - 8)) + (HALF if n % 2 else 0) for n in range(CN)]
GEM = hexc('#B79CE6')
MIN_W = 2.0        # thinnest line on the real LCD (the browser draws down to 0.6 px, too faint on this panel)
MESH_GAIN = 1.6    # constellation mesh contrast boost for the LCD

clamp = lambda v, a, b: max(a, min(b, v))
def mix(a, b, f): return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f)
def over(c, alpha, base=BG):  # colour c at this opacity over the dark background
    alpha = clamp(alpha, 0, 1); return tuple(int(clamp(base[j] + (c[j] - base[j]) * alpha, 0, 255)) for j in range(3))
def sstep(a, b, x): u = clamp((x - a) / (b - a), 0, 1); return u * u * (3 - 2 * u)
def smooth(x): return x * x * (3 - 2 * x)

def weights_at(x, y):
    g = [math.exp(-((x - l[3]) ** 2 + (y - l[4]) ** 2) / SIGMA2) for l in LAYERS]; s = sum(g)
    return [v / s for v in g]
def order_of(w): return sorted(range(4), key=lambda i: -w[i])
def vis_weights(w):
    mn = min(w); d = [x - mn for x in w]; s = sum(d); f = clamp(s / .1, 0, 1)
    return [(1 - f) * x + f * (d[i] / s if s > 0 else 0) for i, x in enumerate(w)]
def blend_rgb(w): return tuple(sum(LRGB[i][j] * w[i] for i in range(4)) for j in range(3))

def shape_r(kind, th):
    if kind == 0: return 1.0
    if kind == 4: return .74 + .26 * math.cos(5 * th)
    n = 6 if kind == 1 else 3 if kind == 2 else 4; s = 2 * math.pi / n; u = ((th % s) + s) % s - s / 2
    return math.cos(math.pi / n) / math.cos(u)
SEQ = [0, 1, 2, 3, 4, 0]
def morph_r(mv, th):  # circle, hexagon, triangle, square, star, and round again
    s = (((mv % 1) + 1) % 1) * 5; i = min(int(s), 4); fr = smooth(s - i)
    return shape_r(SEQ[i], th) * (1 - fr) + shape_r(SEQ[i + 1], th) * fr

# ------------------------------------------------------------------ drawing
class Painter:
    def __init__(self, ss=1, dev=False):
        self.k = ss; self.dev = dev
        self.surf = pygame.Surface((W * ss, H * ss), 0, 32)
        self.out = pygame.Surface((W, H), 0, 32) if ss > 1 else self.surf
        self.out16 = pygame.Surface((W, H), 0, 16, (0xF800, 0x07E0, 0x001F, 0))
        # everything outside the stage circle is covered by this (clipPath in the prototype)
        self.mask = pygame.Surface((W * ss, H * ss), 0, 32); self.mask.fill(BG)
        pygame.draw.circle(self.mask, (255, 0, 255), (CX * ss, CY * ss), (SR + 4) * ss); self.mask.set_colorkey((255, 0, 255))
        mono = '/usr/share/fonts/truetype/freefont/FreeMono.ttf'
        self.f_time = pygame.font.Font(mono if os.path.exists(mono) else None, 17 * ss)
        self.f_small = pygame.font.Font(None, 11 * ss)
        self.f_read = pygame.font.Font(None, 12 * ss)

    def P(self, x, y): return (x * self.k, y * self.k)
    def lw(self, w): return max(1, int(round(w * self.k)))
    def lines(self, col, closed, pts, w):
        k = self.k; pts = [(x * k, y * k) for x, y in pts]; w = max(w, MIN_W)
        if w * k < 1.6: pygame.draw.aalines(self.surf, col, closed, pts)
        else:
            pygame.draw.lines(self.surf, col, closed, pts, self.lw(w))
            pygame.draw.aalines(self.surf, col, closed, pts)   # soften the stair-steps on the edges
    def thick(self, col, p, q, w):  # an anti-aliased line of real width (a thin filled quad with smooth edges)
        k = self.k; x1, y1, x2, y2 = p[0] * k, p[1] * k, q[0] * k, q[1] * k
        dx, dy = x2 - x1, y2 - y1; L = math.hypot(dx, dy) or 1; h = max(w, MIN_W) * k / 2
        nx, ny = -dy / L * h, dx / L * h
        quad = [(x1 + nx, y1 + ny), (x2 + nx, y2 + ny), (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)]
        pygame.gfxdraw.filled_polygon(self.surf, quad, col); pygame.gfxdraw.aapolygon(self.surf, quad, col)
    def text(self, font, s, col, x, y, anchor='left'):  # y is the baseline, as in SVG
        img = font.render(s, True, col, BG); r = img.get_rect()
        X = x * self.k; Y = y * self.k - font.get_ascent()
        if anchor == 'middle': X -= r.w / 2
        self.surf.blit(img, (X, Y))

    def frame(self, S):
        t, glow, flow = S['t'], S['glow'], S['flow']
        v = vis_weights(S['w']); br = .5 + .5 * glow
        vJ, vL, vD, vS = v; cs = vL + vD + vS
        nS, nD, nL = (vS / cs, vD / cs, vL / cs) if cs > 0 else (0, 0, 0)
        su = self.surf; su.fill(BG)
        pygame.draw.circle(su, over(blend_rgb(S['w']), .05 + .06 * glow), self.P(CX, CY), (SR + 4) * self.k)
        # the five shared curves: wave (sea), shape outline (dusk) and weft row (lo-fi) at once
        mv = t * .025; curves = []
        for i in range(KC):
            rot = t * (.05 + flow * .2) * (-1 if i % 2 else 1); rr0 = SR * (.3 + .155 * i) * (1 + .03 * math.sin(t * .7 + i))
            wamp = 12 + 16 * flow; wfreq = 2 * math.pi * (1.1 + i * .25); wph = i * 1.3 + t * (.4 + flow * 1.2) * (1 + i * .12)
            lamp = 2 + 3 * flow; lph = t * (.5 + flow) + i; pts = []
            for s in range(NS):
                ring = s / NS; u = s / (HALF - 1) if s < HALF else 1 - (s - HALF) / (HALF - 1); wx = CX + (u - .5) * 2.1 * SR
                wy = CY + (i - 2) * 15 + wamp * math.sin(wfreq * u + wph)
                if nD > 0.001:
                    th = math.pi + 2 * math.pi * ring; rr = rr0 * morph_r(mv + i * .07, th - rot)
                    ox = CX + rr * math.cos(th); oy = CY + rr * math.sin(th)
                else: ox = oy = 0
                ly = CY + (i - 2) * 34 + lamp * math.sin(u * 12 + lph)
                pts.append((nS * wx + nD * ox + nL * wx, nS * wy + nD * oy + nL * ly))
            curves.append(pts)
        mixc = tuple(sum(LRGB[k + 1][j] * (nL, nD, nS)[k] for k in range(3)) for j in range(3))
        ccol = lambda i: mix(mixc, GOLD, i * .05)
        c_alpha = min(1, math.sqrt(cs) * 1.25 * br)
        M = round(5 + flow * 4); warpX = [CX - SR * .8 + j * 1.6 * SR / (M - 1) for j in range(M)]
        if vL > .05:  # loom warp
            col = over(LRGB[1], math.sqrt(vL) * br)
            for j, x0 in enumerate(warpX):
                p = [(x0 + (2 + 3 * flow) * math.sin(y * .05 + t * (.3 + flow) + j), y) for y in range(CY - SR - 4, CY + SR + 5, 17)]
                k = self.k; pygame.draw.lines(su, col, False, [(x * k, y * k) for x, y in p], self.lw(2 + 2 * nL))
        if cs > .04:
            for i, p in enumerate(curves): self.lines(over(ccol(i), c_alpha), True, p, 1.3 + 2.6 * nL)
        if vL > .1 and nL > .3:  # weft crossings
            for i, p in enumerate(curves):
                for j, x0 in enumerate(warpX):
                    if (i + j) % 2: continue
                    q = p[clamp(round((x0 - (CX - 1.05 * SR)) / (2.1 * SR) * (HALF - 1)), 0, HALF - 1)]
                    self.lines(over(ccol(i), c_alpha * nL), False, [(q[0] - 4, q[1]), (q[0] + 4, q[1])], 1.3 + 2.6 * nL)
        if vJ > .03:  # fireflies
            pull = smooth(clamp(cs, 0, 1)); nodes = []
            for n, f in enumerate(FREE):
                fx = f[0] + math.sin(t * .4 + n * 1.3) * 4; fy = f[1] + math.cos(t * .33 + n) * 4
                tp = curves[n % KC][SLOT[n]]
                en = clamp(.35 + .65 * sstep(.2, .9, .5 + .5 * math.sin(t * f[2] + f[3])), 0, 1.3)
                nodes.append((fx + (tp[0] - fx) * pull, fy + (tp[1] - fy) * pull, en))
            ncol = mix(LRGB[0], ccol(2), pull * .5); reach = 30 + flow * 45
            if vJ > .08:
                for i in range(CN):
                    for j in range(i + 1, CN):
                        d = math.hypot(nodes[i][0] - nodes[j][0], nodes[i][1] - nodes[j][1])
                        if d < reach:
                            e = 1 - d / reach
                            self.thick(over(mix(ncol, (255, 244, 200), .25), min(1, vJ * (.3 + .7 * e) * .8 * br * MESH_GAIN)), nodes[i][:2], nodes[j][:2], .6 + e * 1.6)
            for x, y, en in nodes:
                r = (1.2 + 2.4 * en) * (.6 + .4 * vJ)
                c = over(mix(ncol, (255, 244, 200), en * .3), min(1, math.sqrt(vJ) * 1.4 * br * (.6 + .4 * en)))
                rr = max(1.5, r * self.k); P = self.P(x, y)
                pygame.gfxdraw.filled_circle(su, int(P[0]), int(P[1]), int(rr), c); pygame.gfxdraw.aacircle(su, int(P[0]), int(P[1]), int(rr), c)
        su.blit(self.mask, (0, 0))
        # the timer ring on the rim
        k = self.k
        pygame.draw.circle(su, over(LINE, .45), self.P(CX, CY), RING * k, max(1, k))
        prog = S['prog']
        if prog > 0:
            a_op = .35 + .2 * math.sin(t * .9) if S['running'] else .18
            n = max(2, int(120 * prog)); pts = [(CX + RING * math.sin(2 * math.pi * prog * m / n), CY - RING * math.cos(2 * math.pi * prog * m / n)) for m in range(n + 1)]
            self.lines(over(GOLD, a_op), False, pts, 1.5)
        # top strip
        if self.dev:
            self.text(self.f_read, S['readout'], over(INK, .95), 10, 16)
            self.sky_gem(S)
        else:
            self.text(self.f_time, S['time'], over(INK, .9 if S['running'] else .62), 120, 19, 'middle')
            if S['running']: pygame.draw.circle(su, over(GOLD, .7), self.P(160, 14), max(1, 1.8 * k))
            self.text(self.f_small, S['state'], over(INK, .5), 166 if S['running'] else 160, 17)
        if self.k > 1: pygame.transform.smoothscale(self.surf, (W, H), self.out)
        return self.out

    def sky_gem(self, S):  # dev mode: where you are, on a small hexagon whose corners are the four sounds
        HX, HY, HRAD = 219, 25, 15; w = S['w']; top = order_of(w)[0]; k = self.k
        hp = lambda x, y: (HX + (x - .5) * HRAD, HY - (y - .5) * HRAD * 1.732)
        hexp = [(HX + HRAD * math.cos(m * math.pi / 3), HY + HRAD * math.sin(m * math.pi / 3)) for m in range(6)]
        self.lines(over(GOLD, .3), True, hexp, .8)
        for i, l in enumerate(LAYERS):
            q = hp(l[3], l[4]); pygame.draw.circle(self.surf, over(l[2], .5 + .5 * w[i]), self.P(*q), max(1, (1.3 + 1.8 * w[i]) * k))
        col = mix(GEM, LRGB[top], .6 * w[top]); cx, cy = hp(S['x'], S['y']); h = 11.0; wd = h * .33; rx = cx + wd * .2
        Pp = lambda x, y: self.P(x, y)
        top_, bot = Pp(cx, cy - h / 2), Pp(cx, cy + h / 2); ul, ll = Pp(cx - wd, cy - h * .22), Pp(cx - wd, cy + h * .28)
        ur, lr = Pp(cx + wd, cy - h * .22), Pp(cx + wd, cy + h * .28); rt, rb = Pp(rx, cy - h * .22), Pp(rx, cy + h * .28)
        tone = lambda f: tuple(int(c) for c in (mix(col, (255, 255, 255), f) if f > 0 else mix(col, (30, 15, 50), -f)))
        pygame.draw.circle(self.surf, over(col, .18 + .3 * .3), Pp(cx, cy), h * .75 * k)
        for pts, f in (([ul, rt, rb, ll], .05), ([rt, ur, lr, rb], -.35), ([top_, ul, rt], .55), ([top_, rt, ur], .2), ([ll, rb, bot], -.2), ([rb, lr, bot], -.5)):
            pygame.draw.polygon(self.surf, tone(f), pts)

    def to565(self, img, dim=1.0):
        if dim < 1: img = img.copy(); img.fill((int(255 * dim),) * 3, special_flags=pygame.BLEND_RGB_MULT)
        self.out16.blit(img, (0, 0))
        return np.frombuffer(self.out16.get_buffer().raw, '<u2').byteswap().reshape(H, W)
STAGE_WIN = (6, 26, 234, 254)   # x0, y0, x1, y1: the stage circle and the timer ring (ring reaches 8..232, 28..252)

# ------------------------------------------------------------------ sound
def make_audio(rate=22050, loop_s=12.0, glow=.6, small=True, vol=.3):
    """One seamless loop per corner (pads with slow swells + wind/surf/hiss), mixed live by the blend."""
    pygame.mixer.init(rate, -16, 2, 2048); pygame.mixer.set_num_channels(8)
    N = int(rate * loop_s); t = np.arange(N) / rate; rs = np.random.default_rng(3)
    snap = lambda f: max(1, round(f * loop_s)) / loop_s           # whole cycles per loop, so it loops cleanly
    fr = np.fft.rfftfreq(N, 1 / rate)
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
    out = []
    j = sum(tone(m, 'sine') * swell(.05 + i * .02, .05 - i * .01) for i, m in enumerate(LAYERS[0][5])) + noise(lambda f: band(5200, .6)) * .07 * (1 + .4 * np.sin(2 * np.pi * snap(.23) * t))
    out.append(j)
    l = sum(tone(m, 'tri') * swell(.06 + i * .013, .04) for i, m in enumerate(LAYERS[1][5])) + noise(lambda f: (f > 3500) * 1.0) * .018
    out.append(l)
    d = sum(tone(m, 'tri') * swell(.04 + i * .011, .05) for i, m in enumerate(LAYERS[2][5])) + noise(lambda f: band(800 if small else 500, 1.2)) * .25 * (1 + .45 * np.sin(2 * np.pi * snap(.07) * t))
    out.append(d)
    s = sum(tone(m, 'tri') * swell(.05 + i * .01, .048) for i, m in enumerate(LAYERS[3][5])) + noise(lambda f: lowp(1000 if small else 500)) * .2 * (1 + .6 * np.sin(2 * np.pi * snap(.11) * t))
    out.append(s)
    lpf = 600 * 2 ** (glow * 3.6); hpf = 150 if small else 25
    master = lowp(lpf) * (1 - 1 / np.sqrt(1 + (fr / hpf) ** 4))       # GLOW low-pass and the small-speaker high-pass
    peak = max(np.abs(np.fft.irfft(np.fft.rfft(x) * master, N)).max() for x in out)
    sounds = []
    for x in out:
        y = np.fft.irfft(np.fft.rfft(x) * master, N) / peak * 12000
        sounds.append(pygame.mixer.Sound(buffer=np.repeat(y.astype('<i2'), 2).tobytes()))
    chans = [snd.play(loops=-1) for snd in sounds]
    for c in chans: c.set_volume(0)
    return chans, vol

# ------------------------------------------------------------------ run
def run_modes(a):
    """Mode manager (trimmed Dec 17, 2026): galaxy (default) and snakewine only, one at a time in this process.
    Holding knob 1 + knob 2 for 1 s fades to the other mode (galaxy <-> snakewine).
    The board, the Pico reader and pygame are opened once here and handed to each mode."""
    here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
    import shapeshifter
    def log(msg): print(f'{time.strftime("%Y-%m-%d %H:%M:%S")} modes: {msg}', flush=True)
    board = spi = None
    if not a.no_lcd:
        try:
            sys.path.insert(0, a.lcd); from whisplay import WhisplayBoard
            board = WhisplayBoard(); board.set_backlight_mode(False); board.set_backlight(100)   # steady on
        except Exception as e:
            print(f'LCD driver not available ({e})')
    pygame.init()
    now = time.perf_counter()
    ctx = dict(pico=shapeshifter.PicoInput(log), t_launch=now, deadline=(now + a.seconds) if a.seconds else None, fade_in=False)
    NEXT = {'galaxy': 'snakewine', 'snakewine': 'ufo', 'ufo': 'couch', 'couch': 'galaxy'}   # K1+K3 cycle: galaxy -> snakewine -> ufo -> couch -> galaxy
    mode = a.mode
    log(f'starting in {mode}')
    try:
        while mode:
            if mode == 'galaxy':
                import galaxy
                nxt = galaxy.run(a, board, spi, ctx=ctx)
            elif mode == 'snakewine':
                import snakewine
                nxt = snakewine.run(a, board, spi, ctx=ctx)
            elif mode == 'ufo':
                import ufo
                nxt = ufo.run(a, board, spi, ctx=ctx)
            elif mode == 'couch':
                import couch
                nxt = couch.run(a, board, spi, ctx=ctx)
            else:
                log(f'unknown mode {mode!r}; stopping'); break
            if nxt: nxt = NEXT[mode]                       # canonical 3-way cycle (keeps galaxy.py & snakewine.py untouched)
            if nxt and nxt not in NEXT: log(f'unexpected next mode {nxt!r}; stopping'); nxt = None
            if nxt: log(f'switch {ctx.get("mode", mode)} -> {nxt}'); ctx['fade_in'] = True; ctx['whisper'] = nxt   # soft scene-name whisper on arrival
            mode = nxt
    except KeyboardInterrupt: pass
    finally:
        try: ctx['pico'].close()
        except Exception: pass
        if board:
            try: board.set_rgb(0, 0, 0)
            except Exception: pass
            try: board.fill_screen(0); board.set_backlight(0); board.cleanup()
            except Exception: pass
        pygame.quit()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--lcd', default=os.path.expanduser('~/Whisplay/runtime'), help='folder with whisplay.py')
    ap.add_argument('--no-lcd', action='store_true'); ap.add_argument('--dev', action='store_true')
    ap.add_argument('--audio', action='store_true'); ap.add_argument('--vol', type=float, default=.3)
    ap.add_argument('--ss', type=int, default=1); ap.add_argument('--fps', type=float, default=30)
    ap.add_argument('--seconds', type=float, default=0); ap.add_argument('--png', default='')
    ap.add_argument('--drift', type=float, default=0.5, help='speed of the simulated DRIFT knobs')
    ap.add_argument('--motion', type=float, default=0.75, help='scales every animation speed (1 = browser prototype)')
    ap.add_argument('--dim', type=float, default=1.0, help='software brightness 0..1 (backlight is held steady on)')
    ap.add_argument('--full', action='store_true', help='push the whole frame every time (old behaviour, for comparison)')
    ap.add_argument('--mode', choices=['galaxy', 'snakewine', 'ufo', 'couch', 'morph'], default='galaxy',
                    help='galaxy (default) or snakewine, or morph (locked v1). Hold knob 1 + knob 2 for 1 s to switch galaxy <-> snakewine')
    ap.add_argument('--variant', choices=['A', 'B', 'C', 'a', 'b', 'c'], default=None,
                    help='galaxy / snakewine variant: galaxy A Crystal to Galaxy (default), B Mood Dial Orrery, C Focus Sunset (or env HEXBOX_GALAXY_VARIANT); snakewine A Serpent to Spirit, B Mood Dial Vessel, C Focus Elixir (or env HEXBOX_SNAKEWINE_VARIANT)')
    ap.add_argument('--no-led', action='store_true', help='heart mode: leave the RGB LED off')
    ap.add_argument('--sound', action='store_true', help='heart mode: soft low lub-dub on each press')
    ap.add_argument('--sound-vol', type=float, default=.3, help='heart mode: lub-dub volume, max 0.3')
    ap.add_argument('--press-at', default='', help='heart mode: simulated press times in seconds, e.g. 2,4,6')
    ap.add_argument('--night', choices=['auto', 'on', 'off'], default='auto', help='shapeshifter: amber night tint (auto = 10 PM to 6 AM)')
    a = ap.parse_args()
    if a.mode in ('galaxy', 'snakewine', 'ufo', 'couch'):
        run_modes(a)
        return
    pygame.init()
    painter = Painter(a.ss, a.dev); board = None; spi = None
    if not a.no_lcd:
        try:
            sys.path.insert(0, a.lcd); from whisplay import WhisplayBoard
            board = WhisplayBoard(); board.set_backlight_mode(False); board.set_backlight(100)   # steady on: no software-PWM flicker
        except Exception as e:
            print(f'LCD driver not available ({e}); timing raw SPI instead'); board = None
            try:
                import spidev; spi = spidev.SpiDev(); spi.open(0, 0); spi.max_speed_hz = 100_000_000; spi.mode = 0
            except Exception as e2: print(f'no SPI either ({e2})')
    chans = None
    if a.audio:
        try: chans, vol = make_audio(vol=a.vol)
        except Exception as e: print(f'audio off ({e})')
    t0 = time.perf_counter(); eased = None; last_report = t0; n = 0; t_draw = t_conv = t_send = 0.0
    budget = 1 / a.fps if a.fps > 0 else 0; tick = 0; late = 0; prev_strip = prev_stage = None; skipped = 0
    x0, y0, x1, y1 = STAGE_WIN
    # The SPI push runs on its own thread so drawing frame k+1 overlaps sending frame k
    # (the spidev write releases the GIL; a short switch interval keeps the sender from waiting on it).
    import threading, queue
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
    job = []
    def push(xa, ya, xb, yb, arr): job.append((xa, ya, xb, yb, arr.tobytes()))
    try:
        while True:
            now = time.perf_counter(); t = (now - t0) * a.motion
            if a.seconds and t > a.seconds: break
            dt = (now - t0) * .05 * a.drift   # simulated knobs: wander round the whole sky in about two minutes
            knobs = [clamp(.5 + .55 * math.sin(dt), 0, 1), clamp(.5 + .55 * math.sin(dt * .74 + 1), 0, 1), .6, .5]
            eased = knobs if eased is None else [e + (k - e) * .18 for e, k in zip(eased, knobs)]
            w = weights_at(eased[0], eased[1]); o = order_of(w); elapsed = now - t0
            S = dict(t=t, w=w, glow=eased[2], flow=eased[3], x=eased[0], y=eased[1], prog=clamp(elapsed / FOCUS, 0, 1), running=elapsed < FOCUS,
                     time='%d:%02d' % divmod(int(max(0, FOCUS - elapsed)), 60), state='RUNNING' if elapsed < FOCUS else 'READY',
                     readout=' . '.join(f'{LAYERS[i][1]} {round(w[i] * 100)}' for i in o[:2]))
            if chans:
                for i, c in enumerate(chans): c.set_volume(min(1, math.sqrt(w[i]) * TRIM[i] * vol))
            a1 = time.perf_counter(); img = painter.frame(S)
            a2 = time.perf_counter(); fb = painter.to565(img, a.dim)
            a3 = time.perf_counter(); job = []
            if a.full: push(0, 0, W, H, fb)
            else:
                strip = fb[:y0]; stage = fb[y0:y1, x0:x1]
                if prev_strip is None or not np.array_equal(strip, prev_strip): push(0, 0, W, y0, strip); prev_strip = strip.copy()
                if prev_stage is None or not np.array_equal(stage, prev_stage): push(x0, y0, x1, y1, stage); prev_stage = stage.copy()
                else: skipped += 1
                if a.dev:   # the crystal pokes out of the strip into the stage window's corner
                    push(200, y0, W, 44, fb[y0:44, 200:W])
            if job: q.put(job)   # waits only if the previous frame is still going out
            a4 = time.perf_counter()
            t_draw += a2 - a1; t_conv += a3 - a2; t_send += a4 - a3; n += 1
            if a.png and tick == 30: pygame.image.save(img, a.png)
            if now - last_report >= 5:
                el = time.perf_counter() - last_report
                print(f't={t:5.1f}s  {n / el:5.1f} fps   draw {1000 * t_draw / n:5.1f} ms  565 {1000 * t_conv / n:4.1f} ms  send {1000 * send_ms[0] / n:5.1f} ms (wait {1000 * t_send / n:4.1f})  '
                      f'late {late}  same {skipped}  mix {"/".join(str(round(x * 100)) for x in w)}', flush=True)
                last_report = time.perf_counter(); n = 0; t_draw = t_conv = t_send = 0.0; late = skipped = 0; send_ms[0] = 0.0
            if budget:   # fixed clock: frame k goes out at t0 + k/fps; if one runs late, skip its slot instead of bursting
                tick += 1; due = t0 + tick * budget; spare = due - time.perf_counter()
                if spare > 0: time.sleep(spare)
                else: late += 1; tick = int((time.perf_counter() - t0) / budget)
    except KeyboardInterrupt: pass
    finally:
        try: q.put(None, timeout=1); sth.join(timeout=2)
        except Exception: pass
        if board:
            try: board.fill_screen(0); board.set_backlight(0); board.cleanup()
            except Exception: pass
        pygame.quit()

if __name__ == '__main__':
    main()
