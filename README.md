# PiTower Gen2 Scenes

New looks for the front screen and case LEDs of Elecrow's **PiTower Gen2** Raspberry Pi case, plus
six games you play on that little 240x320 screen with a gamepad: **OVERCLOCK**, a full vertical
shooter; its sequel **OVERCLOCK: THIRD DIMENSION**, a neon wireframe tunnel shooter for twin sticks;
**OVERCLOCK: CACHE PRIZES**, a two-player twin-stick arena shooter on a TV game show;
**OVERCLOCK: ROOT ACCESS**, an isometric action RPG with procedural dungeons and loot;
**OVERCLOCK: DEFRAGGED**, a falling-block puzzler on a disk defragmenter's map, for one or two; and
**OVERCLOCK: FRONT SIDE BUST**, a side-scrolling run-and-gun with vehicles and drop-in co-op.

<p align="center">
  <img src="docs/images/overclock-gameplay.gif" width="480" alt="OVERCLOCK on the front screen: dodging a boss's bullet fans, then a bomb">
</p>

Every scene drives the screen and the 35 case LEDs together, so the lights match what's on the
screen. A launcher picks what's showing: on the case itself with a gamepad, or from a window on the
Pi's desktop or your PC. Once the case is out of sight, **PiTower Monitor** keeps an eye on it from
your PC's desktop. Elecrow's own stats panel stays available as the **info** scene, and nothing of
Elecrow's is changed: `sudo ./uninstall.sh` puts the case back exactly as it was.

## The scenes

| christmas | matrix | aurora | swirl |
|:---:|:---:|:---:|:---:|
| <img src="docs/images/scene-christmas.png" width="200" alt="christmas scene"> | <img src="docs/images/scene-matrix.png" width="200" alt="matrix scene"> | <img src="docs/images/scene-aurora.png" width="200" alt="aurora scene"> | <img src="docs/images/scene-swirl.png" width="200" alt="swirl scene"> |
| Elecrow's stats plus Wi-Fi, network, SSD, uptime and a Christmas countdown, under twinkling lights and snow. The LEDs twinkle like old coloured bulbs, in step with the lights on screen. | Falling green code. Green rain and flicker run along the LEDs. | Northern lights over a snowy treeline. The LEDs carry the curtains' colours. | A full-spectrum colour swirl. The LEDs show the colours on a ring round its centre. |

- **info**: Elecrow's stock stats panel and LED animations, unchanged.
- **overclock**, **overclock3d**, **cacheprizes**, **rootaccess**, **defragged** and **frontsidebust**: the
  games (below).
