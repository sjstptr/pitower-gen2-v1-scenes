"""Scrolling stage backgrounds, generated in code: circuit board, RAM, network, heatsink and CPU die.

Each is a tall tile that repeats seamlessly, plus a little animation drawn on top every frame.
They are kept dim so bullets and ships stand out.
"""
import math
import random

import pygame

from . import font
from .const import H, SCROLL, TAU, W


def _wrap(h, y):
    return (y, y - h, y + h)


class _Tiled:
    TILE_H = 480
    DIM = 0.72          # backgrounds are darkened so ships and bullets pop

    def __init__(self, seed):
        self.r = random.Random(seed)
        self.h = self.TILE_H
        self.tile = pygame.Surface((W, self.h))
        self.scroll = 0.0
        self.t = 0
        self.speed = 1.0
        self.build()
        k = int(255 * self.DIM)
        self.tile.fill((k, k, k), special_flags=pygame.BLEND_MULT)

    def build(self):
        pass

    def update(self):
        self.t += 1
        self.scroll = (self.scroll + SCROLL * self.speed) % self.h

    def draw(self, surf):
        y = int(self.scroll)
        surf.blit(self.tile, (0, y - self.h))
        surf.blit(self.tile, (0, y))
        self.overlay(surf, y)

    def overlay(self, surf, y):
        pass

    def scorch(self, x, y):
        """Burn a mark into the board where a ground turret blew up."""
        ty = (int(y) - int(self.scroll)) % self.h
        for yy in _wrap(self.h, ty):
            pygame.draw.circle(self.tile, (14, 12, 12), (int(x), yy), 9)
            pygame.draw.circle(self.tile, (6, 5, 6), (int(x), yy), 5)
            for k in range(6):
                a = k * TAU / 6 + 0.3
                pygame.draw.line(self.tile, (20, 16, 14), (int(x), yy),
                                 (int(x + math.cos(a) * 12), int(yy + math.sin(a) * 12)))

    # tile coordinates -> screen y
    def sy(self, ty, y):
        v = ty + y
        return v - self.h if v >= self.h else v


