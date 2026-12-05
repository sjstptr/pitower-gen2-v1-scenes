"""The five bosses of the graphics pipeline, and their hazards (data beams and tear sheets)."""
import math

import pygame

from . import models as M
from .const import NEAR, RT, TAU, clamp, fog, rng, scale_rgb
from .enemies import CYAN, ORANGE, PINK, RED, WHITE, YELLOW, Shard
from .render import circle3, draw_mesh, line3, transform


# ---------------------------------------------------------------- hazards

class Beam:
    """A DATA BEAM along the tunnel at a fixed x, y: a flickering warning line, then a solid beam."""

    def __init__(self, w, x, y, z0, warn=60, live=40, col=(255, 80, 200)):
        self.w, self.x, self.y, self.z0 = w, x, y, z0
        self.t, self.warn, self.live = 0, warn, live
        self.col = col
        self.dodged = False

    @property
    def gone(self):
        return self.t > self.warn + self.live

    def tick(self):
        self.t += 1
        if self.t == self.warn:
            self.w.audio.play("beam", gap=6)
            self.w.fx.shake = max(self.w.fx.shake, 2.0)
        if self.warn <= self.t < self.warn + self.live:
            p = self.w.player
            if p.alive and math.hypot(p.x - self.x, p.y - self.y) < 1.25:
                if p.rolling and not self.dodged:
                    self.dodged = True
                    self.w.perfect_dodge(self.x, self.y)
                else:
                    self.w.hurt(3, "beam", self.x, self.y)

    def draw(self, surf, cam):
        S = cam.S
        if self.t < self.warn:
            if (self.t // 3) % 2:
                return
            col, wd = scale_rgb(self.col, 0.6), max(1, S)
        else:
            k = 1 - (self.t - self.warn) / self.live
            col, wd = scale_rgb((255, 255, 255), 0.6 + 0.4 * k), max(1, int(S * (3 + 3 * k)))
            for dx in (-0.35, 0.35):
                line3(surf, cam, self.col, (self.x + dx, self.y, max(NEAR, 2.0)), (self.x + dx, self.y, self.z0),
                      max(1, S))
        line3(surf, cam, col, (self.x, self.y, max(NEAR, 2.0)), (self.x, self.y, self.z0), wd)


class Sheet:
    """A TEAR: a thin sheet of light across the tunnel (horizontal at y=v, or vertical at x=v) flying at you."""

    def __init__(self, w, axis, v, z, speed=1.05, col=(255, 150, 50)):
        self.w, self.axis, self.v, self.z = w, axis, v, float(z)
        self.vz = -speed * w.bspeed
        self.col = col
        self.prel = self.z - w.player.z
        self.done = False

    @property
    def gone(self):
        return self.z < NEAR

    def tick(self):
        self.z += self.vz
        p = self.w.player
        rel = self.z - p.z
        if not self.done and self.prel > 0 >= rel:
            self.done = True
            d = abs((p.y if self.axis == "y" else p.x) - self.v)
            if d < 0.75 and p.alive:
                if p.rolling:
                    self.w.perfect_dodge(p.x, p.y)
                else:
                    self.w.hurt(2, "sheet", p.x, p.y)
            elif d < 2.0:
                self.w.graze(p.x, p.y, p.z)
        self.prel = rel

    def draw(self, surf, cam):
        if self.z > 170:
            return
        S = cam.S
        half = math.sqrt(max(0.0, RT * RT - self.v * self.v)) if self.w.tunnel_round else 13.0
        k = fog(self.z)
        hot = self.z - self.w.player.z < 20
        col = scale_rgb((255, 255, 255) if hot else self.col, k)
        for off, wk in ((0.0, 1.6), (-0.3, 1.0), (0.3, 1.0)):
            if self.axis == "y":
                a, b = (-half, self.v + off, self.z), (half, self.v + off, self.z)
            else:
                a, b = (self.v + off, -half, self.z), (self.v + off, half, self.z)
            line3(surf, cam, col if off == 0 else scale_rgb(self.col, k * 0.6), a, b, max(1, int(S * wk)))


# ---------------------------------------------------------------- base

class Part:
    """A hittable sphere on a boss."""

    def __init__(self, boss, name, r, hp=None, mult=1.0):
        self.boss, self.name, self.r = boss, name, r
        self.hp = self.max_hp = hp
        self.mult = mult
        self.x = self.y = self.z = 0.0
        self.dead = False
        self.flash = 0
        self.locked = 0
        self.alive_needed = True

    def hit(self, dmg, src=None):
        return self.boss.hit_part(self, dmg, src)


class Boss:
    title = "BOSS"
    HP = 1500
    TIME = 100
    STATION = 50
    PHASES = [(1.0, "")]          # (hp fraction where the phase starts, label)
    MESH = M.ICO
    SC = 4.0
    COL, ACC, CNAME = WHITE, PINK, "white"

    def __init__(self, w):
        self.w = w
        self.x, self.y, self.z = 0.0, 2.0, 185.0
        self.hp = self.max_hp = self.HP * w.boss_scale
        self.t = 0
        self.state = "enter"
        self.timer = self.TIME * 60
        self.phase = 0
        self.label, self.label_t = "", 0
        self.flash = 0
        self.dead = False
        self.dying = 0
        self.invuln = True
        self.yaw = self.pitch = self.roll = 0.0
        self.core = Part(self, "core", 2.0)
        self.parts = [self.core]
        self.locked = 0
        self.setup()

    def setup(self):
        pass

    # the boss as an "enemy" for weapons that look at enemies
    @property
    def r(self):
        return self.core.r

    def spheres(self):
        if self.state != "fight":
            return
        for p in self.parts:
            if not p.dead:
                yield p.x, p.y, p.z, p.r, p

    def say(self, text, t=90):
        self.label, self.label_t = text, t

    def hit_part(self, part, dmg, src):
        if self.state != "fight" or part.dead:
            return False
        if self.invuln or part.mult <= 0:
            self.w.fx.sparks_at(part.x, part.y, part.z, 1, 0.2, "white")
            return False
        part.flash = 3
        self.flash = 2
        dmg *= part.mult
        if part.hp is not None:
            part.hp -= dmg
            if part.hp <= 0:
                part.dead = True
                self.part_destroyed(part)
        self.hp -= dmg
        if self.hp <= 0:
            self.hp = 0
            self.begin_death()
            return True
        new = max(i for i, (th, _) in enumerate(self.PHASES) if self.hp / self.max_hp <= th)
        if new > self.phase:
            self.phase = new
            self.enter_phase(new)
        return False

    def part_destroyed(self, part):
        w = self.w
        w.fx.sparks_at(part.x, part.y, part.z, 30, 0.6, "orange")
        w.fx.ring(part.x, part.y, part.z, 1.0, 0.5, 20, "orange")
        w.audio.play("boom_m", gap=1)
        w.add_score(5000, part.x, part.y, part.z)

    def enter_phase(self, i):
        label = self.PHASES[i][1]
        if label:
            self.say(label)
        self.w.audio.play("phase", gap=1)
        self.w.fx.flash_screen((60, 20, 40), 10)
        self.w.clear_bullets(bits=True)

    def begin_death(self):
        self.state = "dying"
        self.dying = 0
        self.w.clear_bullets(bits=True)
        self.w.hazards.clear()
        self.w.audio.song(None)

    def tick(self):
        self.t += 1
        if self.flash:
            self.flash -= 1
        for p in self.parts:
            if p.flash:
                p.flash -= 1
        if self.label_t:
            self.label_t -= 1
        if self.state == "enter":
            self.z += (self.STATION - self.z) * 0.035
            self.pose()
            if abs(self.z - self.STATION) < 1.5:
                self.state = "fight"
                self.invuln = False
                self.t = 0
                self.say(self.PHASES[0][1] or self.title, 90)
            return
        if self.state == "fight":
            self.timer -= 1
            self.pose()
            self.fight()
            if self.timer <= 0:
                self.state = "flee"
                self.say("ESCAPED", 90)
                self.w.clear_bullets(bits=False)
            return
        if self.state == "flee":
            self.z += 2.5
            self.pose()
            if self.z > 220:
                self.dead = True
                self.w.boss_gone(fled=True)
            return
        if self.state == "dying":
            self.dying += 1
            self.pose()
            if self.dying % 7 == 0:
                rx, ry = rng.uniform(-self.SC, self.SC), rng.uniform(-self.SC, self.SC)
                self.w.fx.sparks_at(self.x + rx, self.y + ry, self.z, 18, 0.5, rng.choice(("orange", "white", "pink")))
                self.w.fx.ring(self.x + rx, self.y + ry, self.z, 0.5, 0.4, 16, "orange")
                self.w.audio.play("boom_s", gap=3)
                self.w.fx.shake = max(self.w.fx.shake, 3)
            if self.dying >= 130:
                self.dead = True
                self.final_blast()
                self.w.boss_gone(fled=False)

    def final_blast(self):
        w = self.w
        w.fx.shatter(self.MESH, self.x, self.y, self.z, self.R(), self.SC, self.COL, speed=0.6)
        w.fx.sparks_at(self.x, self.y, self.z, 90, 1.2, "white")
        w.fx.ring(self.x, self.y, self.z, 2, 1.4, 30, "white")
        w.fx.ring(self.x, self.y, self.z, 1, 0.9, 40, "orange")
        w.fx.flash_screen((255, 255, 255), 22)
        w.fx.shake = 10
        w.audio.play("boom_l", gap=1)
        w.fx.events.append(("bossdown", 0.5, 1.0))

    def pose(self):
        self.core.x, self.core.y, self.core.z = self.x, self.y, self.z

    def fight(self):
        pass

    def R(self):
        return M.rot(self.yaw, self.pitch, self.roll)

    def draw(self, surf, cam):
        hot = self.flash and self.state == "fight"
        draw_mesh(surf, cam, self.MESH, self.x, self.y, self.z, self.R(), self.SC, WHITE if hot else self.COL,
                  self.ACC, width=max(1, int(cam.S * 1.6)))
        self.draw_core(surf, cam)

    def draw_core(self, surf, cam):
        c = self.core
        if c.dead or c.z < NEAR:
            return
        col = WHITE if c.flash else (255, 80, 120) if not self.invuln else (110, 110, 140)
        circle3(surf, cam, scale_rgb(col, fog(c.z)), c.x, c.y, c.z, c.r, 12, max(1, cam.S),
                rot0=self.t * 0.05)
        if c.locked:
            self.w.draw_lock(surf, cam, c)

    # helpers
    def wobble(self, ax=3.0, ay=2.0, sx=0.008, sy=0.011):
        self.x = math.sin(self.t * sx) * ax
        self.y = 1.0 + math.sin(self.t * sy) * ay


# ---------------------------------------------------------------- 1: BUS MASTER

class BusMaster(Boss):
    title = "BUS MASTER"
    HP = 800
    PHASES = [(1.0, "ARBITRATING"), (0.45, "DIRECT MEMORY ACCESS")]
    COL, ACC = CYAN, PINK
    SC = 1.0

    def setup(self):
        v, e = [], []
        for z in (-0.7, 0.7):
            rv, re = M.ring(8, 5.6, z, 0, len(v), math.pi / 8)
            v += rv
            e += re
        e += [(k, 8 + k, 1) for k in range(8)]
        rv, re = M.ring(8, 4.6, 0, 1, len(v), math.pi / 8)
        v += rv
        e += re
        self.mesh = M.Mesh(v, e)
        self.MESH = self.mesh
        self.nodes = [Part(self, "node", 1.4, hp=120 * self.w.boss_scale) for _ in range(4)]
        self.parts = self.nodes + [self.core]
        self.core.mult = 0.0
        self.core.r = 1.9
        self.next_spiral = 240
        self.spiral_t = 0
        self.next_beam = 120

    def pose(self):
        if self.state == "fight":
            self.wobble(3.0, 2.0)
        self.roll = self.t * (0.008 if self.phase == 0 else 0.014)
        super().pose()
        for i, n in enumerate(self.nodes):
            a = self.roll + i * math.pi / 2 + math.pi / 4
            n.x, n.y, n.z = self.x + math.cos(a) * 5.6, self.y + math.sin(a) * 5.6, self.z

    def part_destroyed(self, part):
        super().part_destroyed(part)
        if all(n.dead for n in self.nodes):
            self.core.mult = 1.0
            self.say("CORE EXPOSED")

    def fight(self):
        w = self.w
        for i, n in enumerate(self.nodes):
            if not n.dead and (self.t + i * 17) % max(20, int(64 / w.rate)) == 0:
                w.aim_from(n.x, n.y, n.z, 1.0)
        if self.t >= self.next_spiral:
            self.spiral_t = 100
            self.next_spiral = self.t + (300 if self.phase == 0 else 220)
        if self.spiral_t:
            self.spiral_t -= 1
            if self.spiral_t % 6 == 0:
                arms = 8 if self.phase == 0 else 12
                for k in range(0, arms, 2 if w.density < 1 else 1):
                    a = self.roll * 3 + k * TAU / arms
                    w.shoot(self.x + math.cos(a) * 5.6, self.y + math.sin(a) * 5.6, self.z, 0.0, 0.0,
                            -0.8 * w.bspeed, col=(255, 90, 210))
        if self.core.mult > 0 and self.t >= self.next_beam:
            self.next_beam = self.t + 230
            p = w.player
            spots = [(p.x, p.y)] + [(rng.uniform(-6, 6), rng.uniform(-5, 5)) for _ in range(2)]
            for bx, by in spots:
                w.hazards.append(Beam(w, bx, by, self.z))
            w.audio.play("charge", gap=1)
        if self.phase >= 1 and self.t % max(30, int(90 / w.rate)) == 0:
            w.ring_burst(self.x, self.y, self.z, int(12 * w.density), 0.05, 0.9, rot0=self.roll)

    def draw(self, surf, cam):
        super().draw(surf, cam)
        for n in self.nodes:
            if n.dead:
                continue
            col = WHITE if n.flash else RED
            draw_mesh(surf, cam, M.CUBE, n.x, n.y, n.z, M.rot(self.t * 0.03, self.t * 0.02, 0), 1.5, col, YELLOW)
            if n.locked:
                self.w.draw_lock(surf, cam, n)
        if self.core.mult == 0 and self.state == "fight":
            circle3(surf, cam, scale_rgb((90, 120, 255), fog(self.z) * (0.6 + 0.4 * math.sin(self.t * 0.2))),
                    self.x, self.y, self.z, 2.6, 16, max(1, cam.S))
        if not self.core.dead:
            draw_mesh(surf, cam, M.ICO, self.x, self.y, self.z, M.rot(self.t * 0.02, self.t * 0.03, 0), 1.7,
                      WHITE if self.core.flash else (255, 90, 140), YELLOW)


# ---------------------------------------------------------------- 2: TESSELLATOR

class Tessellator(Boss):
    title = "TESSELLATOR"
    HP = 1400
    PHASES = [(1.0, "SUBDIVIDING"), (0.66, "STELLATED"), (0.33, "VERTEX OVERFLOW")]
    COL, ACC = PINK, CYAN
    SC = 1.0

    def setup(self):
        self.base = M.ico(4.2)
        self.MESH = self.base
        self.core.r = 4.0
        self.next_shards = 200
        self.lunge = 0
        self.next_lunge = 420

    def pose(self):
        if self.state == "fight" and not self.lunge:
            self.wobble(3.5, 2.5, 0.009, 0.013)
        self.yaw = self.t * (0.01 + 0.006 * self.phase)
        self.pitch = self.t * 0.007
        super().pose()

    def morph(self):
        k = 1.0 + (0.35 + 0.15 * math.sin(self.t * 0.15)) * (self.phase >= 1)
        v = [(x * k, y * k, z * k) for x, y, z in self.base.v]
        return M.Mesh(v, [(a, b, s) for a, b, s in self.base.e])

    def fight(self):
        w = self.w
        R = self.R()
        if self.lunge:
            self.lunge += 1
            p = w.player
            if self.lunge < 50:
                self.z += (p.z + 9 - self.z) * 0.06
                self.x += (p.x - self.x) * 0.04
                self.y += (p.y - self.y) * 0.04
            elif self.lunge == 50:
                w.ring_burst(self.x, self.y, self.z, int(16 * w.density), 0.09, 0.6)
            elif self.lunge > 70:
                self.z += (self.STATION - self.z) * 0.05
                if abs(self.z - self.STATION) < 1.0:
                    self.lunge = 0
            return
        if self.t % max(30, int(72 / w.rate)) == 0:
            pts = transform(self.base, self.x, self.y, self.z, R, 1.0)
            for q in rng.sample(pts, min(len(pts), int(4 + 2 * self.phase * w.density))):
                w.aim_from(q[0], q[1], q[2], 0.95)
        if self.t >= self.next_shards:
            self.next_shards = self.t + (360 if self.phase < 2 else 280)
            pts = transform(self.base, self.x, self.y, self.z, R, 1.0)
            for q in rng.sample(pts, 3 + self.phase):
                w.spawn(Shard, q[0], q[1], q[2])
            self.say("SUBDIVIDE", 50)
        if self.phase >= 1 and self.t % max(26, int(60 / w.rate)) == 0:
            w.ring_burst(self.x, self.y, self.z, int(10 * w.density), 0.06, 0.85, rot0=self.t * 0.07)
        if self.phase >= 2 and self.t >= self.next_lunge:
            self.next_lunge = self.t + 420
            self.lunge = 1
            self.say("RAM", 40)
            w.audio.play("warn", gap=1)

    def draw(self, surf, cam):
        hot = self.flash and self.state == "fight"
        mesh = self.morph()
        draw_mesh(surf, cam, mesh, self.x, self.y, self.z, self.R(), 1.0, WHITE if hot else self.COL, self.ACC,
                  width=max(1, int(cam.S * 1.6)))
        if self.phase >= 1:
            draw_mesh(surf, cam, M.OCTA, self.x, self.y, self.z, M.rot(-self.t * 0.03, 0, self.t * 0.02), 2.0,
                      YELLOW, WHITE)


# ---------------------------------------------------------------- 3: SCREEN TEAR

class ScreenTear(Boss):
    title = "SCREEN TEAR"
    HP = 1600
    PHASES = [(1.0, "HORIZONTAL SYNC LOST"), (0.6, "VERTICAL SYNC LOST"), (0.3, "FULL TEAR")]
    COL, ACC = ORANGE, YELLOW
    SC = 1.0

    def setup(self):
        v, e = [], []
        hw, hh = 7.0, 1.8
        for z in (-0.5, 0.5):
            b = len(v)
            v += [(-hw, -hh, z), (hw, -hh, z), (hw, hh, z), (-hw, hh, z)]
            e += [(b, b + 1), (b + 1, b + 2), (b + 2, b + 3), (b + 3, b)]
        e += [(0, 4), (1, 5), (2, 6), (3, 7)]
        for k in range(1, 6):
            yy = -hh + k * (2 * hh / 6)
            b = len(v)
            v += [(-hw + 0.4, yy, -0.5), (hw - 0.4, yy, -0.5)]
            e.append((b, b + 1, 1))
        self.MESH = M.Mesh(v, e)
        self.emitters = [Part(self, "emitter", 1.5, hp=220 * self.w.boss_scale, mult=0.8) for _ in range(2)]
        self.parts = [self.core] + self.emitters
        self.core.r = 1.9
        self.next_tear = 90

    def pose(self):
        if self.state == "fight":
            self.x = math.sin(self.t * 0.006) * 2.0
            self.y = math.sin(self.t * 0.013) * (2.0 + self.phase)
        super().pose()
        for i, e in enumerate(self.emitters):
            e.x, e.y, e.z = self.x + (-7.6 if i == 0 else 7.6), self.y, self.z

    def fight(self):
        w = self.w
        p = w.player
        if self.t >= self.next_tear:
            self.next_tear = self.t + max(40, int((95 if self.phase == 0 else 80) / w.rate))
            w.audio.play("sheet", gap=4)
            mode = self.phase if self.phase < 2 else rng.choice((0, 1, 2))
            if mode == 0 or mode == 2:
                ys = [p.y + rng.uniform(-0.6, 0.6)] + [rng.uniform(-7, 7)]
                for yy in ys:
                    w.hazards.append(Sheet(w, "y", clamp(yy, -7, 7), self.z))
            if mode >= 1:
                xs = [p.x + rng.uniform(-0.6, 0.6)]
                for xx in xs:
                    w.hazards.append(Sheet(w, "x", clamp(xx, -7, 7), self.z + 6, col=(255, 70, 200)))
        alive = [e for e in self.emitters if not e.dead]
        for i, e in enumerate(alive):
            if (self.t + i * 23) % max(22, int(55 / w.rate)) == 0:
                w.aim_from(e.x, e.y, e.z, 1.0, n=3 if self.phase else 1, spread=1.4)
        if self.phase >= 2 and self.t % max(40, int(90 / w.rate)) == 0:
            w.ring_burst(self.x, self.y, self.z, int(10 * w.density), 0.07, 0.8)

    def draw(self, surf, cam):
        super().draw(surf, cam)
        for e in self.emitters:
            if not e.dead:
                draw_mesh(surf, cam, M.OCTA, e.x, e.y, e.z, M.rot(self.t * 0.05, 0, self.t * 0.03), 1.5,
                          WHITE if e.flash else YELLOW, RED)
                if e.locked:
                    self.w.draw_lock(surf, cam, e)
        if not self.core.dead:
            draw_mesh(surf, cam, M.octa(1.0, 1.6), self.x, self.y, self.z, M.rot(self.t * 0.04, 0, 0), 1.6,
                      WHITE if self.core.flash else RED, YELLOW)


# ---------------------------------------------------------------- 4: Z-FIGHTER

class ZFighter(Boss):
    title = "Z-FIGHTER"
    HP = 1600
    PHASES = [(1.0, "DEPTH CONFLICT"), (0.5, "OVERDRAW")]
    COL, ACC = (130, 170, 255), CYAN
    SC = 3.0
    MESH = M.CHASER

    def setup(self):
        self.twin = Part(self, "twin", 2.4)
        self.core.r = 2.4
        self.parts = [self.core, self.twin]
        self.real = 0                  # which of the two takes damage
        self.next_swap = 360
        self.dive = 0
        self.next_dive = 480
        self.stream = 0

    def pose(self):
        th = self.t * 0.012
        if self.state == "enter":
            self.x, self.y = 0.0, 2.0
        a = (math.cos(th) * 5.0, math.sin(th * 1.3) * 3.5 + 1.0, self.z - 9)
        b = (-math.cos(th) * 5.0, -math.sin(th * 1.3) * 3.5 + 1.0, self.z + 9)
        if self.dive:
            a = self.dive_pos
        real, twin = (a, b) if self.real == 0 else (b, a)
        self.core.x, self.core.y, self.core.z = real
        self.twin.x, self.twin.y, self.twin.z = twin
        self.core.mult, self.twin.mult = 1.0, 0.0
        self.x, self.y = 0.0, 1.0

    def fight(self):
        w = self.w
        p = w.player
        if self.t >= self.next_swap and not self.dive:
            self.next_swap = self.t + rng.randint(260, 380)
            self.real = 1 - self.real
            self.say("Z-FIGHT!", 40)
            w.audio.play("phase", gap=1)
            w.fx.flash_screen((40, 60, 120), 8)
        if self.dive:
            self.dive += 1
            d = self.dive
            x0, y0, z0 = self.dive_pos
            if d < 70:                       # swoop past the ship to behind it
                tz = -6.0
                self.dive_pos = (x0 + (p.x - x0) * 0.03, y0 + (p.y + 3 - y0) * 0.03, z0 + (tz - z0) * 0.05)
            elif d < 160:                    # come back from behind, firing forwards
                self.dive_pos = (x0 + (p.x - x0) * 0.02, y0 + (p.y - y0) * 0.02, z0 + 0.45)
                if d % 10 == 0:
                    w.shoot(x0, y0, z0, (p.x - x0) * 0.004, (p.y - y0) * 0.004, 0.95, col=(255, 90, 90))
            else:
                self.dive_pos = (x0, y0, z0 + (self.STATION - 9 - z0) * 0.05)
                if abs(self.dive_pos[2] - (self.STATION - 9)) < 1:
                    self.dive = 0
            return
        if self.phase >= 1 and self.t >= self.next_dive and self.real == 0:
            self.next_dive = self.t + 520
            self.dive = 1
            c = self.core
            self.dive_pos = (c.x, c.y, c.z)
            self.say("BEHIND YOU", 60)
            w.audio.play("alarm", gap=1)
            return
        for i, part in enumerate((self.core, self.twin)):
            k = (self.t + i * 60) % max(60, int(150 / w.rate))
            if k < 40 and k % 8 == 0:
                for dx in (-0.9, 0.9):
                    w.aim_from(part.x + dx, part.y, part.z, 1.1, col=(160, 190, 255) if i else (255, 90, 90))
        if self.phase >= 1 and self.t % max(45, int(100 / w.rate)) == 0:
            w.ring_burst(self.core.x, self.core.y, self.core.z, int(10 * w.density), 0.06, 0.85)

    def draw(self, surf, cam):
        for part in (self.core, self.twin):
            if part.z < NEAR:
                continue
            real = part is self.core
            R = M.rot(0, 0, math.sin(self.t * 0.03) * 0.5 + (0.0 if real else 0.3))
            if real:
                draw_mesh(surf, cam, M.CHASER, part.x, part.y, part.z, M.rot(math.pi, 0, 0) if not self.dive or
                          self.dive < 70 else R, self.SC, WHITE if part.flash else (255, 110, 110), YELLOW,
                          width=max(1, int(cam.S * 1.6)))
            elif (self.t // 2) % 3:
                draw_mesh(surf, cam, M.CHASER, part.x, part.y, part.z, M.rot(math.pi, 0, 0), self.SC,
                          (90, 110, 190), (60, 80, 150))
            if part.locked:
                self.w.draw_lock(surf, cam, part)

    def draw_core(self, surf, cam):
        pass


# ---------------------------------------------------------------- 5: BLACK SCREEN

class BlackScreen(Boss):
    title = "BLACK SCREEN"
    HP = 3200
    TIME = 140
    PHASES = [(1.0, "NO SIGNAL"), (0.7, "SIGNAL LOSS"), (0.4, "TEARING"), (0.15, "FATAL EXCEPTION 0X3D")]
    COL, ACC = (200, 200, 220), RED
    SC = 6.0
    MESH = M.cube(1.0)

    def setup(self):
        self.core.r = 2.4
        self.next_beam = 200
        self.next_tear = 100
        self.blackout = 0
        self.next_black = 300
        self.next_shards = 260

    def pose(self):
        if self.state == "fight":
            self.wobble(2.5, 1.8, 0.006, 0.009)
        self.yaw = self.t * 0.006
        self.pitch = self.t * 0.004
        super().pose()

    def fight(self):
        w = self.w
        p = w.player
        R = self.R()
        rate = w.rate
        if self.t % max(8, int(14 / rate)) == 0:
            pts = transform(self.MESH, self.x, self.y, self.z, R, self.SC)
            q = pts[(self.t // 14) % 8]
            a = self.t * 0.13
            w.shoot(q[0], q[1], q[2], math.cos(a) * 0.04, math.sin(a) * 0.04, -0.85 * w.bspeed, col=(255, 60, 60))
        if self.t % max(30, int(70 / rate)) == 0:
            w.aim_from(self.x, self.y, self.z, 1.05, n=3, spread=1.5)
        if self.phase >= 1:
            if self.t >= self.next_black:
                self.next_black = self.t + 520
                self.blackout = 150
                self.say("SIGNAL LOSS", 50)
            if self.t >= self.next_beam:
                self.next_beam = self.t + 260
                for bx, by in [(p.x, p.y)] + [(rng.uniform(-6, 6), rng.uniform(-5, 5)) for _ in range(3)]:
                    w.hazards.append(Beam(w, bx, by, self.z, col=(255, 60, 60)))
                w.audio.play("charge", gap=1)
        if self.blackout:
            self.blackout -= 1
        if self.phase >= 2 and self.t >= self.next_tear:
            self.next_tear = self.t + max(50, int(110 / rate))
            w.hazards.append(Sheet(w, "y", clamp(p.y + rng.uniform(-0.5, 0.5), -7, 7), self.z))
            w.hazards.append(Sheet(w, "x", clamp(p.x + rng.uniform(-0.5, 0.5), -7, 7), self.z + 8, col=(255, 70, 70)))
            w.audio.play("sheet", gap=4)
        if self.phase >= 2 and self.t >= self.next_shards:
            self.next_shards = self.t + 400
            for _ in range(4):
                w.spawn(Shard, self.x + rng.uniform(-4, 4), self.y + rng.uniform(-4, 4), self.z)
        if self.phase >= 3 and self.t % max(16, int(34 / rate)) == 0:
            w.ring_burst(self.x, self.y, self.z, int(14 * w.density), 0.055, 0.8, rot0=self.t * 0.05,
                         col=(255, 255, 255))

    def draw(self, surf, cam):
        super().draw(surf, cam)
        c = self.core
        if self.state in ("fight", "enter", "dying") and c.z > NEAR:
            k = fog(c.z)
            pulse = 0.6 + 0.4 * math.sin(self.t * 0.12)
            circle3(surf, cam, scale_rgb((255, 40, 40), k * pulse), c.x, c.y, c.z, 2.6, 20, max(1, int(cam.S * 1.5)))
            circle3(surf, cam, scale_rgb((255, 200, 200), k), c.x, c.y, c.z, 0.9, 12, max(1, cam.S))
            p = self.w.player
            ex = c.x + clamp(p.x - c.x, -1, 1) * 1.2
            ey = c.y + clamp(p.y - c.y, -1, 1) * 1.2
            sx, sy = cam.p(ex, ey, c.z - 0.5)
            pygame.draw.circle(surf, scale_rgb((255, 255, 255), k), (int(sx), int(sy)), max(1, int(cam.k(c.z) * 0.6)))

    def draw_core(self, surf, cam):
        pass


BOSSES = [BusMaster, Tessellator, ScreenTear, ZFighter, BlackScreen]
