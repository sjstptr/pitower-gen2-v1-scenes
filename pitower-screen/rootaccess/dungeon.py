"""Procedural dungeon floors: rooms, caves and corridors, the lights baked into them, line of sight,
and the flow field the horde follows to the player."""
import math
import random
from collections import deque

import numpy as np

from .const import FLOOR, GH, GW, ROCK, WALL

AMBIENT = (0.06, 0.065, 0.11)
LIGHT_KINDS = {                # colour, radius in tiles
    "vent": ((1.15, 0.58, 0.2), 7.5),
    "crystal": ((0.26, 0.8, 1.15), 7.0),
    "core": ((0.95, 0.3, 1.15), 7.0),
}
HALL, CAVE = "hall", "cave"
# floor materials
PLATES, STONE, GRATE, CORRIDOR = 0, 1, 2, 3

# octant transforms for shadowcasting
_OCT = ((1, 0, 0, 1), (0, 1, 1, 0), (0, -1, 1, 0), (-1, 0, 0, 1),
        (-1, 0, 0, -1), (0, -1, -1, 0), (0, 1, -1, 0), (1, 0, 0, -1))


def fov(blocked, ox, oy, radius):
    """Tiles visible from (ox, oy) within radius, as a set of (x, y). Walls that stop the view count
    as seen. Recursive shadowcasting; blocked is a list of rows of bools."""
    seen = {(ox, oy)}
    r2 = (radius + 0.5) ** 2
    for xx, xy, yx, yy in _OCT:
        _cast(blocked, seen, ox, oy, 1, 1.0, 0.0, radius, r2, xx, xy, yx, yy)
    return seen


def _cast(blocked, seen, cx, cy, row, start, end, radius, r2, xx, xy, yx, yy):
    if start < end:
        return
    new_start = 0.0
    for j in range(row, radius + 1):
        dx, dy = -j - 1, -j
        run = False
        while dx <= 0:
            dx += 1
            x, y = cx + dx * xx + dy * xy, cy + dx * yx + dy * yy
            l_slope, r_slope = (dx - 0.5) / (dy + 0.5), (dx + 0.5) / (dy - 0.5)
            if start < r_slope:
                continue
            if end > l_slope:
                break
            if 0 <= x < GW and 0 <= y < GH:
                if dx * dx + dy * dy < r2:
                    seen.add((x, y))
                b = blocked[y][x]
            else:
                b = True
            if run:
                if b:
                    new_start = r_slope
                    continue
                run = False
                start = new_start
            elif b and j < radius:
                run = True
                _cast(blocked, seen, cx, cy, j + 1, start, l_slope, radius, r2, xx, xy, yx, yy)
                new_start = r_slope
        if run:
            break


class Room:
    def __init__(self, x, y, w, h, kind, mat):
        self.x, self.y, self.w, self.h, self.kind, self.mat = x, y, w, h, kind, mat

    @property
    def center(self):
        return self.x + self.w // 2, self.y + self.h // 2


class Light:
    def __init__(self, x, y, kind, phase):
        self.x, self.y, self.kind, self.phase = x, y, kind, phase
        self.color, self.radius = LIGHT_KINDS[kind]
        self.window = None
        self.arr = None


