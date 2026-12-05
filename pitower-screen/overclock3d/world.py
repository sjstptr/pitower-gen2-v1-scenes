"""One stage of THIRD DIMENSION: the ship, weapons, enemies, bullets, pickups, bosses and the rules."""
import math

import pygame

from overclock import font
from . import models as M
from . import stages
from .bosses import BOSSES
from .const import (CX, NEAR, RC, RT, STAGES, TAU, V, W, WEAPON_COL, WEAPON_LETTER, WEAPONS, ZCLIP, ZMAX, ZMIN, ZSTART,
                    clamp, fog, rng, scale_rgb)
from .enemies import Elite, Gate
from .fx import FX
from .render import Backdrop, Camera, Tunnel, circle3, draw_mesh, line3

ROLL_TICKS = 30
ROLL_CD = 200
SHIP_SC = 1.45
SHIP_TILT = -0.28      # drawn nose-up a touch so the camera sees the top of the ship
HIT_R = 0.62
GRAZE_R = 2.3
LEVEL_MAX = 4


class Player:
    def __init__(self, run):
        self.x, self.y, self.z = 0.0, -2.5, ZSTART
        self.vx = self.vy = 0.0
        self.alive = True
        self.respawn = 0
        self.inv = 120
        self.bank = self.pitch = 0.0
        self.roll_t = 0
        self.roll_dir = 1
        self.roll_angle = 0.0
        self.roll_cd = 0
        self.fire_cd = 0
        self.locks = []
        self.lock_cd = 0
        self.holding = 0
        self.dumb_cd = 0
        self.hurt_t = 0
        self.trail = []

    @property
    def rolling(self):
        return self.roll_t > 0


class Shot:
    __slots__ = ("x", "y", "z", "pz", "vx", "vy", "vz", "dmg", "kind", "life", "pierce", "hits", "target", "col",
                 "turn")

    def __init__(self, x, y, z, vx, vy, vz, dmg, kind, life, col, pierce=0, target=None):
        self.x, self.y, self.z, self.pz = x, y, z, z
        self.vx, self.vy, self.vz = vx, vy, vz
        self.dmg, self.kind, self.life, self.col = dmg, kind, life, col
        self.pierce = pierce
        self.hits = None
        self.target = target
        self.turn = 0.0


class Bullet:
    __slots__ = ("x", "y", "z", "vx", "vy", "vz", "col", "prel", "grazed", "dodged", "big")

    def __init__(self, x, y, z, vx, vy, vz, col, prel, big=False):
        self.x, self.y, self.z = x, y, z
        self.vx, self.vy, self.vz = vx, vy, vz
        self.col = col
        self.prel = prel
        self.grazed = self.dodged = False
        self.big = big


class Pickup:
    def __init__(self, kind, x, y, z, start=None):
        self.kind = kind
        self.x, self.y, self.z = x, y, z
        self.vx, self.vy = rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03)
        self.t = 0
        self.letter = start if start is not None else rng.randrange(len(WEAPONS))
        self.prel = None
        self.taken = False

    @property
    def weapon(self):
        return WEAPONS[self.letter % len(WEAPONS)]


class Shockwave:
    def __init__(self, z):
        self.z = z
        self.hit = set()

    @property
    def gone(self):
        return self.z > 175


