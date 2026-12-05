"""Effects in 3D: shattering wireframe debris, spark streaks, shockwave rings, beams and score pop-ups.

Positions are relative to the camera like everything else. Loose effects are left behind by the tunnel
(they drift towards the camera at the tunnel's speed), so explosions stream past as you fly on.
"""
import math

import pygame

from overclock import font
from .const import NEAR, V, ZCLIP, fog, rng, scale_rgb
from .models import rot
from .render import line3, transform

COLS = {
    "orange": [(255, 240, 200), (255, 190, 80), (255, 120, 40), (200, 50, 20)],
    "cyan": [(230, 255, 255), (120, 230, 255), (40, 150, 255), (20, 60, 160)],
    "pink": [(255, 230, 250), (255, 120, 220), (230, 50, 170), (120, 20, 90)],
    "green": [(230, 255, 230), (120, 255, 160), (40, 200, 90), (10, 90, 40)],
    "white": [(255, 255, 255), (220, 230, 255), (160, 170, 220), (80, 90, 140)],
    "red": [(255, 230, 220), (255, 110, 90), (230, 40, 40), (110, 10, 20)],
    "gold": [(255, 255, 220), (255, 230, 120), (255, 190, 40), (150, 90, 10)],
    "violet": [(250, 240, 255), (210, 170, 255), (150, 90, 255), (70, 30, 150)],
}


def ramp(name, k):
    c = COLS.get(name, COLS["orange"])
    i = min(3, int((1 - k) * 4))
    return c[i]


