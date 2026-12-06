"""DEFRAGGED's look: an old disk defragmenter's cluster map, redone in OVERCLOCK neon.

Clusters are bevelled squares with a dark gap between them, so the map reads as a grid. Junk is grey
and hatched, bad sectors red with a cross. The board sits in a window with a title bar, like the
utility it's named after. Menus run a live defrag behind them: a scrambled map being sorted, cluster
by cluster, reading in red and writing in green.
"""
import math
import random

import pygame

from overclock import font
from .const import (BAD, BAD_COL, CELL_COL, EMPTY, FAINT, FILE_COL, GREY, H, HIDDEN, JUNK, JUNK_COL,
                    READ_COL, W, WHITE, WRITE_COL, mix, scale_rgb)
from .pieces import ROT

BG = (8, 10, 24)
SLOT = (20, 25, 48)               # an empty cluster
SLOT_HI = (28, 34, 62)
FRAME_HI, FRAME_LO = (150, 140, 210), (40, 34, 80)
TITLE_A, TITLE_B = (70, 20, 120), (20, 110, 170)


def cell_surface(col, cs, kind=None):
    """One cluster, cs pixels a side including the dark gap on its right and bottom."""
    s = pygame.Surface((cs, cs))
    s.fill(BG)
    n = cs - 1
    if n <= 0:
        return s
    if cs < 6:
        s.fill(col, (0, 0, n, n))
        if n > 2:
            s.set_at((0, 0), mix(col, WHITE, 0.5))
        return s
    hi, lo = mix(col, WHITE, 0.45), scale_rgb(col, 0.5)
    s.fill(col, (0, 0, n, n))
    s.fill(hi, (0, 0, n, 1))
    s.fill(hi, (0, 0, 1, n))
    s.fill(lo, (0, n - 1, n, 1))
    s.fill(lo, (n - 1, 0, 1, n))
    s.set_at((1, 1), mix(col, WHITE, 0.8))
    if kind == "junk":                    # hatched: fragments of nothing in particular
        for i in range(2, n - 1, 3):
            pygame.draw.line(s, scale_rgb(col, 0.72), (i, n - 2), (n - 2, i))
    elif kind == "bad":
        k = max(2, n // 4)
        c = (255, 220, 220)
        pygame.draw.line(s, c, (k, k), (n - 1 - k, n - 1 - k))
        pygame.draw.line(s, c, (n - 1 - k, k), (k, n - 1 - k))
    return s


def slot_surface(cs):
    s = pygame.Surface((cs, cs))
    s.fill(BG)
    n = cs - 1
    if n > 0:
        s.fill(SLOT, (0, 0, n, n))
        if cs >= 6:
            s.fill(SLOT_HI, (0, 0, n, 1))
    return s


class Art:
    def __init__(self):
        self._cells = {}
        self._logo = None

    def cells(self, cs):
        """Every cluster sprite at one size: by value (files, JUNK, BAD), plus 'read', 'write', 'white',
        'slot', and 'dim' versions of the files for the landing guide."""
        c = self._cells.get(cs)
        if c is None:
            c = {}
            for v, col in enumerate(CELL_COL):
                c[v] = cell_surface(col, cs, "junk" if v == JUNK else "bad" if v == BAD else None)
            c["read"] = cell_surface(READ_COL, cs)
            c["write"] = cell_surface(WRITE_COL, cs)
            c["white"] = cell_surface((235, 240, 255), cs)
            c["slot"] = slot_surface(cs)
            for v, col in enumerate(FILE_COL):
                g = pygame.Surface((cs, cs), pygame.SRCALPHA)
                if cs >= 4:
                    pygame.draw.rect(g, scale_rgb(col, 0.75) + (200,), (0, 0, cs - 1, cs - 1), 1)
                    g.fill(col + (40,), (1, 1, cs - 3, cs - 3))
                c[("ghost", v)] = g
            self._cells[cs] = c
        return c

    def piece(self, surf, name, file, x, y, cs, rot=0, center=None, dim=False):
        """A fragment drawn on its own (the NEXT and SWAP boxes). center=(cx, cy) centres it there."""
        cells = ROT[name][rot]
        sp = self.cells(cs)[file]
        if center is not None:
            xs, ys = [p[0] for p in cells], [p[1] for p in cells]
            w = (max(xs) - min(xs) + 1) * cs
            h = (max(ys) - min(ys) + 1) * cs
            x = center[0] - w // 2 - min(xs) * cs
            y = center[1] - h // 2 - min(ys) * cs
        for cx, cy in cells:
            surf.blit(sp, (x + cx * cs, y + cy * cs))
        if dim:
            for cx, cy in cells:
                surf.fill((0, 0, 0), (x + cx * cs, y + cy * cs, cs - 1, cs - 1), pygame.BLEND_RGB_MULT)

    # ------------------------------------------------------------------ the window around a board
    @staticmethod
    def window(surf, rect, title, t=0.0, accent=None, small=False):
        """Bevelled frame plus a title bar above rect (the board's own pixels)."""
        x, y, w, h = rect
        th = 9 if small else 11
        pygame.draw.rect(surf, FRAME_LO, (x - 3, y - th - 4, w + 6, h + th + 7))
        pygame.draw.line(surf, FRAME_HI, (x - 3, y - th - 4), (x + w + 2, y - th - 4))
        pygame.draw.line(surf, FRAME_HI, (x - 3, y - th - 4), (x - 3, y + h + 2))
        bar = pygame.Rect(x - 1, y - th - 2, w + 2, th)
        a, b = (accent, scale_rgb(accent, 0.35)) if accent else (TITLE_A, TITLE_B)
        for i in range(bar.w):
            k = i / max(1, bar.w - 1)
            surf.fill(mix(a, b, k), (bar.x + i, bar.y, 1, bar.h))
        room = bar.w - (6 if small else 34)
        face = "tiny" if small or font.width(title) > room else "big"
        while font.width(title, font=face) > room and len(title) > 3:
            title = title[:-1]
        font.draw(surf, title, bar.x + 3, bar.y + (1 if small or face == "tiny" else 2) + (1 if face == "tiny"
                  and not small else 0), WHITE, outline=None, font=face)
        if not small:
            for i in range(3):                     # _ [] x, as small bevelled buttons
                bx = bar.right - 10 - i * 9
                pygame.draw.rect(surf, (190, 185, 220), (bx, bar.y + 2, 8, 7))
                pygame.draw.rect(surf, (60, 50, 100), (bx, bar.y + 2, 8, 7), 1)
                if i == 0:
                    pygame.draw.line(surf, (30, 20, 60), (bx + 2, bar.y + 4), (bx + 5, bar.y + 7))
                    pygame.draw.line(surf, (30, 20, 60), (bx + 5, bar.y + 4), (bx + 2, bar.y + 7))
                elif i == 1:
                    pygame.draw.rect(surf, (30, 20, 60), (bx + 2, bar.y + 4, 4, 3), 1)
                else:
                    pygame.draw.line(surf, (30, 20, 60), (bx + 2, bar.y + 7), (bx + 5, bar.y + 7))
        pygame.draw.rect(surf, (2, 3, 10), (x - 1, y - 1, w + 2, h + 2))

    # ------------------------------------------------------------------ the cluster map
    def board(self, surf, well, x, y, cs, ghost=True, t=0.0, flash=None, shake=(0, 0)):
        """Draw a well's visible map with its top-left at x, y. flash: {(x, y): ticks} of just-set clusters."""
        b = well.board
        sp = self.cells(cs)
        x += shake[0]
        y += shake[1]
        clip = surf.get_clip()
        surf.set_clip(pygame.Rect(x, y, b.cols * cs, b.rows * cs).clip(clip) if clip else
                      pygame.Rect(x, y, b.cols * cs, b.rows * cs))
        g = b.g
        slot = sp["slot"]
        clearing = set(well.clearing) if well.state == "clear" else ()
        moving = set(well.moved) if well.state == "settle" and well.moved else ()
        lag = 0
        if moving:
            from .const import SETTLE_EVERY
            lag = int(cs * (SETTLE_EVERY - 1 - well.st) / SETTLE_EVERY)
        k = well.st / 22.0 if clearing else 0.0
        head = int(k * 2 * b.cols) % b.cols if clearing else -1
        for vy in range(b.rows):
            gy = vy + HIDDEN
            row = g[gy]
            py = y + vy * cs
            if gy in clearing:
                phase = "read" if k < 0.45 else "write" if k < 0.85 else "white"
                for gx in range(b.cols):
                    v = row[gx]
                    if phase == "read" and gx > head:
                        surf.blit(sp[v] if v != EMPTY else slot, (x + gx * cs, py))
                    else:
                        surf.blit(sp[phase], (x + gx * cs, py))
                continue
            for gx in range(b.cols):
                v = row[gx]
                if v == EMPTY:
                    surf.blit(slot, (x + gx * cs, py))
                elif moving and (gx, gy) in moving:
                    surf.blit(slot, (x + gx * cs, py))
                else:
                    surf.blit(sp[v], (x + gx * cs, py))
        for gx, gy in moving:                          # chunks mid-drop, a little above where they're going
            v = g[gy][gx]
            if v != EMPTY and gy >= HIDDEN:
                surf.blit(sp[v], (x + gx * cs, y + (gy - HIDDEN) * cs - lag))
        if flash:
            for (gx, gy), n in flash.items():
                if gy >= HIDDEN and g[gy][gx] != EMPTY:
                    a = sp["white"].copy()
                    a.set_alpha(int(255 * min(1.0, n / 8)))
                    surf.blit(a, (x + gx * cs, y + (gy - HIDDEN) * cs))
        if well.state == "chkdsk":               # the head scans the bottom rows before they go
            k = well.st / 40.0
            band = pygame.Rect(x, y + (b.rows - 3) * cs, b.cols * cs, 3 * cs)
            hl = pygame.Surface(band.size, pygame.SRCALPHA)
            hl.fill((255, 150, 40, int(50 + 60 * k + 30 * math.sin(well.st * 0.8))))
            surf.blit(hl, band.topleft)
            sx = band.x + int(((k * 3) % 1.0) * band.w)
            surf.fill((255, 230, 140), (sx, band.y, 2, band.h))
            pygame.draw.rect(surf, (255, 170, 60), band, 1)
        p = well.piece
        if p is not None and well.state in ("fall", "chkdsk", "clear", "settle"):
            if ghost and well.state == "fall":
                gy = well.ghost_y()
                if gy != p.y:
                    gs = sp[("ghost", p.file)]
                    for cx, cy in p.cells(y=gy):
                        if cy >= HIDDEN:
                            surf.blit(gs, (x + cx * cs, y + (cy - HIDDEN) * cs))
            ps = sp[p.file]
            for cx, cy in p.cells():
                surf.blit(ps, (x + cx * cs, y + (cy - HIDDEN) * cs))
        surf.set_clip(clip)

    # ------------------------------------------------------------------ titles
    def logo(self):
        """OVERCLOCK in the franchise's gradient, and DEFRAGGED made of clusters."""
        if self._logo is None:
            txt = font.render("OVERCLOCK", WHITE, 2, outline=None)
            w, h = txt.get_size()
            grad = pygame.Surface((w, h))
            for yy in range(h):
                k = yy / h
                c = (int(255 - 40 * k), int(250 - 120 * k), int(150 - 150 * k)) if k < 0.55 else \
                    (int(255 - 20 * k), int(150 - 60 * k), int(60 + 120 * k))
                pygame.draw.line(grad, c, (0, yy), (w, yy))
            col = txt.copy()
            col.blit(grad, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
            out = pygame.Surface((w + 4, h + 4), pygame.SRCALPHA)
            sh = font.render("OVERCLOCK", (40, 10, 30), 2, outline=None)
            for dx, dy in ((0, 2), (1, 2), (-1, 2), (1, 0), (-1, 0)):
                out.blit(sh, (2 + dx, 2 + dy))
            out.blit(col, (2, 2))
            self._logo = out
        return self._logo

    @staticmethod
    def word_cells(word):
        """The big font's pixels for word, as (x, y) cluster positions."""
        table = font.FONTS["big"][0]
        adv = font.FONTS["big"][1]
        out = []
        for i, ch in enumerate(word):
            g = table.get(ch)
            if g:
                out += [(i * adv + x, y) for x, y in g[2]]
        return out


class FallingWord:
    """DEFRAGGED spelled in clusters that drop into place one column at a time, each its file's colour."""

    def __init__(self, word="DEFRAGGED", cs=4, seed=5):
        self.cells = Art.word_cells(word)
        r = random.Random(seed)
        self.cs = cs
        adv = font.FONTS["big"][1]
        self.w = (len(word) * adv - 1) * cs
        # each letter is one "file"; columns land left to right
        self.items = []
        for x, y in self.cells:
            letter = x // adv
            delay = x * 1.6 + (6 - y) * 0.9 + r.random() * 3
            self.items.append((x, y, letter % len(FILE_COL), delay))
        self.items.sort(key=lambda it: it[3])

    def draw(self, surf, art, x0, y0, t, settled=False):
        cs = self.cs
        sp = art.cells(cs)
        for x, y, f, delay in self.items:
            k = 1.0 if settled else max(0.0, min(1.0, (t - delay) / 7.0))
            if k <= 0:
                continue
            yy = y0 + y * cs - int((1 - k) ** 2 * (40 + y * 6))
            surf.blit(sp[f], (x0 + x * cs, yy))


class DefragBG:
    """A screen-filling cluster map being defragmented: the cursor walks the map, and wherever the
    cluster isn't the one that belongs there, it reads the right one from further on (red) and writes
    it here (green). Free space ends up at the end. When it's all tidy, the drive gets messy again."""

    def __init__(self, cs=5, dim=0.42, seed=1):
        self.cs = cs
        self.cols, self.rows = W // cs, H // cs
        self.n = self.cols * self.rows
        self.rng = random.Random(seed)
        self.dim = dim
        self.surf = pygame.Surface((W, H))
        self.marks = {}
        self.scramble()

    def colour(self, v):
        if v == EMPTY:
            return SLOT
        c = CELL_COL[v]
        return scale_rgb(c, self.dim)

    def scramble(self):
        r = self.rng
        vals = []
        for _ in range(self.n):
            p = r.random()
            vals.append(EMPTY if p < 0.32 else JUNK if p < 0.36 else BAD if p < 0.365 else r.randrange(len(FILE_COL)))
        # files come in fragments: runs of a few clusters
        i = 0
        while i < self.n:
            k = r.randint(1, 6)
            for j in range(i + 1, min(self.n, i + k)):
                vals[j] = vals[i]
            i += k
        self.g = vals
        order = sorted(range(len(vals)), key=lambda j: (vals[j] == EMPTY, vals[j] if vals[j] != EMPTY else 99))
        self.target = [vals[j] for j in order]
        self.cur = 0
        self.hold = 0
        self.marks = {}
        self.surf.fill(BG)
        for i in range(self.n):
            self._paint(i)

    def _paint(self, i, col=None):
        cs = self.cs
        x, y = (i % self.cols) * cs, (i // self.cols) * cs
        self.surf.fill(col or self.colour(self.g[i]), (x, y, cs - 1, cs - 1))

    def update(self, steps=3):
        for i in list(self.marks):
            self.marks[i] -= 1
            if self.marks[i] <= 0:
                del self.marks[i]
                self._paint(i)
        if self.hold:
            self.hold -= 1
            if self.hold == 0:
                self.scramble()
            return
        g, tgt = self.g, self.target
        done = 0
        while done < steps:
            i = self.cur
            if i >= self.n:
                self.hold = 240
                return
            want = tgt[i]
            if g[i] != want:
                try:
                    j = g.index(want, i + 1)
                except ValueError:
                    j = None
                if j is not None:
                    g[i], g[j] = g[j], g[i]
                    self.marks[i] = 6
                    self.marks[j] = 6
                    self._paint(i, scale_rgb(WRITE_COL, min(1.0, self.dim * 1.8)))
                    self._paint(j, scale_rgb(READ_COL, min(1.0, self.dim * 1.8)))
                    done += 1
            self.cur += 1
            if want == EMPTY:            # only free space left: tidy
                self.cur = self.n
        return

    def draw(self, surf):
        surf.blit(self.surf, (0, 0))

    def progress(self):
        return min(1.0, self.cur / self.n)


FACE = [
    "....XXXXXXXX....",
    "..XXXXXXXXXXXX..",
    ".XXXXXXXXXXXXXX.",
    "XXX...XXXX...XXX",
    "XX..EE.XX.EE..XX",
    "XX..EE.XX.EE..XX",
    "XXX...XXXX...XXX",
    "XXXXXXX..XXXXXXX",
    ".XXXXXX..XXXXXX.",
    "..XX.X.XX.X.XX..",
    "..XXTXTXXTXTXX..",
    "...XXXXXXXXXX...",
]


class BossFace:
    """THE FRAGMENTER: a face of dark clusters, with stolen files flickering through it and never quite
    holding together."""
    SKIN = (96, 34, 120)

    def __init__(self, seed=9):
        self.rng = random.Random(seed)
        self.cells = []
        self._skin = {}
        for y, row in enumerate(FACE):
            for x, c in enumerate(row):
                if c != ".":
                    self.cells.append([x, y, c, -1, 0, 0])

    def update(self, phase, hurt):
        r = self.rng
        chance = 0.02 + 0.025 * phase + (0.2 if hurt else 0)
        for c in self.cells:
            if c[2] == "X":
                if c[3] < 0 and r.random() < chance:
                    c[3] = r.randrange(len(FILE_COL))
                elif c[3] >= 0 and r.random() < 0.08:
                    c[3] = -1
            if r.random() < chance * 0.5:
                c[4], c[5] = r.choice((-1, 0, 0, 1)), r.choice((0, 0, 1))
            elif c[4] or c[5]:
                if r.random() < 0.3:
                    c[4] = c[5] = 0

    def draw(self, surf, art, x0, y0, cs, t, hurt=0, warn=False):
        sp = art.cells(cs)
        skin = self._skin.get(cs)
        if skin is None:
            skin = self._skin[cs] = cell_surface(self.SKIN, cs)
        for x, y, kind, f, dx, dy in self.cells:
            px, py = x0 + (x + dx * 0.5) * cs, y0 + (y + dy * 0.5) * cs
            if hurt and (hurt // 3) % 2:
                surf.blit(sp["white"], (int(px), int(py)))
            elif kind == "E":
                pulse = 0.6 + 0.4 * math.sin(t * (14 if warn else 5))
                surf.fill(scale_rgb((255, 40, 60), pulse), (int(px), int(py), cs - 1, cs - 1))
            elif kind == "T":
                surf.blit(sp["white"], (int(px), int(py)))
            else:
                surf.blit(sp[f] if f >= 0 else skin, (int(px), int(py)))


def legend(surf, x, y, w, items=None):
    """The defrag legend: what each colour means."""
    items = items or [(FILE_COL[i], n) for i, n in enumerate(("SYS", "EXE", "DLL", "DOC", "IMG", "WAV"))] + \
        [(JUNK_COL, "FRAG"), (BAD_COL, "BAD"), (SLOT, "FREE")]
    per = (len(items) + 1) // 2
    step = w // per
    for i, (col, name) in enumerate(items):
        cx = x + (i % per) * step
        cy = y + (i // per) * 9
        surf.fill(col, (cx, cy + 1, 5, 5))
        font.draw(surf, name, cx + 7, cy + 1, GREY, outline=None, font="tiny")


def meter(surf, rect, k, col, back=FAINT, segs=0):
    x, y, w, h = rect
    surf.fill(back, rect)
    fw = int((w - 2) * max(0.0, min(1.0, k)))
    if fw > 0:
        surf.fill(col, (x + 1, y + 1, fw, h - 2))
        surf.fill(mix(col, WHITE, 0.5), (x + 1, y + 1, fw, 1))
    if segs:
        for i in range(1, segs):
            sx = x + 1 + (w - 2) * i // segs
            surf.fill(back, (sx, y + 1, 1, h - 2))

