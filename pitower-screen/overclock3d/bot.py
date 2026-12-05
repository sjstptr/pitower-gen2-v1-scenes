"""A pilot for the attract-mode demo, and for the headless tests that play every stage.

It reads the world directly: dodges what will cross the ship's plane soon, barrel-rolls through
shots it can't get away from, threads firewalls, chases weapon pods and lines up on targets.
"""
import math

from .const import RC, WEAPONS, ZSTART, clamp
from .controls import Snapshot


class Bot:
    def __init__(self, game, skill=1.0):
        self.g = game
        self.skill = skill
        self.swarm_t = 0
        self.cycle_cd = 0
        self.t = 0

    def snapshot(self):
        g = self.g
        w, r = g.world, g.run
        p = w.player
        s = Snapshot()
        self.t += 1
        if not p.alive or w.state in ("over", "clear"):
            return s
        ax = ay = 0.0           # avoidance
        roll = False
        danger = 0
        look = 34 * self.skill
        for b in w.bullets:
            rel = b.z - p.z
            if rel > 0 and b.vz < -0.05:
                t = rel / -b.vz
            elif rel < 0 and b.vz > 0.05:
                t = -rel / b.vz
            else:
                continue
            if t > look:
                continue
            bx, by = b.x + b.vx * t, b.y + b.vy * t
            dx, dy = p.x - bx, p.y - by
            d = math.hypot(dx, dy)
            if d < 2.6:
                k = (2.6 - d) / 2.6 / (1 + t * 0.08)
                if d < 1e-3:
                    dx, dy, d = 1.0, 0.0, 1.0
                ax += dx / d * k
                ay += dy / d * k
                if t < 20:
                    danger += 1
                if t < 3.5 and d < 1.0:
                    roll = True
        for h in w.hazards:
            if hasattr(h, "warn"):               # data beam
                if h.t < h.warn + h.live:
                    dx, dy = p.x - h.x, p.y - h.y
                    d = math.hypot(dx, dy) or 0.01
                    if d < 2.6:
                        ax += dx / d * 2.0
                        ay += dy / d * 2.0
                        if h.t >= h.warn - 2 and d < 1.4:
                            roll = True
            else:                                # tear sheet
                rel = h.z - p.z
                if 0 < rel < 40:
                    v = p.y if h.axis == "y" else p.x
                    dv = v - h.v
                    if abs(dv) < 1.8:
                        push = (1 if dv >= 0 else -1) * 2.0
                        if abs(v + push) > RC - 1:
                            push = -push
                        if h.axis == "y":
                            ay += push
                        else:
                            ax += push
                        if rel < 3 and abs(dv) < 0.9:
                            roll = True
        # seek: gates first, then pods, then something to shoot
        tx = ty = None
        gate = min((gt for gt in w.gates if not gt.done and 0 < gt.z - p.z < 80), key=lambda gt: gt.z, default=None)
        if gate is not None:
            tx, ty = gate.hx, gate.hy
            gain = 0.5
        else:
            pod = min((k for k in w.pickups if 0 < k.z - p.z < 70), key=lambda k: k.z, default=None)
            if pod is not None and danger < 2:
                tx, ty, gain = pod.x, pod.y, 0.35
            else:
                best, bs = None, 1e9
                for x, y, z, rr, obj in w.targets:
                    if z < p.z + 4 or getattr(obj, "mult", 1.0) <= 0:
                        continue
                    sc = (z - p.z) + math.hypot(x - p.x, y - p.y) * 3
                    if sc < bs:
                        best, bs = (x, y), sc
                if best is not None:
                    tx, ty = best
                    gain = 0.3
        mx = my = 0.0
        if tx is not None:
            mx = clamp((tx - p.x) * gain, -1, 1)
            my = clamp((ty - p.y) * gain, -1, 1)
        # keep off the walls
        d = math.hypot(p.x, p.y)
        if d > RC - 1.2:
            mx -= p.x / d * 0.6
            my -= p.y / d * 0.6
        mx += ax * 3.0
        my += ay * 3.0
        m = math.hypot(mx, my)
        if m > 1:
            mx, my = mx / m, my / m
        s.mx, s.my = mx, my
        s.mz = clamp((ZSTART - p.z) * 0.4, -1, 1)
        held = set()
        # weapons: use the best one, SWARM holds and lets go
        best = max(r.weapons, key=lambda k: (r.weapons[k], WEAPONS.index(k) == 2))
        if self.cycle_cd:
            self.cycle_cd -= 1
        if r.weapon != best and not self.cycle_cd and len(r.weapons) > 1:
            s.cycle = True
            self.cycle_cd = 12
        if r.weapon == "SWARM":
            self.swarm_t += 1
            if self.swarm_t % 50 != 0:
                held.add("fire")
        else:
            held.add("fire")
        s.fire_held = s.fire = "fire" in held
        if roll and r.roll_charges > 0 and not p.rolling and self.skill >= 0.5:
            s.roll = True
        if r.bombs > 0 and danger >= 5 and r.shield <= 3 and not p.inv:
            s.bomb = True
        if r.oc >= 1 and not r.oc_time:
            s.oc = True
        s.held = held
        return s
