"""The set: a studio floor for each round and kind of room, walls lined with chasing marquee bulbs,
and four doors that slide open to let the horde in, or to let you out."""
import math

import pygame

from overclock import font
from .const import (CX, CY, DOOR, FX0, FX1, FY0, FY1, H, ROUNDS, SIDES, TOP, W, WALL, mix, scale_rgb)

BULB_GAP = 8


def _bulbs():
    """Positions round the middle of the wall, skipping the doorways."""
    pts = []
    m = WALL // 2
    x0, y0, x1, y1 = m, TOP + m, W - 1 - m, H - 1 - m
    def ok(x, y):
        if abs(x - CX) <= DOOR + 2 and (y < FY0 or y > FY1):
            return False
        if abs(y - CY) <= DOOR + 2 and (x < FX0 or x > FX1):
            return False
        return True
    x = x0
    while x <= x1:
        pts.append((x, y0)); x += BULB_GAP
    y = y0 + BULB_GAP
    while y <= y1:
        pts.append((x1, y)); y += BULB_GAP
    x = x1 - BULB_GAP
    while x >= x0:
        pts.append((x, y1)); x -= BULB_GAP
    y = y1 - BULB_GAP
    while y > y0:
        pts.append((x0, y)); y -= BULB_GAP
    return [(i, x, y) for i, (x, y) in enumerate(pts) if ok(x, y)]


BULBS = _bulbs()


def door_rect(side):
    if side == "N":
        return pygame.Rect(CX - DOOR, TOP, DOOR * 2, WALL)
    if side == "S":
        return pygame.Rect(CX - DOOR, FY1, DOOR * 2, WALL)
    if side == "W":
        return pygame.Rect(0, CY - DOOR, WALL, DOOR * 2)
    return pygame.Rect(FX1, CY - DOOR, WALL, DOOR * 2)


class Door:
    __slots__ = ("open", "mode", "t")

    def __init__(self):
        self.open = 0.0        # 0 shut .. 1 wide open
        self.mode = "closed"   # closed / spawn (the horde's coming through) / exit (you can leave) / entry
        self.t = 0

    def tick(self):
        self.t += 1
        want = 0.0 if self.mode == "closed" else 1.0
        self.open += (want - self.open) * 0.25
        if abs(self.open - want) < 0.02:
            self.open = want


