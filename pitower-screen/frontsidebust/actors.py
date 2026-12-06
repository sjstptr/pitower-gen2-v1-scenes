"""Things that walk about: the shared movement, the SPARK SQUAD soldier, hostages and pickups.

Everything stands on its feet: (x, y) is the middle of the bottom of its box. physics() moves a walker
over the level: along slopes, up small steps, off ledges, onto platforms and down through them.
"""
import math

import pygame

from .const import BOMBS, CRAWL, EXTENDS, GRAV, JUMP_V, MAX_FALL, RESPAWN_SAFE, RUN, STEP_UP
from .level import Seg
from .weapons import WEAPONS, fire, grenade


class Ent:
    team = 1              # 0 players, 1 enemies, -1 nobody's
    shootable = True
    melee = False         # can be stabbed
    big = False

    def __init__(self, x, y, w, h, hp=1):
        self.x, self.y = float(x), float(y)
        self.vx = self.vy = 0.0
        self.w, self.h = w, h
        self.hp = hp
        self.alive = True       # can be hurt
        self.gone = False       # remove from the world
        self.facing = -1
        self.on_ground = False
        self.floor = None
        self.drop_t = 0
        self.t = 0
        self.flash = 0
        self.bumped = False
        self.grav = 1.0
        self.score = 100

    def rect(self):
        return pygame.Rect(int(self.x - self.w / 2), int(self.y - self.h), self.w, self.h)

    def hitboxes(self):
        return ((self.rect(), None),)

    def center(self):
        return self.x, self.y - self.h / 2

    def hurt(self, world, dmg, kind="bullet", src=None, part=None):
        if not self.alive:
            return False
        self.hp -= dmg
        self.flash = 3
        if self.hp <= 0:
            self.alive = False
            self.die(world, kind, src)
        return True

    def die(self, world, kind, src):
        self.gone = True

    def tick(self, world):
        self.t += 1

    def landed(self, world):
        pass

    def draw(self, surf, world, cx, cy):
        pass


def blocker(L, e, nx):
    """The block that stops a walker stepping to x = nx, if any. One it already overlaps (it slid down past a
    ledge's corner, say) never stops it moving away, so nothing can get wedged in scenery for good."""
    h = max(1, e.h - STEP_UP - 1)
    r = pygame.Rect(int(nx - e.w / 2), int(e.y - e.h), e.w, h)
    cur = None
    for b in L.blocks_near(r.left, r.right):
        if not (b.alive and b.rect.colliderect(r)):
            continue
        if cur is None:
            cur = pygame.Rect(int(e.x - e.w / 2), int(e.y - e.h), e.w, h)
        if b.rect.colliderect(cur) and (b.rect.centerx - e.x) * (nx - e.x) < 0:
            continue
        return b
    return None


def physics(world, e, walls=True):
    """Move a walker by its velocity over the level's floors and blocks."""
    L = world.level
    e.bumped = False
    if e.vx:
        nx = e.x + e.vx
        blocked = False
        if walls:
            if blocker(L, e, nx) is not None:
                blocked = True
            else:
                g = L.ground_y(nx + (e.w / 2 if e.vx > 0 else -e.w / 2))
                if g is not None and g < e.y - STEP_UP:
                    blocked = True
        if blocked:
            e.vx = 0.0
            e.bumped = True
        else:
            e.x = nx
    if e.on_ground and e.vy >= 0:
        s, f = L.support(e.x, e.y, STEP_UP, 8, drop=e.drop_t > 0)
        if s is None:
            e.on_ground = False
            e.floor = None
        else:
            e.y = s
            e.floor = f
            e.vy = 0.0
    if not e.on_ground:
        e.vy = min(e.vy + GRAV * e.grav, MAX_FALL)
        ny = e.y + e.vy
        if e.vy > 0:
            s = L.land(e.x, e.y, ny, drop=e.drop_t > 0)
            if s is not None:
                e.y = s
                e.vy = 0.0
                e.on_ground = True
                e.landed(world)
            else:
                e.y = ny
        else:
            r = pygame.Rect(int(e.x - e.w / 2) + 1, int(ny - e.h), e.w - 2, 3)
            b = L.wall(r)
            if b is not None and b.rect.bottom <= e.y - e.h + 2:     # (not if we started inside it)
                e.vy = 0.0
                ny = b.rect.bottom + e.h
            e.y = ny
    if e.drop_t:
        e.drop_t -= 1


