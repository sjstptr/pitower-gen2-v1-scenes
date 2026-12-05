"""Sprites, bullets and glows. Everything is drawn in code at start-up, so the game ships no image files."""
import math
import random

import pygame

from . import font
from .const import TAU

PAL = {
    "K": (12, 10, 24), "W": (255, 255, 255), "w": (200, 210, 230), "G": (140, 150, 175), "g": (80, 88, 110),
    "C": (120, 235, 255), "B": (40, 130, 230), "b": (24, 60, 140), "D": (14, 30, 70),
    "O": (255, 150, 40), "Y": (255, 230, 110), "R": (235, 50, 70), "r": (130, 20, 45),
    "P": (255, 120, 170), "M": (220, 60, 220), "m": (110, 25, 120), "V": (150, 90, 255), "v": (70, 40, 140),
    "E": (90, 230, 110), "e": (30, 110, 50), "N": (190, 130, 70), "n": (110, 70, 35),
    "A": (255, 200, 60), "a": (160, 110, 30), "T": (60, 220, 200), "t": (20, 100, 100),
}

# Enemy bullet colours: bright, with white cores, chosen to read on every stage.
PINK, ORANGE, RED, VIOLET, YELLOW, LIME, BLUE, WHITE = (
    (255, 70, 170), (255, 140, 30), (255, 50, 50), (170, 90, 255), (255, 220, 50), (160, 255, 60),
    (90, 170, 255), (240, 240, 255))

# Weapon colours.
WEAPON_COL = {"PULSE": (90, 220, 255), "SCATTER": (255, 210, 60), "RAIL": (200, 150, 255), "SWARM": (255, 130, 50)}
WEAPON_LETTER = {"PULSE": "P", "SCATTER": "S", "RAIL": "R", "SWARM": "M"}


def mirror(rows):
    return [r + r[-2::-1] for r in rows]


def from_rows(rows, pal=PAL):
    h, w = len(rows), max(len(r) for r in rows)
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in pal:
                s.set_at((x, y), pal[ch] + (255,))
    return s


def silhouette(s, color=(255, 255, 255)):
    """Same shape, one colour: the white hit-flash."""
    out = s.copy()
    arr = pygame.surfarray.pixels3d(out)
    arr[:] = color
    del arr
    return out


def glow(radius, color, power=2.0, core=0.0):
    """Additive glow: an RGB surface that is black at the edge (blit it with BLEND_ADD)."""
    size = radius * 2 + 1
    s = pygame.Surface((size, size))
    for y in range(size):
        for x in range(size):
            d = math.hypot(x - radius, y - radius) / (radius + 0.5)
            if d < 1:
                k = (1 - d) ** power
                if core and d < core:
                    k = min(1.0, k + (1 - d / core) * 0.8)
                s.set_at((x, y), tuple(min(255, int(c * k)) for c in color))
    return s


def disc_bullet(r, color):
    """A round enemy bullet: dark rim, coloured body, white core."""
    size = int(r * 2 + 4)
    c = (size - 1) / 2
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    for y in range(size):
        for x in range(size):
            d = math.hypot(x - c, y - c)
            if d <= r * 0.45:
                s.set_at((x, y), (255, 255, 255, 255))
            elif d <= r * 0.72:
                s.set_at((x, y), tuple(min(255, v + 110) for v in color) + (255,))
            elif d <= r:
                s.set_at((x, y), color + (255,))
            elif d <= r + 1.2:
                s.set_at((x, y), (20, 0, 20, 200))
    return s


def needle_bullet(length, r, color, angle):
    """A long aimed bullet, drawn per pixel at its angle so it stays crisp."""
    half = length / 2
    size = int(length + r * 2 + 4) | 1
    c = (size - 1) / 2
    dx, dy = math.cos(angle), math.sin(angle)
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    for y in range(size):
        for x in range(size):
            px, py = x - c, y - c
            t = max(-half, min(half, px * dx + py * dy))
            d = math.hypot(px - t * dx, py - t * dy)
            if d <= r * 0.45:
                s.set_at((x, y), (255, 255, 255, 255))
            elif d <= r:
                s.set_at((x, y), color + (255,))
            elif d <= r + 1.2:
                s.set_at((x, y), (20, 0, 20, 200))
    return s


SHIP_ROWS = mirror([
    ".......W",
    "......KC",
    "......KW",
    ".....KCW",
    ".....BCW",
    "....KBCC",
    "....BBDY",
    "...KBBDY",
    "...bBBBD",
    ".K.bBBCC",
    "KCKbBBCW",
    "KCbbGBBC",
    "KBbGGKBB",
    "KBGGK.Kb",
    ".KKK..KO",
    "......OY",
    ".......O",
])

