"""Shared numbers: the studio's geometry, rounds, difficulties, weapons, prizes and small helpers."""
import math
import random

W, H = 240, 320            # the PiTower screen, portrait
TPS = 60                   # game ticks per second
LED_COUNT = 35             # case LEDs on the Pi
TAU = 2 * math.pi
rng = random.Random()

# The studio: a HUD bar on top, then a walled room with a door in the middle of each wall.
TOP = 24                   # HUD height
WALL = 8
FX0, FX1 = WALL, W - WALL                  # floor, x
FY0, FY1 = TOP + WALL, H - WALL            # floor, y
CX, CY = W // 2, (FY0 + FY1) // 2          # floor centre (120, 172)
DOOR = 15                                  # half the width of a doorway
SIDES = ("N", "E", "S", "W")
OPP = {"N": "S", "S": "N", "E": "W", "W": "E"}
DIRV = {"N": (0, -1), "S": (0, 1), "W": (-1, 0), "E": (1, 0)}
# Where each door's gap is centred (on the inner edge of the wall).
DOOR_AT = {"N": (CX, FY0), "S": (CX, FY1), "W": (FX0, CY), "E": (FX1, CY)}


def door_spawn(side, k=0.0):
    """A point just outside the floor in a doorway; k in -1..1 spreads along the gap."""
    x, y = DOOR_AT[side]
    dx, dy = DIRV[side]
    off = k * (DOOR - 5)
    return x + dx * 6 + (off if dx == 0 else 0), y + dy * 6 + (off if dy == 0 else 0)


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


def scale_rgb(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


def dist2(ax, ay, bx, by):
    return (ax - bx) ** 2 + (ay - by) ** 2


# The show's four rounds, in play order. col: neon trim; floor: tile colour; led: case LED colour.
ROUNDS = [
    {"name": "L1 CACHE", "sub": "THE FAST LANE", "col": (70, 210, 255), "col2": (255, 90, 210),
     "floor": (16, 22, 48), "led": (0.15, 0.55, 1.0), "boss": "WHEEL", "rooms": 3, "song": "round0"},
    {"name": "L2 CACHE", "sub": "PRIME TIME", "col": (255, 80, 210), "col2": (120, 230, 255),
     "floor": (40, 14, 44), "led": (1.0, 0.2, 0.75), "boss": "CAMERA", "rooms": 4, "song": "round1"},
    {"name": "L3 CACHE", "sub": "THE BIG LEAGUES", "col": (255, 200, 60), "col2": (255, 90, 60),
     "floor": (42, 28, 12), "led": (1.0, 0.7, 0.15), "boss": "LAUGH", "rooms": 4, "song": "round2"},
    {"name": "MAIN MEMORY", "sub": "THE SPONSOR'S STUDIO", "col": (255, 70, 80), "col2": (255, 240, 240),
     "floor": (44, 12, 18), "led": (1.0, 0.12, 0.15), "boss": "KING", "rooms": 4, "song": "round3"},
]

DIFFICULTIES = {
    "EASY": {"lives": 5, "hp": 4, "spawn": 0.72, "speed": 0.88, "fire": 0.7, "bullet": 0.85, "score": 0.5,
             "boss_hp": 0.75},
    "NORMAL": {"lives": 3, "hp": 3, "spawn": 1.0, "speed": 1.0, "fire": 1.0, "bullet": 1.0, "score": 1.0,
               "boss_hp": 1.0},
    "HARD": {"lives": 3, "hp": 3, "spawn": 1.3, "speed": 1.1, "fire": 1.35, "bullet": 1.12, "score": 1.6,
             "boss_hp": 1.3},
}
DIFF_ORDER = ["EASY", "NORMAL", "HARD"]

# Weapons you pick up and cycle through with L1. The BLASTER is always there and never runs dry.
WEAPONS = ["SPREAD", "LASER", "ROCKET", "PLASMA", "DISC"]
WEAPON_COL = {"BLASTER": (150, 235, 255), "SPREAD": (255, 220, 70), "LASER": (255, 80, 220),
              "ROCKET": (255, 140, 50), "PLASMA": (120, 255, 140), "DISC": (170, 130, 255)}
WEAPON_LETTER = {"BLASTER": "B", "SPREAD": "S", "LASER": "L", "ROCKET": "R", "PLASMA": "P", "DISC": "D"}
WEAPON_INFO = {
    "SPREAD": "A FAN OF SHOTS. 3, 5, THEN 7 WIDE.",
    "LASER": "PIERCING BOLTS THAT GO THROUGH A CROWD.",
    "ROCKET": "SLOW, BUT THEY BLOW UP. BIG SPLASH.",
    "PLASMA": "SHORT RANGE FIRE HOSE. MELTS HORDES.",
    "DISC": "SAW DISCS THAT BOUNCE OFF THE WALLS.",
}
LEVEL_MAX = 3
SHOTS_PER_FILL = {"SPREAD": 110, "LASER": 140, "ROCKET": 55, "PLASMA": 320, "DISC": 90}

# Prizes that turn up on the studio floor: (id, name on screen, points, how common).
PRIZES = [
    ("RAM", "A RAM KIT", 1000, 10),
    ("SSD", "AN SSD", 1500, 8),
    ("MOUSE", "A GAMING MOUSE", 2000, 7),
    ("COOLER", "A CPU COOLER", 2000, 6),
    ("KEYBOARD", "AN RGB KEYBOARD", 2500, 6),
    ("HEADSET", "A VR HEADSET", 3500, 4),
    ("CHAIR", "A GAMING CHAIR", 4000, 3),
    ("GPU", "A GOLDEN GPU", 7500, 1.5),
    ("PITOWER", "A BRAND NEW PITOWER", 10000, 0.6),
]
PRIZE_BY_ID = {p[0]: p for p in PRIZES}

# Timed power-ups (seconds) and other pickups.
POWER_TIME = {"ORBIT": 12, "SHIELD": 8, "SPEED": 12, "MAGNET": 14}
PLAYER_COL = [(110, 230, 255), (255, 120, 200)]
PLAYER_COL2 = [(40, 120, 230), (200, 50, 140)]
