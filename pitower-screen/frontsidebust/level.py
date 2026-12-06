"""A mission's ground: floors to stand on, blocks in the way, decorations, and what happens where.

Floors are line segments. Solid ones are the ground (everything under them is earth, and bullets stop
in it); one-way ones are platforms you can jump up through and drop down from. Blocks are solid
rectangles: you stand on their tops and they stop you walking. Some blocks can be shot to bits
(their hp isn't None); those are drawn every frame, the rest are painted once into terrain chunks.

Events are (x, function) pairs, fired once when the right edge of the camera passes x: that's how
troopers turn up, the camera locks for a fight, and bosses arrive.
"""
import bisect

import pygame

from .const import STEP_UP

BUCKET = 64
CHUNK = 256


class Seg:
    __slots__ = ("x0", "y0", "x1", "y1", "oneway", "kind")

    def __init__(self, x0, y0, x1, y1, oneway=False, kind="ground"):
        if x1 < x0:
            x0, y0, x1, y1 = x1, y1, x0, y0
        self.x0, self.y0, self.x1, self.y1 = x0, y0, x1, y1
        self.oneway, self.kind = oneway, kind

    def y_at(self, x):
        if self.x1 == self.x0:
            return min(self.y0, self.y1)
        return self.y0 + (self.y1 - self.y0) * (x - self.x0) / (self.x1 - self.x0)


class Block:
    __slots__ = ("rect", "hp", "kind", "alive", "flash", "data", "score")

    def __init__(self, x, y, w, h, kind="crate", hp=None, data=None, score=0):
        self.rect = pygame.Rect(int(x), int(y), int(w), int(h))
        self.hp, self.kind, self.alive, self.flash = hp, kind, True, 0
        self.data = data or {}
        self.score = score

    @property
    def breakable(self):
        return self.hp is not None


