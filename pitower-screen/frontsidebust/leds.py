"""What the PiTower's 35 case LEDs do during FRONT SIDE BUST. The PC preview strip shows the same.

In a mission the strip is the battlefield seen edge on: a dim glow in the mission's colour, gunfire
flickering warm where it happens across the screen, explosions flaring orange, a freed hostage
sparkling green and a new gun washing the strip in its crate colour. A boss turns the strip into its
health bar, red and draining. Losing a life flashes red; GO chases yellow towards the right; clearing
a mission runs gold. On the menus a slow searchlight sweeps back and forth.
"""
import math
import random

import numpy as np

from .const import LED_COUNT, VW

WHITE = np.array([1.0, 1.0, 1.0])
RED = np.array([1.0, 0.04, 0.06])
ORANGE = np.array([1.0, 0.42, 0.06])
YELLOW = np.array([1.0, 0.8, 0.2])
GOLD = np.array([1.0, 0.7, 0.15])
GREEN = np.array([0.2, 1.0, 0.35])
CYAN = np.array([0.3, 0.85, 1.0])
PINK = np.array([1.0, 0.35, 0.75])
MISSION_COL = [np.array(c) for c in ((0.15, 0.6, 0.25), (0.8, 0.5, 0.1), (0.9, 0.55, 0.2), (0.15, 0.45, 0.9),
                                     (0.6, 0.2, 0.9))]
PLAYER = [CYAN, PINK]


class GameLeds:
    def __init__(self, n=LED_COUNT):
        self.n = n
        self.idx = np.arange(n, dtype=np.float64)
        self.flash = np.zeros((n, 3))
        self.last = None
        self.rng = random.Random(5)
        self.go_t = -9.0
        self.clear_t = -9.0

    def at(self, x, cam_x):
        """The LED nearest a world x on screen."""
        return max(0, min(self.n - 1, int((x - cam_x) / VW * self.n)))

    def burst(self, i, color, k=1.0, width=2.0):
        g = np.exp(-((self.idx - i) / width) ** 2)[:, None] * color[None, :] * k
        self.flash = np.maximum(self.flash, g)

    def all(self, color, k=1.0):
        self.flash = np.maximum(self.flash, (color * k)[None, :])

    def frame(self, game, t):
        dt = 0.05 if self.last is None else min(0.2, max(0.0, t - self.last))
        self.last = t
        n, idx = self.n, self.idx
        self.flash *= math.exp(-dt / 0.14)
        w = getattr(game, "world", None)
        cam = w.cam_x if w is not None else 0.0
        for kind, d in game.led_events:
            x = d.get("x")
            i = self.at(x, cam) if x is not None else n // 2
            if kind == "shot":
                self.burst(i, YELLOW, 0.35, 1.2)
            elif kind == "boom":
                size = d.get("size", "m")
                self.burst(i, ORANGE, {"s": 0.6, "m": 0.9, "l": 1.0}.get(size, 0.8),
                           {"s": 2.0, "m": 3.5, "l": 8.0}.get(size, 3.0))
                if size == "l":
                    self.all(ORANGE, 0.5)
            elif kind == "freed":
                for _ in range(6):
                    self.burst(self.rng.randrange(n), GREEN, 0.9, 0.8)
            elif kind == "weapon":
                c = d.get("col", (255, 255, 255))
                self.all(np.array(c) / 255.0, 0.8)
            elif kind == "pdead":
                self.all(RED, 1.0)
            elif kind == "oneup":
                self.all(GREEN, 0.9)
            elif kind == "go":
                self.go_t = t
            elif kind == "clear":
                self.clear_t = t
            elif kind in ("phase", "bossdie"):
                self.all(WHITE, 0.9)
            elif kind == "hit_boss":
                self.all(RED * 0.5 + WHITE * 0.5, 0.25)
            elif kind == "zap":
                self.burst(i, CYAN, 0.9, 3.0)
        game.led_events.clear()

        mode = game.mode
        if mode in ("play", "demo") and w is not None:
            mi = min(w.mission, len(MISSION_COL) - 1)
            wave = 0.06 + 0.04 * np.sin(idx * 0.35 + t * 1.3)
            base = MISSION_COL[mi][None, :] * wave[:, None]
            b = w.boss
            if b is not None and b.state != "enter" and b.max_hp:
                k = max(0.0, b.hp / b.max_hp)
                lit = idx < k * n
                pulse = 0.35 + 0.2 * math.sin(t * (6 if b.phase == 2 else 3))
                base = np.where(lit[:, None], RED[None, :] * pulse, base)
            g = t - self.go_t
            if 0 <= g < 2.5:
                pos = (g * 30) % (n + 8) - 4
                base = np.maximum(base, np.exp(-((idx - pos) / 2.0) ** 2)[:, None] * YELLOW[None, :] * 0.8)
            for p in w.players:
                if p.state == "play" and p.invuln and int(t * 8) % 2:
                    base = np.maximum(base, PLAYER[p.idx][None, :] * 0.12)
            c = t - self.clear_t
            if 0 <= c < 4:
                pos = (c * 22) % n
                base = np.maximum(base, np.exp(-((idx - pos) / 3.0) ** 2)[:, None] * GOLD[None, :])
        elif mode in ("tally", "ending"):
            pos = (t * 18) % n
            base = np.exp(-((idx - pos) / 4.0) ** 2)[:, None] * GOLD[None, :] * 0.8 + GOLD[None, :] * 0.05
        elif mode in ("over", "entry", "continue"):
            base = np.tile(RED * (0.08 + 0.12 * (0.5 + 0.5 * math.sin(t * 2.5))), (n, 1))
        elif mode == "boot":
            pos = (t * 25) % (n + 6) - 3
            base = np.exp(-((idx - pos) / 1.5) ** 2)[:, None] * ORANGE * 0.6
        else:
            # a searchlight sweeping back and forth over a dim jungle green
            pos = (math.sin(t * 0.9) * 0.5 + 0.5) * (n - 1)
            base = np.exp(-((idx - pos) / 3.5) ** 2)[:, None] * (WHITE * 0.5 + YELLOW * 0.4)[None, :] \
                + MISSION_COL[0][None, :] * 0.06
        if getattr(game, "paused", False):
            base = np.tile(WHITE * (0.05 + 0.05 * math.sin(t * 2)), (n, 1))
        return np.clip(np.maximum(base, self.flash), 0, 1)
