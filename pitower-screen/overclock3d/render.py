"""The 3D look: a perspective camera, wireframe meshes, the tunnel, stars and the neon glow.

Everything is drawn with plain pygame lines and circles (fast in C), into a surface S times the
240x320 logical size. The tunnel's points are projected in one go with numpy.
"""
import math

import numpy as np
import pygame

from .const import (CAM_BACK, CAM_FOLLOW, CAM_UP, CX, CY, F, FAR, H, RING_GAP, RT, W, ZCLIP, ZSTART, fog, rng,
                    scale_rgb)


class Camera:
    def __init__(self, S):
        self.x = self.y = 0.0
        self.roll = 0.0
        self.c, self.s = 1.0, 0.0
        self.bx = self.by = 0.0
        self.zref = ZSTART
        self.zoom = 1.0
        self.shake = (0.0, 0.0)
        self.set_scale(S)

    def set_scale(self, S):
        self.S = S
        self.f = F * S * self.zoom
        self.ox, self.oy = CX * S, CY * S

    def follow(self, px, py, pz, roll=0.0, bend=(0.0, 0.0), zoom=1.0, shake=(0.0, 0.0)):
        self.x = px * CAM_FOLLOW
        self.y = py * CAM_FOLLOW + CAM_UP
        self.zref = pz
        self.roll = roll
        self.c, self.s = math.cos(roll), math.sin(roll)
        self.bx, self.by = bend
        self.zoom = zoom
        self.f = F * self.S * zoom
        self.ox = CX * self.S + shake[0] * self.S
        self.oy = CY * self.S + shake[1] * self.S

    def p(self, x, y, z):
        """Screen position of a point (z must be >= ZCLIP)."""
        if z > self.zref:
            b = z - self.zref
            b *= b
            x += self.bx * b
            y += self.by * b
        dx, dy = x - self.x, y - self.y
        if self.s:
            dx, dy = dx * self.c - dy * self.s, dx * self.s + dy * self.c
        k = self.f / (z + CAM_BACK)
        return (self.ox + dx * k, self.oy - dy * k)

    def k(self, z):
        """Pixels per world unit at depth z."""
        return self.f / max(z + CAM_BACK, 1.0)

    def project_np(self, X, Y, Z):
        b = np.maximum(Z - self.zref, 0.0)
        b = b * b
        dx = X + self.bx * b - self.x
        dy = Y + self.by * b - self.y
        if self.s:
            dx, dy = dx * self.c - dy * self.s, dx * self.s + dy * self.c
        k = self.f / (Z + CAM_BACK)
        return self.ox + dx * k, self.oy - dy * k


def transform(mesh, x, y, z, R, sc):
    (a, b, c), (d, e, f), (g, h, i) = R
    return [(x + sc * (a * u + b * v + c * w), y + sc * (d * u + e * v + f * w), z + sc * (g * u + h * v + i * w))
            for u, v, w in mesh.v]


def draw_edges(surf, cam, pts, edges, cols, width):
    """Draw edges between 3D points, clipped at the near plane. cols: colour per slot."""
    proj = [cam.p(*q) if q[2] >= ZCLIP else None for q in pts]
    line = pygame.draw.line
    for i, j, slot in edges:
        a, b = proj[i], proj[j]
        if a is not None and b is not None:
            line(surf, cols[slot], a, b, width)
        elif a is not None or b is not None:
            p, q = (pts[i], pts[j]) if a is not None else (pts[j], pts[i])
            t = (p[2] - ZCLIP) / (p[2] - q[2])
            m = (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t, ZCLIP)
            line(surf, cols[slot], proj[i] if a is not None else proj[j], cam.p(*m), width)
    return proj


def draw_mesh(surf, cam, mesh, x, y, z, R, sc, col, accent=None, width=None, bright=None):
    if z + mesh.radius * sc < ZCLIP or z - mesh.radius * sc > FAR:
        return None
    k = fog(z) if bright is None else bright
    cols = (scale_rgb(col, k), scale_rgb(accent or col, k))
    if width is None:
        width = line_width(cam, z)
    return draw_edges(surf, cam, transform(mesh, x, y, z, R, sc), mesh.e, cols, width)


def line_width(cam, z):
    S = cam.S
    return max(1, int(S * (2.0 if z < 11 else 1.4 if z < 30 else 1.0)))


def line3(surf, cam, col, p, q, width):
    """A 3D line segment, clipped at the near plane."""
    if p[2] < ZCLIP and q[2] < ZCLIP:
        return
    if p[2] < ZCLIP or q[2] < ZCLIP:
        if p[2] < ZCLIP:
            p, q = q, p
        t = (p[2] - ZCLIP) / (p[2] - q[2])
        q = (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t, ZCLIP)
    pygame.draw.line(surf, col, cam.p(*p), cam.p(*q), width)


