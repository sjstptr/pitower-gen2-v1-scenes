"""Wireframe meshes: vertices (x right, y up, z forward) and edges (i, j, colour slot).

Colour slot 0 is an object's main colour and 1 its accent; the drawing code supplies both.
Enemies face the player, so their noses point down -z.
"""
import math


def rot(yaw=0.0, pitch=0.0, roll=0.0):
    """3x3 rotation, applied as yaw (about y), then pitch (about x), then roll (about z), as nested tuples."""
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cr, sr = math.cos(roll), math.sin(roll)
    # R = Ry(yaw) * Rx(pitch) * Rz(roll)
    return ((cy * cr + sy * sp * sr, -cy * sr + sy * sp * cr, sy * cp),
            (cp * sr, cp * cr, -sp),
            (-sy * cr + cy * sp * sr, sy * sr + cy * sp * cr, cy * cp))


IDENT = rot()


class Mesh:
    __slots__ = ("v", "e", "radius")

    def __init__(self, verts, edges):
        self.v = [tuple(float(c) for c in p) for p in verts]
        self.e = [(e[0], e[1], e[2] if len(e) > 2 else 0) for e in edges]
        self.radius = max(math.sqrt(x * x + y * y + z * z) for x, y, z in self.v)


def _box(cx, cy, cz, hx, hy, hz, slot, base):
    v = [(cx + sx * hx, cy + sy * hy, cz + sz * hz) for sz in (-1, 1) for sy in (-1, 1) for sx in (-1, 1)]
    e = [(0, 1), (2, 3), (4, 5), (6, 7), (0, 2), (1, 3), (4, 6), (5, 7), (0, 4), (1, 5), (2, 6), (3, 7)]
    return v, [(a + base, b + base, slot) for a, b in e]


def ship():
    v = [
        (0, 0.0, 1.95),            # 0 nose
        (0, 0.30, 0.55),           # 1 canopy front
        (0, 0.40, -0.35),          # 2 spine
        (0, 0.22, -1.05),          # 3 tail top
        (-0.32, -0.02, 0.50),      # 4 body front left
        (0.32, -0.02, 0.50),       # 5 body front right
        (-0.42, -0.05, -1.00),     # 6 body rear left
        (0.42, -0.05, -1.00),      # 7 body rear right
        (0, -0.30, -0.15),         # 8 belly
        (-1.50, -0.20, -0.98),     # 9 left wingtip
        (1.50, -0.20, -0.98),      # 10 right wingtip
        (-0.88, -0.10, -0.30),     # 11 left wing kink
        (0.88, -0.10, -0.30),      # 12 right wing kink
        (-0.50, 0.66, -1.10),      # 13 left fin top
        (0.50, 0.66, -1.10),       # 14 right fin top
        (-0.42, 0.10, -0.55),      # 15 left fin root
        (0.42, 0.10, -0.55),       # 16 right fin root
    ]
    e = [(0, 1), (1, 2), (2, 3), (0, 4), (0, 5), (4, 1), (5, 1), (4, 6), (5, 7), (6, 3), (7, 3), (2, 6), (2, 7),
         (0, 8), (8, 6), (8, 7), (4, 11), (11, 9), (9, 6), (5, 12), (12, 10), (10, 7), (11, 6), (12, 7),
         (15, 13), (13, 6), (16, 14), (14, 7), (15, 6), (16, 7)]
    e = [(a, b, 0) for a, b in e]
    for sx in (-1, 1):
        bv, be = _box(0.62 * sx, 0.02, -0.75, 0.17, 0.15, 0.42, 1, len(v))
        v += bv
        e += be
    return Mesh(v, e)


def dart():
    v = [(0, 0, -1.3), (-1.0, 0, 0.8), (1.0, 0, 0.8), (0, 0.5, 0.6), (0, -0.35, 0.7), (0, 0, 0.35)]
    e = [(0, 1), (0, 2), (0, 3), (0, 4), (1, 3), (3, 2), (2, 4), (4, 1), (1, 5, 1), (2, 5, 1), (3, 5, 1)]
    return Mesh(v, e)


def chaser():
    v = [(0, 0, 1.4), (-0.9, 0, -0.7), (0.9, 0, -0.7), (0, 0.45, -0.6), (0, -0.3, -0.6), (-1.3, 0.5, -0.9),
         (1.3, 0.5, -0.9)]
    e = [(0, 1), (0, 2), (0, 3), (0, 4), (1, 3), (3, 2), (2, 4), (4, 1), (1, 5, 1), (5, 3, 1), (2, 6, 1),
         (6, 3, 1)]
    return Mesh(v, e)


def cube(k=0.8):
    v = [(sx * k, sy * k, sz * k) for sz in (-1, 1) for sy in (-1, 1) for sx in (-1, 1)]
    e = [(0, 1), (2, 3), (4, 5), (6, 7), (0, 2), (1, 3), (4, 6), (5, 7), (0, 4), (1, 5), (2, 6), (3, 7),
         (0, 3, 1), (1, 2, 1)]
    return Mesh(v, e)


