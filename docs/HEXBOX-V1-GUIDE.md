# Hexbox v1 Product Guide

*Four worlds, three knobs, one focus timer*

![The four Hexbox worlds](../assets/worlds-overview.png)

## Welcome to your Hexbox

Hexbox is a small handmade box of calm, glowing worlds. Turn its three knobs to wander through a world's story and shape its soundscape, run a quiet focus timer, and set the volume. Close the lid and the box settles down to sleep.

Every world runs on the same simple controls, and everything on screen moves slowly and smoothly, with no flashes or flicker.

## Quick start: power

1. **Power on.** Slide the PiSugar 2 battery switch to ON. A solid blue light glows near the switch. Hexbox starts by itself and opens in Crystal Galaxy after about 25 to 30 seconds.
2. **Charge, or play plugged in.** Plug a micro-USB cable into the PiSugar 2's charging port. Its four blue LEDs show the charge level and stay solid once it's full. You can also run Hexbox straight from USB power.
3. **Power off.** Slide the PiSugar 2 switch to OFF. Hexbox has no shutdown button, and everyday play doesn't keep writing to the memory card, so switching off is fine for normal use. When you're tinkering with the software, shut it down cleanly first with `sudo shutdown -h now`.

> **Speaker:** Keep the Whisplay HAT's internal speaker switch ON. If Hexbox is silent, check that switch before anything else.

## The three knobs

A click is a short press, released in under 0.8 seconds. A hold is 0.8 seconds or longer.

| Knob | Turn | Click | Hold |
|---|---|---|---|
| **Knob 1 · Story** | Scrubs the world's story and crossfades its soundscape and colors | Next world | Nothing |
| **Knob 2 · Timer** | Picks the focus length while the timer is idle | Start / pause | Reset the timer (0.8 s) |
| **Knob 3 · Volume** | Volume up or down, smoothly | Mute / unmute | Nothing |

- **Knob 1 · Story and worlds.** Turning moves through the world's story, and the same position crossfades its two sound beds, sweeps its colors through three palettes, and wakes the glow, motion and sound from rest. Click it to fade to the next world (the switch happens as you let go, with no sound). Holding it does nothing extra: a long press switches once, when you let go. A click right after turning Knob 1 is ignored.
- **Knob 2 · Focus timer.** While the timer is idle, each click of the turn picks 5, 10, 15, 20, 25, 30, 45 or 60 minutes. It starts at 25. Turning never starts the timer. Click to start, click again to pause, and click to resume. Hold for 0.8 seconds to reset: the timer stops, goes back to the start, and the length can be changed again. Once the timer has started, turning Knob 2 is locked until you reset.
- **Knob 3 · Volume and mute.** Turn for smooth volume, from silence up to a safe ceiling. It starts at about 55%, so there's room to go up or down. Click to mute, and click again to unmute at the volume you had. Turning it up while muted also unmutes. Holding Knob 3 does nothing.

The timer and volume carry over when you change worlds. In the last 3 seconds of a focus session the sound fades smoothly to silence, and a calm glow marks the finish. The timer then returns straight to idle with an empty ring, ready for the next session (no automatic break). It stays silent until you use a knob, then the sound eases back to your volume; an explicit Knob 3 mute stays muted.

![Hexbox round overlays, MUTED pill and PAUSED pill](../assets/ui-overlays.png)

## The four worlds

Click Knob 1 to move to the next world. After the fourth, it loops back to the first. Hexbox always opens in Crystal Galaxy.

1. **Crystal Galaxy.** A glowing crystal rests at the start. As the story moves on, it draws into a wireframe mesh ball, then opens out into a galaxy.
2. **Snake Wine.** A viper rests coiled in a jar of amber wine. It wakes and rises as the view glides in close, circles the glowing center, closes into an Ouroboros ring, and settles back into the jar.
3. **UFO.** Glowing lines of code bend into a flying saucer, which lifts off and climbs into deep space above a curved planet.
4. **The Uncomfortable Giant Couch.** A tiny person tries to get comfortable on a giant purple velvet couch: sitting politely, slouching, rolling down the tiers, sprawling in the crimson pit, then climbing back up to start again.

Every world is one full circle. Turning Knob 1, or letting a focus timer run, moves the story and its colors smoothly through each stage and back to the start, with a matching 4-stage soundscape.

![UFO story cycle: Code, Morph, Liftoff, Space, and back to Code](../assets/cycle-ufo.png)

![Story cycles for Crystal Galaxy, Snake Wine, and The Uncomfortable Giant Couch](../assets/world-cycles.png)

## Reading the screen

- **Minutes left.** The large number at the bottom shows the minutes left in the focus session.
- **Timer ring.** Around the edge of the world, the part already elapsed is drawn in gold and the part remaining stays in the world's background color.
- **Paused: gold `❚❚ PAUSED` pill.** When the timer is paused, a gold `❚❚ PAUSED` pill sits to the left of the minutes, and the gold timer ring and the digits dim softly to about half brightness until you resume.
- **Muted: coral `MUTED` pill.** While muted, a coral `MUTED` pill with a crossed-out speaker stays to the right of the minutes.
- **Round overlay cards.** Turning Knob 3 brings up a round translucent card in the middle of the screen with a speaker, a big gold percentage and a gold arc around the rim. Turning Knob 2 while the timer is idle shows the chosen length and its preset dots, and turning it mid-run shows `LOCKED` with a reminder to hold Knob 2 to reset. Clicking mute shows the volume card at 0%. Each card fades in quickly and fades away by itself about a second after you stop.
- **No scene names.** Switching worlds is a smooth fade with no name label.