# ================================================================ the SPARK SQUAD
SWEEP = 7.5            # degrees a tick a multicore or ray swings round


class Player(Ent):
    team = 0

    def __init__(self, idx, dev, x, y, lives):
        super().__init__(x, y, 12, 24)
        self.idx, self.dev = idx, dev
        self.pal = ("volt", "amp")[idx]
        self.weapon, self.ammo, self.bombs = "pistol", None, BOMBS
        self.lives, self.points = lives, 0
        self.extend_i = 0
        self.state = "play"              # play / dead / out
        self.aim = 0.0
        self.cd = 0
        self.recoil = 0
        self.throw_t = self.stab_t = 0
        self.dist = 0.0
        self.invuln = RESPAWN_SAFE
        self.dead_t = 0
        self.vehicle = None
        self.facing = 1
        self.crouch = False
        self.kills = 0
        self.threads = 0
        self.inp = None
        self.death_kind = "shot"
        self.cont_t = 0

    @property
    def playing(self):
        return self.state == "play"

    def hitboxes(self):
        r = self.rect()
        if self.crouch:
            r = pygame.Rect(r.x, r.bottom - 16, r.w, 16)
        return ((r.inflate(-4, -4), None),)

    def give_weapon(self, k):
        w = WEAPONS[k]
        if self.weapon == k:
            self.ammo = min(999, self.ammo + w["ammo"])
        else:
            self.weapon, self.ammo = k, w["ammo"]

    def add_points(self, world, n):
        self.points += n
        thresholds = EXTENDS
        while True:
            nxt = thresholds[self.extend_i] if self.extend_i < len(thresholds) else \
                thresholds[-1] + 500000 * (self.extend_i - len(thresholds) + 1)
            if self.points < nxt:
                break
            self.extend_i += 1
            self.lives += 1
            world.event("oneup", p=self.idx)

    # ------------------------------------------------------------ dying and coming back
    def hurt(self, world, dmg, kind="bullet", src=None, part=None):
        if self.state != "play" or self.invuln > 0 or world.won:
            return False
        if self.vehicle is not None:
            return self.vehicle.hurt(world, dmg, kind, src)
        self.state = "dead"
        self.dead_t = 0
        self.death_kind = kind
        self.lives -= 1
        self.weapon, self.ammo, self.bombs = "pistol", None, BOMBS
        self.vy = -2.6 if kind in ("blast", "crush") else -1.2
        self.vx = -self.facing * 0.8
        self.on_ground = False
        self.throw_t = self.stab_t = 0
        world.event("pdead", p=self.idx, x=self.x, y=self.y)
        return True

    def respawn(self, world):
        self.state = "play"
        self.invuln = RESPAWN_SAFE
        self.x = world.cam_x + 50 + 40 * self.idx
        self.y = world.cam_y - 10
        self.vx = self.vy = 0.0
        self.on_ground = False
        self.facing = 1
        self.aim = 0
        world.event("respawn", p=self.idx)
        world.give_ride(self)

    # ------------------------------------------------------------ playing
    def tick(self, world, inp=None):
        self.t += 1
        self.inp = inp
        if self.state == "out":
            return
        if self.state == "dead":
            self.dead_t += 1
            self.vx *= 0.96
            physics(world, self)
            if self.dead_t > 90:
                if self.lives > 0:
                    self.respawn(world)
                else:
                    self.state = "out"
                    self.cont_t = 0
                    world.event("pout", p=self.idx)
            return
        if self.invuln:
            self.invuln -= 1
        if self.vehicle is not None:
            v = self.vehicle
            self.x, self.y = v.x, v.y - 2
            self.facing = v.facing
            if inp is not None and inp.ride and v.can_exit():
                v.exit(world, self)
            return
        move = 0
        if inp is not None:
            move = (1 if inp.right else 0) - (1 if inp.left else 0)
        self.crouch = bool(inp is not None and inp.down and self.on_ground)
        if move:
            self.facing = move
        speed = CRAWL if self.crouch else RUN
        if self.stab_t > 6:
            speed *= 0.3
        self.vx = move * speed
        if inp is not None and inp.jump and self.on_ground:
            if inp.down and isinstance(self.floor, Seg) and self.floor.oneway:
                self.drop_t = 12
                self.on_ground = False
                self.vy = 0.6
            else:
                self.vy = JUMP_V
                self.on_ground = False
                self.crouch = False
                world.event("jump", p=self.idx)
        # aim
        if inp is not None and inp.up:
            target = 90
            self.crouch = False
        elif inp is not None and inp.down and not self.on_ground:
            target = -90
        else:
            target = 0
        if WEAPONS[self.weapon]["sweep"]:
            d = target - self.aim
            self.aim += max(-SWEEP, min(SWEEP, d))
        else:
            self.aim = target
        # fire, stab, throw
        if self.cd > 0:
            self.cd -= 1
        if self.recoil:
            self.recoil -= 1
        if self.throw_t:
            self.throw_t -= 1
        if self.stab_t:
            self.stab_t -= 1
        if inp is not None and self.throw_t == 0:
            w = WEAPONS[self.weapon]
            if inp.fire and self.stab_t == 0:
                tgt = world.melee_target(self)
                if tgt is not None:
                    self.stab_t = 16
                    self.cd = 8
                    world.stab(self, tgt)
                elif self.cd <= 0:
                    self.shoot(world, w["cd"])
            elif inp.fire_held and self.cd <= 0 and self.stab_t == 0:
                self.shoot(world, w["auto"])
            if inp.bomb and self.bombs > 0 and self.stab_t == 0:
                self.bombs -= 1
                self.throw_t = 15
                hx = self.x + self.facing * 4
                grenade(world, self, hx, self.y - 20, self.facing, self.vx, up=target == 90)
                world.event("throw", p=self.idx)
            if inp.ride:
                world.try_enter(self)
        physics(world, self)
        lo, hi = world.cam_x + 6, world.cam_x + world.vw - 6
        if self.x < lo:
            self.x = lo
        elif self.x > hi:
            self.x = hi
        if self.on_ground and self.vx:
            self.dist += abs(self.vx)
        if self.y > world.level.bottom + 40:          # fell out of the world
            self.invuln = 0
            self.hurt(world, 9, "fall")

    def aim_angle(self):
        """The aim, in the rig's 22.5-degree steps."""
        if self.crouch:
            return 0
        return int(round(self.aim / 22.5)) * 22.5

    def muzzle(self, world):
        pose, i = self.pose()
        return world.rig.muzzle(self.pal, pose, i, self.facing < 0, WEAPONS[self.weapon]["gun"], self.aim_angle(),
                                self.x, self.y)

    def shoot(self, world, cd):
        w = WEAPONS[self.weapon]
        self.cd = cd
        mx, my = self.muzzle(world)
        snd = fire(world, self, self.weapon, mx, my, self.aim_angle(), self.facing)
        self.recoil = 2
        if self.ammo is not None:
            self.ammo -= 1
            if self.ammo <= 0:
                self.weapon, self.ammo = "pistol", None
                world.event("empty", p=self.idx)
        if snd:
            world.event("shot", p=self.idx, snd=snd, x=mx, y=my, weapon=w["gun"])
        if self.weapon in ("M", "pistol", "S") and world.rng.random() < 0.7:
            world.fx.casing(self.x + self.facing * 2, self.y - 16, self.facing)
        if self.weapon not in ("R", "T"):
            world.fx.muzzle(mx + self.facing * 2, my, 3 if self.weapon in ("pistol", "M") else 5)

    def pose(self):
        if self.state == "dead":
            if self.death_kind in ("blast", "crush") and not self.on_ground:
                return "fly", self.dead_t // 5
            return "die", min(3, self.dead_t // 7)
        if not self.on_ground:
            return "jump", 0 if self.vy < 0 else 1
        if self.crouch:
            return ("crawl", int(self.dist / 4)) if self.vx else ("crouch", self.t // 30)
        if self.vx:
            return "run", int(self.dist / 3.5)
        return "idle", self.t // 14

    def draw(self, surf, world, cx, cy):
        if self.state == "out" or self.vehicle is not None:
            return
        if self.invuln and (self.t // 2) % 2 and self.state == "play":
            return
        if self.state == "dead" and self.dead_t > 60 and (self.dead_t // 3) % 2:
            return
        pose, i = self.pose()
        flip = self.facing < 0
        x, y = self.x - cx, self.y - cy
        if self.state == "dead":
            world.rig.draw(surf, x, y, self.pal, pose, i, flip)
            return
        if self.throw_t:
            world.rig.draw(surf, x, y, self.pal, pose, i, flip, special="throw", k=(15 - self.throw_t) // 5)
        elif self.stab_t:
            world.rig.draw(surf, x, y, self.pal, pose, i, flip, special="stab", k=min(2, (16 - self.stab_t) // 4))
        else:
            world.rig.draw(surf, x, y, self.pal, pose, i, flip, gun=WEAPONS[self.weapon]["gun"],
                           angle=self.aim_angle(), recoil=1 if self.recoil else 0)


# ================================================================ hostages and pickups
class Hostage(Ent):
    """A HUNG THREAD, tied up in ribbon cable. Touch them (or shoot their cage open) to free them."""
    team = -1
    shootable = False

    def __init__(self, x, y, gift="bombs", caged=None):
        super().__init__(x, y, 12, 18)
        self.state = "tied"
        self.gift = gift
        self.cage = caged
        self.st = 0
        self.facing = -1
        self.by = None

    def free(self, world, player):
        if self.state != "tied":
            return
        self.state = "free"
        self.st = 0
        self.by = player
        self.vy = -2.4
        self.on_ground = False
        world.event("freed", x=self.x, y=self.y, p=player.idx if player else 0)
        if player is not None:
            player.threads += 1
            player.add_points(world, world.points(1000))
        world.threads += 1

    def tick(self, world):
        self.t += 1
        self.st += 1
        if self.state == "tied":
            if self.cage is not None and self.cage.alive:
                return
            for p in world.players:
                if p.playing and p.rect().colliderect(self.rect().inflate(6, 0)):
                    self.free(world, p if p.vehicle is None else p)
                    return
            if self.cage is not None and not self.cage.alive and self.st > 1:
                self.free(world, world.nearest_player(self.x))
            return
        if self.state == "free":
            self.vx = 0
            physics(world, self)
            if self.st > 44 and self.on_ground:
                self.state = "give"
                self.st = 0
        elif self.state == "give":
            if self.st == 10:
                to = self.by if self.by is not None and self.by.playing else None
                fx = 1 if to is None or to.x >= self.x else -1
                world.spawn_item(self.gift, self.x + fx * 6, self.y - 14, vx=fx * 0.8, vy=-2.0)
            if self.st > 28:
                self.state = "run"
                self.st = 0
        elif self.state == "run":
            self.facing = -1
            self.vx = -1.7
            physics(world, self, walls=False)
            if self.x < world.cam_x - 30:
                self.gone = True

    def draw(self, surf, world, cx, cy):
        x, y = self.x - cx, self.y - cy
        flip = self.facing < 0
        r = world.rig
        if self.state == "tied":
            r.draw(surf, x, y, "thread", "tied", (self.t // 40) % 2, flip)
            if (self.t // 30) % 3 == 0 and (self.cage is None or not self.cage.alive):
                b = world.art_bubble("HELP")
                surf.blit(b, (int(x) - 2, int(y) - 34))
        elif self.state == "free":
            if not self.on_ground:
                r.draw(surf, x, y, "thread", "hop", 0, False, special="thumb")
            else:
                r.draw(surf, x, y, "thread", "idle", 0, False, special="thumb")
        elif self.state == "give":
            r.draw(surf, x, y, "thread", "idle", 0, False, special="toss", k=min(1, self.st // 10))
        else:
            r.draw(surf, x, y, "thread", "run", int(self.t / 3), flip, special="wave", k=self.t // 8)


class Item(Ent):
    team = -1
    shootable = False

    def __init__(self, kind, x, y, vx=0.0, vy=-1.5):
        super().__init__(x, y, 14, 12)
        self.kind = kind
        self.vx, self.vy = vx, vy

    def tick(self, world):
        self.t += 1
        if not self.on_ground:
            physics(world, self, walls=False)
            self.vx *= 0.98
        else:
            self.vx = 0
        for p in world.players:
            if p.playing and p.rect().colliderect(self.rect()):
                world.pickup(p, self)
                self.gone = True
                return
        if self.y > world.level.bottom + 60:
            self.gone = True

    def draw(self, surf, world, cx, cy):
        s = world.items_art.get(self.kind)
        bob = int(math.sin(self.t / 8) * 1.5) if self.on_ground else 0
        surf.blit(s, (int(self.x - cx) - s.get_width() // 2, int(self.y - cy) - s.get_height() + bob))
        if self.kind in ("M", "P", "T", "R", "S", "Z") and (self.t // 6) % 4 == 0:
            surf.fill((255, 255, 255), (int(self.x - cx) + 4, int(self.y - cy) - 12 + bob, 2, 2))
