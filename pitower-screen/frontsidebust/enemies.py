"""The BLOAT ARMY: troopers and their machines.

Troopers come in kinds (rifle, grenadier, wrench, shield, bazooka, officer, sniper). Some are found
slacking off (gag: napping, playing cards, sitting round a fire, reading) until they spot you. When one
of them goes down the ones next to him may panic and run. How they die depends on what got them:
shot, blown up, burnt, zapped or stabbed.
"""
import math

import pygame

from .actors import Ent, physics
from .const import HIT_TINT, INK, RUN, blink, scale_rgb
from .rig import FEET, outline, pixmap, shield_surface
from .weapons import enemy_bullet, lob

AWARE = 118                 # how close (horizontally) before a slacker notices you
GAG_TEXT = {"nap": "Z", "sit": "...", "cards": "...", "fire": "...", "read": "...", "chat": "BLAH"}

SKELETON = ["..WWW..",
            ".WkWkW.",
            ".WWWWW.",
            "..W.W..",
            "...W...",
            ".WWWWW.",
            "W.WWW.W",
            "W.W.W.W",
            "..WWW..",
            "..W.W..",
            "..W.W..",
            ".WW.WW."]


_CANOPY = []


def _canopy():
    """The parachute's top half, drawn once into a see-through sprite."""
    if not _CANOPY:
        c = pygame.Surface((33, 11), pygame.SRCALPHA)
        pygame.draw.ellipse(c, INK, (0, 0, 33, 18))
        pygame.draw.ellipse(c, (150, 110, 200), (1, 1, 31, 16))
        c.fill(INK, (0, 9, 33, 2))
        for k in (-8, 0, 8):
            c.fill((230, 220, 250), (15 + k, 2, 3, 7))
        _CANOPY.append(c)
    return _CANOPY[0]


