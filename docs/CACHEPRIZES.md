# OVERCLOCK: CACHE PRIZES

The third OVERCLOCK game, and the loudest. The SPARK is a contestant on the PiTower's own TV game
show: a twin-stick arena shooter where you fight your way room by room through four rounds of
studios, the horde pours in through all four doors, and the floor fills with prizes worth grabbing
before they blink out. Your host is HOST PROCESS, a TV-headed robot with a lot to say. One or two
players, on the case's 240x320 front screen or in a PC window.

<p align="center">
  <img src="images/cacheprizes-gameplay.gif" width="300" alt="CACHE PRIZES: two contestants fighting a horde in a studio, grabbing prizes, then a bomb's test pattern">
</p>

![CACHE PRIZES: eight moments from the show](images/cacheprizes-showcase.png)

Like the other two it has no image or audio files: every sprite is drawn in code, and the funk
soundtrack, the studio audience's applause and the laugh track are all synthesized.

## Controls

The left stick moves; the right stick aims, and pushing it fires. That's all most of the game needs.

| Action | Xbox-style pad | PlayStation pad | Keyboard and mouse (PC) |
|---|---|---|---|
| Move | left stick or d-pad | left stick or d-pad | WASD |
| Aim and fire | right stick | right stick | arrow keys, or hold the left mouse button to fire at the pointer |
| Fire the way you're facing (strafe) | RB (or A) | R1 (or Cross) | J or Z |
| Bomb | RT | R2 | E, X or K |
| Next weapon | LB | L1 | Q, Tab, C or L (or the mouse wheel) |
| Dash | LT | L2 | Space, Shift or I (or the right mouse button) |
| Overclock | Y or X | Triangle or Square | F, V or O |
| Pause / join as 2P | Start | Start | Enter or P |
| Back | B or Back | Circle or Select | Esc or Backspace |

Holding R1 keeps you facing one way while you move, for strafing along a wall of enemies.

OPTIONS has music and sound volume, CRT FILTER (dark corners, plus scanlines on a PC), SCREEN SHAKE
and, on a PC, LED PREVIEW. Pads that SDL doesn't recognise can be set up in **OPTIONS > CONTROLLER SET
UP**; the right stick needs no set up.

## Two players

The pad that starts the game is 1P (blue). During the game, **Start** on a second pad (or the
keyboard, on a PC) joins as 2P (pink), right next to 1P. Each player has their own score, lives,
weapons and chips; keys are shared. When a player runs out of lives, the other plays on and the HUD
says **CONTINUE: START**: pressing it brings them back with their score reset. If both are out, the
game asks **CONTINUE?** with a countdown.

## How it plays

- **Rooms and doors.** Every round is a run of studio rooms. Enemies stream in through the four
  doors (a red lamp flashes over a door with something coming) until the room's script ends with a
  rush from every side. Clear the room and the doors light up green, each with a plate that says
  what's behind it:
  - **FIGHT**: a regular room.
  - **PRIZES**: prizes rain down far more often.
  - **WEAPONS**: two weapon pods drop in early.
  - **DANGER X2**: half again as many enemies, double points.
  - **VAULT**: costs 3 keys. A 22-second bonus round with the studio raining prizes and coins, and
    only a few forklings in the way.
  - **BOSS**: once you've cleared enough rooms (3 in round 1, then 4), the only door left.

  Walk through the door you want. Clearing a room pays 5,000 points times the room number, doubled
  if nobody got hit.
- **Prizes.** RAM kits, SSDs, mice, coolers, keyboards, VR headsets, gaming chairs, the golden GPU and
  the rare brand new PiTower, worth 1,000 to 10,000 points (doubled in a DANGER room). They blink
  out after eight seconds. The end of each round adds them up on the prize board, with bonuses for
  bombs left, your best combo and not losing a life.
