"""What the PiTower's 35 case LEDs do during DEFRAGGED. The PC preview strip shows the same.

In a game the strip is the stack: each LED is a slice of the cluster map's rows, lit in the colour of
the files in it, so it fills up as the drive does. Clears flash it, DEFRAG PASS chains run a rainbow up
it, a CONTIGUOUS row bursts in that file's colour, OVERCLOCK chases orange along it, and a nearly
full drive pulses red. In VERSUS each half is one player's stack. On the menus it blinks like a busy
drive's activity light.
"""
import math
import random

import numpy as np

from .const import EMPTY, FILE_COL, HIDDEN, JUNK_COL, BAD_COL, LED_COUNT

WHITE = np.array([1.0, 1.0, 1.0])
RED = np.array([1.0, 0.05, 0.08])
GREEN = np.array([0.2, 1.0, 0.35])
ORANGE = np.array([1.0, 0.45, 0.08])
MAGENTA = np.array([1.0, 0.1, 0.8])
AMBER = np.array([1.0, 0.6, 0.1])
CELLS = np.array([[c / 255.0 for c in col] for col in FILE_COL + [JUNK_COL, BAD_COL]])


def rainbow(idx, n, t, speed=0.25):
    h = (idx / n + t * speed) % 1.0
    return np.stack([np.clip(np.abs(h * 6 - 3) - 1, 0, 1), np.clip(2 - np.abs(h * 6 - 2), 0, 1),
                     np.clip(2 - np.abs(h * 6 - 4), 0, 1)], -1)


class GameLeds:
    def __init__(self, n=LED_COUNT):
        self.n = n
        self.idx = np.arange(n, dtype=np.float64)
        self.flash = np.zeros((n, 3))
        self.last = None
        self.chain_t = -9.0
        self.rng = random.Random(3)
        self.activity = np.zeros(n)

    def _all(self, color, k=1.0, part=None):
        c = (color * k)[None, :]
        if part is None:
            self.flash = np.maximum(self.flash, c)
        else:
            self.flash[part] = np.maximum(self.flash[part], c)

    def parts(self, game):
        """Which LEDs belong to which well."""
        n = self.n
        if len(game.wells) == 2:
            h = n // 2
            return [slice(0, h), slice(n - h, n)]
        return [slice(0, n)]

    def stack(self, well, count):
        """count LEDs showing the well's rows, bottom row first."""
        g = well.board.g
        rows = well.rows
        out = np.zeros((count, 3))
        for i in range(count):
            r0 = HIDDEN + rows - 1 - int(i * rows / count)
            row = g[r0]
            vals = [v for v in row if v != EMPTY]
            if not vals:
                continue
            fill = len(vals) / len(row)
            out[i] = CELLS[vals].mean(axis=0) * (0.12 + 0.5 * fill)
        return out

    def frame(self, game, t):
        dt = 0.05 if self.last is None else min(0.2, max(0.0, t - self.last))
        self.last = t
        n, idx = self.n, self.idx
        self.flash *= math.exp(-dt / 0.18)
        parts = self.parts(game)
        for i, kind, data in game.led_events:
            part = parts[i] if i is not None and i < len(parts) else None
            if kind == "clear":
                self._all(WHITE * 0.5 + GREEN * 0.5, min(1.0, 0.4 + 0.15 * data.get("n", 1)), part)
                if data.get("chain", 1) > 1:
                    self.chain_t = t
                for f in data.get("files", []):
                    if f >= 0:
                        self._all(CELLS[f], 1.0, part)
            elif kind == "allclear":
                self.chain_t = t + 0.6
            elif kind == "oc":
                self._all(ORANGE, 0.9, part)
            elif kind == "chkdsk":
                self._all(AMBER, 0.8, part)
            elif kind in ("garbage", "bad"):
                self._all(RED * 0.6 + WHITE * 0.2, 0.7, part)
            elif kind == "dead":
                self._all(RED, 1.0, part)
            elif kind == "boss_hit":
                self._all(WHITE, 0.6)
            elif kind == "levelup":
                self._all(GREEN, 0.7, part)
        game.led_events.clear()

        mode = game.mode
        if mode in ("play", "diskfull") and game.wells:
            base = np.zeros((n, 3))
            for well, part in zip(game.wells, parts):
                count = part.stop - part.start
                seg = self.stack(well, count)
                if well.oc_t > 0:
                    step = int(t * 14)
                    on = ((np.arange(count) + step) % 4 == 0)[:, None]
                    seg = np.maximum(seg, np.where(on, ORANGE * 0.8, ORANGE * 0.08))
                d = well.danger()
                if d > 0:
                    seg = np.maximum(seg, RED * d * (0.3 + 0.3 * math.sin(t * 9)))
                if well.dead:
                    seg = np.tile(RED * (0.2 + 0.2 * math.sin(t * 4)), (count, 1))
                base[part] = seg
            boss = game.boss
            if boss is not None and boss.warning is not None:
                if int(t * 12) % 2 == 0:
                    base = np.maximum(base, MAGENTA * 0.8)
        elif mode == "boot":
            pos = (t * 25) % (n + 6) - 3
            base = np.exp(-((idx - pos) / 1.5) ** 2)[:, None] * GREEN * 0.6
        elif mode == "ending":
            base = rainbow(idx, n, t) * 0.7
        elif mode in ("over", "entry"):
            base = np.tile(RED * (0.1 + 0.15 * (0.5 + 0.5 * math.sin(t * 2))), (n, 1))
        else:
            # a busy drive: activity blinks, over a slow wave in the files' colours
            self.activity *= math.exp(-dt / 0.06)
            for _ in range(2):
                if self.rng.random() < 0.5:
                    self.activity[self.rng.randrange(n)] = 1.0
            wave = CELLS[((idx / 6 + t * 0.7) % 6).astype(int)] * (0.10 + 0.06 * np.sin(idx * 0.4 + t))[:, None]
            base = np.maximum(wave, self.activity[:, None] * GREEN * 0.7)
        k = 1.0 - (t - self.chain_t) / 1.2
        if 0 < k <= 1:
            base = np.maximum(base, rainbow(idx, n, t, 1.5) * k * 0.9)
        if getattr(game, "paused", False):
            base = np.tile(WHITE * (0.05 + 0.05 * math.sin(t * 2)), (n, 1))
        return np.clip(np.maximum(base, self.flash), 0, 1)
