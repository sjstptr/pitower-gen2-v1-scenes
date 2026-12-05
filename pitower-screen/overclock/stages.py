"""Stage timelines. A stage is a generator: `yield n` waits n ticks (60 a second).
Waves started with w.go(...) run alongside the main timeline."""
import math

from .const import H, TAU, W, rng
from .enemies import (Bug, Gift, Glitch, Miner, Mite, Phisher, Popup, Sentry, Turret, Worm, bezier, ground, hover,
                      line, orbit, sine, swoop)

S = 60  # ticks per second

# ------------------------------------------------------------------ wave builders (each is a generator)


def mites(w, x, n=8, gap=7, amp=40, vy=1.6, period=90, fire_every=0):
    for i in range(n):
        f = 30 if fire_every and i % fire_every == 0 else None
        w.add(Mite(w, x, -8, sine(x, -8, vy, amp, period, i * 0.35), fire=f))
        yield gap


def mite_dive(w, side, n=10, gap=6, speed=2.2):
    """A stream from a top corner cutting diagonally across."""
    s = 1 if side == "left" else -1
    x0 = W / 2 - s * (W / 2 + 6)
    for i in range(n):
        w.add(Mite(w, x0, -6, line(x0, -6, s * speed * 0.9, speed * 0.75), fire=40 if i % 4 == 0 else None))
        yield gap


def bug_swoop(w, side, n=5, gap=12, y_low=170, dur=170):
    for i in range(n):
        w.add(Bug(w, -20, -20, swoop(side, y_low, dur)))
        yield gap


def bug_line(w, n=5, y=60, wait=70):
    """A row drops in, holds, then each bug dives at a slant."""
    xs = [W / 2 + (i - (n - 1) / 2) * (W - 40) / max(1, n - 1) for i in range(n)]
    for i, x in enumerate(xs):
        dx = (rng.uniform(-60, 60))
        w.add(Bug(w, x, -12, hover(x, -12, x, y + (i % 2) * 14, 50, wait + i * 6, x + dx, H + 40, 90),
                  fire=50 + i * 6))
    yield 1


def bug_v(w, x=W / 2, n=7, speed=1.0):
    for i in range(n):
        k = i - (n - 1) // 2
        w.add(Bug(w, x + k * 16, -12 - abs(k) * 12, line(x + k * 16, -12 - abs(k) * 12, 0, speed),
                  fire=rng.randrange(40, 120)))
    yield 1


def worm(w, x, segs=6, amp=60, period=240, vy=0.9, side=None):
    if side:
        s = 1 if side == "left" else -1
        x0 = W / 2 - s * (W / 2 + 10)
        path = bezier((x0, 30), (W / 2 + s * 40, 30), (W / 2 + s * 100, 260), (W / 2 - s * 60, H + 60), 420)
    else:
        path = sine(x, -10, vy, amp, period)
    head = Worm(w, x, -10, path)
    w.add(head)
    head.spawn_segments(segs)
    yield 1


def popup(w, x, y, wait=300):
    side = -1 if x < W / 2 else 1
    w.add(Popup(w, x, -14, hover(x, -14, x, y, 60, wait, x + side * 160, y - 40, 60)))
    yield 1


def turrets(w, xs, gap=0):
    for x in xs:
        w.add(Turret(w, x, -10, ground(x, -10, w.bg.speed)))
        if gap:
            yield gap
    yield 1


def gift(w, x, drop="pod"):
    w.add(Gift(w, x, -14, sine(x, -14, 0.5, 30, 400), drop=drop))
    yield 1


def phishers(w, xs, gap=20):
    for x in xs:
        w.add(Phisher(w, x, -12))
        yield gap


def miner(w, side, y=60):
    s = 1 if side == "left" else -1
    x0 = W / 2 - s * (W / 2 + 12)
    w.add(Miner(w, x0, y, line(x0, y, s * 0.55, 0.12)))
    yield 1


