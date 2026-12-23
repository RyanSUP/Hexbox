"""Hexbox lid-closed idle (Dec 22, 2026).

Ryan: "When the lid is shut nothing should be happening except listening for the lid to open."

Shared by all four worlds (galaxy, snakewine, ufo, couch):
  * LidFade replaces the old sun() curve: closing still fades over 1.5 s and opening still rises like a
    4 s sunrise, but a lid change mid-fade now starts from the brightness on screen, so reversing
    never jumps (the old curve restarted from 0 / 1).
  * LidIdle: once the closing fade has reached pure black (and the lid is still shut) it pushes one
    final black frame, turns the LCD backlight off, turns the RGB LED off and pauses the audio output.
    Then the world's loop calls wait(): nothing is rendered, the story / timer / animations do not
    advance, knob turns, clicks and HAT taps are ignored; it only sleeps ~0.1 s and reads the Pico
    serial port, waiting for LID OPEN. On LID OPEN it resumes audio, turns the backlight back on
    (the panel is showing black, so there is no flash) and lets the normal sunrise fade back in.
  * Never touches amixer, the speaker mixer level, or --sound-vol.
"""
import time
import pygame

IDLE_POLL_S = 0.10      # lid-closed idle: wake up this often to read the Pico serial port
BLACK_SETTLE_S = 0.08   # let the final black frame finish going out over SPI before the backlight goes off
LID_CLOSE_S = 1.5
LID_OPEN_S = 4.0


def _ss(u):
    u = 0.0 if u < 0 else 1.0 if u > 1 else u
    return u * u * (3 - 2 * u)


class LidFade:
    """Mix into a world's State. lid_level() is the old sun()."""
    def lid_init(s, fade_in=False):
        s.lid = True; s.lid_t = -100.0 if fade_in else 0.0
        s.lid_from = 0.0            # boot: sunrise from black, as before
        s.lid_to = 1.0; s.lid_dur = LID_OPEN_S

    def lid_set(s, opened):
        cur = s.lid_level()         # brightness on screen right now: the new fade starts exactly here
        s.lid = bool(opened); s.lid_t = s.t; s.lid_from = cur
        s.lid_to = 1.0 if opened else 0.0
        s.lid_dur = LID_OPEN_S if opened else LID_CLOSE_S

    def lid_level(s):
        if s.t <= s.lid_t: return s.lid_from
        u = _ss((s.t - s.lid_t) / s.lid_dur)
        return s.lid_from + (s.lid_to - s.lid_from) * u


class LidIdle:
    def __init__(s, board, log, name):
        s.board = board; s.log = log; s.name = name
        s.idle = False; s.since = 0.0; s.loops = 0

    # ---- hardware helpers (each guarded: a missing driver method must never crash the box)
    def _backlight(s, level):
        if not s.board: return 'no lcd'
        try: s.board.set_backlight(level); return 'ok'
        except Exception as e: s.log(f'lid: set_backlight({level}) failed ({e})'); return f'failed ({e})'

    def _black_frame(s):
        if not s.board: return
        try: s.board.fill_screen(0)
        except Exception:
            try: s.board.draw_image(0, 0, 240, 280, bytes(240 * 280 * 2))
            except Exception as e: s.log(f'lid: black frame failed ({e})')

    def _led_off(s, led_set):
        try: led_set((0, 0, 0))
        except Exception: pass

    @staticmethod
    def _audio(pause):
        try:
            if not pygame.mixer.get_init(): return 'no mixer'
            if pause: pygame.mixer.pause()
            else: pygame.mixer.unpause()
            return 'paused' if pause else 'resumed'
        except Exception as e: return f'failed ({e})'

    def enter(s, q, led_set):
        """Called after the frame that reached pure black has been handed to the sender thread."""
        t_end = time.perf_counter() + 0.5                # wait until that black frame is out on the LCD
        while not q.empty() and time.perf_counter() < t_end: time.sleep(0.005)
        time.sleep(BLACK_SETTLE_S)
        s._black_frame()
        bl = s._backlight(0)
        s._led_off(led_set)
        au = s._audio(True)
        s.idle = True; s.since = time.perf_counter(); s.loops = 0
        s.log(f'lid: closed and fully dark -> idle (backlight off: {bl}, LED off, audio {au}); listening only for the lid to open')

    def wait(s, pico, taps, deadline=None):
        """One idle iteration. Returns 'open' when the lid opened, 'stop' at --seconds deadline, else None."""
        s.loops += 1
        now = time.perf_counter()
        if deadline and now > deadline: return 'stop'
        opened = False
        for ev in pico.poll(now):
            if ev[0] == 'lid' and ev[1] == 'open': opened = True
            # every other event (knob turns / presses / releases, lid closed repeats) is ignored
        try:
            while not taps.empty(): taps.get()          # HAT button taps are ignored too
        except Exception: pass
        if opened: return 'open'
        time.sleep(IDLE_POLL_S)
        return None

    def wake(s, st):
        au = s._audio(False)
        bl = s._backlight(100)                          # panel holds the black frame: no flash
        s.idle = False
        st.lid_set(True)
        s.log(f'lid: open -> wake after {time.perf_counter() - s.since:.1f}s idle ({s.loops} idle polls; audio {au}, backlight on: {bl}); sunrise')