class FX:
    def __init__(self, max_sparks=260, max_debris=120):
        self.max_sparks, self.max_debris = max_sparks, max_debris
        self.sparks = []      # [x, y, z, vx, vy, vz, life, max, colour name]
        self.debris = []      # [cx, cy, cz, hx, hy, hz, vx, vy, vz, R, life, max, colour]
        self.rings = []       # [x, y, z, r, vr, life, max, colour, vz]
        self.texts = []       # [x, y, z, text, colour, life, max, rise]
        self.beams = []       # [points, colour, width, life, max]
        self.flash = None     # [colour, life, max]
        self.shake = 0.0
        self.events = []      # for the case LEDs: (kind, screen x 0..1, strength)

    def clear(self):
        self.sparks.clear()
        self.debris.clear()
        self.rings.clear()
        self.beams.clear()

    # ------------------------------------------------------------ makers
    def sparks_at(self, x, y, z, n, speed=0.35, color="orange", life=(14, 30), vz=0.0):
        room = self.max_sparks - len(self.sparks)
        for _ in range(min(n, max(0, room))):
            a = rng.uniform(0, math.tau)
            b = rng.uniform(-1, 1)
            s = speed * rng.uniform(0.3, 1.0)
            c = math.sqrt(1 - b * b)
            L = rng.randint(*life)
            self.sparks.append([x, y, z, math.cos(a) * c * s, math.sin(a) * c * s, b * s + vz, L, L, color])

    def shatter(self, mesh, x, y, z, R, sc, color, speed=0.25, vz=0.0, life=(30, 55)):
        pts = transform(mesh, x, y, z, R, sc)
        room = self.max_debris - len(self.debris)
        edges = mesh.e if len(mesh.e) <= room else rng.sample(mesh.e, max(0, room))
        for i, j, _ in edges:
            p, q = pts[i], pts[j]
            cx, cy, cz = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2, (p[2] + q[2]) / 2
            dx, dy, dz = cx - x, cy - y, cz - z
            d = math.sqrt(dx * dx + dy * dy + dz * dz) or 1.0
            s = speed * rng.uniform(0.5, 1.4)
            L = rng.randint(*life)
            spin = rot(rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25))
            self.debris.append([cx, cy, cz, (q[0] - p[0]) / 2, (q[1] - p[1]) / 2, (q[2] - p[2]) / 2,
                                dx / d * s + rng.uniform(-0.05, 0.05), dy / d * s + rng.uniform(-0.05, 0.05),
                                dz / d * s * 0.6 + vz, spin, L, L, color])

    def ring(self, x, y, z, r0=0.5, vr=0.35, life=18, color="orange", vz=0.0):
        self.rings.append([x, y, z, r0, vr, life, life, color, vz])

    def text(self, x, y, z, s, color=(255, 255, 255), life=40):
        self.texts.append([x, y, z, s, color, life, life, 0.0])

    def beam(self, points, color, width=2.0, life=10):
        self.beams.append([points, color, width, life, life])

    def flash_screen(self, color, life=10):
        self.flash = [color, life, life]

    def explode(self, mesh, x, y, z, R, sc, color, cname="orange", size=1.0, vz=0.0, led_x=0.5):
        self.shatter(mesh, x, y, z, R, sc, color, speed=0.18 + 0.12 * size, vz=vz)
        self.sparks_at(x, y, z, int(14 * size), 0.35 * size, cname, vz=vz)
        self.ring(x, y, z, 0.4 * sc, 0.3 * size, 16, cname, vz=vz)
        self.shake = max(self.shake, 2.0 * size)
        self.events.append(("boom", led_x, min(1.0, 0.35 * size)))

    # ------------------------------------------------------------ update and draw
    def update(self, speed=V):
        keep = []
        for p in self.sparks:
            p[0] += p[3]
            p[1] += p[4]
            p[2] += p[5] - speed
            p[3] *= 0.94
            p[4] *= 0.94
            p[5] *= 0.94
            p[6] -= 1
            if p[6] > 0 and p[2] > ZCLIP:
                keep.append(p)
        self.sparks = keep
        keep = []
        for d in self.debris:
            d[0] += d[6]
            d[1] += d[7]
            d[2] += d[8] - speed
            d[6] *= 0.97
            d[7] *= 0.97
            (a, b, c), (e, f, g), (h, i, j) = d[9]
            hx, hy, hz = d[3], d[4], d[5]
            d[3], d[4], d[5] = a * hx + b * hy + c * hz, e * hx + f * hy + g * hz, h * hx + i * hy + j * hz
            d[10] -= 1
            if d[10] > 0 and d[2] > ZCLIP:
                keep.append(d)
        self.debris = keep
        keep = []
        for r in self.rings:
            r[3] += r[4]
            r[4] *= 0.93
            r[2] += r[8] - speed * 0.5
            r[5] -= 1
            if r[5] > 0 and r[2] > ZCLIP:
                keep.append(r)
        self.rings = keep
        keep = []
        for t in self.texts:
            t[5] -= 1
            t[7] += 0.4
            t[2] -= speed * 0.3
            if t[5] > 0 and t[2] > NEAR:
                keep.append(t)
        self.texts = keep
        self.beams = [b for b in self.beams if b.__setitem__(3, b[3] - 1) or b[3] > 0]
        if self.flash:
            self.flash[1] -= 1
            if self.flash[1] <= 0:
                self.flash = None
        self.shake *= 0.85
        if self.shake < 0.2:
            self.shake = 0.0

    def draw(self, surf, cam):
        S = cam.S
        line = pygame.draw.line
        for p in self.sparks:
            if p[2] < ZCLIP + 0.5:
                continue
            k = p[6] / p[7]
            col = scale_rgb(ramp(p[8], k), fog(p[2]))
            a = cam.p(p[0], p[1], p[2])
            bz = max(ZCLIP, p[2] - p[5] * 2.5 + 1.0)
            b = cam.p(p[0] - p[3] * 2.5, p[1] - p[4] * 2.5, bz)
            line(surf, col, a, b, max(1, S))
        for d in self.debris:
            k = d[10] / d[11]
            col = scale_rgb(d[12], fog(d[2]) * (0.35 + 0.65 * k))
            line3(surf, cam, col, (d[0] - d[3], d[1] - d[4], d[2] - d[5]), (d[0] + d[3], d[1] + d[4], d[2] + d[5]),
                  max(1, S))
        for r in self.rings:
            if r[2] < ZCLIP + 0.5:
                continue
            k = r[5] / r[6]
            col = scale_rgb(ramp(r[7], k), fog(r[2]) * k)
            cx, cy = cam.p(r[0], r[1], r[2])
            rad = r[3] * cam.k(r[2])
            if rad > 1:
                pygame.draw.circle(surf, col, (int(cx), int(cy)), int(rad), max(1, S))
        for pts, col, wk, life, mx in self.beams:
            k = life / mx
            c = scale_rgb(col, 0.4 + 0.6 * k)
            w = max(1, int(S * wk * k + 0.5))
            for a, b in zip(pts, pts[1:]):
                line3(surf, cam, c, a, b, w)

    def draw_texts(self, surf, cam):
        S = cam.S
        for x, y, z, s, col, life, mx, rise in self.texts:
            if z < NEAR + 0.5:
                continue
            sx, sy = cam.p(x, y, z)
            if life < 10 and life % 2:
                continue
            font.draw(surf, s, int(sx), int(sy - rise * S), col, S, align="center")

    def draw_flash(self, surf):
        if not self.flash:
            return
        col, life, mx = self.flash
        k = life / mx
        layer = pygame.Surface(surf.get_size())
        layer.fill(scale_rgb(col, k))
        surf.blit(layer, (0, 0), special_flags=pygame.BLEND_ADD)
