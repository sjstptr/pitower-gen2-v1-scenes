"""Everything small that isn't a person: explosions, smoke, sparks, muzzle flashes, crates and pickups,
the logo. All drawn in code once and cached.
"""
import math
import random

import pygame

from overclock import font
from .const import INK, scale_rgb
from .rig import outline, pixmap

_rng = random.Random(7)

# ---------------------------------------------------------------- explosions
BOOM_COLS = [(255, 255, 230), (255, 236, 130), (255, 180, 60), (240, 110, 40), (170, 60, 40), (90, 70, 70),
             (60, 56, 60)]


def _boom_frames(r, n, seed):
    """A fireball that blooms and burns down into smoke: n frames, about 2.4r across."""
    rng = random.Random(seed)
    blobs = [(rng.uniform(-0.6, 0.6), rng.uniform(-0.7, 0.3), rng.uniform(0.45, 0.85)) for _ in range(9)]
    size = int(r * 2.8) + 4
    frames = []
    for k in range(n):
        t = k / (n - 1)
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        c = size // 2
        grow = min(1.0, 0.45 + t * 2.2)
        rise = t * r * 0.5
        for i, (bx, by, br) in enumerate(blobs):
            rr = r * br * grow * (1 - 0.25 * t)
            heat = t * 1.25 + i * 0.03
            layers = ((1.0, min(6, int(heat * 6) + 2)), (0.72, min(6, int(heat * 6) + 1)),
                      (0.45, min(6, int(heat * 6))))
            for kk, ci in layers:
                if rr * kk < 1:
                    continue
                if t > 0.7 and kk < 1:
                    continue
                pygame.draw.circle(s, BOOM_COLS[ci], (int(c + bx * r * grow), int(c + by * r * grow - rise)),
                                   max(1, int(rr * kk)))
        if t > 0.55:        # smoke eating the fire away
            for _ in range(int(14 * (t - 0.5))):
                ang = rng.uniform(0, 6.28)
                d = rng.uniform(0, r)
                pygame.draw.circle(s, (0, 0, 0, 0), (int(c + math.cos(ang) * d), int(c + math.sin(ang) * d - rise)),
                                   int(r * 0.3 * (t - 0.4) * 2) + 1)
        frames.append(outline(s, (40, 20, 20)) if t < 0.5 else s)
    return frames


class Booms:
    def __init__(self):
        self.sets = {}

    def get(self, size):
        f = self.sets.get(size)
        if f is None:
            r, n = {"s": (7, 10), "m": (13, 13), "l": (22, 16), "xl": (34, 18)}[size]
            f = self.sets[size] = [_boom_frames(r, n, seed=s * 31 + n) for s in range(3)]
        return f


