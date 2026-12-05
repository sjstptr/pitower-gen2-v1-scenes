"""The studio's unwanted guests: malware that pours in through the doors, plus the props that fight back.

Every enemy has x, y, r (body radius), hp and a tick(w) / draw(surf, w) pair. Enemies spawned in a
doorway walk in through it first (`entering`), then stay on the studio floor.
"""
import math

import pygame

from .const import CX, CY, DIRV, DOOR_AT, FX0, FX1, FY0, FY1, TAU, clamp, rng
from .art import rot_index


class Enemy:
    NAME = "?"
    R = 5
    HP = 1
    SCORE = 100
    SPEED = 1.0
    SOLID = True           # pushed apart from its neighbours
    BLOCKS = True          # the room isn't clear while it's alive
    BOSSLIKE = False

    def __init__(self, w, x, y, side=None):
        self.x, self.y = float(x), float(y)
        self.vx = self.vy = 0.0
        self.r = self.R
        self.hp = self.max_hp = self.HP * w.hp_scale
        self.speed = self.SPEED * w.speed_scale * rng.uniform(0.9, 1.1)
        self.t = rng.randrange(60)
        self.flash = 0
        self.dead = False
        self.stun = 0
        self.entering = side            # walking in through this door
        self.phase = rng.uniform(0, TAU)
        self.touched = {}               # orbiters: who hit us when

    # ------------------------------------------------------------ movement helpers
    def target(self, w):
        """The nearest living player, or the middle of the floor."""
        best, bd = None, 1e9
        for p in w.players:
            if p.alive:
                d = (p.x - self.x) ** 2 + (p.y - self.y) ** 2
                if d < bd:
                    best, bd = p, d
        return best

    def walk_in(self, w):
        dx, dy = DIRV[self.entering]
        sp = max(self.speed, 0.6) * 1.2          # even things that never move walk in through the door
        self.x -= dx * sp
        self.y -= dy * sp
        if FX0 + self.r < self.x < FX1 - self.r and FY0 + self.r < self.y < FY1 - self.r:
            self.entering = None

    def keep_in(self):
        r = self.r
        hit = False
        if self.x < FX0 + r: self.x, hit = FX0 + r, True
        if self.x > FX1 - r: self.x, hit = FX1 - r, True
        if self.y < FY0 + r: self.y, hit = FY0 + r, True
        if self.y > FY1 - r: self.y, hit = FY1 - r, True
        return hit

    def steer(self, tx, ty, speed, accel=0.12, wobble=0.0):
        dx, dy = tx - self.x, ty - self.y
        d = math.hypot(dx, dy) or 1.0
        ux, uy = dx / d, dy / d
        if wobble:
            s = math.sin(self.t * 0.09 + self.phase) * wobble
            ux, uy = ux - uy * s, uy + ux * s
        self.vx += (ux * speed - self.vx) * accel
        self.vy += (uy * speed - self.vy) * accel

    def tick(self, w):
        self.t += 1
        if self.flash:
            self.flash -= 1
        if self.entering:
            self.walk_in(w)
            return
        if self.stun > 0:
            self.stun -= 1
            self.vx *= 0.8
            self.vy *= 0.8
            self.x += self.vx
            self.y += self.vy
            self.keep_in()
            return
        self.think(w)
        self.x += self.vx
        self.y += self.vy
        self.keep_in()

    def think(self, w):
        pass

    def on_death(self, w):
        pass

    def blit(self, surf, img, w):
        if self.flash and self.flash % 2:
            img = w.art.white(img)
        surf.blit(img, (int(self.x) - img.get_width() // 2, int(self.y) - img.get_height() // 2))


class Forkling(Enemy):
    """A tiny fork-headed process. Never alone: they come in dozens."""
    NAME = "FORKLING"
    R = 4
    HP = 1
    SCORE = 50
    SPEED = 1.0

    def think(self, w):
        p = self.target(w)
        if p is None:
            self.steer(CX, CY, self.speed * 0.5)
        else:
            self.steer(p.x, p.y, self.speed, 0.1, 0.45)

    def draw(self, surf, w):
        self.blit(surf, w.art.fork[(self.t // 8) % 2], w)


class ForkBomb(Enemy):
    """A fat fork process. Pop it and four forklings spill out."""
    NAME = "FORK BOMB"
    R = 7
    HP = 6
    SCORE = 250
    SPEED = 0.55

    def think(self, w):
        p = self.target(w)
        if p is not None:
            self.steer(p.x, p.y, self.speed, 0.05, 0.3)

    def on_death(self, w):
        for i in range(4):
            a = self.phase + i * TAU / 4
            f = w.spawn(Forkling, self.x + math.cos(a) * 5, self.y + math.sin(a) * 5)
            f.vx, f.vy = math.cos(a) * 2.2, math.sin(a) * 2.2
            f.stun = 14

    def draw(self, surf, w):
        self.blit(surf, w.art.forkbomb[(self.t // 10) % 2], w)


class Bouncer(Enemy):
    """Studio security. Lumbers after you, winds up, then charges in a straight line until it hits a wall."""
    NAME = "BOUNCER"
    R = 8
    HP = 14
    SCORE = 600
    SPEED = 0.5

    def __init__(self, w, x, y, side=None):
        super().__init__(w, x, y, side)
        self.state, self.st = "walk", rng.randint(60, 150)
        self.dx = self.dy = 0.0

    def think(self, w):
        self.st -= 1
        p = self.target(w)
        if self.state == "walk":
            if p is not None:
                self.steer(p.x, p.y, self.speed, 0.08)
            if self.st <= 0 and p is not None:
                self.state, self.st = "wind", int(34 / w.fire_scale ** 0.5)
                w.audio.play("windup", gap=4)
        elif self.state == "wind":
            self.vx *= 0.7
            self.vy *= 0.7
            if p is not None:
                d = math.hypot(p.x - self.x, p.y - self.y) or 1
                self.dx, self.dy = (p.x - self.x) / d, (p.y - self.y) / d
            if self.st <= 0:
                self.state, self.st = "charge", 50
                w.audio.play("charge2", gap=4)
        elif self.state == "charge":
            sp = 3.1 * w.speed_scale
            self.vx, self.vy = self.dx * sp, self.dy * sp
            if self.t % 3 == 0:
                w.fx.sparks_at(self.x, self.y, 1, 0.6, "white", life=(6, 10))
            nx, ny = self.x + self.vx, self.y + self.vy
            if self.st <= 0 or not (FX0 + self.r < nx < FX1 - self.r and FY0 + self.r < ny < FY1 - self.r):
                if self.st > 0:
                    w.fx.shake = max(w.fx.shake, 2.5)
                    w.audio.play("thud", gap=3)
                    w.fx.sparks_at(nx, ny, 8, 2.0, "white")
                self.state, self.st = "dazed", 50
                self.vx = self.vy = 0.0
        elif self.state == "dazed":
            self.vx = self.vy = 0.0
            if self.st <= 0:
                self.state, self.st = "walk", rng.randint(100, 170)

    def draw(self, surf, w):
        mad = self.state in ("wind", "charge")
        frames = w.art.bouncer_mad if mad and (self.state == "charge" or self.t % 6 < 3) else w.art.bouncer
        self.blit(surf, frames[(self.t // 9) % 2], w)
        if self.state == "wind":
            w.draw_text(surf, "!", int(self.x), int(self.y) - 17, (255, 80, 80))
        elif self.state == "dazed":
            a = self.t * 0.2
            for i in range(3):
                x = self.x + math.cos(a + i * TAU / 3) * 7
                y = self.y - 11 + math.sin(a + i * TAU / 3) * 2
                surf.set_at((int(x), int(y)), (255, 230, 90))


class Cambot(Enemy):
    """A camera on wheels. Keeps its distance, lines up the shot, flashes. Round 3 on, three at once."""
    NAME = "CAMBOT"
    R = 6
    HP = 5
    SCORE = 400
    SPEED = 0.7

    def __init__(self, w, x, y, side=None):
        super().__init__(w, x, y, side)
        self.cool = rng.randint(70, 150)
        self.side_dir = rng.choice((-1, 1))
        self.aim = 0.0

    def think(self, w):
        p = self.target(w)
        if p is None:
            self.vx *= 0.9
            self.vy *= 0.9
            return
        dx, dy = p.x - self.x, p.y - self.y
        d = math.hypot(dx, dy) or 1
        self.aim = math.atan2(dy, dx)
        ux, uy = dx / d, dy / d
        if d < 70:
            mx, my = -ux, -uy
        elif d > 120:
            mx, my = ux, uy
        else:
            mx, my = -uy * self.side_dir, ux * self.side_dir
            if rng.random() < 0.006:
                self.side_dir *= -1
        self.vx += (mx * self.speed - self.vx) * 0.08
        self.vy += (my * self.speed - self.vy) * 0.08
        self.cool -= w.fire_scale
        if self.cool <= 0:
            self.cool = rng.randint(130, 180)
            n = 3 if w.round >= 2 else 1
            for i in range(n):
                w.shoot(self.x, self.y, self.aim + (i - (n - 1) / 2) * 0.22, 1.9, "m", "white")
            w.fx.flash(self.x + ux * 5, self.y + uy * 5, 6, "white", 5)
            w.audio.play("flashbulb", gap=4)

    def draw(self, surf, w):
        self.blit(surf, w.art.cambot[rot_index(self.aim, 8)], w)
        on = self.cool < 30 and (self.t // 4) % 2
        surf.set_at((int(self.x), int(self.y) - 5), (255, 60, 60) if on else (110, 30, 30))
        if on:
            surf.set_at((int(self.x) + 1, int(self.y) - 5), (255, 200, 200))


class Snake(Enemy):
    """A cable snake: a mains-plug head dragging a chain of cable segments. Cut the head off and it's done."""
    NAME = "CABLE SNAKE"
    R = 6
    HP = 10
    SCORE = 1000
    SPEED = 1.15

    def __init__(self, w, x, y, side=None, length=8):
        super().__init__(w, x, y, side)
        self.heading = math.atan2(CY - y, CX - x)
        self.trail = [(self.x, self.y)] * 80
        self.segs = []
        col = rng.randrange(3)
        for i in range(length):
            s = w.spawn(Segment, x, y, None, head=self, index=i, col=col)
            self.segs.append(s)

    def think(self, w):
        p = self.target(w)
        tx, ty = (p.x, p.y) if p else (CX, CY)
        want = math.atan2(ty - self.y, tx - self.x) + math.sin(self.t * 0.05 + self.phase) * 0.9
        diff = (want - self.heading + math.pi) % TAU - math.pi
        self.heading += clamp(diff, -0.05, 0.05)
        self.vx = math.cos(self.heading) * self.speed
        self.vy = math.sin(self.heading) * self.speed

    def tick(self, w):
        super().tick(w)
        if self.keep_in() and not self.entering:
            self.heading += math.pi * 0.6
        self.trail.insert(0, (self.x, self.y))
        del self.trail[80:]
        alive = [s for s in self.segs if not s.dead]
        self.segs = alive
        for i, s in enumerate(alive):
            s.x, s.y = self.trail[min(len(self.trail) - 1, (i + 1) * 6)]

    def on_death(self, w):
        for i, s in enumerate(self.segs):
            if not s.dead:
                s.fuse = 4 + i * 4           # the cable pops segment by segment

    def draw(self, surf, w):
        self.blit(surf, w.art.plug[rot_index(self.heading, 16)], w)


class Segment(Enemy):
    NAME = "CABLE"
    R = 4
    HP = 3
    SCORE = 100
    SOLID = False
    BLOCKS = False

    def __init__(self, w, x, y, side=None, head=None, index=0, col=0):
        super().__init__(w, x, y, side)
        self.head = head
        self.col = col
        self.fuse = 0

    def tick(self, w):
        self.t += 1
        if self.flash:
            self.flash -= 1
        if self.fuse:
            self.fuse -= 1
            if self.fuse == 0:
                w.kill(self, None, quiet=False)

    def draw(self, surf, w):
        self.blit(surf, w.art.segment[self.col], w)


class Roadie(Enemy):
    """A stagehand with a bag of pyrotechnics. Wanders about, leaving charges that go off a second later."""
    NAME = "PYRO ROADIE"
    R = 6
    HP = 6
    SCORE = 500
    SPEED = 0.95

    def __init__(self, w, x, y, side=None):
        super().__init__(w, x, y, side)
        self.goal = self.pick()
        self.cool = rng.randint(60, 120)

    @staticmethod
    def pick():
        return rng.uniform(FX0 + 20, FX1 - 20), rng.uniform(FY0 + 20, FY1 - 20)

    def think(self, w):
        gx, gy = self.goal
        if (gx - self.x) ** 2 + (gy - self.y) ** 2 < 64:
            self.goal = self.pick()
        self.steer(gx, gy, self.speed, 0.08)
        self.cool -= w.fire_scale
        if self.cool <= 0:
            self.cool = rng.randint(100, 150)
            w.spawn(Pyro, self.x, self.y + 3)
            w.audio.play("clank", gap=4)

    def draw(self, surf, w):
        self.blit(surf, w.art.roadie[(self.t // 8) % 2], w)


class Pyro(Enemy):
    """A pyrotechnic charge: blinks, then bursts into a ring of flames. Shoot it to set it off early."""
    NAME = "PYRO"
    R = 4
    HP = 1
    SCORE = 50
    SOLID = False
    BLOCKS = False

    def __init__(self, w, x, y, side=None):
        super().__init__(w, x, y, side)
        self.fuse = int(95 / w.fire_scale ** 0.5)
        self.t = 0

    def tick(self, w):
        self.t += 1
        self.fuse -= 1
        if self.fuse <= 0:
            w.kill(self, None, quiet=True)

    def on_death(self, w):
        n = 8 if w.round >= 1 else 6
        for i in range(n):
            w.shoot(self.x, self.y, i * TAU / n + self.phase * 0.3, 1.6, "s", "orange")
        w.fx.explode(self.x, self.y, 1.2, "orange")
        w.audio.play("pop", gap=2)
        w.blast(self.x, self.y, 13, None)

    def draw(self, surf, w):
        lit = self.fuse < 40 and (self.fuse // 4) % 2 or (self.fuse // 12) % 2
        self.blit(surf, w.art.pyro[1 if lit else 0], w)


class Popup(Enemy):
    """A pop-up ad. It doesn't move, it just keeps spawning forklings until you close it."""
    NAME = "POP-UP AD"
    R = 10
    HP = 16
    SCORE = 1200
    SOLID = False
    SPEED = 0.0

    def __init__(self, w, x, y, side=None):
        super().__init__(w, x, y, side)
        self.kind = rng.randrange(3)
        self.open_t = 0
        self.cool = 70
        self.kids = []

    def think(self, w):
        self.vx = self.vy = 0.0
        if self.open_t < 24:
            self.open_t += 1
            return
        self.cool -= w.fire_scale
        self.kids = [k for k in self.kids if not k.dead]
        if self.cool <= 0 and len(self.kids) < 8 and len(w.enemies) < w.max_enemies:
            self.cool = rng.randint(140, 190)
            for i in range(2):
                f = w.spawn(Forkling, self.x + (i * 2 - 1) * 6, self.y + 8)
                f.vy = 1.4
                self.kids.append(f)
            w.audio.play("popkid", gap=6)

    def draw(self, surf, w):
        img = w.art.popups[self.kind][(self.t // 20) % 2]
        if self.open_t < 24:
            k = self.open_t / 24
            iw, ih = img.get_size()
            img = pygame.transform.scale(img, (max(1, int(iw * k)), max(1, int(ih * k))))
        self.blit(surf, img, w)


class Sign(Enemy):
    """A neon CLAP sign that's come loose. Bounces off the walls, fast."""
    NAME = "APPLAUSE SIGN"
    R = 8
    HP = 8
    SCORE = 700
    SPEED = 1.45
    SOLID = False

    def __init__(self, w, x, y, side=None):
        super().__init__(w, x, y, side)
        a = rng.choice((0.785, 2.356, 3.927, 5.498)) + rng.uniform(-0.25, 0.25)
        self.dx, self.dy = math.cos(a), math.sin(a)
        self.came = side

    def walk_in(self, w):
        super().walk_in(w)
        if not self.entering and self.came:
            dx, dy = DIRV[self.came]          # head away from the door it came through
            if dx:
                self.dx = -dx * abs(self.dx)
            if dy:
                self.dy = -dy * abs(self.dy)

    def think(self, w):
        self.vx, self.vy = self.dx * self.speed, self.dy * self.speed
        nx, ny = self.x + self.vx, self.y + self.vy
        if nx < FX0 + 14 or nx > FX1 - 14:
            self.dx = -self.dx
        if ny < FY0 + 6 or ny > FY1 - 6:
            self.dy = -self.dy

    def keep_in(self):
        hit = False
        if self.x < FX0 + 14: self.x, hit = FX0 + 14, True
        if self.x > FX1 - 14: self.x, hit = FX1 - 14, True
        if self.y < FY0 + 6: self.y, hit = FY0 + 6, True
        if self.y > FY1 - 6: self.y, hit = FY1 - 6, True
        return hit

    def draw(self, surf, w):
        self.blit(surf, w.art.sign[(self.t // 6) % 2], w)


class Thief(Enemy):
    """Grabbed one of the studio's vault keys and is making a run for it. Catch it before it's out the door."""
    NAME = "KEY THIEF"
    R = 5
    HP = 4
    SCORE = 1500
    SPEED = 1.45
    BLOCKS = False

    def __init__(self, w, x, y, side=None):
        super().__init__(w, x, y, side)
        self.life = 520
        self.exit = None

    def think(self, w):
        self.life -= 1
        if self.life <= 0 or w.state != "fight":
            if self.exit is None:
                self.exit = w.far_door(self.x, self.y)
            tx, ty = DOOR_AT[self.exit]
            self.steer(tx, ty, self.speed * 1.2, 0.15)
            if (tx - self.x) ** 2 + (ty - self.y) ** 2 < 100:
                self.dead = True
                w.thief_escaped(self)
            return
        p = self.target(w)
        if p is None:
            self.steer(CX, CY, self.speed * 0.5)
            return
        dx, dy = self.x - p.x, self.y - p.y
        d = math.hypot(dx, dy) or 1
        tx, ty = self.x + dx / d * 40, self.y + dy / d * 40
        # don't get pinned in a corner: lean towards the middle
        tx += (CX - self.x) * 0.35
        ty += (CY - self.y) * 0.35
        self.steer(tx, ty, self.speed if d < 90 else self.speed * 0.5, 0.1, 0.6)

    def keep_in(self):
        if self.exit is not None:
            return False
        return super().keep_in()

    def on_death(self, w):
        w.drop_pickup("key", self.x, self.y)

    def draw(self, surf, w):
        self.blit(surf, w.art.thief[(self.t // 5) % 2], w)
        key = w.art.icons["KEY"]
        surf.blit(key, (int(self.x) - 6, int(self.y) - 15 + (self.t // 6) % 2))


TYPES = {"fork": Forkling, "forkbomb": ForkBomb, "bouncer": Bouncer, "cambot": Cambot, "snake": Snake,
         "roadie": Roadie, "popup": Popup, "sign": Sign, "thief": Thief}
