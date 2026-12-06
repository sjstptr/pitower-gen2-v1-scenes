"""The OVERCLOCKER's skills: HAMMER, THERMAL SPIKE, BOOST, FAN SPIN and LN2, their variants, HEAT, and the
GOLDEN SAMPLE powers that hook into them.

He fights up close. HAMMER and BOOST hits build HEAT (up to 100, kept in hero.power), and every point of
HEAT adds 0.25% to all his damage; THERMAL SPIKE and FAN SPIN spend it, and LN2 vents the lot in one big
freeze that hits harder the hotter he was. HEAT cools off once he stops hitting things. The slots, damage
and coefficients work as in skills.py (1.0 = 100% weapon damage)."""
import math

import numpy as np

from .const import BOSS
from .skills import BLINK, NOVA, PHOTON, POTION_CD, SUPER, TRACE, Bolt, Ring, _near_segment, aim, potion

HEAT_MAX = 100.0
HEAT_HIT = 4.0                 # per enemy a HAMMER swing or BOOST hits, counting up to 3
HEAT_IDLE, HEAT_DECAY = 2.0, 6.0
HEAT_DAMAGE = 0.0025           # +0.25% damage per point of HEAT
SPIKE_COST, SPIKE_CD = 25.0, 0.8
SPIN_START, SPIN_DRAIN, SPIN_TICK = 10.0, 14.0, 0.2
LN2_CD = 12.0
BOOST_SPEED, BOOST_LEN = 26.0, 5.0
ORANGE = (1.5, 0.6, 0.2)
FIRE = (1.6, 0.45, 0.12)
ICE = (0.55, 1.1, 1.6)
STEEL = (1.0, 1.2, 1.45)
CHAINS_PER_FRAME = 6


class Field:
    """A patch of molten floor that burns whatever stands in it."""
    __slots__ = ("x", "y", "r", "t", "t0", "coef", "tick", "skill")

    def __init__(self, x, y, r, t, coef, skill):
        self.x, self.y, self.r, self.t, self.t0, self.coef, self.skill = x, y, r, t, t, coef, skill
        self.tick = 0.0


class Quake:
    """A shockwave ripping along the floor, hitting everything it passes once."""
    __slots__ = ("x", "y", "dx", "dy", "left", "coef", "hit", "skill")
    SPEED = 16.0

    def __init__(self, x, y, dx, dy, length, coef, skill=PHOTON):
        self.x, self.y, self.dx, self.dy, self.left, self.coef, self.skill = x, y, dx, dy, length, coef, skill
        self.hit = set()


def ln2_cd(p):
    return LN2_CD * p.cdr() * (0.5 if "dewar" in p.legends else 1.0)


def ready(p, sk):
    """(usable now, fraction of its cooldown still to go) for the skill bar and the bot."""
    if sk == "blink":
        return p.blink_charges > 0, (0.0 if p.blink_charges > 0 else p.blink_cd / max(p.blink_recharge(), 0.01))
    if sk == "trace":
        return p.channel or p.power >= SPIN_START, 0.0
    if sk == "photon":
        return True, 0.0
    total = {"nova": SPIKE_CD * p.cdr(), "super": ln2_cd(p), "potion": POTION_CD}[sk]
    ok = p.cd[sk] <= 0 and (sk != "nova" or p.power >= SPIKE_COST)
    return ok, p.cd[sk] / max(total, 0.01)


def add_heat(w, k):
    """HAMMER or BOOST hit k enemies: HEAT goes up (and THERMAL PASTE heals at full HEAT)."""
    p = w.hero
    gain = (HEAT_HIT + p.st["watts"]) * min(k, 3) * (2.0 if "prefetch" in p.buffs else 1.0)
    if "paste" in p.legends:
        if p.power >= HEAT_MAX - 0.5:
            p.hp = min(p.life_max, p.hp + p.life_max * 0.01 * min(k, 3))
        gain *= 2
    p.power = min(HEAT_MAX, p.power + gain)


