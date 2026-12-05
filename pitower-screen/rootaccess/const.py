"""Sizes and tables shared across ROOT ACCESS."""
W, H = 240, 320                # the case screen
TW, TH = 24, 12                # an isometric floor tile: a 24x12 diamond
HW, HH = TW // 2, TH // 2
WALL_H = 18                    # how tall a wall block stands
STUB_H = 4                     # a wall cut away so you can see the player behind it
GW = GH = 64                   # dungeon size in tiles
CAM_X, CAM_Y = W // 2, 176     # where the player stands on screen
LQ = 4                         # the light and glow buffers are 1/LQ of the screen each way
QW, QH = W // LQ, H // LQ
LED_COUNT = 35

FLOOR, WALL, ROCK = 0, 1, 2

# enemy kinds: name, speed (tiles/s), hp, radius (tiles), damage, spark colour, xp
KINDS = [
    ("ZOMBIE PROCESS", 1.35, 14.0, 0.30, 5.0, (120, 255, 140), 2),
    ("THREAD", 2.7, 6.0, 0.22, 2.5, (210, 120, 255), 1),
    ("BLOATWARE", 1.0, 70.0, 0.46, 12.0, (255, 150, 40), 8),
    ("SPAMBOT", 1.7, 12.0, 0.28, 6.0, (255, 90, 170), 3),
    ("OOM KILLER", 1.8, 3200.0, 0.72, 20.0, (255, 60, 50), 240),
]
ZOMBIE, THREAD, BLOAT, SPAM, BOSS = range(5)

# elite ranks and their multipliers (hp, damage, xp)
NORMAL, CHAMPION, RARE, MINION, BOSSRANK = range(5)
RANK_HP = [1.0, 2.6, 3.6, 1.4, 1.0]
RANK_DMG = [1.0, 1.3, 1.45, 1.15, 1.0]
RANK_XP = [1.0, 5.0, 10.0, 2.0, 1.0]
RANK_COLS = [None, (90, 150, 255), (255, 220, 70), (255, 200, 120), (255, 70, 60)]

# elite powers, a bitmask
OVERCLOCKED, FIREWALLED, CORRUPTING, ARCING, MORTAR = 1, 2, 4, 8, 16
POWERS = [(OVERCLOCKED, "OVERCLOCKED"), (FIREWALLED, "FIREWALLED"), (CORRUPTING, "CORRUPTING"),
          (ARCING, "ARCING"), (MORTAR, "MORTAR")]
RARE_A = ["DEADLOCK", "SEGFAULT", "HEAP SPRAY", "BIT ROT", "NULL DEREF", "RACE CONDITION", "STACK SMASH",
          "ZERO DAY", "PAGE FAULT", "BUFFER OVERRUN", "ORPHAN", "DOUBLE FREE"]
RARE_B = ["THE UNYIELDING", "THE HUNGRY", "THE FORKED", "THE CORRUPT", "THE UNSIGNED", "THE LEAKY",
          "THE VOLATILE", "THE DANGLING", "THE RECURSIVE", "THE DETACHED"]

# the rings of the machine: deeper rings hit harder and pay better
RINGS = [3, 2, 1, 0]
RING_HP = {3: 1.0, 2: 1.8, 1: 3.2, 0: 5.5}
RING_DMG = {3: 1.0, 2: 1.5, 1: 2.2, 0: 3.2}
RING_XP = {3: 1.0, 2: 1.6, 1: 2.4, 0: 3.4}
RING_LOOT = {3: 1.0, 2: 1.4, 1: 1.9, 0: 2.6}
RING_NAMES = {3: "USERLAND", 2: "DRIVERS", 1: "SERVICES", 0: "KERNEL"}
AREA = "THE SWAP"
PAGES = 3                      # dungeon floors before the boss's arena
BOSS_PAGE = PAGES + 1
