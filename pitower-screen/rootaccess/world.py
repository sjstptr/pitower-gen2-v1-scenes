"""One floor of the machine: the dungeon, the hero, the horde in its packs, everything in
flight, the loot on the floor, caches, PATCH shrines, the way down, and (on the last page) THE OOM
KILLER. The game wraps a World per floor; the hero carries over between them."""
import math
import random
import time

import numpy as np

from . import items, skills, skills_oc
from .boss import spawn_boss
from .classes import OC
from .const import (BLOAT, BOSS, BOSS_PAGE, CHAMPION, GH, GW, HH, HW, KINDS, MINION, NORMAL, POWERS, RANK_DMG,
                    RANK_HP, RANK_XP, RARE, RARE_A, RARE_B, RING_DMG, RING_HP, RING_LOOT, RING_XP, SPAM, THREAD,
                    ZOMBIE)
from .dungeon import Dungeon, fov
from .horde import KCOL, KDMG, KHP, KRAD, KXP, Horde, Shots, think

SIGHT = 9                         # how far the hero sees, in tiles
BUFF_TIME = 45.0
PATCHES = {                       # PATCH shrines: name, what it does, colour
    "overclock": ("PATCH: OVERCLOCK", "+30% ATTACK AND MOVE SPEED", (255, 150, 60)),
    "turbo": ("PATCH: TURBO", "+50% DAMAGE", (255, 80, 90)),
    "ecc": ("PATCH: ECC", "REGENERATE, TAKE 25% LESS DAMAGE", (90, 255, 140)),
    "prefetch": ("PATCH: PREFETCH", "FASTER COOLDOWNS, DOUBLE POWER", (110, 170, 255)),
}
WHITE, CRIT = (235, 235, 240), (255, 220, 60)


def proj(x, y):
    return (x - y) * HW, (x + y) * HH


def screen_to_world(u, v):
    """A direction on screen (x right, y down) as a world direction of the same strength."""
    m = math.hypot(u, v)
    if m < 1e-6:
        return 0.0, 0.0
    wx, wy = (u + 2 * v) / 2, (2 * v - u) / 2
    k = m / math.hypot(wx, wy)
    return wx * k, wy * k


class Particles:
    CAP = 5000

    def __init__(self):
        n = self.CAP
        self.n = 0
        self.p = np.zeros((n, 3), np.float32)      # world x, world y, height in pixels
        self.v = np.zeros((n, 3), np.float32)
        self.life = np.zeros(n, np.float32)
        self.life0 = np.ones(n, np.float32)
        self.col = np.zeros((n, 3), np.float32)    # 0..1, may go over 1 for hot sparks
        self.grav = np.zeros(n, np.float32)

    def burst(self, x, y, z, count, speed, col, life, up=40.0, grav=160.0, spread=1.0, rnd=np.random):
        count = min(count, self.CAP - self.n)
        if count <= 0:
            return
        i, j = self.n, self.n + count
        a = rnd.uniform(0, 6.283, count)
        s = rnd.uniform(0.25, 1.0, count) * speed
        self.p[i:j, 0] = x + rnd.uniform(-0.1, 0.1, count) * spread
        self.p[i:j, 1] = y + rnd.uniform(-0.1, 0.1, count) * spread
        self.p[i:j, 2] = z
        self.v[i:j, 0] = np.cos(a) * s
        self.v[i:j, 1] = np.sin(a) * s
        self.v[i:j, 2] = rnd.uniform(0.3, 1.0, count) * up
        lf = rnd.uniform(0.5, 1.0, count) * life
        self.life[i:j] = lf
        self.life0[i:j] = lf
        self.col[i:j] = col
        self.grav[i:j] = grav
        self.n = j

    def update(self, dt):
        n = self.n
        if not n:
            return
        p, v = self.p[:n], self.v[:n]
        p += v * dt
        v[:, 2] -= self.grav[:n] * dt
        low = p[:, 2] < 0
        if low.any():                    # bounce on the floor, losing most of the energy
            p[low, 2] = 0
            v[low, 2] *= -0.35
            v[low, :2] *= 0.55
        v[:, :2] *= 0.985
        self.life[:n] -= dt
        keep = self.life[:n] > 0
        if not keep.all():
            k = int(keep.sum())
            for a in (self.p, self.v, self.life, self.life0, self.col, self.grav):
                a[:k] = a[:n][keep]
            self.n = k


class Drop:
    """Something on the floor: an item, a COOLANT orb or a pile of bytes. Pops out with a little hop."""
    __slots__ = ("x", "y", "z", "vx", "vy", "vz", "kind", "item", "amount", "t")

    def __init__(self, x, y, kind, item=None, amount=0, rnd=random):
        a = rnd.uniform(0, 6.283)
        s = rnd.uniform(0.6, 2.4)
        self.x, self.y, self.z = x, y, 6.0
        self.vx, self.vy, self.vz = math.cos(a) * s, math.sin(a) * s, rnd.uniform(45, 70)
        self.kind, self.item, self.amount = kind, item, amount
        self.t = 0.0


