"""Winter night: aurora curtains over a snowy pine treeline, with stars, a moon and falling snow.
The case LEDs carry the curtains' colours across the sky, left to right, and catch shooting stars."""
import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from common import FPS, LED_COUNT, H, W, Snow, finish, phase, vgradient

SKY_H = 280   # rows the aurora is computed for (the land covers the bottom of it)
# LED colours: the brightest light along each curtain's lower edge, tinted greener (the screen's
# green has a lot of blue in it, which looks teal on LEDs), plus the glow of the tops in violet-pink.
LED_LOW = np.arange(100, 172, 3, dtype=np.float32)[:, None]    # rows the lower edges move through
LED_HIGH = np.arange(40, 110, 3, dtype=np.float32)[:, None]    # rows where the curtains fade out upwards
EDGE_TINT = np.array([0.9, 1.0, 0.42], np.float32)
TOP_TINT = np.array([1.5, 0.3, 1.0], np.float32)
LED_NIGHT = np.array([0.0, 0.012, 0.045], np.float32)          # a faint night blue under the colours

CURTAINS = (
    # lower-edge y, wave amplitudes / wavenumbers (rad/px) / speeds (rad/s), curtain height (px),
    # ray pattern (k, speed, warp k, warp speed), colour at the edge and at the top, strength
    dict(base=140, a=(16, 8), k=(0.021, 0.057), w=(0.32, -0.55), height=62, rays=(0.11, 0.9, 0.031, 0.25),
         lo=(40, 255, 140), hi=(140, 60, 255), strength=0.95),
    dict(base=98, a=(12, 6), k=(0.016, 0.043), w=(-0.22, 0.4), height=46, rays=(0.15, -0.7, 0.024, -0.2),
         lo=(30, 210, 190), hi=(210, 70, 200), strength=0.55),
)


