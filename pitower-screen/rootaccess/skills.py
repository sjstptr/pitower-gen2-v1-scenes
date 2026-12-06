"""The RAY TRACER's skills: PHOTON, NOVA, BLINK, TRACE and SUPERNOVA, each with variants that change
how it works, plus the GOLDEN SAMPLE powers that hook into them. Damage is always weapon damage x a
coefficient (1.0 = 100% weapon damage); World.damage adds COMPUTE, skill bonuses and crits."""
import math

import numpy as np

from .const import GH, GW

PHOTON, NOVA, BLINK, TRACE, SUPER, OTHER = range(6)
NAMES = ["photon", "nova", "blink", "trace", "super", "other"]
PROC = [1.0, 0.3, 0.5, 0.25, 0.15, 0.2]     # how much of life-per-hit and other on-hit effects each hit gets

NOVA_COST, BLINK_COST, SUPER_COST = 25.0, 12.0, 50.0
TRACE_START, TRACE_DRAIN = 4.0, 20.0
NOVA_CD, SUPER_CD, POTION_CD = 0.6, 9.0, 20.0
PRISM_COLS = [(1.5, 0.35, 0.3), (0.4, 1.4, 0.45), (0.45, 0.6, 1.6)]


class Bolt:
    __slots__ = ("x", "y", "vx", "vy", "life", "coef", "col", "pierce", "bounce", "hit", "skill", "big", "grow",
                 "count")

    def __init__(self, x, y, vx, vy, coef, col, life=0.9, pierce=0, bounce=0, skill=PHOTON, big=False, grow=0.0):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.coef, self.col, self.life, self.pierce, self.bounce = coef, col, life, pierce, bounce
        self.skill, self.big, self.grow = skill, big, grow
        self.hit = set()
        self.count = 0


class Ring:
    """An expanding ring of light that hits everything it passes once."""
    __slots__ = ("x", "y", "r", "rmax", "speed", "coef", "skill", "hit", "knock", "stun", "burn", "col", "delay",
                 "fade", "width", "cdr_left")

    def __init__(self, x, y, rmax, coef, skill, col, speed=16.0, knock=1.5, stun=0.0, burn=0.0, delay=0.0, width=1):
        self.x, self.y, self.r, self.rmax, self.speed = x, y, 0.0, rmax, speed
        self.coef, self.skill, self.col = coef, skill, col
        self.knock, self.stun, self.burn, self.delay = knock, stun, burn, delay
        self.hit = set()
        self.fade = 0.15
        self.width = width
        self.cdr_left = 2.0                         # WHITE DWARF: at most this much SUPERNOVA cooldown per ring


class Well:
    """Drags enemies towards a point: a SINGULARITY for a moment, or a BLACK HOLE that crushes them."""
    __slots__ = ("x", "y", "t", "t0", "reach", "pull", "coef", "tick", "kind")

    def __init__(self, x, y, t, reach, pull, coef=0.0, kind="sing"):
        self.x, self.y, self.t, self.t0, self.reach, self.pull, self.coef, self.kind = x, y, t, t, reach, pull, coef, kind
        self.tick = 0.25


class Decoy:
    __slots__ = ("x", "y", "t", "coef", "right")

    def __init__(self, x, y, t, coef, right):
        self.x, self.y, self.t, self.coef, self.right = x, y, t, coef, right


def _rot(x, y, a):
    c, s = math.cos(a), math.sin(a)
    return x * c - y * s, x * s + y * c


def solid(w, x, y):
    xi, yi = int(x), int(y)
    return not (0 <= xi < GW and 0 <= yi < GH) or w.d.solid[yi, xi]


# ---------------------------------------------------------------- aiming
def aim(w, act):
    """Where the skills go: the stick or mouse if aiming, else the nearest awake enemy roughly ahead,
    else the way the hero faces."""
    hero = w.hero
    a = act.get("aim")
    if a:
        m = math.hypot(*a)
        if m > 1e-6:
            return a[0] / m, a[1] / m, None
    h = w.horde
    n = h.n
    if n:
        pos = h.pos[:n]
        dx, dy = pos[:, 0] - hero.x, pos[:, 1] - hero.y
        d = np.hypot(dx, dy)
        xi = np.clip(pos[:, 0].astype(np.int32), 0, GW - 1)
        yi = np.clip(pos[:, 1].astype(np.int32), 0, GH - 1)
        ok = (d < 8.0) & w.visible[yi, xi] & h.awake[:n]
        if ok.any():
            cos = (dx * hero.fx + dy * hero.fy) / np.maximum(d, 1e-3)
            score = np.where(ok, d * (1.6 - 0.6 * cos), 1e9)
            i = int(np.argmin(score))
            m = float(d[i]) or 1.0
            return float(dx[i]) / m, float(dy[i]) / m, i
    return hero.fx, hero.fy, None


