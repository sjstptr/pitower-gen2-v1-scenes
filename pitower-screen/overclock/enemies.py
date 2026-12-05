"""The malware: enemy types and the paths they fly."""
import math

import pygame

from .art import noise_square
from .const import H, SCROLL, TAU, W, ease_in_out, rng

# ------------------------------------------------------------------ paths: t (ticks) -> (x, y)


def line(x0, y0, vx, vy):
    return lambda t: (x0 + vx * t, y0 + vy * t)


def sine(x0, y0, vy, amp, period, phase=0.0):
    return lambda t: (x0 + amp * math.sin(t * TAU / period + phase), y0 + vy * t)


def bezier(p0, p1, p2, p3, dur):
    """Cubic Bezier over dur ticks, then carry on along the last tangent."""
    def at(u):
        a = (1 - u) ** 3
        b = 3 * u * (1 - u) ** 2
        c = 3 * u * u * (1 - u)
        d = u ** 3
        return (a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1])
    tx, ty = 3 * (p3[0] - p2[0]) / dur, 3 * (p3[1] - p2[1]) / dur

    def f(t):
        if t <= dur:
            return at(t / dur)
        return p3[0] + tx * (t - dur), p3[1] + ty * (t - dur)
    return f


def swoop(side, y_low, dur=150, depth=0.0):
    """Enter at a top corner, sweep down and across, leave at the other side."""
    s = -1 if side == "left" else 1
    x0 = W / 2 + s * (W / 2 + 12)
    return bezier((x0, -12), (W / 2 + s * 60, y_low + depth), (W / 2 - s * 60, y_low + depth),
                  (W / 2 - s * (W / 2 + 20), -20 + y_low * 0.4), dur)


def hover(x0, y0, x1, y1, t_in, t_wait, x2, y2, t_out):
    def f(t):
        if t < t_in:
            u = ease_in_out(t / t_in)
            return x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
        t -= t_in
        if t < t_wait:
            return x1 + math.sin(t * 0.05) * 3, y1 + math.sin(t * 0.07) * 2
        t -= t_wait
        u = min(1.0, t / t_out)
        u = u * u
        return x1 + (x2 - x1) * u + (x2 - x1) * max(0, t - t_out) / t_out * 2, \
            y1 + (y2 - y1) * u + (y2 - y1) * max(0, t - t_out) / t_out * 2
    return f


def ground(x, y0, speed=1.0):
    return lambda t: (x, y0 + SCROLL * speed * t)


def orbit(cx, cy0, r, w, a0, vy):
    return lambda t: (cx + r * math.cos(a0 + w * t), cy0 + vy * t + r * math.sin(a0 + w * t) * 0.6)


# ------------------------------------------------------------------ base


