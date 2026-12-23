# Hexbox v1: Dev Access, Updating, and Modifying

This guide is for anyone who wants to connect to Hexbox and change it themselves. You don't need anything pushed from somewhere else: everything can be done locally, from your own computer.

> Before you start: switch Hexbox off with the PiSugar 2 switch whenever you take out the microSD card, and shut it down cleanly with `sudo shutdown -h now` before switching off if it has been running your changes.

## 1. Connect to Hexbox

### Option A · Over your home Wi-Fi (easiest)

Once the Pi knows your Wi-Fi network, any computer on the same network can reach it by name:

```sh
ssh pi@achieve-hexellence.local
```

To copy files to or from the Pi, use `scp` from your computer:

```sh
scp ufo.py pi@achieve-hexellence.local:/home/pi/hexbox/
scp pi@achieve-hexellence.local:/home/pi/hexbox/galaxy.py ./galaxy-from-pi.py
```

**Adding your Wi-Fi network.** Pick whichever is easiest for you:

1. **With a keyboard and monitor on the Pi** (a USB hub plus a mini-HDMI adapter):
   ```sh
   sudo nmtui
   ```
   Choose **Activate a connection**, pick your network, type the password, then quit. Check with `nmcli connection show`.

2. **From the microSD card, no keyboard needed.** Raspberry Pi OS (Bookworm and newer) can import a Wi-Fi network from a file on the boot partition the first time it boots.
   1. Switch Hexbox off and take out the microSD card.
   2. Put it in your computer. The partition named `bootfs` opens on Windows, macOS, and Linux.
   3. Create a file named `network-config` in `bootfs` with your network details:
      ```yaml
      network:
        version: 2
        wifis:
          wlan0:
            dhcp4: true
            regulatory-domain: "US"
            access-points:
              "<your-wifi-name>":
                password: "<your-wifi-password>"
      ```
   4. Eject the card safely, put it back in the Pi, and power on. Give it a minute, then try `ssh pi@achieve-hexellence.local`.

   If that file isn't picked up on your Pi's OS version, use option 3.
   Keep your Wi-Fi password private: delete `network-config` from the card afterwards if you like, and never commit it to this repository.

3. **Add it directly on the Pi once you have any shell** (for example through Option B):
   ```sh
   sudo nmcli device wifi connect "<your-wifi-name>" password "<your-wifi-password>"
   ```

### Option B · Without Wi-Fi: microSD card or a direct USB cable

**microSD card.** Switch Hexbox off and take out the card.
- The **boot partition** (`bootfs`) is readable on any computer. Use it for `network-config` as above, or to leave files for the Pi.
- The **main Linux partition** holds `/home/pi/hexbox/`, but it uses a Linux (ext4) filesystem that Windows and macOS can't open without extra software. A Linux computer can read it directly. On Windows or macOS, it's simpler to use Wi-Fi (Option A) or the USB cable below.

**Direct USB cable.** The Pi Zero 2 W can act as a tiny network adapter over its USB **data** port, so a single USB cable to your computer gives you SSH with no Wi-Fi. Hexbox v1 normally boots with this turned off, so you switch it on once:
1. Switch off, take out the microSD card, and open `bootfs` on your computer.
2. Back up the two boot files first: copy `config.txt` to `config.txt.bak` and `cmdline.txt` to `cmdline.txt.bak`.
3. In `config.txt`, add this line at the end:
   ```
   dtoverlay=dwc2
   ```
4. In `cmdline.txt` (keep it all on one line), add `modules-load=dwc2,g_ether` right after `rootwait`.
5. Eject, put the card back, and connect a USB cable from the Pi's **USB** data port (not the PiSugar charging port) to your computer. Power on and wait about a minute.
6. Connect with `ssh pi@achieve-hexellence.local`.

When you're done, restore `config.txt.bak` and `cmdline.txt.bak` so the Pi boots exactly as before.

## 2. Project layout

Everything Hexbox runs lives in `/home/pi/hexbox/` on the Pi.