# ---------------------------------------------------------------- using skills
def use(w, act, dt):
    hero = w.hero
    fx, fy, _ = aim(w, act)
    busy = hero.charge > 0
    cdr = hero.cdr()
    want_trace = act.get("trace") and hero.unlocked("trace") and not busy
    if want_trace and (hero.channel or hero.power >= TRACE_START):
        if not hero.channel:
            hero.power -= TRACE_START
            hero.trace_t = 0.0
            w.sound("trace_on")
        hero.channel = True
        hero.fx, hero.fy = fx, fy
        trace(w, dt, fx, fy)
    else:
        if hero.channel:
            w.beams = []
        hero.channel = False
    if act.get("fire") and hero.cd["photon"] <= 0 and not busy and not hero.channel:
        hero.fx, hero.fy = fx, fy
        photon(w, fx, fy)
    if act.get("nova") and hero.unlocked("nova") and hero.cd["nova"] <= 0 and hero.power >= NOVA_COST and not busy:
        nova(w, cdr)
    if act.get("blink") and hero.unlocked("blink") and hero.blink_charges > 0 and hero.power >= BLINK_COST:
        mx, my = act.get("move", (0, 0))
        if math.hypot(mx, my) > 0.3:
            blink(w, mx, my)
        else:
            blink(w, fx, fy)
    if act.get("super") and hero.unlocked("super") and hero.cd["super"] <= 0 and hero.power >= SUPER_COST and not busy:
        supernova(w, fx, fy, cdr)
    potion(w, act)


def potion(w, act):
    """Square: a COOLANT flask, the same for every class."""
    hero = w.hero
    if act.get("potion") and hero.cd["potion"] <= 0 and hero.hp < hero.life_max:
        hero.cd["potion"] = POTION_CD
        hero.hp = min(hero.life_max, hero.hp + hero.life_max * 0.6)
        w.parts.burst(hero.x, hero.y, 10, 40, 2.0, (0.3, 1.3, 0.8), 0.7, up=60, grav=-20, rnd=w.nrnd)
        w.flashes.append([hero.x, hero.y, 2.5, (0.3, 1.0, 0.7), 0.4, 0.4])
        w.sound("heal")
        w.events.append(("potion", 0))
    elif act.get("potion") and hero.cd["potion"] > 0:
        w.sound("empty")


def ready(p, sk):
    """(usable now, fraction of its cooldown still to go) for the skill bar and the bot."""
    if sk == "blink":
        return (p.blink_charges > 0 and p.power >= BLINK_COST,
                0.0 if p.blink_charges > 0 else p.blink_cd / max(p.blink_recharge(), 0.01))
    if sk == "trace":
        return p.channel or p.power >= TRACE_START, 0.0
    if sk == "photon":
        return True, 0.0
    total = {"nova": NOVA_CD * p.cdr(), "super": SUPER_CD * p.cdr(), "potion": POTION_CD}[sk]
    ok = p.cd[sk] <= 0 and p.power >= {"nova": NOVA_COST, "super": SUPER_COST, "potion": 0.0}[sk]
    return ok, p.cd[sk] / max(total, 0.01)


def photon(w, fx, fy):
    hero = w.hero
    v = hero.variant["photon"]
    L = hero.legends
    rate = hero.st["aps"] * 3.0 * (1.3 if "overclock" in hero.buffs else 1.0)
    if v == 3:
        rate *= 0.7
    hero.cd["photon"] = 1.0 / rate
    sx, sy = hero.x + fx * 0.35, hero.y + fy * 0.35
    hero.photons += 1
    if "cannon" in L and hero.photons % 4 == 0:
        w.bolts.append(Bolt(sx, sy, fx * 10, fy * 10, 1.0, (1.5, 1.0, 0.45), 1.2, big=True))
        w.sound("cannon")
        return
    pierce = 99 if "fermi" in L else 0
    grow = 0.15 if "fermi" in L else 0.0
    if v == 1:                                   # SPLIT
        for a in (-0.24, 0.0, 0.24):
            dx, dy = _rot(fx, fy, a)
            w.bolts.append(Bolt(sx, sy, dx * 13, dy * 13, 0.38, (0.55, 1.0, 1.2), 0.75, pierce, grow=grow))
    elif v == 2:                                 # RICOCHET
        w.bolts.append(Bolt(sx, sy, fx * 13, fy * 13, 0.6, (0.45, 1.35, 0.85), 1.3, max(pierce, 1), bounce=2,
                            grow=grow))
    elif v == 3:                                 # COHERENT
        w.bolts.append(Bolt(sx, sy, fx * 17, fy * 17, 1.0, (1.35, 1.25, 0.8), 0.8, 99, grow=grow))
    else:
        w.bolts.append(Bolt(sx, sy, fx * 13, fy * 13, 0.55, (0.5, 0.95, 1.3), 0.9, pierce, grow=grow))
    w.sound("photon", 0.6)


