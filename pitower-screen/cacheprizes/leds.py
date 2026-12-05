"""What the PiTower's 35 case LEDs do during CACHE PRIZES. The PC preview strip shows the same.

The strip is the studio's marquee: bulbs chasing in the round's colour (red in a DANGER room or a boss
fight), all flashing when a room is cleared, gold bursts where prizes are grabbed, a burst of colour bars
for a bomb, the boss's health along the strip, a rainbow while anyone is overclocked, and a sweep the way
you walk out of a room.
"""
import math

import numpy as np

from .art import BARS
from .const import DIRV, LED_COUNT, ROUNDS, W

ORANGE = np.array([1.0, 0.45, 0.08])
RED = np.array([1.0, 0.05, 0.08])
WHITE = np.array([1.0, 1.0, 1.0])
GOLD = np.array([1.0, 0.72, 0.18])
GREEN = np.array([0.2, 1.0, 0.35])
CYAN = np.array([0.2, 0.85, 1.0])
PINK = np.array([1.0, 0.2, 0.8])
BAR_COLS = np.array([[c / 255.0 for c in b] for b in BARS])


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
        self.bars_t = -9.0          # when the last bomb went off
        self.sweep = None           # (start, direction) as you walk out of a room

    def _burst(self, x, color, strength, width):
        if x > 1.0:                 # the shared FX reports explosions in screen pixels
            x = x / W
        c = x * (self.n - 1)
        g = np.exp(-((self.idx - c) / width) ** 2)[:, None]
        self.flash = np.maximum(self.flash, g * color * strength)

    def _all(self, color, k=1.0):
        self.flash = np.maximum(self.flash, (color * k)[None, :])

    def marquee(self, t, col, rate=6.0, lit=0.75, dim=0.08):
        """Every third bulb on, stepping along like the studio's own bulbs."""
        step = int(t * rate)
        on = ((self.idx.astype(int) + step) % 3 == 0)[:, None]
        return np.where(on, col * lit, col * dim)

    def frame(self, game, t):
        dt = 0.05 if self.last is None else min(0.2, max(0.0, t - self.last))
        self.last = t
        n, idx = self.n, self.idx
        self.flash *= math.exp(-dt / 0.16)
        for kind, x, s in game.led_events:
            if kind == "boom":
                self._burst(x, ORANGE * 0.7 + WHITE * 0.3, 0.4 + 0.6 * s, 1.0 + 3 * s)
            elif kind == "hit":
                self._burst(x, RED, 1.0, 5)
            elif kind == "death":
                self._all(RED)
            elif kind == "bomb":
                self.bars_t = t
            elif kind == "oc":
                self._all(ORANGE, 0.8)
            elif kind == "pod":
                self._burst(x, CYAN, 1.0, 5)
            elif kind == "prize":
                self._burst(x, GOLD, 1.0, 4)
            elif kind == "dash":
                self._burst(x, CYAN * 0.6 + WHITE * 0.4, 0.5, 2)
            elif kind == "clear":
                self._all(GREEN, 0.6)
            elif kind in ("oneup", "chip"):
                self._all(GREEN if kind == "oneup" else GOLD, 0.8)
            elif kind == "bossdown":
                self._all(GOLD)
            elif kind == "warning":
                self._all(RED, 0.9)
        game.led_events.clear()

        mode = game.mode
        if mode == "boot":
            pos = (t * 25) % (n + 6) - 3
            base = np.exp(-((idx - pos) / 1.5) ** 2)[:, None] * GOLD * 0.6
        elif mode in ("title", "options", "scores", "howto", "remap"):
            mix = (0.5 + 0.5 * np.sin(idx * 0.15 + t * 0.5))[:, None]
            base = self.marquee(t, GOLD * mix + PINK * (1 - mix), rate=5, lit=0.55, dim=0.05)
        elif mode in ("play", "cont") and game.world is not None:
            base = self._play(game, t)
            if mode == "cont":
                base = base * 0.25 + RED * (0.1 + 0.1 * math.sin(t * 3))
        elif mode in ("tally", "chips"):
            spark = (np.sin(idx * 2.7 + t * 9) > 0.85)[:, None]
            base = self.marquee(t, GOLD, rate=4, lit=0.35, dim=0.06) + spark * GOLD * 0.5
        elif mode == "ending":
            base = rainbow(idx, n, t) * 0.7
        elif mode in ("over", "entry"):
            base = np.tile(RED * (0.1 + 0.15 * (0.5 + 0.5 * math.sin(t * 2))), (n, 1))
        else:
            base = np.zeros((n, 3))
        # a bomb: the test card's colour bars, fading
        k = 1.0 - (t - self.bars_t) / 0.8
        if k > 0:
            seg = np.minimum((idx / n * 7).astype(int), 6)
            base = np.maximum(base, BAR_COLS[seg] * k)
        if getattr(game, "paused", False):
            base = np.tile(WHITE * (0.05 + 0.05 * math.sin(t * 2)), (n, 1))
        return np.clip(np.maximum(base, self.flash), 0, 1)

    def _play(self, game, t):
        w, n, idx = game.world, self.n, self.idx
        col = np.array(ROUNDS[w.round % len(ROUNDS)]["led"])
        if w.kind in ("DANGER", "BOSS"):
            col = RED
        if w.kind == "VAULT":
            base = self.marquee(t, GOLD, rate=14, lit=0.9, dim=0.15)
        elif w.state == "clear" and w.st < 90:
            on = int(t * 6) % 2 == 0
            base = np.tile(GREEN * (0.7 if on else 0.08), (n, 1))
        else:
            base = self.marquee(t, col, rate=6 if w.kind != "DANGER" else 10)
        if w.state == "exit" and w.pan is not None:
            side = w.pan[1]
            k = min(1.0, w.st / 36)
            d = DIRV[side][0] or DIRV[side][1]
            pos = k * (n + 6) - 3 if d > 0 else (1 - k) * (n + 6) - 3
            base = np.maximum(base * 0.3, np.exp(-((idx - pos) / 3.0) ** 2)[:, None] * WHITE * 0.8)
        b = w.boss
        if b is not None and not b.dead and b.state != "enter":
            k = max(0.0, b.hp / b.max_hp)
            lit = idx < k * n
            pulse = 0.55 + 0.25 * math.sin(t * 6)
            base = np.where(lit[:, None], RED * pulse, RED * 0.03)
            if b.invuln:
                base = base * 0.4
        ocs = [p for p in w.players if p.joined and p.alive and p.oc_time]
        if ocs:
            base = np.maximum(base, rainbow(idx, n, t, 0.9) * 0.55)
        elif any(p.joined and p.alive and p.oc >= 1 for p in w.players):
            base = np.maximum(base, ORANGE * (0.08 + 0.08 * math.sin(t * 8)))
        return base