## The lid and the side button

- **Close the lid to settle down.** A magnet in the lid tells Hexbox when it's closed. In all four worlds, including UFO, closing the lid smoothly fades the screen, the sound and the small color LED all the way to pure black over about 1.5 seconds.
- **While the lid is shut, nothing happens except listening for it to open.** Once the fade reaches black, the screen's backlight switches off, the color LED goes dark and the sound stops completely. The animation, the story and the focus timer all pause, and turning or clicking the knobs or pressing the side button does nothing. Hexbox just waits quietly for the lid to open, which saves battery.
- **Open the lid for a sunrise.** Opening the lid wakes Hexbox right away: the backlight comes back on while the screen is still black, so there's no flash, the sound resumes, and the world returns like a slow sunrise over about 4 seconds, with a soft note. The story and timer carry on from where they paused. If you open the lid again before the closing fade has finished, the fade smoothly turns around and brightens back up. Closing the lid doesn't reset the timer, and it doesn't turn Hexbox off.
- **The button on the Whisplay HAT.** A quick tap sends a small visitor through the world, with a soft bell or chime. Holding it for half a second or more gently folds the story back to its resting start over about 4 seconds, without changing the timer or Knob 1.

## Under the hood: final v1 wiring and pinout

Open this section if you ever need to check or repair the wiring. Always unplug power before touching a wire.

### Hardware

- **Raspberry Pi Zero 2 W.** Runs Hexbox on Debian 13 (Trixie) Lite. The `hexbox` service starts it automatically at boot.
- **PiSugar Whisplay HAT.** 240 × 280 LCD, internal WM8960 speaker, RGB LED and a side button. It sits on top of the Pi.
- **PiSugar 2, 1200 mAh.** Mounted under the Pi. It has its own power switch and charging port, and connects through spring pins that touch the Pi's pins 2, 4 and 6.
- **Raspberry Pi Pico H.** Reads the three knobs and the lid switch, and sends each event to the Pi over a USB cable plugged into the Pi's USB data port.

### Wiring diagrams

- `../wiring/pico-wiring-detailed.png`: all three knobs and the lid switch wired to the Pico H. The knob labels on this diagram are from an earlier design; the pins are the final v1 wiring.
- `../wiring/lid-magnet-wiring.png`: the lid magnet reed switch, just two wires to the Pico H.

![Hexbox: all 3 knobs and the lid switch to the Pico H](../wiring/pico-wiring-detailed.png)

![Hexbox: Lid Magnet (Reed Switch) Wiring](../wiring/lid-magnet-wiring.png)

### Pinout

| Part | Leg | Pico pin | Pin no. |
|---|---|---|---|
| Knob 1 | A | GP0 | 1 |
| Knob 1 | B | GP1 | 2 |
| Knob 1 | SW1 | GP2 | 4 |
| Knob 1 | C | GND | 3 |
| Knob 1 | SW2 | GND | 8 |
| Knob 2 | A | GP3 | 5 |
| Knob 2 | B | GP4 | 6 |
| Knob 2 | SW1 | GP5 | 7 |
| Knob 2 | C | GND | 13 |
| Knob 2 | SW2 | GND | 18 |
| Knob 3 | A | GP6 | 9 |
| Knob 3 | B | GP7 | 10 |
| Knob 3 | SW1 | GP8 | 11 |
| Knob 3 | C | GND | 23 |
| Knob 3 | SW2 | GND | 28 |
| Lid reed switch | Either leg | GP12 | 16 |
| Lid reed switch | Other leg | GND | 38 |

- The knobs are bare, with no power wire. They use the Pico's built-in pull-up resistors, so nothing connects to 3V3, VBUS or VSYS. Never use 5 V.
- Each black ground wire goes straight to its own Pico GND pin.
- The reed switch has no polarity: either leg can go to GP12 or GND.
- **GP15 (pin 20) is left empty.** It's reserved for lid lighting in a future v2.
- GP9, GP10 and GP11 are left empty.
- Keep the speaker 1 to 2 inches away from the reed switch, so the speaker's magnet can't trip it.

See also: [User Guide](USER-GUIDE.md) · [Dev access: how to update and modify](DEV-ACCESS.md)

## Troubleshooting and care

- **Nothing on screen after power on.** Give it a full 30 seconds. If it's still dark, check the battery is charged, or plug in USB power.
- **Hexbox runs on USB but not on battery.** The battery's spring pins may not be touching the Pi. With everything off, reseat the PiSugar 2 and make sure its corner screws are snug.
- **No sound.** Check that Knob 3 isn't turned all the way down or muted (look for the coral MUTED pill), and that the internal speaker switch is ON.
- **A knob doesn't respond.** A press that comes right after turning the same knob can be ignored for a moment. Wait a beat and press again. If a knob turns the wrong way, its two turn wires are swapped.
- **The timer length won't change.** The length is locked once the timer has started. Hold Knob 2 for 0.8 seconds to reset, then turn it.
- **The screen goes dark or dim with the lid open.** Make sure the lid magnet isn't sitting near the reed switch, for example if the lid is resting against the box.
- **Care.** Keep Hexbox dry and away from heat. Don't pull wires by their leads, and unplug power before opening the box.

---

*Hexbox v1 · Handmade with care*