def nova(w, cdr):
    hero = w.hero
    v = hero.variant["nova"]
    L = hero.legends
    hero.power -= NOVA_COST
    hero.cd["nova"] = NOVA_CD * cdr
    reach = 4.2 * (1.7 if "halo" in L else 1.0)
    burn = 0.8 if "halo" in L else 0.0
    col = (1.0, 0.6, 1.4)
    x, y = hero.x, hero.y
    if v == 1:                                   # SHOCKWAVE
        w.rings.append(Ring(x, y, reach, 2.2, NOVA, (1.3, 0.9, 0.5), knock=7.0, stun=1.0, burn=burn, width=2))
    elif v == 2:                                 # ECHO
        w.rings.append(Ring(x, y, reach, 2.2, NOVA, col, burn=burn))
        w.rings.append(Ring(x, y, reach, 2.2, NOVA, (0.7, 0.7, 1.5), burn=burn, delay=0.45))
    elif v == 3:                                 # SINGULARITY
        w.wells.append(Well(x, y, 0.32, 5.5, 16.0))
        w.rings.append(Ring(x, y, reach, 3.0, NOVA, (0.8, 0.5, 1.6), burn=burn, delay=0.32, width=2))
    else:
        w.rings.append(Ring(x, y, reach, 2.6, NOVA, col, burn=burn))
    w.flashes.append([x, y, 4.5, (0.7, 0.5, 1.0), 0.3, 0.3])
    w.parts.burst(x, y, 8, 50, 6.0, (0.9, 0.6, 1.4), 0.5, up=20, rnd=w.nrnd)
    w.events.append(("nova", 0))
    w.sound("nova")


def blink(w, dx, dy):
    hero = w.hero
    v = hero.variant["blink"]
    L = hero.legends
    m = math.hypot(dx, dy) or 1
    dx, dy = dx / m, dy / m
    ox, oy = hero.x, hero.y
    x, y = ox, oy
    w.parts.burst(x, y, 8, 30, 2.0, (0.4, 0.9, 1.3), 0.5, up=30, rnd=w.nrnd)
    for _ in range(20):                       # up to 5 tiles, stopping at walls
        nx, ny = x + dx * 0.25, y + dy * 0.25
        if not all(w.walkable(nx + ex, ny + ey) for ex, ey in ((0.22, 0), (-0.22, 0), (0, 0.22), (0, -0.22))):
            break
        x, y = nx, ny
        w.parts.burst(x, y, 8, 2, 0.6, (0.3, 0.8, 1.2), 0.4, up=10, grav=0, rnd=w.nrnd)
    hero.x, hero.y = x, y
    hero.power -= BLINK_COST
    hero.blink_charges -= 1
    if hero.blink_cd <= 0:
        hero.blink_cd = hero.blink_recharge()
    hero.inv = max(hero.inv, 0.35)
    if v == 1:                                   # SURGE: everything on the way gets hurt
        idx = _near_segment(w, ox, oy, x, y, 0.75)
        if len(idx):
            w.damage(idx, 3.0, BLINK, src=(ox, oy), knock=3.0)
            w.parts.burst((ox + x) / 2, (oy + y) / 2, 8, 30, 3.0, (0.5, 1.2, 1.4), 0.4, up=40, rnd=w.nrnd)
    elif v == 2:                                 # AFTERIMAGE
        w.decoys.append(Decoy(ox, oy, 3.0, 4.0, hero.right))
    if "quantum" in L:
        w.rings.append(Ring(x, y, 3.2, 2.0, OTHER, (0.5, 1.0, 1.4)))
    w.flashes.append([x, y, 3.0, (0.4, 0.8, 1.0), 0.25, 0.25])
    w.events.append(("blink", 0))
    w.sound("blink")