class Trooper(Ent):
    melee = True
    walker = True

    def __init__(self, x, y, kind="rifle", gag=None, facing=-1, pal=None, para=False, drop=None, hp=1,
                 enter=None):
        super().__init__(x, y, 12, 24, hp)
        self.kind = kind
        self.pal = pal or {"officer": "officer", "wrench": "grunt2", "shield": "grunt2"}.get(kind, "trooper")
        self.gag = gag
        self.state = "gag" if gag else ("para" if para else "act")
        self.facing = facing
        self.st = 0
        self.cool = 40
        self.shield = 14 if kind == "shield" else 0
        self.drop = drop
        self.dist = 0.0
        self.death = "shot"
        self.crouch = kind in ("bazooka", "sniper")
        self.burst = 0
        self.score = {"officer": 300, "shield": 300, "bazooka": 200, "sniper": 300}.get(kind, 100)
        self.enter = enter          # ("run", vx) arriving from off screen
        self.prefer = 0
        self.aim_t = 0

    # ------------------------------------------------------------ taking hits
    def hurt(self, world, dmg, kind="bullet", src=None, part=None):
        if not self.alive:
            return False
        if self.shield > 0 and kind in ("bullet", "hmg", "pellet", "ray", "vulcan") and src is not None:
            sx = src.x if hasattr(src, "x") else self.x
            if (sx - self.x) * self.facing > 0:            # hit the shield from the front
                self.shield -= dmg
                self.flash = 2
                world.fx.sparks(self.x + self.facing * 7, self.y - 12, 2)
                world.event("ting")
                if self.shield <= 0:
                    world.fx.debris(self.x + self.facing * 7, self.y - 14, (110, 120, 140))
                    world.fx.debris(self.x + self.facing * 7, self.y - 10, (110, 120, 140))
                    self.kind = "wrench"
                    world.event("ting")
                return True
        if self.state in ("gag", "para"):
            self.state = "act"
        return super().hurt(world, dmg, kind, src, part)

    def die(self, world, kind, src):
        self.state = "die"
        self.st = 0
        self.death = {"blast": "blast", "crush": "blast", "fire": "burn", "zap": "zap", "melee": "cut"}.get(kind,
                                                                                                            "shot")
        self.on_ground = self.on_ground and self.death != "blast"
        if self.death == "blast":
            self.vy = -3.4
            self.vx = (1 if src is None or getattr(src, "x", self.x) < self.x else -1) * 1.4
        elif self.death in ("shot", "cut"):
            self.vx = 0.5 * (1 if src is None or getattr(src, "x", self.x) < self.x else -1)
        else:
            self.vx = 0
        world.on_kill(self, kind, src)
        if self.drop:
            world.spawn_item(self.drop, self.x, self.y - 14, vy=-2.2)

    def panic(self, world):
        if self.alive and self.state == "act" and self.kind not in ("wrench", "shield"):
            self.state = "panic"
            self.st = 0
            world.event("panic", x=self.x)

    # ------------------------------------------------------------ thinking
    def tick(self, world):
        self.t += 1
        self.st += 1
        if self.flash:
            self.flash -= 1
        st = self.state
        if st == "die":
            self.tick_die(world)
            return
        if st == "gag":
            p = world.nearest_player(self.x)
            if p is not None and abs(p.x - self.x) < AWARE and world.on_screen(self.x, 20):
                self.alert(world)
            elif world.noise and abs(world.noise[0] - self.x) < 90:
                self.alert(world)
            physics(world, self)
            return
        if st == "alert":
            self.vx = 0
            if self.st > 34:
                self.state = "act"
                self.st = 0
                self.cool = world.rng.randint(10, 50)
            physics(world, self)
            return
        if st == "para":
            self.vy = min(self.vy + 0.05, 0.7)
            self.vx = math.sin(self.t / 30) * 0.3
            physics(world, self)
            if self.on_ground:
                self.state = "act"
                self.st = 0
            return
        if st == "panic":
            p = world.nearest_player(self.x)
            away = 1 if p is None or p.x < self.x else -1
            self.facing = away
            self.vx = away * RUN * 1.25
            physics(world, self)
            if self.on_ground:
                self.dist += abs(self.vx)
            if self.st > 70 or self.bumped:
                self.state = "act"
                self.st = 0
                self.cool = 30
            if not world.on_screen(self.x, 60):
                self.gone = True
            return
        self.act(world)

    def alert(self, world):
        self.state = "alert"
        self.st = 0
        self.vy = -1.8
        self.on_ground = False
        p = world.nearest_player(self.x)
        if p is not None:
            self.facing = 1 if p.x > self.x else -1
        world.event("alert", x=self.x)

    def act(self, world):
        tgt = world.target_for(self)
        if self.enter is not None:          # running in from the edge first
            self.vx = self.enter
            physics(world, self)
            self.dist += abs(self.vx)
            if world.on_screen(self.x, -24) or self.bumped:
                self.enter = None
            return
        if tgt is None:
            self.vx = 0
            physics(world, self)
            return
        tx, ty = tgt.center()
        dx = tx - self.x
        self.facing = 1 if dx > 0 else -1
        adx = abs(dx)
        k = self.kind
        fire_k = world.diff["fire"]
        if self.cool > 0:
            self.cool -= fire_k
        onscreen = world.on_screen(self.x, -4)
        self.vx = 0
        if k == "wrench":
            if self.aim_t:                         # winding up, then the swing
                self.aim_t += 1
                if self.aim_t == 18:
                    world.enemy_melee(self, 18, 12, "melee")
                if self.aim_t > 34:
                    self.aim_t = 0
                    self.cool = 30
            elif adx > 16:
                self.vx = self.facing * 0.95
            elif self.cool <= 0:
                self.aim_t = 1
        elif k == "shield":
            if self.aim_t:
                self.aim_t += 1
                if self.aim_t == 20:
                    world.enemy_melee(self, 16, 10, "melee")
                if self.aim_t > 40:
                    self.aim_t = 0
                    self.cool = 50
            elif adx > 20:
                self.vx = self.facing * 0.45
            elif self.cool <= 0:
                self.aim_t = 1
        else:
            lo, hi = {"rifle": (54, 118), "officer": (60, 120), "grenadier": (70, 140), "bazooka": (90, 170),
                      "sniper": (0, 999)}.get(k, (60, 120))
            if self.aim_t:
                self.aim_t += 1
                if self.aim_t >= (40 if k == "sniper" else 16):
                    self.shoot(world, tgt)
                    self.aim_t = 0
            else:
                if k != "sniper":
                    if adx > hi:
                        self.vx = self.facing * 0.62
                    elif adx < lo and (self.t // 90) % 3 == 0:
                        self.vx = -self.facing * 0.5
                if self.cool <= 0 and onscreen and adx < 200:
                    if k == "grenadier" or (k in ("rifle", "officer") and adx < 90 and world.rng.random() < 0.18):
                        self.throw(world, tgt)
                    else:
                        self.aim_t = 1
                        if k == "rifle":
                            self.crouch = world.rng.random() < 0.3
        physics(world, self)
        if self.on_ground and self.vx:
            self.dist += abs(self.vx)
            self.crouch = False
        if self.bumped and self.on_ground and self.vx:
            self.vy = -3.6
            self.on_ground = False

    def muzzle_xy(self, world):
        gun = "bazooka" if self.kind == "bazooka" else "pistol" if self.kind == "officer" else "rifle"
        pose = "crouch" if self.crouch else "idle"
        return world.rig.muzzle(self.pal, pose, 0, self.facing < 0, gun, 0, self.x, self.y)

    def shoot(self, world, tgt):
        mx, my = self.muzzle_xy(world)
        tx, ty = tgt.center()
        k = self.kind
        if k == "bazooka":
            s = enemy_bullet(world, mx, my, mx + self.facing * 100, my, 1.5, "erocket", 1)
            s.data = {"hp": 1}
            self.cool = 170
            world.event("ebazooka", x=mx)
        elif k == "sniper":
            enemy_bullet(world, mx, my, tx, ty, 3.2)
            self.cool = 150
            world.event("esnipe", x=mx)
        elif k == "officer":
            for i in range(3):
                world.later(i * 7, lambda w, s=self: s.alive and enemy_bullet(w, *s.muzzle_xy(w), *w.aim_at(s), 2.0))
            self.cool = 130
            world.event("eshot", x=mx)
        else:
            # straight ahead, like they were trained, unless you're well above or below
            ty2 = my if abs(ty - my) < 16 else ty
            enemy_bullet(world, mx, my, tx, ty2, 1.75)
            self.cool = world.rng.randint(80, 140)
            world.event("eshot", x=mx)
        world.fx.muzzle(mx, my, 3)

    def throw(self, world, tgt):
        tx, ty = tgt.center()
        t = max(30, min(70, int(abs(tx - self.x) / 2)))
        lob(world, self.x + self.facing * 4, self.y - 22, tx, tgt.y - 4, t, "egrenade")
        self.aim_t = 0
        self.cool = world.rng.randint(110, 160) if self.kind == "grenadier" else 120
        self.st = 0
        self.throwing = 14
        world.event("ethrow", x=self.x)

    def tick_die(self, world):
        d = self.death
        if d == "blast":
            physics(world, self, walls=False)
            if self.on_ground:
                self.vx *= 0.8
        elif d in ("shot", "cut"):
            self.vx *= 0.9
            physics(world, self)
        elif d == "burn":
            if self.st == 46:
                for _ in range(8):
                    world.fx.part(self.x + world.rng.uniform(-6, 6), self.y - world.rng.uniform(0, 20), 0,
                                  world.rng.uniform(-0.6, 0), 30, "chunk", (40, 34, 34), 2, 0.1)
                self.gone = True
        elif d == "zap":
            if self.st == 40:
                for _ in range(6):
                    world.fx.part(self.x + world.rng.uniform(-6, 6), self.y - world.rng.uniform(0, 20), 0, -0.3, 26,
                                  "chunk", (60, 60, 70), 2, 0.12)
                self.gone = True
        if self.st > 86:
            self.gone = True

    # ------------------------------------------------------------ drawing
    def draw(self, surf, world, cx, cy):
        x, y = self.x - cx, self.y - cy
        flip = self.facing < 0
        r = world.rig
        st = self.state
        if st == "die":
            self.draw_dead(surf, world, x, y, flip)
            return
        if self.flash and blink(self.t):
            return
        if st == "gag":
            g = self.gag
            if g == "nap":
                r.draw(surf, x, y, self.pal, "sleep", 0, flip)
            elif g in ("sit", "cards", "fire", "read"):
                r.draw(surf, x, y, self.pal, "sit", self.t // 40, flip)
                if g == "cards":
                    surf.fill((250, 250, 250), (int(x) + (3 if not flip else -6), int(y) - 13, 3, 4))
                    surf.fill((220, 40, 40), (int(x) + (4 if not flip else -5), int(y) - 12, 1, 1))
                elif g == "read":
                    surf.fill((200, 60, 60), (int(x) + (3 if not flip else -7), int(y) - 15, 4, 5))
                    surf.fill((250, 250, 250), (int(x) + (4 if not flip else -6), int(y) - 14, 2, 3))
            else:
                r.draw(surf, x, y, self.pal, "idle", self.t // 14, flip, gun="rifle", angle=-22.5)
            txt = GAG_TEXT.get(self.gag)
            if txt and (self.t // 45) % 3 == 0:
                b = world.art_bubble(txt)
                surf.blit(b, (int(x) - 4, int(y) - (22 if g == "nap" else 36) - (self.t // 12) % 3))
            return
        if st == "alert":
            r.draw(surf, x, y, self.pal, "jump" if not self.on_ground else "idle", 0, flip, special="panic",
                   k=self.t // 6)
            b = world.art_bubble("!")
            surf.blit(b, (int(x) - 3, int(y) - 40))
            return
        if st == "panic":
            r.draw(surf, x, y, self.pal, "panic", int(self.dist / 3), flip, special="panic", k=self.t // 5)
            if (self.t // 10) % 2:
                b = world.art_bubble("!!")
                surf.blit(b, (int(x) - 5, int(y) - 40))
            return
        if st == "para":
            self.draw_chute(surf, x, y)
            r.draw(surf, x, y, self.pal, "jump", 1, flip, gun="rifle", angle=-22.5)
            return
        moving = self.vx != 0 or self.enter is not None
        if not self.on_ground:
            pose, i = "jump", 0 if self.vy < 0 else 1
        elif self.crouch and not moving:
            pose, i = "crouch", self.t // 30
        elif moving:
            pose, i = "run", int(self.dist / 3)
        else:
            pose, i = "idle", self.t // 16
        k = self.kind
        if getattr(self, "throwing", 0):
            self.throwing -= 1
            r.draw(surf, x, y, self.pal, pose, i, flip, special="throw", k=(14 - self.throwing) // 5)
        elif k == "wrench":
            ang = 0
            if self.aim_t:
                ang = 67.5 if self.aim_t < 18 else -45 if self.aim_t < 26 else 0
            r.draw(surf, x, y, self.pal, pose, i, flip, gun="wrench", angle=ang)
        elif k == "shield":
            r.draw(surf, x, y, self.pal, pose, i, flip, special="none")
            sh = shield_surface()
            if self.shield > 0:
                poke = 3 if 18 <= self.aim_t < 28 else 0
                sx = int(x) + (5 + poke if not flip else -13 - poke)
                surf.blit(sh, (sx, int(y) - 24))
            else:
                r.draw(surf, x, y, self.pal, pose, i, flip, gun="wrench", angle=0)
        elif k == "grenadier":
            r.draw(surf, x, y, self.pal, pose, i, flip, special="toss", k=0)
        else:
            gun = "bazooka" if k == "bazooka" else "pistol" if k == "officer" else "rifle"
            ang = 0
            if self.aim_t and k == "sniper" and (self.aim_t // 3) % 2:
                mx, my = self.muzzle_xy(world)
                tgt = world.target_for(self)
                if tgt is not None:
                    tx, ty = tgt.center()
                    pygame.draw.line(surf, (255, 60, 60), (mx - cx, my - cy), (tx - cx, ty - cy))
            r.draw(surf, x, y, self.pal, pose, i, flip, gun=gun, angle=ang, recoil=1 if self.aim_t > 10 else 0)

    def draw_chute(self, surf, x, y):
        cx, top = int(x), int(y) - 52
        pygame.draw.line(surf, (200, 200, 210), (cx - 13, top + 10), (cx - 3, top + 30))
        pygame.draw.line(surf, (200, 200, 210), (cx + 13, top + 10), (cx + 3, top + 30))
        surf.blit(_canopy(), (cx - 16, top - 1))

    def draw_dead(self, surf, world, x, y, flip):
        r = world.rig
        d = self.death
        if self.st > 60 and (self.st // 3) % 2:
            return
        if d == "blast":
            if not self.on_ground:
                b, _ = r.body(self.pal, "fly", self.st // 4, flip)
                rb = pygame.transform.rotate(b, (self.st * 18) % 360 * (-1 if flip else 1))
                surf.blit(rb, (int(x) - rb.get_width() // 2, int(y) - 14 - rb.get_height() // 2))
            else:
                r.draw(surf, x, y, self.pal, "die", 3, flip)
        elif d == "burn":
            b, _ = r.body(self.pal, "die", 0 if self.st < 20 else 1, flip)
            key = ("burnt", self.pal, 0 if self.st < 20 else 1, flip)
            s = world.cache.get(key)
            if s is None:
                s = b.copy()
                s.fill((70, 40, 36), special_flags=pygame.BLEND_RGB_MULT)
                world.cache[key] = s
            jig = (self.st // 2) % 2 if self.st < 30 else 0
            surf.blit(s, (int(x) - FEET[0] + jig, int(y) - FEET[1]))
            if self.st % 4 == 0:
                world.fx.smoke(self.x, self.y - 18, 1, dark=True)
        elif d == "zap":
            if (self.st // 3) % 2:
                key = ("skel",)
                s = world.cache.get(key)
                if s is None:
                    s = pygame.Surface((7, 12), pygame.SRCALPHA)
                    pixmap(s, SKELETON, 0, 0, {"W": (250, 250, 240), "k": INK})
                    s = outline(pygame.transform.scale(s, (14, 24)))
                    world.cache[key] = s
                surf.blit(s, (int(x) - 7, int(y) - 25))
            else:
                r.draw(surf, x, y, self.pal, "idle", 0, flip, special="panic", k=self.st // 3)
        else:
            r.draw(surf, x, y, self.pal, "die", min(3, self.st // (6 if d == "shot" else 9)), flip)


# ================================================================ machines
def _surf(w, h):
    return pygame.Surface((w, h), pygame.SRCALPHA)


class Drone(Ent):
    """ADWARE DRONE: a flying pop-up that swoops at you and spits pop-up bullets."""
    big = False

    def __init__(self, x, y, phase=0.0):
        super().__init__(x, y, 16, 10, 2)
        self.base_y = y
        self.phase = phase
        self.cool = 80
        self.score = 200
        self.dive = 0

    def tick(self, world):
        self.t += 1
        if self.flash:
            self.flash -= 1
        p = world.target_for(self)
        tx = p.x if p is not None else world.cam_x + world.vw / 2
        self.vx = max(-1.1, min(1.1, (tx + math.sin(self.t / 50 + self.phase) * 50 - self.x) * 0.02))
        self.x += self.vx
        self.y = self.base_y + math.sin(self.t / 22 + self.phase) * 12
        self.facing = -1 if self.vx < 0 else 1
        self.cool -= world.diff["fire"]
        if self.cool <= 0 and p is not None and world.on_screen(self.x, -6):
            enemy_bullet(world, self.x, self.y, *p.center(), 1.5, "epop")
            self.cool = world.rng.randint(90, 150)
            world.event("eshot", x=self.x)

    def die(self, world, kind, src):
        self.gone = True
        world.fx.boom(self.x, self.y - 4, "s", debris=3, col=(150, 110, 200))
        world.on_kill(self, kind, src)

    def draw(self, surf, world, cx, cy):
        key = ("drone",)
        s = world.cache.get(key)
        if s is None:
            s = _surf(18, 12)
            pygame.draw.ellipse(s, (130, 90, 180), (1, 3, 16, 8))
            pygame.draw.ellipse(s, (170, 130, 220), (3, 4, 9, 3))
            s.fill((240, 240, 250), (6, 6, 6, 4))
            s.fill((220, 40, 60), (8, 7, 2, 2))
            s.fill((70, 70, 80), (8, 0, 2, 3))
            s = outline(s)
            world.cache[key] = s
        x, y = int(self.x - cx), int(self.y - cy)
        if self.flash and blink(self.t):
            return
        surf.blit(s, (x - 9, y - 11))
        blade = 8 if self.t % 4 < 2 else 3
        surf.fill((220, 220, 230), (x - blade, y - 11, blade * 2, 1))


class Turret(Ent):
    """A gun nest behind sandbags: bursts of three."""
    big = True

    def __init__(self, x, y, facing=-1):
        super().__init__(x, y, 26, 18, 14)
        self.facing = facing
        self.cool = 90
        self.score = 500
        self.on_ground = True

    def tick(self, world):
        self.t += 1
        if self.flash:
            self.flash -= 1
        p = world.target_for(self)
        if p is None or not world.on_screen(self.x, -10):
            return
        self.facing = 1 if p.x > self.x else -1
        self.cool -= world.diff["fire"]
        if self.cool <= 0:
            for i in range(3):
                world.later(i * 6, lambda w, s=self: s.alive and enemy_bullet(
                    w, s.x + s.facing * 12, s.y - 14, *w.aim_at(s), 2.0))
            world.event("eshot", x=self.x)
            self.cool = world.rng.randint(90, 130)

    def die(self, world, kind, src):
        self.gone = True
        world.fx.boom(self.x, self.y - 8, "m", debris=6, col=(170, 156, 110))
        world.on_kill(self, kind, src)

    def draw(self, surf, world, cx, cy):
        x, y = int(self.x - cx), int(self.y - cy)
        r = world.rig
        r.draw(surf, x - self.facing * 2, y - 6, "trooper", "crouch", 0, self.facing < 0, gun="multicore", angle=0)
        col = (255, 255, 255) if self.flash else (170, 156, 110)
        for row, (ox, w) in enumerate(((0, 26), (3, 20))):
            yy = y - 5 - row * 5
            pygame.draw.rect(surf, INK, (x - 13 + ox, yy - 1, w, 6))
            for bx in range(x - 13 + ox + 1, x - 13 + ox + w - 1, 6):
                surf.fill(col, (bx, yy, 5, 4))
                surf.fill(scale_rgb(col, 1.15), (bx, yy, 5, 1))


class BloatTank(Ent):
    """A little purple tank that lobs shells. Treads, a stubby cannon and a lot of rivets."""
    big = True
    walker = True

    def __init__(self, x, y, stop=None, hp=40):
        super().__init__(x, y, 42, 24, hp)
        self.facing = -1
        self.cool = 120
        self.score = 1500
        self.stop = stop
        self.wheel = 0.0

    def tick(self, world):
        self.t += 1
        if self.flash:
            self.flash -= 1
        p = world.target_for(self)
        self.vx = 0
        if p is not None:
            dx = p.x - self.x
            want = 110
            if abs(dx) > want + 20 or (self.stop is not None and self.x > self.stop):
                self.vx = 0.45 * (1 if dx > 0 else -1)
            elif abs(dx) < 60:
                self.vx = -0.35 * (1 if dx > 0 else -1)
            self.cool -= world.diff["fire"]
            if self.cool <= 0 and world.on_screen(self.x, -10):
                t = 70
                lob(world, self.x - 22, self.y - 20, p.x, p.y, t, "eshell", dmg=1)
                world.fx.muzzle(self.x - 24, self.y - 20, 5)
                world.fx.smoke(self.x - 26, self.y - 20, 2)
                world.event("ecannon", x=self.x)
                self.cool = world.rng.randint(130, 180)
        physics(world, self)
        self.wheel += self.vx

    def die(self, world, kind, src):
        self.gone = True
        world.fx.boom(self.x, self.y - 12, "l", debris=10, col=(120, 100, 150))
        world.fx.boom(self.x - 12, self.y - 6, "m")
        world.on_kill(self, kind, src)

    def draw(self, surf, world, cx, cy):
        key = ("btank",)
        s = world.cache.get(key)
        if s is None:
            s = _surf(48, 26)
            pygame.draw.polygon(s, (110, 86, 150), [(4, 14), (44, 14), (40, 8), (8, 8)])
            s.fill((140, 112, 180), (9, 9, 30, 2))
            pygame.draw.rect(s, (96, 72, 132), (16, 2, 18, 8), border_radius=3)
            s.fill((150, 124, 190), (18, 3, 10, 2))
            s.fill((60, 56, 70), (0, 5, 18, 3))           # the cannon, pointing left
            s.fill((90, 86, 100), (0, 5, 18, 1))
            pygame.draw.circle(s, (255, 214, 60), (28, 6), 2)
            for x in range(10, 40, 6):
                s.fill((70, 54, 96), (x, 12, 2, 1))
            s = outline(s)
            world.cache[key] = s
        x, y = int(self.x - cx), int(self.y - cy)
        if self.flash and blink(self.t):
            body = world.cache.get(("btank_w",))
            if body is None:
                body = s.copy()
                body.fill(HIT_TINT, special_flags=pygame.BLEND_RGB_ADD)
                world.cache[("btank_w",)] = body
            surf.blit(body, (x - 24, y - 26))
        else:
            surf.blit(s, (x - 24, y - 26))
        # treads
        pygame.draw.rect(surf, INK, (x - 22, y - 12, 44, 12), border_radius=5)
        pygame.draw.rect(surf, (60, 58, 70), (x - 21, y - 11, 42, 10), border_radius=4)
        for i in range(5):
            wx = x - 16 + i * 8
            pygame.draw.circle(surf, (120, 118, 130), (wx, y - 6), 3)
            a = self.wheel / 3 + i
            surf.fill(INK, (wx + int(math.cos(a) * 2), y - 6 + int(math.sin(a) * 2), 1, 1))
        for i in range(11):
            tx = x - 21 + ((i * 4 - int(self.wheel * 2)) % 42)
            surf.fill((40, 38, 48), (tx, y - 2, 2, 2))


class Truck(Ent):
    """A troop truck: drives in, drops off a squad from the back, and waits to be blown up."""
    big = True
    walker = True

    def __init__(self, x, y, stop, squad=4, kinds=("rifle", "rifle", "grenadier", "wrench")):
        super().__init__(x, y, 60, 30, 50)
        self.stop = stop
        self.squad = squad
        self.kinds = kinds
        self.facing = -1
        self.score = 2000
        self.dropped = 0
        self.wheel = 0.0
        self.st = 0

    def tick(self, world):
        self.t += 1
        if self.flash:
            self.flash -= 1
        if self.x > self.stop:
            self.vx = -1.3
        else:
            self.vx = 0
            self.st += 1
            if self.dropped < self.squad and self.st % 40 == 20:
                k = self.kinds[self.dropped % len(self.kinds)]
                t = Trooper(self.x + 26, self.y - 10, k, facing=-1)
                t.vy = -2.5
                t.vx = 0.4
                t.on_ground = False
                world.add_enemy(t)
                self.dropped += 1
                world.event("hop", x=self.x)
        physics(world, self, walls=False)
        self.wheel += self.vx

    def die(self, world, kind, src):
        self.gone = True
        world.fx.boom(self.x, self.y - 14, "l", debris=12, col=(110, 100, 90))
        world.fx.boom(self.x + 18, self.y - 10, "m")
        world.on_kill(self, kind, src)

    def draw(self, surf, world, cx, cy):
        key = ("truck",)
        s = world.cache.get(key)
        if s is None:
            s = _surf(64, 30)
            s.fill((96, 72, 132), (0, 8, 20, 16))                       # cab, facing left
            s.fill((150, 210, 240), (3, 10, 9, 6))
            s.fill((70, 50, 100), (0, 18, 20, 6))
            s.fill((255, 214, 60), (0, 19, 3, 2))
            s.fill((120, 110, 90), (20, 2, 44, 20))                      # canvas back
            for x in range(24, 62, 8):
                s.fill((100, 92, 74), (x, 2, 2, 20))
            s.fill((70, 50, 100), (20, 20, 44, 4))
            t = pygame.Surface((7, 7), pygame.SRCALPHA)
            pygame.draw.circle(t, (255, 214, 60), (3, 3), 3, 1)
            s.blit(t, (38, 8))
            s = outline(s)
            world.cache[key] = s
        x, y = int(self.x - cx), int(self.y - cy)
        if not (self.flash and blink(self.t)):
            surf.blit(s, (x - 32, y - 30))
        for wx in (x - 22, x + 14, x + 24):
            pygame.draw.circle(surf, INK, (wx, y - 5), 6)
            pygame.draw.circle(surf, (70, 70, 80), (wx, y - 5), 5)
            pygame.draw.circle(surf, (150, 150, 160), (wx, y - 5), 2)
            a = self.wheel / 5
            surf.fill(INK, (wx + int(math.cos(a) * 3), y - 5 + int(math.sin(a) * 3), 1, 1))



class Gunboat(Ent):
    """A patrol boat on the coolant: a gunner on the bow, a mortar behind the wheelhouse."""
    big = True
    swims = True

    def __init__(self, x, water, stop, hp=30, rel=False):
        super().__init__(x, water + 3, 46, 16, hp)
        self.water = water
        self.stop = stop            # where it stops: a world x, or with rel a place on screen it keeps to
        self.rel = rel
        self.facing = -1
        self.cool = 90
        self.score = 1500
        self.shots = 0

    def tick(self, world):
        self.t += 1
        if self.flash:
            self.flash -= 1
        tgt = world.cam_x + self.stop if self.rel else self.stop
        if self.x > tgt + 1:
            self.x -= 0.9
            if self.t % 3 == 0:
                world.fx.part(self.x + 22, self.water - 1, 0.8, -0.3, 16, "spark", (210, 250, 255), 2)
        elif self.rel and self.t < 900:
            self.x = tgt
        self.y = self.water + 3 + math.sin(self.t / 16) * 1.5
        p = world.target_for(self)
        if p is None or not world.on_screen(self.x, -10):
            return
        self.cool -= world.diff["fire"]
        if self.cool <= 0:
            self.shots += 1
            if self.shots % 3:
                for i in range(3):
                    world.later(i * 7, lambda w, s=self: s.alive and enemy_bullet(
                        w, s.x - 18, s.y - 22, *w.aim_at(s), 2.0))
                world.event("eshot", x=self.x)
                self.cool = world.rng.randint(80, 110)
            else:
                tx, ty = p.center()
                lob(world, self.x + 8, self.y - 20, tx, ty, 60, "eshell")
                world.fx.smoke(self.x + 8, self.y - 22, 2)
                world.event("ecannon", x=self.x)
                self.cool = world.rng.randint(90, 120)

    def die(self, world, kind, src):
        self.gone = True
        world.fx.boom(self.x, self.y - 10, "l", debris=10, col=(110, 90, 140))
        world.splash(self.x - 10, self.water)
        world.splash(self.x + 10, self.water)
        world.on_kill(self, kind, src)

    def draw(self, surf, world, cx, cy):
        key = ("gunboat",)
        s = world.cache.get(key)
        if s is None:
            s = _surf(50, 26)
            pygame.draw.polygon(s, (96, 72, 132), [(0, 14), (50, 14), (46, 25), (6, 25)])    # hull, bow left
            s.fill((140, 112, 180), (2, 14, 46, 2))
            s.fill((230, 230, 240), (8, 20, 36, 2))
            s.fill((120, 110, 140), (22, 4, 16, 10))                                       # wheelhouse
            s.fill((150, 210, 240), (24, 6, 6, 4))
            s.fill((70, 66, 80), (38, 8, 8, 6))                                            # mortar
            s.fill((90, 86, 100), (40, 4, 4, 5))
            s = outline(s)
            world.cache[key] = s
        x, y = int(self.x - cx), int(self.y - cy)
        world.rig.draw(surf, x - 14, y - 12, "trooper", "crouch", 0, True, gun="multicore", angle=0)
        if self.flash and blink(self.t):
            w = world.cache.get(("gunboat_w",))
            if w is None:
                w = world.cache[("gunboat_w",)] = s.copy()
                w.fill(HIT_TINT, special_flags=pygame.BLEND_RGB_ADD)
            surf.blit(w, (x - 25, y - 24))
        else:
            surf.blit(s, (x - 25, y - 24))


class Jet(Ent):
    """A BLOAT fighter: screams in from the right, lets go two rockets, and is gone off the left."""
    big = False

    def __init__(self, x, y, wave=0.0, hp=6):
        super().__init__(x, y, 30, 12, hp)
        self.base_y = y
        self.wave = wave
        self.facing = -1
        self.score = 800
        self.fired = False

    def tick(self, world):
        self.t += 1
        if self.flash:
            self.flash -= 1
        self.x -= 2.3 - world.scroll * 0.5
        self.y = self.base_y + math.sin(self.t / 24 + self.wave) * 16
        if not self.fired and self.x < world.cam_x + world.vw - 40:
            self.fired = True
            for dy in (-3, 3):
                s = enemy_bullet(world, self.x - 14, self.y - 6 + dy, self.x - 100, self.y - 6 + dy, 2.4, "erocket")
                s.vx -= 0.4
            world.event("ebazooka", x=self.x)
        if self.t % 2 == 0:
            world.fx.part(self.x + 16, self.y - 6, 1.0, 0, 10, "spark", (255, 170, 80), 2)
        if self.x < world.cam_x - 60:
            self.gone = True

    def die(self, world, kind, src):
        self.gone = True
        world.fx.boom(self.x, self.y - 6, "m", debris=5, col=(130, 100, 170))
        world.on_kill(self, kind, src)

    def draw(self, surf, world, cx, cy):
        key = ("jet",)
        s = world.cache.get(key)
        if s is None:
            s = _surf(34, 16)
            pygame.draw.polygon(s, (130, 96, 176), [(0, 9), (8, 5), (30, 5), (33, 10), (30, 13), (6, 13)])
            pygame.draw.polygon(s, (100, 72, 140), [(18, 9), (28, 15), (32, 15), (26, 9)])    # wing
            pygame.draw.polygon(s, (100, 72, 140), [(26, 5), (31, 0), (33, 0), (32, 5)])      # tail fin
            s.fill((170, 140, 220), (8, 6, 22, 1))
            pygame.draw.ellipse(s, (120, 220, 255), (8, 4, 9, 5))                           # canopy
            s.fill((255, 214, 60), (20, 8, 3, 3))
            s = outline(s)
            world.cache[key] = s
        x, y = int(self.x - cx), int(self.y - cy)
        if self.flash and blink(self.t):
            return
        surf.blit(s, (x - 17, y - 14))
        if self.t % 4 < 2:
            surf.fill((255, 220, 120), (x + 16, y - 7, 4, 3))