class Enemy:
    hp = 10
    r = 6
    score = 100
    bits = 2
    size = 1
    contact = True
    ground = False
    is_boss = False
    untargetable = False
    color = "orange"
    name = "BUG"

    def __init__(self, w, x, y, path=None, fire=None, drop=None, hp=None):
        self.w = w
        self.x, self.y = x, y
        self.path = path
        self.fire = fire              # first fire tick, or None to use the type's own default
        self.drop = drop
        self.t = 0
        self.dead = self.gone = False
        self.max_hp = self.hp = (hp or type(self).hp) * w.hp_mult
        self.flash = 0
        self.entered = False
        self.invuln = False
        self.setup()

    def setup(self):
        pass

    def onscreen(self):
        return -10 < self.x < W + 10 and -10 < self.y < H + 10

    def tick(self, w):
        self.t += 1
        if self.path:
            self.x, self.y = self.path(self.t)
        self.move(w)
        if self.flash:
            self.flash -= 1
        if self.onscreen():
            self.entered = True
            self.act(w)
        elif (self.entered and not -40 < self.x < W + 40) or (self.entered and not -60 < self.y < H + 40) \
                or self.t > 1500:
            self.gone = True
            self.dead = True

    def move(self, w):
        pass

    def act(self, w):
        pass

    def can_fire(self, w, min_dist=50):
        p = w.player
        return (p.alive and self.y < H - 70 and self.y > 4 and w.state != "clear"
                and (self.x - p.x) ** 2 + (self.y - p.y) ** 2 > min_dist * min_dist)

    def every(self, period, start=0):
        """True once every `period` ticks (shortened by the difficulty's fire rate)."""
        p = max(2, int(period / self.w.rate))
        return self.t >= start and (self.t - start) % p == 0

    def hit(self, w, dmg, hx, hy):
        if self.dead or self.invuln:
            return
        crit = w.run.chips.get("CRIT", 0)
        if crit and rng.random() < 0.12 * crit:
            dmg *= 3
            w.fx.sparks_at(hx, hy, 3, 1.8, "yellow", (6, 12))
        self.hp -= dmg
        self.flash = 3
        if rng.random() < 0.5:
            w.fx.sparks_at(hx, hy, 1, 1.2, "white", (4, 8))
        w.audio.play("hit", gap=4)
        if self.hp <= 0:
            self.die(w)

    def die(self, w):
        self.dead = self.gone = True
        w.fx.explode(self.x, self.y, self.size, self.color)
        w.audio.play("boom_s" if self.size < 2 else "boom_m" if self.size < 4 else "boom_l", gap=2)
        w.on_kill(self)

    def sprite(self, art):
        return art.bug

    def draw(self, surf, art):
        spr = self.sprite(art)
        if self.flash:
            spr = art.white(spr)
        surf.blit(spr, (int(self.x) - spr.get_width() // 2, int(self.y) - spr.get_height() // 2))


# ------------------------------------------------------------------ types


class Mite(Enemy):
    """Tiny, fast, comes in streams. Fires only on later stages."""
    hp, r, score, bits, size, color = 2, 4, 50, 1, 1, "pink"

    def act(self, w):
        if w.stage >= 2 and self.fire is not None and self.t == self.fire and self.can_fire(w):
            w.shoot(self.x, self.y, w.aim(self.x, self.y), 1.8, "s", w.c2)

    def sprite(self, art):
        return art.mite


class Bug(Enemy):
    """The basic grunt: flies a path and fires an aimed shot or two."""
    hp, r, score, bits, size, color = 10, 6, 150, 2, 1, "red"

    def setup(self):
        if self.fire is None:
            self.fire = rng.randrange(30, 80)

    def act(self, w):
        if self.t == self.fire and self.can_fire(w):
            a = w.aim(self.x, self.y)
            if w.stage == 0:
                w.shoot(self.x, self.y, a, 1.7, "s", w.c1)
            else:
                w.fan(self.x, self.y, a, 2 + (w.stage >= 3), 0.25, 1.9, size="s", color=w.c1)

    def sprite(self, art):
        return art.bug


class WormSeg(Enemy):
    hp, r, score, bits, size, color = 6, 4, 100, 1, 1, "orange"

    def __init__(self, w, head, index):
        self.head, self.index = head, index
        self.pop = None
        super().__init__(w, head.x, head.y)

    def tick(self, w):
        self.t += 1
        h = self.head
        if h.killed:                        # the head is gone: pop one after another down the body
            if self.pop is None:
                self.pop = self.index * 4 + 3
            self.pop -= 1
            if self.pop <= 0:
                self.die(w)
                return
        lag = (self.index + 1) * 7
        trail = h.trail
        if len(trail) > lag:
            self.x, self.y = trail[-lag]
        elif trail:
            self.x, self.y = trail[0]
        if self.flash:
            self.flash -= 1
        if self.onscreen():
            self.entered = True
            if w.stage >= 1 and self.every(140, 60 + self.index * 17) and self.can_fire(w):
                w.shoot(self.x, self.y, w.aim(self.x, self.y), 1.5, "s", w.c2)
        elif (self.entered and h.dead) or self.t > 1500:
            self.dead = self.gone = True

    def sprite(self, art):
        return art.worm_seg


class Worm(Enemy):
    """A head and a string of segments following its trail. Kill the head to pop them all."""
    hp, r, score, bits, size, color = 30, 6, 1000, 6, 2, "orange"

    def setup(self):
        self.trail = []
        self.killed = False
        self.segs = []

    def spawn_segments(self, n):
        self.segs = [self.w.add(WormSeg(self.w, self, i)) for i in range(n)]
        return self

    def tick(self, w):
        # The head keeps flying (off screen too) until its whole body has gone, so the body can follow.
        self.t += 1
        self.x, self.y = self.path(self.t)
        if self.flash:
            self.flash -= 1
        self.trail.append((self.x, self.y))
        if len(self.trail) > 400:
            del self.trail[:-200]
        if self.onscreen():
            self.entered = True
            self.act(w)
        elif (self.entered and all(s.gone for s in self.segs)) or self.t > 1500:
            self.dead = self.gone = True

    def act(self, w):
        if self.every(110, 50) and self.can_fire(w):
            w.fan(self.x, self.y, w.aim(self.x, self.y), 3, 0.5, 1.8, size="m", color=w.c1)

    def die(self, w):
        self.killed = True
        super().die(w)

    def sprite(self, art):
        return art.worm_head


class Popup(Enemy):
    """An ad window: slides in, hangs about spamming, then leaves."""
    hp, r, score, bits, size, color = 40, 10, 500, 5, 2, "violet"

    def setup(self):
        self.mode = rng.choice(("fan", "spawn")) if self.w.stage >= 1 else "fan"

    def act(self, w):
        if self.every(70, 50) and self.can_fire(w) and 50 < self.t < 300:
            if self.mode == "spawn" and len(w.enemies) < 40:
                for i in range(3):
                    a = math.pi / 2 + (i - 1) * 0.6
                    w.add(Mite(w, self.x, self.y + 6,
                               line(self.x, self.y + 6, math.cos(a) * 1.6, math.sin(a) * 1.6), fire=40))
            else:
                w.fan(self.x, self.y + 6, w.aim(self.x, self.y), 5, 0.9, 1.6, size="s", color=w.c2)

    def sprite(self, art):
        return art.popup


class Turret(Enemy):
    """Bolted to the board; scrolls with it, aims a barrel at you."""
    hp, r, score, bits, size, color = 30, 7, 400, 4, 2, "orange"
    ground = True
    contact = False

    def setup(self):
        self.kind = "radial" if rng.random() < 0.35 and self.w.stage >= 1 else "burst"
        self.aim_a = math.pi / 2

    def act(self, w):
        target = w.aim(self.x, self.y)
        diff = (target - self.aim_a + math.pi) % TAU - math.pi
        self.aim_a += max(-0.05, min(0.05, diff))
        if self.kind == "burst":
            k = (self.t - 40) % max(30, int(110 / w.rate))
            if self.t > 40 and k in (0, 8, 16) and self.can_fire(w, 60):
                w.shoot(self.x + math.cos(self.aim_a) * 9, self.y + math.sin(self.aim_a) * 9, self.aim_a, 2.0,
                        "s", w.c1, needle=True)
        elif self.every(130, 50) and self.can_fire(w, 60):
            w.ring(self.x, self.y, 8, 1.3, offset=self.t * 0.1, size="m", color=w.c2)

    def draw(self, surf, art):
        spr = art.turret if not self.flash else art.white(art.turret)
        x, y = int(self.x), int(self.y)
        surf.blit(spr, (x - 8, y - 8))
        ex, ey = x + math.cos(self.aim_a) * 9, y + math.sin(self.aim_a) * 9
        pygame.draw.line(surf, (12, 10, 24), (x, y), (ex, ey), 4)
        pygame.draw.line(surf, (190, 190, 205), (x, y), (ex, ey), 2)

    def die(self, w):
        super().die(w)
        w.bg.scorch(self.x, self.y)


class Gift(Enemy):
    """The trojan: a slow, tough gift box that fires rings and drops a weapon pod."""
    hp, r, score, bits, size, color = 120, 10, 2000, 10, 3, "violet"

    def setup(self):
        if self.drop is None:
            self.drop = "pod"

    def act(self, w):
        if self.every(100, 60) and self.can_fire(w):
            w.ring(self.x, self.y, 10, 1.2, offset=self.t * 0.05, size="m", color=w.c2)

    def draw(self, surf, art):
        spr = art.gift if not self.flash else art.white(art.gift)
        jig = 1 if self.flash else 0
        surf.blit(spr, (int(self.x) - 10 + jig, int(self.y) - 10))


class Phisher(Enemy):
    """Hangs on the line, flashes a warning, then darts at where you were."""
    hp, r, score, bits, size, color = 14, 6, 200, 2, 1, "blue"

    def setup(self):
        self.state = "in"
        self.vx = self.vy = 0.0
        self.home = (self.x, self.y)

    def move(self, w):
        if self.state == "in":
            self.y += (self.home[1] + 60 - self.y) * 0.05 + 0.3
            if self.t > 50:
                self.state, self.t0 = "aim", self.t
        elif self.state == "aim":
            if self.t - self.t0 > 40:
                a = w.aim(self.x, self.y)
                sp = 4.2 * min(1.3, w.bspeed)
                self.vx, self.vy = math.cos(a) * sp, math.sin(a) * sp
                self.state = "dash"
                w.audio.play("clank", gap=4)
        else:
            self.x += self.vx
            self.y += self.vy

    def draw(self, surf, art):
        spr = art.phisher
        if self.flash or (self.state == "aim" and (self.t // 4) % 2):
            spr = art.white(spr)
        if self.state != "dash":
            pygame.draw.line(surf, (150, 160, 180), (int(self.x), 0), (int(self.x), int(self.y) - 7))
        surf.blit(spr, (int(self.x) - 5, int(self.y) - 7))


class Mine(Enemy):
    hp, r, score, bits, size, color = 4, 4, 30, 0, 1, "red"

    def setup(self):
        self.fuse = 150

    def tick(self, w):
        self.t += 1
        self.y += SCROLL
        if self.flash:
            self.flash -= 1
        self.entered = True
        if self.t >= self.fuse:
            self.dead = self.gone = True
            w.fx.flash(self.x, self.y, 10, "red", 8)
            w.audio.play("boom_s", 0.5, gap=3)
            if w.player.alive:
                w.ring(self.x, self.y, 8, 1.5, offset=rng.uniform(0, 1), size="s", color="red")
        if self.y > H + 10:
            self.dead = self.gone = True

    def draw(self, surf, art):
        lit = (self.t // (4 if self.t > self.fuse - 40 else 12)) % 2
        spr = art.mine[lit]
        if self.flash:
            spr = art.white(spr)
        surf.blit(spr, (int(self.x) - 4, int(self.y) - 4))


class Miner(Enemy):
    """A crypto-miner: drifts across, dropping mines."""
    hp, r, score, bits, size, color = 50, 9, 800, 6, 2, "yellow"

    def act(self, w):
        if self.every(55, 30) and self.y < H - 80 and len(w.enemies) < 50:
            w.add(Mine(w, self.x, self.y + 6))

    def sprite(self, art):
        return art.miner

    def draw(self, surf, art):
        spr = art.miner if not self.flash else art.white(art.miner)
        rot = pygame.transform.rotate(spr, (self.t * 3) % 360) if not self.flash else spr
        surf.blit(rot, (int(self.x) - rot.get_width() // 2, int(self.y) - rot.get_height() // 2))


class Glitch(Enemy):
    """Blinks from place to place and sprays a spiral each time it lands."""
    hp, r, score, bits, size, color = 24, 6, 600, 4, 1, "pink"

    def setup(self):
        self.next_jump = 70
        self.target = None
        self.spiral = 0

    def move(self, w):
        if self.t == self.next_jump - 20:
            self.target = (rng.uniform(30, W - 30), rng.uniform(30, H * 0.45))
        if self.t == self.next_jump and self.target:
            w.fx.sparks_at(self.x, self.y, 8, 2, "pink", (8, 14))
            self.x, self.y = self.target
            self.path = None
            self.target = None
            self.next_jump = self.t + int(110 / max(0.7, w.rate))
            self.spiral = 16
            w.fx.flash(self.x, self.y, 10, "pink", 8)
        if self.t > 700 and not self.target:
            self.y -= 2.5

    def act(self, w):
        if self.spiral > 0 and self.t % 3 == 0:
            self.spiral -= 1
            if self.can_fire(w, 40):
                a = self.spiral * 0.5 + self.t * 0.02
                w.shoot(self.x, self.y, a, 1.6, "s", w.c2)
                w.shoot(self.x, self.y, a + math.pi, 1.6, "s", w.c2)

    def draw(self, surf, art):
        s = noise_square(12, self.t)
        if self.flash:
            s = art.white(s)
        surf.blit(s, (int(self.x) - 6, int(self.y) - 6))
        if self.target:
            pygame.draw.rect(surf, (255, 60, 200), (int(self.target[0]) - 6, int(self.target[1]) - 6, 12, 12), 1)


class Sentry(Enemy):
    """The mid-boss gunship: strafes and cycles through three attacks, leaves if you're too slow."""
    hp, r, score, bits, size, color = 360, 14, 5000, 24, 4, "red"

    def setup(self):
        if self.drop is None:
            self.drop = "bomb"
        self.phase = 0

    def move(self, w):
        if self.t < 80:
            self.y += (70 - self.y) * 0.05
        elif self.t < 1500:
            self.x = W / 2 + math.sin((self.t - 80) * 0.012) * 70
            self.y = 70 + math.sin((self.t - 80) * 0.021) * 12
        else:
            self.y -= 1.5
            self.untargetable = True

    def act(self, w):
        if self.t < 80 or not self.can_fire(w, 40):
            return
        cyc = (self.t - 80) % 600
        if cyc < 200:
            if self.every(40):
                a = w.aim(self.x, self.y)
                for k in range(3):
                    w.shoot(self.x, self.y + 8, a, 2.2 + k * 0.35, "s", w.c1, needle=True)
        elif cyc < 400:
            if self.t % 6 == 0:
                for s in (1, -1):
                    a = s * (self.t * 0.09) + math.pi / 2
                    w.shoot(self.x - 10 * s, self.y + 8, a, 1.5, "s", w.c2)
        else:
            if self.every(50):
                w.fan(self.x, self.y + 6, w.aim(self.x, self.y), 7, 1.1, 1.6, size="m", color=w.c1)

    def sprite(self, art):
        return art.sentry


TYPES = {c.__name__: c for c in (Mite, Bug, Worm, Popup, Turret, Gift, Phisher, Miner, Glitch, Sentry, Mine)}
