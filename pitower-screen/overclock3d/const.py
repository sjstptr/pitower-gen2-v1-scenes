"""Shared numbers for OVERCLOCK: THIRD DIMENSION.

World units: x right, y up, z forward (into the screen), all measured from the camera, which rides the
tunnel at a steady speed. The tunnel's walls are RT from its centre line; the ship stays within RC of it
and between ZMIN and ZMAX in front of the camera.
"""
import math
import random

W, H = 240, 320            # the PiTower screen, portrait (logical pixels; drawing scales by the render scale)
TPS = 60
LED_COUNT = 35
TAU = 2 * math.pi
rng = random.Random()

RT = 10.0                  # tunnel radius
RC = 7.4                   # how far the ship can stray from the centre line
ZMIN, ZMAX, ZSTART = 7.0, 16.0, 10.0
NEAR, FAR = 1.0, 168.0
SPAWN_Z = 150.0
V = 0.9                    # tunnel speed, units per tick
RING_GAP = 8.0
F = 236.0                  # focal length: logical px per unit at depth 1 (from the camera)
CAM_BACK = 10.0            # the camera sits this far behind z=0, so the ship (z ~10) is 20 units away
ZCLIP = NEAR - CAM_BACK + 0.5   # nearest depth that still gets drawn
CX, CY = 120, 132          # vanishing point on screen
CAM_FOLLOW = 0.42          # how much of the ship's sideways movement the camera copies
CAM_UP = 5.0               # the camera sits this far above the ship's line


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


def scale_rgb(c, k):
    return (min(255, max(0, int(c[0] * k))), min(255, max(0, int(c[1] * k))), min(255, max(0, int(c[2] * k))))


def fog(z):
    """Brightness for something at depth z: full near the ship, fading into the distance."""
    k = clamp(1.25 - z / 110.0, 0.0, 1.0)
    return 0.05 + 0.95 * k * k


# Stages: name, subtitle, boss, tunnel shape and colours, LED base colour.
STAGES = [
    {"name": "PCIE LANE", "sub": "THE BUS", "boss": "BUS MASTER", "shape": ("poly", 20, 0.0),
     "ring": (0, 225, 255), "spoke": (40, 255, 150), "accent": (255, 60, 220), "bend": 0.5, "twist": 0.0,
     "led": (0.0, 0.55, 0.65)},
    {"name": "VERTEX SHADER", "sub": "GEOMETRY", "boss": "TESSELLATOR", "shape": ("poly", 4, math.pi / 4),
     "ring": (255, 60, 220), "spoke": (150, 90, 255), "accent": (0, 230, 255), "bend": 0.7, "twist": 0.0025,
     "led": (0.55, 0.1, 0.6)},
    {"name": "RASTERIZER", "sub": "SCANLINES", "boss": "SCREEN TEAR", "shape": ("planes",),
     "ring": (255, 140, 40), "spoke": (255, 60, 170), "accent": (255, 230, 90), "bend": 0.6, "twist": 0.0,
     "led": (0.75, 0.3, 0.05)},
    {"name": "Z-BUFFER", "sub": "DEPTH TEST", "boss": "Z-FIGHTER", "shape": ("poly", 6, 0.0),
     "ring": (90, 140, 255), "spoke": (210, 225, 255), "accent": (120, 255, 200), "bend": 0.8, "twist": -0.002,
     "led": (0.15, 0.25, 0.8)},
    {"name": "SHADER CORE", "sub": "THE GPU DIE", "boss": "BLACK SCREEN", "shape": ("poly", 8, math.pi / 8),
     "ring": (255, 60, 40), "spoke": (255, 190, 60), "accent": (255, 255, 255), "bend": 1.2, "twist": 0.004,
     "led": (0.8, 0.12, 0.05)},
]

DIFFICULTIES = {
    # lives, enemy bullet speed, fire rate, pattern density, score multiplier
    "EASY": {"lives": 5, "bspeed": 0.8, "rate": 0.7, "density": 0.75, "score": 0.5},
    "NORMAL": {"lives": 3, "bspeed": 1.0, "rate": 1.0, "density": 1.0, "score": 1.0},
    "HARD": {"lives": 3, "bspeed": 1.15, "rate": 1.3, "density": 1.3, "score": 1.6},
}
DIFF_ORDER = ["EASY", "NORMAL", "HARD"]

WEAPONS = ("PULSE", "SCATTER", "RAIL", "SWARM", "ARC")
WEAPON_COL = {"PULSE": (90, 230, 255), "SCATTER": (255, 210, 60), "RAIL": (200, 150, 255),
              "SWARM": (255, 130, 50), "ARC": (150, 255, 200)}
WEAPON_LETTER = {"PULSE": "P", "SCATTER": "S", "RAIL": "R", "SWARM": "M", "ARC": "A"}
WEAPON_INFO = {
    "PULSE": "TWIN LASERS. MORE BOLTS AS IT LEVELS",
    "SCATTER": "SHOTGUN CONE. SHORT RANGE, HUGE UP CLOSE",
    "RAIL": "INSTANT BEAM THROUGH EVERYTHING IN LINE",
    "SWARM": "HOLD FIRE TO LOCK ON, LET GO TO LAUNCH",
    "ARC": "LIGHTNING THAT JUMPS BETWEEN ENEMIES",
}
