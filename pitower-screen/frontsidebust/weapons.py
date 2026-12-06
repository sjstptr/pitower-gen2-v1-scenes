"""Guns and what comes out of them.

The SPARK SQUAD's arsenal, picked up from lettered crates:
  SIDEARM       always there, never runs out
  M MULTICORE   a heavy machine gun; swings round when you change aim, hosing a fan of bullets
  P PACKET      launcher: pairs of rockets that steer for the nearest target
  T THERMAL     a flamethrower: short, wide and through everything
  R RAY         a held laser beam that cuts through a line of anything
  S SCATTER     a shotgun blast, brutal up close
  Z ZAP         lightning that jumps from target to target
Grenades (CAPS) arc and bounce once. Shots are simple objects the world moves and checks each tick.
"""
import math

import pygame

from .const import GRAV

WEAPONS = {
    "pistol": {"name": "SIDEARM", "ammo": None, "cd": 6, "auto": 10, "gun": "pistol", "sweep": False},
    "M": {"name": "MULTICORE", "ammo": 200, "cd": 4, "auto": 4, "gun": "multicore", "sweep": True},
    "P": {"name": "PACKET", "ammo": 30, "cd": 22, "auto": 24, "gun": "packet", "sweep": False},
    "T": {"name": "THERMAL", "ammo": 30, "cd": 11, "auto": 12, "gun": "thermal", "sweep": False},
    "R": {"name": "RAY", "ammo": 160, "cd": 3, "auto": 3, "gun": "ray", "sweep": True},
    "S": {"name": "SCATTER", "ammo": 30, "cd": 24, "auto": 26, "gun": "scatter", "sweep": False},
    "Z": {"name": "ZAP", "ammo": 50, "cd": 16, "auto": 18, "gun": "zap", "sweep": False},
}


class Shot:
    """Anything flying. team 0 is the players', 1 the enemy's."""
    __slots__ = ("x", "y", "vx", "vy", "dmg", "kind", "team", "life", "pierce", "r", "alive", "owner", "hit",
                 "t", "bounce", "data")

    def __init__(self, x, y, vx, vy, dmg=1, kind="bullet", team=0, life=120, pierce=0, r=2, owner=None):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.dmg, self.kind, self.team, self.life = dmg, kind, team, life
        self.pierce, self.r, self.alive, self.owner = pierce, r, True, owner
        self.hit = set()        # what a piercing shot has already hit
        self.t = 0
        self.bounce = 0
        self.data = None

    def rect(self):
        r = self.r
        return pygame.Rect(int(self.x - r), int(self.y - r), r * 2 + 1, r * 2 + 1)


def aim_vec(angle, facing):
    a = math.radians(angle)
    return math.cos(a) * facing, -math.sin(a)


def fire(world, owner, weapon, x, y, angle, facing):
    """Spawn what a weapon fires from (x, y) at an aim angle. Returns the sound to play."""
    dx, dy = aim_vec(angle, facing)
    add = world.pshots.append
    rng = world.rng
    if weapon == "pistol":
        add(Shot(x, y, dx * 6.0, dy * 6.0, 1, "bullet", 0, 60, owner=owner))
        return "pistol"
    if weapon == "M":
        sp = rng.uniform(-0.07, 0.07)
        add(Shot(x, y + rng.uniform(-1, 1), (dx - dy * sp) * 6.6, (dy + dx * sp) * 6.6, 1, "hmg", 0, 50, owner=owner))
        return "hmg"
    if weapon == "P":
        for k in (-1, 1):
            s = Shot(x, y, dx * 1.4 + (-dy) * 0.6 * k, dy * 1.4 + dx * 0.6 * k, 4, "packet", 0, 150, r=3, owner=owner)
            s.data = {"facing": facing, "target": None}
            add(s)
        return "packet"
    if weapon == "T":
        for i in range(3):
            s = Shot(x + dx * i * 4, y + dy * i * 4, dx * (3.4 - i * 0.3), dy * (3.4 - i * 0.3) - 0.15, 2, "flame", 0,
                     26 + i * 3, pierce=99, r=4 + i, owner=owner)
            add(s)
        return "thermal"
    if weapon == "R":
        s = Shot(x, y, dx, dy, 1, "ray", 0, 2, pierce=99, r=2, owner=owner)
        s.data = {"len": 0}
        add(s)
        return "ray"
    if weapon == "S":
        for k in range(-3, 4):
            a = angle + k * 7
            ddx, ddy = aim_vec(a, facing)
            v = rng.uniform(5.0, 6.4)
            add(Shot(x, y, ddx * v, ddy * v, 3, "pellet", 0, 16, pierce=2, r=3, owner=owner))
        return "scatter"
    if weapon == "Z":
        s = Shot(x, y, dx, dy, 5, "zap", 0, 8, pierce=99, r=2, owner=owner)
        s.data = {"pts": None}
        add(s)
        return "zap"
    return None


def grenade(world, owner, x, y, facing, vx_extra=0.0, up=False, team=0, kind="grenade"):
    s = Shot(x, y, facing * 2.3 + vx_extra * 0.5, -3.6 if up else -2.6, 10, kind, team, 300, r=2, owner=owner)
    s.bounce = 1
    (world.pshots if team == 0 else world.eshots).append(s)
    return s


def enemy_bullet(world, x, y, tx, ty, speed=1.8, kind="ebullet", dmg=1):
    dx, dy = tx - x, ty - y
    d = math.hypot(dx, dy) or 1
    sp = speed * world.diff["bullet"]
    s = Shot(x, y, dx / d * sp, dy / d * sp, dmg, kind, 1, 400, r=2)
    world.eshots.append(s)
    return s


def lob(world, x, y, tx, ty, t=60, kind="egrenade", team=1, dmg=1):
    """A shell thrown to land at (tx, ty) after t ticks."""
    g = GRAV * (0.5 if kind == "eshell" else 0.45 if kind == "shell" else 1.0)
    vx = (tx - x) / t
    vy = (ty - y - 0.5 * g * t * t) / t
    s = Shot(x, y, vx, vy, dmg, kind, team, t * 3, r=3)
    (world.eshots if team else world.pshots).append(s)
    return s