class Studio:
    def __init__(self):
        self.cache = {}

    def background(self, rnd, kind):
        key = (rnd % len(ROUNDS), kind)
        bg = self.cache.get(key)
        if bg is None:
            bg = self.cache[key] = self._build(ROUNDS[key[0]], kind)
            if len(self.cache) > 12:
                self.cache.pop(next(iter(self.cache)))
        return bg

    def _build(self, spec, kind):
        s = pygame.Surface((W, H))
        s.fill((0, 0, 0))
        fl, col, col2 = spec["floor"], spec["col"], spec["col2"]
        if kind == "DANGER":
            fl = mix(fl, (60, 8, 14), 0.6)
        elif kind == "VAULT":
            fl = mix(fl, (60, 44, 10), 0.6)
        alt = scale_rgb(fl, 1.3)
        line = mix(fl, col, 0.22)
        fw, fh = FX1 - FX0, FY1 - FY0
        floor = pygame.Surface((fw, fh))
        T = 16
        ox, oy = (fw // 2) % T, (fh // 2) % T
        for ty in range(-1, fh // T + 2):
            for tx in range(-1, fw // T + 2):
                c = fl if (tx + ty) % 2 else alt
                floor.fill(c, (ox + tx * T - T, oy + ty * T - T, T, T))
        for x in range(ox - T, fw, T):
            pygame.draw.line(floor, line, (x, 0), (x, fh))
        for y in range(oy - T, fh, T):
            pygame.draw.line(floor, line, (0, y), (fw, y))
        # studio lights: brighter towards the top, pools of light on the floor
        shade = pygame.Surface((fw, fh))
        for y in range(fh):
            k = int(26 * (1 - y / fh) ** 2)
            shade.fill((k, k, k + 4), (0, y, fw, 1))
        floor.blit(shade, (0, 0), special_flags=pygame.BLEND_ADD)
        pool = pygame.Surface((90, 50))
        for y in range(50):
            for x in range(90):
                d = math.hypot((x - 45) / 45, (y - 25) / 25)
                if d < 1:
                    k = (1 - d) ** 1.6
                    pool.set_at((x, y), scale_rgb(col, 0.13 * k))
        for px, py in ((fw * 0.25, fh * 0.3), (fw * 0.75, fh * 0.3), (fw * 0.5, fh * 0.72)):
            floor.blit(pool, (int(px) - 45, int(py) - 25), special_flags=pygame.BLEND_ADD)
        self._logo(floor, kind, fl, col, col2, fw, fh)
        s.blit(floor, (FX0, FY0))
        # walls
        wall, wall_hi = (22, 22, 36), (44, 44, 66)
        for r in ((0, TOP, W, WALL), (0, FY1, W, WALL), (0, TOP, WALL, H - TOP), (FX1, TOP, WALL, H - TOP)):
            s.fill(wall, r)
        pygame.draw.rect(s, wall_hi, (0, TOP, W, H - TOP), 1)
        pygame.draw.rect(s, scale_rgb(col, 0.8), (FX0 - 1, FY0 - 1, fw + 2, fh + 2), 1)
        pygame.draw.rect(s, scale_rgb(col, 0.3), (FX0 - 2, FY0 - 2, fw + 4, fh + 4), 1)
        for side in SIDES:
            s.fill((0, 0, 0), door_rect(side))
        return s

    @staticmethod
    def _logo(floor, kind, fl, col, col2, fw, fh):
        cx, cy = fw // 2, fh // 2
        faint = mix(fl, col, 0.32)
        faint2 = mix(fl, col2, 0.3)
        if kind in ("FIGHT", "WEAPONS", "DANGER"):
            pygame.draw.circle(floor, faint, (cx, cy), 46, 2)
            pygame.draw.circle(floor, faint2, (cx, cy), 40, 1)
            font.draw(floor, "CACHE", cx, cy - 18, faint, scale=2, align="center", outline=None)
            font.draw(floor, "PRIZES", cx, cy + 2, faint2, scale=2, align="center", outline=None)
        if kind == "PRIZES":
            gold = mix(fl, (255, 200, 60), 0.35)
            font.draw(floor, "$", cx, cy - 28, gold, scale=8, align="center", outline=None)
            pygame.draw.circle(floor, gold, (cx, cy), 52, 2)
        elif kind == "WEAPONS":
            c = mix(fl, (110, 230, 255), 0.4)
            for r in (60, 70):
                pygame.draw.circle(floor, c, (cx, cy), r, 1)
            for a in range(4):
                dx, dy = math.cos(a * math.pi / 2), math.sin(a * math.pi / 2)
                pygame.draw.line(floor, c, (cx + dx * 52, cy + dy * 52), (cx + dx * 78, cy + dy * 78), 2)
        elif kind == "DANGER":
            c = mix(fl, (255, 60, 60), 0.4)
            for i in range(-fh, fw, 14):
                pygame.draw.line(floor, c, (i, 0), (i + 8, 8), 4)
                pygame.draw.line(floor, c, (i, fh - 9), (i + 8, fh - 1), 4)
        elif kind == "VAULT":
            c = mix(fl, (255, 215, 60), 0.45)
            pygame.draw.circle(floor, c, (cx, cy), 58, 3)
            pygame.draw.circle(floor, c, (cx, cy), 44, 1)
            for a in range(8):
                dx, dy = math.cos(a * math.pi / 4), math.sin(a * math.pi / 4)
                pygame.draw.line(floor, c, (cx + dx * 14, cy + dy * 14), (cx + dx * 44, cy + dy * 44), 2)
            pygame.draw.circle(floor, c, (cx, cy), 14, 2)
            font.draw(floor, "VAULT", cx, cy + 62, c, scale=2, align="center", outline=None)
        elif kind == "BOSS":
            for r, k in ((80, 0.25), (64, 0.32), (48, 0.4)):
                pygame.draw.circle(floor, mix(fl, col, k), (cx, cy - 30), r, 1)
            font.draw(floor, "LIVE", cx, cy + 70, mix(fl, (255, 60, 60), 0.4), scale=3, align="center", outline=None)

    # ------------------------------------------------------------ the moving parts
    def draw(self, surf, w, ox=0, oy=0):
        spec = ROUNDS[w.round % len(ROUNDS)]
        t = w.tick_n
        hot = (255, 70, 70) if w.kind in ("DANGER", "BOSS") else (255, 225, 120)
        cold = scale_rgb(hot, 0.22)
        if w.state == "clear" and w.st < 90:
            on = lambda i: (t // 5) % 2 == 0
        elif w.bomb_t > 0:
            on = lambda i: True
        else:
            step = t // 6
            on = lambda i: (i + step) % 3 == 0
        for i, x, y in BULBS:
            c = hot if on(i) else cold
            surf.fill(c, (x - 1 + ox, y - 1 + oy, 2, 2))
        for side, d in w.doors.items():
            self.draw_door(surf, side, d, spec, t, ox, oy)

    @staticmethod
    def draw_door(surf, side, d, spec, t, ox=0, oy=0):
        r = door_rect(side).move(ox, oy)
        horiz = side in ("N", "S")
        surf.fill((0, 0, 0), r)
        shut = 1 - d.open
        if shut > 0.02:
            col = scale_rgb(spec["col"], 0.5)
            dark = (30, 30, 44)
            if horiz:
                half = int(DOOR * shut + 0.5)
                for rr in (pygame.Rect(r.x, r.y, half, r.h), pygame.Rect(r.right - half, r.y, half, r.h)):
                    surf.fill(dark, rr)
                    for k in range(rr.x - 8, rr.right, 6):
                        pygame.draw.line(surf, col, (max(rr.x, k), rr.bottom - 1), (min(rr.right - 1, k + rr.h - 1),
                                                                                    rr.y))
            else:
                half = int(DOOR * shut + 0.5)
                for rr in (pygame.Rect(r.x, r.y, r.w, half), pygame.Rect(r.x, r.bottom - half, r.w, half)):
                    surf.fill(dark, rr)
                    for k in range(rr.y - 8, rr.bottom, 6):
                        pygame.draw.line(surf, col, (rr.x, max(rr.y, k)), (rr.right - 1, min(rr.bottom - 1, k + rr.w - 1)))
        # lamps either side of the doorway: red while the horde comes through, green for a way out
        if d.mode == "spawn":
            lamp = (255, 50, 50) if (t // 6) % 2 else (120, 20, 20)
        elif d.mode == "exit":
            lamp = (60, 255, 110) if (t // 10) % 2 else (30, 140, 60)
        else:
            lamp = (50, 50, 64)
        if horiz:
            for x in (r.x - 3, r.right + 1):
                surf.fill(lamp, (x, r.y + 2, 2, 4))
        else:
            for y in (r.y - 3, r.bottom + 1):
                surf.fill(lamp, (r.x + 2, y, 4, 2))
