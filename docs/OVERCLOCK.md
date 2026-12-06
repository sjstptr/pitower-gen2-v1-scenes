# OVERCLOCK

A vertical shooter set inside the PiTower. You fly the SPARK through five stages of the machine,
each with a mid-boss and a boss, and the case LEDs react to everything that happens. It's made for the
case's 240x320 front screen, and it also runs on a PC in a window.

![OVERCLOCK: twelve moments from one run, from the motherboard to the CPU die](images/overclock-showcase.png)

All of the art is drawn in code and all of the sound and music is synthesized in code, so the game
has no image or audio files. It's plain Python with pygame and numpy.

## Controls

| Action | Xbox-style pad | PlayStation pad | Keyboard (PC) |
|---|---|---|---|
| Move | left stick or d-pad | left stick or d-pad | arrows or WASD |
| Fire | A | Cross | Z, J or Space |
| Bomb | B | Circle | X or K |
| Overclock | Y or X | Triangle or Square | C or L |
| Focus (slow move, tight fire) | LB, RB or right trigger | L1, R1 or R2 | Shift |
| Pause / confirm | Start | Start | Enter or P |
| Back | Back / View | Select / Share | Esc or Backspace |

Pads that number their buttons some other way can be set up in **OPTIONS > CONTROLLER SET UP**.
OPTIONS also has music and sound volume, AUTO FIRE, SCREEN SHAKE and, on a PC, LED PREVIEW.

## How it plays

- **Weapons.** You start with PULSE. Weapon pods float down showing a letter that cycles
  **P**ULSE → **S**CATTER → **R**AIL → **M**ISSILES (SWARM). Grab the letter you already have to level it
  up (to 4); grab another to switch. Losing a life costs a level.
  - PULSE: a steady forward stream that fans wider as it levels.
  - SCATTER: a shotgun spread. Hold focus to choke it into a long-reach slug.
  - RAIL: an instant bolt of light that pierces everything in its line.
  - SWARM: homing missiles. Hold focus to load a volley, let go to launch it.
- **Bomb (BSOD).** Fakes a crash screen and turns every bullet on screen into score bits. You're
  invulnerable for a moment. You start with 3.
- **Graze.** Skim close past bullets without getting hit for points and overclock charge.
- **Overclock.** When the OC bar is full, trigger it: faster fire, harder hits and double score
  for a while.
- **Chain.** Kill quickly, one after another, to push your score multiplier up to x8.
- **Chips.** After each boss you solder one of three random chips onto your ship: fire rate,
  damage, speed, magnet, longer overclock, an extra bomb slot, a shield, a wingman drone, piercing
  shots, a graze sensor, scavenger, crits, a watchdog that bombs for you, a lucky pin, or a spare life.
- **Lives.** An extra life at 400,000, then at 1,000,000, then every million. Mid-bosses can drop
  lives, bombs and pods.
- **Difficulty.** EASY (5 lives, slower bullets), NORMAL, and HARD (faster, denser, revenge bullets,
  1.6x score). Beat the last boss and you can carry on into a harder second loop.
- **Practice.** Once you've reached a stage, PRACTICE lets you start there.
- Leave the title screen alone for 25 seconds and a demo plays itself.

## Stages

1. BOOT SECTOR (the motherboard)
2. MEMORY LANE (the RAM banks)
3. PACKET STORM (the network bus)
4. THERMAL ZONE (the cooling loop)
5. THE CORE (the CPU die)

A loop takes about 8 to 9 minutes if you don't die.

## On the PiTower

After `sudo ./install.sh` OVERCLOCK is the last scene in the cycle. With nobody playing, its title
screen runs the demo.

- Press **Start** on a gamepad plugged into the Pi to jump into the game from any other scene, or
  **Select** to pick it (or anything else) in the launcher. **EXIT GAME** on the title menu goes back
  to the scene you came from, and **LAUNCHER** opens the launcher. `screen-style overclock` works too.
- Any gamepad the Pi recognises works. Tested with a PlayStation-style pad through a USB adapter; the
  PlayStation and Xbox layouts above are picked automatically from the pad's name.
- It runs at 30 frames a second on the case screen (the game itself still updates 60 times a second)
  and uses about an eighth of one core of a Raspberry Pi 5.
- The case has no speaker of its own. Sound goes to whatever the Pi's desktop is using: HDMI, a USB
  or Bluetooth speaker, or headphones. If a video plays with sound on the Pi's desktop, OVERCLOCK
  will too. Bluetooth makes the sound trail the picture by a fraction of a second.
- After 90 seconds of nobody touching the pad on the title screen or demo, the game goes quiet; any
  button brings the sound back. Switching to another scene stops its sound.
- Scores and settings are kept in `/var/lib/pitower-screen/overclock.json`, separate from any PC copy.
- Debugging aid: `touch /var/lib/pitower-screen/overclock-snap` saves the next frame as
  `/var/lib/pitower-screen/overclock-snap.png`.

## On a PC

Python 3.9 or newer, with pygame 2.1.2 or newer and numpy. From the repository folder, on Windows:

```
python -m venv .venv
.venv\Scripts\activate
pip install -r pc/requirements.txt
python pc/play_overclock.pyw
```

On macOS or Linux:

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r pc/requirements.txt
python pc/play_overclock.pyw
```

On Windows, double-clicking `pc/play_overclock.pyw` also works once pygame and numpy are installed for
the Python that opens `.pyw` files.

- **F11** (or Alt+Enter) toggles fullscreen, **F12** saves a screenshot to `pc/screenshots/`, **M** mutes
  the music.
- The thin strip on the right of the window previews the case's 35 LEDs: what they'd be doing on a
  PiTower right now.
- Scores and settings are kept in `pc/save/overclock.json`.
- A USB or Bluetooth gamepad works as soon as it's connected; the keyboard always works too.

The game sticks to what pygame 2.1.2 offers, the version in Raspberry Pi OS (Debian bookworm), so the
same code runs on the case and on a PC.
