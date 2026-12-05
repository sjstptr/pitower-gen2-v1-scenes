# OVERCLOCK: THIRD DIMENSION

The second OVERCLOCK game. The SPARK leaves the motherboard and dives into the graphics card: five
neon wireframe tunnels down the GPU's render pipeline, each with a mid-boss and a boss. It's a
tunnel shooter made for twin-stick pads, drawn entirely in glowing vector lines, for the case's
240x320 front screen and for a PC window.

<p align="center">
  <img src="images/overclock3d-gameplay.gif" width="300" alt="THIRD DIMENSION: threading firewalls on the synthwave grid, then a swarm of missiles against the BUS MASTER">
</p>

![THIRD DIMENSION: eight moments from the five stages](images/overclock3d-showcase.png)

Like the first game it has no image or audio files: the 3D models are lists of points in the code,
the projection and neon glow are plain pygame, and the synthwave soundtrack is synthesized.

## Controls

| Action | Xbox-style pad | PlayStation pad | Keyboard (PC) |
|---|---|---|---|
| Fly up, down, left, right | left stick or d-pad | left stick or d-pad | arrows or WASD |
| Throttle (forward and back) | right stick | right stick | R and F (or Page Up/Down) |
| Fire | RB (or A) | R1 (or Cross) | J, Space or Z |
| Bomb | RT | R2 | K or X |
| Next weapon | LB | L1 | L, Tab or C |
| Barrel roll | LT | L2 | Shift or I |
| Overclock | Y or X | Triangle or Square | O or V |
| Pause / confirm | Start | Start | Enter or P |
| Back | B or Back | Circle or Select | Esc or Backspace |

The throttle moves the ship forward and back within a short range: forward gets you point-blank
kills (double points) and closer to the danger, back buys time to react. By default the ship stays
where you leave it; **OPTIONS > THROTTLE: SPRING** makes it drift back to cruising depth when you let
go of the stick.

OPTIONS also has music and sound volume, NEON GLOW (off, low, high), CRT FILTER (dark corners, plus
scanlines on a PC), AUTO FIRE, SCREEN SHAKE and, on a PC, LED PREVIEW. Pads that SDL doesn't
recognise can be set up in **OPTIONS > CONTROLLER SET UP**.

## How it plays

- **Weapons.** You start with PULSE. Weapon pods tumble towards you showing a letter that cycles
  **P S R M A**. A letter you don't have adds that weapon to your arsenal; one you have levels it up
  (to MAX, level 4). **L1** flips through everything you're carrying. Losing a life costs the weapon
  in your hands a level.
  - **PULSE**: twin lasers, then a third, then wing guns.
  - **SCATTER**: a shotgun cone. Short range, devastating up close.
  - **RAIL**: an instant beam down the tunnel that hits everything in its line.
  - **SWARM**: hold fire to paint targets (3 at level 1, 6 at MAX; big ones take several locks), let
    go to launch homing missiles. Holding with nothing to lock fires dumb rockets.
  - **ARC**: lightning that finds the nearest enemy and jumps on to others.
- **Barrel roll.** **L2** rolls the ship. For half a second nothing can touch you, and a shot that
  passes through you mid-roll is a **PERFECT DODGE**: points and a chunk of overclock charge. You
  start with one roll charge, which recharges in 3.3 seconds; the chevrons bottom right show your
  charges and the bar shows the recharge. Chips add charges and speed up the recharge.
- **Shield and lives.** The SHIELD bar bottom left takes a few hits (bullets and tear sheets 2, rams 2 to
  3, firewalls and data beams 3). When it empties you lose a life. It refills every stage and
  every life. Shield pods (+) top it up.
- **Bomb (BSOD).** A blue-screen shockwave that rolls down the tunnel, wipes every bullet and hazard,
  hits everything in its path and turns the bullets into score bits. You start with 3.
- **Graze and overclock.** Skimming past bullets fills the OC bar; perfect dodges and firewalls fill
  it faster. When it's full, overclock: for 8 seconds the tunnel speeds up, you fire faster and hit
  harder, rolls are free, and everything scores double.
- **Firewalls.** Red walls across the tunnel with one green ring in them. Thread the ring for a
  bonus; hit the wall and it hurts.
- **Chain and point-blank.** Kill quickly, one after another, to push your multiplier up to x8. Kills
  close to the ship score double.
- **From behind.** Some enemies come up behind you. Red arrows along the bottom of the screen show
  where.
