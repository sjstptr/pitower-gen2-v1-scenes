"""Chips soldered onto the ship between stages. Three are offered after each boss; pick one."""
import math

import pygame

from overclock import font
from .const import WEAPONS, rng

# id: (name, max stacks, weight, colour, label on the chip, description)
CHIPS = {
    "ROLLCELL": ("ROLL CELL", 2, 10, (120, 240, 255), "ROLL+", "+1 BARREL ROLL CHARGE"),
    "GYRO": ("GYROSCOPE", 2, 10, (150, 255, 220), "GYRO", "BARREL ROLLS RECHARGE 25% FASTER"),
    "MIRROR": ("MIRROR COAT", 1, 6, (200, 240, 255), "MIRROR", "SHOTS YOU ROLL THROUGH FLY BACK AS HOMING BOLTS"),
    "PHASE": ("PHASE SHIFT", 1, 5, (170, 140, 255), "PHASE", "ROLL STRAIGHT THROUGH FIREWALLS UNHARMED"),
    "CLK": ("CLOCK BOOST", 3, 9, (90, 220, 255), "CLK+", "FIRE RATE +15%"),
    "DMG": ("DAMAGE AMP", 3, 9, (255, 90, 90), "DMG+", "DAMAGE +15%"),
    "ARMOR": ("ARMOR PLATE", 2, 8, (120, 200, 255), "ARMOR", "+2 MAX SHIELD, REFILLED NOW"),
    "REGEN": ("SELF REPAIR", 2, 6, (90, 255, 140), "REPAIR", "SHIELD SLOWLY REGENERATES"),
    "CAP": ("CAPACITOR", 2, 7, (90, 140, 255), "CAP", "+1 BOMB NOW AND +1 BOMB SLOT"),
    "HEATSINK": ("HEATSINK", 2, 7, (255, 150, 60), "HSINK", "OVERCLOCK LASTS 3 SECONDS LONGER"),
    "GRAZER": ("GRAZE SENSOR", 1, 6, (255, 255, 255), "GRAZE", "WIDER GRAZE, DOUBLE OVERCLOCK CHARGE"),
    "MAGNET": ("MAGNET COIL", 2, 7, (255, 220, 80), "MAGNET", "PULLS IN PICKUPS FROM FURTHER AWAY"),
    "SERVO": ("SERVO MOTOR", 2, 7, (120, 255, 160), "SERVO", "MOVE SPEED +12%"),
    "DEPTH": ("DEPTH DRIVE", 2, 6, (200, 200, 255), "DEPTH", "MORE RANGE AND SPEED ON THE THROTTLE"),
    "PIERCE": ("PIERCER", 2, 6, (220, 220, 255), "PIERCE", "SHOTS PASS THROUGH ONE MORE ENEMY"),
    "TRACKER": ("TRACKER", 2, 5, (255, 170, 90), "TRACK", "SWARM LOCKS ONE MORE TARGET"),
    "TUNER": ("FIRMWARE", 1, 5, (255, 255, 160), "FW UP", "+1 LEVEL TO EVERY WEAPON YOU OWN"),
    "SCAV": ("SCAVENGER", 2, 6, (255, 200, 120), "SCAV", "KILLS DROP 50% MORE BITS"),
    "WATCHDOG": ("WATCHDOG", 1, 4, (150, 170, 255), "WDOG", "IF A HIT WOULD KILL YOU, BOMB INSTEAD"),
    "LUCKY": ("LUCKY PIN", 1, 5, (120, 255, 140), "LUCKY", "WEAPON PODS START AS ONE YOU LACK"),
    "ONEUP": ("SPARE CORE", 99, 3, (90, 230, 110), "1UP", "+1 LIFE"),
}

LABELS = {k: v[4] for k, v in CHIPS.items()}


def offer(run, n=3):
    pool = [k for k, v in CHIPS.items() if run.chips.get(k, 0) < v[1]]
    if "TRACKER" in pool and "SWARM" not in run.weapons:
        pool.remove("TRACKER")
    picks = []
    # the first offer always has a roll chip in it: that's the new toy
    if not run.chips and "ROLLCELL" in pool:
        picks.append(rng.choice(("ROLLCELL", "GYRO")))
        pool.remove(picks[0])
    while pool and len(picks) < n:
        tot = sum(CHIPS[k][2] for k in pool)
        x = rng.uniform(0, tot)
        for k in pool:
            x -= CHIPS[k][2]
            if x <= 0:
                picks.append(k)
                pool.remove(k)
                break
    rng.shuffle(picks)
    return picks


def apply(run, chip):
    run.chips[chip] = run.chips.get(chip, 0) + 1
    if chip == "CAP":
        run.max_bombs += 1
        run.bombs += 1
    elif chip == "ARMOR":
        run.shield_max += 2
        run.shield = run.shield_max
    elif chip == "ONEUP":
        run.lives += 1
    elif chip == "ROLLCELL":
        run.roll_charges = run.roll_max()
    elif chip == "TUNER":
        for wpn in run.weapons:
            run.weapons[wpn] = min(4, run.weapons[wpn] + 1)


def draw_chip(surf, cx, cy, chip, selected, t):
    """A chip in logical pixels (the UI layer is 240x320)."""
    name, _, _, col, label, _ = CHIPS[chip]
    w, h = 50, 30
    lift = -3 if selected else 0
    x, y = cx - w // 2, cy - h // 2 + lift
    if selected:
        k = 0.6 + 0.4 * math.sin(t * 0.15)
        pygame.draw.rect(surf, tuple(int(c * 0.5 * k) for c in col) + (160,), (x - 6, y - 6, w + 12, h + 12),
                         border_radius=6)
    for i in range(6):
        px = x + 5 + i * (w - 10) // 5
        pygame.draw.rect(surf, (190, 190, 200), (px - 1, y - 3, 3, 4))
        pygame.draw.rect(surf, (190, 190, 200), (px - 1, y + h - 1, 3, 4))
    pygame.draw.rect(surf, (6, 6, 10), (x - 1, y - 1, w + 2, h + 2))
    pygame.draw.rect(surf, (30, 30, 38), (x, y, w, h))
    pygame.draw.rect(surf, col, (x, y + h - 5, w, 3))
    pygame.draw.circle(surf, (70, 70, 80), (x + 4, y + 4), 2)
    font.draw(surf, label, cx, y + 9, col if selected else tuple(int(c * 0.7) for c in col), align="center",
              outline=None)


__all__ = ["CHIPS", "LABELS", "offer", "apply", "draw_chip", "WEAPONS"]
