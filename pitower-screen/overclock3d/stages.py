"""The five stage scripts: timed waves, gates, a mid-boss, then the boss.

Each stage is a list of (seconds, wave, args). Waves are small functions below that spawn a formation;
some of them spawn over several ticks (a snake of glitches arrives one after another). Script time
stops while a mid-boss is alive, so nothing piles up behind it.
"""
import math

from .const import RC, SPAWN_Z, TAU, rng
from .enemies import Carrier, Chaser, Dart, Glitch, Mine, Packet, Spinner, Turret


def _n(w, n):
    return max(1, int(round(n * w.density)))


# ---------------------------------------------------------------- waves: each returns [(delay ticks, fn(w))]

def snake(n=8, cx=0.0, cy=0.0, rad=5.0, turn=0.035, a0=0.0, gap=8, speed=1.7):
    return [(i * gap, lambda w, i=i: i < _n(w, n) and w.spawn(Glitch, cx, cy, SPAWN_Z, cx=cx, cy=cy, rad=rad,
                                                               a0=a0, turn=turn, speed=speed))
            for i in range(n)]


def twin_snakes(n=7, rad=5.5, turn=0.03):
    return snake(n, rad=rad, turn=turn, a0=0.0) + snake(n, rad=rad, turn=turn, a0=math.pi)


def storm(k=3, n=6):
    out = []
    for j in range(k):
        cx, cy = rng.uniform(-2.5, 2.5), rng.uniform(-2, 2)
        out += [(d + j * 40, f) for d, f in snake(n, cx, cy, rng.uniform(2.5, 5), rng.choice((-1, 1)) * 0.045,
                                                   rng.uniform(0, TAU), 7, 1.9)]
    return out


def darts_v(n=5, cx=0.0, cy=0.0, weave=0.0):
    out = []
    for i in range(n):
        off = i - (n - 1) / 2
        x, y = cx + off * 1.9, cy + abs(off) * 1.2
        out.append((int(abs(off) * 6), lambda w, x=x, y=y, i=i: i < _n(w, n) and
                    w.spawn(Dart, x, y + 4, SPAWN_Z, tx=x, ty=y, weave=weave)))
    return out


def darts_line(n=6, x0=-6.0, y0=2.0, x1=6.0, y1=-2.0, gap=12):
    out = []
    for i in range(n):
        f = i / max(1, n - 1)
        x, y = x0 + (x1 - x0) * f, y0 + (y1 - y0) * f
        out.append((i * gap, lambda w, x=x, y=y, i=i: i < _n(w, n) and w.spawn(Dart, x, y, SPAWN_Z, weave=1.0)))
    return out


def darts_ring(n=8, rad=5.0):
    return [(0, lambda w, i=i: i < _n(w, n) and
             w.spawn(Dart, math.cos(i * TAU / n) * rad, math.sin(i * TAU / n) * rad, SPAWN_Z,
                     tx=math.cos(i * TAU / n) * rad * 0.6, ty=math.sin(i * TAU / n) * rad * 0.6, speed=1.3))
            for i in range(n)]


def packets(n=2, drop=None):
    out = []
    for i in range(n):
        x = (i - (n - 1) / 2) * 5.0
        out.append((i * 25, lambda w, x=x, i=i: w.spawn(Packet, x, rng.uniform(-2, 3), SPAWN_Z,
                                                         drop=drop if i == 0 else None)))
    return out


def spinners(n=4, rad=6.8, turn=0.018):
    a = rng.uniform(0, TAU)
    return [(0, lambda w, i=i: i < _n(w, n) and w.spawn(Spinner, 0, 0, SPAWN_Z, a0=a + i * TAU / n, rad=rad,
                                                         turn=turn))
            for i in range(n)]


def mines(n=8, spread=6.0):
    return [(i * 14, lambda w, i=i: i < _n(w, n) and w.spawn(Mine, *_spot(spread), SPAWN_Z)) for i in range(n)]


def _spot(r):
    a, d = rng.uniform(0, TAU), r * math.sqrt(rng.random())
    return math.cos(a) * d, math.sin(a) * d


def turrets(angles):
    return [(i * 20, lambda w, a=a: w.spawn(Turret, 0, 0, SPAWN_Z, a0=a)) for i, a in enumerate(angles)]


def floor_turrets(xs, ceiling=False):
    """Stage 3 has a floor and a ceiling instead of a tube."""
    def make(w, x):
        e = w.spawn(Turret, 0, 0, SPAWN_Z, a0=math.pi / 2 if ceiling else -math.pi / 2)
        e.x = x
        e.y = 8.0 if ceiling else -8.0
    return [(i * 18, lambda w, x=x: make(w, x)) for i, x in enumerate(xs)]


def chasers(n=2):
    return [(i * 30, lambda w, i=i: i < _n(w, n) and w.spawn(Chaser, *_spot(5.0), -11.0)) for i in range(n)]


def carrier(drop="pod", x=0.0, y=2.0):
    return [(0, lambda w: w.spawn(Carrier, x, y, SPAWN_Z, drop=drop))]


