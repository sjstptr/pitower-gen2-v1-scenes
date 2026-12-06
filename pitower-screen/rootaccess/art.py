"""Every sprite in ROOT ACCESS, drawn in code: floor tiles, wall blocks, the RAY TRACER, the horde,
props, loot, shadows and the soft kernels the lighting is built from.

Sprites use magenta as their see-through colour. Things that glow come as a separate "emissive" sprite
(black where nothing glows) that's added on top after the lighting, so they shine in the dark."""
import math
import random

import numpy as np
import pygame

from .const import HW, STUB_H, TH, TW, WALL_H

KEY = (255, 0, 255)


def surf(w, h):
    s = pygame.Surface((w, h))
    s.fill(KEY)
    s.set_colorkey(KEY, pygame.RLEACCEL)
    return s


def dark(w, h):
    return pygame.Surface((w, h))      # black: for emissive sprites added with BLEND_ADD


def jitter(c, rnd, k=6):
    return tuple(max(0, min(255, v + rnd.randint(-k, k))) for v in c)


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def diamond_rows(h=TH):
    """(y, x0, x1) spans of a floor diamond, laid so neighbours meet with no gaps."""
    rows = []
    for y in range(h):
        w = 2 * (y + 1) if y < h // 2 else 2 * (h - y)
        rows.append((y, HW - w, HW + w))
    return rows


DIAMOND = diamond_rows()


def gauss(rx, ry):
    """A soft elliptical blob, 1.0 in the middle, for lights and glows."""
    ys, xs = np.mgrid[-ry:ry + 1, -rx:rx + 1].astype(np.float32)
    d2 = (xs / max(rx, 1) * 1.8) ** 2 + (ys / max(ry, 1) * 1.8) ** 2
    return np.exp(-d2).astype(np.float32)


