# OVERCLOCK: ROOT ACCESS

The fourth OVERCLOCK game, and the one that works the Pi 5 hardest: an isometric action RPG on the
case's 240x320 front screen. Play a RAY TRACER, a caster who fights with light, or an OVERCLOCKER, a
brawler who runs on heat, and hack your way down through the rings of the machine. Every floor is generated fresh, with dynamic lighting, fog of war,
packs of elites, caches full of loot, and a boss waiting at the bottom. Level up, unlock skill
variants, chase GOLDEN SAMPLE gear that changes how your skills work, and go deeper for harder
monsters and better drops.

<p align="center">
  <img src="images/rootaccess-gameplay.gif" width="300" alt="ROOT ACCESS: the RAY TRACER holding a corridor against a horde with TRACE beams and a SUPERNOVA">
</p>

![ROOT ACCESS: eight moments from a run](images/rootaccess-showcase.png)

This is version 0.3: two classes and one area (THE SWAP and its boss), played through four rings of
difficulty. More areas are planned. Like the other
games it has no image or audio files: every sprite, light and tune is made in code.

## Controls

The left stick moves. Skills aim at the enemy you're facing, or wherever you push the right stick.
Both classes use the same buttons; the skill names are the RAY TRACER's / the OVERCLOCKER's.

| Action | Xbox-style pad | PlayStation pad | Keyboard and mouse (PC) |
|---|---|---|---|
| Move | left stick or d-pad | left stick or d-pad | WASD |
| Aim (and fire PHOTON) | right stick | right stick | the mouse, or the arrow keys |
| PHOTON / HAMMER (hold) | RB | R1 | left mouse button |
| NOVA / THERMAL SPIKE | LB | L1 | Q or 1 |
| BLINK / BOOST | LT | L2 | Space or Shift |
| TRACE / FAN SPIN (hold) | RT | R2 | right mouse button or 2 |
| SUPERNOVA / LN2 | Y | Triangle | F or 3 |
| COOLANT (heal) | X | Square | R or 4 |
| Open, use, pick, OK | A | Cross | E |
| Back | B | Circle | Esc |
| Pause | Start | Start | Enter or P |
| GEAR and SKILLS | Back | Select | I or Tab |

Loot is picked up by walking over it. Walk up to a cache, a PATCH shrine or the way down and press
**A / Cross**.

## Choosing a class

The top row of the title menu is the class: push **left or right** (on any row but RING) to switch
between the RAY TRACER and the OVERCLOCKER, and the demo behind the menu switches to show that class.
Each class has its own saved hero, with its own level, gear and bag, so you can play both.
**CONTINUE** picks up the hero of the class shown, and **NEW <class>** starts that class over (it
asks first if there's a hero to erase; the other class's hero is left alone).

## The RAY TRACER

Two globes sit either side of the skill bar: **life** on the left, **power** on the right. Power
comes back on its own, faster while PHOTON bolts are landing.

| Skill | Cost | What it does |
|---|---|---|
| **PHOTON** | free | Fast bolts of light while held. Hits restore power. |
| **NOVA** | 25 power | A ring of light bursts out from you. |
| **BLINK** | 12 power | Teleport a short way; nothing can touch you as you go. Charges recharge. |
| **TRACE** | 4, then 20 a second | Hold for a beam that bounces off walls. |
| **SUPERNOVA** | 50 power, 9 s cooldown | Charge up, then a huge blast that throws everything back. |
| **COOLANT** | 20 s cooldown | Restores 60% of your life. |

Skills unlock as you level, and each has variants that unlock later. Pick one per skill on the
**SKILLS** screen (Select, then L1 or R1 to flip between GEAR and SKILLS); change your mind any
time.

| Skill | Variants (unlocks at level) |
|---|---|
| PHOTON | **PHOTON** (1); **SPLIT** (4): three bolts in a fan; **RICOCHET** (9): bounces off walls twice and passes through one enemy; **COHERENT** (14): passes through everything and hits harder, but fires slower |
| NOVA (2) | **SHOCKWAVE** (6): knocks enemies back and stuns them; **ECHO** (11): a second ring a moment later; **SINGULARITY** (16): pulls enemies in before the ring goes off |
| BLINK (3) | **SURGE** (7): enemies you blink through take heavy damage; **AFTERIMAGE** (12): leaves a decoy that draws enemies, then blows up; **FLICKER** (17): two charges, and they come back faster |
| TRACE (5) | **PRISM** (8): splits into three at the first bounce; **HEAT** (13): sets what it touches burning; **FOCUS** (18): bounces three times, hitting harder after each |
| SUPERNOVA (10) | **PULSAR** (15): three quicker blasts; **BLACK HOLE** (19): a well that drags enemies in and crushes them |