def gate(hx=0.0, hy=0.0, hr=3.2, drift=0.0):
    return [(0, lambda w: w.add_gate(hx, hy, hr, drift))]


def gates(spots, hr=3.0, gap=50):
    out = []
    for i, (hx, hy) in enumerate(spots):
        out.append((i * gap, lambda w, hx=hx, hy=hy: w.add_gate(hx, hy, hr)))
    return out


def mid(label, col):
    return [(0, lambda w: w.start_midboss(label, col))]


# ---------------------------------------------------------------- the scripts

S1 = [
    (2.5, snake, dict(n=8, rad=5.0)),
    (6.0, darts_v, dict(n=5)),
    (9.5, snake, dict(n=8, cx=-1.5, rad=4.0, turn=-0.04, a0=1.5)),
    (13.0, darts_line, dict(n=6)),
    (16.5, gate, dict(hx=0.0, hy=-1.0, hr=3.6)),
    (19.0, carrier, dict(drop="pod")),
    (24.0, twin_snakes, dict(n=7)),
    (28.0, packets, dict(n=2, drop="shield")),
    (32.0, darts_v, dict(n=5, cx=-3.0, cy=1.0, weave=1.5)),
    (33.5, darts_v, dict(n=5, cx=3.0, cy=-1.0, weave=1.5)),
    (37.0, turrets, dict(angles=[0.3, 2.8, 4.0, 5.6])),
    (40.0, gate, dict(hx=3.0, hy=-2.0, hr=3.3)),
    (43.0, storm, dict(k=2)),
    (48.0, mid, dict(label="DMA ELITE", col=(255, 70, 220))),
    (50.0, darts_ring, dict(n=8)),
    (54.0, mines, dict(n=6)),
    (58.0, carrier, dict(drop="pod", x=-2.0)),
    (63.0, gate, dict(hx=-2.0, hy=2.0, hr=3.2, drift=3.0)),
    (66.0, storm, dict(k=3)),
    (71.0, packets, dict(n=3, drop="bomb")),
    (74.0, darts_line, dict(n=8, x0=6.0, y0=3.0, x1=-6.0, y1=-3.0, gap=9)),
    (78.0, gates, dict(spots=[(-3.0, 0.0), (3.0, 0.0), (0.0, 3.0)], hr=3.2)),
    (84.0, twin_snakes, dict(n=8, rad=6.0, turn=-0.035)),
    (90.0, "BOSS", None),
]

S2 = [
    (2.5, spinners, dict(n=4)),
    (6.0, darts_v, dict(n=5, weave=2.0)),
    (9.0, snake, dict(n=9, rad=3.0, turn=0.06)),
    (12.0, mines, dict(n=8)),
    (16.0, carrier, dict(drop="pod", x=2.0)),
    (21.0, gate, dict(hx=0.0, hy=0.0, hr=3.2, drift=4.0)),
    (24.0, spinners, dict(n=6, turn=-0.022)),
    (27.0, chasers, dict(n=2)),
    (31.0, darts_ring, dict(n=8, rad=6.0)),
    (35.0, packets, dict(n=2, drop="shield")),
    (39.0, gates, dict(spots=[(4.0, 4.0), (-4.0, -4.0)], hr=3.0, gap=45)),
    (43.0, storm, dict(k=3)),
    (48.0, mid, dict(label="POLYGON ELITE", col=(0, 230, 255))),
    (50.0, spinners, dict(n=5)),
    (53.0, mines, dict(n=10, spread=7.0)),
    (57.0, carrier, dict(drop="pod", x=-2.0, y=-1.0)),
    (62.0, darts_line, dict(n=8, x0=-6.0, y0=-5.0, x1=6.0, y1=5.0, gap=8)),
    (65.0, chasers, dict(n=3)),
    (69.0, gate, dict(hx=-3.0, hy=3.0, hr=3.0, drift=3.0)),
    (73.0, spinners, dict(n=8, rad=6.5, turn=0.03)),
    (77.0, packets, dict(n=3, drop="bomb")),
    (82.0, twin_snakes, dict(n=9, rad=5.0, turn=0.05)),
    (88.0, "BOSS", None),
]