def supernova(w, fx, fy, cdr):
    hero = w.hero
    v = hero.variant["super"]
    hero.power -= SUPER_COST
    hero.cd["super"] = SUPER_CD * cdr
    if v == 2:                                   # BLACK HOLE, a little way ahead
        x, y = hero.x, hero.y
        for _ in range(14):
            nx, ny = x + fx * 0.25, y + fy * 0.25
            if not w.walkable(nx, ny):
                break
            x, y = nx, ny
        w.wells.append(Well(x, y, 3.0, 5.5, 7.0, coef=1.0, kind="hole"))
        w.flashes.append([x, y, 5.0, (0.6, 0.3, 1.0), 0.5, 0.5])
        w.events.append(("super", 0))
        w.sound("hole")
        return
    hero.charge = 0.45 if v == 0 else 0.25
    hero.charge0 = hero.charge
    hero.charge_kind = v
    w.events.append(("charge", 0))
    w.sound("charge")


def release(w):
    """The SUPERNOVA (or PULSAR) goes off once the charge-up is done."""
    hero = w.hero
    x, y = hero.x, hero.y
    if hero.charge_kind == 1:
        for k in range(3):
            w.rings.append(Ring(x, y, 3.8, 5.0, SUPER, (0.9, 0.8, 1.3), speed=24.0, knock=4.0, delay=0.35 * k,
                                width=2))
        w.shake = 3.0
    else:
        w.rings.append(Ring(x, y, 4.8, 12.0, SUPER, (1.0, 0.9, 1.2), speed=30.0, knock=9.0, width=3))
        w.parts.burst(x, y, 10, 380, 9.0, (0.8, 0.75, 1.2), 1.1, up=90, rnd=w.nrnd)
        w.parts.burst(x, y, 4, 150, 4.0, (1.2, 0.6, 0.25), 1.4, up=50, rnd=w.nrnd)
        w.shake = 6.0
        w.flash_screen = 0.2
    w.flashes.append([x, y, 8.0, (0.8, 0.75, 1.0), 0.6, 0.6])
    w.events.append(("super", 0))
    w.sound("super")


# ---------------------------------------------------------------- TRACE: a beam that bounces off walls
def ray(w, x, y, dx, dy, maxlen):
    """March through the tile grid: (hit x, hit y, distance, side) where side is 0 for a wall crossed
    going along x, 1 along y, or None if nothing was hit within maxlen."""
    sol = w.d.solid
    mx, my = int(x), int(y)
    stx = 1 if dx > 0 else -1
    sty = 1 if dy > 0 else -1
    tdx = abs(1.0 / dx) if abs(dx) > 1e-9 else 1e9
    tdy = abs(1.0 / dy) if abs(dy) > 1e-9 else 1e9
    sx = ((mx + 1 - x) if dx > 0 else (x - mx)) * tdx
    sy = ((my + 1 - y) if dy > 0 else (y - my)) * tdy
    while True:
        if sx < sy:
            t, side = sx, 0
            sx += tdx
            mx += stx
        else:
            t, side = sy, 1
            sy += tdy
            my += sty
        if t >= maxlen:
            return x + dx * maxlen, y + dy * maxlen, maxlen, None
        if not (0 <= mx < GW and 0 <= my < GH) or sol[my, mx]:
            t = max(0.0, t - 0.02)
            return x + dx * t, y + dy * t, t, side


def beam_path(w, fx, fy):
    hero = w.hero
    v = hero.variant["trace"]
    L = hero.legends
    bounces = (3 if v == 3 else 1) + (3 if "mirror" in L else 0)
    step = 1.0 + (0.3 if v == 3 else 0.0) + (0.3 if "mirror" in L else 0.0)
    col = (1.5, 0.65, 0.25) if v == 2 else (0.75, 1.15, 1.5)
    segs = []

    def cast(x, y, dx, dy, length, bounces, mult, col, split):
        while length > 0.05:
            hx, hy, t, side = ray(w, x, y, dx, dy, length)
            segs.append((x, y, hx, hy, mult, col))
            length -= t
            if side is None or bounces <= 0:
                return
            if side == 0:
                dx = -dx
            else:
                dy = -dy
            x, y = hx, hy
            bounces -= 1
            mult *= step
            if split:
                for a, c in zip((-0.35, 0.0, 0.35), PRISM_COLS):
                    rx, ry = _rot(dx, dy, a)
                    cast(x, y, rx, ry, length, bounces, mult * 0.7, c, False)
                return

    cast(hero.x + fx * 0.3, hero.y + fy * 0.3, fx, fy, 10.0, bounces, 1.0, col, v == 1)
    return segs