- **launcher**: all of the above as cards to pick from with a gamepad (see [Picking what's on the
  screen](#picking-whats-on-the-screen)).

## OVERCLOCK

A vertical shooter set inside the PiTower: five stages through the motherboard, RAM, network bus,
cooling loop and CPU, each with a mid-boss and a boss. Four weapons to level up, bombs that fake a
blue screen, grazing, an overclock meter, score chains, and a chip to solder onto your ship after
every boss. On the case LEDs, explosions burst at the matching spot along the strip, bombs flash
blue, overclock races orange, and during a boss fight the strip becomes the boss's health bar.

![Twelve moments from one run of OVERCLOCK](docs/images/overclock-showcase.png)

- Plug a gamepad into the Pi and press **Start** from any scene to play, or **Select** to open the
  launcher. **EXIT GAME** on the title menu goes back to the scene you were on.
- Xbox-style and PlayStation-style pads work as labelled; anything else can be remapped in the options.
- Sound plays through whatever the Pi's desktop uses, Bluetooth speakers included.
- Runs at a steady 30 frames a second on a Raspberry Pi 5, using about an eighth of one core.
- No image or sound files: all the art is drawn in code and all the music is synthesized.
- It runs on a PC too, in a window with a preview of the case LEDs. See [Playing on a PC](#playing-on-a-pc).

Controls, weapons, chips and everything else: **[docs/OVERCLOCK.md](docs/OVERCLOCK.md)**.

## OVERCLOCK: THIRD DIMENSION

<p align="center">
  <img src="docs/images/overclock3d-gameplay.gif" width="300" alt="THIRD DIMENSION: threading firewalls on the synthwave grid, then a swarm of missiles against the BUS MASTER">
</p>

The sequel dives into the graphics card: five glowing wireframe tunnels down the GPU's render
pipeline, from the PCIe lane to the shader core, each with a mid-boss and a boss. The left stick
flies the ship around the tunnel and the right stick throttles it forward and back. Collect five
weapons and flip between them with L1, barrel-roll through enemy fire with L2 (it recharges, and
chips add more rolls), thread the green gaps in the firewalls, and bomb with R2. On the case LEDs the
tunnel's rings stream along the strip and every barrel roll sweeps across it.

![Eight moments from THIRD DIMENSION's five stages](docs/images/overclock3d-showcase.png)

- Pick it in the [launcher](#picking-whats-on-the-screen), or `screen-style overclock3d`. Start on a pad
  opens whichever game you played last.
- 30 frames a second on a Raspberry Pi 5 too, with everything drawn as projected vector lines.
- On a PC it draws its lines at the window's resolution: `python pc/play_overclock3d.pyw`.

Controls, weapons, chips and stages: **[docs/OVERCLOCK3D.md](docs/OVERCLOCK3D.md)**.

## OVERCLOCK: CACHE PRIZES

<p align="center">
  <img src="docs/images/cacheprizes-gameplay.gif" width="300" alt="CACHE PRIZES: two contestants fighting a horde in a studio, grabbing prizes, then a bomb's test pattern">
</p>

The third game is a game show. You're a contestant on the PiTower's own TV show, hosted by a
TV-headed robot called HOST PROCESS: fight room by room through four rounds of studios while hordes
pour in through all four doors, grab the prizes that land on the floor before they blink out, pick
the next door (FIGHT, PRIZES, WEAPONS, DANGER for double points, or a VAULT that three keys open),
and take on a boss at the end of each round, up to the show's sponsor, the POP-UP KING. The left
stick moves and the right stick aims and fires; L2 dashes through danger, R2 cuts to a test-pattern
bomb. A second pad joins as 2P any time by pressing Start. On the case LEDs the studio's marquee
bulbs chase round the strip, prizes burst gold, and a bomb flashes the colour bars.

![Eight moments from CACHE PRIZES](docs/images/cacheprizes-showcase.png)

- Pick it in the [launcher](#picking-whats-on-the-screen), or `screen-style cacheprizes`.
- 30 frames a second on a Raspberry Pi 5, with up to 60 enemies on the floor.
- On a PC the mouse can aim too, and one pad plus the keyboard makes two players:
  `python pc/play_cacheprizes.pyw`.

Controls, rooms, weapons, chips and bosses: **[docs/CACHEPRIZES.md](docs/CACHEPRIZES.md)**.

## OVERCLOCK: ROOT ACCESS

<p align="center">
  <img src="docs/images/rootaccess-gameplay.gif" width="300" alt="ROOT ACCESS: the RAY TRACER holding a corridor against a horde with TRACE beams and a SUPERNOVA">
</p>

The fourth game is an isometric action RPG, and the one that works the Pi hardest. Play the RAY
TRACER, a caster who fights with light, or the OVERCLOCKER, a hammer-swinging brawler who runs on
HEAT and freezes crowds with LN2, down through procedurally generated floors of THE SWAP:
sleeping packs that wake together, champion and rare elites with powers like FIREWALLED and MORTAR,
caches that burst with loot, PATCH shrines, and THE OOM KILLER, a three-phase boss, waiting at the
bottom. Five skills per class, each with variants that unlock as you level; gear in four rarities, from STOCK
to GOLDEN SAMPLES that change how a skill works; GEAR and SKILLS screens with upgrade comparisons;
and four rings of difficulty to go deeper into. On the case LEDs, the strip is your life and power
(or HEAT), with flashes for novas, elites and golden drops.

![Eight moments from ROOT ACCESS](docs/images/rootaccess-showcase.png)

- Pick it in the [launcher](#picking-whats-on-the-screen), or `screen-style rootaccess`.
- 30 frames a second on a Raspberry Pi 5, with per-tile dynamic lighting, fog of war, bloom,
  thousands of particles and a hundred or more monsters awake.
- Version 0.3: two classes and one area so far. Each class's hero is saved between sessions.
- On a PC the mouse aims: `python pc/play_rootaccess.pyw`.

Controls, skills, loot, elites and the boss: **[docs/ROOTACCESS.md](docs/ROOTACCESS.md)**.

## OVERCLOCK: DEFRAGGED

<p align="center">
  <img src="docs/images/defragged-gameplay.gif" width="300" alt="DEFRAGGED: fragments stacking up in the cluster map, then a row clear that sets off a DEFRAG PASS x2">
</p>

The fifth game is a falling-block puzzler on an old disk defragmenter's cluster map. File fragments
of two to five clusters drop into the drive, coloured by the file they belong to. Fill a row and the
defragmenter reads it and writes it away. Then every loose chunk of one file drops into the gap, and
if that fills more rows it's a DEFRAG PASS x2, x3 and up. Line one file across most of a row for
CONTIGUOUS, swap a fragment for later, OVERCLOCK for double points, and run CHKDSK to wipe the
bottom rows when it gets tight. Play ENDLESS through the speeds from FLOPPY to REGISTERS, a CAMPAIGN
of messy drives that ends against THE FRAGMENTER, a 40-row BENCHMARK, or VERSUS, where your clears
land on the other drive as junk. On the case LEDs the strip fills up with your stack, row by row in
the files' colours.

![Eight moments from DEFRAGGED](docs/images/defragged-showcase.png)

- Pick it in the [launcher](#picking-whats-on-the-screen), or `screen-style defragged`.
- 30 frames a second on a Raspberry Pi 5, using about a tenth of each frame's time.
- VERSUS takes two pads, or one against the CPU at three levels.
- On a PC: `python pc/play_defragged.pyw`.

Controls, scoring, drives and the FRAGMENTER: **[docs/DEFRAGGED.md](docs/DEFRAGGED.md)**.

## OVERCLOCK: FRONT SIDE BUST

<p align="center">
  <img src="docs/images/frontsidebust-gameplay.gif" width="300" alt="FRONT SIDE BUST: a hostage freed, a BloatTank blown up, then VOLT climbs into BIG IRON and rolls into troopers behind sandbags">
</p>

The sixth game is a side-scrolling run-and-gun across five missions: the chipset jungle, a hijacked
data train racing along the front side bus, the heatsink desert, the coolant coast and, at the end,
the CPU itself. Run right and shoot everything. Grab lettered crates for heavier guns (a sweeping
machine gun, homing rockets, a flamethrower, a laser, a shotgun, chain lightning) and throw CAPS
grenades. Free the HUNG THREADS tied up in ribbon cable for presents, and climb into a tank, a
walking server rack or a hover bike. A boss waits at the end of every mission, from the gunship
ADWARE ONE to GENERAL PROTECTION FAULT in his blue-screen walker. A friend can join at any time with
Start on a second pad. On the case LEDs the strip is the battlefield seen edge on, flickering with
the gunfire, and a boss fight turns it into the boss's health bar.

![Eight moments from FRONT SIDE BUST](docs/images/frontsidebust-showcase.png)

- Pick it in the [launcher](#picking-whats-on-the-screen), or `screen-style frontsidebust`.
- 30 frames a second on a Raspberry Pi 5, using about a tenth of each frame's time.
- One player, or two with drop-in co-op. Continues are free.
- On a PC: `python pc/play_frontsidebust.pyw`.

Controls, weapons, vehicles and the missions: **[docs/FRONTSIDEBUST.md](docs/FRONTSIDEBUST.md)**.

## What you need

- An Elecrow **PiTower Gen2** case with its front screen, running **Elecrow's Raspberry Pi OS image**
  for the case. The scenes run on top of Elecrow's software (`/opt/pitower-gen2` and its
  `lcd_script` service), and the installer checks for it.
- Tested on a **Raspberry Pi 5** with Elecrow's Raspberry Pi OS (Debian 12 "bookworm") image.
- An internet connection during install, if any of the packages below are missing.
- For the games: a USB or Bluetooth gamepad, with two sticks and four shoulder buttons for THIRD
  DIMENSION, CACHE PRIZES and ROOT ACCESS (and a second pad for two players in CACHE PRIZES).
  DEFRAGGED needs only a d-pad and face buttons, and a second pad for VERSUS against a friend.
  FRONT SIDE BUST needs a d-pad and four face buttons, and a second pad for co-op. For
  sound: a speaker or headphones the Pi's desktop can play through.

## Install

On the Pi, in a terminal:

```
git clone https://github.com/sjstptr/pitower-gen2-v1-scenes.git
cd pitower-gen2-v1-scenes
sudo ./install.sh
```

The front screen switches over within a few seconds, still showing Elecrow's **info** panel. Pick a
scene with the launcher or `screen-style`: see [Picking what's on the screen](#picking-whats-on-the-screen).

To update later: `git pull` in the same folder, then `sudo ./install.sh` again. Your scene choice,
scores and settings are kept.

### What the installer does

- Installs any of these Debian packages that are missing: `python3-numpy python3-pil python3-psutil
  python3-pygame iw fonts-dejavu-core fonts-quicksand fonts-droid-fallback fonts-urw-base35`
  (Elecrow's image already has most of them).
- Copies the scenes to `/opt/pitower-screen`, and the `screen-style` and `pitower-stats` commands to
  `/usr/local/bin`.
- Adds **PiTower Launcher** to the desktop's menu (`/usr/share/applications/pitower-launcher.desktop`).
- Keeps the current scene, the games' scores and their settings in `/var/lib/pitower-screen`, owned by
  the desktop user so `screen-style` works without sudo.
- Adds a systemd override, `/etc/systemd/system/lcd_script.service.d/pitower-scenes.conf`, so Elecrow's
  `lcd_script` service runs the scenes instead of the stock panel script.
- Turns off Elecrow's `rgb_control` service, because the scenes drive the LEDs themselves. Scenes
  without LED effects of their own (like **info**) run Elecrow's stock LED animations instead.
- Adds a settings file, `/etc/default/pitower-screen`.

## Picking what's on the screen

![The case launcher: AURORA on the screen, then THIRD DIMENSION and CACHE PRIZES picked with the pad](docs/images/launcher-case.png)

**On the case.** Press **Select** on a gamepad (Back on Xbox-style pads) from any scene to open the
launcher: every game and scene as a card. Left and right go through them, up and down jump between the
games and the scenes, **Cross** or **Start** puts the card on the screen, and **Circle** or **Select**
goes back. Rest on a scene's card for a moment and it comes alive, LEDs and all. Each game's title
menu has a **LAUNCHER** line too, and **Start** from any scene still jumps straight into the game you
played last.

![PiTower Launcher on a PC, with AURORA on the case](docs/images/launcher-desktop.png)

**From a desktop.** **PiTower Launcher** shows the same cards in a window: click one and the case
switches to it. On the Pi it's in the desktop's menu under Accessories (or run
`python3 /opt/pitower-screen/pitower_launcher.py`). On another computer, run `python pc/launcher.pyw`
from this folder, with pygame installed as in [Playing on a PC](#playing-on-a-pc). There it switches the
case over SSH, and each game's card gets a **THIS PC** button that plays the game in a window on that
computer. It needs an SSH key the Pi accepts: see [The launcher over SSH](#the-launcher-over-ssh).

**From a terminal.**

```
screen-style              # which scene is showing
screen-style next         # the next one (screen-style prev goes back)
screen-style aurora       # a particular one
screen-style list         # all of them
screen-style launcher     # open the launcher on the case
```

The screen changes within half a second and the choice survives reboots.

### The launcher over SSH

The computer running the launcher has to reach the Pi with an SSH key rather than a password. If it
hasn't got one, make one (press Enter at each question) and copy it to the Pi. On Windows, in
PowerShell, with your Pi's user and name in place of `pi@raspberrypi.local`:

```
ssh-keygen -t ed25519
type $env:USERPROFILE\.ssh\id_ed25519.pub | ssh pi@raspberrypi.local "mkdir -p ~/.ssh && cat >> ~/.ssh/authorized_keys"
```

On macOS or Linux: `ssh-keygen -t ed25519`, then `ssh-copy-id pi@raspberrypi.local`. Once
`ssh pi@raspberrypi.local screen-style` prints the scene that's showing without asking for a password,
click **CHANGE** at the launcher's top right and type the same `pi@raspberrypi.local`. It's kept in
`pc/save/launcher.json`.

## PiTower Monitor

![PiTower Monitor's looks: the strip, the card (normal, then running hot) and the case mirror](docs/images/monitor.png)

Once the case is out of sight, in a closet or a rack, **PiTower Monitor** keeps an eye on it from your
PC's desktop. It's a small window showing the Pi's CPU load, clock and temperature (with the last two
minutes as little graphs), memory, SSD space and temperature, network speeds, Wi-Fi signal, and which
scene the case is showing. It has three looks, picked with a right-click:

- **Card**: a panel for a corner of the screen.
- **Strip**: all of it in one thin bar along an edge of the screen.
- **Case mirror**: the case's own screen, live, with its LEDs, beside the numbers.

**HEALTH** sums it up:
- **OK** when all is well.
- **WARM** from 70°C and **HOT** from 80°C.
- **THROTTLED** or **LOW POWER** when the Pi's firmware reports slowing down or running short of power.
- **SSD 90%** and up as the SSD fills.
- **NO SIGNAL** when the Pi stops answering.

The window's edge turns amber or red to match. On Windows, a notification also pops up when the Pi
has been silent for a minute, runs hot, throttles, runs short of power or fills 90% of its SSD, and
again when it comes back.

Run it from this folder with `python pc/monitor.pyw`, with pygame installed as in
[Playing on a PC](#playing-on-a-pc). It reads the Pi over SSH like the desktop launcher, so it needs
the same SSH key (see [The launcher over SSH](#the-launcher-over-ssh)) and uses the launcher's Pi
address. Drag it anywhere, and double-click it to open PiTower Launcher. Right-click it, or its icon by
the clock, for the menu:

- **The look**, and its **Size**, from 100% to 300%. The pixel font stays sharp at each.
- **Keep it**: on the desktop under your windows, like a normal window, or always on top.
- **Notifications for warnings**, on or off, and a test notification.
- **Start with Windows**, which puts a shortcut in your Startup folder.
- **PiTower Launcher**, a terminal on the Pi over SSH, and the Pi's address.

Its settings are kept in `pc/save/monitor.json`. On macOS and Linux it runs without the tray icon and
the menu: a right-click switches the look, and 1, 2 and 3 pick one.

On the Pi, the numbers come from the `pitower-stats` command. On its own, `pitower-stats` prints one
reading as JSON, and `pitower-stats --watch` prints one a second. The monitor costs the Pi about 0.6% of
one CPU core, or about 4% while the case mirror is showing. The screen is only shared while the mirror
is open, and through memory, never the SSD.

## Settings

`/etc/default/pitower-screen` has one setting so far, the speed of the link to the front screen.
The scenes run it at 50 MHz, which gives OVERCLOCK its steady 30 frames a second and is within the
screen chip's rating. (Elecrow's stock setting asks for 40 MHz, which a Pi 5 actually runs at
33.3 MHz.) If the picture ever shows speckles, stripes or wrong colours, uncomment the
`SCREEN_SPI_HZ=40000000` line there and run `sudo systemctl restart lcd_script`.

## Playing on a PC

The games also run on Windows, macOS or Linux with Python 3.9 or newer. From this folder:

```
pip install -r pc/requirements.txt
python pc/play_overclock.pyw
```

For THIRD DIMENSION, run `python pc/play_overclock3d.pyw` instead, for CACHE PRIZES
`python pc/play_cacheprizes.pyw`, for ROOT ACCESS `python pc/play_rootaccess.pyw`, for
DEFRAGGED `python pc/play_defragged.pyw`, and for FRONT SIDE BUST `python pc/play_frontsidebust.pyw`.
Or run
`python pc/launcher.pyw` and pick from the cards: **THIS PC** plays a game here, and the rest puts
things on the case (see [Picking what's on the screen](#picking-whats-on-the-screen)). A virtual
environment keeps it tidy; [docs/OVERCLOCK.md](docs/OVERCLOCK.md#on-a-pc) has the full steps. F11 goes
fullscreen, F12 saves a screenshot and M mutes the music. The strip on the right of the window shows
what the case LEDs would be doing. Tested on Windows 11.

On Windows, a Desktop shortcut whose target is the virtual environment's `pythonw.exe` followed by the
path to `pc\launcher.pyw` (or one of the games) starts it without a console window; `pc\launcher.ico`
and the games' `.ico` files are there for the shortcut's icon.

## Uninstall

From the folder you installed from:

```
sudo ./uninstall.sh
```

This removes the override, turns Elecrow's `rgb_control` service back on (if it was on before) and
restarts the stock panel. It also removes `/opt/pitower-screen`, `screen-style`, `pitower-stats` and
the launcher's menu entry. The games'
scores and the settings file are kept; `sudo ./uninstall.sh --purge` removes those too. The packages
the installer added are left installed, because other software may use them.

## Make your own scene

A scene is a Python class in `pitower-screen/` with:

- `period`: seconds between screen frames.
- `frame(t)`: returns the next 240x320 frame as big-endian RGB565 (`common.finish()` and
  `common.to_565()` convert numpy arrays and Pillow images). `t` is seconds on a steady clock.
- `leds(t)` (optional): returns 35 RGB levels from 0 to 1 for the case LEDs, which are scaled down to
  Elecrow's brightness cap. Without it, the scene gets Elecrow's stock LED animations.

For example, `pitower-screen/breathe.py`:

```python
"""Breathe: the screen glows and fades through the rainbow, and the LEDs chase the colours."""
import colorsys
import math

import numpy as np

from common import H, LED_COUNT, W, finish


class Breathe:
    period = 1 / 20                     # 20 frames a second

    def frame(self, t):
        r, g, b = colorsys.hsv_to_rgb(t / 30 % 1, 0.8, 0.6 + 0.4 * math.sin(t))
        return finish(np.full((H, W, 3), (r * 255, g * 255, b * 255), np.float32))

    def leds(self, t):
        return [colorsys.hsv_to_rgb((t / 30 + i / LED_COUNT) % 1, 1, 1) for i in range(LED_COUNT)]
```

Add it to `_styles()` in `pitower-screen/screen.py`:

```python
    from breathe import Breathe
    styles = {"info": Info, ..., "swirl": Swirl, "breathe": Breathe}
```

It shows up in the launchers as a plain card with its name. For a proper one, add a line for it to
`ENTRIES` in `pitower-screen/catalog.py` (a title, a one-line description and a colour) and save a
240x320 picture of it as `pitower-screen/thumbs/breathe.png`.

Then try it without touching the case: `python3 pitower-screen/screen.py --preview ~/preview breathe`
writes sample frames and a timeline of the LEDs to `~/preview` as PNGs. When it looks right, run
`sudo ./install.sh` and `screen-style breathe`.

A scene that crashes falls back to **info** rather than taking the screen down;
`journalctl -u lcd_script` shows why. A pygame-based scene running inside the service needs
`SDL_VIDEODRIVER=dummy` and `SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS=1` (see `overclock_scene.py`).

## Troubleshooting

- **The screen still shows the stock panel or goes blank:** `systemctl status lcd_script` and
  `journalctl -u lcd_script -n 50` say what happened. `sudo ./uninstall.sh` always gets you back to stock.
- **Start or Select does nothing:** those shortcuts listen for a gamepad's standard Start and Select
  buttons. Pick the game with `screen-style overclock` instead, then set up the pad's buttons in
  **OPTIONS > CONTROLLER SET UP** (the launcher on the case uses that set-up too).
- **The desktop launcher says NOT CONNECTED:** the line at the bottom of its window says why. It's
  usually the SSH key or the Pi's name: see [The launcher over SSH](#the-launcher-over-ssh).
- **PiTower Monitor says NO SIGNAL or PI NEEDS UPDATE:** NO SIGNAL has the same causes as the
  launcher's NOT CONNECTED, and hovering over its tray icon says which. PI NEEDS UPDATE means the Pi
  doesn't have `pitower-stats` yet: run `sudo ./install.sh` on it again from this version.
- **No sound:** check that a video plays with sound on the Pi's desktop. OVERCLOCK plays through the
  desktop user's sound server, so it's silent if nobody is logged in to the desktop.
- **Speckles or wrong colours on the screen:** see [Settings](#settings).
- **After uninstalling, Elecrow's panel stays blank or the LEDs stay off:** Elecrow's scripts crash
  when the Pi's language setting isn't UTF-8. Raspberry Pi Configuration's plain `en_US`, for one, is
  Latin-1. `uninstall.sh` spots this and says how to fix it: in `sudo raspi-config`, under
  Localisation Options, Locale, pick a UTF-8 locale such as `en_US.UTF-8`, then reboot. The scenes
  themselves work with any language setting.

## Credits and licence

Made by [sjstptr](https://github.com/sjstptr). MIT licence; see [LICENSE](LICENSE).

Not affiliated with or endorsed by Elecrow. PiTower is Elecrow's product; Raspberry Pi is a trademark
of Raspberry Pi Ltd. The **info** scene runs Elecrow's own panel code from their image, which isn't
included here.
