"""Rides. Climb in with Y / Triangle (or drop onto the hatch); Y again bails out.

BIG IRON     a tank. Its turret swings to wherever you point (fire hoses the vulcan), the grenade button
             fires the main cannon, it can hop, and it takes a beating before it goes up.
RACKMOUNT    a walking server rack. Gatling arm, a jet jump you can hold to hover, the grenade button
             punches on the ground and stomps from the air. Lands on troopers.
BLOWER       a hover bike on two blower fans. Flies anywhere on screen; guns forward, bombs down.

A vehicle soaks up the hits its pilot would have taken; when it's wrecked the pilot is thrown clear.
"""
import math

import pygame

from .actors import Ent, physics
from .const import HIT_TINT, INK, blink, scale_rgb
from .rig import HEADS, PALS, outline, pixmap
from .weapons import Shot, aim_vec, lob


class Vehicle(Ent):
    team = 0
    melee = False
    big = True
    name = "VEHICLE"
    max_hp = 30
    flies = False

    def __init__(self, x, y, w, h):
        super().__init__(x, y, w, h, self.max_hp)
        self.pilot = None
        self.facing = 1
        self.cd = 0
        self.cd2 = 0
        self.wreck_t = 0
        self.hatch_t = 0

    # ------------------------------------------------------------ getting in and out
    def can_enter(self, p):
        return self.alive and self.pilot is None and abs(p.x - self.x) < self.w / 2 + 10 and \
            abs(p.y - self.y) < self.h + 10

    def enter(self, world, p):
        self.pilot = p
        p.vehicle = self
        p.vx = p.vy = 0
        p.throw_t = p.stab_t = 0
        self.facing = p.facing
        self.hatch_t = 20
        world.event("enter", p=p.idx, v=self.name)

    def can_exit(self):
        return self.hatch_t == 0

    def exit(self, world, p, thrown=False):
        p.vehicle = None
        p.x = self.x
        p.y = self.y - self.h + 4
        p.vy = -4.6 if not thrown else -5.2
        p.vx = 0
        p.on_ground = False
        p.invuln = max(p.invuln, 50 if not thrown else 100)
        self.pilot = None
        self.hatch_t = 30
        world.event("exit", p=p.idx)

    # ------------------------------------------------------------ damage
    def hurt(self, world, dmg, kind="bullet", src=None, part=None):
        if not self.alive:
            return False
        k = 3 if kind in ("blast", "crush") else 2 if kind == "melee" else 1
        self.hp -= dmg * k
        self.flash = 3
        world.event("vhit", hp=self.hp, max=self.max_hp)
        if self.hp <= 0:
            self.hp = 0
            self.alive = False
            self.wreck(world)
        return True

    def wreck(self, world):
        if self.pilot is not None:
            self.exit(world, self.pilot, thrown=True)
        self.gone = True
        world.fx.boom(self.x, self.y - self.h / 2, "l", debris=10, col=(90, 100, 120))
        world.fx.boom(self.x - 10, self.y - 8, "m")
        world.event("vwreck", x=self.x)

    def tick(self, world):
        self.t += 1
        if self.flash:
            self.flash -= 1
        if self.cd:
            self.cd -= 1
        if self.cd2:
            self.cd2 -= 1
        if self.hatch_t:
            self.hatch_t -= 1
        p = self.pilot
        if p is not None and p.state == "play":
            self.drive(world, p.inp)
        else:
            if self.pilot is not None and self.pilot.state != "play":
                self.pilot.vehicle = None
                self.pilot = None
            self.idle(world)
        if self.hp < self.max_hp * 0.35 and self.t % 6 == 0:
            world.fx.smoke(self.x + world.rng.uniform(-6, 6), self.y - self.h + 4, 1, dark=True)
        if not self.flies and self.y > world.level.bottom + 30:
            self.hp = 0
            self.alive = False
            self.wreck(world)

    def idle(self, world):
        self.vx = 0
        physics(world, self)
        # someone landing on the hatch climbs in
        for p in world.players:
            if p.playing and p.vehicle is None and p.vy > 0 and not p.on_ground and p.invuln < 30:
                if abs(p.x - self.x) < self.w / 2 and self.y - self.h - 6 < p.y < self.y - self.h + 8:
                    self.enter(world, p)
                    return

    def drive(self, world, inp):
        pass

    def clamp(self, world):
        lo, hi = world.cam_x + self.w / 2, world.cam_x + world.vw - self.w / 2
        self.x = max(lo, min(hi, self.x))

    def head(self, world):
        """The pilot's head, for poking out of hatches and canopies."""
        p = self.pilot
        if p is None:
            return None
        key = ("head", p.pal)
        s = world.cache.get(key)
        if s is None:
            pal = PALS[p.pal]
            s = pygame.Surface((10, 9), pygame.SRCALPHA)
            pixmap(s, HEADS[pal["style"]], 0, 0, {"H": pal["hair"], "h": pal["hair_d"], "B": pal["band"],
                                                  "b": pal["band_d"], "S": pal["skin"], "s": pal["skin_d"], "E": INK,
                                                  "W": (255, 255, 255), "M": pal["skin"]})
            s = outline(s)
            world.cache[key] = s
        return s

    def white(self, world, key, s):
        w = world.cache.get(key)
        if w is None:
            w = s.copy()
            w.fill(HIT_TINT, special_flags=pygame.BLEND_RGB_ADD)
            world.cache[key] = w
        return w

    def draw_marker(self, surf, world, cx, cy):
        if self.pilot is None and self.alive and (self.t // 15) % 2:
            x, y = int(self.x - cx), int(self.y - self.h - cy) - 12
            b = world.art_bubble("IN")
            surf.blit(b, (x - b.get_width() // 2, y - 6))


# ================================================================ BIG IRON
class BigIron(Vehicle):
    name = "BIG IRON"
    max_hp = 34

    def __init__(self, x, y):
        super().__init__(x, y, 32, 24)
        self.turret = 0.0          # degrees: 0 forward (right), 90 up, 180 back
        self.wheel = 0.0
        self.shells = 12
        self.squat = 0

    def drive(self, world, inp):
        move = 0
        if inp is not None:
            move = (1 if inp.right else 0) - (1 if inp.left else 0)
        if move:
            self.facing = move
        self.vx = move * 1.15
        if inp is not None and inp.jump and self.on_ground:
            self.vy = -3.7
            self.on_ground = False
            world.event("hop", x=self.x)
        # the turret swings toward where you're pointing
        up = inp is not None and inp.up
        down = inp is not None and inp.down
        if up and move:
            want = 45 if move > 0 else 135
        elif up:
            want = 90
        elif down and not self.on_ground:
            want = -90 if self.facing > 0 else 270
        else:
            want = 0 if self.facing > 0 else 180
        d = (want - self.turret + 180) % 360 - 180
        self.turret = (self.turret + max(-7.5, min(7.5, d))) % 360
        self.squat = 1 if down and self.on_ground else 0
        if inp is not None and inp.fire_held and self.cd == 0:
            self.cd = 5
            mx, my = self.muzzle(12)
            a = math.radians(self.turret + world.rng.uniform(-3, 3))
            s = Shot(mx, my, math.cos(a) * 6.5, -math.sin(a) * 6.5, 1, "vulcan", 0, 50, owner=self.pilot)
            world.pshots.append(s)
            world.fx.muzzle(mx, my, 3)
            world.fx.casing(self.x, self.y - 20, self.facing)
            world.event("shot", p=self.pilot.idx, snd="vulcan", x=mx, y=my, weapon="vulcan")
        if inp is not None and inp.bomb and self.cd2 == 0 and self.shells > 0:
            self.cd2 = 32
            self.shells -= 1
            mx, my = self.muzzle(16)
            a = math.radians(self.turret)
            s = Shot(mx, my, math.cos(a) * 4.2, -math.sin(a) * 4.2 - 0.6, 16, "shell", 0, 200, r=3, owner=self.pilot)
            world.pshots.append(s)
            world.fx.muzzle(mx, my, 8)
            world.fx.smoke(mx, my, 3)
            world.fx.shake_by(1.5)
            self.vx -= math.cos(a) * 0.6
            world.event("cannon", p=self.pilot.idx, x=mx)
        physics(world, self)
        self.clamp(world)
        self.wheel += self.vx

    def muzzle(self, length):
        a = math.radians(self.turret)
        ox, oy = self.x, self.y - 21 + self.squat * 3
        return ox + math.cos(a) * length, oy - math.sin(a) * length

    def sprite(self, world):
        key = ("bigiron",)
        s = world.cache.get(key)
        if s is None:
            s = pygame.Surface((36, 18), pygame.SRCALPHA)
            hull = (70, 92, 124)
            pygame.draw.polygon(s, hull, [(1, 17), (35, 17), (33, 8), (28, 4), (6, 4), (2, 9)])
            s.fill(scale_rgb(hull, 1.3), (6, 5, 22, 2))
            s.fill(scale_rgb(hull, 0.7), (2, 14, 32, 3))
            s.fill((90, 230, 255), (4, 10, 28, 2))                  # a cyan stripe
            for x in range(8, 30, 6):                               # hazard plate on the nose
                pass
            pygame.draw.polygon(s, (255, 190, 60), [(29, 9), (34, 9), (34, 13), (31, 13)])
            s.fill(INK, (31, 9, 1, 4))
            for x in range(6, 30, 5):
                s.fill(scale_rgb(hull, 0.55), (x, 7, 1, 1))
            s = outline(s)
            world.cache[key] = s
        return s

    def draw(self, surf, world, cx, cy):
        x, y = int(self.x - cx), int(self.y - cy) + self.squat * 2
        flip = self.facing < 0
        s = self.sprite(world)
        # turret dome and the barrel
        tx, ty = x, y - 21 + self.squat
        a = math.radians(self.turret)
        ex, ey = tx + math.cos(a) * 15, ty - math.sin(a) * 15
        pygame.draw.line(surf, INK, (tx, ty), (ex, ey), 6)
        pygame.draw.line(surf, (110, 118, 134), (tx, ty), (ex, ey), 4)
        pygame.draw.line(surf, (170, 176, 190), (tx, ty - 1), (ex, ey - 1), 1)
        pygame.draw.circle(surf, INK, (int(ex), int(ey)), 3)
        h = self.head(world)
        if h is not None:
            surf.blit(pygame.transform.flip(h, flip, False), (tx - 5, ty - 13))
        pygame.draw.circle(surf, INK, (tx, ty), 8)
        pygame.draw.circle(surf, (86, 110, 146), (tx, ty), 7)
        pygame.draw.circle(surf, (120, 146, 186), (tx - 2, ty - 2), 3)
        surf.fill((90, 230, 255), (tx - 1, ty + 2, 3, 1))
        img = pygame.transform.flip(s, flip, False)
        if self.flash and blink(self.t):
            img = self.white(world, ("bigiron_w", flip), img)
        surf.blit(img, (x - 18, y - 22))
        # treads, with fan-bladed road wheels
        pygame.draw.rect(surf, INK, (x - 17, y - 9, 34, 10), border_radius=5)
        pygame.draw.rect(surf, (48, 50, 60), (x - 16, y - 8, 32, 8), border_radius=4)
        for i in range(4):
            wx = x - 11 + i * 7
            pygame.draw.circle(surf, (130, 136, 150), (wx, y - 4), 3)
            for k in range(3):
                b = self.wheel / 2 + k * 2.09
                surf.fill(INK, (wx + int(round(math.cos(b) * 2)), y - 4 + int(round(math.sin(b) * 2)), 1, 1))
        for i in range(9):
            tx2 = x - 16 + ((i * 4 + int(self.wheel * 2) * (-1 if flip else 1)) % 32)
            surf.fill((30, 30, 38), (tx2, y - 1, 2, 1))
        self.draw_marker(surf, world, cx, cy)


# ================================================================ RACKMOUNT
class Rackmount(Vehicle):
    name = "RACKMOUNT"
    max_hp = 42

    def __init__(self, x, y):
        super().__init__(x, y, 26, 40)
        self.walk = 0.0
        self.jet = 50
        self.stomping = False
        self.punch_t = 0
        self.spin = 0.0
        self.aim = 0

    def drive(self, world, inp):
        move = 0
        if inp is not None:
            move = (1 if inp.right else 0) - (1 if inp.left else 0)
        if move:
            self.facing = move
        self.vx = move * 0.85 if self.punch_t < 6 else 0
        if self.on_ground:
            self.jet = min(50, self.jet + 2)
        if inp is not None and inp.jump and self.on_ground:
            self.vy = -4.9
            self.on_ground = False
            world.event("mjump", x=self.x)
        if inp is not None and inp.jump_held and not self.on_ground and self.vy > 0.4 and self.jet > 0 and \
                not self.stomping:
            self.vy = 0.4
            self.jet -= 1
            if self.t % 3 == 0:
                world.fx.part(self.x - self.facing * 4, self.y - 2, 0, 1.4, 10, "spark", (120, 220, 255), 2, 0)
        if inp is not None and inp.bomb:
            if not self.on_ground and not self.stomping:
                self.stomping = True
                self.vy = 5
                world.event("mstomp", x=self.x)
            elif self.on_ground and self.punch_t == 0:
                self.punch_t = 18
                world.event("mpunch", x=self.x)
        if self.punch_t:
            self.punch_t -= 1
            if self.punch_t == 10:
                world.vehicle_melee(self, self.x + self.facing * 20, self.y - 24, 22, 20, 15)
        aim = 0
        if inp is not None and inp.up:
            aim = 45 if (inp.left or inp.right) else 90      # straight up unless walking
        self.aim = aim
        if inp is not None and inp.fire_held and self.cd == 0:
            self.cd = 5
            mx, my = self.muzzle()
            dx, dy = aim_vec(aim + world.rng.uniform(-3, 3), self.facing)
            world.pshots.append(Shot(mx, my, dx * 6.2, dy * 6.2, 1, "vulcan", 0, 50, owner=self.pilot))
            world.fx.muzzle(mx, my, 3)
            world.fx.casing(self.x, self.y - 26, self.facing)
            world.event("shot", p=self.pilot.idx, snd="gatling", x=mx, y=my, weapon="vulcan")
            self.spin += 1
        was_air = not self.on_ground
        physics(world, self)
        if was_air and self.on_ground:
            world.fx.shake_by(1.8 if self.stomping else 0.8)
            world.vehicle_melee(self, self.x, self.y - 4, 34 if self.stomping else 18, 12, 14 if self.stomping else 4,
                                kind="crush")
            if self.stomping:
                world.fx.boom(self.x - 14, self.y - 2, "s")
                world.fx.boom(self.x + 14, self.y - 2, "s")
                world.event("mland", x=self.x)
            self.stomping = False
        self.clamp(world)
        if self.on_ground:
            self.walk += abs(self.vx)

    def muzzle(self):
        a = math.radians(self.aim)
        ox, oy = self.x + self.facing * 10, self.y - 24
        return ox + math.cos(a) * 12 * self.facing, oy - math.sin(a) * 12

    def draw(self, surf, world, cx, cy):
        x, y = int(self.x - cx), int(self.y - cy)
        f = self.facing
        hit = self.flash and blink(self.t)
        body_y = y - 22 + int(abs(math.sin(self.walk / 6)) * 2)
        # legs: thigh, reversed shin, a big foot
        for side, ph in ((-1, 0.0), (1, math.pi)):
            s = math.sin(self.walk / 6 + ph) if self.on_ground else (0.6 if side > 0 else -0.3)
            hip = (x + side * 3, body_y + 2)
            knee = (hip[0] + f * (5 + s * 4), hip[1] + 8)
            foot = (hip[0] + f * (s * 6), y - 2 - max(0, -math.cos(self.walk / 6 + ph)) * 3 * (self.on_ground))
            col = (110, 116, 132) if side > 0 else (80, 84, 98)
            for a, b in ((hip, knee), (knee, foot)):
                pygame.draw.line(surf, INK, a, b, 6)
                pygame.draw.line(surf, col, a, b, 4)
            pygame.draw.rect(surf, INK, (foot[0] - 6, foot[1] - 1, 12, 4))
            surf.fill(col, (foot[0] - 5, foot[1], 10, 2))
        # the rack itself
        rack = pygame.Rect(x - 11, body_y - 18, 22, 20)
        pygame.draw.rect(surf, INK, rack.inflate(2, 2))
        surf.fill((255, 255, 255) if hit else (34, 36, 44), rack)
        for i in range(4):
            yy = rack.y + 2 + i * 4
            surf.fill((64, 68, 82), (rack.x + 2, yy, 18, 3))
            on = (self.t // (4 + i * 3) + i) % 3
            surf.fill((80, 255, 120) if on else (40, 90, 50), (rack.x + 3, yy + 1, 1, 1))
            surf.fill((255, 190, 60) if on == 1 else (90, 60, 30), (rack.x + 5, yy + 1, 1, 1))
        surf.fill((210, 214, 226), (rack.x - 1, rack.y, 2, rack.h))
        surf.fill((210, 214, 226), (rack.right - 1, rack.y, 2, rack.h))
        # canopy with the pilot
        canopy = pygame.Rect(x - 7, rack.y - 9, 14, 9)
        h = self.head(world)
        if h is not None:
            surf.blit(pygame.transform.flip(h, f < 0, False), (x - 5, rack.y - 10))
        pygame.draw.rect(surf, INK, canopy.inflate(2, 2), border_radius=4)
        glass = pygame.Surface(canopy.size, pygame.SRCALPHA)
        glass.fill((140, 220, 255, 90))
        surf.blit(glass, canopy.topleft)
        surf.fill((230, 250, 255), (canopy.x + 2, canopy.y + 1, 3, 1))
        # gatling arm
        mx, my = x + f * 10, y - 24
        a = math.radians(self.aim)
        ex, ey = mx + math.cos(a) * 12 * f, my - math.sin(a) * 12
        pygame.draw.line(surf, INK, (mx, my), (ex, ey), 7)
        pygame.draw.line(surf, (120, 126, 140), (mx, my), (ex, ey), 5)
        for k in range(3):
            off = math.sin(self.spin * 1.3 + k * 2.1) * 2
            pygame.draw.line(surf, (190, 196, 210), (mx + off * math.sin(a) * f, my + off * math.cos(a)),
                             (ex + off * math.sin(a) * f, ey + off * math.cos(a)), 1)
        if self.punch_t > 4:
            px = x + f * (14 + (18 - self.punch_t))
            pygame.draw.rect(surf, INK, (px - 5, y - 29, 10, 9))
            surf.fill((200, 206, 220), (px - 4, y - 28, 8, 7))
        self.draw_marker(surf, world, cx, cy)


# ================================================================ BLOWER
class Blower(Vehicle):
    name = "BLOWER"
    max_hp = 26
    flies = True

    def __init__(self, x, y):
        super().__init__(x, y, 30, 18)
        self.fan = 0.0
        self.parked_y = y

    def idle(self, world):
        self.vx = 0
        self.vy = 0
        self.y = self.parked_y + math.sin(self.t / 20) * 2
        for p in world.players:
            if p.playing and p.vehicle is None and p.vy > 0 and not p.on_ground and p.invuln < 30:
                if abs(p.x - self.x) < self.w / 2 and self.y - self.h - 6 < p.y < self.y - self.h + 10:
                    self.enter(world, p)
                    return
        self.fan += 0.5

    def drive(self, world, inp):
        mx = my = 0
        if inp is not None:
            mx = (1 if inp.right else 0) - (1 if inp.left else 0)
            my = (1 if inp.down else 0) - (1 if inp.up else 0)
        if mx:
            self.facing = mx
        self.vx += (mx * 1.7 - self.vx) * 0.25
        self.vy += (my * 1.5 - self.vy) * 0.25
        self.x += self.vx + world.scroll
        self.y += self.vy
        lo_y = world.cam_y + 30
        hi_y = world.cam_y + world.vh - 20
        g = world.level.ground_y(self.x)
        if g is not None:
            hi_y = min(hi_y, g - 2)
        if world.level.water is not None:
            hi_y = min(hi_y, world.level.water - 8)
        self.y = max(lo_y, min(hi_y, self.y))
        self.clamp(world)
        b = world.level.wall(pygame.Rect(int(self.x - 14), int(self.y - 12), 28, 12))
        if b is not None:                       # skim over anything solid rather than through it
            self.y = min(self.y, b.rect.top - 1)
            self.vy = min(0.0, self.vy)
        self.parked_y = self.y
        self.fan += 1 + abs(self.vx)
        if inp is not None and inp.fire_held and self.cd == 0:
            self.cd = 5
            for oy in (-9, -5):
                world.pshots.append(Shot(self.x + self.facing * 15, self.y + oy, self.facing * 7, 0, 1, "vulcan", 0,
                                         40, owner=self.pilot))
            world.fx.muzzle(self.x + self.facing * 16, self.y - 7, 3)
            world.event("shot", p=self.pilot.idx, snd="vulcan", x=self.x, y=self.y, weapon="vulcan")
        if inp is not None and inp.bomb and self.cd2 == 0:
            self.cd2 = 22
            b = Shot(self.x, self.y + 2, self.vx * 0.5 + self.facing * 0.6, 0.6, 12, "bomb", 0, 200, r=3,
                     owner=self.pilot)
            world.pshots.append(b)
            world.event("drop", p=self.pilot.idx)
        if inp is not None and inp.jump and self.cd2 == 0:
            lob(world, self.x, self.y - 10, self.x + self.facing * 70, self.y - 30, 30, "grenade", team=0, dmg=10)
            self.cd2 = 22
        if self.t % 3 == 0:
            world.fx.part(self.x - self.facing * 14, self.y - 6, -self.facing * 1.2, 0, 8, "spark", (255, 170, 80),
                          1, 0)

    def wreck(self, world):
        p = self.pilot
        super().wreck(world)
        if p is not None:
            p.vy = -2

    def draw(self, surf, world, cx, cy):
        x, y = int(self.x - cx), int(self.y - cy)
        f = self.facing
        flip = f < 0
        p = self.pilot
        if p is not None:
            world.rig.draw(surf, x - f * 2, y - 8, p.pal, "sit", 0, flip, gun="pistol", angle=0)
        key = ("blower",)
        s = world.cache.get(key)
        if s is None:
            s = pygame.Surface((32, 12), pygame.SRCALPHA)
            pygame.draw.polygon(s, (220, 230, 240), [(0, 6), (6, 1), (24, 1), (31, 5), (28, 9), (2, 9)])
            s.fill((90, 230, 255), (6, 4, 18, 2))
            s.fill((150, 160, 176), (2, 8, 26, 2))
            s.fill((60, 64, 76), (24, 2, 4, 3))
            s = outline(s)
            world.cache[key] = s
        img = pygame.transform.flip(s, flip, False)
        if self.flash and blink(self.t):
            img = self.white(world, ("blower_w", flip), img)
        surf.blit(img, (x - 16, y - 12))
        for fx in (x - 9, x + 9):
            pygame.draw.ellipse(surf, INK, (fx - 7, y - 3, 14, 6))
            pygame.draw.ellipse(surf, (70, 76, 90), (fx - 6, y - 2, 12, 4))
            b = int(5 * math.cos(self.fan / 2))
            surf.fill((200, 206, 220), (fx - abs(b), y - 1, max(1, abs(b) * 2), 1))
            if self.t % 4 < 2:
                surf.fill((120, 220, 255), (fx - 4, y + 3, 8, 1))
        self.draw_marker(surf, world, cx, cy)


VEHICLES = {"bigiron": BigIron, "rackmount": Rackmount, "blower": Blower}