class Art:
    def __init__(self, seed=1):
        rnd = random.Random(seed)
        self.floors = {m: [self._floor(m, rnd) for _ in range(4)] for m in range(4)}
        self.walls = {}            # (style, variant, stub) -> (sprite, emissive or None)
        for style in ("stack", "rock"):
            for v in range(4):
                for stub in (False, True):
                    self.walls[(style, v, stub)] = self._wall(style, v, stub, random.Random(seed * 31 + v))
        self.player = self._player()
        self.players = {"raytracer": self.player, "overclocker": self._overclocker()}
        self.enemies = [self._zombie(), self._thread(), self._bloat(), self._spambot(), self._boss()]
        self.white = {}
        self.tints = {}
        self.shadows = {r: self._shadow(r) for r in (0.22, 0.28, 0.3, 0.46, 0.72)}
        self.props = {k: self._prop(k) for k in ("vent", "crystal", "core")}
        self.loot = [self._gem(c) for c in ((200, 200, 200), (90, 140, 255), (255, 230, 70), (255, 150, 30))]
        self.kern = {r: gauss(r, max(1, r // 2)) for r in (1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 26)}
        self.dot = {}
        self.cache = {k: self._cache(k) for k in (False, True)}
        self.patch = {k: self._patch(k) for k in (False, True)}
        self.downlink = self._downlink()
        self.orb = self._orb()
        self.bytes = self._bytes()
        self.icons = {}
        self.discs = {}

    # ---------------------------------------------------------------- floors
    def _floor(self, mat, rnd):
        s = surf(TW, TH)
        base = {0: (112, 118, 140), 1: (118, 106, 98), 2: (96, 104, 118), 3: (104, 108, 124)}[mat]
        for y, x0, x1 in DIAMOND:
            for x in range(x0, x1):
                s.set_at((x, y), jitter(base, rnd, 5))
        px = pygame.PixelArray(s)
        if mat in (0, 3):            # metal plates: a bevel, seams, rivets
            for y, x0, x1 in DIAMOND:
                if y < TH // 2:
                    px[x0, y] = mix(base, (255, 255, 255), 0.25)
                    px[x0 + 1, y] = mix(base, (255, 255, 255), 0.25)
                else:
                    px[x0, y] = mix(base, (0, 0, 0), 0.45)
                    px[x1 - 1, y] = mix(base, (0, 0, 0), 0.45)
            for _ in range(2):
                x, y = rnd.randint(8, 15), rnd.randint(4, 7)
                px[x, y] = mix(base, (255, 255, 255), 0.4)
            if mat == 3:
                for x in range(6, 18):
                    px[x, 6] = mix(base, (255, 200, 60), 0.35) if (x // 2) % 2 else mix(base, (0, 0, 0), 0.3)
        elif mat == 1:               # stone: speckles and a crack or two
            for _ in range(10):
                y, x0, x1 = DIAMOND[rnd.randint(2, TH - 3)]
                px[rnd.randint(x0, x1 - 1), y] = mix(base, (0, 0, 0), rnd.choice((0.25, 0.4)))
            if rnd.random() < 0.6:
                x, y = rnd.randint(7, 16), rnd.randint(3, 8)
                for _ in range(5):
                    if 0 <= x < TW and 0 <= y < TH and s.get_at((x, y))[:3] != KEY:
                        px[x, y] = mix(base, (0, 0, 0), 0.5)
                    x += rnd.choice((-1, 1))
                    y += rnd.choice((0, 1))
        else:                        # grate: slots
            for y, x0, x1 in DIAMOND:
                if y % 3 == 1:
                    for x in range(x0 + 2, x1 - 2):
                        if (x + y) % 4 < 2:
                            px[x, y] = (34, 38, 46)
        del px
        return s

    # ---------------------------------------------------------------- walls
    def _wall(self, style, v, stub, rnd):
        hgt = STUB_H if stub else WALL_H
        s = surf(TW, TH + hgt)
        em = dark(TW, TH + hgt)
        has_em = False
        if style == "stack":
            top, left, right = (128, 132, 156), (86, 90, 112), (62, 64, 82)
        else:
            top, left, right = (116, 106, 100), (82, 74, 72), (60, 54, 54)
        # side faces: each column runs from the diamond's lower edge down by hgt
        for x in range(TW):
            low = HW // 2 + x // 2 if x < HW else TH - 1 - (x - HW) // 2
            col = left if x < HW else right
            for y in range(low, low + hgt + 1):
                c = jitter(col, rnd, 4 if style == "stack" else 9)
                if style == "stack" and not stub:
                    k = (y - low) % 6
                    if k == 0:
                        c = mix(c, (0, 0, 0), 0.35)
                    elif k == 1:
                        c = mix(c, (255, 255, 255), 0.08)
                s.set_at((x, y), c)
        # the vertical corner edge
        for y in range(TH - 1, TH + hgt):
            s.set_at((HW - 1, y), mix(left, (255, 255, 255), 0.18))
        # top face
        for y, x0, x1 in DIAMOND:
            for x in range(x0, x1):
                c = jitter(top, rnd, 4 if style == "stack" else 8)
                if y == 0 or x == x0 or x == x1 - 1:
                    c = mix(c, (255, 255, 255), 0.22)
                s.set_at((x, y), c)
        if not stub:
            if style == "stack" and v == 0:            # status lights down the server stack
                for n in range(2):
                    x = 3 + n * 3 if v < 2 else 14 + n * 3
                    low = HW // 2 + x // 2 if x < HW else TH - 1 - (x - HW) // 2
                    y = low + 3 + n % 2 * 6
                    c = rnd.choice(((60, 255, 120), (60, 200, 255), (255, 70, 60), (255, 200, 60)))
                    s.set_at((x, y), (20, 20, 24))
                    em.set_at((x, y), c)
                    has_em = True
            if style == "rock" and v == 3:            # a seam of crystals
                x0 = rnd.randint(3, 8)
                for n in range(4):
                    x, y = x0 + n * 2, HW // 2 + (x0 + n * 2) // 2 + 4 + rnd.randint(0, 5)
                    for dy in range(rnd.randint(2, 4)):
                        s.set_at((x, y + dy), (40, 90, 110))
                        em.set_at((x, y + dy), (40, 150, 200) if dy else (140, 230, 255))
                has_em = True
        return s, (em if has_em else None)

    # ---------------------------------------------------------------- people
    @staticmethod
    def _outlined(spr, em):
        """A 1-pixel dark outline round a sprite, so it stands out from the floor."""
        w, h = spr.get_size()
        m = pygame.mask.from_surface(spr)
        sil = m.to_surface(setcolor=(14, 12, 20, 255), unsetcolor=(0, 0, 0, 0))
        out = pygame.Surface((w + 2, h + 2))
        out.fill(KEY)
        for dx, dy in ((0, 1), (2, 1), (1, 0), (1, 2)):
            out.blit(sil, (dx, dy))
        out.blit(spr, (1, 1))
        out.set_colorkey(KEY, pygame.RLEACCEL)
        e2 = dark(w + 2, h + 2)
        e2.blit(em, (1, 1))
        return out, e2

    @classmethod
    def _frames_lr(cls, frames):
        """(right-facing, left-facing) lists of (sprite, emissive) pairs."""
        frames = [cls._outlined(a, e) for a, e in frames]
        flip = [(pygame.transform.flip(a, True, False), pygame.transform.flip(e, True, False)) for a, e in frames]
        for a, _ in flip:
            a.set_colorkey(KEY, pygame.RLEACCEL)
        return frames, flip

    def _player(self):
        frames = []
        for f in range(6):                  # 0-1 idle, 2-5 walking
            s, em = surf(14, 22), dark(14, 22)
            walk = f >= 2
            step = (f - 2) % 4 if walk else 0
            bob = 1 if walk and step in (1, 3) else 0
            coat, trim, skin = (64, 82, 150), (100, 230, 255), (90, 100, 150)
            # legs
            lx = [(5, 8), (6, 7), (8, 5), (7, 6)][step] if walk else (5, 8)
            for x in lx:
                pygame.draw.line(s, (30, 34, 60), (x, 16), (x, 20))
                s.set_at((x, 21), (20, 20, 30))
            # coat
            pygame.draw.polygon(s, coat, [(4, 8 + bob), (10, 8 + bob), (11, 17), (3, 17)])
            pygame.draw.line(s, trim, (3, 17), (11, 17))
            pygame.draw.line(s, trim, (7, 9 + bob), (7, 16))
            # hood and visor
            pygame.draw.rect(s, coat, (4, 2 + bob, 6, 6))
            pygame.draw.line(s, (70, 86, 150), (4, 2 + bob), (9, 2 + bob))
            pygame.draw.line(s, skin, (5, 5 + bob), (9, 5 + bob))
            for x in range(6, 10):
                s.set_at((x, 5 + bob), (150, 240, 255))
                em.set_at((x, 5 + bob), (60, 200, 255))
            # staff in the forward hand, a crystal on top
            pygame.draw.line(s, (150, 150, 170), (12, 3 + bob), (12, 19))
            for p in ((12, 1 + bob), (11, 2 + bob), (13, 2 + bob), (12, 2 + bob)):
                s.set_at(p, (200, 250, 255))
                em.set_at(p, (120, 230, 255))
            pygame.draw.line(s, coat, (10, 10 + bob), (12, 11 + bob))
            frames.append((s, em))
        return self._frames_lr(frames)

    def _overclocker(self):
        """Stocky, in orange work overalls, welding goggles and a heatsink hammer whose core glows hot.
        Frames 0-1 idle, 2-5 walking, 6 the hammer coming down."""
        frames = []
        for f in range(7):
            s, em = surf(14, 22), dark(14, 22)
            walk = 2 <= f <= 5
            strike = f == 6
            step = (f - 2) % 4 if walk else 0
            bob = 1 if walk and step in (1, 3) else 0
            if f == 1:
                bob = 1
            suit, dk, metal = (214, 104, 34), (130, 58, 22), (168, 174, 190)
            boots, skin = (34, 30, 34), (150, 112, 88)
            # legs, wide apart
            lx = [(4, 8), (5, 7), (7, 5), (6, 7)][step] if walk else (4, 8)
            for x in lx:
                pygame.draw.line(s, (60, 46, 40), (x, 16), (x, 19))
                pygame.draw.line(s, (60, 46, 40), (x + 1, 16), (x + 1, 19))
                pygame.draw.line(s, boots, (x, 20), (x + 2, 20))
                pygame.draw.line(s, boots, (x, 21), (x + 2, 21))
            # a broad body: overalls with straps and a tool belt
            lean = 1 if strike else 0
            pygame.draw.polygon(s, suit, [(2 + lean, 8 + bob), (11 + lean, 8 + bob), (12, 16), (2, 16)])
            pygame.draw.line(s, dk, (2, 16), (12, 16))
            pygame.draw.line(s, (60, 50, 46), (2, 13), (12, 13))
            s.set_at((9, 13), (230, 200, 90))
            for x in (4, 9):
                pygame.draw.line(s, dk, (x + lean, 8 + bob), (x, 12))
            # head: a beanie, goggles that glow
            hx = 4 + lean
            pygame.draw.rect(s, skin, (hx, 3 + bob, 6, 5))
            pygame.draw.rect(s, (58, 60, 72), (hx, 1 + bob, 6, 3))
            pygame.draw.line(s, (40, 40, 50), (hx, 4 + bob), (hx + 5, 4 + bob))
            for x in (hx + 3, hx + 5):
                s.set_at((x, 4 + bob), (255, 190, 80))
                em.set_at((x, 4 + bob), (255, 130, 30))
            pygame.draw.line(s, (110, 80, 66), (hx + 1, 7 + bob), (hx + 4, 7 + bob))
            # the hammer
            if strike:                           # brought down in front, heat flaring
                pygame.draw.line(s, (120, 96, 72), (10, 9), (12, 14))
                pygame.draw.rect(s, metal, (10, 14, 4, 5))
                for y in (15, 17):
                    pygame.draw.line(s, (96, 100, 118), (10, y), (13, y))
                for pt in ((11, 16), (12, 16), (11, 18), (12, 18)):
                    s.set_at(pt, (255, 180, 70))
                    em.set_at(pt, (255, 120, 30))
                pygame.draw.line(s, suit, (8, 9), (10, 10))
            else:                                # carried upright over the shoulder
                pygame.draw.line(s, (120, 96, 72), (12, 5 + bob), (12, 13 + bob))
                pygame.draw.rect(s, metal, (10, 1 + bob, 4, 5))
                for y in (2, 4):
                    pygame.draw.line(s, (96, 100, 118), (10, y + bob), (13, y + bob))
                for pt in ((11, 3 + bob), (12, 3 + bob)):
                    s.set_at(pt, (255, 160, 60))
                    em.set_at(pt, (230, 90, 20))
                pygame.draw.line(s, suit, (10, 10 + bob), (12, 11 + bob))
            frames.append((s, em))
        return self._frames_lr(frames)

    def _zombie(self):
        frames = []
        for f in range(4):
            s, em = surf(12, 17), dark(12, 17)
            bob = f % 2
            body, dk = (138, 168, 124), (88, 110, 84)
            legs = [(4, 7), (5, 6), (7, 4), (6, 5)][f]
            for x in legs:
                pygame.draw.line(s, dk, (x, 12), (x, 16))
            pygame.draw.polygon(s, body, [(3, 6 + bob), (8, 5 + bob), (9, 12), (3, 12)])
            pygame.draw.rect(s, body, (6, 2 + bob, 5, 5))
            pygame.draw.line(s, dk, (3, 12), (9, 12))
            pygame.draw.line(s, body, (8, 7 + bob), (11, 8 + bob - f % 2))     # arms reaching out
            pygame.draw.line(s, dk, (7, 8 + bob), (10, 10 + bob))
            s.set_at((9, 4 + bob), (200, 255, 160))
            em.set_at((9, 4 + bob), (90, 255, 90))
            pygame.draw.line(s, (60, 70, 60), (4, 9), (7, 9))                  # ribs
            frames.append((s, em))
        return self._frames_lr(frames)

    def _thread(self):
        frames = []
        for f in range(4):
            s, em = surf(12, 9), dark(12, 9)
            body = (186, 112, 236)
            k = f % 2
            for n, x in enumerate((2, 4, 7, 9)):
                up = (n + k) % 2
                pygame.draw.line(s, (90, 50, 130), (x, 5), (x + (-1 if x < 6 else 1), 7 + up))
            pygame.draw.ellipse(s, body, (2, 2 + k, 8, 5))
            s.set_at((8, 3 + k), (255, 160, 230))
            s.set_at((9, 4 + k), (255, 160, 230))
            em.set_at((8, 3 + k), (255, 60, 200))
            em.set_at((9, 4 + k), (255, 60, 200))
            frames.append((s, em))
        return self._frames_lr(frames)

    def _bloat(self):
        frames = []
        for f in range(4):
            s, em = surf(20, 24), dark(20, 24)
            bob = f % 2
            body, dk, lt = (190, 110, 50), (120, 64, 30), (230, 160, 90)
            legs = [(5, 13), (6, 12), (13, 5), (12, 6)][f]
            for x in legs:
                pygame.draw.rect(s, dk, (x, 18, 3, 6))
            pygame.draw.rect(s, body, (2, 5 + bob, 16, 14))
            pygame.draw.rect(s, lt, (2, 5 + bob, 16, 14), 1)
            pygame.draw.rect(s, (30, 20, 20), (5, 8 + bob, 10, 6))              # its screen
            for x in range(6, 14):
                for y in range(9 + bob, 13 + bob):
                    if (x + y + f) % 3 == 0:
                        em.set_at((x, y), (255, 120, 30))
                        s.set_at((x, y), (255, 170, 80))
            pygame.draw.rect(s, dk, (0, 9 + bob, 3, 7))
            pygame.draw.rect(s, dk, (17, 9 + bob, 3, 7))
            pygame.draw.line(s, lt, (8, 1 + bob), (8, 5 + bob))                 # antenna
            s.set_at((8, 0 + bob), (255, 230, 120))
            em.set_at((8, 0 + bob), (255, 200, 60))
            frames.append((s, em))
        return self._frames_lr(frames)

    def _spambot(self):
        frames = []
        for f in range(4):
            s, em = surf(12, 16), dark(12, 16)
            bob = (0, 1, 2, 1)[f]
            body, dk = (196, 120, 160), (120, 64, 96)
            pygame.draw.ellipse(s, body, (2, 4 + bob, 8, 7))
            pygame.draw.ellipse(s, dk, (2, 4 + bob, 8, 7), 1)
            pygame.draw.line(s, (170, 170, 190), (6, 4 + bob), (6, 1 + bob))           # antenna
            pygame.draw.line(s, (170, 170, 190), (4, 1 + bob), (8, 1 + bob))
            for p in ((7, 7 + bob), (8, 7 + bob)):                                     # its eye
                s.set_at(p, (255, 170, 220))
                em.set_at(p, (255, 60, 170))
            em.set_at((6, 0 + bob), (255, 90, 200) if f % 2 else (120, 30, 90))
            for x in (3, 8):                                                             # thrusters
                s.set_at((x, 11 + bob), (60, 50, 70))
                em.set_at((x, 12 + bob), (200, 60, 160))
                em.set_at((x, 13 + bob), (90, 20, 70))
            frames.append((s, em))
        return self._frames_lr(frames)

    def _boss(self):
        """THE OOM KILLER: a tall hooded process reaper with a scythe of red light.
        Frames 0-3 walk, 4 wind-up (scythe raised), 5 strike."""
        frames = []
        robe, edge, dk = (70, 22, 34), (120, 40, 54), (34, 10, 18)
        for f in range(6):
            s, em = surf(36, 42), dark(36, 42)
            sway = (0, 1, 0, -1, 0, 1)[f]
            # robe
            pygame.draw.polygon(s, robe, [(12, 13), (24, 13), (29 + sway, 40), (7 + sway, 40)])
            pygame.draw.polygon(s, edge, [(12, 13), (24, 13), (29 + sway, 40), (7 + sway, 40)], 1)
            for x in (13, 18, 23):
                pygame.draw.line(s, dk, (x, 16), (x + sway, 39))
            for x in range(8 + sway, 29 + sway, 2):                                     # glowing hem of code
                if (x + f) % 4 < 2:
                    s.set_at((x, 39), (255, 90, 80))
                    em.set_at((x, 39), (220, 40, 30))
            # shoulders and hood
            pygame.draw.ellipse(s, robe, (9, 9, 18, 9))
            pygame.draw.ellipse(s, robe, (11, 1, 14, 15))
            pygame.draw.ellipse(s, edge, (11, 1, 14, 15), 1)
            pygame.draw.ellipse(s, (8, 4, 8), (14, 5, 8, 9))                               # the void inside
            for p in ((16, 9), (19, 9)):
                s.set_at(p, (255, 120, 100))
                em.set_at(p, (255, 40, 30))
                em.set_at((p[0], p[1] + 1), (120, 10, 10))
            # the scythe
            if f == 4:
                handle, blade = ((5, 3), (29, 27)), [(5, 3), (9, 1), (14, 1), (18, 3), (20, 6)]
            elif f == 5:
                handle, blade = ((3, 33), (30, 16)), [(3, 33), (2, 28), (4, 23), (7, 20), (11, 19)]
            else:
                handle, blade = ((29, 5), (31 + sway, 40)), [(29, 5), (25, 2), (20, 2), (16, 4), (14, 7)]
            pygame.draw.line(s, (110, 96, 100), handle[0], handle[1], 2)
            pygame.draw.lines(s, (255, 150, 140), False, blade, 2)
            pygame.draw.lines(em, (255, 40, 30), False, blade, 2)
            pygame.draw.lines(em, (255, 160, 140), False, blade, 1)
            frames.append((s, em))
        return self._frames_lr(frames)

    def tinted(self, spr, col):
        """An elite's sprite washed with its rank's colour."""
        key = (id(spr), col)
        t = self.tints.get(key)
        if t is None:
            m = pygame.mask.from_surface(spr)
            t = spr.copy()
            t.set_colorkey(None)
            t.fill((150, 150, 150), special_flags=pygame.BLEND_MULT)
            t.fill(tuple(int(c * 0.5) for c in col), special_flags=pygame.BLEND_ADD)
            m.to_surface(surface=t, setcolor=None, unsetcolor=KEY)       # see-through again where it was
            t.set_colorkey(KEY, pygame.RLEACCEL)
            self.tints[key] = t
        return t

    @staticmethod
    def _cache(opened):
        """A data cache: a little iso crate with glowing seams."""
        s, em = surf(18, 16), dark(18, 16)
        top, left, right = (110, 116, 140), (74, 78, 98), (52, 54, 70)
        lid = 3 if opened else 0
        pygame.draw.polygon(s, left, [(1, 6), (9, 10), (9, 15), (1, 11)])
        pygame.draw.polygon(s, right, [(9, 10), (17, 6), (17, 11), (9, 15)])
        if opened:
            pygame.draw.polygon(s, (20, 40, 50), [(1, 6), (9, 2), (17, 6), (9, 10)])
            pygame.draw.polygon(em, (40, 160, 200), [(3, 6), (9, 3), (15, 6), (9, 9)])
            pygame.draw.polygon(s, top, [(1, 6 - lid - 2), (9, 2 - lid - 2), (12, 3 - lid - 2), (4, 7 - lid - 2)])
        else:
            pygame.draw.polygon(s, top, [(1, 6), (9, 2), (17, 6), (9, 10)])
            pygame.draw.line(s, (150, 230, 255), (1, 7), (9, 11))
            pygame.draw.line(s, (150, 230, 255), (9, 11), (17, 7))
            pygame.draw.line(em, (60, 200, 255), (1, 7), (9, 11))
            pygame.draw.line(em, (60, 200, 255), (9, 11), (17, 7))
            s.set_at((9, 12), (255, 230, 120))
            em.set_at((9, 12), (255, 200, 60))
        return s, em

    @staticmethod
    def _patch(used):
        """A PATCH shrine: a terminal monolith with a hovering diamond."""
        s, em = surf(14, 26), dark(14, 26)
        pygame.draw.polygon(s, (60, 62, 80), [(3, 9), (11, 9), (12, 25), (2, 25)])
        pygame.draw.polygon(s, (100, 104, 128), [(3, 9), (11, 9), (12, 25), (2, 25)], 1)
        pygame.draw.rect(s, (14, 20, 18), (4, 12, 6, 7))
        if not used:
            for y in range(13, 19, 2):
                pygame.draw.line(s, (120, 255, 160), (5, y), (5 + (y * 3) % 4 + 1, y))
                pygame.draw.line(em, (40, 220, 100), (5, y), (5 + (y * 3) % 4 + 1, y))
            pts = [(7, 1), (10, 4), (7, 7), (4, 4)]
            pygame.draw.polygon(s, (170, 255, 200), pts)
            pygame.draw.polygon(em, (60, 255, 140), pts)
        return s, em

    @staticmethod
    def _downlink():
        """The way down: a hatch in the floor with light pouring up out of it."""
        s, em = surf(TW, TH + 1), dark(TW, TH + 1)
        for y, x0, x1 in DIAMOND:
            for x in range(x0, x1):
                s.set_at((x, y), (12, 14, 22))
        for y, x0, x1 in DIAMOND:
            em.set_at((x0, y), (60, 180, 255))
            em.set_at((x1 - 1, y), (60, 180, 255))
            s.set_at((x0, y), (120, 220, 255))
            s.set_at((x1 - 1, y), (120, 220, 255))
        for k in range(3):                       # chevrons pointing down
            y = 3 + k * 2
            for dx in range(-3 + k, 4 - k):
                em.set_at((HW + dx, y + abs(dx) // 2), (40, 120 + 40 * k, 200))
        return s, em

    @staticmethod
    def _orb():
        s = dark(7, 7)
        pygame.draw.circle(s, (150, 20, 30), (3, 3), 3)
        pygame.draw.circle(s, (255, 70, 80), (3, 3), 2)
        s.set_at((2, 2), (255, 220, 220))
        return s

    @staticmethod
    def _bytes():
        s = surf(7, 5)
        for x, y in ((0, 2), (3, 0), (4, 3), (1, 0)):
            pygame.draw.rect(s, (255, 200, 60), (x, y, 2, 2))
            s.set_at((x, y), (255, 250, 200))
        return s

    def disc(self, r, col, fill):
        """A telegraph on the floor, r tiles across, added on top: an outline and a filled middle."""
        rq = max(1, int(r * 10 + 0.5))
        key = (rq, col, fill)
        d = self.discs.get(key)
        if d is None:
            rx = max(2, int(rq / 10 * HW * 1.414))
            ry = max(1, rx // 2)
            d = dark(2 * rx + 1, 2 * ry + 1)
            if fill:
                pygame.draw.ellipse(d, tuple(int(c * 0.3) for c in col), d.get_rect())
            pygame.draw.ellipse(d, col, d.get_rect(), 1)
            if len(self.discs) > 300:
                self.discs.clear()
            self.discs[key] = d
        return d

    def icon(self, it):
        """A 16x16 picture of an item for the inventory, in its rarity's colour."""
        key = (it.slot, it.base, it.rarity)
        ic = self.icons.get(key)
        if ic is not None:
            return ic
        s = surf(16, 16)
        c = it.color
        lt = mix(c, (255, 255, 255), 0.4)
        dk = mix(c, (0, 0, 0), 0.5)
        metal = (150, 154, 170)
        slot, base = it.slot, it.base
        if slot == "FOCUS":
            if "HAMMER" in base:
                pygame.draw.line(s, (130, 104, 80), (3, 14), (9, 6), 2)
                pygame.draw.polygon(s, metal, [(6, 4), (11, 0), (15, 4), (10, 9)])
                for k in (1, 3):
                    pygame.draw.line(s, dk, (7 + k, 3 + k - 1), (11 + k - 1, 7 - k + 1))
                s.set_at((10, 5), c)
                s.set_at((11, 4), c)
            elif "WRENCH" in base:
                pygame.draw.line(s, metal, (3, 13), (11, 5), 2)
                pygame.draw.circle(s, metal, (12, 4), 3)
                pygame.draw.line(s, KEY, (12, 4), (15, 1), 2)
                pygame.draw.line(s, c, (4, 12), (7, 9))
            elif "AXE" in base:
                pygame.draw.line(s, (130, 104, 80), (4, 15), (10, 3), 2)
                for a in range(3):
                    ang = a / 3 * 6.283 + 0.4
                    pygame.draw.line(s, c, (10, 4), (10 + round(math.cos(ang) * 5), 4 + round(math.sin(ang) * 4)), 2)
                s.set_at((10, 4), lt)
            elif "CROWBAR" in base:
                pygame.draw.line(s, c, (4, 14), (12, 3), 2)
                pygame.draw.line(s, c, (12, 3), (14, 4), 2)
                pygame.draw.line(s, lt, (3, 14), (5, 15))
            elif "STAFF" in base:
                pygame.draw.line(s, metal, (3, 14), (11, 4), 2)
                pygame.draw.circle(s, c, (12, 3), 3)
                s.set_at((11, 2), lt)
            elif "ORB" in base:
                pygame.draw.circle(s, dk, (8, 8), 6)
                pygame.draw.circle(s, c, (8, 8), 5)
                pygame.draw.circle(s, lt, (6, 6), 2)
            elif "ROD" in base:
                pygame.draw.line(s, metal, (2, 13), (13, 2), 2)
                for k in (4, 8):
                    pygame.draw.circle(s, c, (2 + k, 13 - k), 2, 1)
            else:
                pygame.draw.line(s, metal, (3, 13), (11, 5), 1)
                pygame.draw.polygon(s, c, [(12, 1), (15, 4), (12, 7), (9, 4)])
                s.set_at((11, 3), lt)
        elif slot == "HEAD":
            pygame.draw.ellipse(s, dk, (2, 2, 12, 12))
            pygame.draw.ellipse(s, metal, (2, 2, 12, 12), 1)
            pygame.draw.rect(s, c, (4, 7, 9, 3))
            pygame.draw.line(s, lt, (5, 7), (11, 7))
        elif slot == "CHEST":
            pygame.draw.polygon(s, dk, [(3, 3), (13, 3), (14, 14), (2, 14)])
            pygame.draw.polygon(s, metal, [(3, 3), (13, 3), (14, 14), (2, 14)], 1)
            pygame.draw.line(s, c, (8, 4), (8, 13))
            pygame.draw.line(s, c, (3, 9), (13, 9))
            pygame.draw.rect(s, KEY, (6, 2, 5, 2))
        elif slot == "HANDS":
            pygame.draw.rect(s, dk, (4, 6, 8, 8))
            for x in (4, 6, 8, 10):
                pygame.draw.line(s, metal, (x, 2), (x, 6))
            pygame.draw.line(s, metal, (12, 8), (14, 5))
            pygame.draw.line(s, c, (4, 11), (11, 11))
        elif slot == "FEET":
            pygame.draw.polygon(s, dk, [(4, 2), (9, 2), (9, 10), (14, 11), (14, 14), (4, 14)])
            pygame.draw.polygon(s, metal, [(4, 2), (9, 2), (9, 10), (14, 11), (14, 14), (4, 14)], 1)
            pygame.draw.line(s, c, (5, 12), (13, 12))
        else:                                    # CHIP
            pygame.draw.rect(s, (30, 32, 40), (4, 4, 8, 8))
            pygame.draw.rect(s, c, (6, 6, 4, 4))
            for k in range(5, 12, 2):
                for a, b in (((k, 2), (k, 3)), ((k, 12), (k, 13)), ((2, k), (3, k)), ((12, k), (13, k))):
                    pygame.draw.line(s, metal, a, b)
        self.icons[key] = s
        return s

    def flash(self, sprite):
        """A white silhouette of a sprite, for the frame it gets hit."""
        w = self.white.get(id(sprite))
        if w is None:
            m = pygame.mask.from_surface(sprite)
            w = pygame.Surface(sprite.get_size())
            w.fill(KEY)
            w.blit(m.to_surface(setcolor=(255, 255, 255, 255), unsetcolor=(0, 0, 0, 0)), (0, 0))
            w.set_colorkey(KEY, pygame.RLEACCEL)
            self.white[id(sprite)] = w
        return w

    # ---------------------------------------------------------------- the rest
    @staticmethod
    def _shadow(r):
        w = max(6, int(r * 2 * 17))
        h = max(3, w // 2)
        s = pygame.Surface((w, h))
        s.fill((255, 255, 255))
        pygame.draw.ellipse(s, (120, 120, 130), (0, 0, w, h))
        pygame.draw.ellipse(s, (80, 80, 90), (w // 4, h // 4, w // 2, h // 2))
        return s

    def _prop(self, kind):
        s, em = surf(14, 18), dark(14, 18)
        if kind == "vent":          # a heat vent: an iron brazier full of embers
            pygame.draw.polygon(s, (70, 64, 62), [(2, 8), (12, 8), (10, 12), (4, 12)])
            pygame.draw.line(s, (110, 100, 96), (2, 8), (12, 8))
            pygame.draw.line(s, (50, 46, 44), (5, 12), (4, 17))
            pygame.draw.line(s, (50, 46, 44), (9, 12), (10, 17))
            for x in range(3, 12):
                em.set_at((x, 8), (255, 120, 30) if x % 2 else (255, 190, 60))
        elif kind == "crystal":     # a cluster of cyan crystals
            for x, h in ((4, 9), (7, 13), (10, 8), (6, 6)):
                pygame.draw.line(s, (60, 140, 170), (x, 17), (x, 17 - h))
                pygame.draw.line(s, (120, 220, 255), (x + 1, 17), (x + 1, 17 - h + 1))
                for y in range(17 - h, 17):
                    em.set_at((x, y), (30, 110, 150))
                    em.set_at((x + 1, y), (60, 170, 220))
        else:                       # a power core on a pedestal
            pygame.draw.rect(s, (70, 64, 84), (4, 11, 6, 7))
            pygame.draw.line(s, (110, 100, 130), (4, 11), (9, 11))
            pygame.draw.circle(s, (230, 140, 255), (7, 6), 4)
            pygame.draw.circle(em, (200, 70, 255), (7, 6), 4)
            pygame.draw.circle(em, (255, 200, 255), (7, 6), 2)
        return s, em

    @staticmethod
    def _gem(c):
        s = surf(7, 7)
        pts = [(3, 0), (6, 3), (3, 6), (0, 3)]
        pygame.draw.polygon(s, c, pts)
        pygame.draw.polygon(s, mix(c, (0, 0, 0), 0.5), pts, 1)
        s.set_at((2, 2), (255, 255, 255))
        return s

    def glow_dot(self, color, r=1):
        """A tiny bright sprite for bolt cores and sparks, added on top."""
        k = (color, r)
        d = self.dot.get(k)
        if d is None:
            d = dark(2 * r + 1, 2 * r + 1)
            pygame.draw.circle(d, mix(color, (0, 0, 0), 0.5), (r, r), r)
            d.set_at((r, r), mix(color, (255, 255, 255), 0.5))
            self.dot[k] = d
        return d


def rot(v, a):
    c, s = math.cos(a), math.sin(a)
    return v[0] * c - v[1] * s, v[0] * s + v[1] * c