def glitches(w, n=2, gap=50):
    for _ in range(n):
        x = rng.uniform(40, W - 40)
        w.add(Glitch(w, x, -10, line(x, -10, 0, 1.2)))
        yield gap


def circlers(w, n=6, cx=W / 2, r=50):
    for i in range(n):
        w.add(Bug(w, cx, -40, orbit(cx, -40, r, 0.03, i * TAU / n, 0.8), fire=rng.randrange(60, 200)))
    yield 1


def midboss(w, drop="bomb", hp=None):
    s = w.add(Sentry(w, W / 2, -20, drop=drop, hp=hp))
    w.fx.text(W / 2, 120, "SENTRY INBOUND", (255, 120, 120), 70)
    w.audio.play("warn", 0.6, gap=1)
    while not s.gone:
        yield 10


def calm(w, ticks):
    """Wait, but cut it short if the screen is already clear."""
    t = 0
    while t < ticks:
        t += 10
        yield 10
        if t > 60 and not any(not e.dead for e in w.enemies):
            return


# ------------------------------------------------------------------ the five stages


def stage1(w):
    yield 60
    w.go(mites(w, 70, 8))
    yield 90
    w.go(mites(w, 170, 8))
    yield 120
    w.go(bug_swoop(w, "left", 5))
    yield 140
    w.go(bug_swoop(w, "right", 5))
    yield 150
    w.go(turrets(w, [60, 180]))
    yield 60
    w.go(bug_line(w, 5))
    yield 200
    w.go(gift(w, W / 2))
    yield 120
    w.go(mite_dive(w, "left", 10))
    yield 70
    w.go(mite_dive(w, "right", 10))
    yield 150
    w.go(bug_v(w, 80, 5))
    yield 60
    w.go(bug_v(w, 160, 5))
    yield 180
    w.go(popup(w, 70, 70))
    yield 50
    w.go(popup(w, 170, 92))
    yield 240
    w.go(turrets(w, [40, 120, 200], 30))
    yield 90
    w.go(worm(w, 80, 6))
    yield 200
    w.go(bug_swoop(w, "left", 6, 10, 200))
    yield 80
    w.go(bug_swoop(w, "right", 6, 10, 150))
    yield 200
    yield from calm(w, 180)
    yield from midboss(w, "bomb")
    yield 60
    w.go(gift(w, 60))
    yield 60
    w.go(mites(w, 120, 12, 6, 70))
    yield 120
    w.go(turrets(w, [50, 190]))
    w.go(bug_line(w, 6, 70))
    yield 240
    w.go(worm(w, 0, 8, side="left"))
    yield 160
    w.go(popup(w, 120, 80, 260))
    w.go(mite_dive(w, "right", 8))
    yield 200
    w.go(circlers(w, 6))
    yield 260
    w.go(bug_v(w, 120, 7))
    w.go(turrets(w, [30, 210]))
    yield 240
    w.go(gift(w, 180))
    w.go(mites(w, 60, 10))
    w.go(mites(w, 180, 10))
    yield 300
    yield from calm(w, 300)


