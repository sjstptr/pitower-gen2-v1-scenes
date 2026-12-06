"""The CAMPAIGN: a run of badly fragmented drives, the utilities picked up between them, and the
FRAGMENTER waiting at the end.

Each drive starts with rows of fragmented junk (and bad sectors) at the bottom of its cluster map.
Clear every one of those clusters to defragment it. The last drive is the FRAGMENTER's: no junk to
dig out, but a boss that throws junk, bad sectors and awkward fragments at the map until enough rows
have been cleared to wear it down.
"""
from .const import BAD, JUNK, TICKS

DRIVES = [
    {"key": "A", "name": "FLOPPY", "blurb": "1.44 MB OF PURE CHAOS", "cols": 8, "rows": 16, "junk": 4, "bad": 0,
     "level": 1, "files": 3, "par": 75},
    {"key": "C", "name": "SYSTEM", "blurb": "THE OS WON'T BOOT LIKE THIS", "cols": 12, "rows": 22, "junk": 6,
     "bad": 2, "level": 3, "files": 4, "par": 110},
    {"key": "D", "name": "GAMES", "blurb": "37 INSTALLERS, NONE FINISHED", "cols": 12, "rows": 22, "junk": 8,
     "bad": 4, "level": 5, "files": 4, "par": 140},
    {"key": "E", "name": "BACKUPS", "blurb": "BACKUPS OF BACKUPS OF BACKUPS", "cols": 12, "rows": 22, "junk": 10,
     "bad": 7, "level": 7, "files": 5, "par": 170},
    {"key": "R", "name": "RAID 0", "blurb": "TWO DRIVES, TWICE THE MESS", "cols": 14, "rows": 22, "junk": 9,
     "bad": 6, "level": 9, "files": 5, "par": 180},
    {"key": "X", "name": "THE FRAGMENTER", "blurb": "IT WROTE ALL OF THIS", "cols": 12, "rows": 22, "junk": 3,
     "bad": 0, "level": 8, "files": 5, "par": 240, "boss": True},
]

# name: (what it does, how many times it can be taken)
UTILITIES = {
    "PREFETCH": ("SEE ONE MORE FRAGMENT COMING", 2),
    "BIGGER CACHE": ("ROOM FOR ONE MORE CHKDSK", 2),
    "SPIN DOWN": ("FRAGMENTS FALL A LITTLE SLOWER", 2),
    "TURBO": ("OVERCLOCK CHARGES FASTER", 2),
    "WRITE CACHE": ("MORE TIME BEFORE A FRAGMENT SETS", 2),
    "SMALL FILES": ("MORE TWO AND THREE CLUSTER BITS", 2),
    "RESTORE POINT": ("ONE MORE TRY IF A DRIVE FILLS", 3),
    "CHKDSK": ("A CHKDSK CHARGE RIGHT NOW", 4),
}


def rules_for(drive, utils):
    """The well's rules for a drive, with the utilities picked so far."""
    n = utils.get
    return {"level": drive["level"], "level_up": not drive.get("boss"), "files": drive["files"],
            "next": 2 + n("PREFETCH", 0), "chk": 1 + n("CHKDSK", 0), "chk_max": 2 + n("BIGGER CACHE", 0),
            "slow": n("SPIN DOWN", 0), "oc_rate": 1.0 + 0.4 * n("TURBO", 0), "lock": 30 + 10 * n("WRITE CACHE", 0),
            "small": 1.0 + 0.5 * n("SMALL FILES", 0), "dig": not drive.get("boss")}


def make_mess(well, rows, bad, rng):
    """Fill the bottom of a well with rows of junk, a gap or two in each, and some bad sectors.
    The gaps wander from row to row, so there's always a way to dig down."""
    b = well.board
    cols = b.cols
    hole = rng.randrange(cols)
    cells = []
    for i in range(rows):
        y = b.h - 1 - i
        r = [JUNK] * cols
        hole = max(0, min(cols - 1, hole + rng.choice((-2, -1, 0, 1, 2))))
        r[hole] = -1
        if rng.random() < 0.45:
            r[max(0, min(cols - 1, hole + rng.choice((-3, 3, -4, 4))))] = -1
        b.g[y] = r
        cells += [(x, y) for x in range(cols) if r[x] == JUNK]
    # bad sectors sit in the mess, never right on top of a gap (that would wall it off)
    rng.shuffle(cells)
    placed = 0
    for x, y in cells:
        if placed >= bad:
            break
        if y > 0 and b.g[y - 1][x] == -1 and y - 1 >= b.h - rows:
            continue
        b.g[y][x] = BAD
        placed += 1
    return b.count(JUNK, BAD)


class Boss:
    """THE FRAGMENTER. Rows cleared wear it down; every few seconds it attacks the map."""
    HP = 160
    ATTACKS = ["WRITE STORM", "BAD BLOCKS", "SCRAMBLE", "SPIN UP"]
    WARN = 2 * TICKS

    def __init__(self, rng):
        self.rng = rng
        self.hp = self.HP
        self.t = 0
        self.next_at = 9 * TICKS
        self.warning = None        # the attack about to land
        self.warn_t = 0
        self.last = None
        self.hurt = 0              # flashes when hit
        self.shown_hp = float(self.HP)
        self.events = []
        self.dead = False
        self.order = []

    @property
    def phase(self):
        return 0 if self.hp > 66 else 1 if self.hp > 33 else 2

    def every(self):
        return (12, 9, 7)[self.phase] * TICKS

    def pick(self):
        if not self.order:
            self.order = self.ATTACKS[:]
            self.rng.shuffle(self.order)
            if self.order[0] == self.last:
                self.order.append(self.order.pop(0))
        return self.order.pop(0)

    def damage(self, ev):
        """A clear event from the well -> hit points taken off."""
        d = ev["n"] * 4 * ev["chain"] + ev["contig"] * 4 + ev.get("whole", 0) * 8
        return d

    def hit(self, d):
        if self.dead or d <= 0:
            return
        self.hp = max(0, self.hp - d)
        self.hurt = 30
        self.events.append(("boss_hit", {"d": d}))
        if self.hp == 0:
            self.dead = True
            self.warning = None
            self.events.append(("boss_dead", {}))

    def tick(self, well):
        self.events = []
        if self.hurt:
            self.hurt -= 1
        self.shown_hp += (self.hp - self.shown_hp) * 0.1
        if self.dead or well.dead:
            return
        self.t += 1
        if self.warning is None and self.t >= self.next_at - self.WARN:
            self.warning = self.pick()
            self.warn_t = self.WARN
            self.events.append(("boss_warn", {"attack": self.warning}))
        if self.warning is not None:
            self.warn_t -= 1
            if self.warn_t <= 0 and well.state in ("fall", "spawn"):
                self.attack(well, self.warning)
                self.last, self.warning = self.warning, None
                self.next_at = self.t + self.every()

    def attack(self, well, kind):
        ph = self.phase
        if kind == "WRITE STORM":
            well.take_garbage(2 + (ph >= 2))
        elif kind == "BAD BLOCKS":
            well.bad_blocks(3 + ph)
        elif kind == "SCRAMBLE":
            well.scramble(2 + ph)
        elif kind == "SPIN UP":
            well.spin_t = (6 + 2 * ph) * TICKS
        self.events.append(("boss_attack", {"attack": kind}))