class World:
    def __init__(self, game, run, stage):
        self.game = game
        self.run = run
        self.stage = stage
        self.spec = STAGES[stage]
        self.audio = game.audio
        self.settings = game.settings
        S = game.S
        self.fx = FX(game.max_sparks, game.max_debris)
        self.cam = Camera(S)
        self.tunnel = Tunnel(self.spec)
        self.tunnel_round = self.spec["shape"][0] == "poly"
        self.backdrop = Backdrop(S, seed=11 + stage)
        d, loop = run.diff, run.loop
        self.bspeed = d["bspeed"] * (1 + 0.1 * loop)
        self.rate = d["rate"] * (1 + 0.25 * loop)
        self.density = d["density"] * (1 + 0.2 * loop)
        self.hp_scale = (1 + 0.1 * stage) * (1 + 0.3 * loop)
        self.boss_scale = (1 + 0.35 * loop) * (0.8 if run.difficulty == "EASY" else 1.0)
        self.speed_scale = 1 + 0.08 * loop
        self.player = Player(run)
        self.enemies, self.shots, self.bullets = [], [], []
        self.pickups, self.bits, self.gates, self.hazards, self.waves = [], [], [], [], []
        self.boss = None
        self.midboss = None
        self.t = 0
        self.st = 0
        self.state, self.state_t = "play", 0
        self.scroll = 0.0
        self.speed = 1.0
        self.script = stages.build(stage, self)
        self.si = 0
        self.kills = 0
        self.no_miss = True
        self.boss_bonus = 0
        self.boss_fled = False
        self.boss_time = 0
        self.gates_ok = self.gates_total = 0
        self.dodges = 0
        self.hits = {}
        self.prev_state = "play"
        self.bsod = 0
        self.targets = []
        self.bend = (0.0, 0.0)
        self.toast, self.toast_t = "", 0
        self.oc_lines = [(rng.uniform(0, TAU), rng.uniform(0.3, 1.0)) for _ in range(26)]

    # ================================================================ helpers for enemies
    def spawn(self, cls, x, y, z, **kw):
        e = cls(self, x, y, z, **kw)
        self.enemies.append(e)
        return e

    def shoot(self, x, y, z, vx, vy, vz, col=(255, 80, 200), big=False):
        if len(self.bullets) >= self.game.max_bullets:
            return
        self.bullets.append(Bullet(x, y, z, vx, vy, vz, col, z - self.player.z, big))

    def aim_from(self, x, y, z, speed=1.0, n=1, spread=1.4, col=(255, 80, 200)):
        p = self.player
        speed *= self.bspeed
        lead = 0.0
        for i in range(n):
            off = (i - (n - 1) / 2) * spread
            tx = p.x + p.vx * lead + off
            ty = p.y + p.vy * lead + (abs(off) * 0.25 if n > 1 else 0.0)
            dx, dy, dz = tx - x, ty - y, p.z - z
            d = math.sqrt(dx * dx + dy * dy + dz * dz) or 1.0
            self.shoot(x, y, z, dx / d * speed, dy / d * speed, dz / d * speed, col)

    def aim(self, e, speed=1.0, n=1, spread=1.4):
        if e.z < self.player.z + 6:
            return
        self.aim_from(e.x, e.y, e.z - e.r, speed, n, spread)
        self.audio.play("boss_shot", gap=3)

    def ring_burst(self, x, y, z, n, out=0.06, speed=0.85, rot0=0.0, col=(255, 200, 60)):
        if z < self.player.z + 6:
            return
        n = max(4, n)
        for k in range(n):
            a = rot0 + k * TAU / n
            self.shoot(x, y, z, math.cos(a) * out, math.sin(a) * out, -speed * self.bspeed, col)

    def led_x(self, x, z):
        return clamp(self.cam.p(x, 0.0, max(z, NEAR))[0] / (W * self.cam.S), 0.0, 1.0)

    def draw_lock(self, surf, cam, t):
        if t.z < NEAR + 0.5:
            return
        sx, sy = cam.p(t.x, t.y, t.z)
        r = max(5 * cam.S, t.r * cam.k(t.z) * 1.2)
        a = self.t * 0.12
        pts = [(sx + math.cos(a + k * TAU / 4) * r, sy + math.sin(a + k * TAU / 4) * r) for k in range(4)]
        pygame.draw.lines(surf, (255, 150, 50), True, pts, max(1, cam.S))

    # ================================================================ scoring
    def add_score(self, pts, x=None, y=None, z=None, label=True):
        r = self.run
        pts = int(pts * r.mult() * r.diff["score"] * (2 if r.oc_time else 1))
        r.add_score(pts, self)
        if label and x is not None and pts >= 100:
            self.fx.text(x, y + 1.5, z, str(pts), (255, 230, 150), 34)
        return pts

    def say(self, text, t=90):
        self.toast, self.toast_t = text, t

    # ================================================================ tick
    def tick(self, inp):
        self.t += 1
        self.state_t += 1
        r, p = self.run, self.player
        self.speed = 1.6 if r.oc_time else 1.0
        if self.state == "clear":
            self.speed = 1.0 + min(5.0, self.state_t * 0.05)
            if self.state_t == 35:
                self.audio.play("warp", gap=1)
        self.scroll += V * self.speed
        amp = self.spec["bend"]
        self.bend = (amp * 0.0005 * math.sin(self.scroll * 0.0035), amp * 0.00025 * math.sin(self.scroll * 0.0027 + 1))
        if self.toast_t:
            self.toast_t -= 1
        if self.bsod:
            self.bsod -= 1
        if self.state == "play":
            self.run_script()
        elif self.state == "warning":
            if self.state_t == 1:
                self.audio.song(None)
                self.audio.play("warn", gap=1)
                self.fx.events.append(("warn", 0.5, 1.0))
            if self.state_t > 170:
                self.boss = BOSSES[self.stage](self)
                self.state, self.state_t = "boss", 0
                self.audio.song("final" if self.stage == 4 else "boss")
        elif self.state == "boss":
            self.boss_time += 1
        self.tick_player(inp)
        self.targets = []
        for e in self.enemies:
            if e.locked:
                e.locked -= 1
            if not e.dead and e.z > NEAR:
                self.targets.append((e.x, e.y, e.z, e.r, e))
        if self.boss:
            for part in self.boss.parts:
                if part.locked:
                    part.locked -= 1
        if self.boss and not self.boss.dead:
            self.targets.extend(self.boss.spheres())
        self.tick_shots()
        for e in self.enemies:
            e.tick()
            if not e.dead and p.alive:
                rel = e.z - p.z
                if (e.prel > 0 >= rel or e.prel < 0 <= rel) and math.hypot(e.x - p.x, e.y - p.y) < e.r + 0.5:
                    e.touch()
                    if e.HP < 20:
                        e.hit(999, "ram")
                e.prel = rel
        self.enemies = [e for e in self.enemies if not e.dead and not e.gone]
        if self.midboss is not None and (self.midboss.dead or self.midboss.gone):
            if self.midboss.gone and not self.midboss.dead:
                self.say("ELITE ESCAPED", 60)
            self.midboss = None
        if self.boss:
            self.boss.tick()
        for g in self.gates:
            g.tick()
        self.gates = [g for g in self.gates if not g.gone]
        for h in self.hazards:
            h.tick()
        self.hazards = [h for h in self.hazards if not h.gone]
        self.tick_bullets()
        self.tick_waves()
        self.tick_pickups()
        self.fx.update(V * self.speed)
        self.tick_run()

    def run_script(self):
        if self.midboss is None:
            self.st += 1
        while self.si < len(self.script) and self.script[self.si][0] <= self.st:
            _, fn = self.script[self.si]
            self.si += 1
            if fn == "BOSS":
                self.state, self.state_t = "warning", 0
                return
            if fn == "MID":
                continue
            fn(self)

    def start_midboss(self, label, col):
        e = self.spawn(Elite, 0.0, 1.0, 175.0, label=label, col=col)
        self.midboss = e
        self.say(label + " INBOUND", 90)
        self.audio.play("warn", gap=1)

    # ================================================================ player
    def tick_player(self, inp):
        p, r = self.player, self.run
        if p.hurt_t:
            p.hurt_t -= 1
        if not p.alive:
            if self.state == "over":
                return
            p.respawn -= 1
            if p.respawn <= 0:
                if r.lives < 0:
                    self.prev_state = self.state
                    self.state, self.state_t = "over", 0
                    return
                p.alive = True
                p.inv = 150
                r.shield = r.shield_max
                p.x, p.y, p.z = 0.0, -2.5, ZSTART
                p.vx = p.vy = 0.0
            return
        if p.inv:
            p.inv -= 1
        speed = 0.21 * (1 + 0.12 * r.chips.get("SERVO", 0))
        tx, ty = inp.mx * speed, inp.my * speed
        if p.rolling:
            tx *= 1.35
            ty *= 1.35
        p.vx += (tx - p.vx) * 0.3
        p.vy += (ty - p.vy) * 0.3
        p.x += p.vx
        p.y += p.vy
        d = math.hypot(p.x, p.y)
        if d > RC:
            p.x *= RC / d
            p.y *= RC / d
        zmax = ZMAX + 2.0 * r.chips.get("DEPTH", 0)
        if self.settings.get("depth") == "SPRING":
            tz = ZSTART + (inp.mz * (zmax - ZSTART) if inp.mz > 0 else inp.mz * (ZSTART - ZMIN))
            p.z += (tz - p.z) * 0.12
        else:
            p.z += inp.mz * 0.17 * (1 + 0.25 * r.chips.get("DEPTH", 0))
        p.z = clamp(p.z, ZMIN, zmax)
        p.bank += (clamp(-p.vx * 3.6, -0.95, 0.95) - p.bank) * 0.2
        p.pitch += (clamp(p.vy * 2.2, -0.5, 0.5) - p.pitch) * 0.2
        # barrel roll
        charges_max = r.roll_max()
        if p.roll_t:
            p.roll_t -= 1
            k = 1 - p.roll_t / ROLL_TICKS
            p.roll_angle = p.roll_dir * TAU * (k * k * (3 - 2 * k))
            if p.roll_t == 0:
                p.roll_angle = 0.0
        if r.roll_charges < charges_max:
            p.roll_cd -= 1
            if p.roll_cd <= 0:
                r.roll_charges += 1
                p.roll_cd = r.roll_cooldown()
                if r.roll_charges == charges_max:
                    self.audio.play("lock", gap=1)
        if inp.roll and not p.roll_t:
            if r.roll_charges > 0 or r.oc_time:
                if not r.oc_time:
                    r.roll_charges -= 1
                    if p.roll_cd <= 0:
                        p.roll_cd = r.roll_cooldown()
                p.roll_t = ROLL_TICKS
                p.roll_dir = -1 if p.vx > 0.02 else 1 if p.vx < -0.02 else rng.choice((-1, 1))
                self.audio.play("roll", gap=1)
                self.fx.events.append(("roll", 0.5, float(p.roll_dir)))
            else:
                self.audio.play("clank", gap=8)
        if inp.cycle and len(r.weapons) > 1:
            order = [wpn for wpn in WEAPONS if wpn in r.weapons]
            r.weapon = order[(order.index(r.weapon) + 1) % len(order)]
            p.locks.clear()
            p.holding = 0
            self.audio.play("menu", gap=1)
            self.say(r.weapon + "  LV%d" % r.weapons[r.weapon], 50)
        if inp.bomb:
            self.bomb()
        if inp.oc and r.oc >= 1 and not r.oc_time:
            self.overclock()
        fire = inp.fire_held or self.settings.get("autofire", False)
        self.fire(fire, inp.fire_held)
        p.trail.append((p.x, p.y, p.z, p.bank + p.roll_angle))
        del p.trail[:-6]

    def overclock(self):
        r = self.run
        r.oc = 0.0
        r.oc_time = int((8 + 3 * r.chips.get("HEATSINK", 0)) * 60)
        self.audio.play("warp", gap=1)
        self.say("OVERCLOCK!", 60)
        self.fx.events.append(("oc", 0.5, 1.0))
        self.fx.flash_screen((120, 60, 0), 12)

    def bomb(self):
        r, p = self.run, self.player
        if r.bombs <= 0 or not p.alive:
            if r.bombs <= 0:
                self.audio.play("clank", gap=8)
            return
        r.bombs -= 1
        p.inv = max(p.inv, 110)
        self.bsod = 26
        self.clear_bullets(bits=True)
        self.hazards.clear()
        self.waves.append(Shockwave(p.z))
        self.fx.flash_screen((30, 80, 255), 16)
        self.fx.shake = 6
        self.audio.play("bomb", gap=1)
        self.fx.events.append(("bomb", 0.5, 1.0))

    def clear_bullets(self, bits=True):
        if bits:
            for b in self.bullets[:60]:
                self.bits.append([b.x, b.y, b.z, 0.0, 0.0, 0.0, 0, 5])
        self.bullets.clear()

    def hurt(self, dmg, cause, x=0.0, y=0.0):
        p, r = self.player, self.run
        if not p.alive or p.inv or p.rolling or self.state in ("clear", "over"):
            return
        if r.shield - dmg <= 0 and r.chips.get("WATCHDOG") and r.bombs > 0:
            self.say("WATCHDOG!", 50)
            self.bomb()
            return
        r.shield -= dmg
        self.hits[cause] = self.hits.get(cause, 0) + 1
        p.inv = 55
        p.hurt_t = 20
        self.no_miss = False
        r.chain = 0
        self.fx.shake = 5
        self.fx.flash_screen((120, 10, 20), 8)
        self.fx.sparks_at(p.x, p.y, p.z, 16, 0.4, "red")
        self.fx.events.append(("hit", self.led_x(p.x, p.z), 1.0))
        if r.shield <= 0:
            self.die()
        else:
            self.audio.play("hurt", gap=4)

    def die(self):
        p, r = self.player, self.run
        p.alive = False
        p.respawn = 110
        p.roll_t = 0
        p.locks.clear()
        r.lives -= 1
        r.deaths += 1
        r.shield = 0
        lv = r.weapons.get(r.weapon, 1)
        if lv > 1:
            r.weapons[r.weapon] = lv - 1
        self.fx.explode(M.SHIP, p.x, p.y, p.z, M.rot(0, p.pitch, p.bank), SHIP_SC, (90, 230, 255), "cyan", 2.5,
                        led_x=self.led_x(p.x, p.z))
        self.fx.events.append(("death", 0.5, 1.0))
        self.audio.play("death", gap=1)
        self.clear_bullets(bits=False)
        self.hazards.clear()

    # ================================================================ weapons
    def fire(self, fire, held):
        p, r = self.player, self.run
        if p.fire_cd:
            p.fire_cd -= 1
        wpn = r.weapon
        lv = r.weapons.get(wpn, 1)
        rate = (0.87 ** r.chips.get("CLK", 0)) * (0.65 if r.oc_time else 1.0)
        dmg = (1.15 ** r.chips.get("DMG", 0)) * (1.5 if r.oc_time else 1.0)
        if wpn == "SWARM":
            self.fire_swarm(held, lv, rate, dmg)
            return
        if not fire or p.fire_cd:
            return
        x, y, z = p.x, p.y, p.z + 1.2
        if wpn == "PULSE":
            p.fire_cd = max(3, int((8, 6, 6, 5)[lv - 1] * rate))
            offs = [(-0.75, 0.0, 0.0, 1.0), (0.75, 0.0, 0.0, 1.0)]
            if lv >= 3:
                offs.append((0.0, 0.3, 0.0, 1.0))
            if lv >= 4:
                offs += [(-1.3, -0.15, -0.012, 0.5), (1.3, -0.15, 0.012, 0.5)]
            for ox, oy, vx, k in offs:
                self.shots.append(Shot(x + ox, y + oy, z, vx, 0.0, 3.4, k * dmg, "pulse", 60, (130, 240, 255),
                                       pierce=r.chips.get("PIERCE", 0)))
            self.audio.play("laser", gap=4)
        elif wpn == "SCATTER":
            p.fire_cd = max(5, int((13, 12, 11, 10)[lv - 1] * rate))
            n = (7, 9, 11, 13)[lv - 1]
            for _ in range(n):
                a = rng.uniform(0, TAU)
                s = rng.uniform(0.0, 0.1)
                self.shots.append(Shot(x, y, z, math.cos(a) * s, math.sin(a) * s, rng.uniform(2.3, 2.8), 0.9 * dmg,
                                       "pellet", 19 + 3 * lv, (255, 220, 90), pierce=r.chips.get("PIERCE", 0)))
            self.audio.play("pellet", gap=4)
        elif wpn == "RAIL":
            p.fire_cd = max(8, int((30, 26, 22, 19)[lv - 1] * rate))
            self.rail((9, 11, 13, 15)[lv - 1] * dmg)
        elif wpn == "ARC":
            p.fire_cd = max(4, int((11, 10, 9, 8)[lv - 1] * rate))
            self.arc((3.0 + 0.6 * lv) * dmg, lv)

    def rail(self, dmg):
        p = self.player
        x, y = p.x, p.y
        hit_any = False
        for tx, ty, tz, tr, obj in sorted(self.targets, key=lambda t: t[2]):
            if tz > p.z and math.hypot(tx - x, ty - y) < tr + 0.65:
                obj.hit(dmg, "rail")
                self.fx.sparks_at(tx, ty, tz, 6, 0.3, "violet")
                hit_any = True
        self.fx.beam([(x, y, p.z + 1.5), (x, y, 165.0)], (220, 170, 255), 4.0, 12)
        self.fx.beam([(x, y, p.z + 1.5), (x, y, 165.0)], (255, 255, 255), 1.6, 8)
        self.audio.play("rail", gap=2)
        self.fx.shake = max(self.fx.shake, 1.5)
        return hit_any

    def arc(self, dmg, lv):
        p = self.player
        best, bd = None, 1e9
        for t in self.targets:
            tx, ty, tz, tr, obj = t
            if p.z + 2 < tz < p.z + 48:
                dxy = math.hypot(tx - p.x, ty - p.y)
                if dxy < 6.5:
                    score = dxy * 4 + (tz - p.z)
                    if score < bd:
                        best, bd = t, score
        if best is None:
            pts = [(p.x, p.y, p.z + 1.5)]
            for k in range(1, 6):
                pts.append((p.x + rng.uniform(-0.6, 0.6), p.y + rng.uniform(-0.6, 0.6), p.z + 1.5 + k * 4))
            self.fx.beam(pts, (150, 255, 200), 1.2, 5)
            self.audio.play("arc", gap=6)
            return
        chain = [best]
        hit = {id(best[4])}
        while len(chain) <= lv:
            lx, ly, lz = chain[-1][:3]
            nxt, nd = None, 11.0
            for t in self.targets:
                if id(t[4]) in hit:
                    continue
                d = math.sqrt((t[0] - lx) ** 2 + (t[1] - ly) ** 2 + (t[2] - lz) ** 2)
                if d < nd:
                    nxt, nd = t, d
            if nxt is None:
                break
            chain.append(nxt)
            hit.add(id(nxt[4]))
        prev = (p.x, p.y, p.z + 1.5)
        k = 1.0
        for tx, ty, tz, tr, obj in chain:
            pts = [prev]
            for j in range(1, 5):
                f = j / 5
                pts.append((prev[0] + (tx - prev[0]) * f + rng.uniform(-0.5, 0.5),
                            prev[1] + (ty - prev[1]) * f + rng.uniform(-0.5, 0.5), prev[2] + (tz - prev[2]) * f))
            pts.append((tx, ty, tz))
            self.fx.beam(pts, (170, 255, 210), 1.8, 6)
            self.fx.beam(pts, (255, 255, 255), 0.8, 4)
            obj.hit(dmg * k, "arc")
            self.fx.sparks_at(tx, ty, tz, 3, 0.25, "green")
            k *= 0.85
            prev = (tx, ty, tz)
        self.audio.play("arc", gap=5)

    def fire_swarm(self, held, lv, rate, dmg):
        p = self.player
        maxl = (3, 4, 5, 6)[lv - 1] + self.run.chips.get("TRACKER", 0)
        if held:
            p.holding += 1
            if p.lock_cd:
                p.lock_cd -= 1
            p.locks = [t for t in p.locks if not getattr(t, "dead", False)]
            if not p.lock_cd and len(p.locks) < maxl:
                best, bd = None, 1e9
                taken = {id(t) for t in p.locks}
                for tx, ty, tz, tr, obj in self.targets:
                    if not (p.z + 4 < tz < 150):
                        continue
                    dxy = math.hypot(tx - p.x, ty - p.y)
                    # fresh targets first; big ones (bosses, elites) can take several locks
                    sc = dxy + tz * 0.05 + (30 if id(obj) in taken else 0)
                    if id(obj) in taken and (getattr(obj, "max_hp", None) or 999) < 12:
                        continue
                    if dxy < 4.0 + (tz - p.z) * 0.03 and sc < bd:
                        best, bd = obj, sc
                if best is not None:
                    p.locks.append(best)
                    best.locked = 30
                    p.lock_cd = max(3, int((12, 10, 9, 8)[lv - 1] * rate))
                    self.audio.play("lockon", gap=2)
            for t in p.locks:
                t.locked = 30
            if p.dumb_cd:
                p.dumb_cd -= 1
            if not p.locks and p.holding > 20 and not p.dumb_cd:
                p.dumb_cd = max(8, int(20 * rate))
                for ox in (-0.8, 0.8):
                    self.missile(p.x + ox, p.y, p.z + 1, None, 4.0 * dmg)
            return
        if p.holding:
            if p.locks:
                for i, t in enumerate(p.locks):
                    a = i * TAU / max(1, len(p.locks))
                    self.missile(p.x + math.cos(a) * 0.9, p.y + math.sin(a) * 0.6, p.z + 1, t, 7.0 * dmg, delay=i * 3)
                self.audio.play("missile", gap=1)
            p.locks.clear()
            p.holding = 0

    def missile(self, x, y, z, target, dmg, delay=0):
        s = Shot(x, y, z - delay * 0.3, rng.uniform(-0.15, 0.15), rng.uniform(0.05, 0.2), 1.0, dmg, "missile", 150,
                 (255, 150, 60), target=target)
        self.shots.append(s)

    def tick_shots(self):
        keep = []
        targets = self.targets
        fx = self.fx
        for s in self.shots:
            s.pz = s.z
            if s.kind == "missile":
                t = s.target
                if t is None or getattr(t, "dead", False) or (getattr(t, "z", 0) < NEAR):
                    s.target = t = None
                    if targets and s.life % 10 == 0:
                        best = min(targets, key=lambda q: (q[0] - s.x) ** 2 + (q[1] - s.y) ** 2 + (q[2] - s.z) ** 2)
                        s.target = t = best[4]
                sp = min(2.9, math.sqrt(s.vx * s.vx + s.vy * s.vy + s.vz * s.vz) + 0.08)
                if t is not None:
                    dx, dy, dz = t.x - s.x, t.y - s.y, t.z - s.z
                    d = math.sqrt(dx * dx + dy * dy + dz * dz) or 1.0
                    k = 0.16
                    s.vx += (dx / d * sp - s.vx) * k
                    s.vy += (dy / d * sp - s.vy) * k
                    s.vz += (dz / d * sp - s.vz) * k
                else:
                    s.vz += (sp - s.vz) * 0.1
                if s.life % 2 == 0:
                    fx.sparks_at(s.x, s.y, s.z, 1, 0.05, "orange", (6, 10))
            s.x += s.vx
            s.y += s.vy
            s.z += s.vz
            s.life -= 1
            alive = s.life > 0 and s.z < 175 and s.z > NEAR
            if alive:
                lo, hi = (s.pz, s.z) if s.pz < s.z else (s.z, s.pz)
                for tx, ty, tz, tr, obj in targets:
                    rr = tr + 0.3
                    if abs(tx - s.x) > rr or abs(ty - s.y) > rr or tz < lo - tr or tz > hi + tr:
                        continue
                    if (tx - s.x) ** 2 + (ty - s.y) ** 2 > rr * rr:
                        continue
                    if s.hits and id(obj) in s.hits:
                        continue
                    if getattr(obj, "dead", False):
                        continue
                    obj.hit(s.dmg, s.kind)
                    fx.sparks_at(s.x, s.y, tz - tr, 2, 0.2, "white" if s.kind == "pulse" else "orange", (6, 12))
                    if s.kind == "missile":
                        fx.ring(s.x, s.y, tz, 0.3, 0.25, 10, "orange")
                        self.audio.play("boom_s", gap=3)
                    else:
                        self.audio.play("hit", gap=3)
                    if s.pierce > 0:
                        s.pierce -= 1
                        s.hits = (s.hits or set()) | {id(obj)}
                        continue
                    alive = False
                    break
            if alive:
                keep.append(s)
        self.shots = keep

    # ================================================================ enemy bullets
    def tick_bullets(self):
        p, r = self.player, self.run
        keep = []
        graze_r = GRAZE_R * (1.35 if r.chips.get("GRAZER") else 1.0)
        mirror = r.chips.get("MIRROR", 0)
        for b in self.bullets:
            b.x += b.vx
            b.y += b.vy
            b.z += b.vz
            rel = b.z - p.z
            if p.alive and (b.prel > 0 >= rel or b.prel < 0 <= rel):
                t = b.prel / (b.prel - rel) if b.prel != rel else 1.0
                bx = b.x - b.vx * (1 - t)
                by = b.y - b.vy * (1 - t)
                d = math.hypot(bx - p.x, by - p.y)
                if d < HIT_R + (0.45 if b.big else 0.3):
                    if p.rolling:
                        self.perfect_dodge(bx, by)
                        if mirror:
                            self.reflect(b)
                        continue
                    if not p.inv:
                        self.hurt(2, "bullet", bx, by)
                        continue
                elif d < graze_r and not b.grazed:
                    b.grazed = True
                    self.graze(bx, by, p.z)
                    if p.rolling and not b.dodged:
                        b.dodged = True
                        self.perfect_dodge(bx, by, small=True)
            b.prel = rel
            if -3 < b.z < 200 and b.x * b.x + b.y * b.y < (RT + 3) ** 2:
                keep.append(b)
        self.bullets = keep

    def graze(self, x, y, z):
        r = self.run
        r.grazes += 1
        if not r.oc_time:
            r.oc = min(1.0, r.oc + 0.014 * (2 if r.chips.get("GRAZER") else 1))
        self.add_score(25, label=False)
        self.fx.sparks_at(x, y, z, 3, 0.15, "white", (8, 14))
        self.audio.play("graze", gap=3)

    def perfect_dodge(self, x, y, small=False):
        r, p = self.run, self.player
        if not r.oc_time:
            r.oc = min(1.0, r.oc + (0.02 if small else 0.06))
        self.add_score(150 if small else 400, label=False)
        if not small:
            self.fx.text(p.x, p.y + 2.2, p.z, "DODGE", (150, 255, 255), 30)
            self.audio.play("dodge", gap=6)
            r.dodges += 1
            self.dodges += 1

    def reflect(self, b):
        p = self.player
        tgt = None
        if self.targets:
            tgt = min(self.targets, key=lambda q: (q[0] - p.x) ** 2 + (q[1] - p.y) ** 2 + 0.01 * q[2])[4]
        s = Shot(b.x, b.y, p.z + 1, 0.0, 0.0, 1.8, 6.0, "missile", 120, (150, 255, 255), target=tgt)
        self.shots.append(s)
        self.audio.play("deflect", gap=2)

    # ================================================================ bomb waves
    def tick_waves(self):
        for wv in self.waves:
            z0 = wv.z
            wv.z += 4.5
            for e in self.enemies:
                if id(e) not in wv.hit and z0 <= e.z < wv.z + e.r:
                    wv.hit.add(id(e))
                    e.hit(45, "bomb")
            if self.boss and self.boss.state == "fight":
                for x, y, z, rr, part in list(self.boss.spheres()):
                    if id(part) not in wv.hit and z0 <= z < wv.z + rr:
                        wv.hit.add(id(part))
                        part.hit(55 / max(0.3, part.mult or 1.0), "bomb")
        self.waves = [wv for wv in self.waves if not wv.gone]

    # ================================================================ kills, drops, pickups
    def kill(self, e, src=None):
        r, p = self.run, self.player
        self.kills += 1
        r.kills += 1
        r.chain += 1
        r.chain_t = 110
        pts = e.PTS
        close = e.z - p.z < 14 and src not in ("bomb", "ram")
        if close:
            pts *= 2
        got = self.add_score(pts, e.x, e.y, e.z, label=False)
        if close and e.PTS >= 100:
            self.fx.text(e.x, e.y + 1.6, e.z, "CLOSE %d" % got, (255, 200, 120), 34)
        elif got >= 300:
            self.fx.text(e.x, e.y + 1.6, e.z, str(got), (255, 230, 150), 30)
        e.explode()
        big = e.max_hp >= 40
        self.audio.play("boom_l" if big else "boom_m" if e.max_hp >= 8 else "boom_s", gap=2)
        nbits = int((2 + e.max_hp / 4) * (1 + 0.5 * r.chips.get("SCAV", 0)))
        for _ in range(min(12, nbits)):
            self.bits.append([e.x, e.y, e.z, rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15),
                              rng.uniform(-0.2, 0.1), 0, 10])
        if e.drop:
            for kind in e.drop.split("+"):
                self.drop(kind, e.x, e.y, e.z)
        elif rng.random() < 0.012 + 0.004 * self.stage:
            self.drop(rng.choice(("shield", "shield", "bomb")), e.x, e.y, e.z)

    def drop(self, kind, x, y, z):
        start = None
        if kind == "pod" and self.run.chips.get("LUCKY"):
            missing = [i for i, wpn in enumerate(WEAPONS) if wpn not in self.run.weapons]
            start = rng.choice(missing) if missing else WEAPONS.index(self.run.weapon)
        self.pickups.append(Pickup(kind, x, y, max(z, self.player.z + 25), start))

    def tick_pickups(self):
        p, r = self.player, self.run
        magnet = 4.5 + 2.5 * r.chips.get("MAGNET", 0)
        for k in self.pickups:
            k.t += 1
            k.z -= V * 0.55
            k.x += k.vx
            k.y += k.vy
            if k.kind == "pod" and k.t % 50 == 0:
                k.letter += 1
            d = math.hypot(k.x, k.y)
            if d > RC:
                k.vx, k.vy = -k.vx, -k.vy
            if p.alive and k.z - p.z < 20 and math.hypot(k.x - p.x, k.y - p.y) < magnet:
                k.x += (p.x - k.x) * 0.05
                k.y += (p.y - k.y) * 0.05
            rel = k.z - p.z
            if k.prel is not None and k.prel > 0 >= rel and p.alive and math.hypot(k.x - p.x, k.y - p.y) < 2.6:
                self.collect(k)
            k.prel = rel
        self.pickups = [k for k in self.pickups if not k.taken and k.z > NEAR]
        keep = []
        for b in self.bits:
            b[6] += 1
            if b[6] < 14:
                b[0] += b[3]
                b[1] += b[4]
                b[2] += b[5] - V * 0.3
            elif p.alive:
                dx, dy, dz = p.x - b[0], p.y - b[1], p.z - b[2]
                d = math.sqrt(dx * dx + dy * dy + dz * dz) or 1.0
                sp = min(3.0, 0.4 + b[6] * 0.04)
                if d < sp + 0.8:
                    self.add_score(b[7], label=False)
                    if not r.oc_time:
                        r.oc = min(1.0, r.oc + 0.002)
                    r.bits += 1
                    self.audio.play("bit", gap=3)
                    continue
                b[0] += dx / d * sp
                b[1] += dy / d * sp
                b[2] += dz / d * sp
            else:
                b[2] -= V
            if b[2] > NEAR:
                keep.append(b)
        self.bits = keep

    def collect(self, k):
        r, p = self.run, self.player
        k.taken = True
        self.audio.play("pick", gap=1)
        self.fx.sparks_at(k.x, k.y, p.z, 14, 0.3, "gold")
        self.fx.events.append(("pod", self.led_x(k.x, p.z), 1.0))
        if k.kind == "pod":
            wpn = k.weapon
            if wpn not in r.weapons:
                r.weapons[wpn] = 1
                r.weapon = wpn
                self.say("NEW WEAPON: " + wpn, 90)
            elif r.weapons[wpn] < LEVEL_MAX:
                r.weapons[wpn] += 1
                r.weapon = wpn
                self.say("%s  LV%d" % (wpn, r.weapons[wpn]), 70)
            else:
                r.weapon = wpn
                self.add_score(5000, p.x, p.y, p.z)
                self.say(wpn + " MAXED", 60)
        elif k.kind == "shield":
            r.shield = min(r.shield_max, r.shield + 3)
            self.say("SHIELD +3", 50)
        elif k.kind == "bomb":
            r.bombs = min(r.max_bombs, r.bombs + 1)
            self.say("BOMB +1", 50)
        elif k.kind == "oneup":
            r.lives += 1
            self.say("1UP", 60)
            self.audio.play("oneup", gap=1)

    # ================================================================ gates, bosses, run bookkeeping
    def add_gate(self, hx, hy, hr=3.0, drift=0.0):
        self.gates.append(Gate(self, hx, hy, 175.0, hr, drift))
        self.gates_total += 1

    def gate_passed(self, g):
        self.gates_ok += 1
        self.add_score(600, self.player.x, self.player.y + 2, self.player.z + 3)
        self.audio.play("gate", gap=1)
        self.fx.events.append(("gate", 0.5, 1.0))
        r = self.run
        if not r.oc_time:
            r.oc = min(1.0, r.oc + 0.05)

    def gate_hit(self, g):
        p = self.player
        self.audio.play("wall", gap=1)
        if p.rolling and self.run.chips.get("PHASE"):
            self.say("PHASED", 40)
            return
        self.hurt(3, "gate", p.x, p.y)
        if p.alive:
            dx, dy = g.hx - p.x, g.hy - p.y
            d = math.hypot(dx, dy) or 1.0
            p.vx, p.vy = dx / d * 0.5, dy / d * 0.5

    def boss_gone(self, fled):
        if fled:
            self.boss_fled = True
        else:
            secs = self.boss_time / 60
            self.boss_bonus = int(30000 * (1 + self.stage * 0.5) * max(0.4, 1.6 - secs / 120))
            self.add_score(self.boss_bonus, label=False)
        self.boss = None
        self.state, self.state_t = "clear", 0
        self.clear_bullets(bits=not fled)
        for e in self.enemies:
            if not e.dead:
                e.hit(999, "bomb")

    def tick_run(self):
        r, p = self.run, self.player
        if r.chain_t:
            r.chain_t -= 1
            if r.chain_t == 0:
                r.chain = 0
        if r.oc_time:
            r.oc_time -= 1
            if r.oc_time == 0:
                self.say("CLOCK NORMAL", 40)
        if r.chips.get("REGEN") and p.alive and self.t % max(240, 600 - 180 * r.chips["REGEN"]) == 0:
            if r.shield < r.shield_max:
                r.shield += 1

    # ================================================================ drawing
    def draw(self, surf):
        g = self.game
        cam = self.cam
        p, r = self.player, self.run
        sh = self.fx.shake if self.settings.get("shake", True) else 0.0
        cam.follow(p.x, p.y, p.z, roll=-p.vx * 0.3 - p.bank * 0.06, bend=self.bend,
                   zoom=0.9 if r.oc_time else 1.0,
                   shake=(rng.uniform(-sh, sh), rng.uniform(-sh, sh)) if sh else (0.0, 0.0))
        dim = 1.0
        if self.boss and isinstance(self.boss, BOSSES[4]) and self.boss.blackout:
            dim = 0.15
        tint = None
        if r.oc_time:
            tint = (255, 150, 50) if (self.t // 6) % 2 else (255, 210, 120)
        self.backdrop.draw(surf, cam, self.spec["accent"] if dim > 0.5 else (40, 0, 0),
                           sun=not self.tunnel_round, t=self.t)
        self.tunnel.draw(surf, cam, self.scroll, self.t, tint=tint, dim=dim)
        if r.oc_time:
            self.draw_speed_lines(surf, cam)
        for gt in self.gates:
            gt.draw(surf, cam)
        if self.boss:
            self.boss.draw(surf, cam)
        for e in sorted(self.enemies, key=lambda e: -e.z):
            if e.z > ZCLIP + 1:
                e.draw(surf, cam)
        for h in self.hazards:
            h.draw(surf, cam)
        self.draw_pickups(surf, cam)
        self.draw_shots(surf, cam)
        self.fx.draw(surf, cam)
        for wv in self.waves:
            k = 1 - wv.z / 175
            circle3(surf, cam, scale_rgb((120, 170, 255), 0.4 + 0.6 * k), 0.0, 0.0, max(wv.z, NEAR + 0.5), RT * 0.98,
                    24, max(1, int(cam.S * 3)))
        self.draw_bullets(surf, cam)
        if p.alive:
            self.draw_ship(surf, cam)
        g.glow.apply(surf, g.glow_strength())
        self.fx.draw_texts(surf, cam)
        self.draw_behind(surf, cam)
        if self.bsod:
            self.draw_bsod(surf)
        self.fx.draw_flash(surf)

    def draw_speed_lines(self, surf, cam):
        S = cam.S
        vx, vy = cam.p(0.0, 0.0, 168.0)
        for i, (a, k) in enumerate(self.oc_lines):
            ph = ((self.t * 0.07 * (0.6 + k)) + i * 0.37) % 1.0
            r0 = (30 + ph * 220) * S
            r1 = r0 + (10 + 40 * ph) * S
            col = scale_rgb((255, 180, 80), 0.3 + 0.7 * ph)
            pygame.draw.line(surf, col, (vx + math.cos(a) * r0, vy + math.sin(a) * r0),
                             (vx + math.cos(a) * r1, vy + math.sin(a) * r1), max(1, S))

    def draw_ship(self, surf, cam):
        p, r = self.player, self.run
        if p.inv and (self.t // 3) % 2 and not p.rolling:
            return
        S = cam.S
        if p.rolling:
            for i, (x, y, z, rl) in enumerate(p.trail[:-1]):
                k = (i + 1) / len(p.trail) * 0.35
                draw_mesh(surf, cam, M.SHIP, x, y, z, M.rot(0, SHIP_TILT - p.pitch * 0.5, rl), SHIP_SC, (90, 230, 255),
                          (255, 60, 220), width=max(1, S), bright=k)
        R = M.rot(0, SHIP_TILT - p.pitch * 0.5, p.bank + p.roll_angle)
        col = (255, 110, 110) if p.hurt_t and (self.t // 2) % 2 else (70, 215, 255)
        if r.oc_time:
            col = (255, 200, 110)
        draw_mesh(surf, cam, M.SHIP, p.x, p.y, p.z, R, SHIP_SC, col, (255, 60, 210), width=max(1, round(S * 1.25)),
                  bright=1.0)
        # engine flames, out of the back of the two engine pods
        (a, b, c), (d, e, f), (g, h, i) = R
        ln = rng.uniform(0.9, 1.6) * (1.8 if r.oc_time else 1.0)
        for sx in (-0.62, 0.62):
            u, v, w0 = sx * SHIP_SC, 0.02 * SHIP_SC, -1.17 * SHIP_SC
            x, y, z0 = p.x + a * u + b * v + c * w0, p.y + d * u + e * v + f * w0, p.z + g * u + h * v + i * w0
            tx, ty, tz = c * -ln, f * -ln, i * -ln
            line3(surf, cam, (255, 120, 230), (x, y, z0), (x + tx, y + ty, z0 + tz), max(1, int(S * 2.5)))
            line3(surf, cam, (255, 255, 255), (x, y, z0), (x + tx * 0.5, y + ty * 0.5, z0 + tz * 0.5), max(1, S))
        # reticle: where shots go
        hot = any(math.hypot(t[0] - p.x, t[1] - p.y) < t[3] + 0.3 and t[2] > p.z for t in self.targets)
        rc = (255, 90, 90) if hot else (120, 255, 150)
        for dz, sz in ((22, 3.0), (52, 2.0)):
            z = p.z + dz
            sx, sy = cam.p(p.x, p.y, z)
            hs = sz * S
            pygame.draw.rect(surf, scale_rgb(rc, 0.85), (int(sx - hs), int(sy - hs), int(2 * hs), int(2 * hs)), max(1, S))

    def draw_shots(self, surf, cam):
        S = cam.S
        for s in self.shots:
            if s.z < NEAR + 0.5:
                continue
            if s.kind == "pulse":
                line3(surf, cam, s.col, (s.x, s.y, s.z), (s.x - s.vx * 1.2, s.y, s.z - 3.0), max(1, int(S * 2)))
            elif s.kind == "pellet":
                x, y = cam.p(s.x, s.y, s.z)
                rr = max(1, int(cam.k(s.z) * 0.18))
                pygame.draw.circle(surf, s.col, (int(x), int(y)), rr)
            else:
                line3(surf, cam, s.col, (s.x, s.y, s.z), (s.x - s.vx, s.y - s.vy, s.z - s.vz), max(1, int(S * 2)))

    def draw_bullets(self, surf, cam):
        S = cam.S
        p = self.player
        circle = pygame.draw.circle
        for b in self.bullets:
            if b.z < ZCLIP + 1 or b.z > 172:
                continue
            x, y = cam.p(b.x, b.y, b.z)
            k = cam.k(b.z)
            rr = max(1.5 * S, k * (0.55 if b.big else 0.38))
            f = fog(b.z) ** 0.5
            circle(surf, scale_rgb(b.col, f), (int(x), int(y)), int(rr))
            if rr > 2.5 * S:
                circle(surf, scale_rgb((255, 255, 255), f), (int(x), int(y)), int(rr * 0.5))
            rel = b.z - p.z
            if 0 < rel < 16 and abs(b.x - p.x) < 3.5 and abs(b.y - p.y) < 3.5:
                ring = (0.6 + rel * 0.22) * k
                circle(surf, scale_rgb(b.col, 0.5), (int(x), int(y)), int(ring), max(1, S))

    def draw_pickups(self, surf, cam):
        S = cam.S
        for k in self.pickups:
            if k.z < NEAR + 0.5:
                continue
            if k.kind == "pod":
                col = WEAPON_COL[k.weapon]
                draw_mesh(surf, cam, M.POD, k.x, k.y, k.z, M.rot(k.t * 0.05, 0, 0), 1.5, col, (255, 255, 255),
                          bright=max(0.5, fog(k.z)))
                sx, sy = cam.p(k.x, k.y, k.z)
                sc = max(1, min(3, int(cam.k(k.z) * 0.22))) * S if S == 1 else max(S, int(cam.k(k.z) * 0.2))
                font.draw(surf, WEAPON_LETTER[k.weapon], int(sx), int(sy - 3 * sc), col, sc, align="center")
            else:
                col = {"shield": (90, 255, 140), "bomb": (90, 140, 255), "oneup": (255, 230, 90)}[k.kind]
                draw_mesh(surf, cam, M.OCTA, k.x, k.y, k.z, M.rot(k.t * 0.06, k.t * 0.04, 0), 1.2, col, col)
                sx, sy = cam.p(k.x, k.y, k.z)
                ch = {"shield": "+", "bomb": "B", "oneup": "1UP"}[k.kind]
                font.draw(surf, ch, int(sx), int(sy - 3 * S), col, S, align="center")
        for b in self.bits:
            if b[2] < NEAR + 0.5:
                continue
            x, y = cam.p(b[0], b[1], b[2])
            rr = max(S, int(cam.k(b[2]) * 0.14))
            pygame.draw.rect(surf, (255, 230, 120) if (self.t + int(b[0] * 7)) % 6 < 3 else (120, 255, 200),
                             (int(x) - rr, int(y) - rr, 2 * rr, 2 * rr))

    def draw_behind(self, surf, cam):
        """Red arrows along the bottom for anything coming up from behind."""
        p = self.player
        S = cam.S
        H_ = surf.get_height()
        things = [e for e in self.enemies if e.z < p.z - 0.5]
        if self.boss and hasattr(self.boss, "dive") and self.boss.dive and self.boss.core.z < p.z:
            things.append(self.boss.core)
        for e in things:
            sx = clamp(CX + (e.x - cam.x) * 9, 12, W - 12) * S
            k = 0.5 + 0.5 * math.sin(self.t * 0.4)
            col = scale_rgb((255, 60, 60), 0.6 + 0.4 * k)
            y0 = H_ - 30 * S
            pygame.draw.polygon(surf, col, [(sx, y0 - 8 * S), (sx - 7 * S, y0), (sx + 7 * S, y0)], max(1, S))
            font.draw(surf, "!", int(sx), int(y0 - 7 * S), col, S, align="center")

    def draw_bsod(self, surf):
        S = self.cam.S
        if self.bsod > 14:
            layer = pygame.Surface(surf.get_size())
            layer.fill((10, 40, 170))
            layer.set_alpha(150)
            surf.blit(layer, (0, 0))
            font.draw(surf, ":(", 30 * S, 80 * S, (255, 255, 255), 4 * S)
            font.draw(surf, "YOUR GPU RAN INTO A PROBLEM", 30 * S, 130 * S, (255, 255, 255), S)
            font.draw(surf, "STOP CODE: BOMB_DEPLOYED", 30 * S, 146 * S, (200, 220, 255), S)
