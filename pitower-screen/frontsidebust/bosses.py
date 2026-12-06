"""Bosses: big machines with health bars. Each one holds the camera in its arena until it's beaten.

A boss waits off screen until the camera has arrived, rolls or flies in, then cycles through its
attacks. Under half health it changes (armour comes off, a second trick, faster) and says so with an
event the game turns into a sound and an LED flash. Beating the last one in a mission ends it.
"""
import math

import pygame

from overclock import font
from .actors import Ent
from .const import HIT_TINT, INK, blink
from .enemies import Drone, Trooper, _surf
from .rig import outline
from .weapons import Shot, enemy_bullet, lob


def whiten(s):
    w = s.copy()
    w.fill(HIT_TINT, special_flags=pygame.BLEND_RGB_ADD)
    return w


def cached(world, key, make):
    s = world.cache.get(key)
    if s is None:
        s = world.cache[key] = make()
    return s


class Boss(Ent):
    big = True
    name = "BOSS"
    final = True

    def __init__(self, world, x, y, w, h, hp, score=20000):
        super().__init__(x, y, w, h, max(1, int(hp * world.diff["hp"])))
        self.max_hp = self.hp
        self.state = "enter"
        self.st = 0
        self.score = score
        self.arena = None       # the right edge of its arena; the mission sets it
        self.phase = 1
        self.attack_i = 0
        self.cool = 60

    def go(self, state):
        self.state, self.st = state, 0

    def ready(self, world):
        """Has the camera arrived in the arena?"""
        return self.arena is None or world.cam_x + world.vw >= self.arena - 8

    def ground(self, world, x=None):
        g = world.level.ground_y(self.x if x is None else x)
        return g if g is not None else self.y

    def hitboxes(self):
        if self.state in ("enter", "die"):
            return ()
        return ((self.rect(), "body"),)

    def armour(self, part):
        return 1.0

    def hurt(self, world, dmg, kind="bullet", src=None, part=None):
        if not self.alive or self.state in ("enter", "die"):
            return False
        self.hp -= dmg * self.armour(part)
        self.flash = 3
        if self.phase == 1 and self.hp < self.max_hp / 2:
            self.phase = 2
            self.phase_two(world)
            world.event("phase", x=self.x)
        if self.hp <= 0:
            self.hp = 0
            self.alive = False
            self.die(world, kind, src)
        return True

    def phase_two(self, world):
        pass

    def die(self, world, kind, src):
        self.go("die")
        world.on_kill(self, kind, src)
        world.event("bossdie", x=self.x)
        world.fx.screen_flash(6)
        world.fx.shake_by(6)
        world.eshots = []

    def tick(self, world):
        self.t += 1
        self.st += 1
        if self.flash:
            self.flash -= 1
        if self.state == "die":
            self.tick_die(world)
        elif self.state == "enter":
            self.enter(world)
        else:
            self.fight(world)

    def enter(self, world):
        pass

    def fight(self, world):
        pass

    def tick_die(self, world):
        if self.st == 1 and self.final:
            for e in list(world.enemies):
                if e is not self and e.alive:
                    e.hurt(world, 999, "blast")
        r = self.rect()
        if self.st % 7 == 0 and self.st < 110:
            world.fx.boom(world.rng.uniform(r.left, r.right), world.rng.uniform(r.top, r.bottom),
                          world.rng.choice("sm"), debris=2)
            world.event("boom", size="m", x=self.x, team=1)
        if self.st == 110:
            self.blow_up(world)
        if self.st >= 112:
            self.gone = True
            self.finish(world)

    def blow_up(self, world):
        r = self.rect()
        world.fx.boom(r.centerx, r.centery, "xl", debris=16)
        world.fx.boom(r.left + 10, r.bottom - 10, "l")
        world.fx.boom(r.right - 10, r.top + 10, "l")
        world.fx.shake_by(10)
        world.fx.screen_flash(8)
        world.event("boom", size="l", x=self.x, team=1)

    def finish(self, world):
        if world.boss is self:
            world.boss = None
        if self.final:
            world.won = True
            world.event("clear")
        else:
            world.event("midclear")

    # ---- helpers
    def targets(self, world):
        out = []
        for p in world.players:
            if p.playing:
                out.append(p.vehicle if p.vehicle is not None else p)
        return out

    def hit_players(self, world, rect, kind="blast"):
        for t in self.targets(world):
            if any(r.colliderect(rect) for r, _ in t.hitboxes()):
                t.hurt(world, 1 if t.team == 0 and not hasattr(t, "pilot") else 4, kind, self)

    def push_players(self, world, left):
        """Nobody walks through a boss: keep players to the left of x = left."""
        for t in self.targets(world):
            edge = left - t.w / 2
            if t.x > edge:
                t.x = edge
                if t.vx > 0:
                    t.vx = 0.0

    def draw_sprite(self, surf, world, key, s, x, y):
        if self.flash and blink(self.t):
            s = cached(world, (key, "white"), lambda: whiten(s))
        surf.blit(s, (x, y))