def smoke_puff(r, col=(120, 118, 124)):
    s = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
    pygame.draw.circle(s, scale_rgb(col, 0.75), (r + 1, r + 1), r)
    pygame.draw.circle(s, col, (r, r), max(1, r - 1))
    pygame.draw.circle(s, scale_rgb(col, 1.2), (r - max(1, r // 3), r - max(1, r // 3)), max(1, r // 3))
    return s


def flash_star(r, col=(255, 240, 160)):
    s = pygame.Surface((r * 2 + 1, r * 2 + 1), pygame.SRCALPHA)
    c = r
    pygame.draw.circle(s, col, (c, c), max(1, r // 2))
    for a in range(0, 360, 45):
        rr = r if a % 90 == 0 else r * 0.6
        pygame.draw.line(s, col, (c, c), (c + math.cos(math.radians(a)) * rr, c - math.sin(math.radians(a)) * rr))
    s.fill((255, 255, 255), (c - 1, c - 1, 2, 2))
    return s


# ---------------------------------------------------------------- crates and pickups
WEAPON_COL = {"M": (255, 150, 50), "P": (90, 200, 255), "T": (255, 80, 60), "R": (110, 255, 140),
              "S": (255, 220, 70), "Z": (190, 120, 255)}


def crate(letter, col):
    s = pygame.Surface((15, 14), pygame.SRCALPHA)
    s.fill((70, 64, 58))
    s.fill((120, 104, 80), (1, 1, 13, 12))
    s.fill((150, 132, 100), (1, 1, 13, 2))
    s.fill((90, 78, 62), (1, 11, 13, 2))
    s.fill((30, 28, 34), (3, 3, 9, 8))
    t = font.render(letter, col, 1, outline=None)
    s.blit(t, (8 - t.get_width() // 2, 3))
    return outline(s)


def caps_bundle():
    """A grenade pickup: three capacitor-grenades strapped together."""
    s = pygame.Surface((13, 11), pygame.SRCALPHA)
    for i, x in enumerate((1, 5, 9)):
        s.fill((40, 120, 70), (x, 2, 4, 8))
        s.fill((80, 190, 120), (x, 2, 1, 8))
        s.fill((200, 204, 214), (x, 1, 4, 2))
        s.fill((30, 30, 36), (x + 1, 0, 2, 1))
    s.fill((200, 60, 50), (0, 6, 13, 1))
    return outline(s)


def grenade_sprite():
    s = pygame.Surface((5, 7), pygame.SRCALPHA)
    s.fill((40, 120, 70), (0, 2, 5, 5))
    s.fill((90, 200, 130), (0, 2, 1, 5))
    s.fill((200, 204, 214), (0, 1, 5, 2))
    s.fill((30, 30, 36), (2, 0, 1, 1))
    return outline(s)


POINT_ITEMS = {
    "coin": 100, "ram": 500, "chip": 1000, "cpu": 5000,
}


def point_item(kind):
    if kind == "coin":
        s = pygame.Surface((7, 7), pygame.SRCALPHA)
        pygame.draw.circle(s, (220, 170, 40), (3, 3), 3)
        pygame.draw.circle(s, (255, 226, 110), (3, 3), 2)
        s.fill((255, 250, 210), (2, 2, 1, 1))
    elif kind == "ram":
        s = pygame.Surface((14, 6), pygame.SRCALPHA)
        s.fill((40, 130, 70))
        for x in (1, 4, 7, 10):
            s.fill((30, 30, 36), (x, 1, 3, 3))
        for x in range(1, 13, 2):
            s.fill((240, 200, 70), (x, 5, 1, 1))
    elif kind == "chip":
        s = pygame.Surface((11, 9), pygame.SRCALPHA)
        s.fill((40, 40, 48), (2, 1, 7, 7))
        for y in (2, 4, 6):
            s.fill((220, 220, 230), (0, y, 2, 1))
            s.fill((220, 220, 230), (9, y, 2, 1))
        s.fill((255, 220, 90), (4, 3, 3, 3))
    else:                   # cpu: the big gold one
        s = pygame.Surface((13, 13), pygame.SRCALPHA)
        s.fill((190, 140, 40))
        s.fill((255, 214, 90), (1, 1, 11, 11))
        s.fill((200, 200, 210), (3, 3, 7, 7))
        s.fill((150, 150, 160), (4, 4, 5, 5))
        for i in range(0, 13, 2):
            s.fill((140, 100, 30), (i, 0, 1, 1))
            s.fill((140, 100, 30), (i, 12, 1, 1))
    return outline(s)


def wrench_item():
    """Vehicle repair."""
    s = pygame.Surface((12, 12), pygame.SRCALPHA)
    pygame.draw.line(s, (190, 196, 210), (2, 9), (8, 3), 3)
    pygame.draw.circle(s, (190, 196, 210), (9, 2), 3)
    s.fill((0, 0, 0, 0), (9, 0, 2, 3))
    s.fill((80, 255, 120), (0, 0, 4, 1))
    s.fill((80, 255, 120), (1, -1 + 0, 1, 3))
    return outline(s)


def oneup_item():
    s = pygame.Surface((15, 9), pygame.SRCALPHA)
    s.fill((30, 120, 60))
    t = font.render("1UP", (255, 255, 255), 1, outline=None, font="tiny")
    s.blit(t, (8 - t.get_width() // 2, 2))
    return outline(s)


class Items:
    def __init__(self):
        self.cache = {}

    def get(self, kind):
        s = self.cache.get(kind)
        if s is None:
            if kind in WEAPON_COL:
                s = crate(kind, WEAPON_COL[kind])
            elif kind == "bombs":
                s = caps_bundle()
            elif kind == "fix":
                s = wrench_item()
            elif kind == "1up":
                s = oneup_item()
            else:
                s = point_item(kind)
            self.cache[kind] = s
        return s


# ---------------------------------------------------------------- bits for the HUD and the cast
SPINNER = ["..yyy..",
           ".y...y.",
           "y.....y",
           "y..k..y",
           "y.....y",
           ".y...y.",
           "..yy..."]


def bubble(text, col=(255, 255, 255)):
    """A speech bubble with a word or two in it ("!", "HEY!", "ZZZ")."""
    t = font.render(text, (30, 28, 40), 1, outline=None, font="tiny" if len(text) > 2 else "big")
    w, h = t.get_width() + 6, t.get_height() + 5
    s = pygame.Surface((w, h + 3), pygame.SRCALPHA)
    pygame.draw.rect(s, col, (0, 0, w, h), border_radius=2)
    pygame.draw.polygon(s, col, [(3, h - 1), (7, h - 1), (3, h + 2)])
    s.blit(t, (3, 3))
    return outline(s)


def logo_word(text, scale, face, edge, shadow):
    """Chunky title lettering: the pixel font, thickened, with a dark edge and a drop shadow."""
    t = font.render(text, face, scale, outline=None)
    w, h = t.get_size()
    s = pygame.Surface((w + 6, h + 7), pygame.SRCALPHA)
    sil_e = font.render(text, edge, scale, outline=None)
    sil_s = font.render(text, shadow, scale, outline=None)
    for dx in range(0, 6):
        s.blit(sil_s, (dx + 1, 5))
    for dx, dy in ((0, 1), (2, 1), (1, 0), (1, 2), (0, 0), (2, 2), (0, 2), (2, 0)):
        s.blit(sil_e, (dx, dy))
    s.blit(t, (1, 1))
    # a bright band through the upper half of the letters, like stamped metal
    band = pygame.Surface((w, max(1, h // 3)), pygame.SRCALPHA)
    band.fill((255, 255, 255, 70))
    s.blit(band, (1, 1 + h // 5), special_flags=pygame.BLEND_RGBA_ADD)
    return s


def spinner(col=(255, 214, 60)):
    s = pygame.Surface((7, 7), pygame.SRCALPHA)
    pixmap(s, SPINNER, 0, 0, {"y": col, "k": INK})
    return s