The level cap is 20.

## The OVERCLOCKER

A melee bruiser who fights up close and runs hot. He has more life than the RAY TRACER and takes 10%
less damage, because he has to stand in the crowd. The right-hand globe is **HEAT** (orange), not
power: it starts empty and fills as HAMMER and BOOST hits land (4 HEAT for each enemy hit, counting up
to 3 a swing). Every point of HEAT adds 0.25% to all his damage, so at full HEAT he hits 25% harder.
Stop hitting things for two seconds and it starts to cool off. Above 60 HEAT he gives off embers.

| Skill | Cost | What it does |
|---|---|---|
| **HAMMER** | free, builds HEAT | Swings a heatsink hammer through everything in front of him while held. |
| **THERMAL SPIKE** | 25 HEAT | Slams the floor: a ring of fire bursts out and sets enemies burning. |
| **BOOST** | charges | Charges forward, smashing through and knocking aside everything in the way. Nothing can touch him as he goes. |
| **FAN SPIN** | 10, then 14 HEAT a second | Hold to spin like a case fan, shredding everything around him. Moves at 75% speed. |
| **LN2** | 12 s cooldown | Pours liquid nitrogen: everything around him freezes solid for a few seconds. Vents all his HEAT; the hotter he was, the harder it hits (double at full HEAT). |
| **COOLANT** | 20 s cooldown | Restores 60% of his life. |

| Skill | Variants (unlocks at level) |
|---|---|
| HAMMER | **HAMMER** (1); **WIDE SWING** (4): all the way round him, a little weaker; **AFTERSHOCK** (9): every third swing sends a shockwave ripping forward; **RED LINE** (14): hits harder the hotter he runs, double at full HEAT |
| THERMAL SPIKE (2) | **MELTDOWN** (6): the floor stays molten for a few seconds; **OVERPRESSURE** (11): throws enemies back and stuns them; **CHAIN REACTION** (16): enemies it kills blow up, and so on |
| BOOST (3) | **RAM** (7): hits much harder and stuns; **AFTERBURN** (12): leaves a trail of fire; **TWIN TURBO** (17): two charges, and they come back faster |
| FAN SPIN (5) | **VORTEX** (8): drags enemies in; **BLADE STORM** (13): throws fan blades off in every direction; **TURBINE** (18): bigger, faster and harder-hitting |
| LN2 (10) | **COLD BOOT** (15): also overclocks him for 6 seconds (faster attacks and moves); **THERMAL SHOCK** (19): frozen enemies take double damage |

The usual rhythm: wade in swinging to build HEAT, dump it with THERMAL SPIKE or FAN SPIN when they're
packed around you, BOOST to the next pack, and save LN2 for when you're running hot and it's getting
ugly (or for the boss).

## Down through the machine

