"""The five bosses. Each phase is a handful of generator scripts that run side by side; `yield n` waits n ticks."""
import math

import pygame

from . import font
from .const import H, TAU, W, clamp, rng
from .enemies import Enemy
from .font import FONTS

ADD = pygame.BLEND_ADD


class Boss(Enemy):
    is_boss = True
    size = 8
    bits = 0
    score = 0
    r = 22
    title = "BOSS"
    base_hp = 1900
    time_limit = 110 * 60
    home_y = 74
    PHASES = ()

    def __init__(self, w):
        super().__init__(w, W / 2, -60, hp=self.base_hp)

    def setup(self):
        self.scripts = []
        self.phase = -1
        self.invuln = True
        self.timer = self.time_limit
        self.fleeing = False
        self.trans = 0
        self.label_t = 0

    def onscreen(self):
        return -60 < self.y < H + 60

    def tick(self, w):
        self.t += 1
        if self.flash:
            self.flash -= 1
        self.animate(w)
        if self.phase < 0:
            self.y += (self.home_y - self.y) * 0.035
            if self.t > 120:
                self.invuln = False
                self.next_phase(w)
            return
        if self.fleeing:
            self.y -= 1.0
            if self.y < -90:
                self.dead = self.gone = True
                w.boss_fled = True
            return
        self.timer -= 1
        if self.timer <= 0:
            self.fleeing = self.invuln = True
            w.cancel_bullets(bits=True)
            w.fx.text(W / 2, 140, "TIME OUT", (255, 120, 120), 90)
            return
        nxt = self.phase + 1
        if nxt < len(self.PHASES) and self.hp <= self.max_hp * self.PHASES[nxt][0]:
            self.next_phase(w)
        if self.trans > 0:
            self.trans -= 1
            if self.trans == 0:
                self.invuln = False
            return
        for s in list(self.scripts):
            if s[1] > 1:
                s[1] -= 1
                continue
            try:
                s[1] = next(s[0]) or 1
            except StopIteration:
                self.scripts.remove(s)

    def next_phase(self, w):
        self.phase += 1
        self.scripts = []
        _, meth, label = self.PHASES[self.phase]
        if self.phase > 0:
            w.cancel_bullets(bits=True)
            self.invuln = True
            self.trans = 60
            w.audio.play("phase", gap=1)
            w.fx.ring(self.x, self.y, 10, 4, 26, (255, 255, 255))
            w.fx.explode(self.x + rng.uniform(-20, 20), self.y + rng.uniform(-10, 10), 3, "orange")
            w.fx.events.append(("phase", self.x, 1.0))
        self.label, self.label_t = label, 110
        self.scripts = [[g, 1] for g in getattr(self, meth)(w)]

    def hit(self, w, dmg, hx, hy):
        if self.invuln:
            if rng.random() < 0.3:
                w.fx.sparks_at(hx, hy, 1, 1.0, "blue", (4, 8))
            return
        flash = self.flash
        super().hit(w, dmg, hx, hy)
        # a boss is under fire most of the time: flash white only now and then, not constantly
        self.flash = 2 if (self.t // 2) % 6 == 0 else flash

    def die(self, w):
        self.dead = self.gone = True
        w.on_boss_kill(self)

    def animate(self, w):
        pass

    # shared movement scripts
    def sway(self, w, amp=50, period=420, cy=None):
        t0 = self.t
        cy = self.home_y if cy is None else cy
        while True:
            u = (self.t - t0) * TAU / period
            self.x += (W / 2 + amp * math.sin(u) - self.x) * 0.06
            self.y += (cy + 6 * math.sin(u * 2) - self.y) * 0.06
            yield 1

    def track(self, w, speed=0.6, cy=None):
        cy = self.home_y if cy is None else cy
        while True:
            self.x += clamp(w.px - self.x, -speed, speed)
            self.x = clamp(self.x, 50, W - 50)
            self.y += (cy - self.y) * 0.05
            yield 1

    def gap(self, frames):
        return max(2, int(frames / self.w.rate))


# ====================================================================== 1. ROOTKIT


class Rootkit(Boss):
    title = "ROOTKIT"
    base_hp = 1900
    r = 26
    PHASES = [(1.0, "p1", "ROOTKIT"), (0.62, "p2", "PIN ARRAY ONLINE"), (0.28, "p3", "PRIVILEGE ESCALATION")]

    def p1(self, w):
        return [self.sway(w, 50, 480), self.p1_needles(w)]

    def p1_needles(self, w):
        yield 30
        k = 0
        while True:
            for side in (-1, 1):
                x, y = self.x + side * 28, self.y + 12
                a = w.aim(x, y)
                for i in range(3):
                    w.shoot(x, y, a + (i - 1) * 0.2, 1.9, "s", w.c1, needle=True)
                w.audio.play("boss_shot", gap=3)
                yield self.gap(28)
            k += 1
            if k % 3 == 0:
                w.ring(self.x, self.y, 18, 1.25, offset=k * 0.2, size="m", color=w.c2)
                yield 34

    def p2(self, w):
        return [self.track(w, 0.55), self.p2_rain(w), self.p2_fan(w)]

    def p2_rain(self, w):
        while True:
            hole = rng.randrange(1, 7)
            for i in range(8):
                if i in (hole, hole + 1):
                    continue
                w.shoot(self.x - 28 + i * 8, self.y + 28, math.pi / 2, 1.35, "s", w.c2)
            yield self.gap(40)

    def p2_fan(self, w):
        yield 50
        while True:
            w.fan(self.x, self.y, w.aim(self.x, self.y), 5, 0.8, 1.7, size="m", color=w.c1)
            w.audio.play("boss_shot", gap=3)
            yield self.gap(85)

    def p3(self, w):
        return [self.sway(w, 30, 300), self.p3_spiral(w), self.p3_needles(w)]

    def p3_spiral(self, w):
        a = 0.0
        while True:
            for k in range(3):
                w.shoot(self.x, self.y, a + k * TAU / 3, 1.45, "s", w.c2)
            a += 0.21
            yield self.gap(6)

    def p3_needles(self, w):
        while True:
            yield self.gap(75)
            a = w.aim(self.x, self.y)
            for i in range(5):
                w.shoot(self.x, self.y, a, 1.8 + i * 0.28, "s", w.c1, needle=True)

    def draw(self, surf, art):
        x, y = int(self.x), int(self.y)
        fl = self.flash > 0
        body = (230, 230, 240) if fl else (26, 26, 34)
        for i in range(9):                      # pins
            px = x - 32 + i * 8
            pygame.draw.rect(surf, (170, 170, 185), (px, y - 30, 3, 5))
            pygame.draw.rect(surf, (170, 170, 185), (px, y + 25, 3, 5))
        for i in range(6):
            py = y - 20 + i * 8
            pygame.draw.rect(surf, (170, 170, 185), (x - 40, py, 6, 3))
            pygame.draw.rect(surf, (170, 170, 185), (x + 34, py, 6, 3))
        pygame.draw.rect(surf, (8, 8, 12), (x - 35, y - 26, 70, 52))
        pygame.draw.rect(surf, body, (x - 34, y - 25, 68, 50))
        pygame.draw.rect(surf, (50, 50, 62) if not fl else body, (x - 34, y - 25, 68, 2))
        pygame.draw.circle(surf, (70, 70, 84), (x - 28, y - 19), 2)
        font.draw(surf, "RK-1337", x, y + 15, (110, 110, 130), align="center", outline=None, font="tiny")
        # the eye in the die window
        pygame.draw.rect(surf, (60, 10, 20), (x - 13, y - 13, 26, 24))
        hot = self.phase >= 2
        pygame.draw.circle(surf, (255, 60, 60) if hot else (200, 40, 50), (x, y - 1), 9)
        a = math.atan2(self.w.py - y, self.w.px - x)
        ex, ey = x + math.cos(a) * 4, y - 1 + math.sin(a) * 4
        pygame.draw.circle(surf, (255, 230, 200), (int(ex), int(ey)), 3)
        g = art.glow_for("red", 16 if hot else 12)
        if (self.t // 4) % 2 or not hot:
            surf.blit(g, (x - g.get_width() // 2, y - 1 - g.get_height() // 2), special_flags=ADD)


# ====================================================================== 2. MEMORY LEAK


class Leaklet(Enemy):
    hp, r, score, bits, size, color = 80, 8, 1500, 6, 2, "violet"

    def setup(self):
        self.vx, self.vy = rng.choice((-1.1, 1.1)), 0.7

    def move(self, w):
        self.x += self.vx
        self.y += self.vy
        if not 14 < self.x < W - 14:
            self.vx = -self.vx
        if not 20 < self.y < 150:
            self.vy = -self.vy

    def tick(self, w):
        super().tick(w)
        if self.t > 1500:
            self.gone = self.dead = True

    def act(self, w):
        if self.every(70, 30) and self.can_fire(w):
            w.fan(self.x, self.y, w.aim(self.x, self.y), 2, 0.3, 1.6, size="s", color=w.c1)

    def draw(self, surf, art):
        x, y = int(self.x), int(self.y)
        c = (255, 255, 255) if self.flash else (190, 70, 220)
        r = 8 + int(math.sin(self.t * 0.2) * 1.5)
        pygame.draw.circle(surf, (40, 10, 50), (x, y), r + 1)
        pygame.draw.circle(surf, c, (x, y), r)
        pygame.draw.circle(surf, (240, 170, 255), (x - 3, y - 3), 2)


class MemoryLeak(Boss):
    title = "MEMORY LEAK"
    base_hp = 2150
    r = 28
    PHASES = [(1.0, "p1", "MEMORY LEAK"), (0.6, "p2", "FRAGMENTATION"), (0.25, "p3", "OUT OF MEMORY")]

    def setup(self):
        super().setup()
        self.blobs = [(rng.uniform(-18, 18), rng.uniform(-10, 12), rng.uniform(10, 16), rng.uniform(0, TAU))
                      for _ in range(9)]

    def grow(self):
        return 1.0 + 0.35 * (1 - self.hp / self.max_hp)

    def p1(self, w):
        return [self.sway(w, 60, 520), self.drips(w, 9), self.p1_aim(w)]

    def drips(self, w, every):
        while True:
            s = self.grow()
            x = self.x + rng.uniform(-22, 22) * s
            w.shoot(x, self.y + 14 * s, -math.pi / 2 + rng.uniform(-0.9, 0.9), rng.uniform(1.0, 1.9), "m", w.c1,
                    ay=0.03)
            yield self.gap(every)

    def p1_aim(self, w):
        yield 60
        while True:
            w.fan(self.x, self.y + 10, w.aim(self.x, self.y), 3, 0.35, 1.8, size="s", color=w.c2)
            yield self.gap(70)

    def p2(self, w):
        for side in (-1, 1):
            l = Leaklet(w, self.x + side * 20, self.y)
            l.vx = side * 1.1
            w.add(l)
        return [self.sway(w, 40, 600), self.p2_rings(w), self.drips(w, 22)]

    def p2_rings(self, w):
        yield 40
        while True:
            n = w.n(26)
            a0 = w.aim(self.x, self.y) + rng.uniform(-0.6, 0.6)
            for i in range(n):
                a = a0 + TAU * i / n
                if abs((a - a0 + math.pi) % TAU - math.pi) < 0.38:
                    continue                       # a gap to slip through
                w.shoot(self.x, self.y, a, 1.25, "s", w.c2)
            yield self.gap(75)

    def p3(self, w):
        return [self.sway(w, 20, 700, cy=60), self.p3_walls(w), self.drips(w, 26)]

    def p3_walls(self, w):
        gx = W / 2
        while True:
            gx = clamp(gx + rng.uniform(-50, 50), 30, W - 30)
            for x in range(4, W, 10):
                if abs(x - gx) > 17:
                    w.shoot(x, -4, math.pi / 2, 0.95, "s", w.c2)
            yield self.gap(80)

    def draw(self, surf, art):
        x, y = self.x, self.y
        s = self.grow()
        fl = self.flash > 0
        for dx, dy, r, ph in self.blobs:
            rr = (r + math.sin(self.t * 0.07 + ph) * 2.5) * s
            pygame.draw.circle(surf, (40, 8, 50), (int(x + dx * s), int(y + dy * s)), int(rr + 2))
        for dx, dy, r, ph in self.blobs:
            rr = (r + math.sin(self.t * 0.07 + ph) * 2.5) * s
            c = (255, 255, 255) if fl else (170, 50, 200)
            pygame.draw.circle(surf, c, (int(x + dx * s), int(y + dy * s)), int(rr))
        for dx, dy, r, ph in self.blobs[:4]:
            pygame.draw.circle(surf, (225, 140, 255), (int(x + dx * s - r * 0.3), int(y + dy * s - r * 0.4)),
                               max(1, int(r * 0.25)))
        for ex in (-8, 8):
            pygame.draw.circle(surf, (255, 255, 255), (int(x + ex), int(y - 2)), 5)
            a = math.atan2(self.w.py - y, self.w.px - x - ex)
            pygame.draw.circle(surf, (20, 0, 30), (int(x + ex + math.cos(a) * 2), int(y - 2 + math.sin(a) * 2)), 2)
        font.draw(surf, "0xDEADBEEF", int(x), int(y + 12), (250, 200, 255), align="center", font="tiny",
                  outline=(40, 8, 50))


# ====================================================================== 3. MAN IN THE MIDDLE


class Router(Boss):
    title = "MAN IN THE MIDDLE"
    base_hp = 2400
    r = 24
    PHASES = [(1.0, "p1", "MAN IN THE MIDDLE"), (0.6, "p2", "PACKET INJECTION"), (0.25, "p3", "SIGNAL JAM")]

    def setup(self):
        super().setup()
        self.pulse = [0, 0, 0]

    def wifi(self, w, spread=1.0, count=13, speed=1.25):
        """Three expanding arcs, like the Wi-Fi symbol, each with a gap."""
        a0 = w.aim(self.x, self.y + 10)
        self.pulse[1] = 12
        for ring in range(3):
            n = w.n(count)
            hole = rng.randrange(1, n - 2)
            for i in range(n):
                if i in (hole, hole + 1):
                    continue
                a = a0 - spread + 2 * spread * i / (n - 1)
                w.shoot(self.x, self.y + 12, a, speed, "s", w.c1)
            yield 9

    def p1(self, w):
        return [self.sway(w, 55, 500), self.p1_arcs(w)]

    def p1_arcs(self, w):
        yield 30
        while True:
            yield from self.wifi(w)
            w.audio.play("boss_shot", gap=3)
            yield self.gap(45)

    def p2(self, w):
        return [self.sway(w, 70, 380), self.p2_packets(w), self.p2_arcs(w)]

    def p2_packets(self, w):
        yield 30
        side = 1
        while True:
            side = -side
            x, y = self.x + side * 26, self.y - 16
            self.pulse[0 if side < 0 else 2] = 12
            a = w.aim(x, y)
            for i in range(4):
                w.shoot(x, y, a, 2.3 + i * 0.15, "s", w.c2, needle=True)
            yield self.gap(38)

    def p2_arcs(self, w):
        yield 70
        while True:
            yield from self.wifi(w, 0.8, 11, 1.1)
            yield self.gap(90)

    def p3(self, w):
        return [self.track(w, 0.4, 70), self.p3_streams(w), self.p3_arcs(w)]

    def p3_streams(self, w):
        a = 0.0
        while True:
            for k in range(3):
                b = a + k * TAU / 3
                w.shoot(self.x, self.y, b, 1.5, "s", w.c2)
                w.shoot(self.x, self.y, -b + math.pi, 1.5, "s", "white")
            a += 0.17
            yield self.gap(9)

    def p3_arcs(self, w):
        yield 90
        while True:
            yield from self.wifi(w, 0.6, 9, 1.0)
            yield self.gap(120)

    def animate(self, w):
        self.pulse = [max(0, p - 1) for p in self.pulse]

    def draw(self, surf, art):
        x, y = int(self.x), int(self.y)
        fl = self.flash > 0
        for i, (ax, top) in enumerate(((-26, -34), (0, -40), (26, -34))):
            pygame.draw.line(surf, (12, 10, 24), (x + ax, y - 8), (x + ax, y + top), 5)
            pygame.draw.line(surf, (60, 64, 80), (x + ax, y - 8), (x + ax, y + top), 3)
            g = art.glow_for("cyan", 8 if self.pulse[i] else 4)
            surf.blit(g, (x + ax - g.get_width() // 2, y + top - g.get_height() // 2), special_flags=ADD)
            pygame.draw.circle(surf, (200, 240, 255), (x + ax, y + top), 2)
        pygame.draw.rect(surf, (8, 8, 14), (x - 36, y - 12, 72, 28), border_radius=5)
        pygame.draw.rect(surf, (230, 230, 240) if fl else (34, 38, 52), (x - 35, y - 11, 70, 26), border_radius=4)
        pygame.draw.rect(surf, (60, 66, 86), (x - 35, y - 11, 70, 3), border_radius=2)
        for i in range(6):
            on = (self.t // (6 + i * 3)) % 2
            col = (60, 255, 120) if i < 4 else (255, 170, 40)
            pygame.draw.rect(surf, col if on else (20, 40, 30), (x - 26 + i * 9, y - 2, 4, 3))
        font.draw(surf, "MITM", x, y + 6, (120, 130, 160), align="center", outline=None, font="tiny")
        if self.phase == 2 and self.t % 3 == 0:     # signal jam static
            for _ in range(3):
                yy = rng.randrange(H)
                pygame.draw.line(surf, (40, 60, 80), (0, yy), (W, yy))


# ====================================================================== 4. THERMAL RUNAWAY


class Fan(Boss):
    title = "THERMAL RUNAWAY"
    base_hp = 2600
    r = 22
    home_y = 84
    PHASES = [(1.0, "p1", "THERMAL RUNAWAY"), (0.6, "p2", "HEAT WAVE"), (0.25, "p3", "THROTTLING")]
    BLADES = 5
    RADIUS = 44

    def setup(self):
        super().setup()
        self.rot = 0.0
        self.spin = 0.02
        self.pull = 0.0

    def animate(self, w):
        self.rot += self.spin
        if self.pull and w.player.alive and not self.fleeing:
            dx, dy = self.x - w.player.x, self.y - w.player.y
            d = math.hypot(dx, dy) or 1
            w.player.x += dx / d * self.pull
            w.player.y += dy / d * self.pull
            if self.t % 3 == 0:
                a = rng.uniform(0, TAU)
                rr = rng.uniform(70, 140)
                w.fx.sparks_at(self.x + math.cos(a) * rr, self.y + math.sin(a) * rr, 1, 0.1, "white", (10, 16),
                               spread=0.1, angle=a + math.pi, drag=1.06)

    def tips(self, w, every, speed, blades=None, dir_=1):
        k = 0
        while True:
            k += 1
            for b in range(self.BLADES):
                if blades == "alt" and (b + k) % 2:
                    continue
                a = self.rot + b * TAU / self.BLADES
                tx, ty = self.x + math.cos(a) * self.RADIUS, self.y + math.sin(a) * self.RADIUS
                w.shoot(tx, ty, a + dir_ * 0.9, speed, "s", w.c1)
            yield self.gap(every)

    def p1(self, w):
        return [self.sway(w, 30, 600), self.tips(w, 11, 1.25, "alt")]

    def p2(self, w):
        self.spin = 0.03
        return [self.sway(w, 40, 500), self.tips(w, 14, 1.3), self.p2_waves(w)]

    def p2_waves(self, w):
        yield 40
        while True:
            off = rng.uniform(0, 30)
            for x in range(10, W, 30):
                w.shoot(x + off, -6, math.pi / 2, 1.0, "m", w.c2)
            yield self.gap(100)

    def p3(self, w):
        self.spin = 0.045
        self.pull = 0.32
        return [self.sway(w, 12, 700), self.tips(w, 16, 1.2, None, 1), self.counter(w)]

    def counter(self, w):
        a = 0.0
        while True:
            for k in range(2):
                w.shoot(self.x, self.y, -a + k * math.pi, 1.4, "s", w.c2)
            a += 0.19
            yield self.gap(7)

    def draw(self, surf, art):
        x, y = int(self.x), int(self.y)
        R = self.RADIUS
        pygame.draw.circle(surf, (8, 8, 12), (x, y), R + 8)
        pygame.draw.circle(surf, (58, 62, 74), (x, y), R + 7, 3)
        for k in range(4):
            a = k * TAU / 4 + TAU / 8
            pygame.draw.circle(surf, (90, 94, 110), (int(x + math.cos(a) * (R + 4)), int(y + math.sin(a) * (R + 4))), 2)
        heat = 1 - self.hp / self.max_hp
        blade = (230, 230, 240) if self.flash else (int(70 + 120 * heat), int(76 + 20 * heat), int(92 - 40 * heat))
        for b in range(self.BLADES):
            a = self.rot + b * TAU / self.BLADES
            pts = []
            for u, off in ((10, -0.45), (R, -0.22), (R + 2, 0.05), (14, 0.35)):
                pts.append((x + math.cos(a + off) * u, y + math.sin(a + off) * u))
            pygame.draw.polygon(surf, blade, pts)
            pygame.draw.polygon(surf, (20, 20, 28), pts, 1)
        g = art.glow_for("white" if heat > 0.75 else "orange", 16 if heat > 0.4 else 12)
        surf.blit(g, (x - g.get_width() // 2, y - g.get_height() // 2), special_flags=ADD)
        pygame.draw.circle(surf, (24, 24, 30), (x, y), 11)
        pygame.draw.circle(surf, (255, int(200 - 150 * heat), int(60 - 50 * heat)), (x, y), 7)
        temp = int(62 + 45 * heat)
        font.draw(surf, "%dC" % temp, x, y + R + 12, (255, 160 - int(120 * heat), 80), align="center")


# ====================================================================== 5. KERNEL PANIC


class KernelPanic(Boss):
    title = "KERNEL PANIC"
    base_hp = 3300
    r = 26
    home_y = 80
    PHASES = [(1.0, "p1", "KERNEL PANIC"), (0.7, "p2", "CORE DUMP"), (0.42, "p3", "FATAL EXCEPTION"),
              (0.15, "p4", "SYSTEM HALT")]

    def setup(self):
        super().setup()
        self.cores = [[0.0, 0.0] for _ in range(4)]
        self.core_mode = "orbit"
        self.core_spin = 0.0
        self.cores_pos = [(0.0, 0.0)] * 4

    def animate(self, w):
        self.core_spin += 0.02 if self.phase < 3 else 0.05
        for i, c in enumerate(self.cores):
            if self.core_mode == "orbit":
                a = self.core_spin + i * TAU / 4
                tx, ty = self.x + math.cos(a) * 42, self.y + math.sin(a) * 30
            else:
                tx = W / 2 + (-90, -36, 36, 90)[i]
                ty = 40 + (0, 22, 22, 0)[i]
            c[0] += (tx - c[0]) * 0.08
            c[1] += (ty - c[1]) * 0.08

    def p1(self, w):
        self.core_mode = "orbit"
        return [self.sway(w, 50, 560), self.p1_cores(w), self.p1_rings(w)]

    def p1_cores(self, w):
        yield 40
        i = 0
        while True:
            cx, cy = self.cores[i % 4]
            a = w.aim(cx, cy)
            for k in range(2):
                w.shoot(cx, cy, a, 2.0 + k * 0.4, "s", w.c1, needle=True)
            i += 1
            yield self.gap(16)

    def p1_rings(self, w):
        yield 90
        k = 0
        while True:
            k += 1
            w.ring(self.x, self.y, 14, 1.1, offset=k * 0.13, size="m", color=w.c2)
            yield self.gap(95)

    def p2(self, w):
        self.core_mode = "fixed"
        return [self.sway(w, 30, 500, cy=96), self.p2_sweep(w), self.p2_spiral(w)]

    def p2_sweep(self, w):
        yield 50
        t = 0
        while True:
            t += 1
            for i, (cx, cy) in enumerate(self.cores):
                base = math.pi / 2 + (0.6 if i < 2 else -0.6)
                a = base + math.sin(t * 0.08 + i) * 0.5
                if t % 2 == i % 2:
                    w.shoot(cx, cy, a, 1.7, "s", w.c1)
            yield self.gap(9)

    def p2_spiral(self, w):
        a = 0.0
        while True:
            w.shoot(self.x, self.y, a, 1.3, "m", w.c2)
            w.shoot(self.x, self.y, a + math.pi, 1.3, "m", w.c2)
            a += 0.3
            yield self.gap(10)

    def p3(self, w):
        self.core_mode = "orbit"
        return [self.sway(w, 20, 700, cy=70), self.p3_words(w), self.p3_aim(w)]

    def word(self, w, text, y0=-22, speed=0.85, color="white"):
        """Spell a word in bullets, using the game's own pixel font, and drop it on the player."""
        table = FONTS["big"][0]
        pitch, gapw = 4, 12
        width = len(text) * (5 * pitch + gapw) - gapw
        x0 = clamp(w.px - width / 2 + rng.uniform(-40, 40), 6, W - 6 - width)
        for ci, ch in enumerate(text):
            g = table.get(ch)
            if not g:
                continue
            for gx, gy in g[2]:
                w.shoot(x0 + ci * (5 * pitch + gapw) + gx * pitch, y0 + gy * pitch, math.pi / 2, speed, "s", color)

    def p3_words(self, w):
        yield 30
        words = ["PANIC", "0xDEAD", "NULL", "SEGV", "HALT"]
        i = 0
        while True:
            self.word(w, words[i % len(words)], color=w.c2 if i % 2 else "white")
            i += 1
            yield self.gap(170)

    def p3_aim(self, w):
        yield 80
        while True:
            for cx, cy in self.cores:
                w.shoot(cx, cy, w.aim(cx, cy), 1.6, "s", w.c1)
            yield self.gap(60)

    def p4(self, w):
        self.core_mode = "orbit"
        return [self.sway(w, 45, 360), self.p4_storm(w), self.p1_cores(w)]

    def p4_storm(self, w):
        a = 0.0
        while True:
            for k in range(4):
                w.shoot(self.x, self.y, a + k * TAU / 4, 1.5, "s", w.c2)
            a += 0.13 + 0.05 * math.sin(self.t * 0.01)
            yield self.gap(7)

    def draw(self, surf, art):
        x, y = int(self.x), int(self.y)
        fl = self.flash > 0
        for cx, cy in self.cores:
            pygame.draw.rect(surf, (8, 8, 12), (int(cx) - 7, int(cy) - 7, 14, 14))
            pygame.draw.rect(surf, (230, 230, 240) if fl else (60, 50, 20), (int(cx) - 6, int(cy) - 6, 12, 12))
            g = art.glow_for("yellow", 6)
            surf.blit(g, (int(cx) - g.get_width() // 2, int(cy) - g.get_height() // 2), special_flags=ADD)
        s = 30
        pts = [(x, y - s - 6), (x + s + 6, y), (x, y + s + 6), (x - s - 6, y)]
        pygame.draw.polygon(surf, (8, 8, 12), pts)
        pts2 = [(x, y - s - 4), (x + s + 4, y), (x, y + s + 4), (x - s - 4, y)]
        hot = self.phase >= 3 and (self.t // 5) % 2
        pygame.draw.polygon(surf, (240, 240, 250) if fl else ((160, 40, 30) if hot else (120, 90, 30)), pts2)
        pts3 = [(x, y - s + 8), (x + s - 8, y), (x, y + s - 8), (x - s + 8, y)]
        pygame.draw.polygon(surf, (40, 26, 10), pts3)
        for k in range(-2, 3):
            pygame.draw.line(surf, (90, 66, 26), (x - 16 + abs(k) * 4, y + k * 6), (x + 16 - abs(k) * 4, y + k * 6))
        g = art.glow_for("red" if self.phase >= 3 else "orange", 16)
        surf.blit(g, (x - g.get_width() // 2, y - g.get_height() // 2), special_flags=ADD)
        pygame.draw.circle(surf, (255, 240, 200), (x, y), 6)
        a = math.atan2(self.w.py - y, self.w.px - x)
        pygame.draw.circle(surf, (20, 0, 0), (int(x + math.cos(a) * 2), int(y + math.sin(a) * 2)), 3)


BOSSES = [Rootkit, MemoryLeak, Router, Fan, KernelPanic]


def make(stage, w):
    return BOSSES[stage % len(BOSSES)](w)
