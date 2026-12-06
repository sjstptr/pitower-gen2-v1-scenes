"""The bosses of missions 3 to 5: the desert's walker and worm, the coast's sub and flagship, and the
General himself.

FIN WALKER         a heatsink on stilts. Walk under it and shoot up; it crouches to blast hot air.
SATA SANDWORM      a cable the length of a street, swimming in the thermal paste. Watch the ripple.
THERMAL SUB        surfaces beside the quay, glowing; missiles, mines and a periscope gun, then dives.
S.S. DIMM          a memory stick of a battleship. Three chips to knock out: gun, launcher, bridge.
THE BLUE SCREEN    GENERAL PROTECTION FAULT's walking monitor: a core dump, a beam, a stomp.
"""
import math

import pygame

from overclock import font
from .bosses import Boss, cached, self_ground, whiten
from .const import INK, blink, scale_rgb
from .enemies import Drone, Trooper, _surf
from .rig import outline
from .weapons import Shot, enemy_bullet, lob

SAND = (220, 176, 120)


def leg(surf, hx, hy, fx, fy, l1, l2, col, bend=1, w=6):
    """A two-bone leg from hip to foot, the knee found by the law of cosines."""
    dx, dy = fx - hx, fy - hy
    d = max(1.0, min(math.hypot(dx, dy), l1 + l2 - 0.5))
    a = math.atan2(dy, dx)
    k = math.acos(max(-1.0, min(1.0, (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d))))
    ka = a - bend * k
    kx, ky = hx + math.cos(ka) * l1, hy + math.sin(ka) * l1
    for (ax, ay), (bx, by) in (((hx, hy), (kx, ky)), ((kx, ky), (fx, fy))):
        pygame.draw.line(surf, INK, (ax, ay), (bx, by), w + 2)
        pygame.draw.line(surf, col, (ax, ay), (bx, by), w)
    pygame.draw.circle(surf, INK, (int(kx), int(ky)), w // 2 + 2)
    pygame.draw.circle(surf, scale_rgb(col, 1.25), (int(kx), int(ky)), w // 2 + 1)
    surf.fill(INK, (int(fx) - w, int(fy) - 3, w * 2 + 1, 4))
    surf.fill(scale_rgb(col, 0.8), (int(fx) - w + 1, int(fy) - 2, w * 2 - 1, 2))


class Toucher:
    """Contact damage with a cooldown per target, so a big body doesn't grind a tank to scrap in a second."""

    def __init__(self):
        self.last = {}

    def hit(self, boss, world, rects, kind="crush", gap=40):
        for t in boss.targets(world):
            if world.t - self.last.get(id(t), -999) < gap:
                continue
            boxes = [r for r, _ in t.hitboxes()]
            if any(r.colliderect(b) for r in rects for b in boxes):
                self.last[id(t)] = world.t
                t.hurt(world, 1 if not hasattr(t, "pilot") else 3, kind, boss)


# ================================================================ mission 3: the FIN WALKER
def _fin_body(hot=False):
    s = _surf(76, 44)
    fin = (230, 150, 110) if hot else (190, 196, 210)
    for k in range(12):                                  # the fins
        x = 3 + k * 6
        h = 26 - abs(k - 5.5) * 1.6
        s.fill(fin, (x, int(30 - h), 4, int(h)))
        s.fill(scale_rgb(fin, 1.15), (x, int(30 - h), 1, int(h)))
        s.fill(scale_rgb(fin, 0.8), (x + 3, int(30 - h), 1, int(h)))
    s.fill((200, 120, 70), (0, 30, 76, 10))                # the copper spreader
    s.fill((236, 160, 100), (0, 30, 76, 2))
    s.fill((150, 84, 50), (0, 38, 76, 2))
    for x in (8, 66):
        s.fill((120, 120, 130), (x - 2, 32, 4, 4))
    pygame.draw.circle(s, INK, (6, 24), 5)                 # the sensor eye, at the front
    pygame.draw.circle(s, (255, 60, 60) if not hot else (255, 200, 80), (6, 24), 4)
    s.fill((255, 255, 255), (4, 22, 2, 2))
    return outline(s)


class FinWalker(Boss):
    """FIN WALKER: a heatsink the size of a house on two long legs. It walks right over you; get under
    and shoot up. It crouches to blast hot air (that's when you can hit it level), flings fins that come
    down like mortar shells, and jumps to stomp."""
    name = "FIN WALKER"

    def __init__(self, world):
        x = world.cam_x + world.vw + 60
        super().__init__(world, x, self_ground(world, x), 70, 40, 220, score=12000)
        self.final = False
        self.facing = -1
        self.dip = 0.0
        self.hop = 0.0
        self.hvy = 0.0
        self.hvx = 0.0
        self.step = 0.0
        self.tx = x
        self.plan = ["fins", "vent", "stomp", "fins", "stomp", "vent"]
        self.touch = Toucher()

    def body_rect(self):
        return pygame.Rect(int(self.x - 36), int(self.y - 82 + self.dip - self.hop), 72, 40)

    def hitboxes(self):
        if self.state in ("enter", "die"):
            return ()
        return ((self.body_rect(), "body"),)

    def rect(self):
        return self.body_rect()

    def enter(self, world):
        if not self.ready(world):
            self.x = world.cam_x + world.vw + 60
            return
        self.walk(world, -0.7)
        if self.x <= self.arena - 70:
            self.go("idle")
            self.cool = 40
            world.event("boss_in", name=self.name)

    def walk(self, world, dx):
        self.x += dx
        self.step += dx * 0.09
        self.y = self.ground(world)

    def phase_two(self, world):
        self.plan = ["vent", "fins", "stomp", "fins", "vent", "stomp"]
        world.fx.boom(self.x, self.y - 70, "m", debris=10, col=(190, 196, 210))
        world.fx.shake_by(4)

    def fight(self, world):
        tgts = self.targets(world)
        near = min(tgts, key=lambda t: abs(t.x - self.x)) if tgts else None
        if near is not None and self.state in ("idle", "fins"):
            self.facing = -1 if near.x < self.x else 1
        lo, hi = world.cam_x + 50, self.arena - 40
        st = self.state
        if st != "vent":
            self.dip = max(0.0, self.dip - 1.0)
        if st == "idle":
            if near is not None:
                self.tx = max(lo, min(hi, near.x + (50 if self.phase == 1 else 20) * -self.facing))
            dx = max(-0.6, min(0.6, (self.tx - self.x) * 0.03))
            self.walk(world, dx)
            self.cool -= world.diff["fire"]
            if self.cool <= 0:
                self.go(self.plan[self.attack_i % len(self.plan)])
                self.attack_i += 1
                world.event("tell", x=self.x)
        elif st == "fins":
            n = 4 if self.phase == 1 else 6
            if self.st % 14 == 8 and self.st < 14 * n and tgts:
                p = tgts[(self.st // 14) % len(tgts)]
                tx = p.x + world.rng.uniform(-36, 36)
                fx = self.x + world.rng.uniform(-24, 24)
                lob(world, fx, self.y - 90 - self.hop, tx, self.ground(world, tx), 56, "eshell")
                world.fx.sparks(fx, self.y - 90, 3, (230, 236, 246), 1.5, up=True)
                world.event("ecannon", x=self.x)
            if self.st > 14 * n + 20:
                self.rest(60)
        elif st == "vent":
            if self.st < 18:
                self.dip = min(24.0, self.dip + 1.4)
            elif self.st < 18 + (40 if self.phase == 1 else 60):
                if self.st % 3 == 0:
                    f = self.facing
                    s = Shot(self.x + f * 38, self.y - 44 + self.dip, f * 2.8 * world.diff["bullet"],
                             world.rng.uniform(-0.25, 0.15), 1, "efire", 1, 46, r=4)
                    world.eshots.append(s)
                if self.st % 12 == 0:
                    world.event("thermal", x=self.x)
            else:
                self.dip = max(0.0, self.dip - 1.2)
                if self.dip <= 0:
                    self.rest(50)
        elif st == "stomp":
            if self.st == 1:
                tx = near.x if near is not None else self.x
                tx = max(lo, min(hi, tx))
                self.hvx = (tx - self.x) / 60
                self.hvy = -4.4
                self.dip = 10
                world.event("hop", x=self.x)
            if self.st < 8:
                self.dip = max(0.0, self.dip - 1)
                return
            self.hop -= self.hvy
            self.hvy += 0.15
            self.x += self.hvx
            self.y = self.ground(world)
            if self.hop <= 0 and self.hvy > 0:
                self.hop = 0.0
                world.fx.shake_by(6)
                for d in (-1, 1):
                    world.eshots.append(Shot(self.x + d * 30, self.y - 4, d * 1.9 * world.diff["bullet"], 0, 1, "earc",
                                             1, 200, r=4))
                    world.fx.debris(self.x + d * 26, self.y - 2, SAND, 2.5)
                world.fx.smoke(self.x, self.y - 4, 4)
                self.touch.hit(self, world, [pygame.Rect(int(self.x - 32), int(self.y - 30), 64, 30)])
                world.event("crash", x=self.x, big=True)
                self.rest(60)
        # walking into its legs is fine; its feet are not
        if self.hop > 0 and self.hvy > 0:
            self.touch.hit(self, world, [self.body_rect()])

    def rest(self, n):
        self.go("idle")
        self.cool = n * (1 if self.phase == 1 else 0.6)

    def draw(self, surf, world, cx, cy):
        x, y = int(self.x - cx), int(self.y - cy)
        by = y - 82 + int(self.dip - self.hop)
        lift = self.hop
        if lift > 3:
            w = int(70 - min(40, lift * 0.4))
            pygame.draw.ellipse(surf, (170, 128, 86), (x - w // 2, y - 3, w, 6))
        for k, off in ((0, -20), (1, 20)):                    # legs: back one darker
            ph = self.step + k * math.pi
            fx = x + off + int(math.sin(ph) * 10)
            fy = y - int(max(0.0, math.cos(ph)) * 6 * (1 if self.state == "idle" else 0)) - int(lift * 0.6)
            col = (120, 126, 140) if k == 0 else (150, 156, 170)
            leg(surf, x + off * 0.6, by + 40, fx, fy, 26, 26, col, bend=self.facing, w=5)
        s = cached(world, ("finw", self.phase), lambda: _fin_body(self.phase == 2))
        if self.facing > 0:
            s = cached(world, ("finw", self.phase, "f"), lambda: pygame.transform.flip(s, True, False))
        self.draw_sprite(surf, world, ("finw", self.phase, self.facing), s, x - 38, by - 2)
        if self.state == "vent" and 18 <= self.st:
            f = self.facing
            vx = x + f * 38
            for i in range(3):
                surf.fill((255, 200, 120), (vx - (4 if f > 0 else 0), by + 30 + i * 3, 4, 2))
        if self.phase == 2 and self.t % 5 == 0:
            world.fx.smoke(self.x + world.rng.uniform(-30, 30), by + cy - 2, 1, vy=-0.8)


# ================================================================ mission 3: the SATA SANDWORM
N_SEG, GAP, STEP = 16, 4, 3.0      # segments, path points between them, px between points


def _sata_head():
    s = _surf(26, 18)
    s.fill((200, 40, 50), (0, 6, 8, 6))                      # strain relief, back end
    s.fill((240, 90, 90), (0, 6, 8, 1))
    s.fill((40, 40, 48), (6, 1, 16, 16))                     # the connector body
    s.fill((70, 70, 82), (6, 1, 16, 2))
    s.fill((220, 50, 60), (10, 5, 8, 2))                     # the L-shaped key
    s.fill((220, 50, 60), (16, 5, 2, 8))
    for yy in range(3, 16, 2):                               # contacts at the business end
        s.fill((230, 190, 80), (22, yy, 4, 1))
    s.fill((255, 255, 255), (12, 10, 3, 3))                  # an eye, because it's a worm
    s.fill(INK, (13, 11, 2, 2))
    return outline(s)


class Sandworm(Boss):
    """SATA SANDWORM: a red cable as long as a street, swimming in the paste. A ripple hunts you down,
    stops, rumbles, and then the connector comes straight up out of the sand. Get clear and shoot the
    head; the cable shrugs off most of it. It also rears up at the back to spit packets."""
    name = "SATA SANDWORM"

    def __init__(self, world):
        x = world.cam_x + world.vw + 40
        gy = self_ground(world, x)
        super().__init__(world, x, gy + 40, 22, 18, 360, score=30000)
        self.gy = gy
        self.path = [(x, gy + 40)] * (N_SEG * GAP + 2)
        self.hvx = self.hvy = 0.0
        self.rx = x                     # the ripple
        self.wait = 0
        self.plan = ["burst", "rear", "burst", "burst", "rear"]
        self.touch = Toucher()
        self.volleys = 0
        self.above = False
        self.boom_i = 0
        self.dead_from = 0
        self.sway = 0.0                 # rearing: how far the top of the column leans
        self.bob = 0.0
        self.reared = False

    # ---- body
    def seg(self, i):
        """Segment i (0 is just behind the head): a point the head passed, leaning with the sway."""
        k = len(self.path) - 1 - (i + 1) * GAP
        x, y = self.path[max(0, k)]
        if self.sway or self.bob:
            w = max(0.0, 1.0 - (i + 1) / 9.0)
            return x + self.sway * w, y + self.bob * w
        return x, y

    def seg_r(self, i):
        return 7 - (i * 3) // N_SEG

    def head_up(self):
        return self.y < self.gy - 2

    def hitboxes(self):
        if self.state in ("enter", "die"):
            return ()
        out = []
        if self.head_up():
            out.append((pygame.Rect(int(self.x - 11), int(self.y - 9), 22, 18), "head"))
        for i in range(1, N_SEG, 2):
            sx, sy = self.seg(i)
            if sy < self.gy - 3:
                r = self.seg_r(i)
                out.append((pygame.Rect(int(sx - r), int(sy - r), r * 2, r * 2), "seg"))
        return out

    def armour(self, part):
        return 1.0 if part == "head" else 0.5

    def rect(self):
        return pygame.Rect(int(self.x - 11), int(self.y - 9), 22, 18)

    def center(self):
        return self.x, self.y

    def move_head(self, world, nx, ny):
        was = self.y < self.gy
        self.x, self.y = nx, ny
        lx, ly = self.path[-1]
        d = math.hypot(nx - lx, ny - ly)
        while d >= STEP:                                     # lay down path points evenly, however fast it goes
            lx += (nx - lx) * STEP / d
            ly += (ny - ly) * STEP / d
            self.path.append((lx, ly))
            d -= STEP
        if len(self.path) > N_SEG * GAP + 2:
            del self.path[:len(self.path) - (N_SEG * GAP + 2)]
        now = self.y < self.gy
        if was != now:                                       # breaking the surface
            for _ in range(10):
                world.fx.debris(self.x + world.rng.uniform(-8, 8), self.gy - 2, SAND, 3.0)
            world.fx.smoke(self.x, self.gy - 4, 3)
            world.fx.shake_by(3 if now else 2)
            world.event("crash", x=self.x, big=now)

    # ---- the fight
    def enter(self, world):
        if not self.ready(world):
            self.move_head(world, world.cam_x + world.vw + 40, self.gy + 40)
            return
        self.go("rear")
        self.volleys = 0
        world.event("boss_in", name=self.name)

    def phase_two(self, world):
        self.plan = ["burst2", "rear", "burst2", "burst"]
        world.fx.shake_by(4)

    def fight(self, world):
        tgts = self.targets(world)
        lo, hi = world.cam_x + 30, self.arena - 30
        st = self.state
        if st == "idle":
            # under the sand between attacks, drifting to the middle
            mx = (lo + hi) / 2
            self.move_head(world, self.x + max(-1.2, min(1.2, (mx - self.x) * 0.05)), self.gy + 40)
            self.cool -= world.diff["fire"]
            if self.cool <= 0:
                nxt = self.plan[self.attack_i % len(self.plan)]
                self.attack_i += 1
                self.go(nxt)
                self.rx = self.x
                self.volleys = 0
                self.reared = False
        elif st in ("burst", "burst2"):
            self.burst(world, tgts, lo, hi, again=st == "burst2")
        elif st == "rear":
            self.rear(world, tgts, hi)
        if self.head_up() or any(self.seg(i)[1] < self.gy - 3 for i in range(0, N_SEG, 3)):
            rects = [pygame.Rect(int(self.x - 10), int(self.y - 8), 20, 16)]
            for i in range(0, N_SEG, 2):
                sx, sy = self.seg(i)
                if sy < self.gy - 3:
                    r = self.seg_r(i)
                    rects.append(pygame.Rect(int(sx - r + 2), int(sy - r + 2), r * 2 - 4, r * 2 - 4))
            self.touch.hit(self, world, rects)

    def burst(self, world, tgts, lo, hi, again=False):
        """Hunt with the ripple, stop, rumble, come up underneath, arc over and dive."""
        if self.st == 1:
            self.wait = 0
            self.hvy = 0.0
        if self.hvy == 0.0:
            # the hunt
            p = min(tgts, key=lambda t: abs(t.x - self.rx)) if tgts else None
            tx = max(lo, min(hi, p.x if p is not None else self.rx))
            if self.wait == 0:
                self.rx += max(-1.7, min(1.7, tx - self.rx))
                if abs(tx - self.rx) < 3 or self.st > 140:
                    self.wait = 1
            else:
                self.wait += 1
                if self.wait % 6 == 0:
                    world.fx.shake_by(1)
            self.move_head(world, self.rx, self.gy + 40)
            if self.st % 4 == 0:
                world.fx.debris(self.rx + world.rng.uniform(-6, 6), self.gy - 1, SAND, 1.6)
            if self.st % 24 == 0:
                world.event("tell", x=self.rx)
            if self.wait > (30 if self.phase == 1 else 20):
                d = 1 if self.rx < (lo + hi) / 2 else -1
                self.hvx = d * (0.9 if self.phase == 1 else 1.2)
                self.hvy = -6.2
                world.event("roar", x=self.rx)
            return
        # the leap
        self.hvy += 0.15
        self.move_head(world, self.x + self.hvx, self.y + self.hvy)
        if self.phase == 2 and self.hvy > -1 and self.hvy < -0.85 and tgts:
            for t in tgts[:2]:
                tx, ty = t.center()
                enemy_bullet(world, self.x, self.y, tx, ty, 1.7, "epop")
        if self.y > self.gy + 40 and self.hvy > 0:
            self.hvy = 0.0
            if again:
                self.go("burst")
                self.st = 1
                self.rx = self.x
            else:
                self.rest(70)

    def rear(self, world, tgts, hi):
        """Up at the back of the arena, swaying, spitting volleys; then back down."""
        hx = hi - 30
        up = self.gy - 110
        if self.volleys < (3 if self.phase == 1 else 5):
            if not self.reared:
                nx = self.x + max(-2.0, min(2.0, hx - self.x))
                self.move_head(world, nx, max(up, self.y - 2.6))
                self.reared = self.y <= up + 1
                return
            # swaying at the top of the column: the head leans, the body bends to follow
            self.sway = math.sin(self.st / 18) * 16
            self.bob = math.cos(self.st / 13) * 5
            px, py = self.path[-1]
            self.x, self.y = px + self.sway, py + self.bob
            if self.st % 50 == 25 and tgts:
                p = tgts[self.volleys % len(tgts)]
                tx, ty = p.center()
                if self.volleys % 2 == 0:
                    base = math.atan2(ty - self.y, tx - self.x)
                    for k in range(-2, 3):
                        a = base + k * 0.18
                        enemy_bullet(world, self.x - 8, self.y, self.x - 8 + math.cos(a) * 50,
                                     self.y + math.sin(a) * 50, 1.7, "ebullet")
                    world.event("eshot", x=self.x)
                else:
                    for k in range(3):
                        ax = tx + (k - 1) * 30
                        lob(world, self.x - 8, self.y - 4, ax, self.gy, 50 + k * 6, "egrenade")
                    world.event("ethrow", x=self.x)
                self.volleys += 1
        else:
            if self.sway or self.bob:
                self.sway *= 0.85
                self.bob *= 0.85
                px, py = self.path[-1]
                self.x, self.y = px + self.sway, py + self.bob
                if abs(self.sway) < 0.5 and abs(self.bob) < 0.5:
                    self.sway = self.bob = 0.0
                    self.x, self.y = px, py
                return
            self.move_head(world, self.x - 0.4, self.y + 2.4)
            if self.y > self.gy + 40:
                self.rest(50)

    def rest(self, n):
        self.go("idle")
        self.cool = n * (1 if self.phase == 1 else 0.6)

    def tick_die(self, world):
        # the cable goes off like a string of firecrackers, head first
        if self.st % 5 == 0 and self.boom_i <= N_SEG:
            if self.boom_i == 0:
                px, py = self.x, self.y
            else:
                px, py = self.seg(self.boom_i - 1)
            if py < self.gy:
                world.fx.boom(px, py, "m" if self.boom_i % 3 else "l", debris=3, col=(200, 40, 50))
                world.event("boom", size="m", x=px, team=1)
            self.dead_from = self.boom_i
            self.boom_i += 1
        if self.st == 5 * (N_SEG + 2):
            world.fx.shake_by(8)
            world.fx.screen_flash(6)
        if self.st >= 5 * (N_SEG + 2) + 30:
            self.gone = True
            self.finish(world)

    def draw(self, surf, world, cx, cy):
        hit = self.flash and blink(self.t)
        gy = int(self.gy - cy)
        for i in range(N_SEG - 1, -1, -1):
            if self.state == "die" and i < self.dead_from - 1:
                continue
            sx, sy = self.seg(i)
            if sy > self.gy + 2:
                continue
            r = self.seg_r(i)
            x, y = int(sx - cx), int(sy - cy)
            pygame.draw.circle(surf, INK, (x, y), r + 1)
            pygame.draw.circle(surf, (255, 255, 255) if hit else (196, 36, 46), (x, y), r)
            pygame.draw.circle(surf, (236, 84, 84), (x - r // 3, y - r // 3), max(1, r // 3))
            if i % 2 == 0:
                surf.fill((140, 20, 30), (x - 1, y - r + 1, 2, r * 2 - 2))
            if sy > self.gy - r:                              # sand piled where it goes in
                surf.fill(SAND, (x - r - 2, gy - 2, r * 2 + 5, 3))
        # the far end of the cable has a connector too
        tx, ty = self.seg(N_SEG - 1)
        if ty < self.gy - 2 and not (self.state == "die" and self.dead_from >= N_SEG):
            ax, ay = self.seg(N_SEG - 3)
            q = int(round(math.degrees(math.atan2(ty - ay, tx - ax)) / 15)) * 15 % 360
            key = ("sata_t", q)
            img = world.cache.get(key)
            if img is None:
                base = _sata_head()
                base = pygame.transform.scale(base, (base.get_width() * 2 // 3, base.get_height() * 2 // 3))
                img = world.cache[key] = pygame.transform.rotate(base, -q)
            surf.blit(img, (int(tx - cx) - img.get_width() // 2, int(ty - cy) - img.get_height() // 2))
        if self.state == "die" and self.dead_from > 0:
            return
        if self.y < self.gy + 6:
            if len(self.path) > 3:
                px, py = self.path[-4]
                ang = math.degrees(math.atan2(self.y - py, self.x - px))
            else:
                ang = -90
            q = int(round(ang / 15)) * 15 % 360
            key = ("sata", q, bool(hit))
            img = world.cache.get(key)
            if img is None:
                base = _sata_head()
                if hit:
                    base = whiten(base)
                img = world.cache[key] = pygame.transform.rotate(base, -q)
            x, y = int(self.x - cx), int(self.y - cy)
            surf.blit(img, (x - img.get_width() // 2, y - img.get_height() // 2))
        if self.state in ("burst", "burst2") and self.hvy == 0.0:      # the ripple
            x = int(self.rx - cx)
            k = (self.t // 3) % 3
            for i in range(3):
                w = 8 + i * 6 + k * 2
                surf.fill(scale_rgb(SAND, 1.1 - i * 0.08), (x - w, gy - 1 - (2 if i == 0 else 0), w * 2, 2))


# ================================================================ mission 4: the THERMAL SUB
class ThermalSub(Boss):
    """THERMAL SUB: comes up glowing beside the end of the quay. A periscope gun, homing missiles out of
    its deck hatches, mines lobbed onto the quay; then it dives and comes up somewhere else."""
    name = "THERMAL SUB"

    def __init__(self, world):
        self.water = world.level.water or 404
        x = world.cam_x + world.vw + 60
        super().__init__(world, x, self.water + 2, 100, 34, 280, score=12000)
        self.final = False
        self.sink = 1.0
        self.home = None
        self.tx = x
        self.plan = ["gun", "missiles", "gun", "mines", "dive"]
        self.glow = 0.0

    def ry(self):
        return self.water + self.sink * 46

    def hitboxes(self):
        if self.state in ("enter", "die") or self.sink > 0.4:
            return ()
        y = self.ry()
        return ((pygame.Rect(int(self.x - 8), int(y - 31), 26, 28), "sail"),
                (pygame.Rect(int(self.x - 50), int(y - 9), 100, 10), "hull"))

    def armour(self, part):
        return 0.6 if part == "hull" else 1.0

    def enter(self, world):
        if not self.ready(world):
            self.x = world.cam_x + world.vw + 60
            return
        if self.home is None:
            self.home = self.arena - 70
            self.x = self.home
            world.event("suck", x=self.x)
        self.sink = max(0.0, 1.0 - self.st / 70)
        if self.st % 5 == 0:
            world.splash(self.x + world.rng.uniform(-40, 40), self.water)
        if self.sink <= 0:
            self.go("idle")
            self.cool = 40
            world.event("boss_in", name=self.name)

    def phase_two(self, world):
        self.plan = ["missiles", "gun", "dive", "mines", "missiles", "dive"]
        world.fx.boom(self.x + 10, self.ry() - 20, "m", debris=8, col=(60, 70, 80))

    def fight(self, world):
        self.push_players(world, self.x - 56)
        self.glow += 0.08 if self.phase == 1 else 0.16
        tgts = self.targets(world)
        y = self.ry()
        if self.sink < 0.3 and self.t % (14 if self.phase == 1 else 8) == 0:
            world.fx.smoke(self.x + 30 + world.rng.uniform(-6, 6), y - 6, 1, vy=-0.9)
        st = self.state
        if st == "idle":
            self.cool -= world.diff["fire"]
            if self.cool <= 0:
                self.go(self.plan[self.attack_i % len(self.plan)])
                self.attack_i += 1
                world.event("tell", x=self.x)
        elif st == "gun":
            n = 4 if self.phase == 1 else 6
            if self.st % 10 == 5 and self.st < 10 * n and tgts:
                p = min(tgts, key=lambda t: abs(t.x - self.x))
                tx, ty = p.center()
                enemy_bullet(world, self.x + 4, y - 40, tx, ty, 2.1)
                world.fx.muzzle(self.x + 2, y - 40, 3)
                world.event("eshot", x=self.x)
            if self.st > 10 * n + 20:
                self.rest(50)
        elif st == "missiles":
            n = 2 if self.phase == 1 else 3
            if self.st % 22 == 10 and self.st < 22 * n:
                s = Shot(self.x + 30, y - 10, -0.6, -2.6, 1, "emissile", 1, 220, r=3)
                s.data = {"from": self}
                world.eshots.append(s)
                world.fx.smoke(self.x + 30, y - 10, 3, vy=-1.0)
                world.event("ebazooka", x=self.x)
            if self.st > 22 * n + 30:
                self.rest(60)
        elif st == "mines":
            n = 2 if self.phase == 1 else 3
            if self.st % 24 == 10 and self.st < 24 * n and tgts:
                p = tgts[(self.st // 24) % len(tgts)]
                tx = p.x + world.rng.uniform(-24, 24)
                g = world.level.ground_y(tx)
                lob(world, self.x + 20, y - 14, tx, g if g is not None else self.water, 60, "ebomb")
                world.event("ethrow", x=self.x)
            if self.st > 24 * n + 30:
                self.rest(50)
        elif st == "dive":
            if self.st == 1:
                lo = self.home - 10
                self.tx = lo if self.x > lo + 5 else self.home + 14
                world.event("suck", x=self.x)
            if self.st <= 40:
                self.sink = self.st / 40
                if self.st % 6 == 0:
                    world.splash(self.x + world.rng.uniform(-40, 40), self.water)
            elif self.st <= 100:
                self.x += (self.tx - self.x) * 0.06
            elif self.st <= 140:
                self.sink = max(0.0, 1 - (self.st - 100) / 40)
                if self.st % 6 == 0:
                    world.splash(self.x + world.rng.uniform(-40, 40), self.water)
            else:
                self.sink = 0.0
                self.rest(40)

    def rest(self, n):
        self.go("idle")
        self.cool = n * (1 if self.phase == 1 else 0.6)

    def tick_die(self, world):
        super().tick_die(world)
        if self.st > 60:
            self.sink = min(1.4, self.sink + 0.012)

    def draw(self, surf, world, cx, cy):
        x, y = int(self.x - cx), int(self.ry() - cy)
        hit = self.flash and blink(self.t)
        hull = (255, 255, 255) if hit else (70, 76, 92)
        pygame.draw.ellipse(surf, INK, (x - 57, y - 11, 114, 30))
        pygame.draw.ellipse(surf, hull, (x - 56, y - 10, 112, 28))
        pygame.draw.ellipse(surf, scale_rgb(hull, 1.3), (x - 46, y - 9, 80, 6))
        g = int(150 + 80 * math.sin(self.glow))
        glow = (255, g, 60)
        for k in range(5):                                    # thermal pads glowing along the hull
            surf.fill(glow, (x - 40 + k * 16, y - 3, 10, 3))
        sail = pygame.Rect(x - 7, y - 30, 26, 24)
        surf.fill(INK, sail.inflate(2, 2))
        surf.fill(hull, sail)
        surf.fill(scale_rgb(hull, 1.3), (sail.x, sail.y, sail.w, 2))
        for k in range(3):
            surf.fill(glow, (sail.x + 4, sail.y + 6 + k * 5, sail.w - 8, 2))
        surf.fill(INK, (x + 2, y - 42, 4, 13))                # periscope gun
        surf.fill((150, 150, 164), (x + 3, y - 41, 2, 11))
        surf.fill(INK, (x - 3, y - 43, 10, 4))
        surf.fill((150, 150, 164), (x - 2, y - 42, 8, 2))
        for hx in (x + 24, x + 34):                           # missile hatches
            open_ = self.state == "missiles" and self.st < 80
            surf.fill(INK, (hx - 4, y - 12, 8, 3 if not open_ else 2))
            if open_:
                surf.fill((255, 120, 60), (hx - 3, y - 11, 6, 1))
        font.draw(surf, "TS-1", x - 30, y - 1, (190, 196, 210), 1, "center", outline=None, font="tiny")


# ================================================================ mission 4: the S.S. DIMM
class DimmShip(Boss):
    """S.S. DIMM: the BLOAT flagship, a memory stick riding low in the coolant with chips for decks. A
    twin gun on the fore chip, a missile chip aft, and the bridge, armoured until both are gone."""
    name = "S.S. DIMM"

    def __init__(self, world):
        self.water = world.level.water or 404
        x = world.cam_x + world.vw + 100
        super().__init__(world, x, self.water + 4, 170, 62, 1, score=30000)
        k = world.diff["hp"]
        self.parts = {"fore": 80 * k, "aft": 80 * k, "bridge": 150 * k}
        self.max_hp = self.hp = sum(self.parts.values())
        self.home = None
        self.aim = math.pi
        self.which = 0
        self.bob = 0.0

    def part_rect(self, part):
        x, y = self.x, self.y + self.bob
        if part == "fore":
            return pygame.Rect(int(x - 66), int(y - 40), 28, 22)
        if part == "aft":
            return pygame.Rect(int(x + 40), int(y - 42), 30, 24)
        return pygame.Rect(int(x - 14), int(y - 62), 36, 44)

    def hitboxes(self):
        if self.state in ("enter", "die"):
            return ()
        out = []
        for part in ("fore", "aft", "bridge"):
            if self.parts[part] > 0:
                out.append((self.part_rect(part), part))
        return out

    def hurt(self, world, dmg, kind="bullet", src=None, part=None):
        if not self.alive or self.state in ("enter", "die"):
            return False
        if part not in self.parts or self.parts[part] <= 0:
            return False
        self.flash = 3
        if part == "bridge" and (self.parts["fore"] > 0 or self.parts["aft"] > 0):
            dmg *= 0.35
            if world.rng.random() < 0.15:
                world.event("ting", x=self.x)
        self.parts[part] -= dmg
        if self.parts[part] <= 0:
            self.parts[part] = 0
            r = self.part_rect(part)
            world.fx.boom(r.centerx, r.centery, "l", debris=10, col=(30, 30, 36))
            world.event("boom", size="l", x=r.centerx, team=1)
            world.event("phase", x=r.centerx)
            world.fx.shake_by(4)
            if self.phase == 1:
                self.phase = 2
        self.hp = sum(self.parts.values())
        if self.parts["bridge"] <= 0:
            self.alive = False
            self.die(world, kind, src)
        return True

    def enter(self, world):
        if not self.ready(world):
            self.x = world.cam_x + world.vw + 100
            return
        if self.home is None:
            self.home = self.arena - 92
            world.event("engine")
        self.x = max(self.home, self.x - 0.9)
        if self.st % 4 == 0:
            world.fx.part(self.x + 86, self.water - 1, 1.2, -0.4, 18, "spark", (210, 250, 255), 2)
        if self.x <= self.home:
            self.go("idle")
            self.cool = 40
            world.event("boss_in", name=self.name)

    def fight(self, world):
        self.bob = math.sin(self.t / 30) * 1.5
        tgts = self.targets(world)
        hull = pygame.Rect(int(self.x - 86), int(self.y - 22), 172, 26)
        for t in tgts:
            if hull.collidepoint(t.x, t.y - 2):
                t.y = hull.top - 1
        if tgts:
            fx, fy = self.x - 52, self.y - 44
            p = min(tgts, key=lambda t: abs(t.x - fx))
            cx_, cy_ = p.center()
            want = math.atan2(cy_ - fy, cx_ - fx)
            self.aim += max(-0.05, min(0.05, ((want - self.aim + math.pi) % (2 * math.pi)) - math.pi))
        st = self.state
        if st == "idle":
            self.cool -= world.diff["fire"]
            if self.cool <= 0 and tgts:
                live = [p for p in ("fore", "aft", "bridge") if self.parts[p] > 0]
                part = live[self.which % len(live)]
                self.which += 1
                self.go(part)
                world.event("tell", x=self.x)
        elif st == "fore":
            if self.st in (6, 14, 22) or (self.phase == 2 and self.st in (30, 38)):
                fx, fy = self.x - 52 + math.cos(self.aim) * 12, self.y - 44 + math.sin(self.aim) * 12
                for d in (-2, 2):
                    enemy_bullet(world, fx, fy + d, fx + math.cos(self.aim) * 50, fy + d + math.sin(self.aim) * 50, 2.1)
                world.fx.muzzle(fx, fy, 3)
                world.event("eshot", x=self.x)
            if self.st == 50:
                for k in range(4):
                    a = -math.pi * (0.6 + k * 0.1)
                    enemy_bullet(world, self.x - 52, self.y - 48, self.x - 52 + math.cos(a) * 50,
                                 self.y - 48 + math.sin(a) * 50, 1.6, "epop")
                world.event("eshot", x=self.x)
            if self.st > 60:
                self.rest(40)
        elif st == "aft":
            n = 2 if self.phase == 1 else 3
            if self.st % 20 == 8 and self.st < 20 * n:
                s = Shot(self.x + 56, self.y - 44, -0.8, -2.4, 1, "emissile", 1, 240, r=3)
                s.data = {"from": self}
                world.eshots.append(s)
                world.fx.smoke(self.x + 56, self.y - 44, 3, vy=-1.0)
                world.event("ebazooka", x=self.x)
            if self.st > 20 * n + 20:
                self.rest(50)
        elif st == "bridge":
            drones = sum(1 for e in world.enemies if isinstance(e, Drone) and e.alive)
            if self.st == 10:
                if drones < 2 and self.attack_i % 2 == 0:
                    for k in range(2):
                        world.add_enemy(Drone(self.x + 4, self.y - 66 - k * 10, k * 1.7))
                    world.event("hop", x=self.x)
                else:
                    tg = tgts[0] if tgts else None
                    if tg is not None:
                        tx, ty = tg.center()
                        base = math.atan2(ty - (self.y - 54), tx - self.x)
                        for k in range(-3, 4):
                            a = base + k * 0.14
                            enemy_bullet(world, self.x, self.y - 54, self.x + math.cos(a) * 50,
                                         self.y - 54 + math.sin(a) * 50, 1.6, "epop")
                        world.event("eshot", x=self.x)
                self.attack_i += 1
            if self.st > 40:
                self.rest(50)

    def rest(self, n):
        self.go("idle")
        live = sum(1 for p in self.parts.values() if p > 0)
        self.cool = n * (1.0 if live == 3 else 0.75 if live == 2 else 0.55)

    def tick_die(self, world):
        super().tick_die(world)
        if self.st > 50:
            self.y += 0.3

    def draw(self, surf, world, cx, cy):
        x, y = int(self.x - cx), int(self.y + self.bob - cy)
        hit = self.flash and blink(self.t)
        pcb = (255, 255, 255) if hit else (30, 110, 60)
        # the hull: a memory stick on its side, gold fingers at the waterline
        pygame.draw.polygon(surf, INK, [(x - 92, y - 23), (x + 87, y - 23), (x + 87, y + 5), (x - 78, y + 5)])
        pygame.draw.polygon(surf, pcb, [(x - 90, y - 22), (x + 86, y - 22), (x + 86, y + 4), (x - 77, y + 4)])
        surf.fill(scale_rgb(pcb, 1.3), (x - 88, y - 22, 174, 2))
        for k in range(-72, 84, 4):
            surf.fill((230, 190, 80), (x + k, y - 2, 3, 5))
        surf.fill(INK, (x + 6, y - 2, 4, 6))                   # the key notch
        for k in range(-80, 80, 12):                           # traces
            surf.fill(scale_rgb(pcb, 0.8), (x + k, y - 16, 8, 1))
        font.draw(surf, "S.S. DIMM", x - 30, y - 15, (220, 240, 220), 1, "center", outline=None, font="tiny")
        chip = (34, 34, 42)

        def chip_at(r, label=None):
            surf.fill(INK, r.inflate(2, 2))
            surf.fill(chip if not hit else (255, 255, 255), r)
            surf.fill((60, 60, 72), (r.x, r.y, r.w, 2))
            for xx in range(r.x + 2, r.right - 2, 4):
                surf.fill((170, 170, 180), (xx, r.bottom, 2, 2))
            if label:
                font.draw(surf, label, r.centerx, r.centery - 2, (150, 150, 160), 1, "center", outline=None,
                          font="tiny")

        for part in ("aft", "fore", "bridge"):
            r = self.part_rect(part).move(-cx, int(-cy))
            if self.parts[part] <= 0:
                surf.fill(INK, (r.x + 2, r.bottom - 8, r.w - 4, 8))
                surf.fill((50, 40, 40), (r.x + 3, r.bottom - 7, r.w - 6, 6))
                if (self.t // 3) % 3 == 0:
                    world.fx.smoke(r.centerx + cx, r.bottom - 8 + cy, 1, dark=True, vy=-0.8)
                continue
            if part == "fore":
                chip_at(pygame.Rect(r.x, r.y + 10, r.w, 12), "ECC")
                tx, ty = r.centerx, r.y + 6
                a = self.aim
                for d in (-2, 2):
                    ex, ey = tx + int(math.cos(a) * 14), ty + d + int(math.sin(a) * 14)
                    pygame.draw.line(surf, INK, (tx, ty + d), (ex, ey), 4)
                    pygame.draw.line(surf, (150, 150, 164), (tx, ty + d), (ex, ey), 2)
                pygame.draw.circle(surf, INK, (tx, ty), 7)
                pygame.draw.circle(surf, (255, 255, 255) if hit else (90, 96, 112), (tx, ty), 6)
            elif part == "aft":
                chip_at(pygame.Rect(r.x, r.y + 12, r.w, 12), "DDR")
                box = pygame.Rect(r.x + 6, r.y + 2, 18, 10)
                surf.fill(INK, box.inflate(2, 2))
                surf.fill((90, 96, 112) if not hit else (255, 255, 255), box)
                for k in range(3):
                    pygame.draw.circle(surf, INK, (box.x + 3 + k * 6, box.y + 5), 2)
            else:
                chip_at(pygame.Rect(r.x, r.y + 20, r.w, 24), "SPD")
                tower = pygame.Rect(r.x + 6, r.y + 4, r.w - 12, 16)
                surf.fill(INK, tower.inflate(2, 2))
                surf.fill((70, 70, 84) if not hit else (255, 255, 255), tower)
                surf.fill((150, 210, 240), (tower.x + 3, tower.y + 3, tower.w - 6, 5))
                surf.fill(INK, (tower.centerx, r.y - 10, 1, 14))      # mast and pennant
                flag = (self.t // 8) % 2
                pygame.draw.polygon(surf, (150, 110, 200), [(tower.centerx + 1, r.y - 10),
                                                            (tower.centerx + 9 - flag, r.y - 8 + flag),
                                                            (tower.centerx + 1, r.y - 5)])


# ================================================================ mission 5: THE BLUE SCREEN
def _blue_body():
    s = _surf(96, 84)
    bez = (52, 56, 74)
    pygame.draw.rect(s, bez, (0, 0, 96, 80), border_radius=6)
    pygame.draw.rect(s, (80, 84, 104), (0, 0, 96, 3), border_radius=3)
    s.fill((36, 38, 52), (4, 74, 88, 6))
    s.fill((20, 60, 190), (6, 6, 84, 64))                 # the screen
    s.fill((255, 214, 60), (80, 74, 4, 3))                # power light
    for k in range(5):
        s.fill((70, 74, 94), (10 + k * 6, 75, 4, 2))
    return outline(s)


def _hexdump():
    s = pygame.Surface((80, 120), pygame.SRCALPHA)
    vals = "0123456789ABCDEF"
    seed = 7
    for row in range(20):
        line = ""
        for k in range(10):
            seed = (seed * 1103515245 + 12345) & 0x7fffffff
            line += vals[seed % 16]
            if k % 2 == 1:
                line += " "
        font.draw(s, line, 0, row * 6, (140, 180, 255), 1, outline=None, font="tiny")
    return s


class BlueScreen(Boss):
    """THE BLUE SCREEN: GENERAL PROTECTION FAULT's walking monitor, the General up top in the dome. It
    dumps its core (a rain of hex), fires a beam at head height (jump it), stomps, calls in troops,
    and once it's hurt it starts firing missiles from its shoulders too."""
    name = "GENERAL PROTECTION FAULT"

    def __init__(self, world):
        x = world.cam_x + world.vw + 70
        super().__init__(world, x, self_ground(world, x), 90, 80, 700, score=50000)
        self.facing = -1
        self.hop = 0.0
        self.hvx = self.hvy = 0.0
        self.step = 0.0
        self.tx = x
        self.plan = ["dump", "beam", "stomp", "troops", "beam", "dump", "stomp"]
        self.touch = Toucher()
        self.scroll = 0.0
        self.pod = None

    def body_rect(self):
        return pygame.Rect(int(self.x - 46), int(self.y - 88 - self.hop), 92, 80)

    def hitboxes(self):
        if self.state in ("enter", "die"):
            return ()
        dome = pygame.Rect(int(self.x - 10), int(self.y - 106 - self.hop), 20, 18)
        return ((self.body_rect(), "body"), (dome, "dome"))

    def armour(self, part):
        return 1.5 if part == "dome" else 1.0

    def rect(self):
        return self.body_rect()

    def enter(self, world):
        if not self.ready(world):
            self.x = world.cam_x + world.vw + 70
            return
        self.x -= 0.7
        self.step += 0.07
        if int(self.step / math.pi) != int((self.step - 0.07) / math.pi):
            world.fx.shake_by(2)
            world.event("crash", x=self.x, big=False)
        if self.x <= self.arena - 64:
            self.go("idle")
            self.cool = 50
            world.event("boss_in", name=self.name)

    def phase_two(self, world):
        self.plan = ["missiles", "beam", "dump", "stomp", "missiles", "troops", "beam", "stomp"]
        world.fx.boom(self.x, self.y - 50, "l", debris=12, col=(52, 56, 74))
        world.fx.screen_flash(5, (60, 90, 255))
        world.fx.shake_by(6)

    def fight(self, world):
        tgts = self.targets(world)
        near = min(tgts, key=lambda t: abs(t.x - self.x)) if tgts else None
        lo, hi = world.cam_x + 70, self.arena - 50
        if self.hop <= 0:
            self.push_players(world, self.x - 48)
        self.scroll += 0.4 if self.phase == 1 else 1.0
        if self.phase == 2 and self.t % 6 == 0:
            world.fx.smoke(self.x + world.rng.uniform(-30, 30), self.y - 86, 1, dark=True, vy=-0.7)
        st = self.state
        if st == "idle":
            if near is not None:
                self.tx = max(lo, min(hi, near.x + 110))
            dx = max(-0.4, min(0.4, (self.tx - self.x) * 0.02))
            self.x += dx
            self.step += abs(dx) * 0.09
            self.cool -= world.diff["fire"]
            if self.cool <= 0:
                nxt = self.plan[self.attack_i % len(self.plan)]
                self.attack_i += 1
                if nxt == "troops" and sum(1 for e in world.enemies if isinstance(e, Trooper) and e.alive) >= 3:
                    nxt = "dump"
                self.go(nxt)
                world.event("tell", x=self.x)
        elif st == "dump":
            n = 10 if self.phase == 1 else 16
            if self.st % 4 == 0 and self.st < 4 * n:
                s = Shot(self.x + world.rng.uniform(-30, 30), self.y - 90, world.rng.uniform(-2.3, -0.3),
                         world.rng.uniform(-5.2, -3.6), 1, "ehex", 1, 300, r=3)
                s.data = {"c": "0123456789ABCDEF"[world.rng.randrange(16)]}
                world.eshots.append(s)
                if self.st % 12 == 0:
                    world.event("eshot", x=self.x)
            if self.st > 4 * n + 30:
                self.rest(50)
        elif st == "beam":
            charge, fire = 54, 34
            if self.st == 1:
                world.event("charge", x=self.x)
            if charge <= self.st < charge + fire:
                if self.st == charge:
                    world.event("zapboom", x=self.x)
                    world.fx.shake_by(3)
                r = pygame.Rect(int(world.cam_x - 10), int(self.y - 27), int(self.x - 48 - world.cam_x + 10), 9)
                self.touch.hit(self, world, [r], "zap", gap=34)
                if self.st % 3 == 0:
                    world.fx.sparks(self.x - 50, self.y - 23, 2, (140, 200, 255), 1.6)
            if self.st > charge + fire + 20:
                self.rest(50)
        elif st == "stomp":
            if self.st == 1:
                tx = near.x + 40 if near is not None else self.x
                tx = max(lo, min(hi, tx))
                self.hvx = (tx - self.x) / 62
                self.hvy = -5.0
                world.event("hop", x=self.x)
            self.hop -= self.hvy
            self.hvy += 0.16
            self.x += self.hvx
            if self.hop <= 0 and self.hvy > 0:
                self.hop = 0.0
                world.fx.shake_by(7)
                for d in (-1, 1):
                    world.eshots.append(Shot(self.x + d * 44, self.y - 4, d * 2.0 * world.diff["bullet"], 0, 1, "earc",
                                             1, 220, r=4))
                world.fx.smoke(self.x, self.y - 4, 5, dark=True)
                self.touch.hit(self, world, [pygame.Rect(int(self.x - 44), int(self.y - 40), 88, 40)])
                world.event("crash", x=self.x, big=True)
                self.rest(60)
        elif st == "troops":
            if self.st == 10:
                world.event("planes")
                for k, dx in enumerate((30, 80, 130)):
                    world.add_enemy(Trooper(world.cam_x + dx, world.cam_y - 20 - k * 16,
                                            ("rifle", "grenadier", "rifle")[k], para=True))
            if self.st > 60:
                self.rest(60)
        elif st == "missiles":
            if self.st % 14 == 6 and self.st < 14 * 4:
                side = -1 if (self.st // 14) % 2 == 0 else 1
                s = Shot(self.x + side * 40, self.y - 92, side * 0.6 - 0.6, -2.4, 1, "emissile", 1, 240, r=3)
                s.data = {"from": self}
                world.eshots.append(s)
                world.fx.smoke(self.x + side * 40, self.y - 92, 2, vy=-1.0)
                world.event("ebazooka", x=self.x)
            if self.st > 14 * 4 + 30:
                self.rest(50)

    def rest(self, n):
        self.go("idle")
        self.cool = n * (1 if self.phase == 1 else 0.6)

    def tick_die(self, world):
        if self.st == 30:                       # the General bails out
            self.pod = [self.x, self.y - 108, -0.6, -2.6]
            world.event("exit", p=-1)
        if self.pod is not None:
            p = self.pod
            p[0] += p[2]
            p[1] += p[3]
            p[3] = max(-3.5, p[3] - 0.03)
            if self.st % 3 == 0:
                world.fx.smoke(p[0], p[1] + 8, 1, vy=0.4)
        super().tick_die(world)

    def draw(self, surf, world, cx, cy):
        x, y = int(self.x - cx), int(self.y - cy)
        hop = int(self.hop)
        by = y - 88 - hop
        if hop > 3:
            w = int(96 - min(50, hop * 0.5))
            pygame.draw.ellipse(surf, (10, 10, 24), (x - w // 2, y - 3, w, 6))
        for k, off in ((0, 40), (1, -40)):
            ph = self.step + k * math.pi
            fx = x + off + int(math.sin(ph) * 6)
            fy = y - int(max(0.0, math.cos(ph)) * 5 if self.state in ("idle", "enter") else 0) - int(hop * 0.5)
            leg(surf, x + off * 0.85, by + 60, fx, fy, 22, 22, (60, 64, 86) if k == 0 else (80, 86, 112),
                bend=-1 if off < 0 else 1, w=8)
        dome = pygame.Rect(x - 15, by - 26, 30, 32)
        pygame.draw.ellipse(surf, INK, dome.inflate(2, 2))
        pygame.draw.ellipse(surf, (50, 80, 130), dome)            # inside the cockpit
        if self.state != "die" or self.st < 30:
            world.rig.draw(surf, x, by + 4, "officer", "idle", self.t // 20, True)
        body = cached(world, ("bsod",), _blue_body)
        self.draw_sprite(surf, world, ("bsod",), body, x - 48, by - 2)
        pygame.draw.ellipse(surf, (150, 210, 240), dome, 1)       # the glass over him
        pygame.draw.arc(surf, (230, 248, 255), dome.inflate(-6, -6), 1.9, 2.9, 2)
        # the screen
        scr = pygame.Rect(x - 42, by + 4, 84, 64)
        hexes = cached(world, ("hexdump",), _hexdump)
        old = surf.get_clip()
        surf.set_clip(scr.clip(old))
        off = int(self.scroll) % 60
        surf.blit(hexes, (scr.x + 2, scr.y + 28 - off))
        surf.blit(hexes, (scr.x + 2, scr.y + 28 - off + 120))
        surf.fill((20, 60, 190), (scr.x, scr.y, scr.w, 27))
        surf.set_clip(old)
        if self.phase == 1:
            font.draw(surf, "GENERAL", scr.x + 4, scr.y + 2, (255, 255, 255), 1, outline=None, font="tiny")
            font.draw(surf, "PROTECTION", scr.x + 4, scr.y + 8, (255, 255, 255), 1, outline=None, font="tiny")
            font.draw(surf, "FAULT", scr.x + 4, scr.y + 14, (255, 255, 255), 1, outline=None, font="tiny")
            font.draw(surf, "0D", scr.right - 4, scr.y + 4, (255, 255, 255), 2, "right", outline=None)
        else:
            col = (255, 255, 255) if (self.t // 8) % 2 else (255, 214, 60)
            font.draw(surf, "FATAL", scr.centerx, scr.y + 6, col, 2, "center", outline=None)
            for pts in (((scr.x + 10, scr.y), (scr.x + 22, scr.y + 20), (scr.x + 16, scr.y + 40)),
                        ((scr.right - 6, scr.bottom), (scr.right - 20, scr.y + 40), (scr.right - 12, scr.y + 22))):
                pygame.draw.lines(surf, (220, 230, 255), False, pts, 1)
        # the beam
        if self.state == "beam":
            charge, fire = 54, 34
            bx = x - 48
            yy = y - 23
            if self.st < charge:
                if (self.st // 3) % 2:
                    surf.fill((255, 80, 80), (0, yy, max(0, bx), 1))
                pygame.draw.circle(surf, (140, 200, 255), (bx, yy), 2 + self.st // 12)
            elif self.st < charge + fire:
                surf.fill((60, 120, 255), (0, yy - 5, max(0, bx), 11))
                surf.fill((170, 210, 255), (0, yy - 3, max(0, bx), 7))
                surf.fill((255, 255, 255), (0, yy - 1, max(0, bx), 3))
                pygame.draw.circle(surf, (255, 255, 255), (bx, yy), 7)
        if self.pod is not None:
            px, py = int(self.pod[0] - cx), int(self.pod[1] - cy)
            pygame.draw.ellipse(surf, INK, (px - 8, py - 8, 16, 18))
            pygame.draw.ellipse(surf, (150, 110, 200), (px - 7, py - 7, 14, 16))
            surf.fill((150, 210, 240), (px - 4, py - 4, 8, 5))
            if self.t % 4 < 2:
                surf.fill((255, 200, 80), (px - 3, py + 10, 6, 4))


BOSSES2 = {"finwalker": FinWalker, "sandworm": Sandworm, "thermalsub": ThermalSub, "dimm": DimmShip,
           "bluescreen": BlueScreen}
