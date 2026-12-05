"""A full-spectrum colour swirl. The case LEDs show the colours on a ring round its centre."""
import math

import numpy as np

from common import FPS, H, LED_COUNT, W, finish, phase

TAU = 2 * math.pi
SCALE = 1 / 160          # half the screen height is one unit
LED_RING = 100           # radius (px) of the circle the LEDs take their colours from


def smooth_hsv(h, s, v):
    """HSV to RGB in 0..1, with the corners of the hue hexagon rounded off so there's no banding."""
    k = np.mod(h[..., None] * 6 + np.array([5, 3, 1], np.float32), 6)
    c = np.clip(np.minimum(k, 4 - k), 0, 1)
    c = c * c * (3 - 2 * c)
    return v[..., None] * (1 - s[..., None] * c)


def field(x, y, t):
    """RGB in 0..1 (float32, shape (..., 3)) at pixel positions x, y at time t (seconds)."""
    u = (np.asarray(x, np.float32) - W / 2) * SCALE
    v = (np.asarray(y, np.float32) - H / 2) * SCALE
    # Two passes of domain warping make the spiral flow like a liquid instead of turning rigidly.
    u1 = u + 0.20 * np.sin(2.3 * v + phase(0.41, t)) + 0.09 * np.sin(4.1 * v + phase(-0.67, t, 1.0))
    v1 = v + 0.20 * np.sin(2.1 * u1 + phase(-0.37, t, 2.0)) + 0.09 * np.sin(3.9 * u1 + phase(0.59, t, 3.0))
    r = np.hypot(u1, v1)
    a = np.arctan2(v1, u1)
    twist = 2.2 + 1.0 * math.sin(phase(0.13, t))           # the spiral slowly winds up and unwinds
    # Hue runs once round the colour wheel per turn and winds outwards; the whole wheel rotates.
    hue = a / TAU + 0.6 * twist * r - math.fmod(0.06 * t, 1.0)
    # Three brighter spiral arms sweep round faster than the colours do.
    arms = 0.5 + 0.5 * np.cos(3 * a - 3.0 * twist * r + phase(0.8, t))
    val = 0.58 + 0.42 * arms * arms
    core = np.exp(-(r / 0.2) ** 2)                         # a soft white-hot centre with a wide glow
    glow = np.exp(-r / 0.35)
    sat = 1 - 0.9 * core
    val = np.minimum(1.0, val + 0.45 * glow)
    return smooth_hsv(hue, sat, val)


def upscale2(a):
    """Double an (h, w, 3) image in both directions with linear interpolation."""
    h, w = a.shape[:2]
    row = np.empty((h, 2 * w, 3), np.float32)
    row[:, 0::2] = a
    row[:, 1:-1:2] = (a[:, :-1] + a[:, 1:]) * 0.5
    row[:, -1] = a[:, -1]
    out = np.empty((2 * h, 2 * w, 3), np.float32)
    out[0::2] = row
    out[1:-1:2] = (row[:-1] + row[1:]) * 0.5
    out[-1] = row[-1]
    return out


class Swirl:
    period = 1.0 / FPS

    def __init__(self):
        ys, xs = np.mgrid[0:H:2, 0:W:2]          # the field is smooth, so half resolution is plenty
        self.x, self.y = xs.astype(np.float32), ys.astype(np.float32)
        ang = np.arange(LED_COUNT) / LED_COUNT * TAU
        self.led_x, self.led_y = W / 2 + LED_RING * np.sin(ang), H / 2 - LED_RING * np.cos(ang)

    def frame(self, t):
        return finish(upscale2(field(self.x, self.y, t) * 255))

    def leds(self, t):
        return field(self.led_x, self.led_y, t) ** 2.0     # LEDs are linear; square to look like the screen