| File | What it controls |
|---|---|
| `galaxy.py` | **Crystal Galaxy**: crystal → vibrating crystal → mesh ball → galaxy → back to crystal |
| `snakewine.py` | **Snake Wine**: coiled in amber → rising → circling → Ouroboros → back to the jar |
| `ufo.py` | **UFO**: code → morph → liftoff → space → warp back to code |
| `couch.py` | **The Uncomfortable Giant Couch**: sitting pretty → slouch → rolling → total defeat → climb back |
| `soundscape.py` | All four 4-stage soundscapes, and the Knob 1 flourish and timer-end chime sounds |
| `cues.py` | Soft visual glow for the Knob 1 flourish and the timer finish |
| `knobux.py` | Knob behavior shared by all worlds, the round overlay cards, and the MUTED and PAUSED pills |
| `lididle.py` | Lid closed sleep and lid open sunrise |
| `shapeshifter.py` | Shared drawing helpers, screen size, and fonts |
| `crystal.py`, `heart.py`, `app.py` | Crystal drawing pieces, an earlier heart scene, and the launcher and shared colors |
| `SpaceGrotesk-520.ttf` | The font used on screen |
| `pico/code.py` | CircuitPython program on the Pico H that reads the 3 knobs and the lid switch |
| `systemd/hexbox.service` | Starts Hexbox at boot: `/usr/bin/python3 /home/pi/hexbox/app.py --audio --vol 0.3` |
| `sndcache/` | Sound files Hexbox builds and saves on first run (safe to delete; they rebuild automatically) |

Logs: each world writes `~/hexbox/<world>.log` (for example `~/hexbox/ufo.log`). The service log is `journalctl -u hexbox.service -b`.

## 3. Tweak a soundscape

1. Connect (Option A or B) and back up:
   ```sh
   cd ~/hexbox
   cp soundscape.py soundscape.py.bak-$(date +%Y%m%d-%H%M%S)
   ```
2. Edit it:
   ```sh
   nano soundscape.py
   ```
   Each world has four stage functions, such as `galaxy_stage0_crystal`, `galaxy_stage1_mesh`, `galaxy_stage2_galaxy`, and `galaxy_stage3_reform`. They set the chords, notes, and tone for that stage. Small changes to note choices, volume, or tone are the safest place to start.
3. Check it compiles:
   ```sh
   python3 -m py_compile soundscape.py
   ```
4. Clear the saved sound cache so the new sounds are built, then restart:
   ```sh
   rm -rf ~/hexbox/sndcache
   sudo systemctl restart hexbox.service
   ```
   The first start after clearing the cache takes a little longer while the sounds are built.
5. Listen. If you don't like it, copy the backup back and restart:
   ```sh
   cp soundscape.py.bak-YYYYMMDD-HHMMSS soundscape.py
   rm -rf ~/hexbox/sndcache
   sudo systemctl restart hexbox.service
   ```

## 4. Tweak or add a world

- **Tweak a world.** Back up its file, edit it, compile-check it, and restart:
  ```sh
  cd ~/hexbox
  cp ufo.py ufo.py.bak-$(date +%Y%m%d-%H%M%S)
  nano ufo.py
  python3 -m py_compile ufo.py
  sudo systemctl restart hexbox.service
  ```
  Colors for each world live near the top of its file in `PAL_HEX`. Changing those colors is an easy first experiment.
- **Add your own world.** Copy the world closest to your idea, for example `cp couch.py myworld.py`, and reshape its story and colors. Then add it to the world order in `app.py` (search for `NEXT = `, which lists galaxy, snakewine, ufo, couch) and to the mode choices and launcher in `app.py`, and have your world return the name of the next one, so holding Knob 1 still loops through every world. Give the new world its own soundscape stages in `soundscape.py`.
- **Change the knobs or overlays.** Edit `knobux.py`. All four worlds share it, so one change applies everywhere.
- **Change the Pico.** `pico/code.py` runs on the Pico H. To update it, plug the Pico into a computer while holding BOOTSEL only if CircuitPython needs reinstalling; otherwise copy the edited `code.py` onto the `CIRCUITPY` drive.

## 5. Check that it worked

```sh
systemctl status hexbox.service --no-pager
journalctl -u hexbox.service -b --no-pager | tail -n 40
tail -n 40 ~/hexbox/galaxy.log
```

A healthy start shows the service as `active (running)` and the world's log shows its sound ready.

## 6. Safe guardrails

- **Back up before every change**, and change one thing at a time.
- **Don't touch `whisplay-soundcard-warmup.service`** or the speaker mixer level (60). The volume knob already controls loudness up to a safe ceiling.
- **Keep it smooth.** The screen is 240 × 280 and runs at 30 frames per second. Avoid heavy work in the drawing loop, and keep visuals slow and liquid, with no flashing, strobing, fast flicker, or grain.
- **Keep the repository clean.** Don't commit passwords, Wi-Fi details, keys, `sndcache/`, or log files.
- **Local git only** if you use version control here: stage changes with `git add`, and commit when you're happy with them.
