"""The four bosses, one at the end of each round.

  PRIZE WHEEL    L1 CACHE      spins, and whatever it lands on is what you get: bullet rings, forklings,
                               laser spokes, a rampage round the studio, or a jackpot
  CAMERA ONE     L2 CACHE      a studio camera on a crane: sweeps, blinding flashes, a zoom-lens beam;
                               then it snaps off the crane and comes after you
  LAUGH TRACK    L3 CACHE      a reel-to-reel tape machine that laughs at you in HA bullets; break both
                               reels to get at its speaker
  POP-UP KING    MAIN MEMORY   the show's sponsor: an ad window with a crown. Pop-ups, spam, window
                               cascades; at the end it tiles itself into four
"""
import math

import pygame

from overclock import font
from .const import CX, CY, FX0, FX1, FY0, FY1, TAU, W, clamp, rng, scale_rgb
from .enemies import Bouncer, Cambot, Forkling, ForkBomb, Popup, Sign

ADD = pygame.BLEND_ADD


def seg_dist2(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy or 1.0
    t = clamp(((px - ax) * dx + (py - ay) * dy) / L, 0.0, 1.0)
    qx, qy = ax + dx * t, ay + dy * t
    return (px - qx) ** 2 + (py - qy) ** 2


def ray_to_wall(x, y, a):
    """Where a ray from (x, y) at angle a leaves the floor."""
    ca, sa = math.cos(a), math.sin(a)
    ts = []
    if ca > 1e-6: ts.append((FX1 - x) / ca)
    if ca < -1e-6: ts.append((FX0 - x) / ca)
    if sa > 1e-6: ts.append((FY1 - y) / sa)
    if sa < -1e-6: ts.append((FY0 - y) / sa)
    t = min(t for t in ts if t > 0) if ts else 300
    return x + ca * t, y + sa * t


class Beam:
    """A straight hazard: a warning line first, then a beam that hurts."""
    __slots__ = ("ax", "ay", "bx", "by", "warn", "live", "width", "col", "t")

    def __init__(self, ax, ay, bx, by, warn=50, live=30, width=4, col=(255, 60, 90)):
        self.ax, self.ay, self.bx, self.by = ax, ay, bx, by
        self.warn, self.live, self.width, self.col = warn, live, width, col
        self.t = 0

    @property
    def hot(self):
        return self.warn <= self.t < self.warn + self.live

    @property
    def done(self):
        return self.t >= self.warn + self.live

    def draw(self, surf, tick):
        if self.t < self.warn:
            if (tick // 3) % 2:
                pygame.draw.line(surf, scale_rgb(self.col, 0.7), (self.ax, self.ay), (self.bx, self.by), 1)
        elif self.hot:
            w = self.width
            pygame.draw.line(surf, scale_rgb(self.col, 0.5), (self.ax, self.ay), (self.bx, self.by), w + 4)
            pygame.draw.line(surf, self.col, (self.ax, self.ay), (self.bx, self.by), w)
            pygame.draw.line(surf, (255, 255, 255), (self.ax, self.ay), (self.bx, self.by), max(1, w // 3))


class Boss:
    NAME = "?"
    HP = 1000
    SONG = "boss"
    INTRO = "SAY HELLO TO OUR NEXT GUEST!"

    def __init__(self, w):
        n = sum(1 for p in w.players if p.joined and not p.out)
        self.hp = self.max_hp = self.HP * w.run.diff["boss_hp"] * (1 + 0.5 * w.loop) * (1 + 0.6 * (n - 1))
        self.dead = False
        self.gone = False
        self.dying = 0
        self.t = 0
        self.st = 0
        self.flash = 0
        self.state = "enter"
        self.invuln = False
        self.armor = 1.0               # damage taken multiplier
        self.x, self.y = CX, FY0 - 40
        self.beams = []
        self.touch_r = 0
        w.banner_show(self.NAME, (255, 70, 80), 130, "BOSS")
        w.say(self.INTRO, 3, 150)
        w.audio.play("warn", gap=1)
        w.led("warning", CX)

    # ------------------------------------------------------------ the world calls these
    def begin(self, w):
        self.state, self.st = "fight", 0
        w.audio.song(self.SONG)

    def tick(self, w):
        self.t += 1
        self.st += 1
        if self.flash:
            self.flash -= 1
        for b in self.beams:
            b.t += 1
        self.beams = [b for b in self.beams if not b.done]
        if self.dead:
            self.tick_dying(w)
            return
        self.think(w)

    def think(self, w):
        pass

    def hitboxes(self):
        return []

    def targets(self):
        """The parts worth shooting right now (the bot aims at these)."""
        return [] if self.invuln else self.hitboxes()

    def shot_hit(self, w, s):
        for x, y, r, part in self.hitboxes():
            if (s.x - x) ** 2 + (s.y - y) ** 2 < (r + s.r) ** 2:
                self.take(w, part, s.dmg, s.owner, s.x, s.y)
                return True
        return False

    def take(self, w, part, dmg, owner, x=None, y=None):
        if self.dead:
            return
        if self.invuln:
            if x is not None and rng.random() < 0.3:
                w.fx.sparks_at(x, y, 2, 1.5, "white", life=(4, 8))
            w.audio.play("clank", gap=6)
            return
        dmg *= self.armor * self.part_mult(part)
        self.hp -= dmg
        self.flash = 3
        self.on_hit(w, part, dmg, owner)
        w.audio.play("hit", gap=2)
        if owner is not None:
            w.add_score(owner, int(dmg * 10))
        if self.hp <= 0:
            self.die(w, owner)

    def part_mult(self, part):
        return 1.0

    def on_hit(self, w, part, dmg, owner):
        pass

    def blast(self, w, x, y, r, dmg, owner):
        for hx, hy, hr, part in self.hitboxes():
            if (hx - x) ** 2 + (hy - y) ** 2 < (r + hr) ** 2:
                self.take(w, part, dmg, owner)
                return

    def bombed(self, w, p):
        for hx, hy, hr, part in self.hitboxes():
            self.take(w, part, 28, p)
            return

    def orbit_hit(self, w, p, bx, by):
        if w.tick_n % 8:
            return
        for hx, hy, hr, part in self.hitboxes():
            if (hx - bx) ** 2 + (hy - by) ** 2 < (hr + 4) ** 2:
                self.take(w, part, 1.5 * p.dmg_mult(), p)
                return

    def touches(self, px, py, r):
        for b in self.beams:
            if b.hot and seg_dist2(px, py, b.ax, b.ay, b.bx, b.by) < (b.width / 2 + r) ** 2:
                return True
        return self.body_touch(px, py, r)

    def body_touch(self, px, py, r):
        if self.state == "enter" or self.dead:
            return False
        for x, y, hr, part in self.hitboxes():
            if (px - x) ** 2 + (py - y) ** 2 < (hr * 0.8 + r) ** 2:
                return True
        return False

    def die(self, w, owner):
        self.dead = True
        self.dying = 0
        self.beams.clear()
        bonus = 30000 * (w.round + 1)
        for p in w.players:
            if p.joined and not p.out:
                w.add_score(p, bonus)
        w.fx.text(self.x, self.y + 20, "BOSS BONUS %d" % int(bonus * w.run.diff["score"]), (255, 230, 120), 150)
        w.fx.shake = 8

    def tick_dying(self, w):
        self.dying += 1
        if self.dying < 150 and self.dying % 7 == 0:
            boxes = self.hitboxes() or [(self.x, self.y, 20, None)]
            x, y, r, _ = rng.choice(boxes)
            w.fx.explode(x + rng.uniform(-r, r), y + rng.uniform(-r, r), 2.0, rng.choice(("orange", "red", "yellow")))
            w.audio.play("boom_m", gap=4)
        if self.dying == 150:
            w.fx.explode(self.x, self.y, 8.0, "orange")
            w.fx.shake = 10
            w.audio.play("boom_l", gap=1)
            w.audio.play("applause", gap=1)
            for _ in range(14):
                w.drop_pickup("coin", self.x + rng.uniform(-30, 30), self.y + rng.uniform(-20, 20))
            for _ in range(3):
                w.drop_pickup("prize", self.x + rng.uniform(-40, 40), self.y + rng.uniform(0, 40))
            self.gone = True

    def draw_under(self, surf, w):
        pass

    def draw(self, surf, w):
        pass

    def draw_over(self, surf, w):
        for b in self.beams:
            b.draw(surf, w.tick_n)

    def dying_hidden(self):
        return self.gone


# ====================================================================== PRIZE WHEEL

SEGMENTS = ["RING", "FORKS", "LASERS", "ROLL", "RING", "JACKPOT", "FORKS", "LASERS"]
SEG_COL = [(255, 70, 90), (255, 200, 60), (90, 200, 255), (180, 90, 255), (255, 120, 40), (110, 240, 120),
           (255, 90, 200), (70, 120, 255)]


class Wheel(Boss):
    NAME = "PRIZE WHEEL"
    HP = 620
    INTRO = "SPIN THE WHEEL! WHAT WILL IT BE?"
    R = 30

    def __init__(self, w):
        super().__init__(w)
        self.x, self.y = CX, FY0 - 40
        self.home = (CX, FY0 + 62)
        self.a = 0.0
        self.spin = 0.0
        self.mode = "spin"
        self.mode_t = 0
        self.pick = None
        self.vx = self.vy = 0.0
        self.spokes = 0.0

    def think(self, w):
        hard = self.hp < self.max_hp * 0.5
        if self.state == "enter":
            self.y += (self.home[1] - self.y) * 0.05
            self.a += 0.05
            return
        self.mode_t += 1
        m = self.mode
        if m == "spin":
            if self.mode_t == 1:
                self.spin = rng.uniform(0.32, 0.42)
                w.audio.play("ratchet", gap=1)
            self.spin *= 0.975 if not hard else 0.968
            self.a += self.spin
            if self.mode_t % 6 == 0 and self.spin > 0.05:
                w.audio.play("tick", gap=2)
            if hard and self.mode_t % 20 == 0:
                for i in range(6):
                    w.shoot(self.x, self.y, self.a + i * TAU / 6, 1.4, "s", "yellow")
            if self.spin < 0.012:
                seg = int(((-math.pi / 2 - self.a) % TAU) / (TAU / 8)) % 8
                self.pick = SEGMENTS[seg]
                self.mode, self.mode_t = self.pick, 0
                w.banner_show(self.pick + "!", SEG_COL[seg], 70, "THE WHEEL SAYS")
                w.audio.play("ding", gap=1)
        elif m == "RING":
            if self.mode_t in (20, 55, 90) or hard and self.mode_t in (37, 72):
                n = 16 if not hard else 20
                off = self.mode_t * 0.13
                for i in range(n):
                    w.shoot(self.x, self.y, off + i * TAU / n, 1.5, "m", "pink")
                w.audio.play("boss_shot", gap=2)
            if self.mode_t > 120:
                self.next(w)
        elif m == "FORKS":
            if self.mode_t == 10:
                sides = rng.sample(["E", "W", "S"], 2 if not hard else 3)
                for s in sides:
                    w.queues[s].extend([Forkling] * (6 if not hard else 8))
                if hard:
                    w.queues["S"].append(ForkBomb)
            if self.mode_t % 30 == 0:
                w.shoot(self.x, self.y + 20, w.aim_at(self.x, self.y + 20), 1.6, "m", "orange")
            if self.mode_t > 150:
                self.next(w)
        elif m == "LASERS":
            if self.mode_t == 1:
                self.spokes = self.a
                w.audio.play("charge", gap=1)
            n = 4 if not hard else 6
            rate = 0.011 if not hard else 0.015
            if self.mode_t > 50:
                self.spokes += rate
            self.beams.clear()
            for i in range(n):
                a = self.spokes + i * TAU / n
                ex, ey = ray_to_wall(self.x, self.y, a)
                b = Beam(self.x + math.cos(a) * self.R, self.y + math.sin(a) * self.R, ex, ey, warn=50, live=999, width=4,
                         col=(90, 200, 255))
                b.t = self.mode_t
                self.beams.append(b)
            if self.mode_t == 50:
                w.audio.play("beam", gap=1)
            if self.mode_t > 220:
                self.beams.clear()
                self.next(w)
        elif m == "ROLL":
            if self.mode_t == 1:
                a = w.aim_at(self.x, self.y)
                sp = 2.0 if not hard else 2.5
                self.vx, self.vy = math.cos(a) * sp, math.sin(a) * sp
                self.armor = 0.35
                w.audio.play("charge2", gap=1)
            self.x += self.vx
            self.y += self.vy
            self.a += math.hypot(self.vx, self.vy) / self.R
            if self.x < FX0 + self.R or self.x > FX1 - self.R:
                self.vx = -self.vx
                self.x = clamp(self.x, FX0 + self.R, FX1 - self.R)
                w.fx.shake = max(w.fx.shake, 3)
                w.audio.play("thud", gap=2)
            if self.y < FY0 + self.R or self.y > FY1 - self.R:
                self.vy = -self.vy
                self.y = clamp(self.y, FY0 + self.R, FY1 - self.R)
                w.fx.shake = max(w.fx.shake, 3)
                w.audio.play("thud", gap=2)
            if self.mode_t % 24 == 0:
                w.shoot(self.x, self.y, rng.uniform(0, TAU), 0.9, "s", "violet")
            if self.mode_t > 260:
                self.mode, self.mode_t = "home", 0
                self.armor = 1.0
        elif m == "home":
            hx, hy = self.home
            self.x += (hx - self.x) * 0.06
            self.y += (hy - self.y) * 0.06
            self.a += 0.05
            if abs(self.x - hx) + abs(self.y - hy) < 2:
                self.next(w)
        elif m == "JACKPOT":
            if self.mode_t == 10:
                for _ in range(4):
                    x, y = w.free_spot(30)
                    w.drop_pickup("prize", x, y)
                for _ in range(8):
                    w.drop_pickup("coin", self.x + rng.uniform(-20, 20), self.y + 30)
                w.say("JACKPOT! FREE PRIZES FOR EVERYONE!", 2)
                w.audio.play("jackpot", gap=1)
            if self.mode_t % 16 == 0 and self.mode_t > 40:
                a = self.mode_t * 0.31
                for i in range(3):
                    w.shoot(self.x, self.y, a + i * TAU / 3, 1.3, "s", "lime")
            if self.mode_t > 150:
                self.next(w)

    def next(self, w):
        self.mode, self.mode_t = "spin", 0

    def hitboxes(self):
        return [(self.x, self.y, self.R, "wheel")]

    def draw(self, surf, w):
        if self.gone:
            return
        x, y, R = int(self.x), int(self.y), self.R
        white = self.flash and self.flash % 2
        for i in range(8):
            a0 = self.a + i * TAU / 8
            pts = [(x, y)] + [(x + math.cos(a0 + k * TAU / 32) * R, y + math.sin(a0 + k * TAU / 32) * R)
                              for k in range(5)]
            pygame.draw.polygon(surf, (255, 255, 255) if white else SEG_COL[i], pts)
            pygame.draw.line(surf, (30, 20, 40), (x, y), pts[1], 1)
            # a little icon on each wedge
            ma = a0 + TAU / 16
            ix, iy = x + math.cos(ma) * R * 0.66, y + math.sin(ma) * R * 0.66
            pygame.draw.circle(surf, (255, 255, 255), (int(ix), int(iy)), 2)
        pygame.draw.circle(surf, (250, 240, 220), (x, y), R, 2)
        for i in range(16):                       # bulbs on the rim
            a = self.a * 0.5 + i * TAU / 16
            on = (i + w.tick_n // 5) % 2
            surf.fill((255, 240, 150) if on else (120, 90, 40), (x + math.cos(a) * (R + 2) - 1,
                                                                   y + math.sin(a) * (R + 2) - 1, 2, 2))
        pygame.draw.circle(surf, (40, 30, 60), (x, y), 9)
        pygame.draw.circle(surf, (255, 210, 70), (x, y), 9, 2)
        eye = (255, 80, 80) if self.mode in ("ROLL", "LASERS") else (255, 255, 255)
        surf.fill(eye, (x - 4, y - 2, 2, 2))
        surf.fill(eye, (x + 2, y - 2, 2, 2))
        pygame.draw.line(surf, eye, (x - 3, y + 3), (x + 3, y + 3))
        if self.mode != "ROLL" and self.state != "enter":
            pygame.draw.polygon(surf, (255, 255, 255), [(x - 5, y - R - 9), (x + 5, y - R - 9), (x, y - R - 1)])
            pygame.draw.polygon(surf, (230, 40, 60), [(x - 3, y - R - 8), (x + 3, y - R - 8), (x, y - R - 3)])


# ====================================================================== CAMERA ONE

class Camera(Boss):
    NAME = "CAMERA ONE"
    HP = 760
    INTRO = "SMILE! YOU'RE ON CAMERA ONE!"

    def __init__(self, w):
        super().__init__(w)
        self.pivot = (CX, FY0 - 20)
        self.arm = -math.pi / 2 - 0.0     # straight down is pi/2
        self.arm = math.pi / 2
        self.length = 10.0
        self.target_len = 92.0
        self.swing = 0.0
        self.lens = math.pi / 2
        self.mode, self.mode_t = "sweep", 0
        self.free = False
        self.vx = self.vy = 0.0
        self.charge = 0
        self.flash_screen = 0
        self.order = ["sweep", "flash", "zoom", "sweep", "cambots", "zoom", "flash"]
        self.oi = 0
        self.update_pos()

    def update_pos(self):
        if not self.free:
            px, py = self.pivot
            self.x = px + math.cos(self.arm) * self.length
            self.y = py + math.sin(self.arm) * self.length

    def think(self, w):
        if self.state == "enter":
            self.length += (self.target_len - self.length) * 0.04
            self.update_pos()
            return
        if not self.free and self.hp < self.max_hp * 0.5:
            self.free = True
            self.mode, self.mode_t = "snap", 0
            self.beams.clear()
            w.banner_show("CUT TO HANDHELD!", (255, 70, 80), 80, "CAMERA ONE")
            w.say("IT'S OFF THE CRANE! RUN!", 3)
            w.audio.play("boom_m", gap=1)
            w.fx.explode(self.pivot[0] + math.cos(self.arm) * 40, self.pivot[1] + math.sin(self.arm) * 40, 2, "orange")
        p = w.nearest_player(self.x, self.y)
        want = math.atan2(p.y - self.y, p.x - self.x) if p else math.pi / 2
        d = (want - self.lens + math.pi) % TAU - math.pi
        self.lens += clamp(d, -0.06, 0.06)
        self.mode_t += 1
        m = self.mode
        if not self.free:
            if m != "zoom":
                self.swing += 0.012
                self.arm = math.pi / 2 + math.sin(self.swing) * 0.85
            self.update_pos()
        else:
            self.roam(w, p)
        if m == "sweep":
            if self.mode_t % (34 if not self.free else 26) == 0:
                for i in range(3):
                    w.shoot(self.x, self.y, self.lens + (i - 1) * 0.2, 1.8, "m", "white")
                w.audio.play("flashbulb", gap=3)
            if self.mode_t > 200:
                self.next(w)
        elif m == "flash":
            self.charge = self.mode_t
            if self.mode_t == 1:
                w.audio.play("charge", gap=1)
            if self.mode_t == 70:
                self.flash_screen = 12
                n = 24 if not self.free else 28
                for i in range(n):
                    w.shoot(self.x, self.y, i * TAU / n + self.t * 0.1, 1.5, "m", "yellow")
                for i in range(5):
                    w.shoot(self.x, self.y, self.lens + (i - 2) * 0.12, 2.4, "s", "white")
                w.audio.play("flash", gap=1)
                w.fx.flash(self.x, self.y, 32, "white", 12)
            if self.mode_t > 110:
                self.charge = 0
                self.next(w)
        elif m == "zoom":
            if self.mode_t == 1:
                w.say("ZOOM IN!", 1, 60)
                w.audio.play("charge", gap=1)
            if self.mode_t < 70:
                ex, ey = ray_to_wall(self.x, self.y, self.lens)
                self.beams = [Beam(self.x, self.y, ex, ey, warn=999, live=0, col=(255, 60, 60))]
            elif self.mode_t == 85:
                ex, ey = ray_to_wall(self.x, self.y, self.lens)
                self.beams = [Beam(self.x, self.y, ex, ey, warn=0, live=36, width=7, col=(255, 90, 120))]
                w.audio.play("beam", gap=1)
                w.fx.shake = 4
            elif 70 <= self.mode_t < 85:
                self.beams = []
            if self.mode_t > 125:
                self.beams = []
                self.next(w)
        elif m == "cambots":
            if self.mode_t == 10:
                for s in ("E", "W"):
                    w.queues[s].extend([Cambot] * (1 if not self.free else 2))
                w.queues["S"].extend([Forkling] * 8)
            if self.mode_t % 40 == 0:
                w.shoot(self.x, self.y, self.lens, 2.0, "m", "white")
            if self.mode_t > 120:
                self.next(w)
        elif m == "snap":
            if self.mode_t > 60:
                self.next(w)

    def roam(self, w, p):
        tx, ty = (p.x, p.y - 70) if p else (CX, FY0 + 60)
        tx += math.sin(self.t * 0.02) * 60
        ty = clamp(ty, FY0 + 25, FY1 - 60)
        self.vx += (clamp((tx - self.x) * 0.02, -1.5, 1.5) - self.vx) * 0.05
        self.vy += (clamp((ty - self.y) * 0.02, -1.5, 1.5) - self.vy) * 0.05
        if self.mode != "zoom" or self.mode_t < 70:
            self.x = clamp(self.x + self.vx, FX0 + 16, FX1 - 16)
            self.y = clamp(self.y + self.vy, FY0 + 14, FY1 - 14)

    def next(self, w):
        self.oi = (self.oi + 1) % len(self.order)
        self.mode, self.mode_t = self.order[self.oi], 0

    def hitboxes(self):
        return [(self.x, self.y, 13, "head")]

    def part_mult(self, part):
        return 1.0

    def draw_under(self, surf, w):
        if self.free or self.gone:
            return
        px, py = self.pivot
        ex, ey = self.x, self.y
        pygame.draw.line(surf, (30, 30, 44), (px, py), (ex, ey), 7)
        pygame.draw.line(surf, (90, 94, 120), (px, py), (ex, ey), 3)
        for k in range(1, 6):
            t = k / 6
            surf.fill((255, 200, 60), (px + (ex - px) * t - 1, py + (ey - py) * t - 1, 2, 2))

    def draw(self, surf, w):
        if self.gone:
            return
        x, y = int(self.x), int(self.y)
        body = pygame.Surface((30, 22), pygame.SRCALPHA)
        white = self.flash and self.flash % 2
        pygame.draw.rect(body, (255, 255, 255) if white else (60, 64, 84), (2, 2, 26, 18), border_radius=3)
        pygame.draw.rect(body, (110, 116, 150), (2, 2, 26, 5), border_radius=2)
        font.draw(body, "ON AIR" if (w.tick_n // 15) % 2 else "", 15, 9, (255, 60, 60), align="center", outline=None)
        pygame.draw.rect(body, (10, 8, 22), (2, 2, 26, 18), 1, border_radius=3)
        rot = pygame.transform.rotate(body, -math.degrees(self.lens) + 0)
        surf.blit(rot, (x - rot.get_width() // 2, y - rot.get_height() // 2))
        lx, ly = x + math.cos(self.lens) * 13, y + math.sin(self.lens) * 13
        pygame.draw.circle(surf, (20, 20, 30), (int(lx), int(ly)), 8)
        lens_col = (90, 170, 255) if not self.charge else (255, 255, min(255, 120 + self.charge * 2))
        pygame.draw.circle(surf, lens_col, (int(lx), int(ly)), 6)
        pygame.draw.circle(surf, (255, 255, 255), (int(lx) - 2, int(ly) - 2), 2)
        if self.charge:
            g = w.art.glow_for("white", min(24, 4 + self.charge // 3))
            surf.blit(g, (int(lx) - g.get_width() // 2, int(ly) - g.get_height() // 2), special_flags=ADD)

    def draw_over(self, surf, w):
        super().draw_over(surf, w)
        if self.flash_screen:
            self.flash_screen -= 1
            fl = pygame.Surface((W, FY1 - FY0 + 16))
            v = 12 * self.flash_screen          # a soft flash: the bullets it fires stay visible
            fl.fill((v, v, v))
            surf.blit(fl, (0, FY0 - 8), special_flags=ADD)


# ====================================================================== LAUGH TRACK

class LaughTrack(Boss):
    NAME = "LAUGH TRACK"
    HP = 900
    INTRO = "AND NOW, A STUDIO AUDIENCE FAVOURITE... THE LAUGH TRACK!"

    def __init__(self, w):
        super().__init__(w)
        self.x, self.y = CX, FY0 - 50
        self.home_y = FY0 + 34
        self.reels = [{"x": -32, "hp": self.max_hp * 0.3, "max": self.max_hp * 0.3, "a": 0.0, "alive": True},
                      {"x": 32, "hp": self.max_hp * 0.3, "max": self.max_hp * 0.3, "a": 1.0, "alive": True}]
        self.mode, self.mode_t = "ha", 0
        self.vx = 0.6
        self.spiral = 0.0
        self.order = ["ha", "gap", "signs", "ha", "gap", "wave"]
        self.oi = 0

    def reels_alive(self):
        return [r for r in self.reels if r["alive"]]

    def think(self, w):
        if self.state == "enter":
            self.y += (self.home_y - self.y) * 0.05
            return
        for r in self.reels:
            r["a"] += 0.08 if r["alive"] else 0.0
        exposed = not self.reels_alive()
        if exposed:
            self.x += self.vx
            if self.x < FX0 + 60 or self.x > FX1 - 60:
                self.vx = -self.vx
        self.mode_t += 1
        m = self.mode
        fast = 1.0 if not exposed else 1.4
        if m == "ha":
            if self.mode_t % max(3, int(7 / fast)) == 0:
                self.spiral += 0.37
                for r in self.reels_alive() or [{"x": 0}]:
                    rx, ry = self.x + r["x"], self.y - 2
                    for k in ((0, 1) if exposed else (0,)):
                        w.shoot_img(rx, ry, self.spiral + k * math.pi + (r["x"] > 0) * math.pi / 2,
                                    1.35, w.art.ha, 4, "ha")
                if self.mode_t % 21 == 0:
                    w.audio.play("laugh", gap=8)
            if self.mode_t > 170:
                self.next(w)
        elif m == "gap":
            if self.mode_t in (20, 70) or exposed and self.mode_t == 45:
                aim = w.aim_at(self.x, self.y + 14)
                n = 22
                for i in range(n):
                    a = aim + math.pi + i * TAU / n           # a ring with a gap where you're standing
                    if abs(((a - aim + math.pi) % TAU) - math.pi) < 0.42:
                        continue
                    w.shoot(self.x, self.y + 14, a, 1.25, "m", "yellow")
                w.audio.play("laugh", gap=1)
            if self.mode_t > 110:
                self.next(w)
        elif m == "signs":
            if self.mode_t == 10:
                for s in rng.sample(["E", "W", "S"], 2):
                    w.queues[s].append(Sign)
                if exposed:
                    w.queues["S"].extend([Forkling] * 8)
                w.say("APPLAUSE, EVERYBODY!", 1, 80)
                w.audio.play("applause", gap=1)
            if self.mode_t % 30 == 0:
                w.shoot_img(self.x, self.y + 14, w.aim_at(self.x, self.y + 14), 1.8, w.art.ha, 4, "ha")
            if self.mode_t > 100:
                self.next(w)
        elif m == "wave":
            if self.mode_t % 5 == 0:
                for side in (-1, 1):
                    a = math.pi / 2 + side * (0.6 + 0.5 * math.sin(self.mode_t * 0.06))
                    w.shoot_img(self.x + side * 20, self.y + 10, a, 1.6, w.art.ha, 4, "ha")
            if self.mode_t > 150:
                self.next(w)

    def next(self, w):
        self.oi = (self.oi + 1) % len(self.order)
        self.mode, self.mode_t = self.order[self.oi], 0

    def hitboxes(self):
        out = [(self.x + r["x"], self.y - 2, 15, i) for i, r in enumerate(self.reels) if r["alive"]]
        out.append((self.x, self.y + 14, 11, "core"))
        return out

    def targets(self):
        boxes = self.hitboxes()
        return boxes[:-1] if self.reels_alive() else boxes

    def take(self, w, part, dmg, owner, x=None, y=None):
        if self.dead:
            return
        if part == "core" and self.reels_alive():
            if x is not None and rng.random() < 0.3:
                w.fx.sparks_at(x, y, 2, 1.5, "white", life=(4, 8))
            w.audio.play("clank", gap=6)
            return
        if isinstance(part, int):
            r = self.reels[part]
            r["hp"] -= dmg
            self.hp -= dmg
            self.flash = 3
            w.audio.play("hit", gap=2)
            if owner is not None:
                w.add_score(owner, int(dmg * 10))
            if r["hp"] <= 0:
                r["alive"] = False
                self.hp = min(self.hp, self.max_hp - sum(q["max"] for q in self.reels if not q["alive"]))
                w.fx.explode(self.x + r["x"], self.y, 3.0, "orange")
                w.audio.play("boom_m", gap=1)
                w.say("THE REEL'S GONE! GET THE SPEAKER!" if not self.reels_alive() else "ONE REEL DOWN!", 2)
                if owner is not None:
                    w.add_score(owner, 10000)
            return
        super().take(w, part, dmg, owner, x, y)

    def body_touch(self, px, py, r):
        if self.state == "enter" or self.dead:
            return False
        return abs(px - self.x) < 52 + r and abs(py - self.y) < 20 + r

    def draw(self, surf, w):
        if self.gone:
            return
        x, y = int(self.x), int(self.y)
        white = self.flash and self.flash % 2
        body = (255, 255, 255) if white else (150, 110, 70)
        pygame.draw.rect(surf, (10, 8, 22), (x - 54, y - 20, 108, 44), border_radius=6)
        pygame.draw.rect(surf, body, (x - 52, y - 18, 104, 40), border_radius=5)
        pygame.draw.rect(surf, (110, 76, 44), (x - 52, y + 10, 104, 12), border_radius=4)
        # tape between the reels
        alive = self.reels_alive()
        if len(alive) == 2:
            pygame.draw.line(surf, (60, 30, 20), (x - 32, y - 16), (x + 32, y - 16), 2)
        for i, r in enumerate(self.reels):
            rx, ry = x + r["x"], y - 2
            if r["alive"]:
                pygame.draw.circle(surf, (10, 8, 22), (rx, ry), 16)
                pygame.draw.circle(surf, (200, 200, 210), (rx, ry), 15)
                pygame.draw.circle(surf, (70, 40, 30), (rx, ry), 11)
                for k in range(3):
                    a = r["a"] + k * TAU / 3
                    pygame.draw.circle(surf, (230, 230, 240), (int(rx + math.cos(a) * 7), int(ry + math.sin(a) * 7)), 3)
                pygame.draw.circle(surf, (230, 230, 240), (rx, ry), 3)
                k = r["hp"] / r["max"]
                surf.fill((40, 20, 20), (rx - 12, ry + 17, 24, 2))
                surf.fill((255, 90, 90), (rx - 12, ry + 17, int(24 * k), 2))
            else:
                pygame.draw.circle(surf, (30, 26, 30), (rx, ry), 12)
                if (w.tick_n // 4) % 3 == 0:
                    w.fx.sparks_at(rx + rng.uniform(-6, 6), ry, 1, 0.8, "orange", life=(6, 12))
        # speaker grille with a grin; it opens up once the reels are gone
        open_ = not alive
        sc = (255, 80, 90) if open_ else (60, 50, 50)
        pygame.draw.circle(surf, (10, 8, 22), (x, y + 14), 11)
        pygame.draw.circle(surf, sc, (x, y + 14), 10)
        for k in range(-6, 7, 3):
            pygame.draw.line(surf, scale_rgb(sc, 0.5), (x + k, y + 6), (x + k, y + 22))
        if open_:
            pygame.draw.arc(surf, (255, 255, 255), (x - 7, y + 8, 14, 10), math.pi, TAU, 2)
        # VU meters
        for i, s in enumerate((-1, 1)):
            mx = x + s * 46
            lvl = int(4 + 4 * abs(math.sin(w.tick_n * 0.2 + i)))
            for k in range(8):
                c = (90, 255, 120) if k < 5 else (255, 220, 60) if k < 7 else (255, 70, 70)
                surf.fill(c if k < lvl else (30, 30, 30), (mx - 2, y + 6 - k * 3, 4, 2))


# ====================================================================== POP-UP KING

class King(Boss):
    NAME = "POP-UP KING"
    HP = 1350
    SONG = "final"
    INTRO = "OUR SPONSOR! THE POP-UP KING HIMSELF! WAIT, THAT'S NOT IN THE SCRIPT..."

    def __init__(self, w):
        super().__init__(w)
        self.x, self.y = CX, FY0 + 64
        self.open_t = 0
        self.mode, self.mode_t = "spam", 0
        self.order = ["spam", "popups", "cascade", "spam", "cursor", "cascade"]
        self.oi = 0
        self.vx = 0.7
        self.tiles = None              # the last phase: four little kings
        self.cascade = []

    def think(self, w):
        if self.state == "enter":
            self.open_t = min(40, self.open_t + 1)
            return
        if self.tiles is None and self.hp < self.max_hp * 0.3:
            self.tile(w)
        self.mode_t += 1
        if self.tiles is not None:
            self.think_tiles(w)
            return
        hard = self.hp < self.max_hp * 0.65
        self.x += self.vx * (1.4 if hard else 1.0)
        if self.x < FX0 + 40 or self.x > FX1 - 40:
            self.vx = -self.vx
        self.y = FY0 + 64 + math.sin(self.t * 0.03) * 16
        m = self.mode
        if m == "spam":
            if self.mode_t % (10 if hard else 14) == 0:
                aim = w.aim_at(self.x, self.y + 20)
                n = 5 if hard else 3
                for i in range(n):
                    w.shoot(self.x, self.y + 20, aim + (i - (n - 1) / 2) * 0.18, 1.7, "m", "pink")
                w.audio.play("boss_shot", gap=3)
            if self.mode_t > 160:
                self.next(w)
        elif m == "popups":
            if self.mode_t == 10:
                live = sum(1 for e in w.enemies if isinstance(e, Popup))
                for _ in range(max(0, (3 if hard else 2) - live)):
                    x, y = w.free_spot(30)
                    w.spawn(Popup, x, y)
                w.say("A WORD FROM OUR SPONSOR!", 1, 80)
                w.audio.play("popup", gap=1)
            if self.mode_t % 24 == 0:
                for i in range(8):
                    w.shoot(self.x, self.y, self.mode_t * 0.1 + i * TAU / 8, 1.3, "s", "violet")
            if self.mode_t > 120:
                self.next(w)
        elif m == "cascade":
            if self.mode_t == 1:
                self.make_cascade(w, hard)
                w.audio.play("charge", gap=1)
            if self.mode_t > 150:
                self.next(w)
        elif m == "cursor":
            if self.mode_t % 40 == 10:
                for s in (-1, 1):
                    b = w.shoot(self.x + s * 20, self.y + 10, w.aim_at(self.x, self.y), 1.0, "l", "white")
                    if b is not None:
                        b.kind = "homing"
            if self.mode_t == 60 and hard:
                w.queues[rng.choice(["E", "W"])].append(Bouncer)
            if self.mode_t > 140:
                self.next(w)
        # homing cursors steer a little
        for b in w.bullets:
            if b.kind == "homing":
                a = math.atan2(b.vy, b.vx)
                want = w.aim_at(b.x, b.y)
                d = (want - a + math.pi) % TAU - math.pi
                a += clamp(d, -0.03, 0.03)
                sp = math.hypot(b.vx, b.vy)
                b.vx, b.vy = math.cos(a) * sp, math.sin(a) * sp

    def make_cascade(self, w, hard):
        """Windows open one after another in a line across the studio: each a hot rectangle for a moment."""
        p = w.nearest_player(CX, CY)
        diag = rng.choice((1, -1))
        self.beams.clear()
        n = 8 if not hard else 10
        for i in range(n):
            t = i / (n - 1)
            x = FX0 + 14 + (FX1 - FX0 - 28) * (t if diag > 0 else 1 - t)
            y = FY0 + 40 + (FY1 - FY0 - 70) * t
            if p is not None and i == n // 2:
                x, y = (x + p.x) / 2, (y + p.y) / 2
            b = Beam(x - 12, y, x + 12, y, warn=40 + i * 6, live=26, width=14, col=(80, 140, 255))
            self.beams.append(b)

    def tile(self, w):
        hp = self.hp / 4
        self.tiles = []
        for i, (dx, dy) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
            self.tiles.append({"x": self.x + dx * 16, "y": self.y + dy * 12, "vx": dx * 1.3, "vy": dy * 1.1,
                               "hp": hp, "alive": True, "cool": 30 + i * 15})
        self.beams.clear()
        w.banner_show("TILE WINDOWS!", (255, 70, 80), 90, "POP-UP KING")
        w.say("HE'S SPLITTING UP! CLOSE THEM ALL!", 3)
        w.audio.play("popup", gap=1)

    def think_tiles(self, w):
        for t in self.tiles:
            if not t["alive"]:
                continue
            t["x"] += t["vx"]
            t["y"] += t["vy"]
            if t["x"] < FX0 + 16 or t["x"] > FX1 - 16:
                t["vx"] = -t["vx"]
            if t["y"] < FY0 + 12 or t["y"] > FY1 - 12:
                t["vy"] = -t["vy"]
            t["x"] = clamp(t["x"], FX0 + 16, FX1 - 16)
            t["y"] = clamp(t["y"], FY0 + 12, FY1 - 12)
            t["cool"] -= 1
            if t["cool"] <= 0:
                t["cool"] = rng.randint(70, 100)
                aim = w.aim_at(t["x"], t["y"])
                for i in range(3):
                    w.shoot(t["x"], t["y"], aim + (i - 1) * 0.25, 1.6, "m", "pink")
        live = [t for t in self.tiles if t["alive"]]
        if live:
            self.x = sum(t["x"] for t in live) / len(live)
            self.y = sum(t["y"] for t in live) / len(live)

    def next(self, w):
        self.oi = (self.oi + 1) % len(self.order)
        self.mode, self.mode_t = self.order[self.oi], 0

    def hitboxes(self):
        if self.tiles is not None:
            return [(t["x"], t["y"], 10, i) for i, t in enumerate(self.tiles) if t["alive"]]
        return [(self.x + 25, self.y - 19, 6, "close"), (self.x, self.y, 24, "body")]

    def part_mult(self, part):
        return 2.0 if part == "close" else 1.0

    def take(self, w, part, dmg, owner, x=None, y=None):
        if self.tiles is not None and isinstance(part, int):
            if self.dead:
                return
            t = self.tiles[part]
            if not t["alive"]:
                return
            t["hp"] -= dmg
            self.hp -= dmg
            self.flash = 3
            w.audio.play("hit", gap=2)
            if owner is not None:
                w.add_score(owner, int(dmg * 10))
            if t["hp"] <= 0:
                t["alive"] = False
                w.fx.explode(t["x"], t["y"], 2.5, "pink")
                w.audio.play("boom_m", gap=1)
                if not any(q["alive"] for q in self.tiles):
                    self.hp = 0
                    self.die(w, owner)
            return
        super().take(w, part, dmg, owner, x, y)

    def body_touch(self, px, py, r):
        if self.state == "enter" or self.dead:
            return False
        if self.tiles is not None:
            return any(t["alive"] and abs(px - t["x"]) < 12 + r and abs(py - t["y"]) < 9 + r for t in self.tiles)
        return abs(px - self.x) < 30 + r and abs(py - self.y) < 22 + r

    def draw_window(self, surf, x, y, w_, h_, k, white, face=True, tick=0):
        ww, hh = max(2, int(w_ * k)), max(2, int(h_ * k))
        x0, y0 = int(x - ww / 2), int(y - hh / 2)
        pygame.draw.rect(surf, (10, 8, 22), (x0 - 1, y0 - 1, ww + 2, hh + 2))
        pygame.draw.rect(surf, (255, 255, 255) if white else (230, 232, 240), (x0, y0, ww, hh))
        bar = max(2, int(7 * k))
        pygame.draw.rect(surf, (200, 40, 60), (x0, y0, ww, bar))
        if k > 0.9:
            pygame.draw.rect(surf, (255, 220, 70), (x0 + ww - bar - 1, y0, bar, bar))
            pygame.draw.line(surf, (120, 20, 20), (x0 + ww - bar + 1, y0 + 2), (x0 + ww - 3, y0 + bar - 2))
            pygame.draw.line(surf, (120, 20, 20), (x0 + ww - 3, y0 + 2), (x0 + ww - bar + 1, y0 + bar - 2))
            if face:
                ey = y0 + bar + (hh - bar) // 3
                for s in (-1, 1):
                    ex = int(x + s * ww * 0.2)
                    pygame.draw.line(surf, (30, 20, 40), (ex - 4 * s, ey - 3), (ex + 3 * s, ey), 2)
                    surf.fill((200, 30, 60), (ex - 1, ey + 1, 3, 3))
                my = y0 + hh - (hh - bar) // 3
                pygame.draw.arc(surf, (30, 20, 40), (int(x - ww * 0.28), my - 8, int(ww * 0.56), 10), math.pi, TAU, 2)
                font.draw(surf, "$", int(x - ww * 0.36), my - 6, (40, 160, 60), outline=None)
                font.draw(surf, "$", int(x + ww * 0.36) - 4, my - 6, (40, 160, 60), outline=None)

    def draw(self, surf, w):
        if self.gone:
            return
        white = self.flash and self.flash % 2
        if self.tiles is not None:
            for t in self.tiles:
                if t["alive"]:
                    self.draw_window(surf, t["x"], t["y"], 24, 18, 1.0, white, True)
            return
        k = self.open_t / 40
        x, y = self.x, self.y
        self.draw_window(surf, x, y, 60, 44, k, white, True)
        if k > 0.9:
            cx, cy = int(x), int(y - 22)
            pts = [(cx - 14, cy), (cx - 14, cy - 9), (cx - 7, cy - 4), (cx, cy - 12), (cx + 7, cy - 4), (cx + 14, cy - 9),
                   (cx + 14, cy)]
            pygame.draw.polygon(surf, (10, 8, 22), [(px, py + 1) for px, py in pts])
            pygame.draw.polygon(surf, (255, 210, 60), pts)
            for gx in (cx - 7, cx, cx + 7):
                surf.fill((255, 60, 120), (gx - 1, cy - 3, 2, 2))


BOSSES = {"WHEEL": Wheel, "CAMERA": Camera, "LAUGH": LaughTrack, "KING": King}