def cool(w, dt):
    """Called every frame for the OVERCLOCKER: HEAT drains away once he hasn't hit anything for a while."""
    p = w.hero
    p.heat_t += dt
    if p.heat_t > HEAT_IDLE and not p.channel:
        p.power = max(0.0, p.power - HEAT_DECAY * dt)
    p.swing_t = max(0.0, p.swing_t - dt)
    if p.power > 60 and w.rnd.random() < (p.power - 60) / 40 * 0.5:      # running hot: embers come off him
        w.parts.burst(p.x + w.rnd.uniform(-0.2, 0.2), p.y + w.rnd.uniform(-0.2, 0.2), 12, 1, 0.4, ORANGE, 0.6,
                      up=40, grav=-40, rnd=w.nrnd)


# ---------------------------------------------------------------- using skills
def use(w, act, dt):
    hero = w.hero
    if hero.dash > 0:                            # mid-BOOST: nothing else until it's done
        return
    fx, fy, _ = aim(w, act)
    want_spin = act.get("trace") and hero.unlocked("trace")
    if want_spin and (hero.channel or hero.power >= SPIN_START):
        if not hero.channel:
            hero.power -= SPIN_START
            hero.trace_t = 0.0
            w.sound("spin_on")
        hero.channel = True
        spin(w, dt)
    elif hero.channel:
        hero.channel = False
    if act.get("fire") and hero.cd["photon"] <= 0 and not hero.channel:
        hero.fx, hero.fy = fx, fy
        hammer(w, fx, fy)
    if act.get("nova") and hero.unlocked("nova") and hero.cd["nova"] <= 0 and hero.power >= SPIKE_COST:
        hero.power -= SPIKE_COST
        hero.cd["nova"] = SPIKE_CD * hero.cdr()
        spike(w, hero.x, hero.y)
    if act.get("blink") and hero.unlocked("blink") and hero.blink_charges > 0:
        mx, my = act.get("move", (0, 0))
        if math.hypot(mx, my) > 0.3:
            boost(w, mx, my)
        else:
            boost(w, fx, fy)
    if act.get("super") and hero.unlocked("super") and hero.cd["super"] <= 0:
        ln2(w)
    potion(w, act)


def _arc(w, x, y, fx, fy, reach, half):
    """Enemies within `reach` of (x, y) and within `half` radians of the direction (fx, fy)."""
    h = w.horde
    n = h.n
    if not n:
        return np.zeros(0, np.int64)
    dx, dy = h.pos[:n, 0] - x, h.pos[:n, 1] - y
    d = np.hypot(dx, dy)
    near = d < reach + h.rad[:n]
    if half >= math.pi:
        return np.nonzero(near)[0]
    cos = (dx * fx + dy * fy) / np.maximum(d, 1e-3)
    return np.nonzero(near & ((cos > math.cos(half)) | (d < 0.6)))[0]


def hammer(w, fx, fy):
    hero = w.hero
    v = hero.variant["photon"]
    L = hero.legends
    rate = hero.st["aps"] * 1.5 * (1.3 if "overclock" in hero.buffs else 1.0)
    hero.cd["photon"] = 1.0 / rate
    hero.swings += 1
    hero.swing_t = 0.18
    wide = v == 1
    reach, half = (1.9, math.pi) if wide else (1.8, 0.96)
    coef = 0.8 if wide else 1.0
    if v == 3:                                   # RED LINE
        coef *= 1 + hero.power / HEAT_MAX
    x, y = hero.x, hero.y
    idx = _arc(w, x, y, fx, fy, reach, half)
    if len(idx):
        w.damage(idx, coef, PHOTON, src=(x, y), knock=1.4)
        add_heat(w, len(idx))
        P = w.horde.pos
        for i in idx[:4]:
            w.parts.burst(float(P[i, 0]), float(P[i, 1]), 9, 6, 2.8, ORANGE, 0.3, up=50, rnd=w.nrnd)
        w.shake = max(w.shake, 1.2)
    w.swings.append([x, y, math.atan2(fy, fx), half, reach, 0.16, 0.16, 1.0 + 0.6 * (v == 3) * hero.power / HEAT_MAX])
    third = v == 2 and hero.swings % 3 == 0
    if third or "delid" in L:                    # AFTERSHOCK, THE DELIDDER
        w.quakes.append(Quake(x + fx * 0.5, y + fy * 0.5, fx, fy, 5.0, 1.6 if third else 1.0))
        w.sound("quake", 0.6)
    w.sound("swing", 0.7)