def stage2(w):
    yield 60
    w.go(bug_line(w, 5, 50))
    yield 120
    w.go(phishers(w, [60, 180, 120]))
    yield 150
    w.go(worm(w, 160, 8, amp=50))
    yield 160
    w.go(popup(w, 60, 70))
    w.go(popup(w, 180, 70))
    yield 200
    w.go(gift(w, 120))
    yield 80
    w.go(mite_dive(w, "left", 12, 5))
    yield 50
    w.go(mite_dive(w, "right", 12, 5))
    yield 160
    w.go(circlers(w, 8, W / 2, 60))
    yield 200
    w.go(phishers(w, [40, 200, 80, 160], 16))
    yield 140
    w.go(worm(w, 0, 8, side="right"))
    yield 140
    w.go(bug_swoop(w, "left", 7, 9))
    w.go(bug_swoop(w, "right", 7, 9, 140))
    yield 260
    yield from calm(w, 200)
    yield from midboss(w, "pod")
    yield 40
    w.go(gift(w, 70, "bomb"))
    yield 60
    w.go(popup(w, 120, 60, 260))
    w.go(mites(w, 40, 10, 6, 30))
    w.go(mites(w, 200, 10, 6, 30))
    yield 220
    w.go(worm(w, 70, 7))
    yield 60
    w.go(worm(w, 170, 7))
    yield 200
    w.go(phishers(w, [rng.uniform(30, 210) for _ in range(6)], 14))
    yield 140
    w.go(bug_line(w, 7, 56, 90))
    yield 240
    w.go(gift(w, 120))
    w.go(circlers(w, 8, 80, 40))
    w.go(circlers(w, 8, 160, 40))
    yield 300
    w.go(popup(w, 50, 60))
    w.go(popup(w, 190, 60))
    yield 120
    w.go(worm(w, 0, 9, side="left"))
    yield 120
    w.go(phishers(w, [60, 180, 120, 90, 150], 14))
    yield 160
    w.go(bug_swoop(w, "left", 8, 9, 210))
    w.go(bug_swoop(w, "right", 8, 9, 130))
    yield 220
    w.go(circlers(w, 8, 120, 60))
    w.go(gift(w, 60, "bomb"))
    yield 260
    yield from calm(w, 300)


def stage3(w):
    w.bg.speed = 1.6
    yield 60
    w.go(mite_dive(w, "left", 14, 4, 2.8))
    yield 60
    w.go(mite_dive(w, "right", 14, 4, 2.8))
    yield 140
    w.go(glitches(w, 2))
    yield 160
    w.go(miner(w, "left", 50))
    yield 120
    w.go(phishers(w, [70, 170], 30))
    yield 120
    w.go(gift(w, 120))
    w.go(bug_v(w, 120, 9, 1.3))
    yield 220
    w.go(worm(w, 0, 10, side="left"))
    yield 100
    w.go(glitches(w, 3, 40))
    yield 200
    w.go(popup(w, 60, 60))
    w.go(popup(w, 180, 90))
    w.go(miner(w, "right", 110))
    yield 260
    yield from calm(w, 200)
    yield from midboss(w, "life")
    yield 40
    w.go(mites(w, 60, 12, 5, 50, 2.2, 70, 3))
    w.go(mites(w, 180, 12, 5, 50, 2.2, 70, 3))
    yield 160
    w.go(gift(w, 60))
    w.go(glitches(w, 2))
    yield 160
    w.go(bug_swoop(w, "left", 8, 8, 220, 150))
    w.go(bug_swoop(w, "right", 8, 8, 120, 150))
    yield 200
    w.go(worm(w, 120, 10, 80, 200, 1.1))
    w.go(phishers(w, [40, 200], 10))
    yield 200
    w.go(miner(w, "left", 40))
    w.go(miner(w, "right", 90))
    yield 260
    w.go(glitches(w, 4, 35))
    w.go(bug_line(w, 7, 60))
    yield 300
    w.go(miner(w, "right", 50))
    w.go(mite_dive(w, "left", 16, 4, 3.0))
    yield 180
    w.go(glitches(w, 3, 30))
    w.go(popup(w, 120, 70))
    yield 200
    w.go(worm(w, 0, 10, side="right"))
    w.go(phishers(w, [50, 190], 20))
    yield 220
    w.go(bug_v(w, 60, 7, 1.4))
    w.go(bug_v(w, 180, 7, 1.4))
    w.go(gift(w, 120))
    yield 240
    yield from calm(w, 300)


