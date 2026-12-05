"""A contestant with no thumbs: drives a player for the attract-mode demo and the balance tests.

It sees the same studio a person does (enemies, bullets, beams, pickups, open doors) and makes the same
PSnap a pad would: move, aim with the right stick, dash, bomb, overclock, change weapon.
"""
import math

from .bosses import seg_dist2
from .const import CX, CY, DIRV, DOOR_AT, FX0, FX1, FY0, FY1, rng
from .controls import PSnap

# what to carry, best first (a boss soaks up lasers and rockets; crowds want spread and discs)
CROWD_PICK = ["PLASMA", "SPREAD", "DISC", "LASER", "ROCKET", "BLASTER"]
BOSS_PICK = ["LASER", "ROCKET", "PLASMA", "SPREAD", "DISC", "BLASTER"]
DOOR_TASTE = {"VAULT": 10, "BOSS": 9, "PRIZES": 5, "WEAPONS": 4, "FIGHT": 3, "DANGER": 2}


class Bot:
    def __init__(self, game, p, skill=1.0):
        self.game = game
        self.p = p
        self.skill = skill               # 0.5 sloppy .. 1.0 sharp: how far ahead it looks, how fast it reacts
        self.door = None
        self.orbit = rng.choice((-1, 1))
        self.wander = rng.uniform(0, math.tau)
        self.bomb_cd = 0
        self.cycle_cd = 0
        self.last_room = None
        self.taste = {k: v + rng.uniform(-1.5, 1.5) for k, v in DOOR_TASTE.items()}

    # ------------------------------------------------------------ looking around
    def target(self, w, p):
        best, bd = None, 1e18
        for e in w.enemies:
            if e.dead:
                continue
            d = (e.x - p.x) ** 2 + (e.y - p.y) ** 2
            if e.NAME == "THIEF":
                d *= 0.25                   # it's carrying a key
            elif not e.BLOCKS:
                d *= 3
            if d < bd:
                best, bd = (e.x, e.y, getattr(e, "vx", 0.0), getattr(e, "vy", 0.0)), d
        b = w.boss
        if b is not None and not b.dead and b.state != "enter":
            boxes = b.targets()
            if boxes:
                x, y, r, _ = min(boxes, key=lambda h: (h[0] - p.x) ** 2 + (h[1] - p.y) ** 2)
                d = ((x - p.x) ** 2 + (y - p.y) ** 2) * 0.6
                if d < bd:
                    best, bd = (x, y, 0.0, 0.0), d
        return best

    def danger(self, w, p, look):
        """Push away from what's coming, and say how soon the worst of it lands (in ticks)."""
        fx = fy = 0.0
        soonest = 99
        for b in w.bullets:
            dx, dy = p.x - b.x, p.y - b.y
            if dx * dx + dy * dy > 90 * 90:
                continue
            vv = b.vx * b.vx + b.vy * b.vy or 1e-6
            t = (dx * b.vx + dy * b.vy) / vv               # when it passes closest
            if t < -2 or t > look:
                continue
            cx, cy = b.x + b.vx * t - p.x, b.y + b.vy * t - p.y
            miss = math.hypot(cx, cy)
            reach = b.r + 6
            if miss < reach + 10:
                k = (reach + 10 - miss) / (reach + 10) * (1.6 - t / (look + 1))
                nx, ny = (-cx / miss, -cy / miss) if miss > 0.01 else (-b.vy / math.sqrt(vv), b.vx / math.sqrt(vv))
                fx += nx * k * 2.4
                fy += ny * k * 2.4
                if miss < reach:
                    soonest = min(soonest, t)
        for e in w.enemies:
            if e.dead:
                continue
            dx, dy = p.x - e.x, p.y - e.y
            d2 = dx * dx + dy * dy
            room = 40 + e.r * 2 + (30 if getattr(e, "state", "") == "charge" else 0)
            if d2 < room * room:
                d = math.sqrt(d2) or 0.1
                k = (room - d) / room
                fx += dx / d * k * 1.8
                fy += dy / d * k * 1.8
                if d < e.r + 9:
                    soonest = min(soonest, 2)
        bs = w.boss
        if bs is not None and not bs.dead:
            for bm in bs.beams:
                if bm.t < bm.warn + bm.live:
                    d2 = seg_dist2(p.x, p.y, bm.ax, bm.ay, bm.bx, bm.by)
                    room = bm.width / 2 + 16
                    if d2 < room * room:
                        # step off the line, whichever side is nearer
                        ex, ey = bm.bx - bm.ax, bm.by - bm.ay
                        ln = math.hypot(ex, ey) or 1
                        nx, ny = -ey / ln, ex / ln
                        side = (p.x - bm.ax) * nx + (p.y - bm.ay) * ny
                        sgn = 1 if side >= 0 else -1
                        fx += nx * sgn * 3
                        fy += ny * sgn * 3
                        if bm.hot or bm.warn - bm.t < 6:
                            soonest = min(soonest, 1)
            for x, y, r, _ in bs.hitboxes():
                dx, dy = p.x - x, p.y - y
                d = math.hypot(dx, dy) or 0.1
                room = r + 34
                if d < room:
                    fx += dx / d * (room - d) / room * 2.5
                    fy += dy / d * (room - d) / room * 2.5
        return fx, fy, soonest

    # ------------------------------------------------------------ the snapshot
    def snapshot(self):
        p = self.p
        s = PSnap("bot%d" % p.idx)
        s.active = True
        w = self.game.world
        if w is None or p.out or not p.alive:
            return s
        if self.bomb_cd:
            self.bomb_cd -= 1
        if self.cycle_cd:
            self.cycle_cd -= 1
        look = 8 + 14 * self.skill
        fx, fy, soon = self.danger(w, p, look)
        tgt = self.target(w, p)
        # aim (and the right stick fires)
        if tgt is not None and w.state in ("fight", "vault", "boss", "intro"):
            tx, ty, vx, vy = tgt
            d = math.hypot(tx - p.x, ty - p.y)
            lead = d / 4.5 * self.skill
            a = math.atan2(ty + vy * lead - p.y, tx + vx * lead - p.x) + rng.uniform(-0.08, 0.08) * (1.2 - self.skill)
            s.ax, s.ay = math.cos(a), math.sin(a)
            # keep a working distance: back off when it's close, close in when it's far
            want = 75 if w.boss is None else 95
            k = (d - want) / want
            fx += (tx - p.x) / (d or 1) * k * 0.6
            fy += (ty - p.y) / (d or 1) * k * 0.6
            # and circle it, so things behind you get a chance to show up
            fx += -(ty - p.y) / (d or 1) * 0.35 * self.orbit
            fy += (tx - p.x) / (d or 1) * 0.35 * self.orbit
            if rng.random() < 0.004:
                self.orbit = -self.orbit
        # pickups: worth a detour when it's quiet nearby
        calm = 1.0 / (1 + abs(fx) + abs(fy))
        for pk in w.pickups:
            if pk.z > 4:
                continue
            dx, dy = pk.x - p.x, pk.y - p.y
            d = math.hypot(dx, dy) or 0.1
            val = {"prize": 1.4, "key": 2.0, "weapon": 1.3, "power": 1.0, "life": 2.0, "coin": 0.5}.get(pk.kind, 0.8)
            if pk.kind == "heal" or (pk.kind == "power" and pk.data == "HEART"):
                val = 2.0 if p.hp < p.hp_max else 0.3
            if d < 140:
                fx += dx / d * val * calm * (1.6 if d < 50 else 1.0)
                fy += dy / d * val * calm * (1.6 if d < 50 else 1.0)
        # walls and corners are where you get pinned
        m = 26
        if p.x < FX0 + m:
            fx += (FX0 + m - p.x) / m * 1.5
        if p.x > FX1 - m:
            fx -= (p.x - (FX1 - m)) / m * 1.5
        if p.y < FY0 + m:
            fy += (FY0 + m - p.y) / m * 1.5
        if p.y > FY1 - m:
            fy -= (p.y - (FY1 - m)) / m * 1.5
        fx += (CX - p.x) * 0.002
        fy += (CY - p.y) * 0.002
        # the other player: don't stand on each other
        for q in w.players:
            if q is not p and q.joined and q.alive:
                dx, dy = p.x - q.x, p.y - q.y
                d = math.hypot(dx, dy) or 0.1
                if d < 30:
                    fx += dx / d * 0.5
                    fy += dy / d * 0.5
        # room clear: pick a door and walk through it
        if w.state == "clear" and w.exits:
            if self.door not in w.exits or self.last_room is not w.bg:
                self.last_room = w.bg
                self.door = max(w.exits, key=lambda sd: self.taste.get(w.exits[sd], 0) + rng.uniform(0, 1.5))
            near_loot = any(pk.kind in ("prize", "key", "weapon", "life") and pk.z <= 4 for pk in w.pickups)
            if not near_loot or w.st > 360:
                dx, dy = DIRV[self.door]
                ox, oy = DOOR_AT[self.door]
                inside = (p.x - ox) * dx + (p.y - oy) * dy            # >0 once you're in the doorway
                lateral = (p.x - CX) if dx == 0 else (p.y - CY)
                if inside < -4 and abs(lateral) > 4:
                    gx, gy = ox - dx * 14, oy - dy * 14            # line up first
                else:
                    gx, gy = ox + dx * 30, oy + dy * 30
                fx, fy = (gx - p.x) * 0.2, (gy - p.y) * 0.2
        elif w.state == "exit":
            fx = fy = 0.0
        mag = math.hypot(fx, fy)
        if mag > 1:
            fx, fy = fx / mag, fy / mag
        elif mag < 0.15 and w.state in ("fight", "vault", "boss"):
            self.wander += rng.uniform(-0.2, 0.2)
            fx += math.cos(self.wander) * 0.3
            fy += math.sin(self.wander) * 0.3
        s.mx, s.my = fx, fy
        # dash out of a hit that's about to land
        if soon <= 3 + 3 * self.skill and p.dash_charges > 0 and p.dash_t == 0 and rng.random() < 0.6 + 0.4 * self.skill:
            s.dash = True
            if mag < 0.3:
                s.mx, s.my = math.cos(self.wander), math.sin(self.wander)
        # bomb when it's about to go wrong
        threats = sum(1 for b in w.bullets if (b.x - p.x) ** 2 + (b.y - p.y) ** 2 < 36 * 36)
        crowd = sum(1 for e in w.enemies if not e.dead and (e.x - p.x) ** 2 + (e.y - p.y) ** 2 < 30 * 30)
        if p.bombs and not self.bomb_cd and w.state in ("fight", "boss") and not p.inv:
            if (p.hp <= 1 and (threats >= 3 or crowd >= 3)) or threats >= 10 or crowd >= 7:
                s.bomb = True
                self.bomb_cd = 120
        # overclock when there's plenty to spend it on
        if p.oc >= 1 and not p.oc_time and (len(w.enemies) >= 10 or (w.boss is not None and w.state == "boss")):
            s.oc = True
        # carry the right tool
        pick = BOSS_PICK if w.boss is not None else CROWD_PICK
        owned = [n for n in pick if n == "BLASTER" or (n in p.weapons and p.weapons[n][1] > 0)]
        if owned and p.weapon != owned[0] and not self.cycle_cd:
            s.cycle = True
            self.cycle_cd = 6
        return s
