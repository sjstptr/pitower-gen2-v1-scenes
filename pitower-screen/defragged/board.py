"""The cluster map: which file owns each cluster, full rows, and the defrag cascade.

Rows are numbered from the top, and the first HIDDEN rows sit above the visible map. Cells hold a
file number (0-5), JUNK, BAD or EMPTY. Touching cells of the same file (or of junk) make one chunk.
Full rows go and the rows above close the gap, as usual. Then every chunk with nothing under it
drops as one piece, a row at a time, until it lands on the floor, a bad sector or another chunk.
Bad sectors only move when the rows under them go; they never drop on their own.
"""
from .const import BAD, EMPTY, HIDDEN, JUNK


class Board:
    def __init__(self, cols, rows, hidden=HIDDEN):
        self.cols, self.rows, self.hidden = cols, rows, hidden
        self.h = rows + hidden
        self.g = [[EMPTY] * cols for _ in range(self.h)]

    def copy(self):
        b = Board.__new__(Board)
        b.cols, b.rows, b.hidden, b.h = self.cols, self.rows, self.hidden, self.h
        b.g = [r[:] for r in self.g]
        return b

    # ------------------------------------------------------------ cells
    def free(self, x, y):
        if x < 0 or x >= self.cols or y >= self.h:
            return False
        return y < 0 or self.g[y][x] == EMPTY

    def fits(self, cells):
        for x, y in cells:
            if x < 0 or x >= self.cols or y >= self.h or (y >= 0 and self.g[y][x] != EMPTY):
                return False
        return True

    def place(self, cells, v):
        for x, y in cells:
            if 0 <= y < self.h:
                self.g[y][x] = v

    def empty(self):
        return all(c == EMPTY for r in self.g for c in r)

    def count(self, *vals):
        return sum(1 for r in self.g for c in r if c in vals)

    def top(self):
        """The highest row with anything in it (self.h if the map is empty)."""
        for y, r in enumerate(self.g):
            if any(c != EMPTY for c in r):
                return y
        return self.h

    def height(self):
        """How many visible rows the stack fills."""
        return self.h - self.top()

    def surface(self, x):
        """The row a cell dropped down column x would land in (-1 if the column is full)."""
        y = -1
        while y + 1 < self.h and self.g[y + 1][x] == EMPTY:
            y += 1
        return y

    # ------------------------------------------------------------ rows
    def full_rows(self):
        return [y for y, r in enumerate(self.g) if EMPTY not in r]

    def run(self, y):
        """The longest stretch of one file side by side in row y, as (file, clusters)."""
        r = self.g[y]
        best, bf, cur = 0, EMPTY, 0
        for i, v in enumerate(r):
            cur = cur + 1 if i and v == r[i - 1] else 1
            if 0 <= v < JUNK and cur > best:
                best, bf = cur, v
        return bf, best

    def contig_need(self):
        """A run this long (two thirds of the row) makes a cleared row CONTIGUOUS."""
        return (2 * self.cols + 2) // 3

    def clear_rows(self, ys):
        gone = set(ys)
        self.g = [[EMPTY] * self.cols for _ in gone] + [r for y, r in enumerate(self.g) if y not in gone]

    def add_rows(self, n, hole, v=JUNK):
        """Push n rows of junk up from the bottom, each with a gap in column hole. True if the stack
        spilled out of the top."""
        spilled = any(c != EMPTY for r in self.g[:n] for c in r)
        del self.g[:n]
        for _ in range(n):
            r = [v] * self.cols
            r[hole % self.cols] = EMPTY
            self.g.append(r)
        return spilled

    def wipe_bottom(self, n):
        """CHKDSK: the bottom n rows go, and bad sectors everywhere else become plain junk."""
        self.clear_rows(range(self.h - n, self.h))
        for r in self.g:
            for x, c in enumerate(r):
                if c == BAD:
                    r[x] = JUNK

    # ------------------------------------------------------------ the cascade
    def chunks(self):
        """Touching cells of one file (or of junk), as lists of (x, y). Bad sectors aren't in any."""
        seen = [[False] * self.cols for _ in range(self.h)]
        out = []
        g, W, H = self.g, self.cols, self.h
        for y0 in range(H):
            row = g[y0]
            for x0 in range(W):
                v = row[x0]
                if v == EMPTY or v == BAD or seen[y0][x0]:
                    continue
                seen[y0][x0] = True
                stack, cells = [(x0, y0)], []
                while stack:
                    x, y = stack.pop()
                    cells.append((x, y))
                    for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                        if 0 <= nx < W and 0 <= ny < H and not seen[ny][nx] and g[ny][nx] == v:
                            seen[ny][nx] = True
                            stack.append((nx, ny))
                out.append(cells)
        return out

    def settle_step(self):
        """Every chunk with nothing under it drops one row. Returns the cells that moved (where they are
        now), empty once everything has landed."""
        g, H = self.g, self.h
        moving = []
        for cells in self.chunks():
            own = set(cells)
            if all(y + 1 < H and (g[y + 1][x] == EMPTY or (x, y + 1) in own) for x, y in cells):
                moving.append(cells)
        moved = []
        for cells in moving:
            v = g[cells[0][1]][cells[0][0]]
            for x, y in cells:
                g[y][x] = EMPTY
            for x, y in cells:
                g[y + 1][x] = v
                moved.append((x, y + 1))
        return moved

    def settle(self):
        """Drop everything as far as it goes at once."""
        n = 0
        while self.settle_step():
            n += 1
        return n
