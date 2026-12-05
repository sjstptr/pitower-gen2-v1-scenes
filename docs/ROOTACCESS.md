# OVERCLOCK: ROOT ACCESS

The fourth OVERCLOCK game, and the one that works the Pi 5 hardest: an isometric action RPG on the
case's 240x320 front screen. You're a RAY TRACER, a caster who fights with light, hacking down
through the rings of the machine. Every floor is generated fresh, with dynamic lighting, fog of war,
packs of elites, caches full of loot, and a boss waiting at the bottom. Level up, unlock skill
variants, chase GOLDEN SAMPLE gear that changes how your skills work, and go deeper for harder
monsters and better drops.

<p align="center">
  <img src="images/rootaccess-gameplay.gif" width="300" alt="ROOT ACCESS: the RAY TRACER holding a corridor against a horde with TRACE beams and a SUPERNOVA">
</p>

![ROOT ACCESS: eight moments from a run](images/rootaccess-showcase.png)

This is version 0.2, a vertical slice: one class (the RAY TRACER) and one area (THE SWAP and its
boss), played through four rings of difficulty. More classes and areas are planned. Like the other
games it has no image or audio files: every sprite, light and tune is made in code.

## Controls

The left stick moves. Skills aim at the enemy you're facing, or wherever you push the right stick.

| Action | Xbox-style pad | PlayStation pad | Keyboard and mouse (PC) |
|---|---|---|---|
| Move | left stick or d-pad | left stick or d-pad | WASD |
| Aim (and fire PHOTON) | right stick | right stick | the mouse, or the arrow keys |
| PHOTON (hold) | RB | R1 | left mouse button |
| NOVA | LB | L1 | Q or 1 |
| BLINK | LT | L2 | Space or Shift |
| TRACE (hold) | RT | R2 | right mouse button or 2 |
| SUPERNOVA | Y | Triangle | F or 3 |
| COOLANT (heal) | X | Square | R or 4 |
| Open, use, pick, OK | A | Cross | E |
| Back | B | Circle | Esc |
| Pause | Start | Start | Enter or P |
| GEAR and SKILLS | Back | Select | I or Tab |

Loot is picked up by walking over it. Walk up to a cache, a PATCH shrine or the way down and press
**A / Cross**.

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
slots: **FOCUS** (your weapon: wands, staves, rods and orbs, each with its own speed and damage),
**HEAD**, **CHEST**, **HANDS**, **FEET** and **CHIP**.

| Stat | What it does |
|---|---|
| COMPUTE | +1% damage per point |
| UPTIME | +8 life per point |
| SHIELDING | less damage taken |
| CRIT CHANCE, CRIT DAMAGE | critical hits |
| CLOCK SPEED | attack speed |
| COOLDOWNS | shorter cooldowns |
| POWER PER SECOND | faster power regeneration |
| LIFE PER HIT | heals you as you hit |
| MOVE SPEED | faster on your feet |
| DAMAGE TO ELITES | more damage to elites and bosses |
| PHOTON / NOVA / TRACE / SUPERNOVA DAMAGE | more damage with that skill |

Every GOLDEN SAMPLE carries a power that changes how a skill works:

| GOLDEN SAMPLE | Slot | Power |
|---|---|---|
| INFINITE MIRROR | FOCUS | TRACE reflects 3 more times and hits 30% harder after each |
| FERMI LENS | FOCUS | PHOTON pierces every enemy and hits 15% harder for each one |
| QUANTUM TREADS | FEET | BLINK has 2 more charges and fires a nova where you land |
| WHITE DWARF | CHIP | every NOVA that hits takes 0.2 s off SUPERNOVA's cooldown |
| ECC CHASSIS | CHEST | every kill restores 3% life and 3 power |
| THERMAL GRIPS | HANDS | enemies killed by TRACE explode for 200% weapon damage |
| HALO OF RECURSION | HEAD | NOVA reaches much further and sets enemies burning |
| PHOTON CANNON | HANDS | every 4th PHOTON is a huge bolt that blows up for 400% weapon damage |
| GOLDEN RATIO | CHIP | +10% crit chance, and crits take 0.1 s off every cooldown |

**The GEAR screen** (Select) shows what you're wearing, your 20-slot bag, and your DPS, life and
shielding. Items that would be an upgrade have a green arrow, and the tooltip shows how an item
compares with what you're wearing (DPS and TOUGHNESS). **A / Cross** equips, **X / Square**
salvages an item into bytes, **Y / Triangle** salvages every STOCK and TUNED item that isn't an
upgrade, and on an equipped item **A / Cross** takes it off. STOCK items that aren't upgrades turn
straight into bytes when you pick them up. Bytes are saved with your hero; there's nothing to spend
them on yet.

## Saving

The game saves your hero every minute, on every level up and boss kill, and when you pick **SAVE AND
QUIT** on the pause menu. **CONTINUE** on the title menu puts you on a freshly generated floor of the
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
- On the case LEDs, half the strip is your life (red) and half your power (blue), like the globes,
  with flashes for hits, novas, supernovas and elites, and a gold sweep for a GOLDEN SAMPLE, a level
  up or the boss going down.
- Your hero is saved in `/var/lib/pitower-screen/rootaccess.json`.
- `cd /opt/pitower-screen && python3 -m rootaccess.bench` measures how long frames take with
  growing hordes (`--fx` adds novas and supernovas). The running game logs its own frame timing to
  `journalctl -u lcd_script` every 30 seconds.
- Debugging aid: `touch /var/lib/pitower-screen/rootaccess-snap` saves the next frame as
  `/var/lib/pitower-screen/rootaccess-snap.png`.

## On a PC

Set up Python as in [OVERCLOCK's PC steps](OVERCLOCK.md#on-a-pc), then:

```
python pc/play_rootaccess.pyw
```

- The mouse aims: hold the left button for PHOTON and the right button for TRACE.
- **F11** toggles fullscreen, **F12** saves a screenshot to `pc/screenshots/`, **F3** shows frame
  timings.
- `python pc/play_rootaccess.pyw --bot` lets the bot play a hero of its own (saved separately).
- The strip on the right of the window previews the case's 35 LEDs.
- Your hero is saved in `pc/save/rootaccess.json`.
