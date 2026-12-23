# Hexbox knobs: Raspberry Pi Pico H (RP2040) running CircuitPython.
# 3-knob version (Dec 15, 2026): knobs 1-3 and the lid switch. Knob 4 is gone.
#
# Wiring for BARE EC11 knobs (no module board, no VCC wire):
#   Knob 1: A (CLK) -> GP0, B (DT) -> GP1, C (common, middle leg) -> GND (pin 3)
#           SW1 (one press leg) -> GP2, SW2 (other press leg) -> GND (pin 8)
#   Knob 2: A -> GP3, B -> GP4, C -> GND (pin 13);  SW1 -> GP5, SW2 -> GND (pin 18)
#   Knob 3: A -> GP6, B -> GP7, C -> GND (pin 23);  SW1 -> GP8, SW2 -> GND (pin 28)
#   Lid reed switch: GP12 to GND (pin 38)
#   Lid LED (bench test, Dec 20, 2026): long leg (+) -> GP15 (pin 20),
#           short leg (-) / flat edge -> AGND (pin 33). No resistor for the quick
#           dimmed bench test only, so brightness is capped at 35% PWM.
#           Smoothly fades on when the lid opens, off when the lid closes.
# The Pico's internal pull-up resistors are used, so no 5V or 3V3 wire is needed.
# Knobs or the lid that are not wired yet are fine: their pins sit high on the
# pull-ups and simply send nothing.
#
# Output: plain text over USB serial, one event per line (same protocol as before), e.g.
#   HEXBOX KNOBS READY fw=2 knobs=3 lid=on
#   KNOB1 TURN +1 pos=1
#   KNOB1 TURN -1 pos=0
#   KNOB1 PRESS
#   KNOB1 RELEASE
#   LID OPEN
#   LID CLOSED
# The onboard LED gives a short blink on every event, so you can see it work
# without a serial monitor.
#
# If a knob counts backwards, swap its two turn pins in KNOBS below
# (put the DT pin first), or flip the sign on the Pi side.

import time
import board
import digitalio
import rotaryio
import keypad
import pwmio

FW = 2

# name, CLK pin (A), DT pin (B), switch pin (SW1)
KNOBS = [
    ("KNOB1", board.GP0, board.GP1, board.GP2),
    ("KNOB2", board.GP3, board.GP4, board.GP5),
    ("KNOB3", board.GP6, board.GP7, board.GP8),
]

# Lid reed switch: GP12 to GND. Reports LID OPEN / LID CLOSED.
LID_PIN = board.GP12

# Most EC11 knobs give 4 quadrature counts per click (detent). If your knob has
# no clicks and turns smoothly, try 2.
DIVISOR = 4

LED_BLINK_S = 0.06  # how long the LED stays lit after an event

# Lid LED on GP15 (pin 20). 2 kHz PWM = no visible flicker.
LID_LED_PIN = board.GP15
LID_LED_FREQ = 2000
LID_LED_MAX_DUTY = int(65535 * 0.35)  # 22937: cap at 35% (bench test, no resistor)
LID_LED_FADE_ON_S = 0.6   # lid opens: fade up to max
LID_LED_FADE_OFF_S = 0.4  # lid closes: fade down to off


class LidLed:
    """Non-blocking smooth fade for the lid LED, driven by the lid state."""

    def __init__(self):
        self.pwm = pwmio.PWMOut(LID_LED_PIN, frequency=LID_LED_FREQ, duty_cycle=0)
        self.level = 0.0        # current brightness, 0.0 .. 1.0 (of the 35% cap)
        self.start_level = 0.0
        self.target = 0.0
        self.started = 0.0
        self.duration = 0.0
        self.fading = False

    def set_open(self, is_open, now):
        target = 1.0 if is_open else 0.0
        if target == self.target and (self.fading or self.level == target):
            return
        # Start from wherever the brightness is right now, so reversals stay smooth.
        self.start_level = self.level
        self.target = target
        self.started = now
        self.duration = LID_LED_FADE_ON_S if is_open else LID_LED_FADE_OFF_S
        self.fading = True

    def update(self, now):
        if not self.fading:
            return
        t = (now - self.started) / self.duration if self.duration > 0 else 1.0
        if t >= 1.0:
            self.level = self.target
            self.fading = False
        else:
            if t < 0.0:
                t = 0.0
            ease = t * t * (3.0 - 2.0 * t)  # smoothstep: gentle start and finish
            self.level = self.start_level + (self.target - self.start_level) * ease
        self.pwm.duty_cycle = int(LID_LED_MAX_DUTY * self.level)


class Led:
    def __init__(self):
        self.pin = digitalio.DigitalInOut(board.LED)
        self.pin.direction = digitalio.Direction.OUTPUT
        self.off_at = None

    def blink(self):
        self.pin.value = True
        self.off_at = time.monotonic() + LED_BLINK_S

    def update(self):
        if self.off_at is not None and time.monotonic() >= self.off_at:
            self.pin.value = False
            self.off_at = None


def main():
    led = Led()
    lid_led = LidLed()

    # Read the lid's starting state before keypad takes over GP12, so the LED
    # starts correctly (fades up if the lid is already open at power-on).
    lid_is_open = True
    if "LID_PIN" in globals():
        probe = digitalio.DigitalInOut(LID_PIN)
        probe.direction = digitalio.Direction.INPUT
        probe.pull = digitalio.Pull.UP
        lid_is_open = probe.value  # low = magnet near = closed
        probe.deinit()
    lid_led.set_open(lid_is_open, time.monotonic())

    encoders = []
    for name, clk, dt, sw in KNOBS:
        enc = rotaryio.IncrementalEncoder(clk, dt, divisor=DIVISOR)
        encoders.append([name, enc, enc.position])

    switch_pins = [sw for _, _, _, sw in KNOBS]
    # value_when_pressed=False + pull=True: internal pull-up, pressed = connected to GND.
    keys = keypad.Keys(tuple(switch_pins), value_when_pressed=False, pull=True)

    lid = None
    if "LID_PIN" in globals():
        lid = keypad.Keys((LID_PIN,), value_when_pressed=False, pull=True)

    print("HEXBOX KNOBS READY fw=%d knobs=%d lid=%s" % (FW, len(KNOBS), "on" if lid else "off"))

    while True:
        # Turning
        for item in encoders:
            name, enc, last = item
            pos = enc.position
            if pos != last:
                delta = pos - last
                item[2] = pos
                print("%s TURN %+d pos=%d" % (name, delta, pos))
                led.blink()

        # Pressing
        event = keys.events.get()
        while event is not None:
            name = KNOBS[event.key_number][0]
            if event.pressed:
                print("%s PRESS" % name)
            elif event.released:
                print("%s RELEASE" % name)
            led.blink()
            event = keys.events.get()

        # Lid
        if lid is not None:
            lev = lid.events.get()
            while lev is not None:
                # Reed switch closes (pin pulled to GND) when the lid magnet is near.
                print("LID CLOSED" if lev.pressed else "LID OPEN")
                lid_led.set_open(not lev.pressed, time.monotonic())
                led.blink()
                lev = lid.events.get()

        led.update()
        lid_led.update(time.monotonic())
        time.sleep(0.002)


main()