def spike(w, x, y, mult=1.0):
    """THERMAL SPIKE: slam the floor, and a ring of fire bursts out from (x, y)."""
    hero = w.hero
    v = hero.variant["nova"]
    L = hero.legends
    reach = 3.2 * (1.7 if "bios" in L else 1.0)
    coef = 2.4 * (1.5 if "bios" in L else 1.0) * mult
    if v == 2:                                   # OVERPRESSURE
        w.rings.append(Ring(x, y, reach, coef, NOVA, (1.6, 0.75, 0.3), speed=14.0, knock=7.0, stun=1.0, burn=1.0,
                            width=2))
    else:
        w.rings.append(Ring(x, y, reach, coef, NOVA, FIRE, speed=14.0, knock=2.0, burn=1.0, width=2))
    if v == 1:                                   # MELTDOWN
        w.fields.append(Field(x, y, reach * 0.8, 3.0, 0.3, NOVA))
    w.flashes.append([x, y, reach + 1.0, (1.0, 0.45, 0.15), 0.35, 0.35])
    w.parts.burst(x, y, 4, 40, reach * 1.6, FIRE, 0.6, up=70, rnd=w.nrnd)
    w.parts.burst(x, y, 2, 16, 1.5, (1.5, 1.0, 0.4), 0.8, up=110, grav=120, rnd=w.nrnd)
    w.shake = max(w.shake, 2.5)
    w.events.append(("nova", 0))
    w.sound("spike")


def boost(w, dx, dy):
    hero = w.hero
    m = math.hypot(dx, dy) or 1.0
    hero.dash_dir = (dx / m, dy / m)
    hero.dash = BOOST_LEN / BOOST_SPEED
    hero.dash_hit = set()
    hero.dash_trail = 0.0
    hero.channel = False                         # BOOST cuts a FAN SPIN short
    hero.fx, hero.fy = dx / m, dy / m
    hero.blink_charges -= 1
    if hero.blink_cd <= 0:
        hero.blink_cd = hero.blink_recharge()
    hero.inv = max(hero.inv, hero.dash + 0.12)
    w.parts.burst(hero.x, hero.y, 6, 14, 2.5, (1.5, 1.1, 0.4), 0.4, up=30, rnd=w.nrnd)
    w.events.append(("blink", 0))
    w.sound("boost")