# ================================================================ mission 1: the gunship
def _gunship():
    s = _surf(98, 44)
    body = (130, 90, 180)
    # tail boom and fin, to the right
    s.fill((96, 66, 140), (70, 16, 26, 6))
    pygame.draw.polygon(s, (110, 76, 160), [(88, 16), (96, 4), (97, 16)])
    s.fill((150, 110, 200), (70, 16, 26, 1))
    # the hull: a pop-up window with a nose
    pygame.draw.rect(s, body, (12, 8, 64, 30), border_radius=4)
    pygame.draw.polygon(s, body, [(12, 16), (2, 26), (4, 34), (14, 38)])
    pygame.draw.rect(s, (220, 60, 100), (12, 8, 64, 7), border_top_left_radius=4, border_top_right_radius=4)
    for i in range(3):
        s.fill((255, 200, 220), (16 + i * 4, 10, 2, 2))
    s.fill((255, 255, 255), (66, 9, 7, 5))
    pygame.draw.line(s, (220, 60, 100), (67, 10), (71, 12))
    pygame.draw.line(s, (220, 60, 100), (71, 10), (67, 12))
    s.fill((34, 24, 52), (22, 17, 44, 16))              # the ad screen (text is drawn live)
    s.fill((60, 46, 86), (22, 17, 44, 1))
    pygame.draw.ellipse(s, (120, 220, 255), (3, 22, 14, 9))   # cockpit bubble
    pygame.draw.ellipse(s, (220, 250, 255), (6, 23, 5, 3))
    s.fill((96, 66, 140), (12, 36, 64, 3))               # belly
    s.fill((70, 48, 104), (38, 36, 16, 3))               # bomb bay
    for x in (28, 56):                                   # rotor masts
        s.fill((70, 70, 84), (x, 2, 4, 7))
    return outline(s)


