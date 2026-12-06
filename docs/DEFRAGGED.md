# OVERCLOCK: DEFRAGGED

The fifth OVERCLOCK game, and the calm one (until it isn't). Remember watching an old disk
defragmenter shuffle coloured blocks around its cluster map? DEFRAGGED turns that map into a
falling-block puzzle. File fragments drop into the drive; fill a row and the defragmenter reads it
and writes it away, and whatever comes loose drops into the gap and can set off a chain of more
clears. One player against the clock, a campaign of messy drives with a boss at the end, or two
players head to head on one screen.

<p align="center">
  <img src="images/defragged-gameplay.gif" width="300" alt="DEFRAGGED: fragments stacking up in the cluster map, then a row clear that sets off a DEFRAG PASS x2">
</p>

![DEFRAGGED: eight moments from the game](images/defragged-showcase.png)

Like the others it has no image or audio files. The cluster map, the FRAGMENTER's face and every
effect are drawn in code. The soundtrack is synthesized too, with a drum kit made from hard drive
seek clicks.

## Controls

Only the d-pad and the face buttons are needed, so any pad works, and so does the keyboard.

| Action | Xbox-style pad | PlayStation pad | Keyboard (PC) |
|---|---|---|---|
| Move | d-pad or left stick | d-pad or left stick | left and right arrows, or A and D |
| Drop faster | down | down | down arrow or S |
| Drop all the way | up | up | up arrow, W or Space |
| Turn clockwise | A | Cross | X or K |
| Turn anticlockwise | B | Circle | Z or J |
| Swap | X, LB or RB | Square, L1 or R1 | C, Shift or L |
| Overclock | Y | Triangle | F or O |
| CHKDSK | LT or RT | L2 or R2 | E, V or I |
| Pause | Start | Start | Enter or P |
| Back | Back | Select | Esc or Backspace |

In the menus, A, Cross or Start picks and B, Circle or Select goes back. Holding left or right
slides the fragment along after a short pause. A fragment sets half a second after it lands, and
moving or turning it on the ground starts that half second again (up to 15 times).

OPTIONS has music and sound volume, LANDING GUIDE (a faint outline of where the fragment will land),
CRT FILTER (dark corners, plus scanlines on a PC), SCREEN SHAKE and, on a PC, LED PREVIEW. Pads that
SDL doesn't recognise can be set up under **CONTROLLER**. The d-pad and stick need no set up.

## How it plays

- **The cluster map.** A drive is 12 clusters wide and 22 tall. Fragments come in at the top: two-
  and three-cluster bits, four-cluster shapes and five-cluster ones, 22 shapes in all. At low speeds
  most are small. As the speed goes up, the five-cluster ones turn up more often, including the
  awkward ones like the plus and the W.
- **Files.** Every fragment belongs to a file, and its colour says which: SYS (blue), EXE (green),
  DLL (purple), DOC (yellow), IMG (pink) or WAV (orange). Fragments of one file tend to come in runs
  of three to six in a row, so the NEXT queue tells you what's worth building.
- **Defragmenting a row.** Fill a row and it's read (red), then written (green), then it's gone. The
  rows above close the gap.
- **The cascade.** After a clear, every loose chunk drops as one piece until it lands: a group of
  touching clusters of one file, or of junk, with nothing under it. If that fills more rows, they
  clear too: **DEFRAG PASS x2**, x3 and so on, and each pass multiplies the points for its rows.
  Fragments of one file stick together, so building in colours sets up chains.
- **CONTIGUOUS.** A cleared row with one file running across two thirds of it (8 clusters in a row,
  on a normal drive) is **CONTIGUOUS!** for a bonus. A row that's all one file is a **WHOLE FILE!**,
  worth three times as much.
- **Junk and bad sectors.** Grey hatched clusters are junk: fragmented data that belongs to no file.
  It clears with a row like anything else, and loose junk drops like a file. Red clusters with an X
  are bad sectors. They never drop, they hold up whatever sits on them, and only a full row or a
  CHKDSK gets rid of them.
- **Swap.** Puts the falling fragment aside and brings in the one you put aside before (or the next
  one, the first time). Once per fragment.
- **OVERCLOCK.** Clears fill the OC meter, and chains, CONTIGUOUS rows and WHOLE FILES fill it
  faster. When it's full, press **Y / Triangle**: for 12 seconds every point counts double and
  fragments fall faster. The case LEDs race orange.
- **CHKDSK.** Spends a charge (the orange boxes beside the map) to scan the bottom three rows and wipe them
  out, and every other bad sector on the drive turns into plain junk. You get a charge for every 30
  rows cleared, and can hold a few.
- **Speed.** Every 10 rows the drive spins up a step, from FLOPPY through 3600, 4200, 5400 and 7200
  RPM, 10K and 15K RPM, SATA SSD, NVME, NVME GEN4 and GEN5, RAMDISK and the L3, L2 and L1 caches to
  REGISTERS, and it still gets faster after that.
- **Disk full.** If a new fragment has no room to come in, or one sets entirely above the map, the
  drive is full and the game ends. The map's border turns red as the stack gets near the top.

### Scoring

| | Points |
|---|---|
| 1, 2, 3, 4 or 5 rows at once | 100, 300, 600, 1,000 (QUAD WRITE) or 1,500 (PENTA WRITE) |
| A DEFRAG PASS | those row points times the pass number |
| CONTIGUOUS | +500 a row (a WHOLE FILE: +1,500) |
| An empty drive after a clear | 5,000 |
| Dropping | 1 a row going faster, 2 a row dropping all the way |

Clears are multiplied by the speed level, and doubled while overclocked.

## Modes

### ENDLESS

Pick a starting speed, from FLOPPY up to L1 CACHE, and keep going until the drive fills. The high
score table keeps the best eight.

### CAMPAIGN

Six badly fragmented drives, each with rows of junk and bad sectors already piled up at the bottom.
Clear every one of those clusters to defragment the drive.

| | Drive | Size | Mess |
|---|---|---|---|
| A: | FLOPPY | 8 x 16 | 4 rows of junk |
| C: | SYSTEM | 12 x 22 | 6 rows, 2 bad sectors |
| D: | GAMES | 12 x 22 | 8 rows, 4 bad sectors |
| E: | BACKUPS | 12 x 22 | 10 rows, 7 bad sectors |
| R: | RAID 0 | 14 x 22 | 9 rows, 6 bad sectors |
| X: | THE FRAGMENTER | 12 x 22 | the boss |

The drives start faster, and have more kinds of file in them, as you go. The tally after a
drive adds a speed bonus for every second under its par time. Then pick one of three utilities to
install for the rest of the run:

| Utility | Effect |
|---|---|
| PREFETCH | see one more fragment coming (twice) |
| BIGGER CACHE | room for one more CHKDSK charge (twice) |
| SPIN DOWN | fragments fall a little slower (twice) |
| TURBO | overclock charges faster (twice) |
| WRITE CACHE | more time before a fragment sets (twice) |
| SMALL FILES | more two- and three-cluster bits (twice) |
| RESTORE POINT | one more try if a drive fills (three times) |
| CHKDSK | a CHKDSK charge, at the start of every drive (four times) |

A run starts with two **restore points**. If a drive fills, roll back to one and start that drive
again; with none left, the run is over.

**THE FRAGMENTER** is a face made of fragmented clusters, and it wrote all of this. Its drive
starts with only a little junk, and the speed never goes up, but every few seconds it attacks,
with two seconds of warning on screen and on the LEDs:

- **WRITE STORM**: two or three rows of junk pushed up from the bottom.
- **BAD BLOCKS**: three to five bad sectors dropped on top of the stack.
- **SCRAMBLE**: the next few fragments are the awkward five-cluster kind.
- **SPIN UP**: fragments fall twice as fast for a while.

Clears wear it down: 4 points a row, times the DEFRAG PASS number, plus extra for CONTIGUOUS rows
and WHOLE FILES, all doubled while you're overclocked. It attacks more often as it weakens. Empty
its health bar to finish the campaign.

Drives you've reached can be played again from the CAMPAIGN menu as **PRACTICE**, with no utilities
and no high score.

### BENCHMARK

Clear 40 rows as fast as you can. The speed starts at FLOPPY and never goes up, so it's all about
how quickly you can place. The table keeps the best times.

### VERSUS

Two drives side by side. Rows you clear land on the other player's drive as junk:

| You clear | They get |
|---|---|
| 1 row | nothing |
| 2, 3, 4 or 5 rows | 1, 2, 3 or 4 rows of junk |
| each DEFRAG PASS after the first | +1 |
| each CONTIGUOUS row or WHOLE FILE | +1 |
| while overclocked | +1 |
| an empty drive | +4 |

Junk on its way shows as a bar beside the drive. Clearing rows before it lands cancels it out, and
whatever's left comes up from the bottom when your next fragment sets, at most 6 rows at a time.
Each junk row has one gap, which sometimes moves. Both drives get the same fragments in the same
order. The first to fill their drive loses the round; first to two rounds wins.

Pick VERSUS, then press **Start** on a second pad to join. With no second player, press Start
again to play the CPU: left and right pick EASY, NORMAL or HARD. On a PC the keyboard counts as a
player too.

Leave the title screen alone for 25 seconds and a demo plays itself: a messy drive in ENDLESS, or
two CPUs in VERSUS.

## On the PiTower

After `sudo ./install.sh` DEFRAGGED is in the scene cycle after ROOT ACCESS.

- Pick it in the launcher (**Select** on a pad, or **LAUNCHER** on any game's title menu), or run
  `screen-style defragged`. **EXIT GAME** goes back to the scene you were on before the games.
- **Start** on a gamepad opens whichever OVERCLOCK game you played last.
- Two pads for VERSUS: both can be plugged in or paired at once.
- It runs at 30 frames a second on the case screen; the game itself updates 60 times a second.
- On the case LEDs the strip fills up as your stack does, row by row in the files' colours, so you
  can see how close to full the drive is from across the room. Clears flash, chains go rainbow,
  overclock races orange, and the FRAGMENTER's attacks strobe a warning. In VERSUS each player gets
  half the strip.
- Sound works like OVERCLOCK's: through whatever the Pi's desktop uses, Bluetooth included.
- Scores and settings are kept in `/var/lib/pitower-screen/defragged.json`.
- Debugging aid: `touch /var/lib/pitower-screen/defragged-snap` saves the next frame as
  `/var/lib/pitower-screen/defragged-snap.png`.

## On a PC

Set up Python as in [OVERCLOCK's PC steps](OVERCLOCK.md#on-a-pc), then:

```
python pc/play_defragged.pyw
```

- With one pad and the keyboard, two people can play VERSUS on one PC.
- **F11** (or Alt+Enter) toggles fullscreen, **F12** saves a screenshot to `pc/screenshots/`, **M** mutes
  the music.
- The strip on the right of the window previews the case's 35 LEDs.
- Scores and settings are kept in `pc/save/defragged.json`.