- **Pages.** THE SWAP is three floors, PAGE 1 to PAGE 3, each a new procedural dungeon. Find the way
  down (a glowing downlink, marked on the minimap once you've seen it) and press **A / Cross** to
  descend. Below PAGE 3 is **THE OOM KILLER'S LAIR**.
- **Monsters.** Packs sleep until they see you or one of them gets hit, then the whole pack comes.
  - **ZOMBIE PROCESS**: slow, and there are lots of them.
  - **THREAD**: small and fast; comes in swarms.
  - **BLOATWARE**: big, slow and hits hard.
  - **SPAMBOT**: keeps its distance and shoots, leading its shots.
- **Elites.** Further from the start you'll meet elites, with a bar at the top of the screen.
  **Champion** packs (blue) are several tough monsters together; a **rare** (gold) has a name like
  DEADLOCK THE HUNGRY and a band of minions. Each has one or more powers:
  - **OVERCLOCKED**: faster, and bites faster.
  - **FIREWALLED**: throws up a shield every few seconds that blocks most damage.
  - **CORRUPTING**: leaves pools of corrupted memory that hurt to stand in.
  - **ARCING**: lightning jumps to you when you're close.
  - **MORTAR**: lobs shells; get out of the red circle before it lands.
- **Caches** burst with 2 or 3 items, bytes and sometimes a COOLANT orb. Better rarities are more
  likely than from monsters.
- **PATCH shrines** give you one of four buffs for 45 seconds: **OVERCLOCK** (+30% attack and move
  speed), **TURBO** (+50% damage), **ECC** (regenerate and take 25% less damage) or **PREFETCH**
  (faster cooldowns, double power).
- **COOLANT orbs** dropped by monsters heal 20% of your life.
- **Dying.** SEGMENTATION FAULT. Press **A / Cross** to reboot at the start of the page. You keep
  everything, but elites you'd hurt are back to full health.

### THE OOM KILLER

The first boss waits in the middle of its arena until you step in. It reaps with a scythe (watch it
wind up and get out of the cone), charges along a lane it marks on the floor, calls SIGKILL down on
where you're standing, and forks off ZOMBIE PROCESSES and THREADS to help.

- At half health, **MEMORY PRESSURE**: a red ring closes in on the middle of the arena, and outside
  it you take damage every second.
- At a quarter, **OUT OF MEMORY**: two scythes spin round it, it moves faster, and SIGKILL comes
  thicker.

Beating it drops a GOLDEN SAMPLE, two BINNED items and more, and opens the way down to the next
ring.

### Rings

The rings are the difficulty levels. You start in RING 3; each OOM KILLER you beat opens the next
ring down, and the title menu lets you pick any ring you've reached.

| Ring | Monster life | Monster damage | Experience | Loot |
|---|---|---|---|---|
| RING 3: USERLAND | x1 | x1 | x1 | x1 |
| RING 2: DRIVERS | x1.8 | x1.5 | x1.6 | x1.4 |
| RING 1: SERVICES | x3.2 | x2.2 | x2.4 | x1.9 |
| RING 0: KERNEL | x5.5 | x3.2 | x3.4 | x2.6 |

Monsters are always your level when you enter a floor, so the ring is what makes it harder.

## Loot

Items come in four rarities, the silicon lottery: **STOCK** (white), **TUNED** (blue), **BINNED**
(yellow) and **GOLDEN SAMPLE** (orange). Better rarities roll more and bigger stats. There are six
slots: the weapon (the RAY TRACER's **FOCUS**: wands, staves, rods and orbs; the OVERCLOCKER's
**WEAPON**: hammers, wrenches, fan axes and crowbars; each with its own speed and damage), **HEAD**,
**CHEST**, **HANDS**, **FEET** and **CHIP**. Drops are always for the class you're playing.

| Stat | What it does |
|---|---|
| COMPUTE | +1% damage per point |
| UPTIME | +8 life per point |
| SHIELDING | less damage taken |
| CRIT CHANCE, CRIT DAMAGE | critical hits |
| CLOCK SPEED | attack speed |
| COOLDOWNS | shorter cooldowns |
| POWER PER SECOND / HEAT PER HIT | faster power regeneration (RAY TRACER), more HEAT from each hit (OVERCLOCKER) |
| LIFE PER HIT | heals you as you hit |
| MOVE SPEED | faster on your feet |
| DAMAGE TO ELITES | more damage to elites and bosses |
| PHOTON / NOVA / TRACE / SUPERNOVA DAMAGE (HAMMER / THERMAL SPIKE / FAN SPIN / LN2) | more damage with that skill |

Every GOLDEN SAMPLE carries a power that changes how a skill works. ECC CHASSIS and GOLDEN RATIO drop
for both classes; the rest are for one.

| GOLDEN SAMPLE | Slot | Power |
|---|---|---|
| INFINITE MIRROR | FOCUS | TRACE reflects 3 more times and hits 30% harder after each |
| FERMI LENS | FOCUS | PHOTON pierces every enemy and hits 15% harder for each one |
| QUANTUM TREADS | FEET | BLINK has 2 more charges and fires a nova where you land |
| WHITE DWARF | CHIP | every NOVA that hits takes 0.2 s off SUPERNOVA's cooldown |
| ECC CHASSIS | CHEST | every kill restores 3% life and 3 power (or HEAT) |
| THERMAL GRIPS | HANDS | enemies killed by TRACE explode for 200% weapon damage |
| HALO OF RECURSION | HEAD | NOVA reaches much further and sets enemies burning |
| PHOTON CANNON | HANDS | every 4th PHOTON is a huge bolt that blows up for 400% weapon damage |
| GOLDEN RATIO | CHIP | +10% crit chance, and crits take 0.1 s off every cooldown |

For the OVERCLOCKER:

| GOLDEN SAMPLE | Slot | Power |
|---|---|---|
| THE DELIDDER | WEAPON | every HAMMER swing also sends a shockwave forward for 100% weapon damage |
| THERMAL PASTE MITTS | HANDS | HAMMER builds double HEAT, and every hit at full HEAT heals you |
| NITRO BOOTS | FEET | BOOST has 2 more charges and ends in a THERMAL SPIKE |
| CUSTOM WATERBLOCK | CHEST | FAN SPIN burns half as much HEAT and heals you as it hits |
| MODDED BIOS | HEAD | THERMAL SPIKE reaches 70% further and hits 50% harder |
| DEWAR CORE | CHIP | LN2 cools down twice as fast and its freeze lasts twice as long |

**The GEAR screen** (Select) shows what you're wearing, your 20-slot bag, and your DPS, life and
shielding. Items that would be an upgrade have a green arrow, and the tooltip shows how an item
compares with what you're wearing (DPS and TOUGHNESS). **A / Cross** equips, **X / Square**
salvages an item into bytes, **Y / Triangle** salvages every STOCK and TUNED item that isn't an
upgrade, and on an equipped item **A / Cross** takes it off. STOCK items that aren't upgrades turn
straight into bytes when you pick them up. Bytes are saved with your hero; there's nothing to spend
them on yet.

## Saving

The game saves your hero every minute, on every level up and boss kill, and when you pick **SAVE AND
QUIT** on the pause menu. Each class's hero is kept separately in the same save file; a save from
version 0.2 (one RAY TRACER) carries over as your RAY TRACER, and a copy of the old file is kept next
to it as `rootaccess.json.v1`. **CONTINUE** on the title menu puts you on a freshly generated floor of the
page you'd reached. Leave the game alone for three minutes and it saves and goes back to the title screen, where a
demo plays itself.

## On the PiTower

After `sudo ./install.sh` ROOT ACCESS is in the scene cycle after CACHE PRIZES.

- Pick **PLAY ROOT ACCESS** on any other OVERCLOCK game's title menu, or run `screen-style rootaccess`.
  Its own title menu lists the other games, and **EXIT GAME** goes back to the scene you were on
  before the games.
- **Start** on a gamepad opens whichever OVERCLOCK game you played last.
- 30 frames a second on a Raspberry Pi 5. The game uses about 9 ms of each 33 ms frame for its
  simulation, lighting, glow and particles, with a hundred or more monsters awake.
- Sound works like the other games: through whatever the Pi's desktop uses, Bluetooth included.
- On the case LEDs, half the strip is your life (red) and half your power (blue) or HEAT (orange),
  like the globes, with flashes for hits, novas and spikes, supernovas and LN2, and elites, and a gold sweep for a GOLDEN SAMPLE, a level
  up or the boss going down.
- Your heroes are saved in `/var/lib/pitower-screen/rootaccess.json`.
- `cd /opt/pitower-screen && python3 -m rootaccess.bench` measures how long frames take with
  growing hordes (`--fx` adds novas and supernovas; `--oc` plays an OVERCLOCKER, whose `--fx` is
  THERMAL SPIKES and LN2). The running game logs its own frame timing to
  `journalctl -u lcd_script` every 30 seconds.
- Debugging aid: `touch /var/lib/pitower-screen/rootaccess-snap` saves the next frame as
  `/var/lib/pitower-screen/rootaccess-snap.png`.

## On a PC

Set up Python as in [OVERCLOCK's PC steps](OVERCLOCK.md#on-a-pc), then:

```
python pc/play_rootaccess.pyw
```

- The mouse aims: hold the left button for PHOTON (HAMMER) and the right button for TRACE (FAN SPIN).
- **F11** toggles fullscreen, **F12** saves a screenshot to `pc/screenshots/`, **F3** shows frame
  timings.
- `python pc/play_rootaccess.pyw --bot` lets the bot play a hero of its own (saved separately).
- The strip on the right of the window previews the case's 35 LEDs.
- Your heroes are saved in `pc/save/rootaccess.json`.
