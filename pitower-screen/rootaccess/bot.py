"""A bot that plays either class: it plays the demo behind the title screen, and lets the game be tested
and measured hands-free. It picks targets (bosses and elites first); as a RAY TRACER it kites, as an
OVERCLOCKER it wades in. It uses every skill it has, dodges telegraphs, drinks COOLANT when low, loots,
opens caches, uses PATCH shrines, explores, takes the way down, wears whatever scores better and picks
skill variants as they unlock."""
import math

import numpy as np

from .classes import OC
from .const import BOSS, GH, GW
from .hero import ORDER

PREFER = {"photon": [2, 1, 3, 0], "nova": [1, 3, 2, 0], "blink": [1, 2, 3, 0], "trace": [1, 3, 2, 0],
          "super": [0, 1, 2]}
PREFER_OC = {"photon": [3, 1, 2, 0], "nova": [3, 1, 2, 0], "blink": [1, 3, 2, 0], "trace": [1, 3, 2, 0],
             "super": [2, 1, 0]}


class Bot:
    def __init__(self, world, rnd=None, random_variants=False):
        self.w = world
        self.goal = None
        self.repath = 0.0
        self.gflow = None              # a flow field to a far goal (the way down)
        self.gflow_for = None
        self.gear_t = 0.0
        self.tracing = False
        self.rnd = rnd
        self.random_variants = random_variants
        self.seen_level = 0
        self.loot_for = None           # the drop it's walking to, and for how long: it gives up on ones it can't reach
        self.loot_t = 0.0
        self.skip = set()

    # ---------------------------------------------------------------- housekeeping
    def manage(self, dt):
        """Wear upgrades, clear out the bag, choose skill variants."""
        p = self.w.hero
        self.gear_t -= dt
        if self.gear_t > 0:
            return
        self.gear_t = 2.0
        for i, it in enumerate(p.bag):
            if it is not None and p.score(it) > 0.02:
                p.equip(i)
        bag = [(p.score(it), i) for i, it in enumerate(p.bag) if it is not None]
        if len(bag) > 14:
            for _, i in sorted(bag)[:len(bag) - 10]:
                p.salvage(i)
        if p.level != self.seen_level:
            self.seen_level = p.level
            for sk in ORDER:
                have = p.variants(sk)
                if not have:
                    continue
                if self.random_variants and self.rnd is not None:
                    v = self.rnd.choice(have)
                else:
                    v = next(x for x in (PREFER_OC if p.cls == OC else PREFER)[sk] if x in have)
                if v != p.variant[sk]:
                    p.set_variant(sk, v)

    # ---------------------------------------------------------------- one decision
    def act(self, dt):
        w = self.w
        p, h = w.hero, w.horde
        act = {"move": (0.0, 0.0), "aim": None}
        if p.dead > 0:
            return act
        self.manage(dt)
        n = h.n
        danger = self._danger()
        target = None
        near = crowd = 0
        if n:
            pos = h.pos[:n]
            dx, dy = pos[:, 0] - p.x, pos[:, 1] - p.y
            d = np.hypot(dx, dy)
            xi = np.clip(pos[:, 0].astype(np.int32), 0, GW - 1)
            yi = np.clip(pos[:, 1].astype(np.int32), 0, GH - 1)
            seen = w.visible[yi, xi] & (d < 8.5) & h.awake[:n]
            near = int((seen & (d < 2.7)).sum())
            crowd = int((seen & (d < 4.3)).sum())
            if seen.any():
                pri = np.where(h.kind[:n] == BOSS, 0.4, np.where(h.rank[:n] > 0, 0.7, 1.0))
                i = int(np.argmin(np.where(seen, d * pri, 1e9)))
                target = i
                td = float(d[i])
                act["aim"] = (float(dx[i]), float(dy[i]))
                act["fire"] = True
                boss = h.kind[i] == BOSS
                elite = h.rank[i] > 0
                if p.cls == OC:
                    self._brawl(act, i, td, d, seen, boss, elite, pos)
                else:
                    self._kite(act, i, td, d, dx, dy, seen, near, crowd, boss, elite, pos)
        if p.hp < p.life_max * 0.35:
            act["potion"] = True
        if danger is not None:
            ax, ay, hard = danger
            act["move"] = (ax, ay)
            if hard and p.blink_charges > 0 and (p.cls == OC or p.power >= 12):
                act["blink"] = True
            act["trace"] = False
            self.tracing = False
        elif target is None:
            act["move"] = self._wander(dt, act)
        b = w.boss
        if b is not None and b.pressure is not None and danger is None:
            cx, cy, _ = w.d.arena
            dd = math.hypot(p.x - cx, p.y - cy)
            if dd > b.pressure - 1.2:
                m = dd or 1
                act["move"] = ((cx - p.x) / m, (cy - p.y) / m)
        if act.get("blink") and act["move"] == (0.0, 0.0):
            act["move"] = (-p.fx, -p.fy)
        return act

    def _kite(self, act, i, td, d, dx, dy, seen, near, crowd, boss, elite, pos):
        """The RAY TRACER: keep some distance and let the light do the work."""
        p = self.w.hero
        if p.unlocked("trace"):
            if self.tracing:
                self.tracing = p.power > 12 and td > 1.5
            else:
                self.tracing = p.power > 55 and 2.2 < td < 8 and (crowd >= 3 or elite or boss)
            act["trace"] = self.tracing
        act["nova"] = near >= 4 or (near >= 1 and (elite or boss) and p.power > 45)
        act["super"] = crowd >= 10 or (boss and td < 3.5) or (elite and td < 3 and p.hp < p.life_max * 0.6)
        act["blink"] = near >= 7 or (p.hp < p.life_max * 0.3 and near >= 2)
        close = seen & (d < 3.2)
        if close.any():          # back away from the crowd's middle, sideways a little
            cxm, cym = float(dx[close].mean()), float(dy[close].mean())
            m = math.hypot(cxm, cym) or 1
            act["move"] = (-cxm / m - cym / m * 0.5, -cym / m + cxm / m * 0.5)
        elif td > 6.0:
            act["move"] = self._toward(float(pos[i, 0]), float(pos[i, 1]))

    def _brawl(self, act, i, td, d, seen, boss, elite, pos):
        """The OVERCLOCKER: get in close, swing to build HEAT, spend it when they're packed round him."""
        w = self.w
        p = w.hero
        reach = 1.6 + float(w.horde.rad[i])
        hugging = int((seen & (d < 2.2)).sum())
        crowd = int((seen & (d < 4.0)).sum())
        heat = p.power
        act["fire"] = td < reach + 0.4
        if td > reach - 0.3:
            act["move"] = self._toward(float(pos[i, 0]), float(pos[i, 1]))
        if p.unlocked("trace"):
            if self.tracing:
                self.tracing = heat > 4 and hugging >= 2
            else:
                self.tracing = heat >= 30 and (hugging >= 5 or (hugging >= 3 and heat >= 60))
            act["trace"] = self.tracing
        big = (elite or boss) and td < 2.6 and heat >= 50
        act["nova"] = not self.tracing and heat >= 25 and (hugging >= 3 or big)
        act["super"] = crowd >= 9 or (boss and td < 4 and heat >= 60) or (elite and td < 3 and heat >= 40) \
            or (p.hp < p.life_max * 0.4 and hugging >= 3)
        far = 3.5 < td < 6.5 and w.visible[int(pos[i, 1]), int(pos[i, 0])]
        act["blink"] = far or (p.hp < p.life_max * 0.25 and hugging >= 3)
        if act["blink"] and not far:             # out through the thinnest side
            act["move"] = (-act["aim"][0], -act["aim"][1])
        elif act["blink"]:
            act["move"] = act["aim"]

    def _danger(self):
        """Somewhere to step out of: (direction x, direction y, whether it's worth a blink), or None."""
        w, p = self.w, self.w.hero
        for hz in w.hazards:
            d = math.hypot(p.x - hz.x, p.y - hz.y)
            soon = hz.delay <= 0 or hz.delay < 0.8
            if d < hz.r + 0.45 and soon:
                m = d or 1
                ax, ay = (p.x - hz.x) / m, (p.y - hz.y) / m
                if d < 0.05:
                    ax, ay = 1.0, 0.0
                return ax, ay, hz.kind == "sigkill" and hz.delay < 0.4
        b = w.boss
        if b is not None and not b.dead:
            i = b.index()
            if i >= 0:
                bx, by = (float(v) for v in w.horde.pos[i])
                if b.state == "reap" and math.hypot(p.x - bx, p.y - by) < 3.3:
                    m = math.hypot(p.x - bx, p.y - by) or 1
                    return (p.x - bx) / m, (p.y - by) / m, b.t < 0.3
                if b.lane is not None and b.state in ("lane", "dash"):
                    x0, y0, x1, y1 = b.lane
                    ex, ey = x1 - x0, y1 - y0
                    L2 = ex * ex + ey * ey or 1
                    t = max(0.0, min(1.0, ((p.x - x0) * ex + (p.y - y0) * ey) / L2))
                    qx, qy = x0 + t * ex, y0 + t * ey
                    dd = math.hypot(p.x - qx, p.y - qy)
                    if dd < 1.3:
                        m = dd or 1
                        nx, ny = ((p.x - qx) / m, (p.y - qy) / m) if dd > 0.05 else (-ey / math.sqrt(L2),
                                                                                       ex / math.sqrt(L2))
                        return nx, ny, b.state == "lane" and b.t < 0.3
                for x0, y0, x1, y1 in b.scythes:
                    if p.cls == OC:                  # up close: only step off the blades themselves
                        ex, ey = x1 - x0, y1 - y0
                        L2 = ex * ex + ey * ey or 1
                        t = max(0.0, min(1.0, ((p.x - x0) * ex + (p.y - y0) * ey) / L2))
                        qx, qy = x0 + t * ex, y0 + t * ey
                        dd = math.hypot(p.x - qx, p.y - qy)
                        if dd < 0.9:
                            m = dd or 1
                            return (p.x - qx) / m, (p.y - qy) / m, False
                    elif math.hypot(p.x - bx, p.y - by) < 4.0:
                        m = math.hypot(p.x - bx, p.y - by) or 1
                        return (p.x - bx) / m, (p.y - by) / m, False
        return None

    # ---------------------------------------------------------------- getting about
    def _wander(self, dt, act):
        """Loot in sight, then caches and shrines, then the unexplored, then the way down."""
        w, p = self.w, self.w.hero
        for dr in w.drops:
            if dr.kind == "orb" and p.hp >= p.life_max:
                continue
            if dr.kind == "item" and p.free_slot() < 0:
                continue
            if id(dr) in self.skip:
                continue
            if math.hypot(dr.x - p.x, dr.y - p.y) < 8 and w.visible[int(dr.y), int(dr.x)]:
                if self.loot_for is not dr:
                    self.loot_for, self.loot_t = dr, 0.0
                self.loot_t += dt
                if self.loot_t > 8.0:
                    self.skip.add(id(dr))
                return self._toward(dr.x, dr.y)
        tgt = w.interact_target()
        if tgt is not None and tgt[0] != "down":
            act["act"] = True
        for lst, done in ((w.d.chests, w.opened), (w.d.shrines, w.used)):
            for c in lst:
                if tuple(c) not in done and w.explored[c[1], c[0]] and w.fdist[c[1], c[0]] < 9999:
                    return self._toward(c[0] + 0.5, c[1] + 0.5)
        if w.arena and not w.cleared:
            cx, cy, _ = w.d.arena
            return self._far(int(cx), int(cy))
        explored = w.explored[w.d.walk].mean()
        if w.d.stairs is not None and (explored > 0.65 or w.t > 150 or w.cleared):
            sx, sy = w.d.stairs
            if math.hypot(sx + 0.5 - p.x, sy + 0.5 - p.y) < 1.0:
                act["act"] = True
            return self._far(sx, sy)
        self.repath -= dt
        if self.goal is None or self.repath <= 0 or math.hypot(self.goal[0] - p.x, self.goal[1] - p.y) < 1.5 \
                or w.explored[int(self.goal[1]), int(self.goal[0])]:
            self.repath = 5.0
            unseen = np.argwhere(w.d.walk & ~w.explored & (w.fdist < 9999))
            if len(unseen):
                dd = w.fdist[unseen[:, 0], unseen[:, 1]]
                y, x = unseen[int(np.argmin(dd))]
                self.goal = (x + 0.5, y + 0.5)
            else:
                unseen = np.argwhere(w.d.walk & ~w.explored)
                if len(unseen):
                    y, x = unseen[len(unseen) // 2]
                    self.goal = (x + 0.5, y + 0.5)
                elif w.d.stairs is not None:
                    self.goal = (w.d.stairs[0] + 0.5, w.d.stairs[1] + 0.5)
        if self.goal is None:
            return 0.0, 0.0
        gx, gy = self.goal
        if w.fdist[int(gy), int(gx)] < 9999:
            return self._toward(gx, gy)
        return self._far(int(gx), int(gy))

    def _toward(self, x, y):
        """Walk the hero's own flow field backwards from the goal, then step that way."""
        w, p = self.w, self.w.hero
        if math.hypot(x - p.x, y - p.y) < 1.2 or w.fdist[int(y), int(x)] >= 9999:
            dx, dy = x - p.x, y - p.y
        else:
            cx, cy = int(x), int(y)
            for _ in range(60):
                if w.fdist[cy, cx] <= 1:
                    break
                cx, cy = int(w.ftx[cy, cx]), int(w.fty[cy, cx])
            dx, dy = cx + 0.5 - p.x, cy + 0.5 - p.y
        m = math.hypot(dx, dy) or 1
        return dx / m, dy / m

    def _far(self, gx, gy):
        """Head for a goal beyond the hero's flow field, with a flow field of its own."""
        w, p = self.w, self.w.hero
        if self.gflow_for != (gx, gy):
            self.gflow_for = (gx, gy)
            self.gflow = w.d.flow(gx, gy, limit=400)
        D, tx, ty = self.gflow
        hx, hy = int(p.x), int(p.y)
        if D[hy, hx] >= 9999 or D[hy, hx] <= 1:
            dx, dy = gx + 0.5 - p.x, gy + 0.5 - p.y
        else:
            dx, dy = float(tx[hy, hx]) - p.x, float(ty[hy, hx]) - p.y
        m = math.hypot(dx, dy) or 1
        return dx / m, dy / m
