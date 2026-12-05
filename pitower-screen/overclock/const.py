"""Shared numbers and small helpers."""
import math
import random

W, H = 240, 320            # the PiTower screen, portrait
TPS = 60                   # game ticks per second
LED_COUNT = 35             # case LEDs on the Pi
SCROLL = 0.5               # background pixels per tick

TAU = 2 * math.pi
rng = random.Random()


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def lerp(a, b, t):
    return a + (b - a) * t


def ease_out(t):
    t = clamp(t, 0.0, 1.0)
    return 1 - (1 - t) * (1 - t)


def ease_in_out(t):
    t = clamp(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def angle_to(x0, y0, x1, y1):
    return math.atan2(y1 - y0, x1 - x0)


def mix(c1, c2, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


def scale_rgb(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


# Stage names, colours and bosses, in play order.
STAGES = [
    {"name": "BOOT SECTOR", "sub": "MOTHERBOARD", "boss": "ROOTKIT", "led": (0.10, 0.55, 0.22)},
    {"name": "MEMORY LANE", "sub": "DDR BANKS", "boss": "MEMORY LEAK", "led": (0.40, 0.18, 0.80)},
    {"name": "PACKET STORM", "sub": "NETWORK BUS", "boss": "MAN IN THE MIDDLE", "led": (0.05, 0.60, 0.85)},
    {"name": "THERMAL ZONE", "sub": "COOLING LOOP", "boss": "THERMAL RUNAWAY", "led": (0.95, 0.40, 0.08)},
    {"name": "THE CORE", "sub": "CPU DIE", "boss": "KERNEL PANIC", "led": (0.95, 0.75, 0.20)},
]

DIFFICULTIES = {
    # lives, bullet speed, fire rate, extra bullets in patterns
    "EASY": {"lives": 5, "bspeed": 0.78, "rate": 0.70, "density": 0.75, "score": 0.5},
    "NORMAL": {"lives": 3, "bspeed": 1.00, "rate": 1.00, "density": 1.00, "score": 1.0},
    "HARD": {"lives": 3, "bspeed": 1.18, "rate": 1.30, "density": 1.30, "score": 1.6},
}
DIFF_ORDER = ["EASY", "NORMAL", "HARD"]
