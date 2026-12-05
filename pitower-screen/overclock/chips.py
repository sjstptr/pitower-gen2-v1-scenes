"""Perk chips, offered three at a time after each boss. Pick one to solder onto the ship."""
import math

import pygame

from . import font
from .const import rng

# id: (name, max stacks, weight, colour, description)
CHIPS = {
    "CLK": ("CLOCK BOOST", 3, 10, (90, 220, 255), "FIRE RATE +15%"),
    "DMG": ("DAMAGE AMP", 3, 10, (255, 90, 90), "DAMAGE +20%"),
    "SERVO": ("SERVO MOTOR", 2, 8, (120, 255, 160), "MOVE SPEED +12%"),
    "MAGNET": ("MAGNET COIL", 2, 8, (255, 220, 80), "PULLS IN BITS FROM FURTHER AWAY"),
    "HEATSINK": ("HEATSINK", 2, 7, (255, 150, 60), "OVERCLOCK LASTS 3 SECONDS LONGER"),
    "CAP": ("CAPACITOR", 2, 7, (90, 140, 255), "+1 BOMB NOW AND +1 BOMB SLOT"),
    "SHIELD": ("SHIELD CELL", 2, 6, (120, 200, 255), "SOAKS UP ONE HIT EVERY STAGE"),
    "DRONE": ("DRONE BAY", 2, 6, (170, 240, 255), "A WINGMAN DRONE THAT FIRES WITH YOU"),
    "PIERCE": ("PIERCER", 2, 6, (220, 220, 255), "SHOTS PASS THROUGH ONE MORE ENEMY"),
    "GRAZER": ("GRAZE SENSOR", 1, 6, (255, 255, 255), "WIDER GRAZE, DOUBLE OVERCLOCK CHARGE"),
    "SCAV": ("SCAVENGER", 2, 7, (255, 200, 120), "KILLS DROP 50% MORE BITS"),
    "CRIT": ("CRIT CHIP", 2, 6, (255, 230, 90), "12% CHANCE A HIT DOES 3X DAMAGE"),
    "WATCHDOG": ("WATCHDOG", 1, 4, (150, 170, 255), "IF YOU'D DIE WITH A BOMB, IT BOMBS"),
    "LUCKY": ("LUCKY PIN", 1, 5, (120, 255, 140), "WEAPON PODS START AS YOUR WEAPON"),
    "ONEUP": ("SPARE CORE", 99, 3, (90, 230, 110), "+1 LIFE"),
}


LABELS = {"CLK": "CLK+", "DMG": "DMG+", "HEATSINK": "HSINK", "WATCHDOG": "WDOG", "GRAZER": "GRAZE",
          "ONEUP": "1UP"}


def offer(run, n=3):
    pool = [k for k, v in CHIPS.items() if run.chips.get(k, 0) < v[1]]
    picks = []
    while pool and len(picks) < n:
        tot = sum(CHIPS[k][2] for k in pool)
        x = rng.uniform(0, tot)
        for k in pool:
            x -= CHIPS[k][2]
            if x <= 0:
                picks.append(k)
                pool.remove(k)
                break
    return picks


def apply(run, chip):
    run.chips[chip] = run.chips.get(chip, 0) + 1
    if chip == "CAP":
        run.max_bombs += 1
        run.bombs += 1
    elif chip == "SHIELD":
        run.shield += 1
    elif chip == "ONEUP":
        run.lives += 1


def draw_chip(surf, cx, cy, chip, selected, t, scale=1.0):
    name, _, _, col, _ = CHIPS[chip]
    w, h = int(46 * scale), int(30 * scale)
    lift = -3 if selected else 0
    x, y = cx - w // 2, cy - h // 2 + lift
    if selected:
        glow = pygame.Surface((w + 16, h + 16))
        k = 0.6 + 0.4 * math.sin(t * 0.15)
        pygame.draw.rect(glow, tuple(int(c * 0.35 * k) for c in col), (0, 0, w + 16, h + 16), border_radius=8)
        surf.blit(glow, (x - 8, y - 8), special_flags=pygame.BLEND_ADD)
    for i in range(6):                     # legs
        px = x + 5 + i * (w - 10) // 5
        pygame.draw.rect(surf, (190, 190, 200), (px - 1, y - 3, 3, 4))
        pygame.draw.rect(surf, (190, 190, 200), (px - 1, y + h - 1, 3, 4))
    pygame.draw.rect(surf, (6, 6, 10), (x - 1, y - 1, w + 2, h + 2))
    pygame.draw.rect(surf, (30, 30, 38), (x, y, w, h))
    pygame.draw.rect(surf, col, (x, y + h - 5, w, 3))
    pygame.draw.circle(surf, (70, 70, 80), (x + 4, y + 4), 2)
    label = LABELS.get(chip, chip)
    font.draw(surf, label, cx, y + 8, col if selected else tuple(int(c * 0.7) for c in col), align="center",
              outline=None)