class Level:
    def __init__(self, theme):
        self.theme = theme
        self.floors = []
        self.blocks = []
        self.props = []          # (x, y, kind, data) drawn behind the action
        self.fore = []           # in front of it
        self.events = []         # (x, fn)
        self.ev_i = 0
        self.end = 1000
        self.top = 0
        self.bottom = 600
        self.start = (40, 400)
        self.water = None        # the sea's surface, if the mission has one
        self.fbuckets = {}
        self.bbuckets = {}

    # ------------------------------------------------------------ building
    def ground(self, pts, kind="ground"):
        """Solid ground along a polyline of (x, y) points."""
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            self.floors.append(Seg(x0, y0, x1, y1, False, kind))

    def platform(self, x0, x1, y, kind="branch", y1=None):
        self.floors.append(Seg(x0, y, x1, y if y1 is None else y1, True, kind))

    def block(self, x, y, w, h, kind="crate", hp=None, data=None, score=0):
        b = Block(x, y, w, h, kind, hp, data, score)
        self.blocks.append(b)
        return b

    def prop(self, x, y, kind, front=False, **data):
        (self.fore if front else self.props).append((x, y, kind, data))

    def at(self, x, fn):
        self.events.append((x, fn))

    def finish(self):
        self.events.sort(key=lambda e: e[0])
        self.props.sort(key=lambda p: p[0])
        self.fore.sort(key=lambda p: p[0])
        self.fbuckets = {}
        for f in self.floors:
            for b in range(int(f.x0) // BUCKET, int(f.x1) // BUCKET + 1):
                self.fbuckets.setdefault(b, []).append(f)
        self.rebucket()
        ys = [min(f.y0, f.y1) for f in self.floors] + [b.rect.top for b in self.blocks]
        self.top = min(self.top, min(ys) - 260)

    def rebucket(self):
        self.bbuckets = {}
        for b in self.blocks:
            if b.alive:
                for k in range(b.rect.left // BUCKET, b.rect.right // BUCKET + 1):
                    self.bbuckets.setdefault(k, []).append(b)

    def due(self, x):
        """Events whose x the camera has now passed."""
        out = []
        while self.ev_i < len(self.events) and self.events[self.ev_i][0] <= x:
            out.append(self.events[self.ev_i][1])
            self.ev_i += 1
        return out

    # ------------------------------------------------------------ queries
    def floors_at(self, x):
        return self.fbuckets.get(int(x) // BUCKET, ())

    def blocks_near(self, x0, x1=None):
        x1 = x0 if x1 is None else x1
        if int(x0) // BUCKET == int(x1) // BUCKET:
            return self.bbuckets.get(int(x0) // BUCKET, ())
        out = []
        for k in range(int(x0) // BUCKET, int(x1) // BUCKET + 1):
            for b in self.bbuckets.get(k, ()):
                if b not in out:
                    out.append(b)
        return out

    def ground_y(self, x):
        """The top of the solid ground at x (None over a pit)."""
        best = None
        for f in self.floors_at(x):
            if not f.oneway and f.x0 <= x <= f.x1:
                y = f.y_at(x)
                if best is None or y < best:
                    best = y
        return best

    def land(self, x, y0, y1, drop=False, skip=None):
        """Falling from y0 to y1 at x: the floor (or block top) crossed on the way, if any."""
        best = None
        for f in self.floors_at(x):
            if f.x0 <= x <= f.x1 and not (f.oneway and (drop or f is skip)):
                y = f.y_at(x)
                if y0 - 0.5 <= y <= y1 + 0.01 and (best is None or y < best):
                    best = y
        # A block's top also catches feet up to a step below it: in the air the wall check lets the bottom
        # STEP_UP pixels slide over a ledge, and without this a jump that peaks just short of the top would
        # sink into the block and stick there.
        for b in self.blocks_near(x):
            r = b.rect
            if b.alive and r.left <= x < r.right and y0 - STEP_UP - 1.5 <= r.top <= y1 + 0.01 and (
                    best is None or r.top < best):
                best = r.top
        return best

    def support(self, x, y, up=STEP_UP, down=6, drop=False):
        """What's under feet at (x, y) when walking: (surface y, floor) within reach, or (None, None)."""
        best, bf, bd = None, None, 1e9
        for f in self.floors_at(x):
            if f.x0 <= x <= f.x1 and not (f.oneway and drop):
                s = f.y_at(x)
                if y - up <= s <= y + down:
                    d = abs(s - y) - (0.5 if not f.oneway else 0)
                    if d < bd:
                        best, bf, bd = s, f, d
        for b in self.blocks_near(x):
            r = b.rect
            if b.alive and r.left <= x < r.right and y - up <= r.top <= y + down:
                d = abs(r.top - y)
                if d < bd:
                    best, bf, bd = r.top, b, d
        return best, bf

    def wall(self, rect):
        """The first live block overlapping rect."""
        for b in self.blocks_near(rect.left, rect.right):
            if b.alive and b.rect.colliderect(rect):
                return b
        return None

    def solid(self, x, y):
        """Is (x, y) inside the ground or a block? (Bullets stop there.) Returns the block, True or None."""
        g = self.ground_y(x)
        if g is not None and y > g + 1:
            return True
        for b in self.blocks_near(x):
            if b.alive and b.rect.collidepoint(x, y):
                return b
        return None


class Terrain:
    """The level painted into CHUNK-wide surfaces, one at a time just ahead of the camera."""

    def __init__(self, level):
        self.level = level
        self.chunks = {}
        self.h = int(level.bottom - level.top) + 2
        xs = sorted(set(int(f.x0) // CHUNK for f in level.floors) | set(int(f.x1) // CHUNK for f in level.floors)
                    | set(b.rect.right // CHUNK for b in level.blocks))
        self.max_i = max(xs) if xs else 0

    def chunk(self, i):
        c = self.chunks.get(i)
        if c is None:
            c = self.chunks[i] = self.paint(i)
        return c

    def warm(self, cam_x, budget=1):
        """Paint the next chunk or two ahead before the camera gets there."""
        n = 0
        for i in range(int(cam_x) // CHUNK, int(cam_x) // CHUNK + 3):
            if i not in self.chunks and 0 <= i <= self.max_i:
                self.chunk(i)
                n += 1
                if n >= budget:
                    return
        # forget chunks far behind (the camera never goes back)
        for i in list(self.chunks):
            if i < int(cam_x) // CHUNK - 1:
                del self.chunks[i]

    def paint(self, i):
        L, th = self.level, self.level.theme
        x0 = i * CHUNK
        top = L.top
        surf = pygame.Surface((CHUNK, self.h), pygame.SRCALPHA)
        surf.fill((0, 0, 0, 0))
        solid = [f for f in L.floors if not f.oneway and f.x1 >= x0 - 2 and f.x0 <= x0 + CHUNK + 2]
        if solid:
            mask = pygame.Surface((CHUNK, self.h), pygame.SRCALPHA)
            mask.fill((0, 0, 0, 0))
            for f in solid:
                pts = [(f.x0 - x0, f.y0 - top), (f.x1 - x0, f.y1 - top), (f.x1 - x0, self.h), (f.x0 - x0, self.h)]
                pygame.draw.polygon(mask, (255, 255, 255, 255), pts)
            tex = th.ground_fill(CHUNK, self.h, x0, top)
            tex.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
            surf.blit(tex, (0, 0))
            for f in solid:
                th.ground_edge(surf, f, x0, top)
        for b in L.blocks:
            if not b.breakable and b.rect.right >= x0 and b.rect.left <= x0 + CHUNK:
                th.paint_block(surf, b, x0, top)
        for f in L.floors:
            if f.oneway and f.x1 >= x0 - 2 and f.x0 <= x0 + CHUNK + 2:
                th.paint_platform(surf, f, x0, top)
        return surf

    def draw(self, surf, cam_x, cam_y, vw):
        top = self.level.top
        for i in range(int(cam_x) // CHUNK, int(cam_x + vw) // CHUNK + 1):
            if 0 <= i <= self.max_i:
                surf.blit(self.chunk(i), (i * CHUNK - int(cam_x), int(top - cam_y)))


def sorted_in(items, x0, x1):
    """Props (sorted by x) with x in [x0, x1]."""
    keys = [p[0] for p in items]
    i = bisect.bisect_left(keys, x0)
    j = bisect.bisect_right(keys, x1)
    return items[i:j]