- **Weapons.** You always have the **BLASTER**, which never runs dry. Weapon pods show a letter: a
  new letter adds that weapon, one you have levels it up (to level 3) and refills it. **L1** flips
  through what you're carrying. Pickup weapons have limited ammo (the bar under you), and losing a
  life costs the weapon in your hands a level.
  - **SPREAD**: a fan of 3, then 5, then 7 shots.
  - **LASER**: fast bolts that pierce through a crowd; twin bolts at level 3.
  - **ROCKET**: slow rockets that explode with a big splash; more of them per volley as it levels.
  - **PLASMA**: a short-range fire hose that melts hordes and passes through everything.
  - **DISC**: heavy saw discs that bounce off the walls (more bounces as it levels, two discs at level
    3) and cut through two enemies each.
- **Dash.** **L2** dashes. For the moment you're dashing nothing can touch you, and dashing through a
  bullet is a **CLOSE CALL**: points and overclock charge. You start with one dash, which recharges in
  1.3 seconds; the pips under you show your charges. Chips add charges, speed up the recharge, or let
  the dash cut through enemies.
- **Signal and lives.** The signal bars in the HUD are your health: 3 bars (4 on EASY). Each hit costs
  a bar, and the last one costs a life. Signal refills every round and every life; a heart pickup
  adds a bar back.
- **Bomb: TEST PATTERN.** The broadcast cuts to colour bars and "WE'LL BE RIGHT BACK": every bullet
  is wiped, everything on the floor is hit hard and stunned. You start each round with at least 2.
- **Combo and overclock.** Keep killing (a gap of more than a couple of seconds, or a hit, ends it) to
  build a combo; every 8 kills adds to your multiplier, up to x8. Kills, prizes, coins and close calls fill the OC bar. When it's full, press
  **Y / Triangle** to overclock: for 8 seconds you move faster, fire faster, hit harder and score
  double, and the case LEDs go rainbow.
- **Power-ups.** ORBIT (blades circling you), SHIELD, SPEED, MAGNET (prizes and coins fly to you),
  plus hearts, bombs and the occasional extra life.
- **Keys.** KEY THIEVES sneak in through a door carrying a key and try to run out through another one.
  Catch one and it drops the key. Three keys open a VAULT door.
- **Chips.** After each boss, every player picks one of three chips to solder on:

  | Chip | Effect |
  |---|---|
  | DASH CELL | +1 dash charge (stacks twice) |
  | QUICK FEET | dashes recharge 25% faster (stacks twice) |
  | DASH STRIKE | dashing through enemies hurts them |
  | ARMOR PLATE | +1 signal bar, refilled now (stacks twice) |
  | SELF REPAIR | a lost signal bar comes back every 20 seconds |
  | CLOCK BOOST / DAMAGE AMP | fire rate / damage +15% (stacks 3 times) |
  | AMMO BELT | picked-up weapons hold 50% more shots |
  | FIRMWARE | +1 level to your weapons, and new ones start at level 2 |
  | MAGNET COIL | pulls prizes and coins in from further away |
  | LUCKY PIN | more drops, and weapon pods you don't have yet |
  | BOMB BAY | +1 bomb now, and at the start of every round |
  | SERVO MOTOR | move 10% faster |
  | HEATSINK | overclock lasts 3 seconds longer |
  | CLOSE CALLER | close calls and kills fill overclock faster |
  | HYPE MAN | your combo lasts half a second longer |
  | SAFE MODE | if a hit would finish you and you have a bomb, it bombs instead |
  | SPARE CORE | +1 life |

  The first offer always includes a dash chip.
- **Lives.** Extra lives at 500,000, 1.5 million, 3 million and 5 million, then every 3 million.
- **Difficulty.** EASY (5 lives, 4 signal bars, fewer and slower enemies, half score), NORMAL, and HARD
  (more and faster enemies and bullets, tougher bosses, 1.6x score). Beat the POP-UP KING and you can
  carry on into a harder second season.
