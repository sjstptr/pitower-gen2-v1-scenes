"""File fragments: the shapes that fall, how they turn, and which one comes next.

Fragments run from two clusters to five. Small ones are easy to fit, the five-cluster ones less so,
and the awkward five-cluster shapes only turn up once the drive spins faster. Each tier is dealt from
its own shuffled bag, so a shape never stays away for long.
"""
import random

SMALL, MID, FRIENDLY, NASTY = range(4)

# name: (box, cells at rotation 0 as (x, y) inside a box x box square, tier). Rotation 0 lies flat,
# no more than three rows tall, so every fragment fits the rows above the map when it comes in.
SHAPES = {
    "BIT": (2, [(0, 0), (1, 0)], SMALL),
    "I3": (3, [(0, 1), (1, 1), (2, 1)], SMALL),
    "V3": (2, [(0, 0), (0, 1), (1, 1)], SMALL),
    "O": (2, [(0, 0), (1, 0), (0, 1), (1, 1)], MID),
    "T": (3, [(1, 0), (0, 1), (1, 1), (2, 1)], MID),
    "L": (3, [(2, 0), (0, 1), (1, 1), (2, 1)], MID),
    "J": (3, [(0, 0), (0, 1), (1, 1), (2, 1)], MID),
    "S": (3, [(1, 0), (2, 0), (0, 1), (1, 1)], MID),
    "Z": (3, [(0, 0), (1, 0), (1, 1), (2, 1)], MID),
    "P": (3, [(0, 0), (1, 0), (2, 0), (0, 1), (1, 1)], FRIENDLY),
    "U": (3, [(0, 0), (2, 0), (0, 1), (1, 1), (2, 1)], FRIENDLY),
    "L5": (4, [(3, 1), (0, 2), (1, 2), (2, 2), (3, 2)], FRIENDLY),
    "J5": (4, [(0, 1), (0, 2), (1, 2), (2, 2), (3, 2)], FRIENDLY),
    "T5": (3, [(0, 0), (1, 0), (2, 0), (1, 1), (1, 2)], FRIENDLY),
    "V5": (3, [(0, 0), (0, 1), (0, 2), (1, 2), (2, 2)], FRIENDLY),
    "I5": (5, [(0, 2), (1, 2), (2, 2), (3, 2), (4, 2)], FRIENDLY),
    "Y": (4, [(2, 1), (0, 2), (1, 2), (2, 2), (3, 2)], NASTY),
    "N": (4, [(0, 1), (1, 1), (1, 2), (2, 2), (3, 2)], NASTY),
    "W": (3, [(0, 0), (0, 1), (1, 1), (1, 2), (2, 2)], NASTY),
    "X": (3, [(1, 0), (0, 1), (1, 1), (2, 1), (1, 2)], NASTY),
    "F": (3, [(1, 0), (2, 0), (0, 1), (1, 1), (1, 2)], NASTY),
    "Z5": (3, [(0, 0), (1, 0), (1, 1), (1, 2), (2, 2)], NASTY),
}
TIERS = [[n for n, s in SHAPES.items() if s[2] == t] for t in range(4)]


def _turn(cells, box):
    return sorted(((box - 1 - y, x) for x, y in cells), key=lambda c: (c[1], c[0]))


ROT = {}
for _n, (_box, _cells, _t) in SHAPES.items():
    _r = [sorted(_cells, key=lambda c: (c[1], c[0]))]
    for _ in range(3):
        _r.append(_turn(_r[-1], _box))
    ROT[_n] = _r


def _norm(cells):
    mx, my = min(x for x, _ in cells), min(y for _, y in cells)
    return tuple(sorted((x - mx, y - my) for x, y in cells))


# rotations that look different (the bot only tries these)
UNIQUE = {n: [r for r in range(4) if _norm(ROT[n][r]) not in {_norm(ROT[n][q]) for q in range(r)}] for n in ROT}

# where a turn may nudge a fragment if it doesn't fit where it is: (dx, dy), y down
KICKS = [(0, 0), (-1, 0), (1, 0), (0, -1), (-1, -1), (1, -1), (-2, 0), (2, 0)]


def tier_weights(level, small_bonus=1.0):
    """Chance of each tier at a level: more small and mid fragments early, five-cluster shapes later."""
    k = max(0.0, min(1.0, (level - 1) / 14))
    w = [0.30 + (0.12 - 0.30) * k, 0.55 + (0.40 - 0.55) * k, 0.15 + (0.28 - 0.15) * k, 0.20 * k]
    w[SMALL] *= small_bonus
    return w


class Piece:
    """The falling fragment: a shape, how far it's turned, where its box is, and which file it belongs to."""
    __slots__ = ("name", "rot", "x", "y", "file")

    def __init__(self, name, file, x=0, y=0, rot=0):
        self.name, self.file, self.x, self.y, self.rot = name, file, x, y, rot

    def cells(self, x=None, y=None, rot=None):
        x = self.x if x is None else x
        y = self.y if y is None else y
        return [(x + cx, y + cy) for cx, cy in ROT[self.name][self.rot if rot is None else rot]]

    @property
    def box(self):
        return SHAPES[self.name][0]

    @property
    def size(self):
        return len(SHAPES[self.name][1])

    def copy(self):
        return Piece(self.name, self.file, self.x, self.y, self.rot)


class Picker:
    """Deals fragments: a tier by the level's odds, then the next shape from that tier's shuffled bag.
    A file is written a few fragments at a time, so the same colour comes in runs of three to six:
    enough clusters, placed with care, for a CONTIGUOUS row."""

    def __init__(self, seed=None, files=5):
        self.rng = random.Random(seed)
        self.files = files
        self.bags = [[] for _ in TIERS]
        self.small_bonus = 1.0
        self.file = self.rng.randrange(files)
        self.run = self.rng.randint(2, 5)

    def shape(self, level, tier=None):
        if tier is None:
            tier = self.rng.choices(range(4), tier_weights(level, self.small_bonus))[0]
        bag = self.bags[tier]
        if not bag:
            bag.extend(TIERS[tier])
            self.rng.shuffle(bag)
        return bag.pop()

    def next_file(self):
        if self.run <= 0:
            self.file = (self.file + self.rng.randrange(1, self.files)) % self.files
            self.run = self.rng.randint(3, 6)
        self.run -= 1
        return self.file

    def next(self, level, tier=None):
        return Piece(self.shape(level, tier), self.next_file())