class Aurora:
    period = 1.0 / FPS

    def __init__(self):
        rnd = random.Random(7)
        self.k = 0
        self.sky = self._sky()
        rgb, alpha, ground = self._land(rnd)
        self.l0 = int(np.argmax(alpha.max(axis=1) > 0))        # first row the land touches
        self.g0 = int(np.argmax(ground.max(axis=1) > 0))       # first row of the snow field
        self.land_premul = (rgb * alpha[..., None])[self.l0:]
        self.land_inv = (1.0 - alpha[..., None])[self.l0:]
        self.ground = ground[self.g0:, :, None]
        self.aur = None
        rng = np.random.default_rng(3)
        n = 110
        self.sx, self.sy = rng.integers(0, W, n), rng.integers(0, 236, n)
        self.sb = rng.uniform(50, 230, n).astype(np.float32)
        self.sp, self.sph = rng.uniform(0.8, 3.0, n), rng.uniform(0, 2 * np.pi, n)
        self.snow = Snow(70, seed=11)
        self.meteor = None
        self.hx = (np.arange(W // 2, dtype=np.float32) * 2 + 1)[None, :]   # half-resolution sample grid
        self.hy = (np.arange(SKY_H // 2, dtype=np.float32) * 2 + 1)[:, None]
        self.led_x = np.linspace(4, W - 4, LED_COUNT, dtype=np.float32)[None, :]

    @staticmethod
    def _sky():
        f = vgradient([(0, (2, 4, 14)), (150, (5, 12, 32)), (270, (16, 32, 62)), (H, (16, 32, 62))])
        m = Image.new("L", (W, H), 0)
        d = ImageDraw.Draw(m)
        cx, cy, r = 198, 40, 11
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
        glow = np.asarray(m.filter(ImageFilter.GaussianBlur(14)), np.float32)[..., None] / 255.0
        d.ellipse((cx - r + 6, cy - r - 4, cx + r + 6, cy + r - 4), fill=0)   # bite out a crescent
        moon = np.asarray(m.filter(ImageFilter.GaussianBlur(0.6)), np.float32)[..., None] / 255.0
        f += glow * np.array([70, 74, 90], np.float32)
        return f * (1 - moon) + moon * np.array([240, 236, 212], np.float32)

    @staticmethod
    def _pine(d, cx, base, height, width, body, snow):
        tiers = max(3, int(height / 13))
        step = height / (tiers + 0.8)
        tw = max(1.0, width * 0.06)
        d.rectangle((cx - tw, base - step * 0.6, cx + tw, base), fill=body)
        for k in range(tiers):
            yb = base - step * 0.5 - k * step
            yt = yb - step * 1.9
            hw = width / 2 * (1 - k / (tiers + 0.4))
            d.polygon([(cx - hw, yb), (cx + hw, yb), (cx, yt)], fill=snow)                    # snow on the boughs
            d.polygon([(cx - hw * 0.9, yb + 1), (cx + hw * 0.9, yb + 1), (cx, yt + 3)], fill=body)

    @staticmethod
    def _mountains():
        """Distant range with snowy peaks: (rgb, alpha) arrays."""
        peaks = ((8, 186, 0.55), (52, 172, 0.6), (98, 192, 0.5), (146, 168, 0.62), (196, 184, 0.55), (236, 175, 0.6))
        xs = np.arange(W, dtype=np.float32)
        smooth = np.min([py + s * np.abs(xs - px) for px, py, s in peaks], axis=0)
        ridge = np.minimum(smooth + 1.2 * np.sin(xs * 0.55) + 1.0 * np.sin(xs * 0.23 + 1), 236)
        ys = np.arange(H, dtype=np.float32)[:, None]
        depth = ys - ridge[None, :]
        alpha = np.clip(depth + 0.5, 0, 1)
        snow = np.clip(1 - depth / 20, 0, 1) * np.clip((205 - ridge[None, :]) / 22, 0.15, 1)  # caps on the higher peaks
        # Faces sloping down to the right are in shadow; the effect fades out below the ridge.
        shade = 1 - 0.3 * (np.gradient(smooth)[None, :] > 0) * np.exp(-np.maximum(depth, 0) / 14)
        rock, cap = np.array([14, 22, 40], np.float32), np.array([96, 112, 146], np.float32)
        rgb = (rock * (1 - snow[..., None]) + cap * snow[..., None]) * shade[..., None]
        return rgb, alpha

    def _land(self, rnd):
        far = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        df = ImageDraw.Draw(far)
        x = -6.0
        while x < W + 6:
            h = rnd.uniform(16, 34)
            self._pine(df, x, 274, h, h * 0.55, (12, 22, 40, 255), (64, 82, 116, 255))
            x += rnd.uniform(7, 13)
        gm = Image.new("L", (W, H), 0)
        pts = [(x, 268 + 4 * math.sin(x / 31.0) + 3 * math.sin(x / 13.0 + 1)) for x in range(0, W + 1, 4)]
        ImageDraw.Draw(gm).polygon(pts + [(W, H), (0, H)], fill=255)
        near = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dn = ImageDraw.Draw(near)
        for cx, h in ((14, 92), (44, 64), (170, 46), (198, 78), (230, 104)):
            self._pine(dn, cx, 302 + rnd.uniform(-3, 3), h, h * 0.5, (4, 9, 16, 255), (176, 192, 224, 255))

        g = np.asarray(gm, np.float32) / 255.0
        rgb, alpha = self._mountains()
        fa = np.asarray(far, np.float32)
        a = fa[..., 3] / 255.0
        rgb = rgb * (1 - a[..., None]) + fa[..., :3] * a[..., None]
        alpha = np.maximum(alpha, a)
        grad = vgradient([(262, (150, 168, 206)), (H, (52, 64, 98))])
        rgb = rgb * (1 - g[..., None]) + grad * g[..., None]
        alpha = np.maximum(alpha, g)
        na = np.asarray(near, np.float32)
        a = na[..., 3] / 255.0
        rgb = rgb * (1 - a[..., None]) + na[..., :3] * a[..., None]
        alpha = np.maximum(alpha, a)
        return rgb, alpha, g * (1 - a)      # visible snow field, which picks up the aurora's glow

    def _aurora(self, t, x=None, y=None):
        """Curtain light (RGB, 0..~255) at columns x (shape (1, w)) and rows y (shape (h, 1));
        the default is the half-resolution sky grid."""
        x = self.hx if x is None else x
        y = self.hy if y is None else y
        out = np.zeros((y.shape[0], x.shape[1], 3), np.float32)
        for c in CURTAINS:
            (a1, a2), (k1, k2), (w1, w2) = c["a"], c["k"], c["w"]
            edge = c["base"] + a1 * np.sin(k1 * x + phase(w1, t)) + a2 * np.sin(k2 * x + phase(w2, t, 1.3))
            rk, rw, wk, ww = c["rays"]
            rays = 0.5 + 0.5 * np.sin(rk * x + phase(rw, t) + 2.4 * np.sin(wk * x + phase(ww, t)))
            sweep = 0.45 + 0.55 * (0.5 + 0.5 * np.sin(0.013 * x + phase(-0.35, t, c["base"])))
            d = edge - y                                            # > 0 above the lower edge
            below = np.minimum(d, 0)    # sharp lower edge plus a faint glow that spills under it
            shape = np.exp(-np.maximum(d, 0) / c["height"]) * (0.75 * np.exp(below / 2.5) + 0.25 * np.exp(below / 30))
            inten = shape * (0.35 + 0.65 * rays) * sweep * c["strength"]
            mix = np.clip(d / (c["height"] * 1.5), 0, 1)[..., None]
            col = np.array(c["lo"], np.float32) * (1 - mix) + np.array(c["hi"], np.float32) * mix
            out += inten[..., None] * col
        return out    # frame() scales the half-resolution grid up while adding it

    def _meteor(self, f):
        m = self.meteor
        if m is None:
            if random.random() >= 1.0 / (FPS * 14):
                return
            self.meteor = m = {"x": random.uniform(40, 200), "y": random.uniform(8, 70),
                               "vx": random.choice((-1, 1)) * random.uniform(4.5, 6.5),
                               "vy": random.uniform(1.6, 2.6), "life": int(FPS * 0.7), "age": 0}
        m["x"] += m["vx"]
        m["y"] += m["vy"]
        m["age"] += 1
        fade = 1 - m["age"] / m["life"]
        tint = np.array([0.9, 0.95, 1.0], np.float32)
        for j in range(14):
            px, py = int(m["x"] - m["vx"] * j * 0.35), int(m["y"] - m["vy"] * j * 0.35)
            if 0 <= px < W and 0 <= py < 230:
                f[py, px] += 255 * fade * (1 - j / 14) * tint
        if m["age"] >= m["life"] or not 0 <= m["x"] < W:
            self.meteor = None

    def leds(self, t):
        """LED i shows the sky column i/34 of the way across."""
        low = self._aurora(t, self.led_x, LED_LOW).max(axis=0)                # (LED_COUNT, 3)
        high = self._aurora(t, self.led_x, LED_HIGH).mean(axis=0)
        rgb = (np.clip(low * EDGE_TINT / 230, 0, 1) ** 2.2
               + 0.75 * np.clip(high * TOP_TINT / 120, 0, 1) ** 2.2 + LED_NIGHT)
        m = self.meteor
        if m is not None:                       # the shooting star streaks across the LEDs too
            head = m["x"] / W * (LED_COUNT - 1)
            d = (np.arange(LED_COUNT) - head) * (1 if m["vx"] > 0 else -1)   # > 0 is ahead of the head
            streak = np.where(d > 0, np.exp(-d * 2.5), np.exp(d / 2.0))
            rgb = rgb + (1 - m["age"] / m["life"]) * streak[:, None] * np.array([0.85, 0.9, 1.0], np.float32)
        return rgb

    def frame(self, t):
        self.k += 1
        f = self.sky.copy()
        tw = self.sb * (0.6 + 0.4 * np.sin(t * self.sp + self.sph))
        f[self.sy, self.sx] += tw[:, None] * np.array([0.85, 0.9, 1.0], np.float32)
        if self.aur is None or self.k % 2:          # the curtains move slowly; every other frame is plenty
            self.aur = self._aurora(t)
        sky = f[:SKY_H].reshape(SKY_H // 2, 2, W // 2, 2, 3)   # a view, so += upscales 2x in place
        sky += self.aur[:, None, :, None, :]
        self._meteor(f)
        f[self.l0:] = f[self.l0:] * self.land_inv + self.land_premul
        f[self.g0:] += self.ground * (self.aur[55:100].mean(axis=(0, 1)) * 0.5)
        self.snow.step()
        self.snow.draw(f)
        return finish(f)
