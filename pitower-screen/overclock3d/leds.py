"""What the PiTower's 35 case LEDs do during THIRD DIMENSION. The PC preview strip shows the same.

A dim stage colour that streams along the strip like the tunnel rings rushing past; explosions burst
at the matching spot (left of the screen = start of the strip); a barrel roll sweeps across; firewalls
flash green or red; the boss fight turns the strip into its health bar; overclock races orange.
"""
import math

import numpy as np

from .const import LED_COUNT, STAGES

ORANGE = np.array([1.0, 0.45, 0.08])
RED = np.array([1.0, 0.05, 0.08])
BLUE = np.array([0.15, 0.3, 1.0])
WHITE = np.array([1.0, 1.0, 1.0])
GOLD = np.array([1.0, 0.75, 0.2])
GREEN = np.array([0.2, 1.0, 0.35])
CYAN = np.array([0.2, 0.85, 1.0])
PINK = np.array([1.0, 0.2, 0.8])


class GameLeds:
    def __init__(self, n=LED_COUNT):
        self.n = n
        self.idx = np.arange(n, dtype=np.float64)
        self.flash = np.zeros((n, 3))
        self.last = None
        self.sweep = None           # (start time, direction) of a barrel-roll sweep

    def _burst(self, x, color, strength, width):
        c = x * (self.n - 1)
        g = np.exp(-((self.idx - c) / width) ** 2)[:, None]
        self.flash = np.maximum(self.flash, g * color * strength)

    def _all(self, color, k=1.0):
        self.flash = np.maximum(self.flash, (color * k)[None, :])

    def frame(self, game, t):
        dt = 0.05 if self.last is None else min(0.2, max(0.0, t - self.last))
        self.last = t
        n, idx = self.n, self.idx
        self.flash *= math.exp(-dt / 0.18)
        for kind, x, s in game.led_events:
            if kind == "boom":
                self._burst(x, ORANGE * 0.7 + WHITE * 0.3, 0.5 + 0.5 * s, 1.2 + 3 * s)
            elif kind in ("death", "hit"):
                if kind == "death":
                    self._all(RED)
                else:
                    self._burst(x, RED, 1.0, 5)
            elif kind == "bomb":
                self._all(BLUE * 0.8 + WHITE * 0.2)
            elif kind == "oc":
                self._all(ORANGE, 0.8)
            elif kind == "pod":
                self._burst(x, CYAN, 1.0, 6)
            elif kind == "gate":
                self._all(GREEN, 0.7)
            elif kind == "roll":
                self.sweep = (t, s)
            elif kind in ("oneup", "chip"):
                self._all(GREEN if kind == "oneup" else GOLD, 0.8)
            elif kind == "bossdown":
                self._all(GOLD)
        game.led_events.clear()
        if self.sweep is not None:
            k = (t - self.sweep[0]) / 0.45
            if k > 1:
                self.sweep = None
            else:
                pos = k * (n + 4) - 2 if self.sweep[1] > 0 else (1 - k) * (n + 4) - 2
                self.flash = np.maximum(self.flash, np.exp(-((idx - pos) / 2.0) ** 2)[:, None] * (CYAN * 0.6 + WHITE * 0.4))

        mode = game.mode
        if mode == "boot":
            pos = (t * 25) % (n + 6) - 3
            base = np.exp(-((idx - pos) / 1.5) ** 2)[:, None] * CYAN * 0.6
        elif mode in ("title", "options", "scores", "howto", "remap"):
            wave = 0.5 + 0.5 * np.sin(idx * 0.5 - t * 3.0)
            mix = 0.5 + 0.5 * np.sin(idx * 0.12 + t * 0.4)
            col = CYAN[None, :] * mix[:, None] + PINK[None, :] * (1 - mix[:, None])
            base = col * 0.35 * (0.2 + 0.8 * wave[:, None] ** 3)
        elif mode == "play" and game.world is not None:
            base = self._play(game, t)
        elif mode in ("tally", "chips"):
            spark = (np.sin(idx * 2.7 + t * 9) > 0.85)[:, None]
            base = GOLD * 0.18 + spark * GOLD * 0.6
        elif mode == "ending":
            h = (idx / n + t * 0.2) % 1.0
            base = np.stack([np.clip(np.abs(h * 6 - 3) - 1, 0, 1), np.clip(2 - np.abs(h * 6 - 2), 0, 1),
                             np.clip(2 - np.abs(h * 6 - 4), 0, 1)], -1) * 0.7
        elif mode in ("over", "cont", "entry"):
            base = np.tile(RED * (0.1 + 0.15 * (0.5 + 0.5 * math.sin(t * 2))), (n, 1))
        else:
            base = np.zeros((n, 3))
        if getattr(game, "paused", False):
            base = np.tile(WHITE * (0.05 + 0.05 * math.sin(t * 2)), (n, 1))
        return np.clip(np.maximum(base, self.flash), 0, 1)

    def _play(self, game, t):
        w, run, n, idx = game.world, game.run, self.n, self.idx
        col = np.array(STAGES[w.stage % len(STAGES)]["led"])
        # rings rushing past: bright bands moving along the strip at the tunnel's speed
        ph = (idx * 0.9 - w.scroll * 0.55) % 9.0
        bands = np.exp(-(np.minimum(ph, 9.0 - ph) / 1.2) ** 2)
        base = col[None, :] * (0.06 + 0.22 * bands[:, None])
        if w.state == "warning":
            on = (int(t * 4) % 2) == 0
            return np.tile(RED * (0.9 if on else 0.05), (n, 1))
        b = w.boss
        if b is not None and not b.dead and b.state != "enter":
            k = max(0.0, b.hp / b.max_hp)
            lit = idx < k * n
            pulse = 0.55 + 0.25 * math.sin(t * 6)
            base = np.where(lit[:, None], RED * pulse, RED * 0.03)
            if b.invuln:
                base = base * 0.4
        if run.oc_time > 0:
            pos = (t * 40) % n
            d = np.minimum(np.abs(idx - pos), n - np.abs(idx - pos))
            base = np.maximum(base, (np.exp(-(d / 2.5) ** 2)[:, None] * ORANGE) + ORANGE * 0.15)
        elif run.oc >= 1.0:
            base = np.maximum(base, ORANGE * (0.1 + 0.1 * math.sin(t * 8)))
        if w.state == "clear":
            k = min(1.0, w.state_t / 60)
            base = np.maximum(base, WHITE * 0.5 * k * bands[:, None])
        return base