class Gunship(Boss):
    """ADWARE ONE: a flying pop-up window with rotors, a chin gun and a bomb bay."""
    name = "ADWARE ONE"

    def __init__(self, world, mid=False):
        x = world.cam_x + world.vw + 70
        super().__init__(world, x, world.cam_y + 40, 72, 30, 150 if mid else 300, score=10000)
        self.final = not mid
        self.home_y = None
        self.tx = x
        self.aim = math.pi
        self.plan = ["spray", "bombs", "spray", "drones"]
        self.bay = 0
        self.tilt = 0.0

    def hitboxes(self):
        if self.state in ("enter", "die"):
            return ()
        return ((pygame.Rect(int(self.x - 36), int(self.y - 30), 72, 30), "body"),)

    def enter(self, world):
        if self.home_y is None:
            g = self.ground(world, world.cam_x + world.vw / 2)
            self.home_y = g - 116
            self.y = world.cam_y - 20
        if not self.ready(world):
            self.x = world.cam_x + world.vw + 70
            return
        tx = world.cam_x + world.vw - 70
        self.x += max(-1.6, (tx - self.x) * 0.04)
        self.y += (self.home_y - self.y) * 0.04
        if abs(self.x - tx) < 2 and abs(self.y - self.home_y) < 2:
            self.go("hover")
            self.cool = 40
            world.event("boss_in", name=self.name)

    def phase_two(self, world):
        self.plan = ["spray", "missiles", "bombs", "spray", "drones"]
        world.fx.boom(self.x + 16, self.y - 30, "m", debris=6, col=(130, 90, 180))

    def fight(self, world):
        speed = 0.7 if self.phase == 1 else 1.0
        tgts = self.targets(world)
        if self.state == "bombs":
            self.tx = self.bomb_to
        elif tgts:
            p = tgts[(self.t // 300) % len(tgts)]
            self.tx = p.x + math.sin(self.t / 70) * 60
        lo, hi = world.cam_x + 40, world.cam_x + world.vw - 40
        self.tx = max(lo, min(hi, self.tx))
        dx = max(-speed * (1.8 if self.state == "bombs" else 1), min(speed * (1.8 if self.state == "bombs" else 1),
                                                                      (self.tx - self.x) * 0.03))
        self.x += dx
        self.vx = dx
        self.tilt += (dx * 6 - self.tilt) * 0.1
        self.y = self.home_y + math.sin(self.t / 28) * 5
        if tgts:
            tx, ty = min(tgts, key=lambda t: abs(t.x - self.x)).center()
            want = math.atan2(ty - (self.y + 2), tx - (self.x - 14))
            self.aim += max(-0.06, min(0.06, ((want - self.aim + math.pi) % (2 * math.pi)) - math.pi))
        if self.bay:
            self.bay -= 1
        if self.phase == 2 and self.t % 5 == 0:
            world.fx.smoke(self.x + 18, self.y - 32, 1, dark=True, vy=-0.6)
        st = self.state
        if st == "hover":
            self.cool -= world.diff["fire"]
            if self.cool <= 0:
                nxt = self.plan[self.attack_i % len(self.plan)]
                self.attack_i += 1
                if nxt == "drones" and sum(1 for e in world.enemies if isinstance(e, Drone)) >= 3:
                    nxt = "spray"
                if nxt == "bombs":
                    self.bomb_to = world.cam_x + (40 if self.x > world.cam_x + world.vw / 2 else world.vw - 40)
                self.go(nxt)
        elif st == "spray":
            n, gap = (6, 8) if self.phase == 1 else (8, 6)
            if self.st % gap == 0 and self.st <= n * gap:
                mx, my = self.x - 14 + math.cos(self.aim) * 9, self.y + 2 + math.sin(self.aim) * 9
                for k in ((0,) if self.phase == 1 else (-0.18, 0.18)):
                    a = self.aim + k
                    enemy_bullet(world, mx, my, mx + math.cos(a) * 50, my + math.sin(a) * 50, 1.9)
                world.fx.muzzle(mx, my, 3)
                world.event("eshot", x=self.x)
            if self.st > n * gap + 20:
                self.rest(world, 60)
        elif st == "bombs":
            self.bay = 8
            if self.st % 18 == 9 and self.st < 18 * 7:
                world.eshots.append(Shot(self.x + 2, self.y, self.vx * 0.5, 0.6, 1, "ebomb", 1, 300, r=3))
                world.event("drop", x=self.x)
            if self.st >= 18 * 7 or abs(self.x - self.bomb_to) < 3 and self.st > 40:
                self.rest(world, 70)
        elif st == "drones":
            self.bay = 8
            if self.st in (20, 44):
                world.add_enemy(Drone(self.x, self.y + 10, self.st / 10))
                world.event("hop", x=self.x)
            if self.st > 70:
                self.rest(world, 60)
        elif st == "missiles":
            if self.st in (10, 30, 50):
                for side in (-1, 1):
                    s = Shot(self.x + side * 20, self.y - 18, side * 1.2, -1.6, 1, "emissile", 1, 220, r=3)
                    s.data = {"from": self}
                    world.eshots.append(s)
                world.event("missile", x=self.x)
            if self.st > 80:
                self.rest(world, 70)

    def rest(self, world, n):
        self.go("hover")
        self.cool = n * (1 if self.phase == 1 else 0.7)

    def tick_die(self, world):
        """It falls out of the sky trailing smoke and goes up when it hits the ground."""
        if self.st == 1 and self.final:
            for e in list(world.enemies):
                if e is not self and e.alive:
                    e.hurt(world, 999, "blast")
        self.vy = min(3.0, self.vy + 0.05)
        self.y += self.vy
        self.x += 0.4
        self.tilt = min(35, self.tilt + 0.6)
        if self.st % 3 == 0:
            world.fx.smoke(self.x + world.rng.uniform(-20, 20), self.y - 20, 1, dark=True, vy=-0.4)
        if self.st % 9 == 0:
            world.fx.boom(self.x + world.rng.uniform(-30, 30), self.y - world.rng.uniform(0, 30), "s", debris=2,
                          col=(130, 90, 180))
            world.event("boom", size="s", x=self.x, team=1)
        g = self.ground(world)
        if self.y >= g or self.st > 240:
            self.y = g
            self.blow_up(world)
            self.gone = True
            self.finish(world)

    def draw(self, surf, world, cx, cy):
        s = cached(world, ("gunship",), _gunship)
        x, y = int(self.x - cx), int(self.y - cy)
        img = s
        if self.flash and blink(self.t):
            img = cached(world, ("gunship", "white"), lambda: whiten(s))
        ang = -self.tilt * 0.6 if self.state != "die" else -self.tilt
        if abs(ang) > 1:
            img = pygame.transform.rotate(img, ang)
        r = img.get_rect(center=(x + 9, y - 20))
        # chin gun under the nose
        gx, gy = x - 14, y + 2
        if self.state != "die":
            ex, ey = gx + int(math.cos(self.aim) * 9), gy + int(math.sin(self.aim) * 9)
            pygame.draw.line(surf, INK, (gx, gy), (ex, ey), 4)
            pygame.draw.line(surf, (110, 110, 124), (gx, gy), (ex, ey), 2)
            pygame.draw.circle(surf, INK, (gx, gy), 4)
            pygame.draw.circle(surf, (90, 90, 104), (gx, gy), 3)
        surf.blit(img, r)
        if self.state != "die":
            # the ad on its screen
            msg = ("WIN", "FREE", "CLICK", "SALE")[(self.t // 40) % 4]
            if (self.t // 10) % 4:
                font.draw(surf, msg, x - 2, y - 17, (255, 240, 120) if self.phase == 1 else (255, 90, 90),
                          1, "center", font="tiny")
            if self.bay:
                surf.fill(INK, (x - 6, y - 2, 16, 3))
            # rotors
            for k, mx in enumerate((-27, 1)):
                if self.phase == 2 and k == 1:
                    surf.fill((70, 70, 84), (x + mx - 6, y - 41, 10, 2))
                    continue
                w = 22 if (self.t + k * 2) % 4 < 2 else 8
                surf.fill((210, 210, 225), (x + mx + 2 - w, y - 42, w * 2, 2))
                surf.fill(INK, (x + mx + 1, y - 43, 2, 3))
            tw = 6 if self.t % 4 < 2 else 2
            surf.fill((210, 210, 225), (x + 52, y - 36 - tw, 2, tw * 2))


# ================================================================ mission 1: the P.S.U. JUGGERNAUT
JW, JH = 104, 78


def _jugg_body(open_=False):
    s = _surf(JW, JH)
    steel, steel_d, steel_l = (78, 80, 96), (54, 56, 70), (112, 116, 134)
    s.fill(steel, (4, 14, 96, 50))
    s.fill(steel_l, (4, 14, 96, 2))
    s.fill(steel_d, (4, 58, 96, 6))
    for x in range(8, 100, 12):                       # rivets
        s.fill(steel_l, (x, 17, 2, 2))
        s.fill(steel_l, (x, 54, 2, 2))
    for i in range(0, 96, 8):                         # hazard band
        pygame.draw.polygon(s, (255, 214, 60), [(4 + i, 64), (8 + i, 64), (4 + i, 68), (0 + i, 68)])
    s.fill(INK, (4, 63, 96, 1))
    # the label
    s.fill((230, 230, 236), (60, 22, 32, 18))
    s.fill((200, 40, 60), (60, 22, 32, 5))
    for i in range(3):
        s.fill((120, 120, 130), (63, 30 + i * 3, 26 - i * 6, 1))
    # the rocker switch and the socket
    s.fill(INK, (70, 44, 10, 8))
    s.fill((200, 40, 40), (71, 45, 4, 6))
    s.fill(INK, (84, 44, 12, 10))
    for x in (86, 89, 92):
        s.fill((150, 150, 160), (x, 47, 2, 4))
    # the grille over the fan
    if not open_:
        pygame.draw.circle(s, steel_d, (30, 38), 21)
        pygame.draw.circle(s, steel_l, (30, 38), 21, 1)
        for yy in range(20, 58, 4):
            for xx in range(12, 50, 4):
                if (xx - 30) ** 2 + (yy - 38) ** 2 < 18 ** 2:
                    s.fill(INK, (xx + (2 if yy % 8 else 0), yy, 2, 2))
    else:
        pygame.draw.circle(s, (30, 26, 36), (30, 38), 21)
        pygame.draw.circle(s, (180, 90, 50), (30, 38), 21, 2)
    # top: hatch and the gun mount
    s.fill(steel_d, (62, 8, 26, 6))
    s.fill(steel, (64, 6, 22, 3))
    s.fill(steel_d, (18, 6, 20, 8))
    s.fill(steel_l, (18, 6, 20, 1))
    return outline(s)


class Juggernaut(Boss):
    """P.S.U. JUGGERNAUT: a power supply on treads. A plug on a cable for a fist, a capacitor cannon on
    top, a hatch full of troopers, and a fan behind the grille that does not want to be seen."""
    name = "P.S.U. JUGGERNAUT"

    def __init__(self, world):
        x = world.cam_x + world.vw + 80
        super().__init__(world, x, self_ground(world, x), JW - 8, JH - 10, 400, score=30000)
        self.facing = -1
        self.home = None
        self.tx = x
        self.wheel = 0.0
        self.gun = math.pi * 1.1
        self.plan = ["cannon", "plug", "arc", "hatch", "plug", "cannon", "arc"]
        self.plug = 0.0          # how far the plug is out, 0..1
        self.plug_y = 0.0
        self.fan = 0.0
        self.fan_v = 0.04
        self.grille = True

    def hitboxes(self):
        if self.state in ("enter", "die"):
            return ()
        body = pygame.Rect(int(self.x - 48), int(self.y - 64), 96, 64)
        out = []
        if not self.grille:
            out.append((pygame.Rect(int(self.x - 42), int(self.y - 54), 30, 32), "fan"))
        px, py = self.plug_pos()
        if self.plug > 0.2:
            out.append((pygame.Rect(int(px - 8), int(py - 8), 16, 16), "plug"))
        out.append((body, "body"))
        return out

    def armour(self, part):
        return {"fan": 1.6, "plug": 0.5}.get(part, 1.0)

    def plug_pos(self):
        reach = 16 + self.plug * 104
        return self.x - 52 - reach + 16, self.y - 20 + self.plug_y

    def enter(self, world):
        if not self.ready(world):
            self.x = world.cam_x + world.vw + 80
            self.y = self.ground(world)
            return
        if self.home is None:
            self.home = self.arena - 62
            world.event("engine")
        self.x -= 0.8
        self.wheel -= 0.8
        self.y = self.ground(world)
        if self.st % 6 == 0:
            world.fx.smoke(self.x + 46, self.y - 70, 1, dark=True, vy=-0.6)
        if self.x <= self.home:
            self.x = self.home
            self.go("idle")
            self.cool = 50
            world.event("boss_in", name=self.name)
            world.fx.shake_by(3)

    def phase_two(self, world):
        self.grille = False
        self.plan = ["suck", "plug", "cannon", "arc", "plug", "cannon"]
        world.fx.boom(self.x - 18, self.y - 38, "m", debris=12, col=(78, 80, 96))
        world.fx.shake_by(5)
        self.fan_v = 0.15

    def fight(self, world):
        self.y = self.ground(world)
        tgts = self.targets(world)
        near = min(tgts, key=lambda t: abs(t.x - self.x)) if tgts else None
        # roll about a little between attacks
        if self.state == "idle":
            sway = 14 if self.phase == 1 else 26
            self.tx = self.home + math.sin(self.t / 90) * sway - (10 if self.phase == 2 else 0)
        dx = max(-0.5, min(0.5, (self.tx - self.x) * 0.05))
        self.x += dx
        self.wheel += dx
        self.push_players(world, self.x - 52)
        if near is not None:
            tx, ty = near.center()
            want = math.atan2(ty - (self.y - 72), tx - (self.x - 16))
            want = max(math.pi * 0.95, min(math.pi * 1.45, want % (2 * math.pi)))
            self.gun += (want - self.gun) * 0.06
        self.fan = (self.fan + self.fan_v) % (math.pi * 2)
        if self.phase == 2 and self.t % 6 == 0:
            world.fx.smoke(self.x - 18 + world.rng.uniform(-6, 6), self.y - 60, 1, dark=True, vy=-0.6)
        st = self.state
        if st != "plug":
            self.plug = max(0.0, self.plug - 0.06)
            self.plug_y = math.sin(self.t / 20) * 3
        if st == "idle":
            self.cool -= world.diff["fire"]
            if self.cool <= 0:
                nxt = self.plan[self.attack_i % len(self.plan)]
                self.attack_i += 1
                if nxt == "hatch" and sum(1 for e in world.enemies if isinstance(e, Trooper) and e.alive) >= 3:
                    nxt = "arc"
                self.go(nxt)
                world.event("tell", x=self.x)
        elif st == "cannon":
            n = 3 if self.phase == 1 else 4
            if self.st % 26 == 12 and self.st < 26 * n and near is not None:
                mx = self.x - 16 + math.cos(self.gun) * 22
                my = self.y - 72 + math.sin(self.gun) * 22
                aim_x = near.x + world.rng.uniform(-26, 26)
                lob(world, mx, my, aim_x, self.ground(world, aim_x), 64, "eshell")
                world.fx.muzzle(mx, my, 5)
                world.fx.smoke(mx, my, 2)
                world.event("ecannon", x=self.x)
            if self.st > 26 * n + 10:
                self.rest(60)
        elif st == "plug":
            # wind back with sparks, then punch along the ground, then reel in
            wind, out, hold = 40, 10, 24
            if self.st <= wind:
                self.plug = max(0.0, self.plug - 0.05)
                self.plug_y = -4
                if self.st % 4 == 0:
                    px, py = self.plug_pos()
                    world.fx.sparks(px - 6, py, 2, (140, 220, 255), 1.5)
                if self.st == wind - 10:
                    world.event("charge", x=self.x)
            elif self.st <= wind + out:
                self.plug = min(1.0, (self.st - wind) / out)
                self.plug_y = 6
                px, py = self.plug_pos()
                self.hit_players(world, pygame.Rect(int(px - 12), int(py - 9), 24, 18), "zap")
                if self.st == wind + out:
                    world.fx.sparks(px - 10, py, 8, (140, 220, 255), 2.5)
                    world.fx.shake_by(2)
                    world.event("zapboom", x=px)
            elif self.st <= wind + out + hold:
                px, py = self.plug_pos()
                self.hit_players(world, pygame.Rect(int(px - 10), int(py - 8), 20, 16), "zap")
                if self.st % 3 == 0:
                    world.fx.sparks(px - 10, py, 1, (140, 220, 255), 1.2)
            else:
                self.plug = max(0.0, self.plug - 0.035)
                if self.plug <= 0:
                    self.rest(50)
        elif st == "arc":
            n = 3 if self.phase == 1 else 4
            if self.st % 30 == 15 and self.st < 30 * n:
                world.eshots.append(Shot(self.x - 54, self.y - 4, -1.7 * world.diff["bullet"], 0, 1, "earc", 1,
                                         260, r=4))
                world.fx.sparks(self.x - 54, self.y - 4, 5, (140, 220, 255), 2)
                world.event("arc", x=self.x)
            if self.st > 30 * n + 10:
                self.rest(50)
        elif st == "hatch":
            if self.st in (16, 40):
                t = Trooper(self.x + 22, self.y - 76, "rifle" if self.st == 16 else "grenadier", facing=-1)
                t.vy, t.vx, t.on_ground = -3.0, -1.1, False
                world.add_enemy(t)
                world.event("hop", x=self.x)
            if self.st > 64:
                self.rest(40)
        elif st == "suck":
            self.fan_v = min(0.6, self.fan_v + 0.01)
            if 30 < self.st < 150:
                for t in tgts:
                    if t.x < self.x:
                        t.x += 0.42
                if self.st % 3 == 0:
                    lx = self.x - 40 - world.rng.uniform(20, 120)
                    world.fx.part(lx, self.y - world.rng.uniform(4, 60), 2.4, 0, 18, "spark", (200, 200, 220), 1)
                if self.st % 40 == 35:
                    world.eshots.append(Shot(self.x - 54, self.y - 4, -1.7 * world.diff["bullet"], 0, 1, "earc", 1,
                                             260, r=4))
                    world.event("arc", x=self.x)
            if self.st == 30:
                world.event("suck", x=self.x)
            if self.st > 160:
                self.fan_v = 0.15
                self.rest(50)

    def rest(self, n):
        self.go("idle")
        self.cool = n * (1 if self.phase == 1 else 0.65)

    def draw(self, surf, world, cx, cy):
        x, y = int(self.x - cx), int(self.y - cy)
        # cable harness out of the back
        for i, col in enumerate(((255, 214, 60), (220, 60, 60), (40, 40, 48), (255, 160, 60))):
            pts = []
            for k in range(6):
                pts.append((x + 46 + k * 6, y - 40 + i * 4 + int(math.sin(self.t / 18 + k * 0.9 + i) * (k * 0.8))
                            + k * 4))
            pygame.draw.lines(surf, INK, False, pts, 4)
            pygame.draw.lines(surf, col, False, pts, 2)
        # the cannon on top
        gx, gy = x - 16, y - 72
        ex, ey = gx + int(math.cos(self.gun) * 22), gy + int(math.sin(self.gun) * 22)
        pygame.draw.line(surf, INK, (gx, gy), (ex, ey), 10)
        pygame.draw.line(surf, (60, 110, 200), (gx, gy), (ex, ey), 8)
        pygame.draw.line(surf, (120, 170, 240), (gx, gy - 2), (ex, ey - 2), 2)
        mx, my = gx + int(math.cos(self.gun) * 16), gy + int(math.sin(self.gun) * 16)
        pygame.draw.line(surf, (230, 230, 240), (mx - 1, my - 4), (mx + 1, my + 4), 2)
        pygame.draw.circle(surf, INK, (gx, gy), 7)
        pygame.draw.circle(surf, (90, 92, 108), (gx, gy), 6)
        # the body
        s = cached(world, ("jugg", self.grille), lambda: _jugg_body(not self.grille))
        self.draw_sprite(surf, world, ("jugg", self.grille), s, x - JW // 2, y - JH + 2)
        if not self.grille:
            fx, fy = x - JW // 2 + 30, y - JH + 2 + 38
            glow = (255, 150, 60) if (self.t // 4) % 2 else (255, 110, 40)
            pygame.draw.circle(surf, glow, (fx, fy), 6)
            for k in range(5):
                a = self.fan + k * math.pi * 2 / 5
                tip = (fx + int(math.cos(a) * 18), fy + int(math.sin(a) * 18))
                pygame.draw.line(surf, (150, 150, 164), (fx, fy), tip, 5)
            pygame.draw.circle(surf, INK, (fx, fy), 5)
            pygame.draw.circle(surf, (200, 200, 210), (fx, fy), 4)
        # the hatch lid
        if self.state == "hatch" and 8 < self.st < 50:
            surf.fill(INK, (x + 10, y - 82, 26, 4))
            surf.fill((112, 116, 134), (x + 11, y - 81, 24, 2))
        # treads
        pygame.draw.rect(surf, INK, (x - 52, y - 14, 104, 14), border_radius=6)
        pygame.draw.rect(surf, (54, 52, 62), (x - 51, y - 13, 102, 12), border_radius=5)
        for i in range(8):
            wx = x - 44 + i * 12
            pygame.draw.circle(surf, (110, 108, 122), (wx, y - 7), 4)
            a = self.wheel / 4 + i
            surf.fill(INK, (wx + int(math.cos(a) * 3), y - 7 + int(math.sin(a) * 3), 2, 2))
        for i in range(20):
            tx = x - 51 + ((i * 5 - int(self.wheel * 2)) % 102)
            surf.fill((34, 32, 40), (tx, y - 2, 3, 2))
        # the plug on its cable
        px, py = self.plug_pos()
        px, py = int(px - cx), int(py - cy)
        bx, by = x - 50, y - 26
        pts = []
        for k in range(9):
            t = k / 8
            sag = math.sin(t * math.pi) * (10 - self.plug * 8)
            pts.append((int(bx + (px + 8 - bx) * t), int(by + (py - by) * t + sag)))
        pygame.draw.lines(surf, INK, False, pts, 6)
        pygame.draw.lines(surf, (40, 40, 50), False, pts, 4)
        head = pygame.Rect(px - 2, py - 8, 14, 16)
        pygame.draw.rect(surf, INK, head.inflate(2, 2), border_radius=3)
        pygame.draw.rect(surf, (230, 230, 236) if not (self.flash and blink(self.t)) else (255, 255, 255), head,
                         border_radius=3)
        surf.fill((190, 190, 200), (head.x, head.bottom - 4, head.w, 3))
        for k, oy in enumerate((-5, 0, 5)):
            ln = 8 if k != 1 else 6
            surf.fill(INK, (px - ln - 1, py + oy - 2, ln + 2, 4 if k != 1 else 3))
            surf.fill((220, 190, 90), (px - ln, py + oy - 1, ln, 2))
        if self.state == "plug" and self.st < 40 and self.t % 4 < 2:
            pygame.draw.line(surf, (200, 240, 255), (px - 8, py - 5), (px - 9, py + 5), 1)


def self_ground(world, x):
    g = world.level.ground_y(x)
    return g if g is not None else 400




# ================================================================ mission 2: the PARITY CHECKER
class ParityChecker(Boss):
    """A gun car: two guns, EVEN (in its nose, at your height) and ODD (a mortar on the roof: jump or
    lob grenades to reach it), take turns as its parity bit flips. Knock both out and the checker
    itself opens up."""
    name = "PARITY CHECKER"

    def __init__(self, world):
        super().__init__(world, world.cam_x + world.vw + 80, 400, 112, 34, 1, score=12000)
        k = world.diff["hp"]
        self.parts = {"t0": 60 * k, "t1": 60 * k, "core": 90 * k}
        self.max_hp = self.hp = sum(self.parts.values())
        self.final = False
        self.bit = 0
        self.rise = 0.0
        self.aim = [math.pi, math.pi]
        self.recoil = [0, 0]

    def turret_xy(self, i):
        if i == 0:
            return self.x - 58 - 6 * self.rise, self.y - 17
        return self.x + 24, self.y - 36 - 8 * self.rise

    def hitboxes(self):
        if self.state in ("enter", "die"):
            return ()
        out = []
        for i in (0, 1):
            if self.parts["t%d" % i] > 0:
                tx, ty = self.turret_xy(i)
                out.append((pygame.Rect(int(tx - 11), int(ty - 11), 22, 22), "t%d" % i))
        body = pygame.Rect(int(self.x - 56), int(self.y - 34), 112, 34)
        out.append((body, "core" if self.parts["t0"] <= 0 and self.parts["t1"] <= 0 else "armor"))
        return out

    def hurt(self, world, dmg, kind="bullet", src=None, part=None):
        if not self.alive or self.state in ("enter", "die"):
            return False
        self.flash = 3
        if part == "armor":
            if world.rng.random() < 0.3:
                world.event("ting", x=self.x)
            return True
        if part not in self.parts or self.parts[part] <= 0:
            return False
        self.parts[part] -= dmg
        if self.parts[part] <= 0:
            self.parts[part] = 0
            if part != "core":
                tx, ty = self.turret_xy(int(part[1]))
                world.fx.boom(tx, ty, "m", debris=8, col=(70, 72, 90))
                world.event("boom", size="m", x=tx, team=1)
                world.event("phase", x=tx)
        self.hp = sum(self.parts.values())
        if self.parts["core"] <= 0:
            self.alive = False
            self.die(world, kind, src)
        return True

    def enter(self, world):
        if not self.ready(world):
            self.x = world.cam_x + world.vw + 80
            return
        if self.st == 1 or self.x > self.arena - 60:
            self.x = self.arena - 60
        self.rise = min(1.0, self.st / 60)
        if self.st % 10 == 0:
            world.event("tell", x=self.x)
        if self.st > 70:
            self.go("fight")
            self.cool = 40
            world.event("boss_in", name=self.name)

    def fight(self, world):
        self.push_players(world, self.x - 58)
        tgts = self.targets(world)
        alive = [i for i in (0, 1) if self.parts["t%d" % i] > 0]
        for i in (0, 1):
            if self.recoil[i]:
                self.recoil[i] -= 1
            if tgts:
                tx, ty = self.turret_xy(i)
                p = min(tgts, key=lambda t: abs(t.x - tx))
                cx, cy = p.center()
                want = math.atan2(cy - ty, cx - tx)
                self.aim[i] += max(-0.05, min(0.05, ((want - self.aim[i] + math.pi) % (2 * math.pi)) - math.pi))
        flip = 100 if alive else 70
        if self.st % flip == 0:
            self.bit ^= 1
            world.event("tell", x=self.x)
        self.cool -= world.diff["fire"]
        if self.cool > 0 or not tgts:
            return
        if alive:
            i = self.bit if self.bit in alive else alive[0]
            tx, ty = self.turret_xy(i)
            mx, my = tx + math.cos(self.aim[i]) * 12, ty + math.sin(self.aim[i]) * 12
            if i == 0:                      # EVEN: a burst of three
                for k in range(3):
                    world.later(k * 7, lambda w, s=self, x=mx, y=my, a=self.aim[0]: s.alive and enemy_bullet(
                        w, x, y, x + math.cos(a) * 50, y + math.sin(a) * 50, 2.0))
                world.event("eshot", x=tx)
                self.cool = 55 if len(alive) == 2 else 36
            else:                           # ODD: two shells lobbed
                for k, dx in enumerate((-20, 20)):
                    p = tgts[k % len(tgts)]
                    lob(world, mx, my, p.x + dx, self.ground(world, p.x + dx), 60, "eshell")
                world.event("ecannon", x=tx)
                self.cool = 70 if len(alive) == 2 else 46
            self.recoil[i] = 6
            world.fx.muzzle(mx, my, 4)
        else:                               # the checker itself, open: a fan of five and a ground arc
            for k in range(-2, 3):
                a = math.pi + k * 0.22 - 0.25
                enemy_bullet(world, self.x - 20, self.y - 22, self.x - 20 + math.cos(a) * 50,
                             self.y - 22 + math.sin(a) * 50, 1.7, "epop")
            if self.bit:
                world.eshots.append(Shot(self.x - 58, self.y - 4, -1.8 * world.diff["bullet"], 0, 1, "earc", 1, 260,
                                         r=4))
                world.event("arc", x=self.x)
            world.event("eshot", x=self.x)
            self.cool = 60

    def draw(self, surf, world, cx, cy):
        x, y = int(self.x - cx), int(self.y - cy)
        open_ = self.parts["t0"] <= 0 and self.parts["t1"] <= 0
        hit = self.flash and blink(self.t)
        body = (255, 255, 255) if hit else (64, 66, 84)
        pygame.draw.rect(surf, INK, (x - 57, y - 35, 114, 36))
        surf.fill(body, (x - 56, y - 34, 112, 34))
        surf.fill((96, 98, 120), (x - 56, y - 34, 112, 3))
        for k in range(-50, 56, 10):
            surf.fill((84, 86, 104), (x + k, y - 28, 1, 26))
        # the parity display
        disp = pygame.Rect(x - 14, y - 30, 28, 22)
        surf.fill(INK, disp.inflate(2, 2))
        surf.fill((20, 10, 14) if not open_ else (60, 20, 10), disp)
        col = (255, 90, 90) if self.bit else (90, 255, 140)
        if open_:
            col = (255, 200, 80) if (self.t // 4) % 2 else (255, 120, 40)
        font.draw(surf, str(self.bit), x, y - 27, col, 2, "center", outline=None)
        font.draw(surf, "EVEN", x - 34, y - 12, (90, 255, 140) if self.bit == 0 else (60, 70, 70), 1, "center",
                  outline=None, font="tiny")
        font.draw(surf, "ODD", x + 26, y - 12, (255, 90, 90) if self.bit == 1 else (70, 60, 60), 1, "center",
                  outline=None, font="tiny")
        for i in (0, 1):
            tx, ty = self.turret_xy(i)
            tx, ty = int(tx - cx), int(ty - cy)
            if self.parts["t%d" % i] <= 0:
                surf.fill(INK, (tx - 7, ty - 5, 14, 10))
                surf.fill((40, 36, 40), (tx - 6, ty - 4, 12, 8))
                if (self.t // 3 + i) % 4 == 0:
                    world.fx.smoke(tx + cx, ty - 4 + cy, 1, dark=True, vy=-0.6)
                continue
            if i == 1:
                surf.fill(INK, (tx - 3, ty, 6, y - 34 - ty + 1))
            a = self.aim[i]
            rl = 12 - self.recoil[i] // 2
            ex, ey = tx + int(math.cos(a) * rl), ty + int(math.sin(a) * rl)
            pygame.draw.line(surf, INK, (tx, ty), (ex, ey), 6)
            pygame.draw.line(surf, (150, 150, 164), (tx, ty), (ex, ey), 3)
            pygame.draw.circle(surf, INK, (tx, ty), 9)
            pygame.draw.circle(surf, (255, 255, 255) if hit else ((70, 150, 90) if i == 0 else (160, 60, 70)),
                               (tx, ty), 8)
            pygame.draw.circle(surf, (230, 230, 240), (tx - 3, ty - 3), 2)


# ================================================================ mission 2: THE OSCILLATOR
def _crystal(cracked=False):
    s = _surf(100, 44)
    pygame.draw.rect(s, (150, 156, 172), (0, 0, 100, 44), border_radius=20)
    pygame.draw.rect(s, (196, 202, 216), (4, 4, 92, 12), border_radius=8)
    pygame.draw.rect(s, (236, 240, 248), (14, 6, 50, 3), border_radius=2)
    pygame.draw.rect(s, (110, 116, 132), (4, 32, 92, 8), border_radius=6)
    font.draw(s, "133.333", 50, 20, (90, 96, 112), 1, "center", outline=None)
    font.draw(s, "FSB-X1", 50, 28, (110, 116, 132), 1, "center", outline=None, font="tiny")
    if cracked:
        for pts in (((30, 2), (36, 14), (32, 22), (40, 34)), ((70, 40), (64, 28), (70, 20), (62, 10))):
            pygame.draw.lines(s, (40, 30, 50), False, pts, 2)
            pygame.draw.lines(s, (180, 240, 255), False, [(x + 1, y) for x, y in pts], 1)
    return outline(s)


class Oscillator(Boss):
    """THE OSCILLATOR: the locomotive, a quartz crystal the size of a house, ringing at the bus's
    frequency. Sine waves of shot, clock pulses along the deck, and a smokestack full of bombs."""
    name = "THE OSCILLATOR"

    def __init__(self, world):
        super().__init__(world, world.cam_x + world.vw + 120, 400, 104, 64, 460, score=30000)
        self.plan = ["sine", "pulse", "stack", "sine", "pulse"]
        self.freq = 0.09
        self.ring = 0.0

    def hitboxes(self):
        if self.state in ("enter", "die"):
            return ()
        return ((pygame.Rect(int(self.x - 50), int(self.y - 64), 100, 44), "body"),)

    def enter(self, world):
        if not self.ready(world):
            self.x = world.cam_x + world.vw + 120
            return
        home = self.arena - 56
        self.x = max(home, self.x - 1.2)
        if self.st % 8 == 0:
            world.fx.smoke(self.x + 22, self.y - 98, 2, dark=True, vy=-1.0)
        if self.x <= home and self.st > 30:
            self.go("idle")
            self.cool = 40
            world.event("boss_in", name=self.name)
            world.event("engine")

    def phase_two(self, world):
        self.plan = ["sine2", "stack", "pulse", "sine2", "pulse", "stack"]
        self.freq = 0.14
        world.fx.boom(self.x - 10, self.y - 44, "m", debris=10, col=(200, 206, 220))
        world.fx.shake_by(5)

    def fight(self, world):
        self.push_players(world, self.x - 60)
        self.ring += 0.2 if self.phase == 1 else 0.35
        if self.t % (8 if self.phase == 1 else 5) == 0:
            world.fx.smoke(self.x + 22, self.y - 98, 1, dark=self.phase == 2, vy=-1.2)
        st = self.state
        if st == "idle":
            self.cool -= world.diff["fire"]
            if self.cool <= 0:
                self.go(self.plan[self.attack_i % len(self.plan)])
                self.attack_i += 1
                world.event("tell", x=self.x)
        elif st in ("sine", "sine2"):
            n = 16 if st == "sine" else 22
            if self.st % 6 == 0 and self.st <= n * 6:
                for ph in ((0.0,) if st == "sine" else (0.0, math.pi)):
                    s = Shot(self.x - 56, self.y - 40, -1.7 * world.diff["bullet"], 0, 1, "esine", 1, 400, r=3)
                    s.data = {"y0": self.y - 40, "a": 30, "ph": ph, "w": self.freq}
                    world.eshots.append(s)
                if self.st % 18 == 0:
                    world.event("eshot", x=self.x)
            if self.st > n * 6 + 30:
                self.rest(50)
        elif st == "pulse":
            k = 3 if self.phase == 1 else 4
            if self.st % 26 == 10 and self.st < 26 * k:
                world.eshots.append(Shot(self.x - 60, self.y - 4, -2.0 * world.diff["bullet"], 0, 1, "earc", 1, 260,
                                         r=4))
                world.fx.sparks(self.x - 60, self.y - 4, 6, (140, 220, 255), 2)
                world.event("arc", x=self.x)
            if self.st > 26 * k + 10:
                self.rest(50)
        elif st == "stack":
            k = 3 if self.phase == 1 else 5
            if self.st % 20 == 10 and self.st < 20 * k:
                tg = self.targets(world)
                if tg:
                    p = tg[(self.st // 20) % len(tg)]
                    tx = p.x + world.rng.uniform(-30, 30)
                    lob(world, self.x + 22, self.y - 100, tx, self.ground(world, tx), 70, "egrenade")
                    world.fx.smoke(self.x + 22, self.y - 100, 3, dark=True, vy=-1.5)
                    world.event("ecannon", x=self.x)
            if self.st > 20 * k + 20:
                self.rest(60)

    def rest(self, n):
        self.go("idle")
        self.cool = n * (1 if self.phase == 1 else 0.6)

    def draw(self, surf, world, cx, cy):
        x, y = int(self.x - cx), int(self.y - cy)
        hit = self.flash and blink(self.t)
        # chassis, cab and smokestack
        surf.fill(INK, (x - 62, y - 22, 130, 22))
        surf.fill((40, 40, 52), (x - 61, y - 21, 128, 20))
        surf.fill((200, 50, 50), (x - 61, y - 6, 128, 3))
        pygame.draw.polygon(surf, INK, [(x - 62, y - 22), (x - 78, y), (x - 62, y)])
        pygame.draw.polygon(surf, (200, 50, 50), [(x - 63, y - 19), (x - 75, y - 1), (x - 63, y - 1)])
        for k in range(3):
            pygame.draw.line(surf, (120, 30, 30), (x - 64, y - 16 + k * 5), (x - 72 + k * 2, y - 1), 1)
        cab = pygame.Rect(x + 40, y - 84, 34, 62)
        surf.fill(INK, cab.inflate(2, 2))
        surf.fill((60, 60, 80), cab)
        surf.fill((150, 210, 240), (cab.x + 6, cab.y + 8, 20, 14))
        world.rig.draw(surf, cab.x + 16, cab.y + 36, "officer", "idle", self.t // 20, True)
        surf.fill((60, 60, 80), (cab.x, cab.y + 22, cab.w, 40))
        surf.fill((80, 80, 104), (cab.x - 2, cab.y - 3, cab.w + 4, 4))
        stack = pygame.Rect(x + 14, y - 104, 16, 44)
        surf.fill(INK, stack.inflate(2, 2))
        surf.fill((70, 70, 86), stack)
        surf.fill((100, 100, 120), (stack.x - 3, stack.y, stack.w + 6, 5))
        # the crystal, ringing
        img = cached(world, ("xtal", self.phase), lambda: _crystal(self.phase == 2))
        if hit:
            img = cached(world, ("xtal", self.phase, "w"), lambda: whiten(img))
        jx = int(math.sin(self.ring * 3) * (1 if self.phase == 1 else 2))
        surf.blit(img, (x - 52 + jx, y - 66))
        glow = int(80 + 60 * math.sin(self.ring))
        col = (glow, 220, 255) if self.phase == 1 else (255, glow, 120)
        pygame.draw.circle(surf, INK, (x - 56, y - 40), 6)
        pygame.draw.circle(surf, col, (x - 56, y - 40), 5)
        surf.fill((255, 255, 255), (x - 58, y - 42, 2, 2))
        # headlight
        surf.fill((255, 240, 180), (x - 66, y - 18, 4, 4))


BOSSES = {"gunship": Gunship, "juggernaut": Juggernaut, "parity": ParityChecker, "oscillator": Oscillator}