class Dungeon:
    def __init__(self, seed, arena=False):
        self.seed = seed
        self.rnd = random.Random(seed)
        self.grid = np.full((GH, GW), ROCK, np.uint8)
        self.mat = np.zeros((GH, GW), np.uint8)
        self.trace = np.zeros((GH, GW), np.uint8)       # circuit traces: bits +x, -x, +y, -y
        self.rooms = []
        self.arena = None                                # the boss floor: (centre x, centre y, radius)
        if arena:
            self._arena()
        else:
            self._rooms()
            self._connect()
        self._prune()
        self._walls()
        self.solid = self.grid != FLOOR
        self.blocked = self.solid.tolist()               # what stops sight
        self.lights = []
        self.props = np.zeros((GH, GW), bool)            # things standing on the floor
        self._place_lights(self.rooms[:1] if arena else self.rooms)
        if arena:
            self._arena_lights()
        self._traces()
        self.stairs = None                               # (x, y) tile of the way down
        self.chests, self.shrines = [], []               # [x, y] tiles
        self.start = self.rooms[0].center
        if not arena:
            self._features()
        self.walk = ((self.grid == FLOOR) & ~self.props)
        self.walk_rows = self.walk.tolist()
        self._bake()

    # ------------------------------------------------------------------ layout
    def _rooms(self):
        rnd = self.rnd
        tries = 0
        while len(self.rooms) < 12 and tries < 500:
            tries += 1
            cave = rnd.random() < 0.35
            w, h = rnd.randint(7, 13), rnd.randint(7, 13)
            x, y = rnd.randint(2, GW - w - 3), rnd.randint(2, GH - h - 3)
            if any(x < r.x + r.w + 3 and r.x < x + w + 3 and y < r.y + r.h + 3 and r.y < y + h + 3
                   for r in self.rooms):
                continue
            room = Room(x, y, w, h, CAVE if cave else HALL, STONE if cave else rnd.choice((PLATES, PLATES, GRATE)))
            self.rooms.append(room)
            self._carve(room)

    def _carve(self, r):
        g, rnd = self.grid, self.rnd
        if r.kind == CAVE:
            cx, cy, rx, ry = r.x + r.w / 2, r.y + r.h / 2, r.w / 2, r.h / 2
            for j in range(r.y, r.y + r.h):
                for i in range(r.x, r.x + r.w):
                    d = ((i + 0.5 - cx) / rx) ** 2 + ((j + 0.5 - cy) / ry) ** 2
                    if d < 0.8 + rnd.random() * 0.32:
                        g[j, i] = FLOOR
                        self.mat[j, i] = r.mat
        else:
            g[r.y:r.y + r.h, r.x:r.x + r.w] = FLOOR
            self.mat[r.y:r.y + r.h, r.x:r.x + r.w] = r.mat
            if r.w >= 10 and r.h >= 10 and rnd.random() < 0.7:
                for j in (r.y + 2, r.y + r.h - 3):
                    for i in (r.x + 2, r.x + r.w - 3):
                        g[j, i] = ROCK

    def _connect(self):
        rs, rnd = self.rooms, self.rnd

        def d(a, b):
            return math.dist(a.center, b.center)
        done, rest, edges = [rs[0]], rs[1:], []
        while rest:
            a, b = min(((a, b) for a in done for b in rest), key=lambda e: d(*e))
            edges.append((a, b))
            done.append(b)
            rest.remove(b)
        for _ in range(3):                           # a few loops, so it isn't all dead ends
            a, b = rnd.sample(rs, 2)
            if d(a, b) < 30:
                edges.append((a, b))
        for a, b in edges:
            (x1, y1), (x2, y2) = a.center, b.center
            if rnd.random() < 0.5:
                self._dig_line(x1, x2, y1, True)
                self._dig_line(y1, y2, x2, False)
            else:
                self._dig_line(y1, y2, x1, False)
                self._dig_line(x1, x2, y2, True)

    def _dig_line(self, a, b, c, horizontal):
        for v in range(min(a, b), max(a, b) + 2):    # two tiles wide, corners included
            for w in (c, c + 1):
                x, y = (v, w) if horizontal else (w, v)
                if 1 <= x < GW - 1 and 1 <= y < GH - 1 and self.grid[y, x] != FLOOR:
                    self.grid[y, x] = FLOOR
                    self.mat[y, x] = CORRIDOR

    def _prune(self):
        """Ragged cave edges can leave scraps of floor nobody can reach: fill them in."""
        g = self.grid
        sx, sy = self.rooms[0].center
        seen = np.zeros((GH, GW), bool)
        q = deque([(sx, sy)])
        seen[sy, sx] = True
        while q:
            x, y = q.popleft()
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if not seen[ny, nx] and g[ny, nx] == FLOOR:
                    seen[ny, nx] = True
                    q.append((nx, ny))
        g[(g == FLOOR) & ~seen] = ROCK

    def _walls(self):
        f = self.grid == FLOOR
        near = np.zeros_like(f)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                near |= np.roll(np.roll(f, dy, 0), dx, 1)
        self.grid[~f & near] = WALL

    def _arena(self):
        """The boss's floor: a small room to arrive in, a corridor, and a big round hall."""
        cx, cy, R = 38, 24, 10.5
        start = Room(19, 41, 8, 8, HALL, GRATE)
        hall = Room(int(cx - R), int(cy - R), int(2 * R) + 1, int(2 * R) + 1, HALL, PLATES)
        self.rooms = [start, hall]
        g = self.grid
        g[start.y:start.y + start.h, start.x:start.x + start.w] = FLOOR
        self.mat[start.y:start.y + start.h, start.x:start.x + start.w] = GRATE
        for j in range(GH):
            for i in range(GW):
                if math.hypot(i + 0.5 - cx, j + 0.5 - cy) < R:
                    g[j, i] = FLOOR
                    self.mat[j, i] = PLATES
        sx, sy = start.center
        self._dig_line(sx, int(cx), sy, True)
        self._dig_line(sy, int(cy), int(cx), False)
        self.arena = (cx, cy, R)

    def _arena_lights(self):
        cx, cy, R = self.arena
        for k in range(6):
            a = k / 6 * 6.283 + 0.52
            i, j = int(cx + math.cos(a) * (R - 1.6)), int(cy + math.sin(a) * (R - 1.6))
            if self.grid[j, i] == FLOOR:
                self.lights.append(Light(i, j, "core", self.rnd.random() * 6.28))
                self.props[j, i] = True

    def _features(self):
        """The way down in the room furthest from the start, and caches and PATCH shrines in others."""
        g = self.grid
        sx, sy = self.start
        dist = np.full((GH, GW), -1, np.int32)
        dist[sy, sx] = 0
        q = deque([(sx, sy)])
        while q:
            x, y = q.popleft()
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if dist[ny, nx] < 0 and g[ny, nx] == FLOOR:
                    dist[ny, nx] = dist[y, x] + 1
                    q.append((nx, ny))
        self.dist = dist                                 # steps from the start, for placing the horde
        far = max(self.rooms[1:], key=lambda r: dist[r.center[1], r.center[0]])
        self.stairs = self._spot(far, need_clear=False) or far.center
        others = [r for r in self.rooms[1:] if r is not far]
        self.rnd.shuffle(others)
        for r in others[:2]:
            p = self._spot(r)
            if p:
                self.chests.append(list(p))
                self.props[p[1], p[0]] = True
        for r in others[2:2 + self.rnd.choice((1, 1, 2))]:
            p = self._spot(r)
            if p:
                self.shrines.append(list(p))
                self.props[p[1], p[0]] = True

    def _spot(self, room, need_clear=True):
        """A floor tile in a room with open floor all round it (nearest the middle first)."""
        g = self.grid
        cx, cy = room.center
        cands = []
        for j in range(room.y + 1, room.y + room.h - 1):
            for i in range(room.x + 1, room.x + room.w - 1):
                if g[j, i] != FLOOR or self.props[j, i] or (self.stairs and (i, j) == tuple(self.stairs)):
                    continue
                if need_clear and not all(g[j + dy, i + dx] == FLOOR and not self.props[j + dy, i + dx]
                                          for dy in (-1, 0, 1) for dx in (-1, 0, 1)):
                    continue
                cands.append((abs(i - cx) + abs(j - cy) + self.rnd.random() * 3, i, j))
        if not cands:
            return None
        _, i, j = min(cands)
        return i, j

    def floor_tiles(self, room):
        """Walkable tiles of a room, for placing the horde."""
        out = []
        for j in range(room.y, room.y + room.h):
            for i in range(room.x, room.x + room.w):
                if self.walk[j, i]:
                    out.append((i, j))
        return out

    def _place_lights(self, rooms):
        rnd, g = self.rnd, self.grid
        for n, r in enumerate(rooms):
            kind = "vent" if n == 0 else rnd.choice(("vent", "vent", "crystal", "core"))
            cands = []
            for j in range(r.y, r.y + r.h):
                for i in range(r.x, r.x + r.w):
                    if g[j, i] == FLOOR and (g[j, i - 1] == WALL or g[j - 1, i] == WALL) \
                            and g[j, i + 1] == FLOOR and g[j + 1, i] == FLOOR:
                        cands.append((i, j))
            rnd.shuffle(cands)
            want = 3 if r.w * r.h > 100 else 2
            placed = []
            for i, j in cands:
                if all(abs(i - a) + abs(j - b) > 5 for a, b in placed):
                    placed.append((i, j))
                    if len(placed) == want:
                        break
            for i, j in placed:
                self.lights.append(Light(i, j, kind, rnd.random() * 6.28))
                self.props[j, i] = True

    def _traces(self):
        """Circuit traces etched into some hall floors; they glow faintly."""
        rnd, g = self.rnd, self.grid
        bits = {(1, 0): 1, (-1, 0): 2, (0, 1): 4, (0, -1): 8}
        for r in self.rooms:
            if r.kind != HALL or rnd.random() < 0.35:
                continue
            for _ in range(rnd.randint(2, 4)):
                x, y = rnd.randrange(r.x, r.x + r.w), rnd.randrange(r.y, r.y + r.h)
                tx, ty = rnd.randrange(r.x, r.x + r.w), rnd.randrange(r.y, r.y + r.h)
                path = []
                for axis in (0, 1) if rnd.random() < 0.5 else (1, 0):
                    while (x, y)[axis] != (tx, ty)[axis]:
                        step = 1 if (tx, ty)[axis] > (x, y)[axis] else -1
                        nx, ny = (x + step, y) if axis == 0 else (x, y + step)
                        path.append(((x, y), (nx, ny)))
                        x, y = nx, ny
                for (ax, ay), (bx, by) in path:
                    if g[ay, ax] == FLOOR and g[by, bx] == FLOOR:
                        self.trace[ay, ax] |= bits[(bx - ax, by - ay)]
                        self.trace[by, bx] |= bits[(ax - bx, ay - by)]

    # ------------------------------------------------------------------ light
    def _bake(self):
        amb = np.empty((GH, GW, 3), np.float32)
        amb[:] = AMBIENT
        t = (self.trace > 0).astype(np.float32)
        glow = t.copy()
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            glow += 0.45 * np.roll(np.roll(t, dy, 0), dx, 1)
        amb += glow[..., None] * np.array([0.02, 0.11, 0.15], np.float32)
        self.ambient = amb
        for L in self.lights:
            R = int(math.ceil(L.radius))
            vis = fov(self.blocked, L.x, L.y, R)
            x0, y0, x1, y1 = max(0, L.x - R), max(0, L.y - R), min(GW, L.x + R + 1), min(GH, L.y + R + 1)
            arr = np.zeros((y1 - y0, x1 - x0, 3), np.float32)
            col = np.array(L.color, np.float32)
            for x, y in vis:
                if x0 <= x < x1 and y0 <= y < y1:
                    v = max(0.0, 1.0 - math.hypot(x - L.x, y - L.y) / L.radius) ** 1.2
                    arr[y - y0, x - x0] = col * v
            L.window, L.arr = (y0, y1, x0, x1), arr

    # ------------------------------------------------------------------ the horde's map
    def flow(self, px, py, limit=26):
        """Path distances from tile (px, py) out to `limit` steps (8-way, no cutting corners), and for
        every tile the centre of the next tile on the way to the player."""
        walk = self.walk_rows
        dist = [[-1] * GW for _ in range(GH)]
        dist[py][px] = 0
        q = deque([(px, py)])
        while q:
            x, y = q.popleft()
            d = dist[y][x] + 1
            if d > limit:
                continue
            row, up, down = walk[y], walk[y - 1], walk[y + 1]
            for nx, ny, ok in ((x + 1, y, row[x + 1]), (x - 1, y, row[x - 1]), (x, y + 1, down[x]),
                               (x, y - 1, up[x]),
                               (x + 1, y + 1, down[x + 1] and row[x + 1] and down[x]),
                               (x - 1, y + 1, down[x - 1] and row[x - 1] and down[x]),
                               (x + 1, y - 1, up[x + 1] and row[x + 1] and up[x]),
                               (x - 1, y - 1, up[x - 1] and row[x - 1] and up[x])):
                if ok and dist[ny][nx] < 0:
                    dist[ny][nx] = d
                    q.append((nx, ny))
        D = np.array(dist, np.int16)
        D[D < 0] = 9999
        best = D.copy()
        tx = np.zeros((GH, GW), np.float32)
        ty = np.zeros((GH, GW), np.float32)
        ii, jj = np.meshgrid(np.arange(GW), np.arange(GH))
        tx[:] = ii + 0.5
        ty[:] = jj + 0.5
        w = self.walk
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1)):
            nd = np.roll(np.roll(D, -dy, 0), -dx, 1)
            if dx and dy:   # a diagonal step needs both sides open
                ok = np.roll(w, -dx, 1) & np.roll(w, -dy, 0)
                nd = np.where(ok, nd, 9999)
            better = nd < best
            best = np.where(better, nd, best)
            tx = np.where(better, ii + 0.5 + dx, tx)
            ty = np.where(better, jj + 0.5 + dy, ty)
        return D, tx.astype(np.float32), ty.astype(np.float32)