def trace(w, dt, fx, fy):
    hero = w.hero
    hero.power -= TRACE_DRAIN * dt
    if hero.power <= 0:
        hero.power = 0
        hero.channel = False
        w.beams = []
        return
    segs = beam_path(w, fx, fy)
    w.beams = segs
    w.sound("trace", 0.5, gap=7)
    hero.trace_t -= dt
    if hero.trace_t > 0:
        return
    hero.trace_t += 0.12
    h = w.horde
    n = h.n
    if not n:
        return
    P = h.pos[:n]
    rad = h.rad[:n] + 0.2
    best = np.zeros(n, np.float32)
    for x0, y0, x1, y1, mult, _ in segs:
        lo_x, hi_x = min(x0, x1) - 1, max(x0, x1) + 1
        lo_y, hi_y = min(y0, y1) - 1, max(y0, y1) + 1
        cand = np.nonzero((P[:, 0] > lo_x) & (P[:, 0] < hi_x) & (P[:, 1] > lo_y) & (P[:, 1] < hi_y))[0]
        if not len(cand):
            continue
        d = _seg_dist(P[cand], x0, y0, x1, y1)
        t = cand[d < rad[cand]]
        best[t] = np.maximum(best[t], mult)
    idx = np.nonzero(best > 0)[0]
    if len(idx):
        w.damage(idx, 0.3 * best[idx], TRACE, burn=(2.0 if hero.variant["trace"] == 2 else 0.0))
        for i in idx[:6]:
            w.parts.burst(float(P[i, 0]), float(P[i, 1]), 9, 3, 2.0, segs[0][5], 0.25, up=30, rnd=w.nrnd)


def _seg_dist(P, x0, y0, x1, y1):
    ex, ey = x1 - x0, y1 - y0
    L2 = ex * ex + ey * ey or 1e-6
    t = np.clip(((P[:, 0] - x0) * ex + (P[:, 1] - y0) * ey) / L2, 0, 1)
    return np.hypot(P[:, 0] - (x0 + t * ex), P[:, 1] - (y0 + t * ey))


def _near_segment(w, x0, y0, x1, y1, r):
    h = w.horde
    n = h.n
    if not n:
        return np.zeros(0, np.int64)
    d = _seg_dist(h.pos[:n], x0, y0, x1, y1)
    return np.nonzero(d < r + h.rad[:n])[0]


# ---------------------------------------------------------------- what's in flight
def update_bolts(w, dt):
    h = w.horde
    alive = []
    for b in w.bolts:
        b.life -= dt
        if b.life <= 0:
            if b.big:
                w.blast(b.x, b.y, 1.6, 4.0, PHOTON, (1.4, 0.9, 0.4))
            continue
        nx, ny = b.x + b.vx * dt, b.y + b.vy * dt
        if solid(w, nx, ny):
            if b.bounce > 0:
                bx, by = solid(w, nx, b.y), solid(w, b.x, ny)
                if bx:
                    b.vx = -b.vx
                if by:
                    b.vy = -b.vy
                if not bx and not by:
                    b.vx, b.vy = -b.vx, -b.vy
                b.bounce -= 1
                b.hit.clear()
                w.parts.burst(b.x, b.y, 8, 6, 2.0, b.col, 0.3, up=30, rnd=w.nrnd)
                alive.append(b)
                continue
            if b.big:
                w.blast(b.x, b.y, 1.6, 4.0, PHOTON, (1.4, 0.9, 0.4))
            w.parts.burst(b.x, b.y, 8, 8, 2.5, b.col, 0.3, up=30, rnd=w.nrnd)
            w.flashes.append([b.x, b.y, 1.5, tuple(min(1, c) for c in b.col), 0.1, 0.1])
            continue
        b.x, b.y = nx, ny
        alive.append(b)
    w.bolts = alive
    n = h.n
    if not (n and alive):
        return
    bp = np.array([(b.x, b.y) for b in alive], np.float32)
    d2 = ((h.pos[None, :n, :] - bp[:, None, :]) ** 2).sum(-1)
    rad = h.rad[:n] + 0.12
    hits = d2 < (rad * rad)[None, :]
    if not hits.any():
        return
    gone = set()
    uid = h.uid
    for bi, ei in zip(*np.nonzero(hits)):
        b = alive[bi]
        u = int(uid[ei])
        if bi in gone or u in b.hit:
            continue
        b.hit.add(u)
        coef = b.coef * (1 + b.grow * b.count)
        b.count += 1
        w.damage(np.array([ei]), coef, b.skill, src=(b.x - b.vx, b.y - b.vy), knock=1.6)
        w.parts.burst(float(h.pos[ei, 0]), float(h.pos[ei, 1]), 9, 6, 2.6, b.col, 0.3, up=40, rnd=w.nrnd)
        if b.big:
            w.blast(b.x, b.y, 1.6, 4.0, PHOTON, (1.4, 0.9, 0.4))
            gone.add(bi)
        elif b.pierce <= 0:
            gone.add(bi)
        else:
            b.pierce -= 1
    if gone:
        w.bolts = [b for i, b in enumerate(alive) if i not in gone]


