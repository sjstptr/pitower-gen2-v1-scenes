"""Shared bits for the PiTower front-screen and case-LED scenes."""
import functools
import logging
import math
import os
import sys

import numpy as np
from PIL import ImageFont

W, H = 240, 320
FPS = float(os.environ.get("SCREEN_FPS", "20"))
LED_COUNT = 35           # WS2812s on the case's internal boards, chained on SPI1
STOCK_DIR = "/opt/pitower-gen2"

FONTS = {
    "jp": "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
    "mono": "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    "sans": "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "round": "/usr/share/fonts/truetype/quicksand/Quicksand-Medium.ttf",
    "round-bold": "/usr/share/fonts/truetype/quicksand/Quicksand-Bold.ttf",
    "script": "/usr/share/fonts/opentype/urw-base35/Z003-MediumItalic.otf",
}

sys.path.insert(0, STOCK_DIR)
import lcd_display as stock  # noqa: E402,F401  (Elecrow's script; only its functions are used)

logging.getLogger().setLevel(logging.INFO)  # the stock module sets DEBUG, which makes PIL chatty


def phase(speed, t, offset=0.0):
    """speed * t + offset wrapped to one turn, in double precision, so float32 maths stays exact as t grows."""
    return math.fmod(speed * t + offset, 2 * math.pi)


@functools.lru_cache(maxsize=None)
def font(name, size):
    return ImageFont.truetype(FONTS[name], size)


def rgb_to_565(a):
    """uint8 HxWx3 -> big-endian RGB565, as the ST7789 expects."""
    a = a.astype(np.uint16)
    return (((a[..., 0] & 0xF8) << 8) | ((a[..., 1] & 0xFC) << 3) | (a[..., 2] >> 3)).astype(">u2")


def to_565(img):
    return rgb_to_565(np.asarray(img.convert("RGB")))


def write_style(name):
    """Switch scenes from inside the screen service, the way `screen-style NAME` does. The service runs
    as root, so the new file is handed to the folder's owner (pi) for screen-style to keep replacing."""
    path = os.environ.get("SCREEN_STYLE_FILE", "/var/lib/pitower-screen/style")
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.write(name + "\n")
    try:
        st = os.stat(os.path.dirname(path))
        os.chown(tmp, st.st_uid, st.st_gid)
        os.chmod(tmp, 0o644)
    except OSError:
        pass
    os.replace(tmp, path)


def finish(f):
    """Float RGB frame -> RGB565."""
    return rgb_to_565(np.clip(f, 0, 255).astype(np.uint8))


def vgradient(stops):
    """Vertical gradient from [(y, (r, g, b)), ...] as a float32 HxWx3 frame."""
    ys = np.arange(H)
    cols = [np.interp(ys, [s[0] for s in stops], [s[1][c] for s in stops]) for c in range(3)]
    return np.repeat(np.stack(cols, -1).astype(np.float32)[:, None, :], W, axis=1)


class Snow:
    """Falling flakes in three depth layers, added onto a float RGB frame."""

    LAYERS = ((0.8, 0.45, 0.35), (1.2, 0.75, 0.7), (1.8, 1.0, 1.15))  # radius, brightness, px per frame at 20 fps

    def __init__(self, n, fps=FPS, seed=None):
        self.rng = rng = np.random.default_rng(seed)
        self.depth = rng.choice(3, n, p=[0.5, 0.32, 0.18])
        self.x = rng.uniform(0, W, n)
        self.y = rng.uniform(-4, H, n)
        scale = 20.0 / fps
        self.vy = np.array([l[2] for l in self.LAYERS])[self.depth] * rng.uniform(0.8, 1.25, n) * scale
        self.sway = (self.depth + 1) * 0.22 * scale
        self.phase = rng.uniform(0, 2 * np.pi, n)
        self.sprites = [self._sprite(r, b) for r, b, _ in self.LAYERS]
        self.k = 0

    @staticmethod
    def _sprite(radius, bright):
        r = int(math.ceil(radius))
        yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
        s = np.clip(1.0 - np.hypot(xx, yy) / (radius + 0.6), 0, 1) ** 1.3 * bright * 255
        return (s[..., None] * np.array([0.9, 0.95, 1.0])).astype(np.float32)

    def step(self, wind=0.0):
        self.k += 1
        self.y += self.vy
        self.x += np.sin(self.k * 0.04 + self.phase) * self.sway + wind
        gone = self.y > H + 3
        if gone.any():
            self.y[gone] = -3
            self.x[gone] = self.rng.uniform(0, W, int(gone.sum()))
        self.x %= W

    def draw(self, f):
        for d, x, y in zip(self.depth, self.x.astype(int), self.y.astype(int)):
            add_sprite(f, self.sprites[d], x, y)


def add_sprite(f, s, cx, cy, gain=1.0):
    """Add sprite s (centred on cx, cy) onto frame f, clipped to the frame."""
    r = s.shape[0] // 2
    x0, y0 = cx - r, cy - r
    x1, y1 = x0 + s.shape[1], y0 + s.shape[0]
    if x1 <= 0 or y1 <= 0 or x0 >= f.shape[1] or y0 >= f.shape[0]:
        return
    a0, b0 = max(x0, 0), max(y0, 0)
    a1, b1 = min(x1, f.shape[1]), min(y1, f.shape[0])
    f[b0:b1, a0:a1] += s[b0 - y0:b1 - y0, a0 - x0:a1 - x0] * gain
