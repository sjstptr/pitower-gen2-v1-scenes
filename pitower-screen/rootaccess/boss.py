"""THE OOM KILLER, the boss at the bottom of each ring's SWAP. It's a row in the horde (so every skill
hits it the same way) steered from here.

  REAP      up close: winds up, then sweeps a wide cone in front of it
  SIGKILL   red target circles under and around you that go off a second later
  FORK()    spawns a ring of processes around itself
  DASH      marks a lane, then charges down it
  below 50%: MEMORY PRESSURE, the edge of the arena closes in and burns
  below 25%: OUT OF MEMORY, two scythes of light spin round it and it moves faster
"""
import math

from .const import BOSS, KINDS, THREAD, ZOMBIE

REAP_RANGE = 2.9
REAP_ARC = math.radians(58)


class OomKiller:
    NAME = "OOM KILLER"

    def __init__(self, w, idx):
        self.w = w
        self.uid = int(w.horde.uid[idx])
        self.state = "wait"           # until the hero walks into the arena
        self.t = 2.2
        self.dir = (0.0, 1.0)
        self.reap_cd = 1.0
        self.sig_t = 4.0
        self.fork_t = 7.0
        self.dash_t = 6.0
        self.lane = None             # (x0, y0, x1, y1) while winding up or dashing
        self.hit_dash = False
        self.phase = 1
        self.pressure = None         # radius of the safe circle once MEMORY PRESSURE starts
        self.spin = 0.0
        self.scythe_t = 0.0
        self.anim = 0.0
        self.frame = 0
        self.children = set()
        self.dead = False

    @property
    def scythes(self):
        """Segments of the two spinning scythes (OUT OF MEMORY), for drawing and hitting."""
        if self.phase < 3 or self.state in ("wait", "intro"):
            return []
        i = self.index()
        if i < 0:
            return []
        x, y = (float(v) for v in self.w.horde.pos[i])
        out = []
        for k in range(2):
            a = self.spin + k * math.pi
            out.append((x + math.cos(a) * 0.6, y + math.sin(a) * 0.6, x + math.cos(a) * 3.6, y + math.sin(a) * 3.6))
        return out

    def index(self):
        return self.w.horde.index(self.uid)

    def hp_frac(self):
        i = self.index()
        h = self.w.horde
        return float(h.hp[i] / h.hpmax[i]) if i >= 0 else 0.0

    def update(self, dt):
        w = self.w
        h = w.horde
        i = self.index()
        if i < 0:
            self.dead = True
            return
        hero = w.hero
        x, y = float(h.pos[i, 0]), float(h.pos[i, 1])
        dx, dy = hero.x - x, hero.y - y
        dist = math.hypot(dx, dy) or 1e-3
        frac = float(h.hp[i] / h.hpmax[i])
        self.anim += dt
        h.awake[i] = self.state != "wait"
        h.stun[i] = 0
        if self.state == "wait":
            h.hp[i] = h.hpmax[i]
            h.vel[i] = 0
            cx, cy, R = w.d.arena
            if math.hypot(hero.x - cx, hero.y - cy) < R - 1.0 and not hero.dead:
                self.state = "intro"
                w.events.append(("boss", 0))
                w.sound("boss_rise")
            return
        if self.state == "intro":
            h.hp[i] = h.hpmax[i]                     # can't be hurt while it rises
            self.t -= dt
            h.vel[i] = 0
            if self.t <= 0:
                self.state = "chase"
                w.toast("THE OOM KILLER", (255, 80, 70), 2.5, big=True)
                w.sound("warn")
            return
        # phases
        if self.phase == 1 and frac <= 0.5:
            self.phase = 2
            cx, cy, R = w.d.arena
            self.pressure = R
            w.toast("MEMORY PRESSURE", (255, 90, 60), 2.5, big=True)
            w.sound("warn")
        if self.phase == 2 and frac <= 0.25:
            self.phase = 3
            w.toast("OUT OF MEMORY", (255, 60, 60), 2.5, big=True)
            w.sound("warn")
            h.spd[i] = 1.3
        if self.pressure is not None:
            self.pressure = max(5.5, self.pressure - dt * 0.28)
            cx, cy, _ = w.d.arena
            if math.hypot(hero.x - cx, hero.y - cy) > self.pressure:
                w.hurt_hero(float(h.dmg[i]) * 0.6 * dt, "pressure", flinch=False)
        if self.phase >= 3:
            self.spin += dt * 1.7
            self.scythe_t -= dt
            if self.scythe_t <= 0:
                for x0, y0, x1, y1 in self.scythes:
                    ex, ey = x1 - x0, y1 - y0
                    t = max(0.0, min(1.0, ((hero.x - x0) * ex + (hero.y - y0) * ey) / (ex * ex + ey * ey)))
                    if math.hypot(hero.x - (x0 + t * ex), hero.y - (y0 + t * ey)) < 0.45:
                        w.hurt_hero(float(h.dmg[i]) * 0.9, "scythe")
                        self.scythe_t = 0.5
                        break
        self.reap_cd -= dt
        self.sig_t -= dt
        self.fork_t -= dt
        self.dash_t -= dt
        self.children = {u for u in self.children if h.index(u) >= 0}
        speed = KINDS[BOSS][1] * float(h.spd[i])
        st = self.state
        if st == "chase":
            self.frame = int(self.anim * 6) % 4
            if hero.dead:
                h.vel[i] = 0
                return
            if dist < 2.4 and self.reap_cd <= 0:
                self.state, self.t = "reap", 0.6
                self.dir = (dx / dist, dy / dist)
                h.vel[i] = 0
                w.sound("windup")
                return
            if self.sig_t <= 0:
                self.sig_t = 6.0 if self.phase == 1 else 4.5
                self._sigkill()
            elif self.fork_t <= 0 and len(self.children) < 24:
                self.fork_t = 12.0
                self._fork(x, y)
            elif self.dash_t <= 0 and dist > 3.2:
                self.dash_t = 8.0
                self._lane(x, y, dx / dist, dy / dist)
                return
            # walk at the hero (straight across the arena; the flow field round anything in the way)
            tx, ty = hero.x, hero.y
            xi, yi = int(x), int(y)
            if w.fdist[yi, xi] < 9999 and w.fdist[yi, xi] > 2:
                tx, ty = float(w.ftx[yi, xi]), float(w.fty[yi, xi])
            mx, my = tx - x, ty - y
            m = math.hypot(mx, my) or 1
            h.vel[i] = (mx / m * speed, my / m * speed) if dist > 1.2 else (0, 0)
        elif st == "reap":
            self.frame = 4
            self.t -= dt
            h.vel[i] = 0
            if self.t <= 0:
                self.frame = 5
                fx, fy = self.dir
                if dist < REAP_RANGE and (dx * fx + dy * fy) / dist > math.cos(REAP_ARC):
                    w.hurt_hero(float(h.dmg[i]) * 1.8, "reap")
                for k in range(16):
                    a = math.atan2(fy, fx) + (k / 15 - 0.5) * 2 * REAP_ARC
                    w.parts.burst(x + math.cos(a) * 2.2, y + math.sin(a) * 2.2, 10, 3, 2.0, (1.4, 0.3, 0.25), 0.35,
                                  up=20, rnd=w.nrnd)
                w.sound("reap")
                w.shake = max(w.shake, 2.5)
                self.state, self.t = "recover", 0.45
                self.reap_cd = 1.4 if self.phase < 3 else 0.9
        elif st == "lane":
            self.frame = 4
            self.t -= dt
            h.vel[i] = 0
            if self.t <= 0:
                self.state = "dash"
                self.hit_dash = False
                w.sound("dash")
        elif st == "dash":
            self.frame = 5
            x0, y0, x1, y1 = self.lane
            ex, ey = x1 - x, y1 - y
            m = math.hypot(ex, ey)
            if m < 0.3:
                h.vel[i] = 0
                self.state, self.t = "recover", 0.7
                self.lane = None
            else:
                s = 13.0
                h.vel[i] = (ex / m * s, ey / m * s)
                if not self.hit_dash and dist < 1.0:
                    self.hit_dash = True
                    w.hurt_hero(float(h.dmg[i]) * 2.0, "dash")
                w.parts.burst(x, y, 6, 3, 1.5, (1.3, 0.3, 0.25), 0.4, up=15, rnd=w.nrnd)
        elif st == "recover":
            self.frame = 0
            self.t -= dt
            h.vel[i] = 0
            if self.t <= 0:
                self.state = "chase"

    def _sigkill(self):
        w = self.w
        hero = w.hero
        n = 3 if self.phase == 1 else 5
        spots = [(hero.x + hero.vx * 0.5, hero.y + hero.vy * 0.5)]
        for _ in range(n - 1):
            a = w.rnd.uniform(0, 6.283)
            r = w.rnd.uniform(1.2, 3.2)
            spots.append((hero.x + math.cos(a) * r, hero.y + math.sin(a) * r))
        i = self.index()
        dmg = float(w.horde.dmg[i]) * 2.2
        for sx, sy in spots:
            w.add_hazard("sigkill", sx, sy, 1.15, delay=1.1, life=0.0, dmg=dmg)
        w.sound("sigkill")

    def _fork(self, x, y):
        w = self.w
        n = 6 if self.phase == 1 else 8
        for k in range(n):
            a = k / n * 6.283 + w.rnd.uniform(-0.2, 0.2)
            sx, sy = x + math.cos(a) * 1.6, y + math.sin(a) * 1.6
            if w.walkable(sx, sy):
                kind = THREAD if k % 3 == 2 else ZOMBIE
                j = w.spawn(kind, sx, sy, awake=True)
                if j >= 0:
                    self.children.add(int(w.horde.uid[j]))
                    w.parts.burst(sx, sy, 8, 12, 2.0, (1.2, 0.3, 0.3), 0.4, up=40, rnd=w.nrnd)
        w.toast("FORK()", (255, 120, 100), 1.2)
        w.sound("fork")

    def _lane(self, x, y, fx, fy):
        w = self.w
        ex, ey = x, y
        for _ in range(36):                         # up to 9 tiles, stopping short of walls
            nx, ny = ex + fx * 0.25, ey + fy * 0.25
            if not all(w.walkable(nx + ox, ny + oy) for ox, oy in ((0.7, 0), (-0.7, 0), (0, 0.7), (0, -0.7))):
                break
            ex, ey = nx, ny
        self.lane = (x, y, ex, ey)
        self.state, self.t = "lane", 0.75
        w.sound("windup")


def spawn_boss(w, x, y, hp, dmg):
    j = w.horde.add(x, y, BOSS, hp, dmg, w.rnd, rank=4, awake=True)
    w.horde.rad[j] = 0.72
    return OomKiller(w, j)


def reap_cone(b):
    """The REAP telegraph, if winding up: (x, y, angle, arc, range)."""
    if b.state != "reap":
        return None
    i = b.index()
    if i < 0:
        return None
    x, y = (float(v) for v in b.w.horde.pos[i])
    return x, y, math.atan2(b.dir[1], b.dir[0]), REAP_ARC, REAP_RANGE