- **Chips.** After each boss, solder one of three random chips onto your ship:

  | Chip | Effect |
  |---|---|
  | ROLL CELL | +1 barrel roll charge (up to 3) |
  | GYROSCOPE | rolls recharge 25% faster (stacks twice) |
  | MIRROR COAT | shots you roll through fly back as homing bolts |
  | PHASE SHIFT | roll straight through firewalls unharmed |
  | CLOCK BOOST / DAMAGE AMP | fire rate / damage +15% (stacks 3 times) |
  | ARMOR PLATE | +2 shield |
  | SELF REPAIR | the shield slowly regenerates |
  | CAPACITOR | +1 bomb and +1 bomb slot |
  | HEATSINK | overclock lasts 3 seconds longer |
  | GRAZE SENSOR | wider graze, double overclock charge |
  | MAGNET COIL | pulls pickups in from further away |
  | SERVO MOTOR | move speed +12% |
  | DEPTH DRIVE | more throttle range and speed |
  | PIERCER | shots pass through one more enemy |
  | TRACKER | SWARM locks one more target |
  | FIRMWARE | +1 level to every weapon you own |
  | SCAVENGER | kills drop 50% more bits |
  | WATCHDOG | if a hit would kill you and you have a bomb, it bombs instead |
  | LUCKY PIN | weapon pods start as a weapon you don't have |
  | SPARE CORE | +1 life |

- **Lives.** An extra life at 500,000, at 1,200,000, then every million.
- **Difficulty.** EASY (5 lives, slower and sparser fire, half score), NORMAL, and HARD (faster,
  denser, 1.6x score). Beat the last boss and you can carry on into a harder second loop.
- **Practice.** Once you've reached a stage, PRACTICE lets you start there with a few weapons.
- Leave the title screen alone for 25 seconds and a demo flies itself.

## Stages

| | Stage | Tunnel | Boss |
|---|---|---|---|
| 1 | PCIE LANE (the bus) | a round tube of cyan rings | **BUS MASTER**: four arbiter nodes guard its core; break them, then dodge its data beams |
| 2 | VERTEX SHADER (geometry) | a twisting square tube | **TESSELLATOR**: a morphing polyhedron that sheds homing shards and rams you |
| 3 | RASTERIZER (scanlines) | a synthwave floor and ceiling under a setting sun | **SCREEN TEAR**: sweeps horizontal and vertical tear sheets across the screen |
| 4 | Z-BUFFER (depth test) | a hexagonal tube | **Z-FIGHTER**: it and its ghost twin keep swapping, and it dives round behind you |
| 5 | SHADER CORE (the GPU die) | an octagon of red and white | **BLACK SCREEN**: blackouts, beams, tears and a final storm |

Each stage takes two to three minutes; a full run is about twelve.

## On the PiTower

After `sudo ./install.sh` THIRD DIMENSION is the scene after OVERCLOCK in the cycle.

- Pick **PLAY THIRD DIMENSION** on OVERCLOCK's title menu, or run `screen-style overclock3d`. Its own
  title menu has **PLAY OVERCLOCK** to swap back, and **EXIT GAME** goes back to the scene you were on
  before either game.
- **Start** on a gamepad opens whichever OVERCLOCK game you played last.
- The throttle needs a pad with two sticks. On a pad without a right stick everything else works and
  the ship stays at cruising depth.
- It runs at 30 frames a second on the case screen (the game itself updates 60 times a second) and
  uses about 4.5 ms per frame, roughly an eighth of one core of a Raspberry Pi 5.
- Sound works like OVERCLOCK's: through whatever the Pi's desktop uses, Bluetooth included.
- Scores and settings are kept in `/var/lib/pitower-screen/overclock3d.json`.
- Debugging aid: `touch /var/lib/pitower-screen/overclock3d-snap` saves the next frame as
  `/var/lib/pitower-screen/overclock3d-snap.png`.

## On a PC

Set up Python as in [OVERCLOCK's PC steps](OVERCLOCK.md#on-a-pc), then:

```
python pc/play_overclock3d.pyw
```

- The vectors are drawn at the window's own resolution, so the lines stay sharp at any size.
- **F11** (or Alt+Enter) toggles fullscreen, **F12** saves a screenshot to `pc/screenshots/`, **M** mutes
  the music.
- The strip on the right of the window previews the case's 35 LEDs: tunnel rings streaming past,
  explosions, a sweep for every barrel roll, the boss's health bar.
- Scores and settings are kept in `pc/save/overclock3d.json`.
