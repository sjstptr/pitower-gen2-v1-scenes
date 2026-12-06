"""The places: each mission's sky, parallax layers, ground texture and edge, platforms, blocks and props.

A Theme paints into the level's terrain chunks (ground_fill, ground_edge, paint_block,
paint_platform) and draws the moving parts every frame (sky, layers, props, breakable blocks).
Parallax layers are strips that tile sideways; `base_cam` is the camera height they're drawn for.
"""
import math
import random

import pygame

from .const import INK, VH, VW, mix, scale_rgb
from .rig import outline


def gradient(w, h, stops):
    """A vertical gradient through (position 0..1, colour) stops."""
    s = pygame.Surface((w, h))
    for y in range(h):
        k = y / max(1, h - 1)
        for (k0, c0), (k1, c1) in zip(stops, stops[1:]):
            if k0 <= k <= k1:
                s.fill(mix(c0, c1, (k - k0) / max(1e-6, k1 - k0)), (0, y, w, 1))
                break
    return s


class Layer:
    """fx, fy: how far it moves with the camera. fr: how far with the scenery rushing past (the train)."""

    def __init__(self, surf, fx, fy, y, fr=0.0):
        self.surf, self.fx, self.fy, self.y, self.fr = surf, fx, fy, y, fr


class Theme:
    name = "base"
    base_cam = 170
    edge_col = (90, 200, 90)

    def __init__(self, seed=1):
        self.rng = random.Random(seed)
        self.sky = gradient(VW, VH, [(0, (30, 40, 60)), (1, (80, 100, 120))])
        self.layers = []
        self.tex = self.make_tex()
        self.props_cache = {}
        self.t = 0
        self.run = 0.0          # how far the scenery has rushed by (only moving places use it)

    # ------------------------------------------------------------ every frame
    def update(self):
        self.t += 1

    def draw_back(self, surf, cam_x, cam_y):
        surf.blit(self.sky, (0, 0))
        for L in self.layers:
            w = L.surf.get_width()
            x = -int(cam_x * L.fx + self.run * L.fr) % w
            y = int(L.y - (cam_y - self.base_cam) * L.fy)
            for k in range(-1, VW // w + 2):
                if -w < x + k * w < VW:
                    surf.blit(L.surf, (x + k * w, y))
            self.below_layer(surf, L, y)

    def below_layer(self, surf, L, y):
        """Fill under a layer that doesn't reach the bottom of the view."""
        bottom = y + L.surf.get_height()
        if bottom < VH and getattr(L, "fill", None):
            surf.fill(L.fill, (0, bottom, VW, VH - bottom))

    def draw_front(self, surf, cam_x, cam_y):
        pass

    # ------------------------------------------------------------ terrain chunks
    def make_tex(self):
        t = pygame.Surface((64, 64))
        t.fill((90, 80, 70))
        return t

    def ground_fill(self, w, h, x0, top):
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        tw, th = self.tex.get_size()
        ox = x0 % tw
        oy = top % th
        for y in range(-oy, h, th):
            for x in range(-ox, w, tw):
                s.blit(self.tex, (x, y))
        return s

    def ground_edge(self, surf, f, x0, top):
        pygame.draw.line(surf, self.edge_col, (f.x0 - x0, f.y0 - top), (f.x1 - x0, f.y1 - top), 2)

    def paint_platform(self, surf, f, x0, top):
        pygame.draw.line(surf, (140, 100, 60), (f.x0 - x0, f.y0 - top + 1), (f.x1 - x0, f.y1 - top + 1), 4)

    def paint_block(self, surf, b, x0, top):
        r = b.rect.move(-x0, -top)
        surf.fill((80, 76, 84), r)
        pygame.draw.rect(surf, INK, r, 1)

    # ------------------------------------------------------------ props and breakables
    def prop_surface(self, kind, data):
        return None

    def draw_prop(self, surf, x, y, kind, data, cam_x, cam_y):
        key = (kind, data.get("v", 0))
        s = self.props_cache.get(key)
        if s is None:
            s = self.props_cache[key] = self.prop_surface(kind, data)
        if s is None:
            return
        surf.blit(s, (int(x - cam_x) - s.get_width() // 2, int(y - cam_y) - s.get_height()))

    def draw_block(self, surf, b, cam_x, cam_y):
        """Breakables every place has: crates, sandbags, cages and barrels."""
        r = b.rect.move(-int(cam_x), -int(cam_y))
        hit = b.flash > 0
        if b.kind == "crate":
            surf.fill(INK, r)
            surf.fill((255, 255, 255) if hit else (150, 110, 70), r.inflate(-2, -2))
            surf.fill((180, 140, 90), (r.x + 1, r.y + 1, r.w - 2, 2))
            pygame.draw.line(surf, (100, 70, 50), (r.x + 2, r.y + 2), (r.right - 3, r.bottom - 3))
            pygame.draw.line(surf, (100, 70, 50), (r.right - 3, r.y + 2), (r.x + 2, r.bottom - 3))
            pygame.draw.rect(surf, (110, 80, 54), r.inflate(-2, -2), 1)
        elif b.kind == "sandbag":
            surf.fill(INK, r)
            for row in range(0, r.h - 1, 5):
                off = 4 if (row // 5) % 2 else 0
                for x in range(r.x + 1 - off, r.right - 1, 8):
                    bx = max(r.x + 1, x)
                    bw = min(7, r.right - 1 - bx)
                    if bw > 0:
                        surf.fill((255, 255, 255) if hit else (170, 156, 110), (bx, r.y + 1 + row, bw, 4))
                        surf.fill((200, 186, 140), (bx, r.y + 1 + row, bw, 1))
        elif b.kind == "cage":          # quarantine cage round a hostage
            col = (255, 255, 255) if hit else (180, 186, 200)
            pygame.draw.rect(surf, INK, r, 1)
            for x in range(r.x + 1, r.right, 4):
                surf.fill(col, (x, r.y + 1, 1, r.h - 2))
            surf.fill(col, (r.x + 1, r.y + 1, r.w - 2, 2))
            surf.fill((255, 214, 60), (r.x + 1, r.y + 1, r.w - 2, 1))
            surf.fill((200, 50, 50), (r.centerx - 2, r.y + r.h // 2, 4, 3))
        elif b.kind == "barrel":        # a drum of thermal paste: goes up when shot
            surf.fill(INK, r)
            body = (255, 255, 255) if hit else (200, 60, 50)
            surf.fill(body, r.inflate(-2, -2))
            surf.fill(scale_rgb(body, 1.25), (r.x + 2, r.y + 1, 2, r.h - 2))
            surf.fill(scale_rgb(body, 0.7), (r.right - 4, r.y + 1, 2, r.h - 2))
            for y in (r.y + 3, r.bottom - 4):
                surf.fill(scale_rgb(body, 0.6), (r.x + 1, y, r.w - 2, 1))
            surf.fill((255, 214, 60), (r.centerx - 2, r.centery - 2, 4, 4))
            surf.fill(INK, (r.centerx - 1, r.centery - 1, 2, 2))
        else:
            surf.fill(INK, r)
            surf.fill((255, 255, 255) if hit else (150, 120, 80), r.inflate(-2, -2))


# ================================================================ mission 1: the southbridge jungle
PCB = (36, 104, 62)


def capacitor(h, sleeve=(40, 90, 170), top=(190, 196, 208), stripe=(220, 226, 236), w=14):
    """An electrolytic capacitor standing up: sleeve, minus stripe, scored silver top."""
    s = pygame.Surface((w + 2, h + 4), pygame.SRCALPHA)
    body = pygame.Rect(1, 3, w, h)
    s.fill(sleeve, body)
    s.fill(scale_rgb(sleeve, 1.35), (2, 4, 2, h - 2))
    s.fill(scale_rgb(sleeve, 0.65), (w - 3, 4, 3, h - 2))
    s.fill(stripe, (w // 2 + 1, 6, 2, h - 8))
    for y in range(8, h - 4, 5):
        s.fill(scale_rgb(sleeve, 0.5), (w // 2 + 1, y, 2, 1))
    pygame.draw.ellipse(s, top, (1, 0, w, 6))
    pygame.draw.line(s, scale_rgb(top, 0.6), (w // 2 + 1, 1), (w // 2 + 1, 4))
    pygame.draw.line(s, scale_rgb(top, 0.6), (4, 3), (w - 2, 3))
    s.fill(scale_rgb(top, 0.75), (1, h + 1, w, 2))
    return s


def fronds(s, cx, cy, n, length, col, rng, droop=0.5):
    """Palm fronds fanning out from (cx, cy)."""
    dark = scale_rgb(col, 0.65)
    for i in range(n):
        a = math.pi * (0.05 + 0.9 * i / max(1, n - 1)) + rng.uniform(-0.12, 0.12)
        L = length * rng.uniform(0.75, 1.1)
        pts = []
        for k in range(int(L)):
            t = k / L
            x = cx + math.cos(a) * k
            y = cy - math.sin(a) * k + droop * (t * t) * L * 0.9
            pts.append((x, y))
        for k, (x, y) in enumerate(pts):
            leaf = int(4 * math.sin(math.pi * k / len(pts)) + 1)
            pygame.draw.line(s, dark if i % 2 else col, (x, y), (x + math.cos(a + 1.4) * 0.5, y + leaf), 2)
        if len(pts) > 1:
            pygame.draw.lines(s, scale_rgb(col, 1.25), False, pts, 1)


class Jungle(Theme):
    name = "jungle"
    base_cam = 150
    edge_col = (96, 210, 90)

    def __init__(self, seed=11):
        super().__init__(seed)
        self.sky = gradient(VW, VH, [(0, (16, 40, 52)), (0.45, (44, 98, 96)), (0.75, (120, 170, 130)),
                                     (1, (150, 190, 140))])
        self.layers = [self.far_layer(), self.mid_layer(), self.near_layer()]
        self.motes = [(self.rng.uniform(0, 400), self.rng.uniform(0, VH), self.rng.uniform(0, 6.28)) for _ in range(18)]

    def far_layer(self):
        """Haze: chip temples on the skyline, capacitor towers, a sun through the mist."""
        rng = random.Random(5)
        w, h = 480, 260
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        haze = (70, 120, 112)
        for i in range(5):              # a stepped temple: a chip with its pins as columns
            x = i * 96 + rng.randint(0, 40)
            tw = rng.randint(50, 80)
            th = rng.randint(40, 70)
            base = h - 40
            for step in range(3):
                sw = tw - step * 14
                s.fill(scale_rgb(haze, 0.92 - step * 0.04), (x + step * 7, base - th - step * 10, sw, 12))
            s.fill(scale_rgb(haze, 0.88), (x, base - th + 10, tw, th))
            for px in range(x + 3, x + tw - 3, 6):
                s.fill(scale_rgb(haze, 1.08), (px, base - th + 14, 3, th - 14))
        for i in range(7):              # capacitor towers further back
            x = rng.randint(0, w)
            hh = rng.randint(80, 150)
            s.fill(scale_rgb(haze, 1.12), (x, h - 40 - hh, 12, hh))
            pygame.draw.ellipse(s, scale_rgb(haze, 1.25), (x, h - 44 - hh, 12, 6))
        s.fill(scale_rgb(haze, 0.86), (0, h - 40, w, 40))
        L = Layer(s, 0.15, 0.08, 20)
        L.fill = scale_rgb(haze, 0.86)
        return L

    def mid_layer(self):
        """Capacitor palms and hanging ribbon-cable vines, darker and closer."""
        rng = random.Random(9)
        w, h = 400, 300
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        col = (34, 72, 66)
        for i in range(6):
            x = i * 66 + rng.randint(-10, 10)
            hh = rng.randint(120, 200)
            trunk = pygame.Rect(x, h - hh, 12, hh)
            s.fill(col, trunk)
            s.fill(scale_rgb(col, 1.2), (x + 2, h - hh, 2, hh))
            pygame.draw.ellipse(s, scale_rgb(col, 1.3), (x, h - hh - 3, 12, 6))
            fronds(s, x + 6, h - hh - 2, 7, 34, (40, 92, 70), rng, 0.7)
        for i in range(10):             # vines of ribbon cable
            x = rng.randint(0, w)
            vl = rng.randint(40, 120)
            for y in range(0, vl):
                xx = x + int(3 * math.sin(y / 9 + i))
                s.fill((48, 88, 74), (xx, y, 3, 1))
        s.fill(scale_rgb(col, 0.9), (0, h - 20, w, 20))
        L = Layer(s, 0.4, 0.25, 70)
        L.fill = scale_rgb(col, 0.9)
        return L

    def near_layer(self):
        """A low bank of undergrowth just behind the path."""
        rng = random.Random(13)
        w, h = 320, 120
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        col = (28, 70, 50)
        for i in range(26):
            x = rng.randint(-10, w)
            r = rng.randint(10, 22)
            pygame.draw.circle(s, col, (x, h - rng.randint(10, 40)), r)
            pygame.draw.circle(s, scale_rgb(col, 1.25), (x - r // 3, h - rng.randint(30, 50)), r // 3)
        s.fill(col, (0, h - 30, w, 30))
        L = Layer(s, 0.7, 0.55, 220)
        L.fill = col
        return L

    def draw_back(self, surf, cam_x, cam_y):
        super().draw_back(surf, cam_x, cam_y)
        # light shafts through the canopy
        for i in range(3):
            x = int((i * 130 - cam_x * 0.25) % 400) - 60
            shaft = self.props_cache.get("shaft")
            if shaft is None:
                shaft = pygame.Surface((40, VH), pygame.SRCALPHA)
                for y in range(VH):
                    shaft.fill((255, 255, 210, max(0, 26 - y // 14)), (int(y * 0.25), y, 26, 1))
                self.props_cache["shaft"] = shaft
            surf.blit(shaft, (x, 0))

    def draw_front(self, surf, cam_x, cam_y):
        # drifting spores, catching the light
        for i, (x, y, ph) in enumerate(self.motes):
            xx = int((x - cam_x * 1.1 + self.t * 0.15) % (VW + 40)) - 20
            yy = int((y + math.sin(self.t / 50 + ph) * 8 - cam_y * 0.2) % VH)
            if (self.t // 8 + i) % 5:
                surf.fill((220, 255, 170), (xx, yy, 1, 1))

    def make_tex(self):
        """Circuit board soil: green, with copper traces, vias and the odd component."""
        rng = random.Random(21)
        t = pygame.Surface((96, 96))
        t.fill(PCB)
        for _ in range(140):
            x, y = rng.randrange(96), rng.randrange(96)
            t.fill(scale_rgb(PCB, rng.choice((0.85, 1.12, 0.92))), (x, y, 2, 2))
        copper = (170, 130, 60)
        for _ in range(7):
            x, y = rng.randrange(96), rng.randrange(96)
            for _ in range(5):
                dx, dy = rng.choice(((1, 0), (0, 1), (1, 1), (1, -1)))
                n = rng.randint(6, 18)
                for k in range(n):
                    t.fill(copper, ((x + dx * k) % 96, (y + dy * k) % 96, 1, 1))
                x, y = (x + dx * n) % 96, (y + dy * n) % 96
            pygame.draw.circle(t, (200, 170, 90), (x, y), 2)
            t.fill((20, 50, 30), (x, y, 1, 1))
        for _ in range(3):
            x, y = rng.randrange(88), rng.randrange(90)
            t.fill((30, 30, 34), (x, y, 8, 4))
            t.fill((200, 200, 210), (x, y + 4, 1, 1))
            t.fill((200, 200, 210), (x + 7, y + 4, 1, 1))
        # deeper down it's darker
        return t

    def ground_fill(self, w, h, x0, top):
        s = super().ground_fill(w, h, x0, top)
        # shade with depth below the surface: a band of darkness from 40 px down
        dark = pygame.Surface((w, h), pygame.SRCALPHA)
        for y in range(h):
            world_y = y + top
            k = min(1.0, max(0.0, (world_y - 430) / 160))
            dark.fill((0, 0, 0, int(150 * k)), (0, y, w, 1))
        s.blit(dark, (0, 0))
        return s

    def ground_edge(self, surf, f, x0, top):
        rng = random.Random(int(f.x0 * 7 + f.y0))
        n = int(f.x1 - f.x0)
        for i in range(0, n + 1):
            x = f.x0 + i
            y = f.y_at(x)
            sx, sy = int(x - x0), int(y - top)
            if not -2 <= sx <= surf.get_width() + 2:
                continue
            surf.fill((60, 40, 30), (sx, sy + 3, 1, 3))           # soil under the moss
            surf.fill((50, 150, 70), (sx, sy, 1, 4))
            surf.fill(self.edge_col, (sx, sy, 1, 2))
            if rng.random() < 0.35:                               # blades of grass
                hgt = rng.randint(1, 4)
                surf.fill((120, 230, 110) if rng.random() < 0.5 else (70, 170, 80), (sx, sy - hgt, 1, hgt))
            if rng.random() < 0.02:                               # a solder blob in the dirt
                pygame.draw.circle(surf, (190, 196, 206), (sx, sy + 7), 2)
                surf.fill((240, 240, 250), (sx - 1, sy + 6, 1, 1))

    def paint_platform(self, surf, f, x0, top):
        """A branch, or a copper bar bolted between trees."""
        kind = f.kind
        a = (f.x0 - x0, f.y0 - top)
        b = (f.x1 - x0, f.y1 - top)
        if kind == "bar":
            pygame.draw.line(surf, INK, (a[0], a[1] + 2), (b[0], b[1] + 2), 6)
            pygame.draw.line(surf, (190, 140, 70), (a[0], a[1] + 1), (b[0], b[1] + 1), 3)
            pygame.draw.line(surf, (240, 200, 120), a, b, 1)
            for x in range(int(a[0]) + 4, int(b[0]), 16):
                surf.fill((120, 90, 50), (x, a[1] + 2, 2, 2))
            return
        pygame.draw.line(surf, INK, (a[0], a[1] + 2), (b[0], b[1] + 2), 7)
        pygame.draw.line(surf, (110, 74, 50), (a[0], a[1] + 2), (b[0], b[1] + 2), 5)
        pygame.draw.line(surf, (150, 104, 70), (a[0], a[1] + 1), (b[0], b[1] + 1), 2)
        rng = random.Random(int(f.x0))
        for x in range(int(a[0]), int(b[0]), 7):
            if rng.random() < 0.5:
                pygame.draw.circle(surf, (60, 150, 70), (x, int(a[1]) - 1), 3)
                surf.fill((110, 210, 100), (x - 1, int(a[1]) - 3, 2, 1))

    def paint_block(self, surf, b, x0, top):
        r = b.rect.move(-x0, -top)
        if b.kind == "stone":           # temple stone: a chip's body, pins down the side
            surf.fill(INK, r)
            surf.fill((50, 52, 60), r.inflate(-2, -2))
            surf.fill((70, 74, 84), (r.x + 1, r.y + 1, r.w - 2, 3))
            for y in range(r.y + 6, r.bottom - 3, 6):
                surf.fill((170, 176, 188), (r.x - 1, y, 2, 2))
                surf.fill((170, 176, 188), (r.right - 1, y, 2, 2))
            for y in range(r.y + 4, r.bottom - 2, 9):
                for x in range(r.x + 4, r.right - 4, 9):
                    surf.fill((44, 46, 54), (x, y, 5, 1))
            pygame.draw.circle(surf, (80, 84, 96), (r.x + 6, r.y + 8), 2)
            surf.fill((60, 150, 70), (r.x + 1, r.y, r.w - 2, 2))
        elif b.kind == "log":
            surf.fill(INK, r)
            surf.fill((110, 74, 50), r.inflate(-2, -2))
            surf.fill((150, 104, 70), (r.x + 1, r.y + 1, r.w - 2, 2))
            for x in range(r.x + 3, r.right - 2, 5):
                surf.fill((90, 60, 40), (x, r.y + 4, 1, r.h - 6))
        else:
            super().paint_block(surf, b, x0, top)

    def prop_surface(self, kind, data):
        rng = random.Random(hash((kind, data.get("v", 0))) & 0xffff)
        if kind == "palm":
            h = data.get("h", 80)
            w = 80
            s = pygame.Surface((w, h + 30), pygame.SRCALPHA)
            sleeve = rng.choice(((40, 90, 170), (30, 30, 40), (120, 50, 140), (40, 120, 90)))
            c = capacitor(h, sleeve)
            s.blit(c, (w // 2 - c.get_width() // 2, 30 - 2))
            fronds(s, w // 2, 32, 9, 34, (70, 170, 80), rng, 0.8)
            fronds(s, w // 2, 30, 5, 26, (110, 210, 100), rng, 0.6)
            return outline(s)
        if kind == "fern":
            s = pygame.Surface((36, 22), pygame.SRCALPHA)
            for i in range(9):
                a = math.pi * (0.1 + 0.8 * i / 8)
                L = rng.randint(10, 17)
                pygame.draw.line(s, (60, 160, 70) if i % 2 else (90, 200, 90), (18, 21),
                                 (18 + math.cos(a) * L, 21 - math.sin(a) * L), 2)
            return outline(s)
        if kind == "rock":
            s = pygame.Surface((18, 10), pygame.SRCALPHA)
            pygame.draw.ellipse(s, (170, 176, 190), (0, 1, 18, 10))
            pygame.draw.ellipse(s, (220, 226, 236), (3, 2, 7, 4))
            return outline(s)
        if kind == "temple":            # a big ruined chip temple, behind the path
            w, h = data.get("w", 120), data.get("h", 90)
            s = pygame.Surface((w, h), pygame.SRCALPHA)
            s.fill((42, 44, 52), (0, 18, w, h - 18))
            for step in range(3):
                s.fill((52 + step * 6, 54 + step * 6, 62 + step * 6), (step * 10, 18 - step * 6 - 6, w - step * 20, 7))
            for x in range(6, w - 6, 10):
                s.fill((150, 156, 168), (x, 26, 4, h - 26))
                s.fill((110, 114, 126), (x + 3, 26, 1, h - 26))
            s.fill((30, 30, 36), (w // 2 - 10, h - 30, 20, 30))
            pygame.draw.circle(s, (255, 214, 60), (w // 2, 40), 5, 1)
            for _ in range(14):
                x = rng.randint(0, w)
                vl = rng.randint(10, h - 10)
                pygame.draw.line(s, (60, 140, 70), (x, 14), (x + rng.randint(-3, 3), 14 + vl), 2)
            return outline(s)
        if kind == "fire":
            return None
        if kind == "sign":
            s = pygame.Surface((20, 26), pygame.SRCALPHA)
            s.fill((100, 70, 50), (9, 10, 2, 16))
            pygame.draw.polygon(s, (255, 214, 60), [(10, 0), (20, 14), (0, 14)])
            pygame.draw.polygon(s, INK, [(10, 0), (20, 14), (0, 14)], 1)
            s.fill(INK, (9, 4, 2, 5))
            s.fill(INK, (9, 11, 2, 2))
            return outline(s)
        return None

    def draw_prop(self, surf, x, y, kind, data, cam_x, cam_y):
        if kind == "fire":          # a campfire of resistors, flames flickering
            sx, sy = int(x - cam_x), int(y - cam_y)
            for i, dx in enumerate((-5, 0, 5)):
                surf.fill((200, 170, 120), (sx + dx - 3, sy - 3, 7, 3))
                surf.fill((200, 60, 60), (sx + dx - 1, sy - 3, 1, 3))
                surf.fill((60, 60, 200), (sx + dx + 1, sy - 3, 1, 3))
            for k in range(5):
                fl = (self.t // 3 + k * 3) % 7
                hgt = 4 + (fl % 4) * 2
                col = ((255, 240, 140), (255, 180, 60), (255, 110, 40))[k % 3]
                surf.fill(col, (sx - 5 + k * 2 + (fl % 2), sy - 3 - hgt, 2, hgt))
            return
        super().draw_prop(surf, x, y, kind, data, cam_x, cam_y)

    def draw_block(self, surf, b, cam_x, cam_y):
        r = b.rect.move(-int(cam_x), -int(cam_y))
        hit = b.flash > 0
        if b.kind == "hut":           # a DIP chip up on its pins, a door, a thatch of ribbon cable
            stilt = 12
            body = pygame.Rect(r.x, r.y + 8, r.w, r.h - 8 - stilt)
            for x in range(r.x + 4, r.right - 3, 8):
                surf.fill(INK, (x - 1, body.bottom - 1, 4, stilt + 1))
                surf.fill((200, 206, 220), (x, body.bottom, 2, stilt))
            surf.fill(INK, body)
            surf.fill((255, 255, 255) if hit else (44, 44, 52), body.inflate(-2, -2))
            surf.fill((64, 66, 78), (body.x + 1, body.y + 1, body.w - 2, 3))
            pygame.draw.circle(surf, (80, 84, 96), (body.x + 7, body.y + 8), 2)
            door = pygame.Rect(body.centerx - 5, body.bottom - 14, 10, 13)
            surf.fill((20, 18, 26), door)
            surf.fill((255, 214, 60), (door.right - 3, door.y + 6, 1, 1))
            roof = [(r.x - 6, body.y + 2), (r.centerx, r.y - 6), (r.right + 6, body.y + 2)]
            pygame.draw.polygon(surf, INK, roof)
            pygame.draw.polygon(surf, (150, 156, 170), [(roof[0][0] + 2, roof[0][1] - 1), roof[1],
                                                       (roof[2][0] - 2, roof[2][1] - 1)])
            for k in range(0, r.w + 12, 3):
                xx = r.x - 6 + k
                surf.fill((110, 114, 128), (xx, body.y - 2 - int(abs(xx - r.centerx) < 4), 1, 3))
        else:
            super().draw_block(surf, b, cam_x, cam_y)