def stage4(w):
    yield 60
    w.go(turrets(w, [40, 200]))
    w.go(bug_v(w, 120, 7))
    yield 160
    w.go(miner(w, "right", 50))
    yield 100
    w.go(worm(w, 60, 8))
    w.go(worm(w, 180, 8))
    yield 220
    w.go(gift(w, 120))
    w.go(turrets(w, [80, 160], 20))
    yield 160
    w.go(phishers(w, [40, 200, 70, 170, 120], 15))
    yield 160
    w.go(glitches(w, 3))
    w.go(mite_dive(w, "left", 12, 5))
    yield 200
    w.go(popup(w, 70, 70))
    w.go(popup(w, 170, 70))
    w.go(turrets(w, [30, 120, 210]))
    yield 260
    w.go(circlers(w, 10, W / 2, 70))
    yield 220
    yield from calm(w, 200)
    yield from midboss(w, "bomb")
    yield 40
    w.go(gift(w, 120))
    w.go(miner(w, "left", 40))
    w.go(miner(w, "right", 100))
    yield 200
    w.go(worm(w, 0, 10, side="right"))
    w.go(turrets(w, [60, 180]))
    yield 200
    w.go(bug_swoop(w, "left", 8, 8))
    w.go(bug_swoop(w, "right", 8, 8, 120))
    w.go(glitches(w, 2))
    yield 240
    w.go(phishers(w, [rng.uniform(30, 210) for _ in range(7)], 12))
    w.go(bug_line(w, 7, 50))
    yield 260
    w.go(gift(w, 70, "bomb"))
    w.go(mites(w, 120, 16, 5, 90, 1.8, 120, 4))
    yield 300
    w.go(turrets(w, [40, 100, 140, 200], 15))
    w.go(miner(w, "left", 70))
    yield 200
    w.go(worm(w, 0, 10, side="left"))
    w.go(worm(w, 0, 10, side="right"))
    yield 260
    w.go(glitches(w, 3))
    w.go(phishers(w, [60, 120, 180], 15))
    yield 200
    w.go(popup(w, 60, 60))
    w.go(popup(w, 180, 90))
    w.go(gift(w, 120))
    yield 240
    yield from calm(w, 300)


def stage5(w):
    yield 60
    w.go(bug_line(w, 7, 50))
    w.go(turrets(w, [30, 210]))
    yield 160
    w.go(glitches(w, 3, 40))
    w.go(mite_dive(w, "right", 14, 4, 2.6))
    yield 180
    w.go(worm(w, 0, 10, side="left"))
    w.go(miner(w, "right", 60))
    yield 220
    w.go(gift(w, 120))
    w.go(popup(w, 60, 70))
    w.go(popup(w, 180, 70))
    yield 240
    w.go(phishers(w, [rng.uniform(30, 210) for _ in range(6)], 12))
    w.go(circlers(w, 10, W / 2, 70))
    yield 260
    yield from calm(w, 200)
    yield from midboss(w, "pod", hp=420)
    yield 30
    w.go(gift(w, 60, "bomb"))
    w.go(bug_swoop(w, "left", 8, 8, 200))
    w.go(bug_swoop(w, "right", 8, 8, 130))
    yield 220
    w.go(worm(w, 60, 9))
    w.go(worm(w, 180, 9))
    w.go(glitches(w, 3, 50))
    yield 260
    w.go(miner(w, "left", 50))
    w.go(miner(w, "right", 100))
    w.go(turrets(w, [40, 120, 200]))
    yield 260
    w.go(gift(w, 180))
    w.go(bug_v(w, 70, 7, 1.2))
    w.go(bug_v(w, 170, 7, 1.2))
    yield 220
    w.go(turrets(w, [40, 200]))
    w.go(circlers(w, 10, 120, 70))
    w.go(mite_dive(w, "left", 16, 4, 2.8))
    yield 220
    w.go(glitches(w, 4, 30))
    w.go(miner(w, "left", 40))
    yield 220
    w.go(worm(w, 0, 12, side="right"))
    w.go(phishers(w, [rng.uniform(30, 210) for _ in range(6)], 12))
    yield 260
    w.go(popup(w, 60, 70))
    w.go(popup(w, 120, 50))
    w.go(popup(w, 180, 70))
    yield 280
    yield from calm(w, 200)
    yield from midboss(w, "life", hp=420)
    yield from calm(w, 240)


STAGES = [stage1, stage2, stage3, stage4, stage5]


def script(stage, w):
    return STAGES[stage % len(STAGES)](w)
