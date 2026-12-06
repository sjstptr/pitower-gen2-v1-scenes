# Changelog

## 1.8.0 (2026-12-06)

- **PiTower Monitor** (`pc/monitor.pyw`): a desktop widget that keeps an eye on the Pi from a PC once
  the case is out of sight. It shows CPU load, clock and temperature with two-minute graphs, memory,
  SSD space and temperature, network speeds, Wi-Fi signal and the scene on the case, in three looks
  picked with a right-click: a **card**, a thin **strip**, and a **case mirror** with the case's own
  screen and LEDs, live. Its edge turns amber or red for WARM, HOT, THROTTLED, LOW POWER, a filling
  SSD or NO SIGNAL. On Windows it adds a tray icon, a menu (size from 100% to 300%, on the desktop,
  normal or always on top, Start with Windows), and notifications when something goes wrong and when
  it's fixed. It reads the Pi over SSH with the launcher's key and address.
- The new `pitower-stats` command prints the Pi's vital signs as JSON, once or (`--watch`) every second.
- The screen service shares its screen and LEDs, through memory, only while a case mirror is open.

## 1.7.0 (2026-12-06)

- **OVERCLOCK: FRONT SIDE BUST**, the sixth game: a side-scrolling run-and-gun across five missions,
  as the **frontsidebust** scene and on a PC (`pc/play_frontsidebust.pyw`). Missions: SOUTHBRIDGE
  JUNGLE, THE FRONT SIDE BUS (a data train at full speed, through tunnels), HEATSINK DESERT, COOLANT
  COAST and THE CPU, each with a boss at the end and the first four with a mid-boss too: ADWARE ONE, the
  P.S.U. JUGGERNAUT, the PARITY CHECKER, THE OSCILLATOR, the FIN WALKER, the SATA SANDWORM, the THERMAL
  SUB, the S.S. DIMM and GENERAL PROTECTION FAULT. Six guns from lettered crates, CAPS grenades,
  stabbing up close, HUNG THREADS to free for presents, and three vehicles: BIG IRON (a tank), RACKMOUNT
  (a walking server rack) and BLOWER (a hover bike, for a flying stretch over the coolant sea). A
  second pad drops in for co-op at any time, continues are free, and there are three difficulties.
  On the case LEDs the strip shows the battlefield, and a boss fight turns it into the boss's health
  bar. Guide: `docs/FRONTSIDEBUST.md`.
- Both launchers have a FRONT SIDE BUST card, and Start on a gamepad opens it if it was the game
  played last. The desktop launcher's grid now widens to fit every game in one row.
- `screen.py --preview` covers FRONT SIDE BUST.

## 1.6.0 (2026-12-05)

- **OVERCLOCK: DEFRAGGED**, the fifth game: a falling-block puzzler on a disk defragmenter's cluster
  map, as the **defragged** scene and on a PC (`pc/play_defragged.pyw`). Fragments of two to five
  clusters belong to six colour-coded files. After a clear, loose chunks of one file drop as one and
  can fill more rows for DEFRAG PASS chains. A file run across two thirds of a row is CONTIGUOUS, a
  whole row a WHOLE FILE. There's also a swap slot, OVERCLOCK for double points, and CHKDSK charges
  that wipe the bottom three rows and fix bad sectors. Four modes: ENDLESS through sixteen speeds
  from FLOPPY to REGISTERS; a CAMPAIGN of six messy drives with utilities and restore points, ending
  against THE FRAGMENTER; a 40-row BENCHMARK; and VERSUS for two pads or against the CPU, with clears
  sent across as junk. Only a d-pad and face buttons are needed. Guide: `docs/DEFRAGGED.md`.
- The synthesizer has a new drum kit, made from hard drive seek clicks, for DEFRAGGED's soundtrack.
- Both launchers have a DEFRAGGED card, and Start on a gamepad opens it if it was the game played
  last.
- `screen.py --preview` covers DEFRAGGED.

## 1.5.0 (2026-12-05)

- **The launcher**: every game and scene as a card on the case screen, picked with a gamepad.
  **Select** opens it from any scene; left and right go through the cards, up and down jump between
  the games and the scenes, Cross or Start puts one on the screen, Circle or Select goes back. A
  scene's card comes alive, LEDs too, when you rest on it, and after a minute untouched it goes back
  by itself. `screen-style launcher` opens it as well.
- **PiTower Launcher**, the same cards in a desktop window. On the Pi it's in the desktop's menu under
  Accessories and switches the screen directly. On another computer (`pc/launcher.pyw`) it switches
  the case over SSH, and **THIS PC** under a game plays it there in a window.
- Each game's title menu has one **LAUNCHER** line instead of a PLAY line for every other game.
- `screen-style next` and `prev` go round the scenes without stopping at the launcher.
- `screen.py --preview` covers ROOT ACCESS and the launcher.