- **Practice.** Once you've reached a round, PRACTICE lets you start there with a few weapons.
- Leave the title screen alone for 25 seconds and a demo plays itself, sometimes with two players.

## The cast

| Enemy | What it does |
|---|---|
| FORKLING | small and fast, and there are always lots of them |
| FORK BOMB | splits into four forklings when it pops |
| BOUNCER | a big lug that winds up (watch for the "!") and charges in a straight line, then stands there dazed |
| CAMBOT | keeps its distance and takes aimed shots; from round 3 it fires three at a time |
| CABLE SNAKE | a plug that winds round the floor trailing a cable; when the plug goes, the cable segments pop one after another |
| PYRO ROADIE | drops pyro charges that burst into bullets a moment later |
| APPLAUSE SIGN | a neon CLAP sign come loose, bouncing round the room fast |
| POP-UP AD | opens on the floor and keeps spawning forklings until you close it |
| KEY THIEF | doesn't fight; runs for a door with a key |

## Rounds

| | Round | Studio | Boss |
|---|---|---|---|
| 1 | L1 CACHE: THE FAST LANE | blue | **PRIZE WHEEL**: spins and lands on a segment that picks its next attack: rings of bullets, forklings, rotating laser spokes, a rolling charge round the room, or a JACKPOT that sprays prizes |
| 2 | L2 CACHE: PRIME TIME | pink | **CAMERA ONE**: a studio camera on a crane that sweeps, flashes and zooms a beam at you; at half health it breaks free ("CUT TO HANDHELD!") and roams |
| 3 | L3 CACHE: THE BIG LEAGUES | amber | **LAUGH TRACK**: two tape reels spray HA spirals and rings with a gap where you're standing; break both reels to expose its speaker |
| 4 | MAIN MEMORY: THE SPONSOR'S STUDIO | red | **POP-UP KING**: the show's sponsor, a giant pop-up window. Spam, cascading windows, homing cursors. Its close box takes double damage, and at 30% it tiles itself into four |

A round takes four to seven minutes; a full run is around twenty-five.

## On the PiTower

After `sudo ./install.sh` CACHE PRIZES is in the scene cycle after THIRD DIMENSION.

- Pick **PLAY CACHE PRIZES** on either other game's title menu, or run `screen-style cacheprizes`.
  Its own title menu has **PLAY OVERCLOCK** and **PLAY THIRD DIMENSION**, and **EXIT GAME** goes back
  to the scene you were on before the games.
- **Start** on a gamepad opens whichever OVERCLOCK game you played last.
- Two pads for two players: both can be plugged in or paired at once.
- It runs at 30 frames a second on the case screen; the game itself updates 60 times a second.
- Sound works like OVERCLOCK's: through whatever the Pi's desktop uses, Bluetooth included.
- Scores and settings are kept in `/var/lib/pitower-screen/cacheprizes.json`.
- Debugging aid: `touch /var/lib/pitower-screen/cacheprizes-snap` saves the next frame as
  `/var/lib/pitower-screen/cacheprizes-snap.png`.

## On a PC

Set up Python as in [OVERCLOCK's PC steps](OVERCLOCK.md#on-a-pc), then:

```
python pc/play_cacheprizes.pyw
```

- With one pad and the keyboard, two people can play on one PC: whoever presses Start second joins as 2P.
- With the mouse, hold the left button to fire at the pointer; the right button dashes and the wheel
  changes weapon. The keyboard still moves you.
- **F11** (or Alt+Enter) toggles fullscreen, **F12** saves a screenshot to `pc/screenshots/`, **M** mutes
  the music.
- The strip on the right of the window previews the case's 35 LEDs: the studio marquee chasing in the
  round's colour, gold bursts for prizes, colour bars for a bomb, the boss's health bar, a rainbow
  while you're overclocked.
- Scores and settings are kept in `pc/save/cacheprizes.json`.
