"""The contestant's guns: the BLASTER that never runs dry, and five you pick up, level up and cycle through.

fire(w, p) is called whenever a player's gun is ready and they're shooting; it spawns Shots and returns
the ticks until the next shot. Shots move, bounce and hit in World.tick_shots.
"""
import math

import pygame

from .const import FX0, FX1, FY0, FY1, TAU, rng


class Shot:
    __slots__ = ("x", "y", "vx", "vy", "dmg", "r", "kind", "pierce", "bounce", "life", "owner", "hit", "age",
                 "ang")

    def __init__(self, owner, kind, x, y, ang, speed, dmg, r=2, pierce=0, bounce=0, life=999):
        self.owner = owner
        self.kind = kind
        self.x, self.y = x, y
        self.ang = ang
        self.vx, self.vy = math.cos(ang) * speed, math.sin(ang) * speed
        self.dmg = dmg
        self.r = r
        self.pierce = pierce
        self.bounce = bounce
        self.life = life
        self.hit = None if not pierce else set()
        self.age = 0

    def move(self):
        """Advance one tick. Returns False when the shot is spent."""
        self.age += 1
        k = self.kind
        if k == "rocket":
            sp = math.hypot(self.vx, self.vy)
            if sp < 5.6:
                self.vx *= 1.07
                self.vy *= 1.07
        elif k == "plasma":
            self.vx *= 0.955
            self.vy *= 0.955
            self.r = min(6, self.r + 0.12)
        self.x += self.vx
        self.y += self.vy
        self.life -= 1
        if self.life <= 0:
            return False
        if self.x < FX0 or self.x > FX1 or self.y < FY0 or self.y > FY1:
            if self.bounce > 0:
                self.bounce -= 1
                if self.x < FX0 or self.x > FX1:
                    self.vx = -self.vx
                    self.x = FX0 if self.x < FX0 else FX1
                if self.y < FY0 or self.y > FY1:
                    self.vy = -self.vy
                    self.y = FY0 if self.y < FY0 else FY1
                self.ang = math.atan2(self.vy, self.vx)
                if self.hit is not None:
                    self.hit.clear()       # a bounced disc can hit the same enemy again
                return True
            return False
        return True


def muzzle(p, ang, d=8):
    return p.x + math.cos(ang) * d, p.y + math.sin(ang) * d


def fire(w, p):
    """Shoot p's current weapon along p.aim. Returns ticks until the next shot."""
    name = p.weapon
    lvl = p.level()
    a = p.aim
    dm = p.dmg_mult()
    out = w.shots
    x, y = muzzle(p, a)
    if name == "BLASTER":
        out.append(Shot(p, "blaster", x, y, a, 5.6, 1.4 * dm, 2))
        w.audio.play("blaster", gap=3)
        gap = 6
    elif name == "SPREAD":
        n = (3, 5, 7)[lvl - 1]
        step = 0.17 if n < 7 else 0.14
        for i in range(n):
            out.append(Shot(p, "spread", x, y, a + (i - (n - 1) / 2) * step, 4.7, 1.0 * dm, 2))
        w.audio.play("spread", gap=4)
        gap = 9 if lvl < 3 else 8
    elif name == "LASER":
        pierce = (3, 6, 99)[lvl - 1]
        if lvl == 3:
            for off in (-3, 3):
                ox, oy = -math.sin(a) * off, math.cos(a) * off
                out.append(Shot(p, "laser", x + ox, y + oy, a, 7.5, 1.6 * dm, 2, pierce=pierce))
        else:
            out.append(Shot(p, "laser", x, y, a, 7.5, 1.7 * dm, 2, pierce=pierce))
        w.audio.play("laser", gap=4)
        gap = 8
    elif name == "ROCKET":
        n = lvl
        for i in range(n):
            out.append(Shot(p, "rocket", x, y, a + (i - (n - 1) / 2) * 0.16, 2.4, 3.0 * dm, 3))
        w.audio.play("rocket", gap=6)
        gap = 22
    elif name == "PLASMA":
        n = 1 if lvl < 3 else 2
        spread = (0.16, 0.24, 0.26)[lvl - 1]
        life = (24, 28, 32)[lvl - 1]
        for _ in range(n):
            out.append(Shot(p, "plasma", x, y, a + rng.uniform(-spread, spread), rng.uniform(3.2, 3.8), 0.5 * dm, 3,
                            pierce=99, life=life))
        w.audio.play("plasma", gap=5)
        gap = 3
    elif name == "DISC":
        n = 1 if lvl < 3 else 2
        for i in range(n):
            out.append(Shot(p, "disc", x, y, a + (i - (n - 1) / 2) * 0.2, 4.3 + 0.3 * lvl, 3.2 * dm, 4, pierce=2,
                            bounce=lvl, life=170))
        w.audio.play("disc", gap=5)
        gap = 19
    else:
        gap = 10
    if name != "BLASTER":
        slot = p.weapons.get(name)
        if slot is not None:
            slot[1] -= 1
            if slot[1] <= 0:
                del p.weapons[name]
                w.weapon_empty(p, name)
    return max(2, int(gap * p.fire_mult() + 0.5))


ROCKET_BLAST = (20, 24, 27)


def rocket_blast(w, s):
    lvl = 1
    if s.owner is not None:
        slot = s.owner.weapons.get("ROCKET")
        lvl = slot[0] if slot else 1
    r = ROCKET_BLAST[lvl - 1]
    w.fx.explode(s.x, s.y, 1.4, "orange", led=False)
    w.fx.ring(s.x, s.y, 4, 2.4, 10, (255, 190, 110))
    w.audio.play("rocket_boom", gap=3)
    w.blast(s.x, s.y, r, s.owner, dmg=s.dmg)


def draw_shot(surf, art, s):
    k = s.kind
    add = pygame.BLEND_ADD
    if k == "blaster":
        img = art.shot_blaster[int(round(s.ang / TAU * 16)) % 16]
        surf.blit(img, (int(s.x) - img.get_width() // 2, int(s.y) - img.get_height() // 2), special_flags=add)
    elif k == "laser":
        img = art.shot_laser[int(round(s.ang / TAU * 16)) % 16]
        surf.blit(img, (int(s.x) - img.get_width() // 2, int(s.y) - img.get_height() // 2), special_flags=add)
    elif k == "spread":
        img = art.shot_spread
        surf.blit(img, (int(s.x) - 2, int(s.y) - 2), special_flags=add)
        surf.set_at((int(s.x), int(s.y)), (255, 255, 230))
    elif k == "rocket":
        img = art.rocket[int(round(s.ang / TAU * 16)) % 16]
        surf.blit(img, (int(s.x) - img.get_width() // 2, int(s.y) - img.get_height() // 2))
    elif k == "plasma":
        i = min(3, int(s.r) - 3) if s.r >= 3 else 0
        img = art.shot_plasma[max(0, i)]
        h = img.get_width() // 2
        surf.blit(img, (int(s.x) - h, int(s.y) - h), special_flags=add)
    elif k == "disc":
        img = art.disc[(s.age // 2) % 4]
        surf.blit(img, (int(s.x) - 4, int(s.y) - 4))