def octa(k=1.0, stretch=1.0):
    v = [(k, 0, 0), (-k, 0, 0), (0, k * stretch, 0), (0, -k * stretch, 0), (0, 0, k), (0, 0, -k)]
    e = [(0, 2), (0, 3), (0, 4), (0, 5), (1, 2), (1, 3), (1, 4), (1, 5), (2, 4), (4, 3), (3, 5), (5, 2)]
    return Mesh(v, e)


def ico(k=1.0):
    p = (1 + 5 ** 0.5) / 2
    raw = [(-1, p, 0), (1, p, 0), (-1, -p, 0), (1, -p, 0), (0, -1, p), (0, 1, p), (0, -1, -p), (0, 1, -p),
           (p, 0, -1), (p, 0, 1), (-p, 0, -1), (-p, 0, 1)]
    n = math.sqrt(1 + p * p)
    v = [(x / n * k, y / n * k, z / n * k) for x, y, z in raw]
    e = []
    for i in range(12):
        for j in range(i + 1, 12):
            d = sum((a - b) ** 2 for a, b in zip(v[i], v[j]))
            if abs(d - (2 * k / n) ** 2) < 1e-6:
                e.append((i, j))
    return Mesh(v, e)


def mine():
    o = octa(0.75)
    v = list(o.v)
    e = list(o.e)
    faces = [(0, 2, 4), (0, 4, 3), (0, 3, 5), (0, 5, 2), (1, 2, 5), (1, 5, 3), (1, 3, 4), (1, 4, 2)]
    for f in faces:
        cx = sum(v[i][0] for i in f) / 3
        cy = sum(v[i][1] for i in f) / 3
        cz = sum(v[i][2] for i in f) / 3
        n = math.sqrt(cx * cx + cy * cy + cz * cz)
        v.append((cx / n * 1.45, cy / n * 1.45, cz / n * 1.45))
        t = len(v) - 1
        e += [(t, f[0], 1), (t, f[1], 1), (t, f[2], 1)]
    return Mesh(v, e)


def glitch():
    v = [(0, 0.7, 0), (-0.62, -0.38, 0), (0.62, -0.38, 0), (0, 0, 0.9), (0, 0, -0.5)]
    e = [(0, 1), (1, 2), (2, 0), (0, 3, 1), (1, 3, 1), (2, 3, 1), (4, 0, 1), (4, 1, 1), (4, 2, 1)]
    return Mesh(v, e)


def turret():
    v = [(-0.75, 0, -0.75), (0.75, 0, -0.75), (0.75, 0, 0.75), (-0.75, 0, 0.75), (0, 1.3, 0),
         (-0.3, 0.7, -0.3), (0.3, 0.7, -0.3), (0.3, 0.7, 0.3), (-0.3, 0.7, 0.3)]
    e = [(0, 1), (1, 2), (2, 3), (3, 0), (0, 4), (1, 4), (2, 4), (3, 4), (5, 6, 1), (6, 7, 1), (7, 8, 1),
         (8, 5, 1)]
    return Mesh(v, e)


def carrier():
    v = []
    e = []
    for z in (-1.7, 1.7):
        for k in range(6):
            a = k * math.pi / 3
            v.append((math.cos(a) * 1.15, math.sin(a) * 0.8, z))
    for k in range(6):
        e += [(k, (k + 1) % 6), (6 + k, 6 + (k + 1) % 6), (k, 6 + k)]
    v += [(0, 0, -2.6), (0, 0, 2.3)]
    e += [(12, k, 1) for k in range(6)] + [(13, 6 + k, 1) for k in range(0, 6, 2)]
    v += [(-2.2, 0, 0.4), (2.2, 0, 0.4), (-2.0, 0, -0.9), (2.0, 0, -0.9)]
    e += [(14, 3), (14, 9), (16, 3, 1), (16, 14, 1), (15, 0), (15, 6), (17, 0, 1), (17, 15, 1)]
    return Mesh(v, e)


def pod():
    return octa(0.8, 1.35)


def shard():
    v = [(0, 0.9, 0.3), (-0.8, -0.5, 0.3), (0.8, -0.5, 0.3), (0, 0, -1.1)]
    e = [(0, 1), (1, 2), (2, 0), (0, 3, 1), (1, 3, 1), (2, 3, 1)]
    return Mesh(v, e)


def ring(n, r, z=0.0, slot=0, base=0, rot0=0.0):
    v = [(math.cos(rot0 + k * math.tau / n) * r, math.sin(rot0 + k * math.tau / n) * r, z) for k in range(n)]
    e = [(base + k, base + (k + 1) % n, slot) for k in range(n)]
    return v, e


SHIP = ship()
DART = dart()
CHASER = chaser()
CUBE = cube()
OCTA = octa()
ICO = ico()
MINE = mine()
GLITCH = glitch()
TURRET = turret()
CARRIER = carrier()
POD = pod()
SHARD = shard()
