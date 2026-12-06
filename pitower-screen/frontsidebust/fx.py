"""Particles and flashes: explosions, smoke, sparks, debris, shell casings, score pops, screen shake.

Positions are world pixels; draw() takes the camera.
"""
import math
import random

from overclock import font
from .art import Booms, flash_star, smoke_puff

MAX_PARTS = 420


class Fx:
    def __init__(self):
        self.booms = Booms()
        self.anims = []        # [x, y, frames, i, every, tick]
        self.parts = []        # [x, y, vx, vy, life, max, kind, col, size, grav]
        self.pops = []         # [x, y, surf, life]
        self.puffs = {r: smoke_puff(r) for r in (2, 3, 4, 6)}
        self.dark = {r: smoke_puff(r, (64, 60, 66)) for r in (3, 4, 6)}
        self.stars = {r: flash_star(r) for r in (3, 5, 8)}
        self.shake = 0.0
        self.flash = self.flash_n = 0
        self.flash_col = self.flash_base = (255, 255, 255)
        self.rng = random.Random(3)

    # ------------------------------------------------------------ spawning
    def boom(self, x, y, size="m", smoke=True, debris=0, col=(110, 100, 90)):
        frames = self.booms.get(size)[self.rng.randrange(3)]
        self.anims.append([x, y, frames, 0, 2 if size != "s" else 1, 0])
        k = {"s": 0.5, "m": 1.0, "l": 1.8, "xl": 2.8}[size]
        self.shake = max(self.shake, {"s": 0.6, "m": 1.6, "l": 3.0, "xl": 5.0}[size])
        if smoke:
            for _ in range(int(3 * k) + 1):
                self.part(x + self.rng.uniform(-6, 6) * k, y + self.rng.uniform(-6, 2) * k, self.rng.uniform(-0.3, 0.3),
                          self.rng.uniform(-0.7, -0.2), self.rng.randint(30, 60), "smoke", None,
                          self.rng.choice((3, 4, 6)))
        for _ in range(int(6 * k)):
            a = self.rng.uniform(0, math.tau)
            v = self.rng.uniform(1.0, 3.2) * (0.7 + k * 0.3)
            self.part(x, y, math.cos(a) * v, math.sin(a) * v - 1.0, self.rng.randint(10, 24), "spark",
                      self.rng.choice(((255, 240, 160), (255, 180, 70), (255, 255, 255))), 1, 0.08)
        for _ in range(debris):
            self.debris(x, y, col)

    def debris(self, x, y, col, v=3.0):
        a = self.rng.uniform(math.pi * 1.1, math.pi * 1.9)
        s = self.rng.uniform(1.0, v)
        self.part(x, y, math.cos(a) * s, math.sin(a) * s - 1.2, self.rng.randint(40, 80), "chunk", col,
                  self.rng.choice((2, 2, 3)), 0.16)

    def sparks(self, x, y, n=4, col=(255, 230, 140), v=2.0, up=False):
        for _ in range(n):
            a = self.rng.uniform(math.pi * 1.0, math.pi * 2.0) if up else self.rng.uniform(0, math.tau)
            s = self.rng.uniform(0.5, v)
            self.part(x, y, math.cos(a) * s, math.sin(a) * s, self.rng.randint(6, 16), "spark", col, 1, 0.06)

    def casing(self, x, y, facing):
        self.part(x, y, -facing * self.rng.uniform(0.5, 1.4), self.rng.uniform(-2.2, -1.2), 34, "casing",
                  (230, 190, 80), 1, 0.2)

    def smoke(self, x, y, n=1, dark=False, vy=-0.5):
        for _ in range(n):
            self.part(x + self.rng.uniform(-2, 2), y, self.rng.uniform(-0.2, 0.2), vy * self.rng.uniform(0.6, 1.2),
                      self.rng.randint(20, 40), "dsmoke" if dark else "smoke", None, self.rng.choice((2, 3, 4)))

    def muzzle(self, x, y, size=3):
        self.part(x, y, 0, 0, 3, "star", None, size, 0)

    def splash(self, x, y, col=(120, 220, 255), n=8):
        for _ in range(n):
            self.part(x + self.rng.uniform(-4, 4), y, self.rng.uniform(-1, 1), self.rng.uniform(-3, -1.2),
                      self.rng.randint(14, 26), "drop", col, 1, 0.18)

    def part(self, x, y, vx, vy, life, kind, col, size, grav=0.0):
        if len(self.parts) >= MAX_PARTS:
            if kind in ("smoke", "dsmoke", "spark"):
                return
            self.parts.pop(0)
        self.parts.append([x, y, vx, vy, life, life, kind, col, size, grav])

    def pop(self, x, y, text, col=(255, 255, 255), life=50, scale=1):
        self.pops.append([x, y, font.render(text, col, scale, font="tiny" if scale == 0 else "big"), life])

    def shake_by(self, a):
        self.shake = max(self.shake, a)

    def screen_flash(self, n=4, col=(255, 255, 255)):
        self.flash, self.flash_n, self.flash_base = n, n, col
        self.flash_col = col

    def flash_now(self):
        """The colour to add to the screen this frame: it fades, and never quite whites everything out."""
        k = 0.75 * self.flash / max(1, self.flash_n)
        return tuple(int(c * k) for c in self.flash_base)

    # ------------------------------------------------------------ running
    def update(self, ground=None):
        for a in self.anims:
            a[5] += 1
            if a[5] >= a[4]:
                a[5] = 0
                a[3] += 1
        self.anims = [a for a in self.anims if a[3] < len(a[2])]
        keep = []
        for p in self.parts:
            p[0] += p[2]
            p[1] += p[3]
            p[3] += p[9]
            p[4] -= 1
            if p[6] in ("smoke", "dsmoke"):
                p[2] *= 0.97
                p[3] *= 0.97
            if p[6] in ("chunk", "casing") and ground is not None:
                g = ground(p[0])
                if g is not None and p[1] > g:
                    p[1] = g
                    p[3] *= -0.35
                    p[2] *= 0.6
            if p[4] > 0:
                keep.append(p)
        self.parts = keep
        for p in self.pops:
            p[1] -= 0.4
            p[3] -= 1
        self.pops = [p for p in self.pops if p[3] > 0]
        self.shake *= 0.86
        if self.shake < 0.2:
            self.shake = 0.0
        if self.flash:
            self.flash -= 1

    def draw_back(self, surf, cx, cy):
        """Smoke, behind the fighting."""
        for x, y, vx, vy, life, mx, kind, col, size, g in self.parts:
            if kind in ("smoke", "dsmoke"):
                s = (self.puffs if kind == "smoke" else self.dark).get(size) or self.puffs[3]
                if life < mx * 0.3 and (life >> 1) & 1:          # alternate frames (the case draws every 2 ticks)
                    continue
                surf.blit(s, (int(x - cx) - size, int(y - cy) - size))

    def draw(self, surf, cx, cy):
        for x, y, frames, i, every, t in self.anims:
            f = frames[i]
            surf.blit(f, (int(x - cx) - f.get_width() // 2, int(y - cy) - f.get_height() // 2))
        for x, y, vx, vy, life, mx, kind, col, size, g in self.parts:
            sx, sy = int(x - cx), int(y - cy)
            if kind == "spark":
                surf.fill(col if life > 3 else (200, 90, 50), (sx, sy, size, size))
            elif kind == "chunk":
                if life > 12 or life & 2:
                    surf.fill(col, (sx, sy, size, size))
                    surf.fill((30, 26, 30), (sx, sy + size - 1, size, 1))
            elif kind == "casing":
                if life > 8 or life & 2:
                    surf.fill(col, (sx, sy, 2, 1))
            elif kind == "star":
                s = self.stars.get(size) or self.stars[3]
                surf.blit(s, (sx - size, sy - size))
            elif kind == "drop":
                surf.fill(col, (sx, sy, 1, 2))
        for x, y, s, life in self.pops:
            if life > 10 or life & 2:
                surf.blit(s, (int(x - cx) - s.get_width() // 2, int(y - cy)))

    def offset(self):
        if self.shake <= 0:
            return 0, 0
        return (int(round(self.rng.uniform(-1, 1) * self.shake)), int(round(self.rng.uniform(-1, 1) * self.shake)))