DRONE_ROWS = mirror([
    "...K",
    "..KC",
    ".KCW",
    "KCWB",
    ".KCW",
    "..KC",
    "...K",
])

MITE_ROWS = mirror([
    "M...",
    ".M.m",
    "..mP",
    ".mPW",
    "..mP",
    ".M.m",
    "M...",
])

BUG_ROWS = mirror([
    "....KKK",
    "..KKrRK",
    ".KrRRPK",
    "LKrRPRK",
    ".KrRRRK",
    "LKrRRRK",
    ".KrrRRK",
    "L.KrrrK",
    "..KKKgg",
    "...KYgg",
    "....K.K",
])

WORM_SEG_ROWS = mirror([
    "...KK",
    ".KKOO",
    ".KOYY",
    "KOYYO",
    "KOYOO",
    "KONOO",
    ".KNNO",
    ".KKNN",
    "...KK",
])

WORM_HEAD_ROWS = mirror([
    "...KKK",
    "..KOOO",
    ".KOYYO",
    "KOYOOO",
    "KOOOOO",
    "KORWOO",
    "KOrROO",
    ".KOOON",
    ".KNNNK",
    "..KWK.",
    "...K..",
])

PHISH_ROWS = mirror([
    ".KK...",
    ".KTK..",
    "..KTK.",
    "...KTK",
    "....KT",
    "...KTT",
    "..KTtT",
    ".KTtTT",
    ".KTTTT",
    "KTTwTT",
    "KTWKTT",
    "KTTTTT",
    ".KTTRR",
    "..KTRK",
    "...KK.",
])


def _popup():
    s = pygame.Surface((23, 17), pygame.SRCALPHA)
    s.fill((12, 10, 24, 255))
    pygame.draw.rect(s, (200, 205, 220), (1, 1, 21, 15))
    pygame.draw.rect(s, (30, 70, 190), (1, 1, 21, 4))
    pygame.draw.rect(s, (230, 50, 60), (17, 1, 5, 4))
    for i in range(3):
        s.set_at((18 + i, 1 + i), (255, 255, 255))
        s.set_at((20 - i, 1 + i), (255, 255, 255))
    pygame.draw.line(s, (12, 10, 24), (1, 5), (21, 5))
    font.draw(s, "WIN!", 4, 7, (230, 40, 90), outline=None, font="tiny")
    pygame.draw.rect(s, (40, 180, 70), (4, 13, 15, 2))
    return s


