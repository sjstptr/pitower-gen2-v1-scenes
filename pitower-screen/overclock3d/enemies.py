"""The enemies of the GPU, and the FIREWALL gates you fly through.

Positions are camera-relative. Something parked in the tunnel ("world-static") comes towards the
camera at the tunnel speed V; enemies that fly with you hold their depth.
"""
import math

import pygame

from . import models as M
from .const import NEAR, RC, RT, TAU, V, clamp, fog, rng, scale_rgb
from .render import circle3, draw_mesh

ORANGE, RED, YELLOW, PINK, WHITE, CYAN, GREEN, VIOLET = ((255, 140, 40), (255, 60, 60), (255, 220, 60),
                                                        (255, 70, 200), (240, 240, 255), (90, 220, 255),
                                                        (90, 255, 140), (190, 120, 255))


class Enemy:
    MESH = M.DART
    COL, ACC, CNAME = ORANGE, RED, "orange"
    HP, R, SC, PTS = 3, 1.3, 1.5, 100
    TOUCH = 2              # shield damage if it rams you
    name = "enemy"

    def __init__(self, w, x, y, z, **kw):
        self.w = w
        self.x, self.y, self.z = float(x), float(y), float(z)
        self.vx = self.vy = self.vz = 0.0
        self.hp = self.max_hp = self.HP * w.hp_scale
        self.r, self.sc = self.R, self.SC
        self.t = 0
        self.dead = self.gone = False
        self.flash = 0
        self.yaw = self.pitch = self.roll = 0.0
        self.spin = (0.0, 0.0, 0.0)
        self.locked = 0
        self.drop = kw.get("drop")
        self.prel = self.z - w.player.z
        self.boss_part = False
        self.setup(**kw)

    def setup(self, **kw):
        pass

    # ------------------------------------------------------------ behaviour
    def tick(self):
        self.t += 1
        self.act()
        self.x += self.vx
        self.y += self.vy
        self.z += self.vz
        self.yaw += self.spin[0]
        self.pitch += self.spin[1]
        self.roll += self.spin[2]
        if self.flash:
            self.flash -= 1
        if self.z < -14 or self.z > 200:
            self.gone = True

    def act(self):
        pass

    def keep_in(self, lim=RC + 0.8):
        d = math.hypot(self.x, self.y)
        if d > lim:
            self.x *= lim / d
            self.y *= lim / d

    def fire_ready(self, every):
        """True every `every` ticks (scaled by difficulty), staggered per enemy."""
        k = max(8, int(every / self.w.rate))
        return (self.t + id(self) % 37) % k == 0

    def spheres(self):
        yield self.x, self.y, self.z, self.r, self

    def hit(self, dmg, src=None):
        if self.dead:
            return False
        self.hp -= dmg
        self.flash = 3
        if self.hp <= 0:
            self.dead = True
            self.w.kill(self, src)
            return True
        return False

    def touch(self):
        """It rammed the player."""
        self.w.hurt(self.TOUCH, "ram", self.x, self.y)

    # ------------------------------------------------------------ looks
    def R_(self):
        return M.rot(self.yaw, self.pitch, self.roll)

    def draw(self, surf, cam):
        col = WHITE if self.flash else self.COL
        acc = WHITE if self.flash else self.ACC
        draw_mesh(surf, cam, self.MESH, self.x, self.y, self.z, self.R_(), self.sc, col, acc)
        if self.locked:
            self.w.draw_lock(surf, cam, self)

    def explode(self):
        w = self.w
        w.fx.explode(self.MESH, self.x, self.y, self.z, self.R_(), self.sc, self.COL, self.CNAME,
                     size=min(3.0, 0.6 + self.max_hp / 12), led_x=w.led_x(self.x, self.z))


# ---------------------------------------------------------------- small fry

class Glitch(Enemy):
    MESH = M.GLITCH
    COL, ACC, CNAME = PINK, ORANGE, "pink"
    HP, R, SC, PTS = 1, 1.0, 1.15, 40
    name = "glitch"

    def setup(self, cx=0.0, cy=0.0, rad=5.0, a0=0.0, turn=0.03, speed=1.7, **kw):
        self.cx, self.cy, self.rad, self.a, self.turn = cx, cy, rad, a0, turn
        self.vz = -speed * self.w.speed_scale
        if rng.random() < 0.5:
            self.COL, self.CNAME = ORANGE, "orange"
        self.spin = (0.0, 0.0, 0.12)

    def act(self):
        self.a += self.turn
        nx = self.cx + math.cos(self.a) * self.rad
        ny = self.cy + math.sin(self.a) * self.rad
        self.vx, self.vy = nx - self.x, ny - self.y
        if self.t == 1:
            self.x, self.y = nx, ny
            self.vx = self.vy = 0.0


