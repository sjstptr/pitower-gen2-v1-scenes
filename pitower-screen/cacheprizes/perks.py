"""Chips soldered onto the contestant between rounds. Each player is offered three and picks one."""
import math

import pygame

from overclock import font
from .const import rng

# id: (name, max stacks, weight, colour, label on the chip, description)
CHIPS = {
    "DASHCELL": ("DASH CELL", 2, 10, (120, 240, 255), "DASH+", "+1 DASH CHARGE"),
    "QUICK": ("QUICK FEET", 2, 9, (150, 255, 220), "QUICK", "DASHES RECHARGE 25% FASTER"),
    "STRIKE": ("DASH STRIKE", 1, 6, (255, 160, 90), "STRIKE", "DASHING THROUGH ENEMIES HURTS THEM"),
    "ARMOR": ("ARMOR PLATE", 2, 8, (120, 200, 255), "ARMOR", "+1 MAX SIGNAL BAR, REFILLED NOW"),
    "REGEN": ("SELF REPAIR", 1, 6, (90, 255, 140), "REPAIR", "A LOST SIGNAL BAR COMES BACK EVERY 20 SECONDS"),
    "CLK": ("CLOCK BOOST", 3, 9, (90, 220, 255), "CLK+", "FIRE RATE +15%"),
    "DMG": ("DAMAGE AMP", 3, 9, (255, 90, 90), "DMG+", "DAMAGE +15%"),
    "AMMO": ("AMMO BELT", 2, 8, (255, 220, 80), "AMMO", "PICKED-UP WEAPONS HOLD 50% MORE SHOTS"),
    "FIRMWARE": ("FIRMWARE", 1, 5, (255, 255, 160), "FW UP", "+1 LEVEL TO YOUR WEAPONS, AND NEW ONES START AT LV2"),
    "MAGNET": ("MAGNET COIL", 2, 7, (255, 200, 90), "MAGNET", "PULLS PRIZES AND CACHE IN FROM FURTHER AWAY"),
    "LUCKY": ("LUCKY PIN", 2, 6, (120, 255, 140), "LUCKY", "MORE DROPS, AND WEAPON PODS YOU DON'T HAVE YET"),
    "BAY": ("BOMB BAY", 2, 7, (90, 140, 255), "BOMBS", "+1 BOMB NOW, AND AT THE START OF EVERY ROUND"),
    "SERVO": ("SERVO MOTOR", 2, 7, (120, 255, 160), "SERVO", "MOVE 10% FASTER"),
    "HEATSINK": ("HEATSINK", 2, 6, (255, 150, 60), "HSINK", "OVERCLOCK LASTS 3 SECONDS LONGER"),
    "GRAZE": ("CLOSE CALLER", 1, 6, (255, 255, 255), "CLOSE", "CLOSE CALLS AND KILLS FILL OVERCLOCK FASTER"),
    "CHAIN": ("HYPE MAN", 2, 6, (255, 120, 200), "HYPE", "YOUR COMBO LASTS HALF A SECOND LONGER"),
    "SAFE": ("SAFE MODE", 1, 4, (150, 170, 255), "SAFE", "IF A HIT WOULD FINISH YOU AND YOU HAVE A BOMB, IT BOMBS"),
    "ONEUP": ("SPARE CORE", 99, 3, (90, 230, 110), "1UP", "+1 LIFE"),
}


def offer(p, n=3):
    pool = [k for k, v in CHIPS.items() if p.chips.get(k, 0) < v[1]]
    picks = []
    # the first offer always has a dash chip in it
    if not p.chips:
        first = rng.choice(("DASHCELL", "QUICK"))
        picks.append(first)
        pool.remove(first)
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


def apply(p, chip):
    p.chips[chip] = p.chips.get(chip, 0) + 1
    if chip == "ARMOR":
        p.hp_max += 1
        p.hp = p.hp_max
    elif chip == "BAY":
        p.bombs += 1
    elif chip == "ONEUP":
        p.lives += 1
    elif chip == "DASHCELL":
        p.dash_charges = p.dash_max()
    elif chip == "FIRMWARE":
        for slot in p.weapons.values():
            slot[0] = min(3, slot[0] + 1)


def draw_chip(surf, cx, cy, chip, selected, t):
    name, _, _, col, label, _ = CHIPS[chip]
    w, h = 50, 30
    lift = -3 if selected else 0
    x, y = cx - w // 2, cy - h // 2 + lift
    if selected:
        k = 0.6 + 0.4 * math.sin(t * 0.15)
        pygame.draw.rect(surf, tuple(int(c * 0.5 * k) for c in col), (x - 6, y - 6, w + 12, h + 12), border_radius=6)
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