S3 = [
    (2.5, floor_turrets, dict(xs=[-8, -3, 3, 8])),
    (5.0, darts_v, dict(n=7, cy=2.0)),
    (8.5, snake, dict(n=10, rad=6.0, turn=0.025)),
    (12.0, floor_turrets, dict(xs=[-6, 0, 6], ceiling=True)),
    (15.0, packets, dict(n=3)),
    (19.0, carrier, dict(drop="pod", y=0.0)),
    (24.0, gates, dict(spots=[(-4.0, -3.0), (4.0, -3.0), (0.0, 2.0)], hr=3.0, gap=40)),
    (29.0, darts_line, dict(n=10, x0=-7.0, y0=0.0, x1=7.0, y1=0.0, gap=7)),
    (32.0, mines, dict(n=10, spread=7.0)),
    (36.0, floor_turrets, dict(xs=[-9, -5, -1, 3, 7])),
    (39.0, chasers, dict(n=2)),
    (43.0, storm, dict(k=3, n=7)),
    (48.0, mid, dict(label="RASTER ELITE", col=(255, 230, 90))),
    (50.0, darts_ring, dict(n=10, rad=6.0)),
    (54.0, carrier, dict(drop="pod", x=3.0, y=-2.0)),
    (59.0, floor_turrets, dict(xs=[-8, -2, 4, 9], ceiling=True)),
    (62.0, packets, dict(n=3, drop="shield")),
    (67.0, gate, dict(hx=0.0, hy=-4.0, hr=3.0, drift=5.0)),
    (71.0, twin_snakes, dict(n=10, rad=6.5)),
    (76.0, mines, dict(n=12, spread=7.0)),
    (80.0, darts_v, dict(n=7, cy=-2.0, weave=2.0)),
    (86.0, "BOSS", None),
]

S4 = [
    (2.5, chasers, dict(n=3)),
    (6.0, snake, dict(n=10, rad=5.0, turn=-0.05)),
    (9.0, packets, dict(n=2)),
    (13.0, chasers, dict(n=3)),
    (16.0, carrier, dict(drop="pod")),
    (21.0, gates, dict(spots=[(0.0, 4.0), (0.0, -4.0), (4.0, 0.0), (-4.0, 0.0)], hr=3.0, gap=35)),
    (27.0, darts_ring, dict(n=10)),
    (30.0, mines, dict(n=10)),
    (34.0, spinners, dict(n=6, rad=7.0)),
    (37.0, chasers, dict(n=4)),
    (41.0, packets, dict(n=3, drop="shield")),
    (46.0, mid, dict(label="DEPTH ELITE", col=(120, 255, 200))),
    (48.0, storm, dict(k=4, n=6)),
    (53.0, carrier, dict(drop="pod", x=-3.0, y=-1.0)),
    (58.0, chasers, dict(n=4)),
    (61.0, gate, dict(hx=0.0, hy=0.0, hr=2.8, drift=5.0)),
    (65.0, darts_line, dict(n=10, x0=-6.0, y0=-4.0, x1=6.0, y1=4.0, gap=6)),
    (68.0, spinners, dict(n=8, turn=-0.03)),
    (72.0, packets, dict(n=3, drop="bomb")),
    (77.0, chasers, dict(n=5)),
    (80.0, twin_snakes, dict(n=10, rad=6.0, turn=0.045)),
    (86.0, "BOSS", None),
]

S5 = [
    (2.5, storm, dict(k=3, n=7)),
    (7.0, spinners, dict(n=8)),
    (10.0, chasers, dict(n=3)),
    (13.0, carrier, dict(drop="pod")),
    (17.0, mines, dict(n=12, spread=7.0)),
    (20.0, gates, dict(spots=[(-3.0, 3.0), (3.0, -3.0), (3.0, 3.0)], hr=2.8, gap=35)),
    (25.0, darts_ring, dict(n=12, rad=6.0)),
    (28.0, packets, dict(n=3, drop="shield")),
    (32.0, mid, dict(label="SHADER ELITE", col=(255, 60, 40))),
    (34.0, turrets, dict(angles=[0.0, 1.05, 2.1, 3.15, 4.2, 5.25])),
    (37.0, chasers, dict(n=4)),
    (41.0, carrier, dict(drop="pod", x=-2.0)),
    (46.0, twin_snakes, dict(n=12, rad=6.0, turn=0.05)),
    (50.0, spinners, dict(n=8, turn=-0.03)),
    (54.0, gate, dict(hx=0.0, hy=0.0, hr=2.6, drift=5.0)),
    (57.0, mid, dict(label="KERNEL ELITE", col=(255, 255, 255))),
    (59.0, storm, dict(k=4, n=7)),
    (64.0, packets, dict(n=4, drop="bomb")),
    (68.0, chasers, dict(n=5)),
    (72.0, darts_line, dict(n=12, x0=-7.0, y0=0.0, x1=7.0, y1=0.0, gap=5)),
    (75.0, mines, dict(n=14, spread=7.0)),
    (80.0, gates, dict(spots=[(0.0, 4.0), (-4.0, -2.0), (4.0, -2.0), (0.0, 0.0)], hr=2.8, gap=32)),
    (88.0, "BOSS", None),
]

SCRIPTS = [S1, S2, S3, S4, S5]


def build(stage, w):
    """Flatten a stage script into a sorted list of (tick, fn or "BOSS")."""
    out = []
    for sec, wave, args in SCRIPTS[stage]:
        t0 = int(sec * 60)
        if wave == "BOSS":
            out.append((t0, "BOSS"))
            continue
        for delay, fn in wave(**args):
            out.append((t0 + delay, fn))
    out.sort(key=lambda e: e[0])
    return out


def boss_only():
    return [(60, "BOSS")]


__all__ = ["build", "SCRIPTS", "RC"]
