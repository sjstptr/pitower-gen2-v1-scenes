"""One player's drive: the falling fragment, the cluster map under it, and the score.

A turn goes spawn -> fall -> (clear -> settle)* -> spawn. A full row reads (red), writes (green) and
goes; then loose chunks drop (the defrag cascade), and if that fills more rows they clear too, each
pass worth more than the last. Garbage from a versus opponent, and a boss's attacks, land between
turns. The game reads .events each tick for sound, effects and the case LEDs.
"""
import random

from .board import Board
from .const import (ALLCLEAR_SCORE, ARE, ARR, BAD, CLEAR_T, COLS, CONTIG_SCORE, DAS, EMPTY, HIDDEN, JUNK, LOCK,
                    LOCK_RESETS, OC_TICKS, ROW_SCORE, ROWS, ROWS_PER_LEVEL, SEND, SETTLE_EVERY, SOFT, gravity)
from .pieces import KICKS, NASTY, Picker


class Act:
    """One tick of a player's input: the held directions, and buttons pressed this tick."""
    __slots__ = ("left", "right", "down", "hard", "rcw", "rccw", "swap", "oc", "chk")

    def __init__(self):
        self.left = self.right = self.down = False
        self.hard = self.rcw = self.rccw = self.swap = self.oc = self.chk = False


NO_ACT = Act()

DEFAULT_RULES = {
    "level": 1, "level_up": True, "files": 5, "next": 3, "chk": 1, "chk_max": 3, "chk_every": 30,
    "lock": LOCK, "oc_rate": 1.0, "slow": 0, "small": 1.0, "versus": False, "goal_rows": 0, "dig": False,
}