def _gift(c1, c2):
    s = pygame.Surface((21, 21), pygame.SRCALPHA)
    pygame.draw.rect(s, (12, 10, 24), (0, 3, 21, 18))
    pygame.draw.rect(s, c1, (1, 4, 19, 16))
    pygame.draw.rect(s, tuple(v // 2 for v in c1), (1, 16, 19, 4))
    pygame.draw.rect(s, c2, (9, 4, 3, 16))
    pygame.draw.rect(s, c2, (1, 10, 19, 3))
    pygame.draw.rect(s, (255, 255, 255), (2, 5, 2, 2))
    # bow
    for p in ((5, 0, 5, 4), (11, 0, 5, 4)):
        pygame.draw.ellipse(s, (12, 10, 24), p)
        pygame.draw.ellipse(s, c2, (p[0] + 1, p[1] + 1, p[2] - 2, p[3] - 1))
    pygame.draw.rect(s, c2, (9, 2, 3, 3))
    return s


def _turret_base():
    s = pygame.Surface((17, 17), pygame.SRCALPHA)
    pygame.draw.rect(s, (12, 10, 24), (0, 0, 17, 17))
    pygame.draw.rect(s, (70, 74, 92), (1, 1, 15, 15))
    pygame.draw.rect(s, (110, 116, 140), (1, 1, 15, 1))
    pygame.draw.rect(s, (110, 116, 140), (1, 1, 1, 15))
    pygame.draw.rect(s, (40, 42, 56), (1, 15, 15, 1))
    pygame.draw.rect(s, (40, 42, 56), (15, 1, 1, 15))
    for i in (3, 7, 11):   # pins
        for x in (0, 16):
            s.set_at((x, i + 1), (200, 200, 210))
            s.set_at((i + 1, x), (200, 200, 210))
    pygame.draw.circle(s, (12, 10, 24), (8, 8), 5)
    pygame.draw.circle(s, (150, 40, 60), (8, 8), 4)
    pygame.draw.circle(s, (230, 80, 90), (7, 7), 2)
    return s


def _miner():
    s = pygame.Surface((19, 19), pygame.SRCALPHA)
    pts = [(9 + 9 * math.cos(a), 9 + 9 * math.sin(a)) for a in [i * TAU / 8 + TAU / 16 for i in range(8)]]
    pygame.draw.polygon(s, (12, 10, 24), pts)
    pts2 = [(9 + 7.6 * math.cos(a), 9 + 7.6 * math.sin(a)) for a in [i * TAU / 8 + TAU / 16 for i in range(8)]]
    pygame.draw.polygon(s, (90, 80, 30), pts2)
    for i in range(8):     # hazard stripes on the rim
        if i % 2 == 0:
            a = i * TAU / 8 + TAU / 16
            pygame.draw.line(s, (240, 200, 40), (9 + 5 * math.cos(a), 9 + 5 * math.sin(a)),
                             (9 + 7.5 * math.cos(a), 9 + 7.5 * math.sin(a)), 2)
    pygame.draw.circle(s, (12, 10, 24), (9, 9), 5)
    pygame.draw.circle(s, (255, 200, 60), (9, 9), 4)
    font.draw(s, "#", 7, 7, (120, 70, 10), outline=None, font="tiny")
    return s


def _mine(lit):
    s = pygame.Surface((9, 9), pygame.SRCALPHA)
    for a in range(4):
        ang = a * TAU / 4 + TAU / 8
        pygame.draw.line(s, (12, 10, 24), (4, 4), (4 + 4.5 * math.cos(ang), 4 + 4.5 * math.sin(ang)), 2)
    pygame.draw.circle(s, (12, 10, 24), (4, 4), 3)
    pygame.draw.circle(s, (255, 60, 60) if lit else (110, 30, 40), (4, 4), 2)
    return s


def _sentry():
    s = pygame.Surface((33, 25), pygame.SRCALPHA)
    hull = [(16, 24), (6, 18), (0, 8), (4, 2), (12, 0), (20, 0), (28, 2), (32, 8), (26, 18)]
    pygame.draw.polygon(s, (12, 10, 24), hull)
    inner = [(16, 22), (7, 17), (2, 8), (5, 3), (12, 1), (20, 1), (27, 3), (30, 8), (25, 17)]
    pygame.draw.polygon(s, (120, 40, 60), inner)
    pygame.draw.polygon(s, (170, 60, 80), [(16, 20), (9, 15), (6, 8), (12, 3), (20, 3), (26, 8), (23, 15)])
    pygame.draw.rect(s, (12, 10, 24), (3, 10, 5, 11))
    pygame.draw.rect(s, (12, 10, 24), (25, 10, 5, 11))
    pygame.draw.rect(s, (90, 90, 110), (4, 11, 3, 9))
    pygame.draw.rect(s, (90, 90, 110), (26, 11, 3, 9))
    pygame.draw.circle(s, (12, 10, 24), (16, 10), 5)
    pygame.draw.circle(s, (255, 200, 80), (16, 10), 4)
    pygame.draw.circle(s, (255, 255, 220), (15, 9), 1)
    return s


def pod(letter, color):
    s = pygame.Surface((13, 13), pygame.SRCALPHA)
    pygame.draw.rect(s, (12, 10, 24), (0, 0, 13, 13), border_radius=4)
    pygame.draw.rect(s, color, (1, 1, 11, 11), border_radius=3)
    pygame.draw.rect(s, (255, 255, 255), (2, 2, 9, 1))
    font.draw(s, letter, 4, 3, (12, 10, 24), outline=None)
    return s


class Art:
    """Everything built once at start-up."""

    def __init__(self):
        self.ship = from_rows(SHIP_ROWS)
        self.ship_white = silhouette(self.ship)
        self.drone = from_rows(DRONE_ROWS)
        self.mite = from_rows(MITE_ROWS)
        self.bug = from_rows(BUG_ROWS, dict(PAL, L=(150, 140, 170), R=(255, 70, 90), r=(170, 30, 60),
                                            P=(255, 170, 190)))
        self.worm_seg = from_rows(WORM_SEG_ROWS)
        self.worm_head = from_rows(WORM_HEAD_ROWS)
        self.phisher = from_rows(PHISH_ROWS)
        self.popup = _popup()
        self.gift = _gift((150, 50, 200), (255, 210, 70))
        self.turret = _turret_base()
        self.miner = _miner()
        self.mine = [_mine(False), _mine(True)]
        self.sentry = _sentry()
        self.flash = {}

        self.pods = {w: pod(WEAPON_LETTER[w], c) for w, c in WEAPON_COL.items()}
        self.pod_bomb = pod("B", (80, 120, 255))
        self.pod_life = pod("1", (90, 230, 110))

        self.flame = []
        for k in range(3):
            f = pygame.Surface((5, 8), pygame.SRCALPHA)
            n = 4 + k
            for y in range(n):
                w = 2 if y < n - 2 else 1
                col = (255, 255, 220) if y < 2 else (255, 200, 80) if y < 4 else (255, 110, 40)
                pygame.draw.line(f, col + (255,), (2 - w + 1, y), (2 + w - 1, y))
            self.flame.append(f)

        # Enemy bullets.
        cols = {"pink": PINK, "orange": ORANGE, "red": RED, "violet": VIOLET, "yellow": YELLOW,
                "lime": LIME, "blue": BLUE, "white": WHITE}
        self.bullets = {}
        for name, c in cols.items():
            self.bullets[("s", name)] = disc_bullet(2.6, c)
            self.bullets[("m", name)] = disc_bullet(3.6, c)
            self.bullets[("l", name)] = disc_bullet(5.6, c)
        self.needles = {}
        for name in ("pink", "orange", "violet", "lime", "blue"):
            self.needles[name] = [needle_bullet(8, 2.2, cols[name], i * TAU / 32) for i in range(32)]

        # Glows for shots, sparks and explosions.
        self.glows = {}
        for name, c in {"white": (255, 255, 255), "orange": (255, 140, 40), "cyan": (60, 200, 255),
                        "yellow": (255, 220, 80), "violet": (180, 110, 255), "red": (255, 50, 50),
                        "pink": (255, 70, 170), "blue": (60, 90, 255), "green": (60, 255, 110)}.items():
            for r in (2, 3, 4, 6, 8, 12, 16, 24, 32):
                self.glows[(name, r)] = glow(r, c, power=1.6 if r > 6 else 1.2)

        # Player shots.
        self.shot_pulse = self._bolt((90, 220, 255), 3, 9)
        self.shot_pulse_small = self._bolt((150, 230, 255), 2, 6)
        self.shot_scatter = glow(2, (255, 225, 90), power=0.6)
        self.shot_missile = self._missile()
        self.missile_rot = [pygame.transform.rotate(self.shot_missile, -math.degrees(i * TAU / 32) - 90)
                            for i in range(32)]

        self.bits = [glow(2, (120, 240, 255), power=0.5), glow(3, (255, 220, 90), power=0.5)]
        self.bit_core = [pygame.Surface((2, 2)), pygame.Surface((3, 3))]
        self.bit_core[0].fill((220, 255, 255))
        self.bit_core[1].fill((255, 250, 200))

    def white(self, s):
        k = id(s)
        f = self.flash.get(k)
        if f is None:
            f = self.flash[k] = silhouette(s)
        return f

    @staticmethod
    def _bolt(color, w, h):
        s = pygame.Surface((w + 4, h + 4))
        for y in range(h + 4):
            for x in range(w + 4):
                dx = abs(x - (w + 3) / 2) / (w / 2 + 1)
                dy = abs(y - (h + 3) / 2) / (h / 2 + 1)
                d = max(dx, dy * 0.9)
                if d < 1:
                    k = (1 - d) ** 0.8
                    core = 1.0 if dx < 0.4 and dy < 0.8 else 0.0
                    s.set_at((x, y), tuple(min(255, int(c * k + 200 * core * k)) for c in color))
        return s

    @staticmethod
    def _missile():
        s = pygame.Surface((5, 9), pygame.SRCALPHA)
        pygame.draw.rect(s, (12, 10, 24), (0, 1, 5, 8))
        pygame.draw.rect(s, (240, 240, 250), (1, 1, 3, 6))
        pygame.draw.rect(s, (255, 120, 40), (1, 0, 3, 2))
        pygame.draw.rect(s, (160, 160, 180), (0, 6, 1, 2))
        pygame.draw.rect(s, (160, 160, 180), (4, 6, 1, 2))
        return s

    def glow_for(self, name, r):
        best = min((k for k in (2, 3, 4, 6, 8, 12, 16, 24, 32)), key=lambda k: abs(k - r))
        return self.glows[(name, best)]


def noise_square(size, t):
    """A glitch: a square of shifting coloured noise with an RGB split."""
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    r = random.Random(t // 3)
    for y in range(0, size, 2):
        for x in range(0, size, 2):
            if r.random() < 0.72:
                c = r.choice(((255, 40, 200), (40, 255, 230), (255, 255, 255), (120, 60, 255), (20, 20, 40)))
                s.fill(c + (255,), (x, y, 2, 2))
    return s
