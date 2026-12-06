"""The other places: the bus (a speeding train), the heatsink desert, the coolant coast and the CPU.

Each is a Theme (see backdrops.py). THEMES maps a mission's theme name to its class.
"""
import math
import random

import pygame

from overclock import font
from .backdrops import Jungle, Layer, Theme, gradient
from .const import INK, VH, VW, scale_rgb
from .rig import outline


# ================================================================ mission 2: the front side bus
CAR_COL = {"flat": (84, 88, 104), "box": (112, 62, 134), "tank": (120, 124, 138), "caboose": (160, 56, 60),
           "gondola": (92, 104, 76), "gun": (70, 72, 90)}


class Bus(Theme):
    """A data train racing along the front side bus at dusk. The train stands still in the level; the
    world rushes past behind and under it. Tunnels sweep over the whole picture at train speed."""
    name = "bus"
    base_cam = 150
    edge_col = (150, 154, 170)
    SPEED = 7.0

    def __init__(self, seed=21):
        super().__init__(seed)
        self.sky = gradient(VW, VH, [(0, (18, 12, 40)), (0.45, (70, 36, 88)), (0.78, (210, 100, 84)),
                                     (1, (255, 176, 110))])
        self.layers = [self.city_layer(), self.pylon_layer()]
        self.cars = []                  # (x0, x1, kind), set by the mission
        self.tunnels = []               # (x0, x1)
        self.deck = 400
        self.inside = False             # the picture right of the sweep edge
        self.sweep = None               # (edge x on screen, new state) while a tunnel mouth passes
        self.cam_x = 0.0
        self.stars = [(self.rng.randrange(VW), self.rng.randrange(120)) for _ in range(30)]

    def city_layer(self):
        """A skyline of chip towers far away, windows lit."""
        rng = random.Random(31)
        w, h = 480, 160
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        col = (40, 26, 60)
        for i in range(16):
            x = rng.randint(0, w - 20)
            bw = rng.randint(18, 40)
            bh = rng.randint(40, 130)
            s.fill(col, (x, h - bh, bw, bh))
            for px in range(x + 2, x + bw - 2, 4):        # pins along the roof
                s.fill(scale_rgb(col, 1.4), (px, h - bh - 2, 2, 2))
            for wy in range(h - bh + 6, h - 6, 6):
                for wx in range(x + 3, x + bw - 3, 5):
                    if rng.random() < 0.35:
                        s.fill(rng.choice(((255, 214, 120), (255, 160, 90), (140, 220, 255))), (wx, wy, 2, 2))
        L = Layer(s, 0.06, 0.05, 120, fr=0.04)
        L.fill = col
        return L

    def pylon_layer(self):
        """Pylons carrying the bus's power lines, whipping past."""
        w, h = 220, 220
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        col = (30, 20, 40)
        x = 100
        s.fill(col, (x, 20, 6, h - 20))
        s.fill(col, (x - 22, 30, 50, 4))
        s.fill(col, (x - 16, 50, 38, 3))
        for k in range(-20, 30, 12):
            pygame.draw.line(s, col, (x + 3, 30), (x + k, 60), 1)
        for y0 in (32, 52):
            pts = [(xx, y0 + int(10 * math.sin(math.pi * xx / w))) for xx in range(0, w + 1, 10)]
            pygame.draw.lines(s, (24, 16, 34), False, pts, 1)
        return Layer(s, 0.5, 0.3, 120, fr=0.9)

    # ---- the tunnel state, moved along in update()
    def update(self):
        self.t += 1
        self.run += self.SPEED
        want = any(x0 <= self.cam_x + VW * 0.5 <= x1 for x0, x1 in self.tunnels)
        if self.sweep is None:
            if want != self.inside:
                self.sweep = [VW + 10, want]
        else:
            self.sweep[0] -= self.SPEED * 1.3
            if self.sweep[0] < -10:
                self.inside = self.sweep[1]
                self.sweep = None

    def state_cols(self):
        """[(x0, x1, inside)] across the screen."""
        if self.sweep is None:
            return [(0, VW, self.inside)]
        e = int(max(0, min(VW, self.sweep[0])))
        return [(0, e, self.inside), (e, VW, self.sweep[1])]

    def draw_back(self, surf, cam_x, cam_y):
        self.cam_x = cam_x
        cols = self.state_cols()
        super().draw_back(surf, cam_x, cam_y)
        for i, (x, y) in enumerate(self.stars):
            if (self.t // 20 + i) % 7:
                surf.fill((255, 240, 220), (x, int(y - (cam_y - self.base_cam) * 0.05), 1, 1))
        deck = int(self.deck - cam_y)
        for x0, x1, inside in cols:
            if inside and x1 > x0:
                self.draw_tunnel(surf, x0, x1, deck)
        self.draw_bed(surf, deck)

    def draw_tunnel(self, surf, x0, x1, deck):
        clip = surf.get_clip()
        surf.set_clip(pygame.Rect(x0, 0, x1 - x0, VH))
        surf.fill((26, 22, 30))
        for y in range(deck - 160, deck + 30, 10):
            off = 0 if (y // 10) % 2 else 10
            for x in range(-20, VW + 20, 20):
                xx = x + off - int(self.run * 0.9) % 20
                surf.fill((34, 30, 40), (xx, y, 19, 9))
        lamp_y = deck - 70
        for k in range(-1, VW // 90 + 2):
            lx = k * 90 - int(self.run * 0.9) % 90
            surf.fill((255, 210, 120), (lx, lamp_y, 14, 3))
            surf.fill((255, 255, 230), (lx + 4, lamp_y, 6, 2))
            glow = self.props_cache.get("lampglow")
            if glow is None:
                glow = pygame.Surface((40, 30), pygame.SRCALPHA)
                for r in range(14, 0, -2):
                    pygame.draw.ellipse(glow, (255, 200, 120, 10), (20 - r * 1.4, 15 - r, r * 2.8, r * 2))
                self.props_cache["lampglow"] = glow
            surf.blit(glow, (lx - 13, lamp_y - 14))
        surf.set_clip(clip)

    def draw_bed(self, surf, deck):
        """Under the train: the bus itself, gold traces streaking by."""
        top = deck + 22
        if top >= VH:
            return
        surf.fill((14, 30, 24), (0, top, VW, VH - top))
        off = int(self.run) % 24
        for x in range(-24, VW + 24, 24):
            surf.fill((30, 24, 20), (x - off, top + 10, 10, 8))         # sleepers
        for y, wd in ((top + 9, 2), (top + 17, 2)):
            surf.fill((220, 170, 70), (0, y, VW, wd))                   # the rails: two fat traces
            surf.fill((255, 230, 150), (0, y, VW, 1))
        for i, y in enumerate(range(top + 24, VH, 5)):                  # the rest of the bus, lines blurring
            surf.fill((150, 110, 50) if i % 2 else (120, 90, 40), (0, y, VW, 1))
            sx = (i * 53 - int(self.run * (1.0 + i * 0.05))) % (VW + 60) - 30
            surf.fill((255, 220, 140), (sx, y, 24, 1))

    def draw_front(self, surf, cam_x, cam_y):
        deck = int(self.deck - cam_y)
        ceiling = deck - 112
        for x0, x1, inside in self.state_cols():
            if inside and x1 > x0 and ceiling > 0:
                surf.fill((18, 16, 22), (x0, 0, x1 - x0, ceiling))
                surf.fill((50, 46, 56), (x0, ceiling - 4, x1 - x0, 4))
                surf.fill(INK, (x0, ceiling, x1 - x0, 1))
        if self.sweep is not None:              # the tunnel mouth's concrete face
            e = int(self.sweep[0])
            surf.fill((70, 66, 74), (e - 8, 0, 10, VH))
            surf.fill((96, 92, 100), (e - 8, 0, 3, VH))
            surf.fill(INK, (e + 2, 0, 1, VH))

    # ---- painting the train
    def car_at(self, x):
        for c in self.cars:
            if c[0] <= x < c[1]:
                return c
        return None

    def ground_fill(self, w, h, x0, top):
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        s.fill((0, 0, 0, 0))
        d = self.deck - top
        for c0, c1, kind in self.cars:
            a, b = max(0, c0 - x0), min(w, c1 - x0)
            if a >= b:
                continue
            col = CAR_COL.get(kind, CAR_COL["flat"])
            s.fill(INK, (a, d, b - a, 22))
            s.fill(col, (a, d + 1, b - a, 19))
            s.fill(scale_rgb(col, 1.3), (a, d + 1, b - a, 2))
            s.fill(scale_rgb(col, 0.7), (a, d + 16, b - a, 4))
            for x in range(a, b):
                wx = x + x0
                if (wx - c0) % 12 == 4:
                    s.fill(scale_rgb(col, 1.4), (x, d + 5, 1, 1))
                    s.fill(scale_rgb(col, 1.4), (x, d + 13, 1, 1))
                if wx - c0 in (0, 1) or c1 - wx in (1, 2):
                    s.fill(INK, (x, d, 1, 22))
            if kind in ("box", "gun", "caboose"):
                for x in range(a, b):
                    if (x + x0 - c0) % 40 < 20:
                        s.fill((255, 214, 60), (x, d + 9, 1, 2))
        for (a0, a1, _), (b0, b1, _) in zip(self.cars, self.cars[1:]):
            g0, g1 = max(0, a1 - x0), min(w, b0 - x0)
            if g0 < g1:
                s.fill(INK, (g0, d + 6, g1 - g0, 5))
                s.fill((90, 90, 100), (g0, d + 7, g1 - g0, 3))
        return s

    def ground_edge(self, surf, f, x0, top):
        for c0, c1, kind in self.cars:
            a, b = max(f.x0, c0), min(f.x1, c1)
            if a >= b:
                continue
            sx0, sx1 = int(a - x0), int(b - x0)
            y = int(self.deck - top)
            surf.fill(INK, (sx0, y - 1, sx1 - sx0, 1))
            surf.fill((150, 154, 170), (sx0, y, sx1 - sx0, 2))
            for x in range(sx0, sx1):
                if (x + x0) % 6 == 0:
                    surf.fill((110, 114, 128), (x, y + 1, 2, 1))

    def paint_platform(self, surf, f, x0, top):
        a = (int(f.x0 - x0), int(f.y0 - top))
        b = (int(f.x1 - x0), int(f.y1 - top))
        pygame.draw.line(surf, INK, (a[0], a[1] + 2), (b[0], b[1] + 2), 6)
        pygame.draw.line(surf, (130, 134, 150), (a[0], a[1] + 1), (b[0], b[1] + 1), 3)
        pygame.draw.line(surf, (200, 204, 216), a, b, 1)

    def paint_block(self, surf, b, x0, top):
        r = b.rect.move(-x0, -top)
        if b.kind == "boxcar":
            col = (126, 70, 150)
            surf.fill(INK, r)
            surf.fill(col, r.inflate(-2, -2))
            surf.fill(scale_rgb(col, 1.3), (r.x + 1, r.y + 1, r.w - 2, 3))
            for x in range(r.x + 6, r.right - 4, 10):
                surf.fill(scale_rgb(col, 0.8), (x, r.y + 5, 1, r.h - 7))
            door = pygame.Rect(r.centerx - 12, r.y + 6, 24, r.h - 8)
            surf.fill(scale_rgb(col, 0.65), door)
            pygame.draw.rect(surf, INK, door, 1)
            surf.fill((200, 200, 210), (door.right - 5, door.centery - 1, 3, 2))
            font.draw(surf, "BLOAT", r.x + 6, r.y + 7, (255, 214, 60), 1, outline=None, font="tiny")
        elif b.kind == "tanker":
            col = (150, 154, 168)
            pygame.draw.rect(surf, INK, r, border_radius=10)
            pygame.draw.rect(surf, col, r.inflate(-2, -2), border_radius=9)
            surf.fill(scale_rgb(col, 1.3), (r.x + 6, r.y + 3, r.w - 12, 3))
            surf.fill(scale_rgb(col, 0.75), (r.x + 6, r.bottom - 6, r.w - 12, 3))
            for x in (r.x + r.w // 3, r.x + 2 * r.w // 3):
                surf.fill(scale_rgb(col, 0.7), (x, r.y + 1, 2, r.h - 2))
            surf.fill((80, 200, 255), (r.x + 10, r.centery - 2, r.w - 20, 4))
            surf.fill(INK, (r.centerx - 4, r.y - 3, 8, 4))
        elif b.kind == "cabin":
            col = (176, 62, 66)
            surf.fill(INK, r)
            surf.fill(col, r.inflate(-2, -2))
            surf.fill(scale_rgb(col, 1.3), (r.x - 2, r.y, r.w + 4, 3))
            for x in range(r.x + 4, r.right - 6, 10):
                surf.fill((255, 220, 150), (x, r.y + 6, 6, 5))
                surf.fill(INK, (x, r.y + 11, 6, 1))
        elif b.kind == "crates":        # a stack lashed down on a flatcar
            surf.fill(INK, r)
            surf.fill((140, 104, 66), r.inflate(-2, -2))
            for x in range(r.x, r.right, 12):
                pygame.draw.line(surf, (100, 72, 46), (x + 1, r.y + 1), (x + 1, r.bottom - 2))
            for y in range(r.y, r.bottom, 12):
                pygame.draw.line(surf, (100, 72, 46), (r.x + 1, y + 1), (r.right - 2, y + 1))
            pygame.draw.line(surf, (60, 60, 70), (r.x, r.y + 2), (r.right, r.bottom - 2), 1)
        else:
            surf.fill(INK, r)
            surf.fill((80, 84, 96), r.inflate(-2, -2))

    def prop_surface(self, kind, data):
        if kind == "lamp":
            s = pygame.Surface((8, 18), pygame.SRCALPHA)
            s.fill((60, 60, 70), (3, 4, 2, 14))
            s.fill((255, 120, 60), (1, 0, 6, 4))
            return outline(s)
        return None

    def draw_prop(self, surf, x, y, kind, data, cam_x, cam_y):
        if kind == "bogie":             # wheels under a car, spinning
            sx, sy = int(x - cam_x), int(y - cam_y)
            surf.fill(INK, (sx - 18, sy - 4, 36, 6))
            surf.fill((50, 50, 60), (sx - 17, sy - 3, 34, 4))
            a = self.run / 6
            for wx in (sx - 10, sx + 10):
                pygame.draw.circle(surf, INK, (wx, sy + 5), 7)
                pygame.draw.circle(surf, (70, 72, 84), (wx, sy + 5), 6)
                pygame.draw.circle(surf, (140, 144, 156), (wx, sy + 5), 2)
                for k in range(3):
                    b = a + k * 2.09
                    pygame.draw.line(surf, (40, 40, 48), (wx, sy + 5), (wx + int(math.cos(b) * 5),
                                                                        sy + 5 + int(math.sin(b) * 5)))
            if (self.t // 2) % 9 == 0:
                surf.fill((255, 230, 150), (sx - 12, sy + 11, 3, 1))
            return
        super().draw_prop(surf, x, y, kind, data, cam_x, cam_y)


# ================================================================ mission 3: the heatsink desert
class Desert(Theme):
    """Dunes of thermal paste between ranks of giant heatsink fins, under a white-hot sky."""
    name = "desert"
    base_cam = 150
    edge_col = (240, 200, 130)

    def __init__(self, seed=31):
        super().__init__(seed)
        self.sky = gradient(VW, VH, [(0, (120, 170, 220)), (0.5, (230, 210, 180)), (1, (255, 236, 200))])
        self.layers = [self.fin_layer(), self.dune_layer((214, 170, 120), 0.35, 200, 13),
                       self.dune_layer((200, 150, 100), 0.6, 250, 17)]

    def fin_layer(self):
        rng = random.Random(3)
        w, h = 520, 200
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        col = (190, 196, 210)
        for g in range(3):
            x0 = g * 180 + rng.randint(0, 40)
            hh = rng.randint(80, 150)
            s.fill((200, 178, 150), (x0, h - 30, 120, 30))          # the base, half buried
            for k in range(10):                         # a heatsink's fins standing up like mesas
                fx = x0 + k * 12
                fh = hh - abs(k - 5) * rng.randint(3, 6)
                s.fill(col, (fx, h - 30 - fh, 8, fh))
                s.fill(scale_rgb(col, 1.12), (fx, h - 30 - fh, 2, fh))
                s.fill(scale_rgb(col, 0.85), (fx + 6, h - 30 - fh, 2, fh))
        L = Layer(s, 0.12, 0.08, 60)
        L.fill = (214, 170, 120)
        return L

    def dune_layer(self, col, fx, y, seed):
        rng = random.Random(seed)
        w, h = 400, 120
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        pts = [(0, h)]
        ph = rng.uniform(0, 6)
        for x in range(0, w + 1, 8):
            pts.append((x, int(40 + 18 * math.sin(x / w * math.pi * 4 + ph) + 8 * math.sin(x / 23))))
        pts.append((w, h))
        pygame.draw.polygon(s, col, pts)
        pygame.draw.lines(s, scale_rgb(col, 1.15), False, pts[1:-1], 2)
        L = Layer(s, fx, fx * 0.6, y)
        L.fill = col
        return L

    def make_tex(self):
        rng = random.Random(41)
        t = pygame.Surface((96, 96))
        base = (220, 176, 120)
        t.fill(base)
        for _ in range(260):
            x, y = rng.randrange(96), rng.randrange(96)
            t.fill(scale_rgb(base, rng.choice((0.9, 1.06, 0.94, 1.1))), (x, y, 2, 1))
        for y in range(6, 96, 14):                      # wind ripples
            for x in range(96):
                if math.sin(x / 7 + y) > 0.6:
                    t.fill(scale_rgb(base, 0.88), (x, y + int(2 * math.sin(x / 9)), 1, 1))
        return t

    def ground_fill(self, w, h, x0, top):
        s = super().ground_fill(w, h, x0, top)
        dark = pygame.Surface((w, h), pygame.SRCALPHA)
        for y in range(h):
            k = min(1.0, max(0.0, (y + top - 430) / 160))
            dark.fill((80, 40, 20, int(120 * k)), (0, y, w, 1))
        s.blit(dark, (0, 0))
        return s

    def ground_edge(self, surf, f, x0, top):
        rng = random.Random(int(f.x0 * 3 + f.y0))
        for x in range(int(f.x0), int(f.x1) + 1):
            sx, sy = int(x - x0), int(f.y_at(x) - top)
            if not -2 <= sx <= surf.get_width() + 2:
                continue
            surf.fill((255, 226, 170), (sx, sy, 1, 2))
            surf.fill((200, 150, 100), (sx, sy + 2, 1, 2))
            if rng.random() < 0.01:
                surf.fill((240, 240, 250), (sx, sy - 2, 2, 2))

    def paint_platform(self, surf, f, x0, top):
        a = (int(f.x0 - x0), int(f.y0 - top))
        b = (int(f.x1 - x0), int(f.y1 - top))
        pygame.draw.line(surf, INK, (a[0], a[1] + 2), (b[0], b[1] + 2), 6)
        pygame.draw.line(surf, (200, 206, 220), (a[0], a[1] + 1), (b[0], b[1] + 1), 3)
        for x in range(a[0] + 3, b[0], 6):
            surf.fill((150, 156, 170), (x, a[1] + 1, 1, 3))

    def paint_block(self, surf, b, x0, top):
        r = b.rect.move(-x0, -top)
        if b.kind == "fin":             # a heatsink fin block: ribbed aluminium
            surf.fill(INK, r)
            surf.fill((180, 186, 200), r.inflate(-2, -2))
            for x in range(r.x + 2, r.right - 2, 5):
                surf.fill((220, 226, 236), (x, r.y + 1, 2, r.h - 2))
                surf.fill((140, 146, 160), (x + 3, r.y + 1, 1, r.h - 2))
            surf.fill((235, 200, 140), (r.x + 1, r.y, r.w - 2, 2))
        else:
            surf.fill(INK, r)
            surf.fill((170, 130, 90), r.inflate(-2, -2))
            surf.fill((200, 160, 110), (r.x + 1, r.y + 1, r.w - 2, 2))

    def prop_surface(self, kind, data):
        rng = random.Random(hash((kind, data.get("v", 0))) & 0xffff)
        if kind == "fan":               # a dead fan half buried in the sand
            s = pygame.Surface((44, 30), pygame.SRCALPHA)
            pygame.draw.circle(s, (70, 72, 84), (22, 24), 20)
            pygame.draw.circle(s, (40, 40, 50), (22, 24), 16)
            for k in range(5):
                a = k * 1.256 + rng.uniform(-0.2, 0.2)
                pygame.draw.line(s, (120, 124, 138), (22, 24), (22 + int(math.cos(a) * 15), 24 + int(math.sin(a) * 15)),
                                 4)
            pygame.draw.circle(s, (160, 164, 176), (22, 24), 4)
            s.fill((0, 0, 0, 0), (0, 26, 44, 4))
            return outline(s)
        if kind == "pipe":              # a heat pipe arching out of the sand
            w = data.get("w", 60)
            s = pygame.Surface((w, w // 2 + 6), pygame.SRCALPHA)
            pygame.draw.arc(s, (200, 120, 70), (3, 3, w - 6, w - 6), 0, math.pi, 6)
            pygame.draw.arc(s, (240, 170, 110), (5, 5, w - 10, w - 10), 0.3, math.pi - 0.3, 2)
            return outline(s)
        if kind == "spike":
            h = data.get("h", 30)
            s = pygame.Surface((10, h), pygame.SRCALPHA)
            s.fill((196, 202, 216), (2, 0, 6, h))
            s.fill((230, 236, 246), (2, 0, 2, h))
            return outline(s)
        if kind == "rock":
            s = pygame.Surface((22, 12), pygame.SRCALPHA)
            pygame.draw.ellipse(s, (190, 150, 110), (0, 1, 22, 12))
            pygame.draw.ellipse(s, (220, 190, 150), (4, 2, 8, 4))
            return outline(s)
        if kind == "bones":             # a long-dead cooling fan's frame, ribs up
            s = pygame.Surface((40, 16), pygame.SRCALPHA)
            for i in range(5):
                pygame.draw.arc(s, (230, 226, 214), (i * 7, 2, 12, 24), 0, math.pi, 2)
            return outline(s)
        return None

    def draw_front(self, surf, cam_x, cam_y):
        # heat shimmer: a few bright lines wavering near the ground
        for i in range(4):
            y = int(330 - cam_y + i * 9)
            if 0 <= y < VH:
                x = int((self.t * 0.7 + i * 61) % (VW + 80)) - 40
                surf.fill((255, 250, 230), (x + int(3 * math.sin(self.t / 9 + i)), y, 30, 1))


# ================================================================ mission 4: the coolant coast
class Coast(Theme):
    """Docks on stilts over a bright coolant sea; container stacks, cranes; then open water."""
    name = "coast"
    base_cam = 150
    edge_col = (170, 130, 90)
    SEA = 404

    def __init__(self, seed=41):
        super().__init__(seed)
        self.sky = gradient(VW, VH, [(0, (40, 110, 190)), (0.6, (130, 200, 235)), (1, (210, 240, 250))])
        self.layers = [self.cloud_layer(), self.island_layer()]
        self.cranes = self.crane_layer()
        self.under = None
        self.open_from = 1e9             # world x where the docks end and the cranes stop

    def cloud_layer(self):
        rng = random.Random(11)
        w, h = 420, 110
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        for i in range(5):
            cx, cy = rng.randint(20, w - 60), rng.randint(10, h - 30)
            for k in range(5):
                r = rng.randint(8, 16)
                ox = k * 9 - 18
                pygame.draw.circle(s, (235, 245, 252), (cx + ox, cy - (r // 2 if 0 < k < 4 else 0)), r)
            s.fill((200, 226, 242), (cx - 26, cy + 4, 52, 3))
        return Layer(s, 0.05, 0.02, 10)

    def island_layer(self):
        rng = random.Random(7)
        w, h = 480, 120
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        col = (90, 150, 170)
        for i in range(4):
            x = rng.randint(0, w - 120)
            pts = [(x, h)]
            for k in range(0, 121, 10):
                pts.append((x + k, h - 30 - int(30 * math.sin(k / 120 * math.pi)) - rng.randint(0, 8)))
            pts.append((x + 120, h))
            pygame.draw.polygon(s, col, pts)
            for k in range(3):                   # a capacitor lighthouse or two
                cx = x + 20 + k * 40
                s.fill(scale_rgb(col, 0.85), (cx, h - 70 - k * 5, 6, 30))
        return Layer(s, 0.08, 0.06, 120)

    def crane_layer(self):
        w, h = 360, 240
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        col = (60, 90, 120)
        x = 120
        for leg in (x, x + 40):
            s.fill(col, (leg, 60, 5, h - 60))
        for y in range(70, h, 24):
            pygame.draw.line(s, col, (x, y), (x + 44, y + 24), 2)
        s.fill(col, (x - 60, 50, 170, 8))
        s.fill(col, (x + 30, 30, 8, 20))
        pygame.draw.line(s, col, (x + 34, 30), (x - 60, 50), 1)
        pygame.draw.line(s, col, (x + 34, 30), (x + 108, 50), 1)
        s.fill(col, (x - 40, 58, 2, 40))
        s.fill(col, (x - 46, 96, 14, 6))
        return Layer(s, 0.4, 0.25, 90)

    def draw_back(self, surf, cam_x, cam_y):
        super().draw_back(surf, cam_x, cam_y)
        L = self.cranes                                         # dockside cranes, only along the docks
        w = L.surf.get_width()
        base = cam_x * L.fx
        cy = int(L.y - (cam_y - self.base_cam) * L.fy)
        for k in range(int(base // w), int(base // w) + VW // w + 2):
            if k * w / L.fx < self.open_from - VW:
                sx = int(k * w - base)
                if -w < sx < VW:
                    surf.blit(L.surf, (sx, cy))
        y = int(self.SEA - 6 - cam_y)
        if y < VH:                                              # the sea, out to the horizon behind
            surf.fill((40, 170, 200), (0, max(0, y - 30), VW, VH))
            for i, yy in enumerate(range(y - 28, VH, 6)):
                x = int((i * 37 + self.t * 0.4 * (1 + i % 3) - cam_x * 0.6) % (VW + 40)) - 20
                surf.fill((150, 230, 245), (x, yy, 12, 1))
                surf.fill((150, 230, 245), ((x + 120) % (VW + 40) - 20, yy, 8, 1))

    def make_tex(self):
        # under the quay: the same sea as out beyond it, with the stilts it stands on
        t = pygame.Surface((64, 64))
        t.fill((40, 170, 200))
        rng = random.Random(4)
        for _ in range(40):
            t.fill((150, 230, 245), (rng.randrange(64), rng.randrange(64), 6, 1))
        for x in (10, 42):
            t.fill(INK, (x - 1, 0, 6, 64))
            t.fill((110, 80, 54), (x, 0, 4, 64))
            t.fill((140, 104, 70), (x, 0, 1, 64))
        return t

    def ground_edge(self, surf, f, x0, top):
        if f.kind == "water":
            a, b = int(f.x0 - x0), int(f.x1 - x0)
            y = int(f.y0 - top)
            surf.fill((170, 240, 250), (a, y, b - a, 2))
            return
        a, b = int(f.x0 - x0), int(f.x1 - x0)
        for x in range(a, b + 1):
            y = int(f.y_at(x + x0) - top)
            surf.fill((150, 110, 70), (x, y, 1, 3))
            surf.fill((190, 150, 100), (x, y, 1, 1))
            if (x + x0) % 10 == 0:
                surf.fill(INK, (x, y, 1, 3))

    def paint_platform(self, surf, f, x0, top):
        a = (int(f.x0 - x0), int(f.y0 - top))
        b = (int(f.x1 - x0), int(f.y1 - top))
        pygame.draw.line(surf, INK, (a[0], a[1] + 2), (b[0], b[1] + 2), 7)
        pygame.draw.line(surf, (160, 116, 74), (a[0], a[1] + 1), (b[0], b[1] + 1), 4)
        for x in range(a[0], b[0], 10):
            surf.fill(INK, (x, a[1], 1, 4))
        for x in range(a[0] + 4, b[0], 40):                    # pilings down into the water
            surf.fill(INK, (x - 1, a[1] + 3, 6, 60))
            surf.fill((110, 80, 54), (x, a[1] + 3, 4, 60))

    def paint_block(self, surf, b, x0, top):
        r = b.rect.move(-x0, -top)
        if b.kind == "container":       # a shipping container: a RAM stick on its side
            col = b.data.get("col", (40, 120, 70))
            surf.fill(INK, r)
            surf.fill(col, r.inflate(-2, -2))
            for x in range(r.x + 4, r.right - 3, 5):
                surf.fill(scale_rgb(col, 0.8), (x, r.y + 2, 1, r.h - 4))
            surf.fill(scale_rgb(col, 1.3), (r.x + 1, r.y + 1, r.w - 2, 2))
            for x in range(r.x + 3, r.right - 3, 4):
                surf.fill((230, 190, 80), (x, r.bottom - 4, 2, 3))
        elif b.kind == "quay":
            surf.fill(INK, r)
            surf.fill((150, 150, 156), r.inflate(-2, -2))
            for y in range(r.y + 6, r.bottom, 8):
                surf.fill((120, 120, 126), (r.x + 1, y, r.w - 2, 1))
        else:
            surf.fill(INK, r)
            surf.fill((120, 100, 80), r.inflate(-2, -2))

    def prop_surface(self, kind, data):
        if kind == "bollard":
            s = pygame.Surface((10, 10), pygame.SRCALPHA)
            s.fill((60, 60, 70), (2, 2, 6, 8))
            s.fill((90, 90, 100), (0, 0, 10, 3))
            return outline(s)
        if kind == "buoy":
            s = pygame.Surface((12, 16), pygame.SRCALPHA)
            pygame.draw.ellipse(s, (230, 60, 50), (0, 6, 12, 10))
            s.fill((240, 240, 240), (5, 0, 2, 8))
            return outline(s)
        if kind == "net":
            s = pygame.Surface((30, 20), pygame.SRCALPHA)
            for i in range(0, 30, 4):
                pygame.draw.line(s, (120, 110, 90), (i, 0), (i + 6, 20))
                pygame.draw.line(s, (120, 110, 90), (i + 6, 0), (i, 20))
            return s
        return None

    def draw_front(self, surf, cam_x, cam_y):
        y = int(self.SEA - cam_y)
        if y < VH:                                              # anything below the surface is under it
            if self.under is None:
                self.under = pygame.Surface((VW, VH), pygame.SRCALPHA)
                self.under.fill((30, 150, 190, 130))
            top = max(0, y + 1)
            surf.blit(self.under, (0, top), (0, 0, VW, VH - top))
        if 0 <= y < VH:                                         # little waves along the surface
            for x in range(0, VW, 8):
                if (x // 8 + self.t // 10) % 3 == 0:
                    surf.fill((200, 250, 255), (x - int(cam_x) % 8, y - 1, 4, 1))


# ================================================================ mission 5: the CPU
class Cpu(Theme):
    """Inside the die: dark silicon, glowing interconnect, forests of transistor pillars."""
    name = "cpu"
    base_cam = 150
    edge_col = (90, 230, 255)

    def __init__(self, seed=51):
        super().__init__(seed)
        self.sky = gradient(VW, VH, [(0, (6, 6, 20)), (0.5, (20, 16, 50)), (1, (40, 24, 70))])
        self.layers = [self.grid_layer(), self.pillar_layer((40, 34, 90), 0.3, 120, 5),
                       self.pillar_layer((30, 26, 70), 0.6, 170, 9)]

    def grid_layer(self):
        w, h = 240, 240
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        for x in range(0, w, 24):
            s.fill((30, 40, 90), (x, 0, 1, h))
        for y in range(0, h, 24):
            s.fill((30, 40, 90), (0, y, w, 1))
        rng = random.Random(2)
        for _ in range(12):
            x, y = rng.randrange(0, w, 24), rng.randrange(0, h, 24)
            s.fill((60, 120, 200), (x - 1, y - 1, 3, 3))
        return Layer(s, 0.1, 0.1, 0)

    def pillar_layer(self, col, fx, y, seed):
        rng = random.Random(seed)
        w, h = 360, 260
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        for i in range(8):
            x = rng.randint(0, w - 20)
            pw = rng.randint(10, 22)
            ph = rng.randint(100, 240)
            s.fill(col, (x, h - ph, pw, ph))
            s.fill(scale_rgb(col, 1.4), (x, h - ph, 2, ph))
            for yy in range(h - ph + 8, h, 16):
                s.fill((80, 200, 255), (x + pw // 2 - 1, yy, 2, 2))
        L = Layer(s, fx, fx * 0.6, y)
        L.fill = col
        return L

    def draw_back(self, surf, cam_x, cam_y):
        super().draw_back(surf, cam_x, cam_y)
        # signals racing along the interconnect
        for i in range(6):
            y = 40 + i * 37
            x = int((self.t * (2 + i % 3) + i * 97 - cam_x * 0.2) % (VW + 60)) - 30
            surf.fill((120, 230, 255), (x, y, 14, 1))
            surf.fill((255, 255, 255), (x + 12, y, 2, 1))

    def make_tex(self):
        t = pygame.Surface((48, 48))
        t.fill((22, 24, 52))
        for x in range(0, 48, 12):
            t.fill((32, 36, 72), (x, 0, 1, 48))
            t.fill((32, 36, 72), (0, x, 48, 1))
        t.fill((180, 120, 60), (5, 17, 14, 1))
        t.fill((180, 120, 60), (18, 17, 1, 20))
        t.fill((60, 160, 220), (30, 30, 3, 3))
        return t

    def ground_edge(self, surf, f, x0, top):
        a, b = int(f.x0 - x0), int(f.x1 - x0)
        for x in range(a, b + 1):
            y = int(f.y_at(x + x0) - top)
            surf.fill((40, 120, 200), (x, y + 1, 1, 2))
            surf.fill((140, 240, 255), (x, y, 1, 1))

    def paint_platform(self, surf, f, x0, top):
        a = (int(f.x0 - x0), int(f.y0 - top))
        b = (int(f.x1 - x0), int(f.y1 - top))
        pygame.draw.line(surf, INK, (a[0], a[1] + 2), (b[0], b[1] + 2), 6)
        pygame.draw.line(surf, (60, 70, 140), (a[0], a[1] + 1), (b[0], b[1] + 1), 3)
        pygame.draw.line(surf, (140, 240, 255), a, b, 1)

    def paint_block(self, surf, b, x0, top):
        r = b.rect.move(-x0, -top)
        surf.fill(INK, r)
        surf.fill((40, 42, 90), r.inflate(-2, -2))
        surf.fill((70, 80, 150), (r.x + 1, r.y + 1, r.w - 2, 2))
        for y in range(r.y + 6, r.bottom - 2, 8):
            for x in range(r.x + 4, r.right - 4, 8):
                surf.fill((60, 170, 230), (x, y, 2, 2))

    def prop_surface(self, kind, data):
        if kind == "pillar":
            h = data.get("h", 80)
            s = pygame.Surface((16, h), pygame.SRCALPHA)
            s.fill((50, 50, 110), (2, 0, 12, h))
            s.fill((90, 100, 180), (2, 0, 3, h))
            for y in range(6, h, 12):
                s.fill((120, 230, 255), (7, y, 2, 3))
            return outline(s)
        if kind == "core":              # a CPU core block in the background, lit up
            s = pygame.Surface((60, 60), pygame.SRCALPHA)
            s.fill((30, 34, 80), (0, 0, 60, 60))
            pygame.draw.rect(s, (90, 200, 255), (0, 0, 60, 60), 1)
            for y in range(6, 56, 8):
                for x in range(6, 56, 8):
                    s.fill((50, 90, 170), (x, y, 4, 4))
            return s
        return None


THEMES = {"jungle": Jungle, "bus": Bus, "desert": Desert, "coast": Coast, "cpu": Cpu}