class Well:
    def __init__(self, cols=COLS, rows=ROWS, seed=None, rules=None):
        self.rules = dict(DEFAULT_RULES)
        self.rules.update(rules or {})
        r = self.rules
        self.board = Board(cols, rows)
        self.cols, self.rows = cols, rows
        self.seed = random.randrange(1 << 30) if seed is None else seed
        self.picker = Picker(self.seed, r["files"])
        self.picker.small_bonus = r["small"]
        self.rng = random.Random(self.seed ^ 0x5EED)
        self.start_level = self.level = r["level"]
        self.queue = []
        self.hold = None
        self.hold_used = False
        self.piece = None
        self.serial = 0                 # goes up for every fragment that becomes the falling one
        self.state, self.st = "spawn", 0
        self.fall_t = 0
        self.lock_t = self.lock_resets = 0
        self.lowest = -99
        self.das_dir, self.das_t = 0, 0
        self.score = self.lines = self.pieces = 0
        self.chain = 0
        self.best_chain = 0
        self.contigs = 0
        self.clearing = []
        self.moved = []
        self.oc_meter = 0.0
        self.oc_t = 0
        self.spin_t = 0                 # boss SPIN UP: gravity doubled
        self.chk = r["chk"]
        self.chk_rows = 0               # rows towards the next CHKDSK charge
        self.incoming = []              # versus: junk rows on their way, [rows, ...]
        self.sent = 0                   # versus: rows sent this tick (the game passes them on)
        self.hole = self.rng.randrange(cols)
        self.dead = False
        self.won = False
        self.ticks = 0
        self.events = []
        self.refill()

    # ------------------------------------------------------------ helpers
    def ev(self, kind, **data):
        self.events.append((kind, data))

    def refill(self):
        while len(self.queue) < max(1, self.rules["next"]) + 1:
            self.queue.append(self.picker.next(self.level))

    def scramble(self, n=3):
        """Boss attack: the next few fragments are the awkward kind."""
        for i in range(min(n, len(self.queue))):
            self.queue[i] = self.picker.next(self.level, NASTY)

    def gravity(self):
        lv = self.level + (3 if self.oc_t > 0 else 0)
        g = gravity(lv) + self.rules["slow"] * 2
        if self.spin_t > 0:
            g = max(1, g // 2)
        return g

    def fits(self, cells):
        return self.board.fits(cells)

    def ghost_y(self):
        p = self.piece
        y = p.y
        while self.fits(p.cells(y=y + 1)):
            y += 1
        return y

    def danger(self):
        """0 (fine) to 1 (the stack is at the top)."""
        return max(0.0, min(1.0, (self.board.height() - (self.rows - 7)) / 6))

    def frag_left(self):
        return self.board.count(JUNK, BAD)

    # ------------------------------------------------------------ the turn
    def tick(self, act=NO_ACT):
        self.events = []
        self.sent = 0
        if self.dead or self.won:
            return
        self.ticks += 1
        if self.oc_t > 0:
            self.oc_t -= 1
            if self.oc_t == 0:
                self.ev("oc_end")
        if self.spin_t > 0:
            self.spin_t -= 1
        if act.oc and self.oc_meter >= 100 and self.oc_t == 0:
            self.oc_meter = 0
            self.oc_t = OC_TICKS
            self.ev("oc")
        getattr(self, "_" + self.state)(act)

    def _spawn(self, act):
        self.st += 1
        if self.st < ARE:
            return
        self.new_piece(self.queue.pop(0))
        self.hold_used = False
        self.refill()

    def new_piece(self, p):
        p.rot = 0
        p.x = (self.cols - p.box) // 2
        bottom = max(y for _, y in p.cells(0, 0))
        p.y = HIDDEN - bottom
        for _ in range(3):
            if self.fits(p.cells()):
                break
            p.y -= 1
        else:
            self.piece = p
            self.die()
            return
        self.piece = p
        self.serial += 1
        self.pieces += 1
        self.state, self.st = "fall", 0
        self.fall_t = 0
        self.lock_t = self.lock_resets = 0
        self.lowest = p.y
        # pieces come in already falling: a held direction keeps working
        if self.das_t >= DAS:
            self.das_t = DAS - 1

    def _fall(self, act):
        p = self.piece
        if act.chk and self.chk > 0:
            self.chk -= 1
            self.state, self.st = "chkdsk", 0
            self.ev("chkdsk")
            return
        if act.swap and not self.hold_used:
            self.swap()
            return
        if act.rcw:
            self.turn(1)
        if act.rccw:
            self.turn(-1)
        self._shift(act)
        if act.hard:
            y = self.ghost_y()
            n = y - p.y
            p.y = y
            self.score += 2 * n
            self.ev("hard", rows=n, cells=p.cells(), file=p.file)
            self.lock()
            return
        g = self.gravity()
        if act.down:
            g = min(g, SOFT)
        self.fall_t += 1
        grounded = not self.fits(p.cells(y=p.y + 1))
        if not grounded and self.fall_t >= g:
            self.fall_t = 0
            p.y += 1
            if act.down:
                self.score += 1
            if p.y > self.lowest:
                self.lowest = p.y
                self.lock_resets = 0
                self.lock_t = 0
            grounded = not self.fits(p.cells(y=p.y + 1))
            if grounded:
                self.ev("land")
        if grounded:
            self.lock_t += 2 if act.down else 1
            if self.lock_t >= self.rules["lock"]:
                self.lock()

    def _shift(self, act):
        d = (1 if act.right else 0) - (1 if act.left else 0)
        if d == 0:
            self.das_dir, self.das_t = 0, 0
            return
        if d != self.das_dir:
            self.das_dir, self.das_t = d, 0
            self.move(d)
            return
        self.das_t += 1
        if self.das_t >= DAS and (self.das_t - DAS) % ARR == 0:
            self.move(d)

    def _touched(self):
        """A move or turn on the ground buys more time, up to a point."""
        if self.lock_t and self.lock_resets < LOCK_RESETS:
            self.lock_t = 0
            self.lock_resets += 1

    def move(self, d):
        p = self.piece
        if self.fits(p.cells(x=p.x + d)):
            p.x += d
            self._touched()
            self.ev("move")
            return True
        return False

    def turn(self, d):
        p = self.piece
        rot = (p.rot + d) % 4
        for kx, ky in KICKS:
            kx *= d                         # turning the other way tries the mirror image first
            if self.fits(p.cells(x=p.x + kx, y=p.y + ky, rot=rot)):
                p.x += kx
                p.y += ky
                p.rot = rot
                self._touched()
                self.ev("rotate")
                return True
        return False

    def swap(self):
        p = self.piece
        p.rot = 0
        if self.hold is None:
            self.hold = p
            self.new_piece(self.queue.pop(0))
            self.refill()
        else:
            self.hold, nxt = p, self.hold
            self.new_piece(nxt)
        self.hold_used = True
        self.ev("swap")

    def lock(self):
        p = self.piece
        cells = p.cells()
        self.board.place(cells, p.file)
        self.piece = None
        self.ev("lock", cells=cells, file=p.file)
        if all(y < HIDDEN for _, y in cells):
            self.die()
            return
        self.chain = 0
        rows = self.board.full_rows()
        if rows:
            self.start_clear(rows)
        else:
            self.end_turn()

    # ------------------------------------------------------------ clears and the cascade
    def start_clear(self, rows):
        self.chain += 1
        self.best_chain = max(self.best_chain, self.chain)
        self.clearing = rows
        self.state, self.st = "clear", 0
        b = self.board
        n, c = len(rows), self.chain
        runs = [b.run(y) for y in rows]
        need = b.contig_need()
        files = [f if k >= need else -1 for f, k in runs]
        contig = sum(1 for f in files if f >= 0)
        whole = sum(1 for _, k in runs if k == self.cols)
        oc = 2 if self.oc_t > 0 else 1
        pts = (ROW_SCORE[min(n, 5)] * c + CONTIG_SCORE * (contig + 2 * whole)) * self.level * oc
        self.score += pts
        self.lines += n
        self.contigs += contig
        if self.oc_t == 0:
            self.oc_meter = min(100.0, self.oc_meter + (6 * n + (10 if c > 1 else 0) + 12 * contig + 12 * whole)
                                * self.rules["oc_rate"])
        self.chk_rows += n
        while self.chk_rows >= self.rules["chk_every"]:
            self.chk_rows -= self.rules["chk_every"]
            if self.chk < self.rules["chk_max"]:
                self.chk += 1
                self.ev("chk_up")
        if self.rules["versus"]:
            send = SEND[min(n, 5)] + (c - 1) + contig + whole + (1 if oc > 1 else 0)
            while send and self.incoming:
                k = min(send, self.incoming[0])
                send -= k
                self.incoming[0] -= k
                if not self.incoming[0]:
                    self.incoming.pop(0)
            self.sent += send
        bad = sum(1 for y in rows for v in b.g[y] if v == BAD)
        self.ev("clear", n=n, chain=c, contig=contig, whole=whole, pts=pts, rows=list(rows), files=files, bad=bad)
        if self.rules["level_up"]:
            lv = self.start_level + self.lines // ROWS_PER_LEVEL
            if lv > self.level:
                self.level = lv
                self.ev("levelup", level=lv)
        goal = self.rules["goal_rows"]
        if goal and self.lines >= goal:
            self.won = True
            self.ev("goal")

    def _clear(self, act):
        self.st += 1
        if self.st >= CLEAR_T:
            self.board.clear_rows(self.clearing)
            self.clearing = []
            self.state, self.st = "settle", 0
            self.moved = []

    def _settle(self, act):
        self.st += 1
        if self.st < SETTLE_EVERY:
            return
        self.st = 0
        self.moved = self.board.settle_step()
        if self.moved:
            return
        self.ev("settled")
        rows = self.board.full_rows()
        if rows:
            self.start_clear(rows)
            return
        if self.piece is not None:          # after a CHKDSK the fragment that was falling carries on
            p = self.piece
            while not self.fits(p.cells()) and p.y > -4:
                p.y -= 1
            self.state, self.st = "fall", 0
            self.lock_t = 0
            return
        self.end_turn()

    def _chkdsk(self, act):
        self.st += 1
        if self.st == 40:
            self.board.wipe_bottom(3)
            self.ev("chkdsk_wipe")
            self.chain = 0
            self.state, self.st = "settle", 0

    def end_turn(self):
        if self.chain and self.board.empty():
            pts = ALLCLEAR_SCORE * self.level
            self.score += pts
            self.ev("allclear", pts=pts)
            if self.rules["versus"]:
                self.sent += 4
        self.chain = 0
        if self.rules["dig"] and not self.board.count(JUNK, BAD):
            self.won = True
            self.ev("dug")
            return
        if self.incoming:
            n = min(6, sum(self.incoming))
            self.take_garbage(n)
            left = n
            while left and self.incoming:
                k = min(left, self.incoming[0])
                left -= k
                self.incoming[0] -= k
                if not self.incoming[0]:
                    self.incoming.pop(0)
        if self.dead:
            return
        self.state, self.st = "spawn", 0

    # ------------------------------------------------------------ from outside: garbage and attacks
    def take_garbage(self, n):
        if self.rng.random() < 0.3:
            self.hole = self.rng.randrange(self.cols)
        spilled = self.board.add_rows(n, self.hole)
        self.ev("garbage", n=n)
        if self.piece is not None:
            p = self.piece
            while not self.fits(p.cells()) and p.y > -4:
                p.y -= 1
        if spilled:
            self.die()

    def bad_blocks(self, n):
        """Boss attack: bad sectors land on top of the stack."""
        cols = list(range(self.cols))
        self.rng.shuffle(cols)
        placed = []
        busy = set(self.piece.cells()) if self.piece is not None else set()
        for x in cols[:n]:
            y = self.board.surface(x)
            if y >= HIDDEN and (x, y) not in busy:
                self.board.g[y][x] = BAD
                placed.append((x, y))
        self.ev("bad", cells=placed)
        return placed

    def die(self):
        if not self.dead:
            self.dead = True
            self.state = "dead"
            self.ev("dead")

    def _dead(self, act):
        pass

    def visible_rows(self):
        return range(HIDDEN, self.board.h)

    def frag_cells(self):
        g = self.board.g
        return [(x, y) for y in range(self.board.h) for x in range(self.cols) if g[y][x] in (JUNK, BAD)]

    def is_empty_cell(self, x, y):
        return self.board.g[y][x] == EMPTY