def dash_step(w, dt):
    """Move the hero along a BOOST for one frame, smashing what's in the way."""
    hero = w.hero
    v = hero.variant["blink"]
    dx, dy = hero.dash_dir
    step = BOOST_SPEED * min(dt, hero.dash)
    ox, oy = hero.x, hero.y
    hero.x, hero.y = w._move_body(ox, oy, dx * step, dy * step, hero.R)
    hero.dash -= dt
    moved = math.hypot(hero.x - ox, hero.y - oy)
    hero.walking = True
    hero.anim += dt * 20
    idx = _near_segment(w, ox, oy, hero.x, hero.y, 0.75)
    if len(idx):
        uid = w.horde.uid
        idx = np.array([i for i in idx if int(uid[i]) not in hero.dash_hit], np.int64)
    if len(idx):
        hero.dash_hit.update(int(u) for u in w.horde.uid[idx])
        ram = v == 1
        w.damage(idx, 2.8 if ram else 1.6, BLINK, src=(ox - dx, oy - dy), knock=5.0, stun=1.5 if ram else 0.3)
        add_heat(w, len(idx))
        w.shake = max(w.shake, 2.0 if ram else 1.2)
        w.sound("ram", 0.7, gap=4)
    w.parts.burst(hero.x - dx * 0.3, hero.y - dy * 0.3, 6, 4, 0.8, (1.5, 0.9, 0.3), 0.3, up=10, grav=0, rnd=w.nrnd)
    if v == 2:                                   # AFTERBURN: fire left behind every tile or so
        hero.dash_trail += moved
        if hero.dash_trail >= 0.9:
            hero.dash_trail = 0.0
            w.fields.append(Field(hero.x, hero.y, 1.1, 2.5, 0.25, BLINK))
    if hero.dash <= 0 or moved < step * 0.3:
        hero.dash = 0.0
        w.flashes.append([hero.x, hero.y, 2.5, (1.0, 0.7, 0.3), 0.2, 0.2])
        if "nitro" in hero.legends:
            spike(w, hero.x, hero.y, 0.8)


def spin(w, dt):
    hero = w.hero
    v = hero.variant["trace"]
    L = hero.legends
    hero.power -= SPIN_DRAIN * (0.5 if "waterblock" in L else 1.0) * dt
    if hero.power <= 0:
        hero.power = 0.0
        hero.channel = False
        return
    hero.spin_a += dt * 20
    w.sound("spin", 0.5, gap=7)
    reach = 2.6 if v == 3 else 1.9
    h = w.horde
    n = h.n
    x, y = hero.x, hero.y
    if v == 1 and n:                             # VORTEX: drag everyone nearby in
        dx, dy = x - h.pos[:n, 0], y - h.pos[:n, 1]
        d = np.maximum(np.hypot(dx, dy), 0.2)
        pull = (d < 4.5) & (d > 0.9) & (h.kind[:n] != BOSS)
        k = 6.0 * dt * np.where(h.rank[:n] > 0, 0.5, 1.0)
        P = h.pos[:n]
        P[pull, 0] += dx[pull] / d[pull] * np.minimum(k[pull], d[pull] - 0.8)
        P[pull, 1] += dy[pull] / d[pull] * np.minimum(k[pull], d[pull] - 0.8)
    hero.trace_t -= dt
    if hero.trace_t > 0:
        return
    hero.trace_t += SPIN_TICK
    if v == 2:                                   # BLADE STORM
        for a in (hero.spin_a, hero.spin_a + math.pi):
            c, s = math.cos(a), math.sin(a)
            w.bolts.append(Bolt(x + c * 0.4, y + s * 0.4, c * 11, s * 11, 0.45, STEEL, 0.6, pierce=1, skill=TRACE))
    if not n:
        return
    d = np.hypot(h.pos[:n, 0] - x, h.pos[:n, 1] - y)
    idx = np.nonzero(d < reach + h.rad[:n])[0]
    if len(idx):
        w.damage(idx, 0.5 * (1.4 if v == 3 else 1.0), TRACE, src=(x, y), knock=0.8)
        if "waterblock" in L:
            hero.hp = min(hero.life_max, hero.hp + hero.life_max * 0.004 * min(len(idx), 5))
        for i in idx[:3]:
            w.parts.burst(float(h.pos[i, 0]), float(h.pos[i, 1]), 9, 3, 2.0, STEEL, 0.25, up=30, rnd=w.nrnd)


