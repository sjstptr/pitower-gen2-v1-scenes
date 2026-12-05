"""Sprites, prizes, pickups, bullets and glows, all drawn in code at start-up (the game ships no image files)."""
import math

import pygame

from overclock import font
from overclock.art import disc_bullet, from_rows, glow, silhouette
from .const import PLAYER_COL, PLAYER_COL2, PRIZES, TAU, WEAPON_COL, WEAPON_LETTER, scale_rgb

K = (10, 8, 22)
SRC = pygame.SRCALPHA


def outlined(s, col=K):
    """A copy one pixel bigger all round, with a dark outline around everything that isn't transparent."""
    w, h = s.get_size()
    out = pygame.Surface((w + 2, h + 2), SRC)
    mask = pygame.mask.from_surface(s, 40)
    sil = mask.to_surface(setcolor=col + (255,), unsetcolor=(0, 0, 0, 0))
    for dx, dy in ((0, 1), (2, 1), (1, 0), (1, 2), (0, 0), (2, 0), (0, 2), (2, 2)):
        out.blit(sil, (dx, dy))
    out.blit(s, (1, 1))
    return out


def ball(r, base, light=None, dark=None, shine=True):
    """A shaded ball: dark lower right, light upper left, a white glint."""
    light = light or tuple(min(255, int(c * 1.35 + 40)) for c in base)
    dark = dark or scale_rgb(base, 0.55)
    size = r * 2 + 1
    s = pygame.Surface((size, size), SRC)
    for y in range(size):
        for x in range(size):
            dx, dy = x - r, y - r
            d = math.hypot(dx, dy)
            if d <= r + 0.3:
                k = (dx + dy) / (2 * r)
                c = light if k < -0.35 else dark if k > 0.3 or d > r - 0.8 and k > 0 else base
                s.set_at((x, y), c + (255,))
    if shine and r >= 3:
        s.set_at((r - r // 2, r - r // 2), (255, 255, 255, 255))
    return s


def rotations(s, n=16):
    """n copies of s turned to face angle i * TAU / n (s faces right)."""
    return [pygame.transform.rotate(s, -math.degrees(i * TAU / n)) for i in range(n)]


def rot_index(angle, n=16):
    return int(round(angle / TAU * n)) % n


# ------------------------------------------------------------------ the horde

FORK_PAL = {"K": K, "R": (240, 60, 80), "r": (140, 24, 50), "W": (255, 255, 255), "Y": (255, 220, 120),
            "P": (255, 150, 170)}
FORK = [
    ["..Y.Y.Y..",
     "..R.R.R..",
     ".KRKRKRK.",
     "KRRRRRRRK",
     "KRWWRWWRK",
     "KRWKRWKRK",
     "KRRRRRRRK",
     ".KrrrrrK.",
     ".r.....r."],
    ["..Y.Y.Y..",
     "..R.R.R..",
     ".KRKRKRK.",
     "KRRRRRRRK",
     "KRWWRWWRK",
     "KRWKRWKRK",
     "KRRRRRRRK",
     ".KrrrrrK.",
     "...r.r..."],
]

THIEF_PAL = {"K": K, "G": (110, 230, 90), "g": (40, 120, 40), "W": (255, 255, 255), "Y": (255, 215, 60)}
THIEF = [
    [".K.....K.",
     ".KG...GK.",
     "..KGGGK..",
     ".KGGGGGK.",
     "KGWKGWKGK",
     "KGGGGGGGK",
     ".KgGGGgK.",
     "..KgggK..",
     ".g.....g."],
    [".K.....K.",
     ".KG...GK.",
     "..KGGGK..",
     ".KGGGGGK.",
     "KGWKGWKGK",
     "KGGGGGGGK",
     ".KgGGGgK.",
     "..KgggK..",
     "...g.g..."],
]


def _forkbomb(phase):
    s = pygame.Surface((15, 17), SRC)
    body = ball(6, (150, 60, 230) if phase == 0 else (190, 90, 255))
    s.blit(body, (1, 3))
    for x in (4, 7, 10):                   # the fork's prongs
        pygame.draw.line(s, (240, 60, 80), (x, 0), (x, 3))
    pygame.draw.line(s, (240, 60, 80), (4, 3), (10, 3))
    s.set_at((7, 0), (255, 240, 150) if phase else (255, 120, 40))
    for x in (4, 9):
        pygame.draw.rect(s, (255, 255, 255), (x, 8, 2, 2))
        s.set_at((x + 1, 9), K)
    return outlined(s)


def _bouncer(frame, angry=False):
    s = pygame.Surface((17, 17), SRC)
    suit = (70, 74, 92) if not angry else (150, 40, 50)
    pygame.draw.rect(s, suit, (2, 5, 13, 10), border_radius=3)          # shoulders and chest
    pygame.draw.rect(s, scale_rgb(suit, 1.4), (3, 5, 11, 3), border_radius=2)
    pygame.draw.rect(s, (110, 116, 140) if not angry else (200, 70, 80), (5, 0, 7, 7), border_radius=2)  # head
    pygame.draw.rect(s, (20, 20, 30), (5, 3, 7, 2))                     # shades
    s.set_at((6, 3), (255, 255, 255))
    pygame.draw.rect(s, (230, 60, 70), (7, 9, 3, 3))                    # the tie... it's a badge
    fy = 12 if frame == 0 else 11
    pygame.draw.rect(s, (130, 136, 160), (0, fy, 4, 4), border_radius=1)    # fists
    pygame.draw.rect(s, (130, 136, 160), (13, 23 - fy, 4, 4), border_radius=1)
    return outlined(s)


def _cambot(angle):
    s = pygame.Surface((15, 15), SRC)
    pygame.draw.rect(s, (60, 64, 80), (2, 4, 11, 8), border_radius=2)
    pygame.draw.rect(s, (110, 116, 140), (2, 4, 11, 2), border_radius=1)
    pygame.draw.rect(s, (30, 30, 40), (3, 12, 3, 2))                    # wheels
    pygame.draw.rect(s, (30, 30, 40), (9, 12, 3, 2))
    lx, ly = 7 + math.cos(angle) * 3, 8 + math.sin(angle) * 2.5
    pygame.draw.circle(s, (20, 20, 30), (round(lx), round(ly)), 3)
    pygame.draw.circle(s, (90, 170, 255), (round(lx), round(ly)), 2)
    s.set_at((round(lx) - 1, round(ly) - 1), (255, 255, 255))
    pygame.draw.rect(s, (80, 84, 100), (6, 1, 4, 3))                    # tally light housing
    return outlined(s)


def _plug(angle):
    """The cable snake's head: a mains plug, prongs forward."""
    s = pygame.Surface((15, 15), SRC)
    pygame.draw.circle(s, (240, 240, 245), (7, 7), 6)
    pygame.draw.circle(s, (190, 192, 205), (8, 8), 4)
    pygame.draw.circle(s, (255, 60, 80), (5, 5), 1)                     # angry little eyes
    pygame.draw.circle(s, (255, 60, 80), (5, 9), 1)
    s = pygame.transform.rotate(s, 0)
    big = pygame.Surface((19, 19), SRC)
    big.blit(s, (2, 2))
    for oy in (-3, 3):                                                  # prongs, pointing right before turning
        pygame.draw.rect(big, (255, 210, 90), (15, 9 + oy, 4, 2))
    big = pygame.transform.rotate(big, -math.degrees(angle))
    return outlined(big)


def _segment(col):
    s = ball(4, (40, 44, 58), shine=False)
    pygame.draw.line(s, col, (1, 4), (7, 4), 2)
    return outlined(s)


def _roadie(frame):
    s = pygame.Surface((11, 13), SRC)
    pygame.draw.rect(s, (40, 40, 52), (2, 4, 7, 7), border_radius=2)   # black tee
    pygame.draw.rect(s, (255, 170, 40), (2, 0, 7, 4), border_radius=2)  # hard hat
    pygame.draw.line(s, (255, 230, 150), (3, 1), (7, 1))
    pygame.draw.rect(s, (255, 255, 255), (3, 5, 2, 1))
    pygame.draw.rect(s, (255, 255, 255), (6, 5, 2, 1))
    ly = 11
    if frame == 0:
        s.set_at((3, ly), (40, 40, 52)); s.set_at((7, ly + 1), (40, 40, 52))
    else:
        s.set_at((3, ly + 1), (40, 40, 52)); s.set_at((7, ly), (40, 40, 52))
    pygame.draw.rect(s, (255, 80, 60), (8, 6, 3, 4))                     # a pyro charge under its arm
    return outlined(s)


def _pyro(lit):
    s = pygame.Surface((7, 9), SRC)
    pygame.draw.rect(s, (200, 40, 50), (1, 2, 5, 7), border_radius=1)
    pygame.draw.rect(s, (240, 240, 245), (1, 4, 5, 2))
    pygame.draw.line(s, (120, 110, 100), (3, 0), (3, 2))
    s.set_at((3, 0), (255, 255, 160) if lit else (255, 120, 40))
    return outlined(s)


def _popup(kind, t):
    """A pop-up ad window: title bar, close box, flashing come-on."""
    w, h = 24, 18
    s = pygame.Surface((w, h), SRC)
    pygame.draw.rect(s, (230, 232, 240), (0, 0, w, h))
    pygame.draw.rect(s, (40, 90, 220), (0, 0, w, 5))
    pygame.draw.rect(s, (230, 50, 60), (w - 5, 0, 5, 5))
    pygame.draw.line(s, (255, 255, 255), (w - 4, 1), (w - 2, 3))
    pygame.draw.line(s, (255, 255, 255), (w - 2, 1), (w - 4, 3))
    msg = ("WIN", "$$$", "AD!")[kind]
    col = ((230, 40, 60), (20, 150, 40), (200, 60, 200))[kind] if t == 0 else (255, 160, 0)
    font.draw(s, msg, w // 2, 7, col, align="center", outline=None)
    pygame.draw.rect(s, K, (0, 0, w, h), 1)
    return outlined(s)


def _sign(lit):
    w, h = 28, 11
    s = pygame.Surface((w, h), SRC)
    pygame.draw.rect(s, (40, 10, 20), (0, 0, w, h), border_radius=2)
    edge = (255, 70, 90) if lit else (150, 40, 60)
    pygame.draw.rect(s, edge, (0, 0, w, h), 1, border_radius=2)
    font.draw(s, "CLAP", w // 2, 2, (255, 230, 120) if lit else (180, 120, 70), align="center", outline=None)
    return outlined(s)


# ------------------------------------------------------------------ prizes and pickups

def _prize(pid):
    s = pygame.Surface((16, 14), SRC)
    d = pygame.draw
    if pid == "RAM":
        d.rect(s, (30, 140, 70), (1, 4, 14, 6))
        for x in (2, 6, 10):
            d.rect(s, (20, 20, 30), (x, 5, 3, 3))
        for x in range(2, 14, 2):
            s.set_at((x, 10), (255, 210, 80))
    elif pid == "SSD":
        d.rect(s, (90, 96, 120), (2, 2, 12, 10), border_radius=1)
        d.rect(s, (230, 60, 80), (4, 4, 8, 4))
        d.line(s, (255, 255, 255), (5, 5), (10, 5))
    elif pid == "MOUSE":
        d.ellipse(s, (40, 40, 52), (4, 1, 8, 12))
        d.line(s, (120, 120, 140), (8, 1), (8, 5))
        for i, c in enumerate(((255, 60, 80), (60, 255, 120), (80, 140, 255))):
            s.set_at((5 + i * 3, 9), c)
    elif pid == "COOLER":
        d.rect(s, (60, 64, 80), (2, 1, 12, 12), border_radius=2)
        d.circle(s, (120, 200, 255), (8, 7), 5)
        for a in range(4):
            x, y = 8 + math.cos(a * TAU / 4 + 0.4) * 4, 7 + math.sin(a * TAU / 4 + 0.4) * 4
            d.line(s, (30, 60, 110), (8, 7), (x, y), 2)
        d.circle(s, (255, 255, 255), (8, 7), 1)
    elif pid == "KEYBOARD":
        d.rect(s, (30, 30, 40), (0, 4, 16, 7), border_radius=1)
        for i in range(7):
            hue = i / 7
            c = (int(255 * max(0, min(1, abs(hue * 6 - 3) - 1))), int(255 * max(0, min(1, 2 - abs(hue * 6 - 2)))),
                 int(255 * max(0, min(1, 2 - abs(hue * 6 - 4)))))
            d.rect(s, c, (1 + i * 2, 5, 1, 2))
            d.rect(s, c, (2 + i * 2, 8, 1, 1))
    elif pid == "HEADSET":
        d.rect(s, (40, 40, 52), (1, 4, 14, 7), border_radius=3)
        d.rect(s, (80, 200, 255), (3, 6, 4, 3))
        d.rect(s, (80, 200, 255), (9, 6, 4, 3))
        d.line(s, (120, 120, 140), (2, 3), (14, 3))
    elif pid == "CHAIR":
        d.rect(s, (220, 40, 60), (4, 0, 8, 8), border_radius=2)
        d.rect(s, (30, 30, 40), (6, 2, 4, 5))
        d.rect(s, (220, 40, 60), (3, 8, 10, 3), border_radius=1)
        d.line(s, (120, 120, 140), (8, 11), (8, 13))
        d.line(s, (120, 120, 140), (4, 13), (12, 13))
    elif pid == "GPU":
        d.rect(s, (255, 200, 60), (0, 3, 16, 8), border_radius=1)
        d.rect(s, (200, 140, 30), (0, 9, 16, 2))
        for x in (4, 11):
            d.circle(s, (120, 80, 20), (x, 6), 3)
            d.circle(s, (255, 240, 170), (x, 6), 1)
    elif pid == "PITOWER":
        d.rect(s, (24, 24, 32), (4, 0, 9, 14), border_radius=1)
        d.rect(s, (60, 130, 255), (6, 2, 5, 4))
        for y in range(7, 13):
            hue = (y - 7) / 6
            c = (int(255 * max(0, min(1, abs(hue * 6 - 3) - 1))), int(255 * max(0, min(1, 2 - abs(hue * 6 - 2)))),
                 int(255 * max(0, min(1, 2 - abs(hue * 6 - 4)))))
            s.set_at((5, y), c)
            s.set_at((11, y), c)
    return outlined(s)


def _coin(frame):
    w = (5, 3, 1, 3)[frame]
    s = pygame.Surface((7, 7), SRC)
    pygame.draw.ellipse(s, (255, 210, 60), ((7 - w) // 2, 0, w, 7))
    if w >= 3:
        pygame.draw.line(s, (255, 250, 200), (3, 1), (3, 5))
    return outlined(s, (90, 50, 0))


def _pod(letter, col):
    s = pygame.Surface((11, 11), SRC)
    pygame.draw.rect(s, scale_rgb(col, 0.35), (0, 0, 11, 11), border_radius=3)
    pygame.draw.rect(s, col, (0, 0, 11, 11), 1, border_radius=3)
    font.draw(s, letter, 6, 2, (255, 255, 255), align="center", outline=None)
    return outlined(s)


def _icon(kind):
    s = pygame.Surface((11, 11), SRC)
    d = pygame.draw
    if kind == "ORBIT":
        d.circle(s, (255, 220, 90), (5, 5), 5, 1)
        for a in range(3):
            d.circle(s, (255, 255, 255), (round(5 + math.cos(a * TAU / 3) * 4), round(5 + math.sin(a * TAU / 3) * 4)), 1)
        d.circle(s, (255, 160, 40), (5, 5), 2)
    elif kind == "SHIELD":
        d.circle(s, (40, 80, 200), (5, 5), 5)
        d.circle(s, (130, 200, 255), (5, 5), 5, 1)
        d.circle(s, (255, 255, 255), (3, 3), 1)
    elif kind == "SPEED":
        d.polygon(s, (255, 230, 60), [(6, 0), (1, 6), (5, 6), (4, 10), (9, 4), (5, 4)])
    elif kind == "MAGNET":
        d.arc(s, (230, 50, 60), (1, 0, 9, 9), 0, math.pi, 3)
        d.rect(s, (230, 50, 60), (1, 4, 3, 4))
        d.rect(s, (230, 50, 60), (7, 4, 3, 4))
        d.rect(s, (240, 240, 245), (1, 8, 3, 2))
        d.rect(s, (240, 240, 245), (7, 8, 3, 2))
    elif kind == "HEART":
        d.circle(s, (255, 60, 90), (3, 4), 3)
        d.circle(s, (255, 60, 90), (7, 4), 3)
        d.polygon(s, (255, 60, 90), [(0, 5), (10, 5), (5, 10)])
        s.set_at((3, 3), (255, 220, 230))
    elif kind == "BOMB":
        d.rect(s, (40, 40, 52), (0, 1, 11, 9), border_radius=2)        # a little TV showing colour bars
        for i, c in enumerate(BARS[:5]):
            d.rect(s, c, (1 + i * 2, 2, 2, 6))
    elif kind == "LIFE":
        d.circle(s, (110, 230, 255), (5, 5), 5)
        font.draw(s, "1", 6, 2, (255, 255, 255), align="center", outline=None)
    elif kind == "KEY":
        d.circle(s, (255, 215, 60), (3, 3), 3)
        d.circle(s, (120, 80, 10), (3, 3), 1)
        d.line(s, (255, 215, 60), (5, 5), (10, 10), 2)
        d.line(s, (255, 215, 60), (8, 10), (10, 8))
    return outlined(s)


BARS = [(235, 235, 235), (235, 235, 30), (30, 235, 235), (30, 235, 30), (235, 30, 235), (235, 30, 30),
        (30, 30, 235)]


def _host(talking):
    """HOST PROCESS: a TV for a head, rabbit-ear antennas, a bow tie, a big grin."""
    s = pygame.Surface((22, 24), SRC)
    d = pygame.draw
    d.line(s, (200, 200, 210), (8, 5), (4, 0))
    d.line(s, (200, 200, 210), (13, 5), (17, 0))
    d.circle(s, (255, 90, 120), (4, 0), 1)
    d.circle(s, (255, 90, 120), (17, 0), 1)
    d.rect(s, (150, 110, 70), (1, 4, 20, 15), border_radius=3)         # wood-grain cabinet
    d.rect(s, (110, 76, 44), (1, 15, 20, 4), border_radius=2)
    d.rect(s, (20, 40, 30), (3, 6, 13, 10), border_radius=3)           # the screen
    d.circle(s, (200, 200, 200), (18, 8), 1)                           # knobs
    d.circle(s, (200, 200, 200), (18, 12), 1)
    g = (120, 255, 150)
    s.set_at((6, 9), g); s.set_at((12, 9), g)                          # eyes
    s.set_at((6, 8), g); s.set_at((12, 8), g)
    if talking:
        d.ellipse(s, g, (6, 11, 7, 4))
        d.ellipse(s, (20, 40, 30), (7, 12, 5, 2))
    else:
        d.line(s, g, (6, 12), (12, 12))
        s.set_at((5, 11), g); s.set_at((13, 11), g)
    d.polygon(s, (230, 40, 70), [(6, 19), (10, 21), (6, 23)])          # bow tie
    d.polygon(s, (230, 40, 70), [(15, 19), (11, 21), (15, 23)])
    d.rect(s, (255, 90, 110), (10, 20, 2, 2))
    return outlined(s)


def _bolt(col, length, width):
    """A shot sprite pointing right: glowing body, white core."""
    s = pygame.Surface((length + 4, width + 4))
    cy = (width + 3) / 2
    for y in range(width + 4):
        for x in range(length + 4):
            dx = abs(x - (length + 3) / 2) / (length / 2 + 1)
            dy = abs(y - cy) / (width / 2 + 1)
            dd = max(dx * 0.9, dy)
            if dd < 1:
                k = (1 - dd) ** 0.8
                core = 1.0 if dy < 0.45 and dx < 0.8 else 0.0
                s.set_at((x, y), tuple(min(255, int(c * k + 210 * core * k)) for c in col))
    return s


def _rocket():
    s = pygame.Surface((9, 5), SRC)
    pygame.draw.rect(s, (240, 240, 250), (1, 1, 6, 3))
    pygame.draw.rect(s, (255, 120, 40), (6, 1, 3, 3))
    pygame.draw.rect(s, (160, 160, 180), (0, 0, 2, 1))
    pygame.draw.rect(s, (160, 160, 180), (0, 4, 2, 1))
    return outlined(s)


def _disc(frame):
    s = pygame.Surface((9, 9), SRC)
    pygame.draw.circle(s, (170, 130, 255), (4, 4), 4)
    pygame.draw.circle(s, (240, 230, 255), (4, 4), 1)
    for i in range(4):
        a = i * TAU / 4 + frame * TAU / 8
        x, y = 4 + math.cos(a) * 4, 4 + math.sin(a) * 4
        s.set_at((round(x), round(y)), (255, 255, 255))
    return s


class Art:
    """Everything built once at start-up."""

    GLOW_NAMES = {"white": (255, 255, 255), "orange": (255, 140, 40), "cyan": (60, 200, 255),
                  "yellow": (255, 220, 80), "violet": (180, 110, 255), "red": (255, 50, 50),
                  "pink": (255, 70, 170), "blue": (60, 90, 255), "green": (60, 255, 110),
                  "gold": (255, 190, 60)}
    GLOW_SIZES = (2, 3, 4, 6, 8, 12, 16, 24, 32)

    def __init__(self):
        self.players = []
        for i in range(2):
            body = ball(6, PLAYER_COL2[i], PLAYER_COL[i])
            pygame.draw.circle(body, (14, 14, 26), (6, 6), 3)              # the visor the eye sits in
            self.players.append(outlined(body))
        self.player_white = silhouette(self.players[0])
        self.fork = [from_rows(f, FORK_PAL) for f in FORK]
        self.thief = [from_rows(f, THIEF_PAL) for f in THIEF]
        self.forkbomb = [_forkbomb(0), _forkbomb(1)]
        self.bouncer = [_bouncer(0), _bouncer(1)]
        self.bouncer_mad = [_bouncer(0, True), _bouncer(1, True)]
        self.cambot = [_cambot(i * TAU / 8) for i in range(8)]
        self.plug = [_plug(i * TAU / 16) for i in range(16)]
        self.segment = [_segment(c) for c in ((255, 200, 60), (255, 80, 200), (90, 220, 255))]
        self.roadie = [_roadie(0), _roadie(1)]
        self.pyro = [_pyro(False), _pyro(True)]
        self.popups = [[_popup(k, 0), _popup(k, 1)] for k in range(3)]
        self.sign = [_sign(False), _sign(True)]
        self.prizes = {p[0]: _prize(p[0]) for p in PRIZES}
        self.coin = [_coin(i) for i in range(4)]
        self.pods = {w: _pod(WEAPON_LETTER[w], c) for w, c in WEAPON_COL.items()}
        self.icons = {k: _icon(k) for k in ("ORBIT", "SHIELD", "SPEED", "MAGNET", "HEART", "BOMB", "LIFE", "KEY")}
        self.host = [_host(False), _host(True)]
        self.flash = {}

        cols = {"pink": (255, 70, 170), "orange": (255, 140, 30), "red": (255, 50, 50), "violet": (170, 90, 255),
                "yellow": (255, 220, 50), "lime": (160, 255, 60), "blue": (90, 170, 255), "white": (240, 240, 255)}
        self.bullets = {}
        for name, c in cols.items():
            self.bullets[("s", name)] = disc_bullet(2.4, c)
            self.bullets[("m", name)] = disc_bullet(3.4, c)
            self.bullets[("l", name)] = disc_bullet(5.0, c)
        self.ha = font.render("HA", (255, 230, 90), 1, (60, 20, 0))

        self.glows = {}
        for name, c in self.GLOW_NAMES.items():
            for r in self.GLOW_SIZES:
                self.glows[(name, r)] = glow(r, c, power=1.6 if r > 6 else 1.2)
        self.spot = pygame.Surface((22, 10))               # the gold spotlight a prize sits in
        for y in range(10):
            for x in range(22):
                d = math.hypot((x - 10.5) / 11, (y - 4.5) / 5)
                if d < 1:
                    k = (1 - d) ** 1.3
                    self.spot.set_at((x, y), (int(110 * k), int(80 * k), int(20 * k)))

        self.shot_blaster = rotations(_bolt(WEAPON_COL["BLASTER"], 7, 2))
        self.shot_laser = rotations(_bolt(WEAPON_COL["LASER"], 13, 2))
        self.shot_spread = glow(2, WEAPON_COL["SPREAD"], power=0.6)
        self.shot_plasma = [glow(r, (90, 255, 130), power=0.9) for r in (3, 4, 5, 6)]
        self.rocket = rotations(_rocket())
        self.disc = [_disc(i) for i in range(4)]

    def white(self, s):
        k = id(s)
        f = self.flash.get(k)
        if f is None:
            f = self.flash[k] = silhouette(s)
        return f

    def glow_for(self, name, r):
        best = min(self.GLOW_SIZES, key=lambda k: abs(k - r))
        return self.glows[(name, best)]