def update_rings(w, dt):
    h = w.horde
    hero = w.hero
    keep = []
    for rg in w.rings:
        if rg.delay > 0:
            rg.delay -= dt
            if rg.delay <= 0:
                w.parts.burst(rg.x, rg.y, 8, 30, 5.0, rg.col, 0.4, up=20, rnd=w.nrnd)
                w.flashes.append([rg.x, rg.y, rg.rmax, tuple(min(1.0, c) for c in rg.col), 0.25, 0.25])
                w.sound("nova" if rg.skill == NOVA else "boom_s", 0.7)
            keep.append(rg)
            continue
        if rg.r >= rg.rmax:
            rg.fade -= dt
            if rg.fade > 0:
                keep.append(rg)
            continue
        rg.r = min(rg.rmax, rg.r + rg.speed * dt)
        keep.append(rg)
        n = h.n
        if not n:
            continue
        d = np.hypot(h.pos[:n, 0] - rg.x, h.pos[:n, 1] - rg.y)
        m = d <= rg.r + h.rad[:n]
        if rg.hit:
            m &= ~np.isin(h.uid[:n], np.fromiter(rg.hit, np.int32, len(rg.hit)))
        idx = np.nonzero(m)[0]
        if not len(idx):
            continue
        rg.hit.update(int(u) for u in h.uid[idx])
        w.damage(idx, rg.coef, rg.skill, src=(rg.x, rg.y), knock=rg.knock, stun=rg.stun, burn=rg.burn)
        if rg.skill == NOVA and "dwarf" in hero.legends and rg.cdr_left > 0:
            cut = min(rg.cdr_left, 0.2 * len(idx))
            rg.cdr_left -= cut
            hero.cd["super"] = max(0.0, hero.cd["super"] - cut)
    w.rings = keep


def update_wells(w, dt):
    keep = []
    for wl in w.wells:
        wl.t -= dt
        if wl.kind == "hole":
            wl.tick -= dt
            if wl.tick <= 0:
                wl.tick += 0.25
                h = w.horde
                n = h.n
                if n:
                    d = np.hypot(h.pos[:n, 0] - wl.x, h.pos[:n, 1] - wl.y)
                    idx = np.nonzero(d < 1.7 + h.rad[:n])[0]
                    if len(idx):
                        w.damage(idx, wl.coef, SUPER)
            # light falling in
            a = w.nrnd.uniform(0, 6.283, 4)
            r = w.nrnd.uniform(2.0, 3.5, 4)
            pt = w.parts
            for k in range(4):
                if pt.n < pt.CAP:
                    i = pt.n
                    pt.p[i] = (wl.x + math.cos(a[k]) * r[k], wl.y + math.sin(a[k]) * r[k], 8)
                    pt.v[i] = (-math.cos(a[k]) * r[k] * 2.2, -math.sin(a[k]) * r[k] * 2.2, 0)
                    pt.life[i] = pt.life0[i] = 0.45
                    pt.col[i] = (0.7, 0.45, 1.4)
                    pt.grav[i] = 0
                    pt.n += 1
        if wl.t > 0:
            keep.append(wl)
        elif wl.kind == "hole":
            w.blast(wl.x, wl.y, 2.2, 3.0, SUPER, (0.8, 0.5, 1.4))
    w.wells = keep


def update_decoys(w, dt):
    keep = []
    for dc in w.decoys:
        dc.t -= dt
        if dc.t > 0:
            keep.append(dc)
        else:
            w.blast(dc.x, dc.y, 2.4, dc.coef, BLINK, (0.5, 1.0, 1.4))
    w.decoys = keep