def ln2(w):
    hero = w.hero
    v = hero.variant["super"]
    heat = hero.power
    hero.power = 0.0
    hero.cd["super"] = ln2_cd(hero)
    k = 2.0 if "dewar" in hero.legends else 1.0
    x, y = hero.x, hero.y
    w.rings.append(Ring(x, y, 5.0, 6.0 * (1 + heat / HEAT_MAX), SUPER, ICE, speed=22.0, knock=1.5, stun=2.5 * k,
                        width=3))
    if v == 1:                                   # COLD BOOT
        hero.buffs["overclock"] = max(hero.buffs.get("overclock", 0.0), 6.0)
    w.parts.burst(x, y, 6, 120, 7.0, ICE, 1.3, up=40, grav=-15, rnd=w.nrnd)
    w.parts.burst(x, y, 14, 40, 3.0, (1.2, 1.4, 1.6), 0.9, up=80, grav=40, rnd=w.nrnd)
    if heat > 5:                                 # the vented HEAT goes up as steam
        w.parts.burst(x, y, 16, int(10 + heat / 3), 1.5, (1.4, 0.7, 0.4), 1.0, up=120, grav=-40, rnd=w.nrnd)
    w.flashes.append([x, y, 8.0, (0.6, 0.9, 1.0), 0.6, 0.6])
    w.flash_screen = 0.15
    w.shake = 5.0
    w.events.append(("super", 0))
    w.sound("freeze")


def frozen(w, idx, k=1.0):
    """LN2 hit these: they stay frosted for a while (THERMAL SHOCK makes them take double damage)."""
    h = w.horde
    t = (4.0 if w.hero.variant["super"] == 2 else 2.5) * (2.0 if "dewar" in w.hero.legends else 1.0)
    h.cold[idx] = np.maximum(h.cold[idx], t * k)


# ---------------------------------------------------------------- what's on the floor
def update(w, dt):
    """Swing arcs, shockwaves, molten floor and frost: called every frame (cheap when there's none)."""
    h = w.horde
    n = h.n
    if n:
        c = h.cold[:n]
        np.subtract(c, dt, out=c)
        np.maximum(c, 0.0, out=c)
    if w.swings:
        for sw in w.swings:
            sw[5] -= dt
        w.swings = [sw for sw in w.swings if sw[5] > 0]
    if w.quakes:
        keep = []
        for q in w.quakes:
            step = min(q.left, Quake.SPEED * dt)
            nx, ny = q.x + q.dx * step, q.y + q.dy * step
            if not w.walkable(nx, ny):
                w.parts.burst(q.x, q.y, 4, 10, 2.0, (1.2, 0.8, 0.5), 0.4, up=50, rnd=w.nrnd)
                continue
            if n:
                idx = _near_segment(w, q.x, q.y, nx, ny, 0.6)
                if len(idx) and q.hit:
                    idx = idx[~np.isin(h.uid[idx], np.fromiter(q.hit, np.int32, len(q.hit)))]
                if len(idx):
                    q.hit.update(int(u) for u in h.uid[idx])
                    w.damage(idx, q.coef, q.skill, src=(q.x, q.y), knock=3.0, stun=0.3)
            q.x, q.y, q.left = nx, ny, q.left - step
            w.parts.burst(q.x, q.y, 2, 3, 1.4, (1.3, 0.75, 0.35), 0.35, up=60, grav=200, rnd=w.nrnd)
            if q.left > 0.05:
                keep.append(q)
        w.quakes = keep
    if w.fields:
        keep = []
        for f in w.fields:
            f.t -= dt
            f.tick -= dt
            if f.tick <= 0 and n:
                f.tick += 0.25
                d = np.hypot(h.pos[:n, 0] - f.x, h.pos[:n, 1] - f.y)
                idx = np.nonzero(d < f.r + h.rad[:n] * 0.5)[0]
                if len(idx):
                    w.damage(idx, f.coef, f.skill)
            if w.rnd.random() < 0.5:
                a, r = w.rnd.uniform(0, 6.283), w.rnd.uniform(0, f.r)
                w.parts.burst(f.x + math.cos(a) * r, f.y + math.sin(a) * r, 2, 1, 0.3, FIRE, 0.6, up=25, grav=-20,
                              rnd=w.nrnd)
            if f.t > 0:
                keep.append(f)
        w.fields = keep
