"""Falling code: mirrored half-width katakana and digits on a 20x20 grid, and green rain on the LEDs."""
import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageOps

from common import FPS, H, LED_COUNT, W, font


class Rain:
    """Code rain along the LED chain: drops with white heads and fading green trails,
    over a dim green glow that flickers the way the glyphs on screen do."""

    GAP = (0.5, 1.9)     # seconds between new drops (a schedule, not pure chance, so the rain never stalls)
    SPEED = (9, 20)      # LEDs per second
    FADE = 0.3           # trail time constant, seconds
    FLICKER = 0.8        # flickers per LED per second

    def __init__(self, n, seed=None):
        self.n, self.rng = n, np.random.default_rng(seed)
        self.glow = self.rng.uniform(0, 0.3, n).astype(np.float32)
        self.drops = []          # [position, speed]
        self.t, self.next_drop = None, -1.0

    def __call__(self, t):
        dt = 0.05 if self.t is None else min(max(t - self.t, 0.0), 0.2)
        self.t = t
        n, rng = self.n, self.rng
        self.glow *= math.exp(-dt / self.FADE)
        if t >= self.next_drop:
            self.drops.append([-1.0, rng.uniform(*self.SPEED)])
            self.next_drop = t + rng.uniform(*self.GAP)
        heads = np.zeros(n, bool)
        for d in self.drops:
            old, d[0] = d[0], d[0] + d[1] * dt
            lo, hi = max(math.floor(old) + 1, 0), min(math.floor(d[0]), n - 1)
            self.glow[lo:hi + 1] = 1.0                    # every LED the head passed this frame
            if 0 <= d[0] < n:
                heads[int(d[0])] = True
        self.drops = [d for d in self.drops if d[0] < n + 1]
        flick = rng.random(n) < self.FLICKER * dt
        self.glow[flick] = np.maximum(self.glow[flick], rng.uniform(0.3, 0.7, int(flick.sum())))
        g = 0.02 + self.glow ** 2                        # squared, so trails fall away into dark gaps
        rgb = np.stack([0.1 * g ** 3, g, 0.28 * g ** 2], -1)
        rgb[heads] = (0.7, 1.0, 0.78)
        return rgb


class Matrix:
    CW, CH = 12, 16
    period = 1.0 / FPS

    def __init__(self):
        self.cols, self.rows = W // self.CW, H // self.CH
        self.glyphs = self._atlas()
        self.pal = self._palette()
        self.level = np.zeros((self.rows, self.cols), np.float32)
        self.idx = np.random.randint(0, len(self.glyphs), (self.rows, self.cols))
        self.decay = np.full(self.cols, 0.9, np.float32)
        self.drops = []
        for c in range(self.cols):
            self.drops.append(self._spawn(c, first=True))
            if random.random() < 0.35:
                self.drops.append(self._spawn(c, first=True))
        self.rain = Rain(LED_COUNT)

    def _atlas(self):
        """Mirrored half-width katakana (Droid has no Latin), plus digits and a few symbols from DejaVu Mono."""
        sets = [
            (font("jp", 15), [chr(c) for c in range(0xFF66, 0xFF9E)], True),
            (font("mono", 13), list("0123456789:.=*+<>|"), False),
        ]
        out = []
        for fnt, chars, mirror in sets:
            blank = self._glyph(fnt, "￿", False)  # what this font draws for a missing character
            for ch in chars:
                a = self._glyph(fnt, ch, mirror)
                if a.max() > 0.3 and not np.array_equal(a, blank):
                    out.append(a ** 0.7)  # fatten thin strokes a little for the small panel
        return np.stack(out)

    def _glyph(self, fnt, ch, mirror):
        im = Image.new("L", (self.CW, self.CH), 0)
        d = ImageDraw.Draw(im)
        l, t, r, b = d.textbbox((0, 0), ch, font=fnt)
        d.text(((self.CW - (r - l)) // 2 - l, (self.CH - (b - t)) // 2 - t), ch, fill=255, font=fnt)
        return np.asarray(ImageOps.mirror(im) if mirror else im, np.float32) / 255.0

    @staticmethod
    def _palette():
        """Brightness 0..255 -> RGB565. Up to 232 is the green trail, above that blends to the white head."""
        k = np.arange(256, dtype=np.float64)
        t = np.clip(k / 232.0, 0, 1)
        r, g, b = 30 * t ** 4, 255 * t ** 0.85, 70 * t ** 2.2
        f = np.clip((k - 236) / (255 - 236), 0, 1)
        r, b = r * (1 - f) + 220 * f, b * (1 - f) + 220 * f
        g = np.where(t < 0.04, 0, g)
        rgb = np.stack([r, g, b], -1).round().astype(np.uint16)
        return (((rgb[:, 0] & 0xF8) << 8) | ((rgb[:, 1] & 0xFC) << 3) | (rgb[:, 2] >> 3)).astype(">u2")

    def _spawn(self, col, first=False):
        speed = random.uniform(0.22, 0.7)          # cells per frame
        trail = random.uniform(6, 18)              # cells until it fades to ~3 %
        self.decay[col] = 0.03 ** (speed / trail)
        # At start-up drops are scattered over the screen; later ones wait above it for a moment.
        start = random.uniform(-self.rows, self.rows) if first else -random.uniform(0, self.rows * 0.8)
        return {"col": col, "y": start, "speed": speed, "row": None}

    def leds(self, t):
        return self.rain(t)

    def frame(self, t):
        self.level *= self.decay[None, :]
        heads = np.zeros_like(self.level, dtype=bool)
        n = len(self.glyphs)
        for i, d in enumerate(self.drops):
            d["y"] += d["speed"]
            r = int(d["y"])
            if 0 <= r < self.rows:
                if r != d["row"]:
                    self.level[r, d["col"]] = 1.0
                    d["row"] = r
                self.idx[r, d["col"]] = random.randrange(n)   # the leading glyph keeps changing
                heads[r, d["col"]] = True
            elif r >= self.rows + 1:
                self.drops[i] = self._spawn(d["col"])
        lit = np.argwhere(self.level > 0.15)
        if len(lit):
            pick = lit[np.random.randint(0, len(lit), max(1, len(lit) // 25))]
            self.idx[pick[:, 0], pick[:, 1]] = np.random.randint(0, n, len(pick))
        # Heads are over-driven so their strokes land in the white end of the palette.
        amp = np.where(heads, 420.0, self.level * 232.0).astype(np.float32)
        img = self.glyphs[self.idx] * amp[:, :, None, None]
        img = np.minimum(img.transpose(0, 2, 1, 3).reshape(H, W), 255.0)
        return self.pal[img.astype(np.uint8)]
