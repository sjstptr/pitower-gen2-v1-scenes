"""The CPU player: decides where each fragment goes, then presses the buttons to put it there.

It plays the attract-mode demo, the CPU side of VERSUS, and the headless balance tests. Each
placement it could make is tried on a copy of the map kept as one int per row, and scored on how
tall and bumpy the stack gets, how many gaps it buries, the rows it fills, and how many clusters
of the same file it sits against (which is how CONTIGUOUS rows get built).
"""
import random

from .const import EMPTY
from .pieces import ROT, UNIQUE
from .well import Act

# each turned shape as rows of bits, (dy, mask) with the box's left edge at bit 0, plus its x extent
MASKS = {}
for _name, _rots in ROT.items():
    _m = []
    for _cells in _rots:
        _rows = {}
        for _x, _y in _cells:
            _rows[_y] = _rows.get(_y, 0) | (1 << _x)
        _xs = [_x for _x, _ in _cells]
        _m.append((sorted(_rows.items()), min(_xs), max(_xs)))
    MASKS[_name] = _m

# think: ticks before the first button; step: ticks per tap; noise: how far off its picks can be
SKILLS = [
    {"think": 30, "step": 8, "hard": False, "noise": 0.9, "hold": False, "oc": False},
    {"think": 14, "step": 4, "hard": True, "noise": 0.45, "hold": True, "oc": True},
    {"think": 5, "step": 2, "hard": True, "noise": 0.0, "hold": True, "oc": True},
]
DEMO = {"think": 10, "step": 3, "hard": True, "noise": 0.15, "hold": True, "oc": True}


def popcount(v):
    return bin(v).count("1")


def row_masks(board):
    out = []
    for r in board.g:
        m = 0
        for x, c in enumerate(r):
            if c != EMPTY:
                m |= 1 << x
        out.append(m)
    return out


def features(rows, cols, h):
    """-> (rows filled, buried gaps, total height, bumpiness, tallest column) after the full rows go."""
    full = (1 << cols) - 1
    kept = [r for r in rows if r != full]
    cleared = len(rows) - len(kept)
    if cleared:
        rows = [0] * cleared + kept
    seen = holes = 0
    heights = [0] * cols
    for y, r in enumerate(rows):
        if seen:
            holes += popcount(seen & ~r)
        new = r & ~seen
        if new:
            for x in range(cols):
                if (new >> x) & 1:
                    heights[x] = h - y
            seen |= r
    bump = sum(abs(heights[i] - heights[i + 1]) for i in range(cols - 1))
    return cleared, holes, sum(heights), bump, max(heights)


class Bot:
    def __init__(self, skill=1, seed=None):
        self.skill = SKILLS[skill] if isinstance(skill, int) else skill
        self.rng = random.Random(seed)
        self.serial = -1
        self.plan = None
        self.swapping = False
        self.wait = 0
        self.t = 0
        self.stuck = 0

    def score(self, well, piece, rot, x, y, base, rows_x):
        cols, h = well.cols, well.board.h
        new = base[:]
        for dy, m in rows_x:
            if y + dy >= 0:
                new[y + dy] |= m
        cleared, holes, agg, bump, tall = features(new, cols, h)
        s = -0.51 * agg + 0.76 * cleared - 0.36 * holes * 2.2 - 0.18 * bump
        limit = well.rows - 7
        if tall > limit:
            s -= 2.5 * (tall - limit)
        g = well.board.g
        same = 0.0
        for cx, cy in ROT[piece.name][rot]:
            px, py = x + cx, y + cy
            for nx, ny, k in ((px + 1, py, 0.45), (px - 1, py, 0.45), (px, py + 1, 0.15), (px, py - 1, 0.15)):
                if 0 <= nx < cols and 0 <= ny < h and g[ny][nx] == piece.file:
                    same += k
        s += same
        if self.skill["noise"]:
            s += self.rng.gauss(0, self.skill["noise"])
        return s

    def think(self, well):
        p = well.piece
        base = row_masks(well.board)
        cols, h = well.cols, well.board.h
        opts = [(False, p)]
        if self.skill["hold"] and not well.hold_used:
            alt = well.hold if well.hold is not None else well.queue[0]
            if alt.name != p.name or alt.file != p.file:
                opts.append((True, alt))
        best, best_s = (False, p.rot, p.x), -1e9
        for use_hold, piece in opts:
            for rot in UNIQUE[piece.name]:
                rows_m, x0, x1 = MASKS[piece.name][rot]
                for x in range(-x0, cols - x1):
                    rows_x = [(dy, m << x if x >= 0 else m >> -x) for dy, m in rows_m]
                    y = p.y

                    def hit(yy):
                        for dy, m in rows_x:
                            r = yy + dy
                            if r >= h or (r >= 0 and base[r] & m):
                                return True
                        return False
                    if hit(y):
                        continue
                    while not hit(y + 1):
                        y += 1
                    s = self.score(well, piece, rot, x, y, base, rows_x)
                    if s > best_s:
                        best, best_s = (use_hold, rot, x), s
        return best

    def act(self, well):
        a = Act()
        if well.state != "fall" or well.piece is None:
            return a
        self.t += 1
        sk = self.skill
        p = well.piece
        if sk["oc"] and well.oc_meter >= 100:
            a.oc = True
        if well.chk > 0 and well.board.height() > well.rows - 5:
            a.chk = True
            return a
        if well.serial != self.serial:
            self.serial = well.serial
            if self.swapping and self.plan:
                self.plan = (False,) + self.plan[1:]
            else:
                self.plan = self.think(well)
                self.wait = sk["think"]
            self.swapping = False
            self.stuck = 0
        if self.wait > 0:
            self.wait -= 1
            return a
        use_hold, rot, x = self.plan
        if use_hold:
            a.swap = True
            self.swapping = True
            return a
        if p.rot == rot and p.x == x or self.stuck > 14:
            if sk["hard"]:
                a.hard = True
            else:
                a.down = True
            return a
        if self.t % sk["step"]:
            return a
        self.stuck += 1
        if p.rot != rot:
            if (rot - p.rot) % 4 == 3:
                a.rccw = True
            else:
                a.rcw = True
        elif p.x < x:
            a.right = True
        else:
            a.left = True
        return a