## 1.4.0 (2026-12-05)

- **ROOT ACCESS 0.3: a second class, the OVERCLOCKER.** A melee brawler who runs on HEAT instead of
  power: HAMMER swings build it, every point adds damage, and THERMAL SPIKE (a ring of fire), FAN SPIN
  (a held whirlwind) and LN2 (a big freeze that vents all of it) spend it; BOOST charges through
  crowds. Fourteen variants up to level 19, his own weapons (hammers, wrenches, fan axes, crowbars),
  six GOLDEN SAMPLES of his own, a sprite, effects and sounds. More life, and he takes 10% less damage.
- The title menu picks the class (left and right), and each class keeps its own saved hero. A 0.2
  save carries over as the RAY TRACER, with a copy of the old file kept as `rootaccess.json.v1`.
- Loot drops for the class being played; the GEAR screen and tooltips use the class's own names.
- The HUD's right globe, the skill bar and the case LEDs follow the class (POWER in blue, HEAT in
  orange). `python3 -m rootaccess.bench --oc` benchmarks the OVERCLOCKER.

## 1.3.0 (2026-12-05)

- **OVERCLOCK: ROOT ACCESS** (version 0.2, a vertical slice), the fourth game: an isometric action RPG
  as the **rootaccess** scene and on a PC (`pc/play_rootaccess.pyw`). Play the RAY TRACER, a caster
  with five skills (PHOTON, NOVA, BLINK, TRACE, SUPERNOVA) and fourteen variants that unlock up to
  level 20, through procedural floors of THE SWAP with sleeping packs, champion and rare elites with
  powers, loot caches and PATCH shrines, down to THE OOM KILLER, a three-phase boss. Loot in four
  rarities across six slots, with GOLDEN SAMPLES that change how a skill works; GEAR and SKILLS
  screens; four rings of difficulty; the hero is saved. Dynamic lighting, fog of war, bloom and a
  horde of a hundred or more, at 30 frames a second on the case. Guide: `docs/ROOTACCESS.md`.
- Frames now go out to the front screen on a thread of their own, so a scene has about 30 ms of
  each frame to draw in instead of about 8.
- Every game's title menu on the Pi lists ROOT ACCESS, and Start on a gamepad opens it if it was the
  game played last.
- On OVERCLOCK's title menu, the list squeezes up a little so it clears the high score.

## 1.2.0 (2026-12-05)

- **OVERCLOCK: CACHE PRIZES**, the third game: a twin-stick arena shooter on a TV game show, for one
  or two players, as the **cacheprizes** scene and on a PC (`pc/play_cacheprizes.pyw`). Four rounds of
  studio rooms with door choices (FIGHT, PRIZES, WEAPONS, DANGER, and VAULTs opened with keys), nine
  enemy types, five weapons with ammo and levels, a recharging dash, a test-pattern bomb, prizes to
  grab, four bosses, chips per player, and a synthesized funk soundtrack with applause and a laugh
  track. A second pad joins as 2P by pressing Start. Guide: `docs/CACHEPRIZES.md`.
- Each game's title menu on the Pi lists every other installed OVERCLOCK game.
- On a PC, muting the music with M no longer saves the music volume as 0.

## 1.1.0 (2026-12-05)

- **OVERCLOCK: THIRD DIMENSION**, the sequel: a neon wireframe tunnel shooter for twin-stick pads, as
  the **overclock3d** scene and on a PC (`pc/play_overclock3d.pyw`). Five stages down a GPU's render
  pipeline with mid-bosses and bosses, five weapons to collect and cycle, a barrel roll with
  recharging charges, firewalls to thread, chips that upgrade the roll, and a synthwave soundtrack.
  Runs at 30 frames a second on the case. Guide: `docs/OVERCLOCK3D.md`.
- Each game's title menu on the Pi can swap to the other; Start on a gamepad opens the game played last.
- `install.sh` waits for the new scene list after an upgrade instead of showing the old one.

## 1.0.0 (2026-12-05)

First public release.

- Scenes for the front screen and case LEDs: **christmas**, **matrix**, **aurora**, **swirl**, alongside
  Elecrow's stock panel (**info**).
- **OVERCLOCK**, a vertical shooter for the front screen, with case-LED effects and sound through the
  Pi's speaker or a Bluetooth speaker. Start on a gamepad launches it from any scene.
- Xbox-style and PlayStation-style gamepad layouts, plus button remapping in the game's options.
- `screen-style` command for switching scenes; the choice survives reboots.
- The front-screen link runs at 50 MHz (33.3 MHz stock on a Pi 5) for a steady 30 frames a second;
  configurable in `/etc/default/pitower-screen`.
- `install.sh` and `uninstall.sh`; Elecrow's own files are never changed.
- OVERCLOCK on a PC (`pc/`): a window with sound and a preview of the case LEDs. Tested on Windows 11.
