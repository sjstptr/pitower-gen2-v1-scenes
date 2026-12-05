"""A simple autopilot: plays the attract-mode demo, and lets us play-test the game headless.

Each tick it tries a handful of moves, predicts where nearby bullets will be a few ticks ahead,
and picks the safest move that also lines it up under an enemy (or a weapon pod)."""
import math

from .const import H, W, clamp
from .controls import Controls

MOVES = [(dx, dy) for dx in (-1, -0.5, 0, 0.5, 1) for dy in (-1, -0.5, 0, 0.5, 1)]


class _Seen:
    __slots__ = ("x0", "y0", "x", "y", "vx", "vy", "r")

    def __init__(self, b):
        self.x0, self.y0, self.vx, self.vy, self.r = b.x, b.y, b.vx, b.vy, b.r
        self.x, self.y = b.x, b.y


class Bot:
    def __init__(self, game, skill=1.0, lag=0):
        """lag: reaction time in ticks. The bot sees bullets as they were `lag` ticks ago (projected
        forward), and doesn't see bullets fired since then at all, roughly like a person."""
        self.g = game
        self.skill = skill
        self.lag = lag
        self.history = []
        self.t = 0
        self.ctl = Controls(keyboard=False)
        self.ctl.joys = {}
        self.ctl.override = self.think
        self.stats = {"bombs": 0}

    def snapshot(self):
        return self.ctl.poll()

    def think(self):
        g, self.t = self.g, self.t + 1
        held = set()
        w = g.world
        if g.mode != "play" or w is None:
            if self.t % 24 == 0:
                held.add("fire")
            if g.mode == "chips" and self.t % 24 == 12:
                held.add("right")
            return held, 0.0, 0.0
        p, run = w.player, w.run
        held.add("fire")
        if not p.alive or p.entering > 0:
            return held, 0.0, 0.0
        if run.oc >= 1.0 and run.oc_time <= 0:
            if self.t % 2:
                held.add("oc")

        # what to line up with
        tx, ty = W / 2, H - 50
        pods = [k for k in w.pickups if k.kind in ("pod", "bomb", "life")]
        if pods:
            k = min(pods, key=lambda k: abs(k.x - p.x) + abs(k.y - p.y))
            tx, ty = k.x, max(k.y, 140)
        else:
            foes = [e for e in w.enemies if not e.dead and e.onscreen() and e.y < p.y - 20 and not e.untargetable]
            if foes:
                e = min(foes, key=lambda e: abs(e.x - p.x) + (0 if e.is_boss else 30))
                tx = e.x
                ty = clamp(e.y + 150, 170, H - 30) if not e.ground else H - 50
        if self.lag:
            self.history.append([_Seen(b) for b in w.bullets])
            if len(self.history) > self.lag + 1:
                del self.history[0]
            seen = self.history[0]
            age = len(self.history) - 1
            for b in seen:
                b.x, b.y = b.x0 + b.vx * age, b.y0 + b.vy * age
        else:
            seen = w.bullets
        near = [b for b in seen if abs(b.x - p.x) < 70 and abs(b.y - p.y) < 90]
        bodies = [e for e in w.enemies if not e.dead and e.contact and abs(e.x - p.x) < 60 and abs(e.y - p.y) < 70]

        best, best_cost, best_danger = (0, 0, False), 1e18, 0
        for focus in (False, True):
            sp = (1.05 if focus else 2.25) * (1 + 0.12 * run.chips.get("SERVO", 0))
            for dx, dy in MOVES:
                danger = 0.0
                for k in (3, 7, 12):
                    nx = clamp(p.x + dx * sp * k, 6, W - 6)
                    ny = clamp(p.y + dy * sp * k, 10, H - 10)
                    for b in near:
                        bx = b.x + b.vx * k
                        by = b.y + b.vy * k
                        d2 = (bx - nx) ** 2 + (by - ny) ** 2
                        lim = (b.r + 4.5) ** 2
                        if d2 < lim * 4:
                            danger += (lim * 4 - d2) / (lim * 4) * (3.0 if k == 3 else 1.5 if k == 7 else 0.7)
                            if d2 < lim:
                                danger += 6.0 / k
                    for e in bodies:
                        if (e.x - nx) ** 2 + (e.y - ny) ** 2 < (e.r + 8) ** 2:
                            danger += 3.0
                    if nx in (6, W - 6) or ny in (10, H - 10):
                        danger += 0.3
                ex = clamp(p.x + dx * sp * 6, 6, W - 6)
                ey = clamp(p.y + dy * sp * 6, 10, H - 10)
                cost = danger * 100 + abs(ex - tx) * 0.12 + abs(ey - ty) * 0.05 + (0.4 if focus else 0)
                if cost < best_cost:
                    best_cost, best, best_danger = cost, (dx, dy, focus), danger
        dx, dy, focus = best
        if focus:
            held.add("focus")
        if best_danger > 4.5 * self.skill and run.bombs > 0 and w.bomb_t <= 0 and p.invuln <= 0:
            held.add("bomb")
            self.stats["bombs"] += 1
        return held, dx, dy