def circle3(surf, cam, col, x, y, z, r, n=16, width=1, rot0=0.0):
    """A circle of world radius r in the plane at depth z, as a polygon (so it bends with the tunnel)."""
    if z < ZCLIP:
        return
    pts = [cam.p(x + math.cos(rot0 + a * math.tau / n) * r, y + math.sin(rot0 + a * math.tau / n) * r, z)
           for a in range(n)]
    pygame.draw.lines(surf, col, True, pts, width)


# ------------------------------------------------------------------ tunnel

class Tunnel:
    def __init__(self, spec):
        self.spec = spec
        shape = spec["shape"]
        self.kind = shape[0]
        if self.kind == "poly":
            n = shape[1]
            self.n = n
            self.rot0 = shape[2]
            r = RT / math.cos(math.pi / n) if n < 10 else RT
            self.ang = np.arange(n) * (2 * math.pi / n)
            self.r = r
        self.N = int(FAR // RING_GAP)
        self.pulse = 0.0

    def draw(self, surf, cam, scroll, t, tint=None, dim=1.0):
        sp = self.spec
        phase = scroll % RING_GAP
        zs = np.arange(-2, self.N + 1) * RING_GAP - phase
        zs = zs[zs > ZCLIP + 0.3]
        ring_id = np.floor((scroll + zs) / RING_GAP + 0.5).astype(int)
        ring_col, spoke_col, acc = sp["ring"], sp["spoke"], sp["accent"]
        if tint is not None:
            ring_col, spoke_col = tint, tint
        S = cam.S
        w_near = max(1, int(S * 1.6))
        w_far = max(1, int(S))
        if self.kind == "poly":
            tw = sp["twist"]
            ang = self.ang[None, :] + self.rot0 + (tw * (scroll + zs))[:, None]
            X = np.cos(ang) * self.r
            Y = np.sin(ang) * self.r
            Z = np.repeat(zs[:, None], self.n, axis=1)
            sx, sy = cam.project_np(X, Y, Z)
            P = np.stack([sx, sy], -1).tolist()
            nr = len(zs)
            fogs = [fog(z) * dim for z in zs.tolist()]
            for k in range(nr):
                rid = int(ring_id[k])
                base = acc if (rid % 4 == 0 and tint is None) else ring_col
                pulse = 1.0 + (0.6 * self.pulse if rid % 2 == 0 else 0.0)
                col = scale_rgb(base, fogs[k] * pulse)
                pygame.draw.lines(surf, col, True, P[k], w_near if zs[k] < 30 else w_far)
            step = 1 if self.n <= 8 else 2
            bands = [(0, nr // 3), (nr // 3, 2 * nr // 3), (2 * nr // 3, nr)]
            for lo, hi in bands:
                if hi - lo < 1:
                    continue
                hi = min(nr, hi + 1)
                col = scale_rgb(spoke_col, fogs[(lo + hi - 1) // 2] * 0.9)
                for j in range(0, self.n, step):
                    seg = [P[k][j] for k in range(lo, hi)]
                    if len(seg) > 1:
                        pygame.draw.lines(surf, col, False, seg, w_far)
        else:                                  # floor and ceiling grids (stage 3)
            nr = len(zs)
            fogs = [fog(z) * dim for z in zs.tolist()]
            xs = np.arange(-24, 25, 4.0)
            for yy, kb in ((-9.0, 1.0), (9.0, 0.55)):
                X = np.repeat(xs[None, :], nr, axis=0)
                Y = np.full_like(X, yy)
                Z = np.repeat(zs[:, None], len(xs), axis=1)
                sx, sy = cam.project_np(X, Y, Z)
                P = np.stack([sx, sy], -1).tolist()
                for k in range(nr):
                    rid = int(ring_id[k])
                    base = acc if (rid % 4 == 0 and tint is None) else ring_col
                    pygame.draw.line(surf, scale_rgb(base, fogs[k] * kb), P[k][0], P[k][-1],
                                     w_near if zs[k] < 30 else w_far)
                bands = [(0, nr // 2), (nr // 2, nr)]
                for lo, hi in bands:
                    hi = min(nr, hi + 1)
                    col = scale_rgb(spoke_col, fogs[(lo + hi - 1) // 2] * kb * 0.9)
                    for j in range(len(xs)):
                        seg = [P[k][j] for k in range(lo, hi)]
                        if len(seg) > 1:
                            pygame.draw.lines(surf, col, False, seg, w_far)
        self.pulse *= 0.9


# ------------------------------------------------------------------ backdrop, glow, overlays

class Backdrop:
    def __init__(self, S, seed=5):
        r = np.random.default_rng(seed)
        self.stars = [(float(x), float(y), float(b)) for x, y, b in
                      zip(r.uniform(-40, W + 40, 90), r.uniform(-40, H + 40, 90), r.uniform(0.25, 1.0, 90))]
        self.set_scale(S)

    def set_scale(self, S):
        self.S = S
        self.halo = {}
        self.sun_cache = {}

    def _halo(self, col):
        key = col
        if key not in self.halo:
            S = self.S
            R = int(70 * S)
            s = pygame.Surface((2 * R, 2 * R))
            for i in range(R, 0, -max(1, S)):
                k = (1 - i / R) ** 2.4 * 0.28
                pygame.draw.circle(s, scale_rgb(col, k), (R, R), i)
            self.halo[key] = s
        return self.halo[key]

    def draw(self, surf, cam, col, sun=False, t=0.0):
        S = self.S
        surf.fill((2, 3, 10))
        vx, vy = cam.p(0.0, 0.0, FAR)
        px, py = -cam.x * 2.5, cam.y * 2.5
        for x, y, b in self.stars:
            sx = ((x + px) % (W + 80) - 40) * S
            sy = ((y + py) % (H + 80) - 40) * S
            c = int(120 * b)
            if S == 1:
                surf.set_at((int(sx), int(sy)), (c, c, c + 30 if c < 225 else 255))
            else:
                pygame.draw.rect(surf, (c, c, min(255, c + 30)), (int(sx), int(sy), S, S))
        h = self._halo(col)
        surf.blit(h, (vx - h.get_width() // 2, vy - h.get_height() // 2), special_flags=pygame.BLEND_ADD)
        if sun:
            self._sun(surf, vx, vy - 4 * S, t)

    def _sun(self, surf, x, y, t):
        S = self.S
        R = int(26 * S)
        if R not in self.sun_cache:
            s = pygame.Surface((2 * R, 2 * R))
            for row in range(2 * R):
                yy = row - R
                if abs(yy) > R:
                    continue
                half = int(math.sqrt(max(0, R * R - yy * yy)))
                k = row / (2 * R)
                c = (255, int(220 - 160 * k), int(80 + 60 * k))
                band = (row // max(1, 2 * S)) % 4 == 3 and k > 0.45
                if not band:
                    pygame.draw.line(s, scale_rgb(c, 0.55), (R - half, row), (R + half, row))
            self.sun_cache[R] = s
        surf.blit(self.sun_cache[R], (x - R, y - R), special_flags=pygame.BLEND_ADD)


class Glow:
    """Neon bloom: a blurred copy (scaled down and back up) added on top."""

    def __init__(self, size, div=4):
        self.size = size
        self.small = (max(1, size[0] // div), max(1, size[1] // div))
        self.tiny = (max(1, size[0] // (div * 2)), max(1, size[1] // (div * 2)))

    def apply(self, surf, strength=2):
        if strength <= 0:
            return
        g = pygame.transform.smoothscale(surf, self.small)
        if strength > 1:
            g2 = pygame.transform.smoothscale(g, self.tiny)
            surf.blit(pygame.transform.smoothscale(g2, self.size), (0, 0), special_flags=pygame.BLEND_ADD)
        k = 150 if strength > 1 else 190
        g.fill((k, k, k), special_flags=pygame.BLEND_MULT)
        surf.blit(pygame.transform.smoothscale(g, self.size), (0, 0), special_flags=pygame.BLEND_ADD)


def vignette(size, S):
    """A multiply overlay that darkens the corners like an old curved screen."""
    w, h = size
    small = pygame.Surface((W // 4, H // 4))
    for y in range(H // 4):
        for x in range(W // 4):
            dx = (x - W / 8 + 0.5) / (W / 8)
            dy = (y - H / 8 + 0.5) / (H / 8)
            d = dx * dx * 0.6 + dy * dy * 0.45
            k = max(0.35, min(1.0, 1.12 - d * 0.55))
            c = int(255 * k)
            small.set_at((x, y), (c, c, c))
    return pygame.transform.smoothscale(small, (w, h))


def scanlines(size, S):
    w, h = size
    s = pygame.Surface((w, h))
    s.fill((255, 255, 255))
    step = max(2, S)
    for y in range(0, h, step):
        pygame.draw.line(s, (205, 205, 215), (0, y), (w, y), max(1, S // 2))
    return s


def jitter(n):
    return [rng.uniform(-1, 1) for _ in range(n)]