class Board(_Tiled):
    """Stage 1: green solder mask, copper traces, chips, passives and silkscreen."""

    BASE = (6, 32, 21)

    def build(self):
        r, s, h = self.r, self.tile, self.h
        s.fill(self.BASE)
        for _ in range(10):   # copper pours under the mask
            w, hh = r.randrange(40, 120), r.randrange(30, 110)
            x, y = r.randrange(-20, W), r.randrange(h)
            for yy in _wrap(h, y):
                pygame.draw.rect(s, (9, 40, 26), (x, yy, w, hh), border_radius=6)
        self.traces = []
        for _ in range(30):
            x, y = r.randrange(1, W // 8) * 8, r.randrange(h // 8) * 8
            pts = [(x, y)]
            dx, dy = 0, r.choice((1, 1, -1))
            for _ in range(r.randrange(8, 34)):
                if r.random() < 0.18:
                    dx = r.choice((-1, 0, 0, 1)) if dx == 0 else 0
                x, y = x + dx * 8, y + dy * 8
                if not 4 <= x <= W - 4:
                    dx = -dx
                    x += dx * 16
                pts.append((x, y))
            wdt = r.choice((1, 2, 2, 2, 3))
            for off in (0, -h, h):
                p = [(a, b + off) for a, b in pts]
                pygame.draw.lines(s, (20, 84, 48), False, p, wdt)
            for px, py in (pts[0], pts[-1]):
                for yy in _wrap(h, py % h):
                    pygame.draw.circle(s, (120, 105, 50), (px, yy), 3)
                    pygame.draw.circle(s, (6, 18, 12), (px, yy), 1)
            if len(pts) > 10:
                self.traces.append(pts)
        taken = []

        def free(rect):
            rr = pygame.Rect(rect).inflate(6, 6)
            return not any(rr.colliderect(t) for t in taken)

        def place(w, hh):
            for _ in range(40):
                x, y = r.randrange(4, W - w - 4), r.randrange(0, h)
                if free((x, y, w, hh)):
                    taken.append(pygame.Rect(x, y, w, hh))
                    return x, y
            return None

        n_ic = 0
        for _ in range(7):    # ICs
            w, hh = r.choice(((28, 18), (36, 22), (22, 14), (30, 30)))
            p = place(w + 6, hh + 6)
            if not p:
                continue
            n_ic += 1
            x, y = p[0] + 3, p[1] + 3
            for yy in _wrap(h, y):
                pygame.draw.rect(s, (110, 130, 115), (x - 3, yy - 3, w + 6, hh + 6), 1)
                pygame.draw.rect(s, (16, 16, 22), (x, yy, w, hh))
                pygame.draw.rect(s, (30, 30, 38), (x + 1, yy + 1, w - 2, 1))
                for px in range(x + 2, x + w - 1, 3):
                    pygame.draw.rect(s, (150, 150, 160), (px, yy - 2, 1, 2))
                    pygame.draw.rect(s, (150, 150, 160), (px, yy + hh, 1, 2))
                if hh >= 28:
                    for py in range(yy + 2, yy + hh - 1, 3):
                        pygame.draw.rect(s, (150, 150, 160), (x - 2, py, 2, 1))
                        pygame.draw.rect(s, (150, 150, 160), (x + w, py, 2, 1))
                pygame.draw.circle(s, (60, 60, 70), (x + 3, yy + 3), 1)
                font.draw(s, "U%d" % n_ic, x + w // 2, yy + hh // 2 - 2, (80, 84, 96), align="center",
                          outline=None, font="tiny")
        for i in range(26):   # resistors and capacitors
            vertical = r.random() < 0.5
            w, hh = (3, 7) if vertical else (7, 3)
            p = place(w + 2, hh + 8)
            if not p:
                continue
            x, y = p[0] + 1, p[1] + 1
            body = r.choice(((22, 22, 26), (150, 120, 80), (22, 22, 26)))
            for yy in _wrap(h, y):
                pygame.draw.rect(s, body, (x, yy, w, hh))
                if vertical:
                    pygame.draw.rect(s, (170, 170, 180), (x, yy, w, 1))
                    pygame.draw.rect(s, (170, 170, 180), (x, yy + hh - 1, w, 1))
                else:
                    pygame.draw.rect(s, (170, 170, 180), (x, yy, 1, hh))
                    pygame.draw.rect(s, (170, 170, 180), (x + w - 1, yy, 1, hh))
                if r.random() < 0.6:
                    font.draw(s, r.choice("RCRCL") + str(r.randrange(1, 40)), x, yy + hh + 2, (120, 140, 125),
                              outline=None, font="tiny")
        for _ in range(4):    # electrolytic caps
            p = place(18, 18)
            if not p:
                continue
            cx, cy = p[0] + 9, p[1] + 9
            for yy in _wrap(h, cy):
                pygame.draw.circle(s, (110, 130, 115), (cx, yy), 9, 1)
                pygame.draw.circle(s, (70, 76, 92), (cx, yy), 7)
                pygame.draw.circle(s, (95, 102, 120), (cx, yy), 5)
                pygame.draw.line(s, (70, 76, 92), (cx - 3, yy), (cx + 3, yy))
                pygame.draw.line(s, (70, 76, 92), (cx, yy - 3), (cx, yy + 3))
                pygame.draw.rect(s, (30, 34, 44), (cx - 7, yy - 2, 3, 5))
        for _ in range(3):    # pin headers
            n = r.randrange(4, 9)
            p = place(n * 6 + 2, 14)
            if not p:
                continue
            x, y = p
            for yy in _wrap(h, y):
                pygame.draw.rect(s, (110, 130, 115), (x, yy, n * 6 + 2, 14), 1)
                for i in range(n):
                    for j in range(2):
                        pygame.draw.rect(s, (130, 110, 50), (x + 2 + i * 6, yy + 2 + j * 6, 4, 4))
                        s.set_at((x + 3 + i * 6, yy + 3 + j * 6), (20, 20, 20))
        self.pulses = [[r.choice(self.traces), r.uniform(0, 1), r.uniform(0.004, 0.012)]
                       for _ in range(12)] if self.traces else []

    def overlay(self, surf, y):
        g = self.glow
        for p in self.pulses:
            pts, f, v = p
            p[1] = (f + v) % 1.0
            n = len(pts) - 1
            k = p[1] * n
            i = int(k)
            a, b = pts[i], pts[min(i + 1, n)]
            u = k - i
            x = a[0] + (b[0] - a[0]) * u
            ty = (a[1] + (b[1] - a[1]) * u) % self.h
            sy = self.sy(ty, y)
            if -8 < sy < H + 8:
                surf.blit(g, (int(x) - 4, int(sy) - 4), special_flags=pygame.BLEND_ADD)

    @property
    def glow(self):
        g = getattr(self, "_glow", None)
        if g is None:
            g = self._glow = pygame.Surface((9, 9))
            for yy in range(9):
                for xx in range(9):
                    d = math.hypot(xx - 4, yy - 4) / 4.5
                    if d < 1:
                        k = (1 - d) ** 2.5
                        g.set_at((xx, yy), (int(20 * k), int(120 * k), int(60 * k)))
        return g


class Memory(_Tiled):
    """Stage 2: DDR modules lying across the screen, with data bits running down the lanes."""

    def build(self):
        r, s, h = self.r, self.tile, self.h
        s.fill((9, 7, 26))
        self.lanes = [x for x in range(10, W, 20)]
        for x in self.lanes:
            pygame.draw.line(s, (26, 20, 60), (x, 0), (x, h))
        for row in range(4):
            y0 = row * 120 + 20
            pygame.draw.rect(s, (14, 34, 40), (0, y0, W, 62))
            pygame.draw.rect(s, (22, 50, 56), (0, y0, W, 2))
            pygame.draw.rect(s, (8, 20, 24), (0, y0 + 60, W, 2))
            for x in range(4, W - 4, 4):       # gold fingers
                pygame.draw.rect(s, (130, 105, 40), (x, y0 + 52, 2, 7))
            pygame.draw.rect(s, (14, 34, 40), (W // 2 - 3, y0 + 52, 6, 8))   # key notch area
            for i in range(8):
                x = 6 + i * 29
                pygame.draw.rect(s, (16, 16, 22), (x, y0 + 10, 24, 32))
                pygame.draw.rect(s, (34, 34, 44), (x + 1, y0 + 11, 22, 1))
                for py in range(y0 + 12, y0 + 41, 3):
                    s.set_at((x - 1, py), (120, 120, 130))
                    s.set_at((x + 24, py), (120, 120, 130))
                font.draw(s, "D%d" % (row * 8 + i), x + 12, y0 + 24, (60, 60, 76), align="center",
                          outline=None, font="tiny")
            for i in range(7):
                x = 30 + i * 29
                pygame.draw.rect(s, (22, 22, 26), (x, y0 + 45, 3, 2))
        self.bits = [[r.choice(self.lanes), r.uniform(0, h), r.uniform(0.6, 2.2), r.choice("01")]
                     for _ in range(30)]

    def overlay(self, surf, y):
        for b in self.bits:
            b[1] += b[2]
            if b[1] > H + 10:
                b[1] = -10
                b[3] = "01"[int(b[1] * 7) % 2]
            font.draw(surf, b[3], b[0] - 1, int(b[1]), (120, 80, 230), outline=None, font="tiny")


class Network(_Tiled):
    """Stage 3: a dark hex grid with fibre-light streaks and packets racing past."""

    TILE_H = 320

    def build(self):
        r, s, h = self.r, self.tile, self.h
        s.fill((3, 6, 16))
        size = 10
        for row in range(-1, h // 15 + 2):
            for col in range(-1, W // 17 + 2):
                cx = col * 17 + (8 if row % 2 else 0)
                cy = row * 15
                pts = [(cx + size * 0.9 * math.cos(a), cy + size * 0.9 * math.sin(a))
                       for a in [i * TAU / 6 + TAU / 12 for i in range(6)]]
                pygame.draw.polygon(s, (10, 18, 36), pts, 1)
        self.streaks = []
        for _ in range(46):
            self.streaks.append(self._streak(r.uniform(-H, H)))
        self.packets = [[r.randrange(8, W - 8), r.uniform(-H, H), r.uniform(1.5, 3.2),
                         r.choice(((0, 160, 220), (200, 40, 160), (110, 70, 240)))] for _ in range(7)]

    def _streak(self, y=None):
        r = self.r
        depth = r.random()
        col = r.choice(((0, 140, 255), (220, 30, 180), (90, 60, 255), (0, 220, 200)))
        k = 0.15 + 0.55 * depth
        return [r.randrange(0, W), -40 if y is None else y, 1 + 7 * depth ** 2, int(6 + 40 * depth),
                tuple(int(c * k) for c in col)]

    def overlay(self, surf, y):
        for i, st in enumerate(self.streaks):
            st[1] += st[2] * self.speed
            if st[1] > H:
                self.streaks[i] = st = self._streak()
            pygame.draw.line(surf, st[4], (st[0], int(st[1])), (st[0], int(st[1]) + st[3]))
        for p in self.packets:
            p[1] += p[2] * self.speed
            if p[1] > H + 10:
                p[0], p[1] = self.r.randrange(8, W - 8), -20
            x, yy = p[0], int(p[1])
            c = tuple(v // 3 for v in p[3])
            pygame.draw.rect(surf, c, (x - 4, yy, 8, 6))
            pygame.draw.rect(surf, tuple(v // 2 for v in p[3]), (x - 4, yy, 8, 2))


class Cooling(_Tiled):
    """Stage 4: heatsink fins, copper heat pipes, a fan grille, and air rushing past."""

    def build(self):
        r, s, h = self.r, self.tile, self.h
        s.fill((14, 16, 22))
        for x in range(0, W, 10):
            for i in range(7):
                c = 26 + int(18 * math.sin(i / 6 * math.pi))
                pygame.draw.line(s, (c, c + 4, c + 12), (x + i, 0), (x + i, h))
            pygame.draw.line(s, (8, 9, 12), (x + 7, 0), (x + 7, h), 3)
        for y0 in (90, 330):
            for i in range(12):
                k = math.sin(i / 11 * math.pi)
                pygame.draw.line(s, (int(60 + 70 * k), int(30 + 40 * k), int(16 + 12 * k)), (0, y0 + i), (W, y0 + i))
            for x in range(16, W, 48):
                pygame.draw.rect(s, (30, 30, 36), (x, y0 - 2, 6, 16))
        cx, cy = 150, 210
        pygame.draw.circle(s, (20, 22, 28), (cx, cy), 62)
        for rad in range(60, 8, -8):
            pygame.draw.circle(s, (44, 48, 58), (cx, cy), rad, 2)
        for a in range(4):
            ang = a * TAU / 4
            pygame.draw.line(s, (44, 48, 58), (cx, cy), (cx + 60 * math.cos(ang), cy + 60 * math.sin(ang)), 2)
        self.air = [[r.randrange(W), r.uniform(0, H), r.uniform(3, 7), r.randrange(10, 30)] for _ in range(24)]

    def overlay(self, surf, y):
        for a in self.air:
            a[1] += a[2] * self.speed
            if a[1] > H:
                a[0], a[1] = self.r.randrange(W), -a[3]
            pygame.draw.line(surf, (40, 50, 64), (a[0], int(a[1])), (a[0], int(a[1]) + a[3]))


class Die(_Tiled):
    """Stage 5: a die shot: cache arrays, logic blocks and buses in shimmering silicon colours."""

    def build(self):
        r, s, h = self.r, self.tile, self.h
        s.fill((14, 10, 6))
        cols = [(46, 36, 14), (40, 16, 42), (14, 36, 40), (30, 20, 48), (44, 26, 12)]
        y = 0
        while y < h:
            bh = r.choice((40, 60, 80))
            x = 0
            while x < W:
                bw = min(r.choice((40, 60, 80, 120)), W - x)
                c = r.choice(cols)
                rect = pygame.Rect(x + 2, y + 2, bw - 4, bh - 4)
                pygame.draw.rect(s, c, rect)
                kind = r.random()
                hi = tuple(min(255, int(v * 1.5)) for v in c)
                if kind < 0.4:     # cache array: fine stripes
                    for yy in range(rect.top + 2, rect.bottom - 1, 2):
                        pygame.draw.line(s, hi, (rect.left + 2, yy), (rect.right - 3, yy))
                    pygame.draw.line(s, (8, 6, 4), (rect.centerx, rect.top), (rect.centerx, rect.bottom - 1), 2)
                elif kind < 0.75:  # logic: speckle
                    for _ in range(rect.w * rect.h // 9):
                        s.set_at((r.randrange(rect.left, rect.right), r.randrange(rect.top, rect.bottom)), hi)
                else:              # register files: little squares
                    for yy in range(rect.top + 3, rect.bottom - 4, 5):
                        for xx in range(rect.left + 3, rect.right - 4, 5):
                            pygame.draw.rect(s, hi, (xx, yy, 3, 3))
                x += bw
            pygame.draw.line(s, (70, 50, 20), (0, y), (W, y))
            y += bh
        self.spots = [(r.randrange(20, W - 20), r.uniform(0, h), r.uniform(0, TAU)) for _ in range(6)]

    def overlay(self, surf, y):
        g = self.glow
        for x, ty, ph in self.spots:
            sy = self.sy(ty, y)
            k = 0.5 + 0.5 * math.sin(self.t * 0.03 + ph)
            if -30 < sy < H + 30 and k > 0.1:
                gg = g.copy()
                gg.fill((int(255 * k),) * 3, special_flags=pygame.BLEND_MULT)
                surf.blit(gg, (x - 24, int(sy) - 24), special_flags=pygame.BLEND_ADD)

    @property
    def glow(self):
        g = getattr(self, "_glow", None)
        if g is None:
            g = self._glow = pygame.Surface((49, 49))
            for yy in range(49):
                for xx in range(49):
                    d = math.hypot(xx - 24, yy - 24) / 24.5
                    if d < 1:
                        k = (1 - d) ** 2
                        g.set_at((xx, yy), (int(90 * k), int(40 * k), int(8 * k)))
        return g


STAGE_BGS = [Board, Memory, Network, Cooling, Die]


def make(stage, seed=None):
    return STAGE_BGS[stage % len(STAGE_BGS)](seed if seed is not None else 1000 + stage)