class Dart(Enemy):
    MESH = M.DART
    COL, ACC, CNAME = ORANGE, RED, "orange"
    HP, R, SC, PTS = 3, 1.3, 1.6, 120
    name = "dart"

    def setup(self, tx=None, ty=None, speed=1.15, weave=0.0, shoot=True, **kw):
        self.tx = self.x if tx is None else tx
        self.ty = self.y if ty is None else ty
        self.vz = -speed * self.w.speed_scale
        self.weave = weave
        self.shoot = shoot and rng.random() < 0.55 * self.w.rate
        self.fired = False

    def act(self):
        tx = self.tx + math.sin(self.t * 0.05) * self.weave
        ty = self.ty + math.cos(self.t * 0.04) * self.weave * 0.6
        self.vx = (tx - self.x) * 0.04
        self.vy = (ty - self.y) * 0.04
        self.roll = -self.vx * 4
        p = self.w.player
        if self.shoot and not self.fired and self.z < 48 + 10 * self.w.rate:
            self.fired = True
            self.w.aim(self, 1.0)
        if self.z < p.z + 18 and self.t % 2 == 0:       # peel away from the ship at the last moment
            self.tx += 0.4 if self.x > p.x else -0.4


class Packet(Enemy):
    MESH = M.CUBE
    COL, ACC, CNAME = RED, YELLOW, "red"
    HP, R, SC, PTS = 12, 1.5, 1.7, 400
    name = "packet"

    def setup(self, station=None, life=None, **kw):
        self.station = station or rng.uniform(36, 60)
        self.life = life or rng.randint(400, 540)
        self.vz = -1.7
        self.ang = rng.uniform(0, TAU)
        self.orbit = rng.uniform(2.0, 4.5)
        self.ox, self.oy = self.x, self.y
        self.spin = (0.02, 0.015, 0.01)
        self.burst = 0

    def act(self):
        if self.t < self.life:
            if self.z > self.station:
                self.vz = max(-1.7, (self.station - self.z) * 0.06)
            else:
                self.vz *= 0.9
            self.ang += 0.012
            tx = self.ox + math.cos(self.ang) * self.orbit
            ty = self.oy + math.sin(self.ang) * self.orbit * 0.7
            self.vx, self.vy = (tx - self.x) * 0.03, (ty - self.y) * 0.03
            if self.z < self.station + 6 and self.fire_ready(80):
                self.burst = 3
            if self.burst and self.t % 6 == 0:
                self.burst -= 1
                self.w.aim(self, 1.05)
        else:
            self.vz = min(2.2, self.vz + 0.05)


class Spinner(Enemy):
    MESH = M.OCTA
    COL, ACC, CNAME = YELLOW, ORANGE, "gold"
    HP, R, SC, PTS = 6, 1.3, 1.45, 250
    name = "spinner"

    def setup(self, a0=0.0, rad=6.8, turn=0.018, speed=0.75, **kw):
        self.a, self.rad, self.turn = a0, rad, turn
        self.vz = -speed * self.w.speed_scale
        self.spin = (0.05, 0.03, 0.0)
        self.rings = {70, 40}

    def act(self):
        self.a += self.turn
        self.x = math.cos(self.a) * self.rad
        self.y = math.sin(self.a) * self.rad
        for zr in list(self.rings):
            if self.z < zr:
                self.rings.discard(zr)
                n = int(8 * self.w.density)
                self.w.ring_burst(self.x, self.y, self.z, n, 0.06, 0.85, rot0=self.a)