class Hazard:
    """Danger on the floor: a mortar shell or SIGKILL about to land (delay), or a corrupted pool."""
    __slots__ = ("kind", "x", "y", "r", "delay", "delay0", "life", "dmg", "src")

    def __init__(self, kind, x, y, r, delay, life, dmg, src=None):
        self.kind, self.x, self.y, self.r = kind, x, y, r
        self.delay = self.delay0 = delay
        self.life, self.dmg, self.src = life, dmg, src


class World:
    def __init__(self, hero, ring=3, page=1, seed=None, god=False, demo=False):
        self.rnd = random.Random(seed)
        self.nrnd = np.random.RandomState(self.rnd.randrange(1 << 30))
        self.ring, self.page = ring, page
        self.arena = page >= BOSS_PAGE
        self.d = Dungeon(self.rnd.randrange(1 << 30), arena=self.arena)
        self.hero = hero
        self.mlvl = hero.level
        sx, sy = self.d.start
        hero.reset_fight(sx + 0.5, sy + 0.5)
        self.horde = Horde()
        self.shots = Shots()
        self.parts = Particles()
        self.bolts, self.rings, self.wells, self.decoys = [], [], [], []
        self.swings, self.quakes, self.fields = [], [], []     # the OVERCLOCKER's
        self.beams = []                 # TRACE segments this frame
        self.hazards = []
        self.arcs = []                  # ARCING lightning: [x0, y0, x1, y1, ttl]
        self.drops = []
        self.numbers = []               # floating damage: [x, y, z, value, colour, ttl]
        self.flashes = []               # short-lived lights: [x, y, radius in tiles, (r, g, b), ttl, ttl0]
        self.toasts = []                # [text, colour, ttl, big]
        self.events = []                # for the LEDs and the game
        self.sounds = []                # (name, volume, gap) for the game to play
        self.packs = {}                 # pack id -> {"name", "rank", "power"} for elite packs
        self.opened, self.used = set(), set()
        self.t = 0.0
        self.shake = 0.0
        self.flash_screen = 0.0
        self.god = god                  # benchmarks: the hero can't be hurt
        self.demo = demo
        self.kills = 0
        self.died = 0
        self.descend = False            # the hero took the way down
        self.cleared = False            # the boss is dead
        self.boss = None
        self.visible = np.zeros((GH, GW), bool)
        self.explored = np.zeros((GH, GW), bool)
        self.explored_n = 0
        self.fog = np.zeros((GH, GW), np.float32)
        self.ptile = None
        self.fdist = self.ftx = self.fty = None
        self.sep_tick = 0
        self._sep = None
        self.timing = {}
        self.bag_full_t = 0.0
        if self.arena:
            cx, cy, R = self.d.arena
            hp, dmg = self.stats_for(BOSS, NORMAL)
            self.boss = spawn_boss(self, cx, cy, hp, dmg)
        else:
            self._populate()
        self._new_tile()

    # ---------------------------------------------------------------- small helpers
    def sound(self, name, vol=1.0, gap=2):
        self.sounds.append((name, vol, gap))

    def toast(self, text, col, ttl=2.5, big=False):
        self.toasts.append([text, col, ttl, big])

    def walkable(self, x, y):
        xi, yi = int(x), int(y)
        return 0 <= xi < GW and 0 <= yi < GH and self.d.walk_rows[yi][xi]

    def _move_body(self, x, y, dx, dy, r):
        """Move a round body, sliding along walls."""
        nx = x + dx
        e = r if dx > 0 else -r
        if self.walkable(nx + e, y) and self.walkable(nx + e, y + r * 0.7) and self.walkable(nx + e, y - r * 0.7):
            x = nx
        ny = y + dy
        e = r if dy > 0 else -r
        if self.walkable(x, ny + e) and self.walkable(x + r * 0.7, ny + e) and self.walkable(x - r * 0.7, ny + e):
            y = ny
        return x, y

    def _new_tile(self, force=False):
        p = self.hero
        tx, ty = int(p.x), int(p.y)
        if (tx, ty) == self.ptile and not force:
            return
        self.ptile = (tx, ty)
        seen = fov(self.d.blocked, tx, ty, SIGHT)
        vis = np.zeros((GH, GW), bool)
        if seen:
            xs, ys = zip(*seen)
            vis[list(ys), list(xs)] = True
        self.visible = vis
        self.explored |= vis
        self.explored_n += 1
        self.fdist, self.ftx, self.fty = self.d.flow(tx, ty)

    # ---------------------------------------------------------------- the horde
    def stats_for(self, kind, rank):
        L = self.mlvl
        hp = float(KHP[kind]) * RING_HP[self.ring] * (1 + 0.18 * (L - 1)) * RANK_HP[rank]
        dmg = float(KDMG[kind]) * RING_DMG[self.ring] * (1 + 0.12 * (L - 1)) * RANK_DMG[rank]
        return hp, dmg

    def spawn(self, kind, x, y, rank=NORMAL, power=0, pack=0, awake=False):
        hp, dmg = self.stats_for(kind, rank)
        rad = float(KRAD[kind]) * (1.15 if rank == RARE else 1.0)
        return self.horde.add(x, y, kind, hp, dmg, self.rnd, rank, power, pack, awake, rad)

    def _new_pack(self, info=None):
        pid = len(self.packs) + 1
        self.packs[pid] = info
        return pid

    def _place(self, kind, cx, cy, pid, rank=NORMAL, power=0):
        for _ in range(8):
            x, y = cx + 0.5 + self.rnd.uniform(-1.8, 1.8), cy + 0.5 + self.rnd.uniform(-1.8, 1.8)
            if self.walkable(x, y) and self.walkable(x + 0.3, y) and self.walkable(x - 0.3, y) \
                    and self.walkable(x, y + 0.3) and self.walkable(x, y - 0.3):
                return self.spawn(kind, x, y, rank, power, pid)
        return -1

    def _populate(self):
        d, rnd = self.d, self.rnd
        sx, sy = d.start
        rooms = d.rooms[1:]
        # elites keep to the far half of the floor; the first page of the first ring eases you in
        steps = lambda r: d.dist[r.center[1], r.center[0]]
        far = sorted(rooms, key=steps)[len(rooms) // 3:]
        rnd.shuffle(far)
        gentle = self.ring == 3 and self.page == 1
        n_champ, n_rare = (1, 0) if gentle else (2, 1 + (self.page >= 3))
        elite_rooms = far[:n_champ + n_rare]
        for r in rooms:
            tiles = [t for t in d.floor_tiles(r) if abs(t[0] - sx) + abs(t[1] - sy) > 11]
            if not tiles:
                continue
            if r in elite_rooms:
                self._elite_pack(tiles, "champ" if elite_rooms.index(r) < n_champ else "rare")
            for _ in range(1 + (r.w * r.h > 90) + (rnd.random() < 0.25)):
                self._pack(tiles)

    def _pack(self, tiles):
        rnd = self.rnd
        cx, cy = rnd.choice(tiles)
        r = rnd.random()
        if r < 0.5:
            members = [ZOMBIE] * rnd.randint(4, 8) + ([BLOAT] if rnd.random() < 0.2 else [])
        elif r < 0.7:
            members = [THREAD] * rnd.randint(6, 11)
        elif r < 0.88:
            members = [SPAM] * rnd.randint(2, 4) + [ZOMBIE] * rnd.randint(2, 4)
        else:
            members = [BLOAT] * 2 + [ZOMBIE] * rnd.randint(2, 4)
        pid = self._new_pack()
        for kind in members:
            self._place(kind, cx, cy, pid)

    def _elite_pack(self, tiles, which):
        rnd = self.rnd
        cx, cy = rnd.choice(tiles)
        if which == "champ":
            count = 1 + (self.ring <= 2)
        else:
            count = 2 + (self.ring <= 1)
        picks = rnd.sample(POWERS, count)
        mask = 0
        for bit, _ in picks:
            mask |= bit
        names = [name for bit, name in POWERS if mask & bit]
        if which == "champ":
            kind = rnd.choice((ZOMBIE, ZOMBIE, SPAM, BLOAT, THREAD))
            pid = self._new_pack({"name": "CHAMPION " + KINDS[kind][0].split()[0], "rank": CHAMPION, "power": mask,
                                  "powers": names})
            for _ in range({ZOMBIE: 4, SPAM: 3, BLOAT: 2, THREAD: 5}[kind]):
                self._place(kind, cx, cy, pid, CHAMPION, mask)
        else:
            kind = rnd.choice((ZOMBIE, BLOAT, SPAM) if self.mlvl >= 6 else (ZOMBIE, SPAM))
            pid = self._new_pack({"name": rnd.choice(RARE_A) + " " + rnd.choice(RARE_B), "rank": RARE, "power": mask,
                                  "powers": names})
            self._place(kind, cx, cy, pid, RARE, mask)
            for k in range(5):
                self._place(THREAD if k % 2 else ZOMBIE, cx, cy, pid, MINION, 0)

    def wake(self, idx):
        h = self.horde
        n = h.n
        idx = np.asarray(idx)
        new = idx[~h.awake[idx]]
        if not len(new):
            return
        h.awake[new] = True
        packs = np.unique(h.pack[new])
        packs = packs[packs > 0]
        if len(packs):
            h.awake[:n] |= np.isin(h.pack[:n], packs)
            if any(self.packs.get(int(p)) for p in packs):
                self.sound("alert")

    def focus(self):
        """The enemy whose bar shows at the top: the boss, else the nearest awake elite in sight."""
        h = self.horde
        b = self.boss
        if b is not None and not b.dead and b.state not in ("wait", "intro"):
            i = b.index()
            if i >= 0:
                return i
        n = h.n
        if not n:
            return -1
        el = (h.rank[:n] > 0) & h.awake[:n]
        if not el.any():
            return -1
        d = np.hypot(h.pos[:n, 0] - self.hero.x, h.pos[:n, 1] - self.hero.y)
        xi = np.clip(h.pos[:n, 0].astype(np.int32), 0, GW - 1)
        yi = np.clip(h.pos[:n, 1].astype(np.int32), 0, GH - 1)
        ok = el & (d < 9) & self.visible[yi, xi]
        if not ok.any():
            return -1
        return int(np.argmin(np.where(ok, d, 1e9)))

    # ---------------------------------------------------------------- the hero
    def control(self, act, dt):
        """act: move and aim (world directions or None), and held or pressed skills."""
        p = self.hero
        if p.dead > 0:
            p.dead += dt
            self._new_tile()
            return
        fast = 2.0 if "prefetch" in p.buffs else 1.0
        for k in p.cd:
            p.cd[k] = max(0.0, p.cd[k] - dt * fast)
        if p.blink_charges < p.blink_max:
            p.blink_cd -= dt * fast
            if p.blink_cd <= 0:
                p.blink_charges += 1
                p.blink_cd = p.blink_recharge() if p.blink_charges < p.blink_max else 0.0
        for k in list(p.buffs):
            p.buffs[k] -= dt
            if p.buffs[k] <= 0:
                del p.buffs[k]
        if p.cls == OC:
            skills_oc.cool(self, dt)
        else:
            p.power = min(100.0, p.power + p.st["watts"] * fast * dt)
        regen = 0.005 + (0.02 if "ecc" in p.buffs else 0.0)
        p.hp = min(p.life_max, p.hp + p.life_max * regen * dt)
        p.inv = max(0.0, p.inv - dt)
        p.hurt = max(0.0, p.hurt - dt)
        mx, my = act.get("move", (0.0, 0.0))
        m = math.hypot(mx, my)
        if p.charge > 0 or p.dash > 0:       # planted while the supernova charges; BOOST moves itself
            m = 0
        p.walking = m > 0.15
        ox, oy = p.x, p.y
        if p.walking:
            k = min(1.0, m) * p.speed() * dt / m
            p.x, p.y = self._move_body(p.x, p.y, mx * k, my * k, p.R)
            p.anim += dt * 9
            if not (act.get("fire") or act.get("trace") or act.get("aim")):
                p.fx, p.fy = mx / m, my / m
        if p.dash > 0:
            skills_oc.dash_step(self, dt)
        (skills_oc if p.cls == OC else skills).use(self, act, dt)
        p.vx, p.vy = (p.x - ox) / dt, (p.y - oy) / dt
        sx = p.fx - p.fy
        if abs(sx) > 0.05:
            p.right = sx > 0
        if p.charge > 0:
            p.charge -= dt
            if self.rnd.random() < 0.9:
                self.parts.burst(p.x, p.y, 10, 6, 3.0, (0.6, 0.9, 1.4), 0.35, up=10, grav=-30, rnd=self.nrnd)
            if p.charge <= 0:
                skills.release(self)
        if act.get("act"):
            self.interact()
        self._new_tile()

    def hurt_hero(self, dmg, kind, flinch=True):
        p = self.hero
        if (p.inv > 0 and kind != "pressure") or self.god or p.dead > 0:
            return
        dr = items.damage_reduction(p.st, self.mlvl)
        amt = dmg * (1 - dr) * (0.75 if "ecc" in p.buffs else 1.0) * p.st["taken"]
        p.hp -= amt
        if flinch:
            p.hurt = 0.2
            p.inv = 0.05
            self.events.append(("hurt", amt))
            self.sound("hurt", 0.7, gap=6)
        if p.hp <= 0:
            self._die()

    def _die(self):
        p = self.hero
        p.hp = 0
        p.dead = 0.001
        p.channel = False
        p.charge = 0
        p.dash = 0.0
        self.beams = []
        self.died += 1
        self.parts.burst(p.x, p.y, 10, 120, 5.0, (1.3, 0.3, 0.25), 1.2, up=80, rnd=self.nrnd)
        self.flashes.append([p.x, p.y, 4.0, (1.0, 0.3, 0.2), 0.8, 0.8])
        self.events.append(("death", 0))
        self.sound("death")

    def respawn(self):
        """Back at the start of the floor. Elites heal up and everyone goes back to sleep."""
        p = self.hero
        sx, sy = self.d.start
        p.reset_fight(sx + 0.5, sy + 0.5)
        p.inv = 2.0
        h = self.horde
        n = h.n
        h.awake[:n] = False
        el = h.rank[:n] > 0
        h.hp[:n][el] = h.hpmax[:n][el]
        h.burn_t[:n] = 0
        b = self.boss
        if b is not None and not b.dead:
            keep = ~np.isin(h.uid[:n], np.fromiter(b.children, np.int32, len(b.children)))
            h.compact(keep)
            i = b.index()
            cx, cy, _ = self.d.arena
            h.pos[i] = (cx, cy)
            h.vel[i] = 0
            h.hp[i] = h.hpmax[i]
            h.spd[i] = 1.0
            b.__init__(self, i)
        self.shots.n = 0
        self.bolts, self.rings, self.wells, self.decoys, self.hazards, self.arcs = [], [], [], [], [], []
        self._new_tile(force=True)

    def interact_target(self):
        """The nearest cache, shrine or way down in reach, as (kind, (x, y)), or None."""
        p = self.hero
        best, bd = None, 1.6
        for c in self.d.chests:
            if tuple(c) not in self.opened:
                d = math.hypot(c[0] + 0.5 - p.x, c[1] + 0.5 - p.y)
                if d < bd:
                    best, bd = ("cache", tuple(c)), d
        for s in self.d.shrines:
            if tuple(s) not in self.used:
                d = math.hypot(s[0] + 0.5 - p.x, s[1] + 0.5 - p.y)
                if d < bd:
                    best, bd = ("patch", tuple(s)), d
        st = self.d.stairs
        if st is not None:
            d = math.hypot(st[0] + 0.5 - p.x, st[1] + 0.5 - p.y)
            if d < min(bd, 1.3):
                best = ("down", tuple(st))
        return best

    def _loot_spot(self, x, y):
        """Somewhere walkable just out of a solid prop at x, y, on the hero's side."""
        p = self.hero
        dx, dy = p.x - x, p.y - y
        m = math.hypot(dx, dy) or 1
        for k in (0.8, 0.95, 1.1):
            sx, sy = x + dx / m * k, y + dy / m * k
            if self.walkable(sx, sy):
                return sx, sy
        return p.x, p.y

    def interact(self):
        tgt = self.interact_target()
        if tgt is None:
            return
        kind, (x, y) = tgt
        if kind == "cache":
            self.opened.add((x, y))
            lx, ly = self._loot_spot(x + 0.5, y + 0.5)     # the cache itself is solid: spill out the front
            for _ in range(self.rnd.randint(2, 3)):
                self.drop_item(lx, ly, bonus=1.6)
            for _ in range(3):
                self.drops.append(Drop(lx, ly, "bytes", amount=self._byte_roll() * 2, rnd=self.rnd))
            if self.rnd.random() < 0.5:
                self.drops.append(Drop(lx, ly, "orb", rnd=self.rnd))
            self.parts.burst(x + 0.5, y + 0.5, 10, 50, 3.0, (0.4, 1.1, 1.4), 0.8, up=70, rnd=self.nrnd)
            self.flashes.append([x + 0.5, y + 0.5, 3.5, (0.4, 0.9, 1.0), 0.6, 0.6])
            self.events.append(("cache", 0))
            self.sound("cache")
        elif kind == "patch":
            self.used.add((x, y))
            key = self.rnd.choice(list(PATCHES))
            self.hero.buffs[key] = BUFF_TIME
            name, text, col = PATCHES[key]
            self.toast(name, col, 3.0, big=True)
            self.toast(text, col, 3.0)
            self.parts.burst(x + 0.5, y + 0.5, 16, 70, 3.0, tuple(c / 180 for c in col), 1.0, up=90, rnd=self.nrnd)
            self.flashes.append([x + 0.5, y + 0.5, 5.0, tuple(c / 255 for c in col), 0.8, 0.8])
            self.events.append(("patch", 0))
            self.sound("patch")
        elif kind == "down":
            self.descend = True
            self.sound("descend")

    # ---------------------------------------------------------------- damage
    def damage(self, idx, coef, skill, src=None, knock=0.0, stun=0.0, burn=0.0):
        """Hurt enemies idx with `coef` x weapon damage (scalar or per enemy) from a skill."""
        k = len(idx)
        if not k:
            return
        h, p = self.horde, self.hero
        st = p.st
        lo, hi = st["dmg"]
        amt = self.nrnd.uniform(lo, hi, k) * coef * p.mult(skills.NAMES[skill])
        if "turbo" in p.buffs:
            amt *= 1.5
        oc = p.cls == OC
        if oc:
            amt *= 1 + skills_oc.HEAT_DAMAGE * p.power
            if p.variant["super"] == 2:              # THERMAL SHOCK: frosted enemies take double
                amt[h.cold[idx] > 0] *= 2.0
        crit = self.nrnd.random_sample(k) < min(st["crit"], 75) / 100
        amt[crit] *= 1 + st["critdmg"] / 100
        amt[h.rank[idx] > 0] *= 1 + st["elite"] / 100
        amt[h.shield[idx] > 0] *= 0.15
        h.hp[idx] -= amt
        h.flash[idx] = 0.08
        h.last[idx] = skill
        if burn:                                     # burn x weapon damage over 2 s
            base = amt / np.maximum(np.broadcast_to(np.asarray(coef, np.float32), (k,)), 1e-3)
            h.burn[idx] = np.maximum(h.burn[idx], base * burn / 2.0)
            h.burn_t[idx] = 2.0
        if knock and src is not None:
            ax, ay = h.pos[idx, 0] - src[0], h.pos[idx, 1] - src[1]
            d = np.maximum(np.hypot(ax, ay), 0.2)
            f = np.where(h.kind[idx] == BOSS, 0.0, np.where(h.rank[idx] > 0, 0.5, 1.0)) * knock
            h.vel[idx, 0] += ax / d * f
            h.vel[idx, 1] += ay / d * f
        if stun:
            s = np.where(h.kind[idx] == BOSS, 0.0, np.where(h.rank[idx] > 0, stun * 0.5, stun))
            h.stun[idx] = np.maximum(h.stun[idx], s)
        self.wake(idx)
        proc = skills.PROC[skill]
        if st["ecc"]:
            p.hp = min(p.life_max, p.hp + st["ecc"] * proc * min(k, 5))
        if oc:
            p.heat_t = 0.0
            if skill == skills.SUPER:
                skills_oc.frozen(self, idx)
        elif skill == skills.PHOTON:
            p.power = min(100.0, p.power + 2.0 * min(k, 3))
        nc = int(crit.sum())
        if nc and "golden" in p.legends:
            cut = 0.1 * proc * min(nc, 5)
            for key in ("nova", "super", "potion"):
                p.cd[key] = max(0.0, p.cd[key] - cut)
            p.blink_cd = max(0.0, p.blink_cd - cut)
        # floating numbers for the biggest few hits
        order = np.argsort(-amt)[:3] if k > 3 else range(k)
        for j in order:
            i = idx[j]
            if len(self.numbers) >= 24:
                self.numbers.pop(0)
            self.numbers.append([float(h.pos[i, 0]), float(h.pos[i, 1]), 16.0 + self.rnd.uniform(-3, 3),
                                 float(amt[j]), CRIT if crit[j] else WHITE, 0.75])
        if k and self.rnd.random() < 0.5:
            self.sound("hit", 0.5, gap=3)

    def blast(self, x, y, r, coef, skill, col=(1.2, 0.7, 0.4)):
        h = self.horde
        n = h.n
        if n:
            d = np.hypot(h.pos[:n, 0] - x, h.pos[:n, 1] - y)
            idx = np.nonzero(d < r + h.rad[:n])[0]
            self.damage(idx, coef, skill, src=(x, y), knock=3.0)
        self.parts.burst(x, y, 8, 50, r * 2.5, col, 0.6, up=60, rnd=self.nrnd)
        self.flashes.append([x, y, r * 1.8, tuple(min(1.0, c) for c in col), 0.3, 0.3])
        self.shake = max(self.shake, 2.0)
        self.sound("boom_s", 0.7)

    def add_hazard(self, kind, x, y, r, delay, life, dmg, src=None):
        if len(self.hazards) < 40:
            self.hazards.append(Hazard(kind, x, y, r, delay, life, dmg, src))

    def update_hazards(self, dt):
        p = self.hero
        keep = []
        for hz in self.hazards:
            d = math.hypot(p.x - hz.x, p.y - hz.y)
            if hz.delay > 0:
                hz.delay -= dt
                if hz.delay <= 0 and hz.kind in ("shell", "sigkill"):
                    if d < hz.r + p.R:
                        self.hurt_hero(hz.dmg, hz.kind)
                    col = (1.4, 0.3, 0.25) if hz.kind == "sigkill" else (1.3, 0.7, 0.3)
                    self.parts.burst(hz.x, hz.y, 6, 40, 4.0, col, 0.6, up=60, rnd=self.nrnd)
                    self.flashes.append([hz.x, hz.y, 3.0, tuple(min(1.0, c) for c in col), 0.3, 0.3])
                    self.shake = max(self.shake, 1.5)
                    self.sound("boom_s", 0.6)
                    continue
                keep.append(hz)
                continue
            hz.life -= dt
            if hz.life > 0:
                if d < hz.r:
                    self.hurt_hero(hz.dmg * dt, "pool", flinch=False)
                keep.append(hz)
        self.hazards = keep

    # ---------------------------------------------------------------- deaths and loot
    def _byte_roll(self):
        return int(self.rnd.uniform(2, 6) * (1 + 0.4 * (self.mlvl - 1)) * RING_LOOT[self.ring])

    def drop_item(self, x, y, rarity=None, bonus=1.0, slot=None, legend=None, floor=items.STOCK):
        if rarity is None:
            rarity = items.roll_rarity(self.rnd, bonus * RING_LOOT[self.ring], floor)
        it = items.generate(self.rnd, self.mlvl, rarity, slot, legend, cls=self.hero.cls)
        self.drops.append(Drop(x, y, "item", item=it, rnd=self.rnd))
        if it.rarity == items.GOLDEN:
            self.events.append(("golden", 0))
            self.flashes.append([x, y, 4.0, (1.0, 0.6, 0.15), 1.2, 1.2])
            self.sound("golden")
        elif it.rarity == items.BINNED:
            self.sound("binned", 0.8)

    def deaths(self):
        h, p = self.horde, self.hero
        n = h.n
        dead = h.hp[:n] <= 0
        if not dead.any():
            return
        xpk = 6 * (1 + 0.15 * (self.mlvl - 1)) * RING_XP[self.ring]
        news = []
        chains = skills_oc.CHAINS_PER_FRAME if p.cls == OC and p.variant["nova"] == 3 else 0
        for i in np.nonzero(dead)[0]:
            k = int(h.kind[i])
            rank = int(h.rank[i])
            x, y = float(h.pos[i, 0]), float(h.pos[i, 1])
            big = k in (BLOAT, BOSS) or rank in (CHAMPION, RARE)
            self.parts.burst(x, y, 6, 70 if big else 22, 4.5 if big else 3.0, KCOL[k] * 1.2, 0.9 if big else 0.6,
                             up=70, rnd=self.nrnd)
            self.flashes.append([x, y, 3.5 if big else 2.0, tuple(KCOL[k]), 0.25, 0.25])
            self.kills += 1
            p.kills += 1
            news += p.add_xp(int(KXP[k] * xpk * RANK_XP[rank]))
            r = self.rnd.random
            if k == BOSS:
                self._boss_down(x, y)
            elif rank == RARE:
                self.drop_item(x, y, bonus=2.0, floor=items.TUNED)
                self.drop_item(x, y, bonus=2.0, floor=items.TUNED)
                for _ in range(2):
                    self.drops.append(Drop(x, y, "orb", rnd=self.rnd))
                for _ in range(3):
                    self.drops.append(Drop(x, y, "bytes", amount=self._byte_roll(), rnd=self.rnd))
                info = self.packs.get(int(h.pack[i])) or {}
                self.toast(info.get("name", "ELITE") + " TERMINATED", (255, 220, 80), 2.5)
                self.events.append(("elite", 2))
                self.sound("elite")
            elif rank == CHAMPION:
                if r() < 0.4:
                    self.drop_item(x, y, bonus=1.5)
                if r() < 0.5:
                    self.drops.append(Drop(x, y, "orb", rnd=self.rnd))
                self.drops.append(Drop(x, y, "bytes", amount=self._byte_roll(), rnd=self.rnd))
                self.events.append(("elite", 1))
            else:
                if r() < (0.12 if k == BLOAT or rank == MINION else 0.06):
                    self.drop_item(x, y)
                if r() < 0.035:
                    self.drops.append(Drop(x, y, "orb", rnd=self.rnd))
                if r() < 0.1:
                    self.drops.append(Drop(x, y, "bytes", amount=self._byte_roll(), rnd=self.rnd))
            if "ecc" in p.legends:
                p.hp = min(p.life_max, p.hp + p.life_max * 0.03)
                p.power = min(100.0, p.power + 3)
            if int(h.last[i]) == skills.TRACE and "thermal" in p.legends:
                self.blast(x, y, 1.5, 2.0, skills.OTHER, (1.5, 0.6, 0.2))
            if chains and int(h.last[i]) == skills.NOVA:           # CHAIN REACTION
                chains -= 1
                self.blast(x, y, 1.7, 1.4, skills.NOVA, skills_oc.FIRE)
            if big:
                self.shake = max(self.shake, 3.0)
                self.events.append(("bigkill", 0))
                self.sound("boom_m", 0.8)
            else:
                self.sound("pop", 0.5, gap=2)
        h.compact(~dead)
        if news:
            self.toast("LEVEL %d" % p.level, (255, 230, 120), 3.0, big=True)
            for t in news:
                self.toast("NEW: " + t, (140, 220, 255), 3.5)
            self.events.append(("level", p.level))
            self.sound("level")
            self.parts.burst(p.x, p.y, 10, 120, 3.0, (1.4, 1.2, 0.5), 1.2, up=100, grav=60, rnd=self.nrnd)
            self.flashes.append([p.x, p.y, 5.0, (1.0, 0.9, 0.5), 1.0, 1.0])

    def _boss_down(self, x, y):
        p = self.hero
        p.clears += 1
        self.cleared = True
        self.drop_item(x, y, rarity=items.GOLDEN)
        for _ in range(2):
            self.drop_item(x, y, rarity=items.BINNED)
        for _ in range(2):
            self.drop_item(x, y, bonus=2.5, floor=items.TUNED)
        for _ in range(6):
            self.drops.append(Drop(x, y, "bytes", amount=self._byte_roll() * 3, rnd=self.rnd))
        for _ in range(3):
            self.drops.append(Drop(x, y, "orb", rnd=self.rnd))
        self.parts.burst(x, y, 20, 500, 8.0, (1.3, 0.4, 0.3), 1.6, up=120, rnd=self.nrnd)
        self.parts.burst(x, y, 10, 300, 5.0, (1.4, 1.1, 0.6), 1.8, up=160, rnd=self.nrnd)
        self.flashes.append([x, y, 9.0, (1.0, 0.6, 0.4), 1.5, 1.5])
        self.shake = 8.0
        self.flash_screen = 0.3
        self.toast("RING %d CLEARED" % self.ring, (255, 220, 90), 4.0, big=True)
        if self.ring > 0 and p.ring_unlocked > self.ring - 1:
            p.ring_unlocked = self.ring - 1
            self.toast("RING %d UNLOCKED" % (self.ring - 1), (255, 150, 60), 4.0)
        b = self.boss
        h = self.horde
        for u in list(b.children):
            j = h.index(u)
            if j >= 0:
                h.hp[j] = -1
        cx, cy, _ = self.d.arena
        self.d.stairs = (int(cx), int(cy) + 2)
        self.hazards = []
        b.pressure = None
        self.events.append(("bosskill", 0))
        self.sound("bosskill")

    def update_drops(self, dt):
        p = self.hero
        keep = []
        for dr in self.drops:
            dr.t += dt
            if dr.z > 0 or dr.vz > 0:
                dr.vz -= 260 * dt
                dr.z += dr.vz * dt
                nx, ny = dr.x + dr.vx * dt, dr.y + dr.vy * dt
                if self.walkable(nx, ny):
                    dr.x, dr.y = nx, ny
                elif not self.walkable(dr.x, dr.y):    # never leave loot stuck inside something solid
                    dr.x, dr.y = self._loot_spot(dr.x, dr.y)
                if dr.z <= 0:
                    dr.z = 0
                    if dr.vz < -40:
                        dr.vz *= -0.3
                    else:
                        dr.vz = 0
                    dr.vx *= 0.5
                    dr.vy *= 0.5
            d = math.hypot(dr.x - p.x, dr.y - p.y)
            if p.dead > 0 or dr.t < 0.35:
                keep.append(dr)
                continue
            if dr.kind == "bytes":
                if d < 2.2:
                    k = min(1.0, 9 * dt / max(d, 0.1))
                    dr.x += (p.x - dr.x) * k
                    dr.y += (p.y - dr.y) * k
                if d < 0.45:
                    p.bytes += dr.amount
                    self.numbers.append([p.x, p.y, 26.0, float(dr.amount), (255, 200, 80), 0.8])
                    self.sound("bytes", 0.5, gap=3)
                    continue
            elif dr.kind == "orb":
                if d < 0.6 and p.hp < p.life_max:
                    p.hp = min(p.life_max, p.hp + p.life_max * 0.2)
                    self.parts.burst(p.x, p.y, 10, 20, 1.5, (1.3, 0.3, 0.4), 0.5, up=50, grav=-20, rnd=self.nrnd)
                    self.sound("orb")
                    continue
            elif d < 0.55:
                if self._pick_up(dr.item):
                    continue
            if dr.t < 300:
                keep.append(dr)
        self.drops = keep

    def _pick_up(self, it):
        p = self.hero
        sc = p.score(it)
        if it.rarity == items.STOCK and sc <= 0.01:      # plain junk goes straight to bytes
            v = it.value()
            p.bytes += v
            self.numbers.append([p.x, p.y, 26.0, float(v), (255, 200, 80), 0.8])
            self.sound("bytes", 0.5, gap=3)
            return True
        if not p.take(it):
            if self.t - self.bag_full_t > 3:
                self.bag_full_t = self.t
                self.toast("BAG FULL: SELECT TO SORT IT OUT", (255, 120, 90), 2.5)
                self.sound("empty")
            return False
        self.toast(it.name + ("  UPGRADE" if sc > 0.02 else ""), it.color, 2.5)
        self.events.append(("loot", it.rarity))
        self.sound("pickup", 0.7)
        return True

    # ---------------------------------------------------------------- one step
    def update(self, act, dt):
        t0 = time.perf_counter()
        self.t += dt
        self.control(act, dt)
        if self.boss is not None and not self.boss.dead:
            self.boss.update(dt)
        t1 = time.perf_counter()
        think(self, dt)
        t2 = time.perf_counter()
        self.shots.update(self, dt)
        skills.update_bolts(self, dt)
        skills.update_rings(self, dt)
        skills.update_wells(self, dt)
        skills.update_decoys(self, dt)
        skills_oc.update(self, dt)
        self.update_hazards(dt)
        self.deaths()
        self.update_drops(dt)
        self.parts.update(dt)
        # the heat vents and crystals breathe out sparks when you can see them
        for L in self.d.lights:
            if self.visible[L.y, L.x] and self.rnd.random() < (0.5 if L.kind == "vent" else 0.12):
                col = (1.3, 0.55, 0.15) if L.kind == "vent" else tuple(c * 1.1 for c in L.color)
                self.parts.burst(L.x + 0.5, L.y + 0.5, 16, 1, 0.3, col, 1.0, up=18, grav=-12, rnd=self.nrnd)
        self.flashes = [f for f in self.flashes if f.__setitem__(4, f[4] - dt) or f[4] > 0]
        self.toasts = [tt for tt in self.toasts if tt.__setitem__(2, tt[2] - dt) or tt[2] > 0][-5:]
        self.arcs = [a for a in self.arcs if a.__setitem__(4, a[4] - dt) or a[4] > 0]
        for nb in self.numbers:
            nb[5] -= dt
            nb[2] += 22 * dt
        self.numbers = [nb for nb in self.numbers if nb[5] > 0]
        self.shake = max(0.0, self.shake - dt * 18)
        self.flash_screen = max(0.0, self.flash_screen - dt)
        self.fog += ((self.visible * 1.0 + (self.explored & ~self.visible) * 0.4) - self.fog) * min(1.0, 10 * dt)
        t3 = time.perf_counter()
        self.timing = {"player": t1 - t0, "horde": t2 - t1, "rest": t3 - t2}
