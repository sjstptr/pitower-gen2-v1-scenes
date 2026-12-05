"""Sparks, flashes, shock rings, rail beams, floating score text and screen shake."""
import math

import pygame

from . import font
from .const import H, TAU, W, rng

ADD = pygame.BLEND_ADD


class FX:
    def __init__(self, art, max_sparks=320):
        self.art = art
        self.max_sparks = max_sparks
        self.sparks = []    # [x, y, vx, vy, life, max, glow_name, size, drag]
        self.flashes = []   # [x, y, r, life, max, glow_name]
        self.rings = []     # [x, y, r, vr, life, max, (r, g, b)]
        self.texts = []     # [x, y, text, life, colour]
        self.beams = []     # [x0, y0, x1, y1, life, max, width, (r, g, b)]
        self.shake = 0.0
        self.events = []    # (kind, x, strength) for the LEDs

    def clear(self):
        self.sparks.clear(); self.flashes.clear(); self.rings.clear(); self.texts.clear(); self.beams.clear()

    # ------------------------------------------------------------ spawners
    def sparks_at(self, x, y, n, speed=2.5, color="orange", life=(14, 30), size=2, spread=TAU, angle=0.0, drag=0.92):
        room = self.max_sparks - len(self.sparks)
        for _ in range(min(n, room)):
            a = angle + rng.uniform(-spread / 2, spread / 2)
            v = speed * rng.uniform(0.3, 1.0)
            lf = rng.randint(*life)
            self.sparks.append([x, y, math.cos(a) * v, math.sin(a) * v, lf, lf, color, size, drag])

    def flash(self, x, y, r, color="white", life=8):
        self.flashes.append([x, y, r, life, life, color])

    def ring(self, x, y, r0=4, vr=2.0, life=16, color=(255, 200, 120)):
        self.rings.append([x, y, r0, vr, life, life, color])

    def text(self, x, y, s, color=(255, 255, 255), life=40):
        self.texts.append([x, y, s, life, color])

    def beam(self, x0, y0, x1, y1, width=3, color=(200, 160, 255), life=9):
        self.beams.append([x0, y0, x1, y1, life, life, width, color])

    def explode(self, x, y, size=1.0, color="orange", led=True):
        """size 1 = small enemy, 2 = medium, 4 = large, 8 = boss."""
        n = int(8 + 10 * size)
        self.sparks_at(x, y, n, speed=1.6 + 0.8 * size, color=color, life=(10, int(18 + 6 * size)))
        self.sparks_at(x, y, n // 2, speed=1.0 + 0.5 * size, color="white", life=(6, 14))
        self.flash(x, y, int(6 + 5 * size), "white" if size < 3 else color, life=int(6 + 2 * size))
        self.flash(x, y, int(10 + 7 * size), color, life=int(10 + 3 * size))
        if size >= 2:
            self.ring(x, y, 4, 1.2 + 0.5 * size, int(12 + 3 * size), (255, 210, 140))
        if size >= 3:
            self.shake = max(self.shake, 2 + size * 0.8)
        if led:
            self.events.append(("boom", x, min(1.0, 0.25 + size * 0.15)))

    # ------------------------------------------------------------ update / draw
    def update(self):
        keep = []
        for p in self.sparks:
            p[0] += p[2]; p[1] += p[3]
            p[2] *= p[8]; p[3] *= p[8]
            p[4] -= 1
            if p[4] > 0:
                keep.append(p)
        self.sparks = keep
        self.flashes = [f for f in self.flashes if self._dec(f, 3)]
        for r in self.rings:
            r[2] += r[3]
            r[3] *= 0.96
        self.rings = [r for r in self.rings if self._dec(r, 4)]
        for t in self.texts:
            t[1] -= 0.4
        self.texts = [t for t in self.texts if self._dec(t, 3)]
        self.beams = [b for b in self.beams if self._dec(b, 4)]
        if self.shake > 0:
            self.shake = max(0.0, self.shake * 0.88 - 0.05)

    @staticmethod
    def _dec(item, i):
        item[i] -= 1
        return item[i] > 0

    def draw(self, surf):
        glows = self.art.glows
        for b in self.beams:
            k = b[4] / b[5]
            w = max(1, int(b[6] * (0.4 + 0.6 * k)))
            col = tuple(int(c * k) for c in b[7])
            pygame.draw.line(surf, col, (b[0], b[1]), (b[2], b[3]), w + 4)
            pygame.draw.line(surf, tuple(min(255, int(c * 0.5 + 200 * k)) for c in b[7]), (b[0], b[1]), (b[2], b[3]), w)
        for f in self.flashes:
            k = f[3] / f[4]
            r = max(2, int(f[2] * (0.4 + 0.6 * k)))
            g = self.art.glow_for(f[5], r)
            gw = g.get_width() // 2
            surf.blit(g, (int(f[0]) - gw, int(f[1]) - gw), special_flags=ADD)
        for p in self.sparks:
            k = p[4] / p[5]
            r = 2 if k < 0.5 or p[7] < 3 else 3
            g = glows[(p[6], r)]
            surf.blit(g, (int(p[0]) - r, int(p[1]) - r), special_flags=ADD)
        for r in self.rings:
            k = r[4] / r[5]
            col = tuple(int(c * k) for c in r[6])
            if r[2] > 1:
                pygame.draw.circle(surf, col, (int(r[0]), int(r[1])), int(r[2]), 1 if k < 0.5 else 2)

    def draw_texts(self, surf):
        for t in self.texts:
            if t[3] > 10 or t[3] % 2:
                font.draw(surf, t[2], int(t[0]), int(t[1]), t[4], align="center")

    def offset(self, enabled=True):
        if not enabled or self.shake < 0.3:
            return 0, 0
        s = self.shake
        return int(rng.uniform(-s, s)), int(rng.uniform(-s, s))