class Mine(Enemy):
    MESH = M.MINE
    COL, ACC, CNAME = WHITE, RED, "white"
    HP, R, SC, PTS = 5, 1.2, 1.3, 200
    TOUCH = 3
    name = "nullptr"

    def setup(self, **kw):
        self.vz = -V
        self.spin = (0.03, 0.04, 0.02)

    def act(self):
        p = self.w.player
        if self.z > p.z:
            self.vx = clamp((p.x - self.x) * 0.006, -0.03, 0.03)
            self.vy = clamp((p.y - self.y) * 0.006, -0.03, 0.03)
        blink = (self.t // (6 if self.z < 40 else 15)) % 2
        self.ACC = RED if blink else (120, 20, 20)

    def explode(self):
        super().explode()
        if self.z > self.w.player.z + 6:
            self.w.ring_burst(self.x, self.y, self.z, int(10 * self.w.density), 0.07, 0.65, col=RED)


class Turret(Enemy):
    MESH = M.TURRET
    COL, ACC, CNAME = GREEN, RED, "green"
    HP, R, SC, PTS = 10, 1.5, 1.6, 300
    name = "turret"

    def setup(self, a0=0.0, **kw):
        self.a = a0
        self.x = math.cos(a0) * (RT - 1.0)
        self.y = math.sin(a0) * (RT - 1.0)
        self.vz = -V
        self.roll = a0 + math.pi / 2

    def act(self):
        if 24 < self.z < 115 and self.fire_ready(56):
            self.w.aim(self, 1.0)


class Chaser(Enemy):
    MESH = M.CHASER
    COL, ACC, CNAME = PINK, VIOLET, "pink"
    HP, R, SC, PTS = 5, 1.3, 1.5, 300
    name = "chaser"

    def setup(self, **kw):
        self.vz = 1.35
        self.stop_at = rng.uniform(32, 46)
        self.shots = 2
        self.warned = False

    def act(self):
        p = self.w.player
        if self.z < p.z:
            self.vx = (p.x - self.x) * 0.01
            self.vy = (p.y - self.y) * 0.01
            if not self.warned:
                self.warned = True
                self.w.audio.play("alarm", gap=20)
        elif self.z < self.stop_at:
            self.vx *= 0.9
            self.vy *= 0.9
        else:
            self.vz = max(0.0, self.vz - 0.06) if self.shots else min(2.0, self.vz + 0.05)
            if self.vz == 0.0 and self.shots and self.t % 20 == 0:
                self.shots -= 1
                self.w.aim(self, 1.0)
        self.roll += 0.06


class Carrier(Enemy):
    MESH = M.CARRIER
    COL, ACC, CNAME = CYAN, PINK, "cyan"
    HP, R, SC, PTS = 45, 2.6, 1.9, 2000
    TOUCH = 3
    name = "dma carrier"

    def setup(self, station=58, life=720, **kw):
        self.station, self.life = station, life
        self.vz = -1.5
        self.spin = (0.0, 0.0, 0.004)
        if self.drop is None:
            self.drop = "pod"

    def act(self):
        if self.t < self.life:
            if self.z > self.station:
                self.vz = max(-1.5, (self.station - self.z) * 0.05)
            else:
                self.vz *= 0.9
            self.vx = (math.sin(self.t * 0.01) * 3 - self.x) * 0.01
            self.vy = (math.cos(self.t * 0.013) * 2 - self.y) * 0.01
            if self.z < self.station + 8 and self.fire_ready(70):
                self.w.aim(self, 0.95, n=int(3 + 2 * self.w.density), spread=1.6)
        else:
            self.vz = min(2.0, self.vz + 0.04)


class Shard(Enemy):
    """Thrown off by the TESSELLATOR: homes in on you for a while."""
    MESH = M.SHARD
    COL, ACC, CNAME = PINK, CYAN, "pink"
    HP, R, SC, PTS = 4, 1.1, 1.3, 150
    name = "shard"

    def setup(self, **kw):
        self.vz = -0.9
        self.spin = (0.08, 0.05, 0.1)

    def act(self):
        p = self.w.player
        if self.z > p.z + 6:
            self.vx += clamp(p.x - self.x, -1, 1) * 0.008
            self.vy += clamp(p.y - self.y, -1, 1) * 0.008
            self.vx *= 0.97
            self.vy *= 0.97


# ---------------------------------------------------------------- mid-bosses

class Elite(Carrier):
    """A mid-boss: a heavier carrier with a few attack patterns. Drops a weapon pod and a shield."""
    COL, ACC, CNAME = WHITE, PINK, "white"
    HP, R, SC, PTS = 150, 3.0, 2.5, 8000
    name = "elite"

    def setup(self, label="ELITE", col=None, **kw):
        super().setup(station=46, life=60 * 30, **kw)
        self.label = label
        if col:
            self.ACC = col
        self.drop = "pod+shield"
        self.pattern = 0

    def act(self):
        w = self.w
        if self.t < self.life:
            if self.z > self.station:
                self.vz = max(-1.5, (self.station - self.z) * 0.05)
            else:
                self.vz *= 0.9
            self.vx = (math.sin(self.t * 0.012) * 4 - self.x) * 0.012
            self.vy = (math.cos(self.t * 0.017) * 3 - self.y) * 0.012
            if self.z > self.station + 6:
                return
            phase = (self.t // 240) % 3
            if phase == 0 and self.fire_ready(9):
                a = self.t * 0.21
                w.shoot(self.x + math.cos(a) * 2, self.y + math.sin(a) * 2, self.z,
                        math.cos(a) * 0.05, math.sin(a) * 0.05, -0.85 * w.bspeed)
            elif phase == 1 and self.fire_ready(46):
                w.aim(self, 1.0, n=int(5 * w.density), spread=2.2)
            elif phase == 2 and self.fire_ready(70):
                w.ring_burst(self.x, self.y, self.z, int(14 * w.density), 0.05, 0.8, rot0=self.t * 0.1)
        else:
            self.vz = min(2.0, self.vz + 0.04)


# ---------------------------------------------------------------- gates

class Gate:
    """A FIREWALL across the tunnel with one opening. Hit the wall: lose shield. Thread it: bonus."""

    def __init__(self, w, hx, hy, z, hr=3.0, drift=0.0):
        self.w = w
        self.hx, self.hy, self.z, self.hr = hx, hy, float(z), hr
        self.drift = drift
        self.t = 0
        self.prel = self.z - w.player.z
        self.done = False
        self.result = None
        self.result_t = 0

    def tick(self):
        self.t += 1
        self.z -= V
        if self.drift:
            self.hx = math.sin(self.t * 0.02) * self.drift
        p = self.w.player
        rel = self.z - p.z
        if not self.done and self.prel > 0 >= rel:
            self.done = True
            d = math.hypot(p.x - self.hx, p.y - self.hy)
            if d < self.hr - 0.4 or not p.alive:
                self.result = "ok"
                self.w.gate_passed(self)
            else:
                self.result = "hit"
                self.w.gate_hit(self)
        self.prel = rel
        if self.result:
            self.result_t += 1

    @property
    def gone(self):
        return self.z < -3

    def draw(self, surf, cam):
        if self.z < NEAR + 0.5 or self.z > 170:
            return
        S = cam.S
        k = fog(self.z)
        hot = self.z - self.w.player.z < 26
        wall = scale_rgb((255, 70, 60) if hot and (self.t // 4) % 2 else (230, 60, 50), k)
        hole = scale_rgb((120, 255, 160), k)
        w = max(1, int(S * (1.6 if self.z < 30 else 1)))
        n = 24
        for i in range(n):
            a = i * TAU / n
            ca, sa = math.cos(a), math.sin(a)
            p0 = cam.p(self.hx + ca * self.hr, self.hy + sa * self.hr, self.z)
            # out to the tunnel wall along the same direction
            dx, dy = self.hx, self.hy
            b = dx * ca + dy * sa
            c = dx * dx + dy * dy - RT * RT
            t = -b + math.sqrt(max(0.0, b * b - c))
            p1 = cam.p(self.hx + ca * t, self.hy + sa * t, self.z)
            pygame.draw.line(surf, wall, p0, p1, w)
        for rr in (self.hr + 1.6, self.hr + 3.4, self.hr + 5.6):
            pts = []
            for i in range(n + 1):
                a = i * TAU / n
                x, y = self.hx + math.cos(a) * rr, self.hy + math.sin(a) * rr
                d = math.hypot(x, y)
                if d > RT:
                    x, y = x * RT / d, y * RT / d
                pts.append(cam.p(x, y, self.z))
            pygame.draw.lines(surf, scale_rgb(wall, 0.6), False, pts, max(1, S))
        circle3(surf, cam, hole, self.hx, self.hy, self.z, self.hr, 24, w)
        circle3(surf, cam, scale_rgb(hole, 0.5), self.hx, self.hy, self.z, self.hr - 0.4, 24, max(1, S))
