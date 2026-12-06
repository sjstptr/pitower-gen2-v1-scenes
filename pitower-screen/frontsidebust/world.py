"""One mission in progress: the level, everyone in it, the camera, and every hit.

The camera only ever scrolls forward. A lock holds it in an arena until the waves there are beaten,
then a GO arrow points on. Events report what happened (shots, kills, pickups, hostages freed...) to
the game, which turns them into sounds, LED flashes and banners.
"""
import math
import random

import pygame

from .actors import Hostage, Item, Player
from .art import POINT_ITEMS, WEAPON_COL, bubble
from .const import CAM_LEAD, DIFFS, GRAV, TICKS, VH, VW
from .fx import Fx
from .level import Terrain, sorted_in
from .weapons import WEAPONS

EXPLOSIVE = {"grenade": (24, 10, "m"), "shell": (28, 16, "m"), "bomb": (24, 12, "m"), "packet": (14, 3, "s")}
ENEMY_BOOM = {"egrenade": (18, "m"), "eshell": (22, "m"), "erocket": (14, "s"), "ebomb": (20, "m"),
              "emissile": (16, "s")}


class World:
    def __init__(self, game, mission, seats, diff="NORMAL", lives=3):
        from .missions import build
        self.game = game
        self.rig, self.items_art, self.cache = game.rig, game.items, game.cache
        self.diff_name = diff
        self.diff = DIFFS[diff]
        self.rng = random.Random()
        self.vw, self.vh = VW, VH
        self.mission = mission
        self.enemies, self.pshots, self.eshots = [], [], []
        self.items, self.hostages, self.vehicles = [], [], []
        self.players = []
        self.fx = Fx()
        self.events = []
        self.timers = []
        self.t = 0
        self.noise = None
        self.won = False
        self.clear_t = 0
        self.threads = 0
        self.scroll = 0.0
        self.fly_at = None       # the scroll speed waiting for everyone to be airborne
        self.ride_cls = None     # in a flying section everyone comes back on one of these
        self.go_t = 0
        self.lock = None
        self.boss = None
        self.banner = None
        self.cam_x = 0.0
        self.level = build(mission, self)
        self.theme = self.level.theme
        self.terrain = Terrain(self.level)
        self.prop_keys = [p[0] for p in self.level.props]
        sx, sy = self.level.start
        g = self.level.ground_y(sx) or sy
        self.cam_y = max(self.level.top, min(self.level.bottom - VH, g - VH * 0.68))
        for idx, dev in seats:
            self.add_player(idx, dev, lives)
        self.terrain.warm(0, 3)

    # ------------------------------------------------------------ people
    def add_player(self, idx, dev, lives):
        sx, sy = self.level.start
        p = Player(idx, dev, max(self.cam_x + 30, sx) + idx * 24, self.cam_y + 20, lives)
        p.on_ground = False
        self.players.append(p)
        self.players.sort(key=lambda q: q.idx)
        self.give_ride(p)
        return p

    def give_ride(self, p):
        """Over open water nobody comes back on foot: a fresh ride, already running."""
        if self.ride_cls is None or p.vehicle is not None:
            return
        v = self.ride_cls(p.x, self.cam_y + 110 + 30 * p.idx)
        self.vehicles.append(v)
        v.enter(self, p)

    def player(self, idx):
        for p in self.players:
            if p.idx == idx:
                return p
        return None

    def nearest_player(self, x):
        best, bd = None, 1e9
        for p in self.players:
            if p.playing:
                d = abs(p.x - x)
                if d < bd:
                    best, bd = p, d
        return best

    def target_for(self, e):
        best, bd = None, 1e9
        for p in self.players:
            if not p.playing:
                continue
            t = p.vehicle if p.vehicle is not None else p
            d = abs(t.x - e.x) + 0.5 * abs(t.y - e.y)
            if d < bd:
                best, bd = t, d
        return best

    def aim_at(self, e):
        t = self.target_for(e)
        if t is None:
            return e.x - 100 * (1 if e.facing < 0 else -1), e.y - 12
        return t.center()

    def on_screen(self, x, margin=0):
        return self.cam_x - margin <= x <= self.cam_x + self.vw + margin

    # ------------------------------------------------------------ spawning
    def add_enemy(self, e):
        # a walker whose spawn point lands on a block (a crate, a step) starts on top of it, not stuck inside
        if getattr(e, "walker", False) and getattr(e, "state", None) != "para":
            for _ in range(3):
                b = self.level.wall(pygame.Rect(int(e.x - e.w / 2), int(e.y - e.h), e.w, e.h - 1))
                if b is None or b.rect.top >= e.y:
                    break
                e.y = b.rect.top
        self.enemies.append(e)
        return e

    def add(self, e):
        if isinstance(e, Hostage):
            self.hostages.append(e)
        elif isinstance(e, Item):
            self.items.append(e)
        elif getattr(e, "pilot", "none") != "none":
            self.vehicles.append(e)
        else:
            self.add_enemy(e)
        return e

    def spawn_y(self, x):
        """Where something arriving at x should stand: on top of a block there, or on the ground."""
        g = self.level.ground_y(x)
        g = 400 if g is None else g
        for b in self.level.blocks_near(x):
            if b.alive and b.rect.left - 6 <= x <= b.rect.right + 6 and b.rect.top < g <= b.rect.bottom + 2:
                g = b.rect.top
        return g

    def spawn_item(self, kind, x, y, vx=0.0, vy=-1.5):
        it = Item(kind, x, y, vx, vy)
        self.items.append(it)
        return it

    def later(self, delay, fn):
        self.timers.append([self.t + delay, fn])

    def event(self, kind, **data):
        self.events.append((kind, data))

    def points(self, n):
        return int(n * self.diff["score"])

    def art_bubble(self, text):
        key = ("bubble", text)
        b = self.cache.get(key)
        if b is None:
            b = self.cache[key] = bubble(text)
        return b

    # ------------------------------------------------------------ arenas
    def lock_arena(self, right, waves, gap=50, on_clear=None):
        """Hold the camera so its right edge stops at `right` until every wave is beaten."""
        self.lock = {"right": right, "waves": list(waves), "alive": [], "wait": 20, "gap": gap,
                     "on_clear": on_clear}

    def tick_lock(self):
        L = self.lock
        if L is None:
            return
        # a straggler that stays off screen for six seconds (hung up on scenery, say) is quietly dropped,
        # so it can't hold the arena shut with nobody able to reach it
        for e in L["alive"]:
            if e.alive and e is not self.boss and not self.on_screen(e.x, 4):
                e.off_t = getattr(e, "off_t", 0) + 1
                if e.off_t > TICKS * 6:
                    e.gone = True
            else:
                e.off_t = 0
        L["alive"] = [e for e in L["alive"] if not e.gone and (e.alive or getattr(e, "state", "") == "die")]
        if any(e.alive or getattr(e, "state", "") == "die" for e in L["alive"]):
            return
        # anyone else still fighting in the arena holds it too
        right = L["right"]
        if any(e.alive and e.x < right and self.on_screen(e.x, -6) and e.shootable for e in self.enemies):
            return
        if L["wait"] > 0:
            L["wait"] -= 1
            return
        if L["waves"]:
            wave = L["waves"].pop(0)
            n = len(self.enemies)
            wave(self)
            L["alive"].extend(self.enemies[n:])
            L["wait"] = L["gap"]
            return
        if self.cam_x + self.vw >= L["right"] - 2 or not L["alive"]:
            self.lock = None
            self.go_t = 150
            self.event("go")
            if L["on_clear"]:
                L["on_clear"](self)

    # ------------------------------------------------------------ hits
    def hitlist(self):
        out = []
        for e in self.enemies:
            if e.alive and e.shootable:
                for r, part in e.hitboxes():
                    out.append((r, e, part))
        return out

    def owner_of(self, src):
        o = getattr(src, "owner", None)
        if isinstance(o, Player):
            return o
        if isinstance(src, Player):
            return src
        pilot = getattr(src, "pilot", None)
        if isinstance(pilot, Player):
            return pilot
        return None

    def on_kill(self, e, kind, src):
        p = self.owner_of(src) or self.nearest_player(e.x)
        pts = self.points(e.score * (1.5 if kind == "melee" else 1))
        if p is not None:
            p.add_points(self, pts)
            p.kills += 1
        if e.score >= 300:
            self.fx.pop(e.x, e.y - e.h - 6, str(pts), (255, 230, 120))
        self.event("kill", x=e.x, y=e.y, big=e.big, how=kind, trooper=hasattr(e, "kind"))
        self.noise = (e.x, e.y)
        for o in self.enemies:
            if o is not e and hasattr(o, "panic") and abs(o.x - e.x) < 56 and self.rng.random() < 0.22:
                o.panic(self)

    def hurt_block(self, b, dmg, src=None):
        if not b.alive or b.hp is None:
            return
        b.hp -= dmg
        b.flash = 3
        if b.hp <= 0:
            b.alive = False
            self.level.rebucket()
            r = b.rect
            col = {"crate": (150, 110, 70), "sandbag": (170, 156, 110), "hut": (60, 62, 74),
                   "cage": (180, 186, 200), "barrel": (200, 60, 50)}.get(b.kind, (120, 110, 100))
            for _ in range(min(16, 4 + r.w * r.h // 80)):
                self.fx.debris(self.rng.uniform(r.left, r.right), self.rng.uniform(r.top, r.bottom), col, 3.4)
            if b.kind == "barrel":
                self.explode(r.centerx, r.centery, 30, 14, 0, "m", src)
            elif b.kind in ("hut", "crate") or r.w * r.h > 300:
                self.fx.boom(r.centerx, r.centery, "m" if r.w * r.h > 300 else "s")
            self.event("crash", x=r.centerx, big=r.w * r.h > 300)
            if b.data.get("item"):
                self.spawn_item(b.data["item"], r.centerx, r.bottom - 6, vy=-2)
            if b.data.get("then"):
                b.data["then"](self)
            p = self.owner_of(src)
            if p is not None and b.score:
                p.add_points(self, self.points(b.score))

    def explode(self, x, y, r, dmg, team, size="m", src=None):
        self.fx.boom(x, y, size)
        self.noise = (x, y)
        self.event("boom", size=size, x=x, team=team)
        area = pygame.Rect(int(x - r), int(y - r), int(r * 2), int(r * 2))
        if team == 0:
            hit = set()
            for rr, e, part in self.hitlist():
                if e in hit:
                    continue
                if rr.colliderect(area):
                    hit.add(e)
                    e.hurt(self, dmg, "blast", src, part)
            for b in self.level.blocks_near(area.left, area.right):
                if b.alive and b.hp is not None and b.rect.colliderect(area):
                    self.hurt_block(b, dmg, src)
            for s in self.eshots:
                if s.kind == "erocket" and area.collidepoint(s.x, s.y):
                    s.alive = False
        else:
            for p in self.players:
                if not p.playing:
                    continue
                tgt = p.vehicle if p.vehicle is not None else p
                for rr, part in tgt.hitboxes():
                    if rr.colliderect(area.inflate(-6, -6)):
                        tgt.hurt(self, 2 if tgt is not p else 1, "blast", src)
                        break

    def melee_target(self, p):
        best, bd = None, 1e9
        for e in self.enemies:
            if not (e.alive and e.melee):
                continue
            dx = (e.x - p.x) * p.facing
            if -4 < dx < 22 and abs(e.y - p.y) < 18:
                if dx < bd:
                    best, bd = e, dx
        return best

    def stab(self, p, e):
        e.hurt(self, 6, "melee", p)
        self.fx.sparks(e.x - p.facing * 3, e.y - 14, 4, (255, 255, 255))
        self.event("stab", p=p.idx, x=e.x)

    def enemy_melee(self, src, reach, h, kind="melee"):
        r = pygame.Rect(int(src.x + (0 if src.facing > 0 else -reach)), int(src.y - h - 6), reach, h)
        for p in self.players:
            if p.playing:
                tgt = p.vehicle if p.vehicle is not None else p
                if any(rr.colliderect(r) for rr, _ in tgt.hitboxes()):
                    tgt.hurt(self, 1, kind, src)
        self.event("swish", x=src.x)

    def vehicle_melee(self, v, x, y, w, h, dmg, kind="melee"):
        r = pygame.Rect(int(x - w / 2), int(y - h / 2), int(w), int(h))
        for rr, e, part in self.hitlist():
            if rr.colliderect(r):
                e.hurt(self, dmg, kind, v, part)
        for b in self.level.blocks_near(r.left, r.right):
            if b.alive and b.hp is not None and b.rect.colliderect(r):
                self.hurt_block(b, dmg, v)

    def try_enter(self, p):
        for v in self.vehicles:
            if v.can_enter(p):
                v.enter(self, p)
                return True
        return False

    def pickup(self, p, it):
        k = it.kind
        if k in WEAPONS and k != "pistol":
            p.give_weapon(k)
            self.event("weapon", p=p.idx, name=WEAPONS[k]["name"], col=WEAPON_COL[k])
        elif k == "bombs":
            p.bombs = min(99, p.bombs + 10)
            if p.vehicle is not None and hasattr(p.vehicle, "shells"):
                p.vehicle.shells = min(30, p.vehicle.shells + 6)
            self.event("ammo", p=p.idx)
        elif k == "fix":
            v = p.vehicle
            if v is not None:
                v.hp = min(v.max_hp, v.hp + v.max_hp // 2)
                self.event("fix", p=p.idx)
            else:
                p.add_points(self, self.points(500))
                self.event("points", p=p.idx, n=500)
        elif k == "1up":
            p.lives += 1
            self.event("oneup", p=p.idx)
        else:
            n = POINT_ITEMS.get(k, 100)
            p.add_points(self, self.points(n))
            self.fx.pop(it.x, it.y - 16, str(self.points(n)), (255, 230, 120))
            self.event("points", p=p.idx, n=n)

    # ------------------------------------------------------------ the tick
    def tick(self, inputs):
        """inputs: {player idx: PSnap or None}."""
        self.t += 1
        self.noise = None
        self.theme.update()
        for fn in self.level.due(self.cam_x + self.vw + 30):
            fn(self)
        due = [t for t in self.timers if t[0] <= self.t]
        if due:
            self.timers = [t for t in self.timers if t[0] > self.t]
            for _, fn in due:
                fn(self)
        for p in self.players:
            p.tick(self, inputs.get(p.idx))
        if self.level.water is not None:
            self.tick_water(self.level.water)
        if self.fly_at is not None:
            live = [p for p in self.players if p.playing]
            if live and all(p.vehicle is not None and p.vehicle.flies for p in live):
                self.scroll, self.fly_at = self.fly_at, None
                self.go_t = 150
                self.event("go")
        for v in self.vehicles:
            v.tick(self)
        for e in list(self.enemies):
            if not e.gone:
                e.tick(self)
        for h in self.hostages:
            h.tick(self)
        for it in self.items:
            it.tick(self)
        self.tick_pshots()
        self.tick_eshots()
        for b in self.level.blocks:
            if b.flash:
                b.flash -= 1
        self.tick_lock()
        self.update_cam()
        self.fx.update(self.level.ground_y)
        self.terrain.warm(self.cam_x)
        behind = self.cam_x - 90
        floor = self.level.bottom + 80
        self.enemies = [e for e in self.enemies if not e.gone and (e.x > behind or e is self.boss) and e.y < floor]
        self.vehicles = [v for v in self.vehicles if not v.gone and (v.x > behind or v.pilot is not None)]
        self.hostages = [h for h in self.hostages if not h.gone and h.x > behind - 40]
        self.items = [i for i in self.items if not i.gone and i.x > behind]
        if self.go_t:
            self.go_t -= 1
        if self.won:
            self.clear_t += 1

    def tick_water(self, wy):
        """Into the coolant: players go under for a life, troopers just go under."""
        for p in self.players:
            if p.state == "play" and p.vehicle is None and p.y > wy + 8:
                self.splash(p.x, wy)
                p.invuln = 0
                p.hurt(self, 9, "fall")
        for e in self.enemies:
            if e.alive and not e.gone and e.y > wy + 6 and not getattr(e, "swims", False):
                self.splash(e.x, wy)
                e.alive = False
                e.gone = True

    def splash(self, x, wy):
        for i in range(10):
            self.fx.part(x + self.rng.uniform(-6, 6), wy - 1, self.rng.uniform(-1.2, 1.2), self.rng.uniform(-3.2, -1.2),
                         26, "spark", (170, 240, 250), 2, GRAV)
        self.event("splash", x=x)

    def update_cam(self):
        live = [p for p in self.players if p.playing]
        if live:
            lead = max((p.vehicle or p).x for p in live)
            back = min((p.vehicle or p).x for p in live)
            target = lead - self.vw * CAM_LEAD
            nx = max(self.cam_x, min(target, back - 14))
        else:
            nx = self.cam_x
        if self.scroll:
            nx = max(nx, self.cam_x + self.scroll)
        limit = self.level.end - self.vw
        if self.lock is not None:
            limit = min(limit, self.lock["right"] - self.vw)
        self.cam_x = max(self.cam_x, min(nx, limit))
        if live:
            feet = 0.0
            for p in live:
                e = p.vehicle or p
                g = None if e.on_ground else self.level.ground_y(e.x)
                feet += e.y if g is None else max(e.y, g)
            feet /= len(live)
            ty = feet - self.vh * 0.68
            if any(p.vehicle is not None and p.vehicle.flies for p in live):
                ty = self.cam_y
            ty = max(self.level.top, min(self.level.bottom - self.vh, ty))
            self.cam_y += (ty - self.cam_y) * 0.08

    def tick_pshots(self):
        L = self.level
        hits = self.hitlist()
        for s in self.pshots:
            if not s.alive:
                continue
            s.t += 1
            s.life -= 1
            k = s.kind
            if k == "ray":
                if s.t == 1:
                    self.do_ray(s, hits)
                if s.life <= 0:
                    s.alive = False
                continue
            if k == "zap":
                if s.t == 1:
                    self.do_zap(s, hits)
                if s.life <= 0:
                    s.alive = False
                continue
            if k == "packet":
                self.steer(s, hits)
            elif k in ("grenade", "bomb"):
                s.vy += GRAV
            elif k == "shell":
                s.vy += GRAV * 0.45
            elif k == "flame":
                s.vx *= 0.94
                s.vy = s.vy * 0.94 - 0.03
                if s.t % 3 == 0:
                    s.r = min(9, s.r + 1)
            s.x += s.vx
            s.y += s.vy
            if s.life <= 0 or not (self.cam_x - 50 < s.x < self.cam_x + self.vw + 50) or \
                    s.y > self.cam_y + self.vh + 60 or s.y < self.cam_y - 240:
                if k in EXPLOSIVE and s.life <= 0:
                    self.boom_shot(s)
                s.alive = False
                continue
            hit = L.solid(s.x, s.y)
            if hit is not None:
                if k == "grenade" and s.bounce > 0:
                    s.x -= s.vx
                    s.y -= s.vy
                    s.vy *= -0.42
                    s.vx *= 0.65
                    s.bounce -= 1
                    self.event("bounce", x=s.x)
                elif k in EXPLOSIVE:
                    self.boom_shot(s)
                    continue
                elif k == "flame":
                    s.vy = min(0, s.vy)
                    s.y -= 1
                else:
                    if hit is not True and hit.hp is not None:
                        self.hurt_block(hit, s.dmg, s)
                    self.fx.sparks(s.x - s.vx, s.y - s.vy, 2)
                    s.alive = False
                    continue
            sr = s.rect()
            for r, e, part in hits:
                if not e.alive or e in s.hit:
                    continue
                if r.colliderect(sr):
                    if k in EXPLOSIVE:
                        e.hurt(self, s.dmg if k != "packet" else 4, "blast" if k != "packet" else "bullet", s, part)
                        self.boom_shot(s)
                        break
                    kind = "fire" if k == "flame" else k
                    e.hurt(self, s.dmg, kind, s, part)
                    if k != "flame":
                        self.fx.sparks(s.x, s.y, 2 if k != "pellet" else 3)
                    self.event("hit", big=e.big)
                    if s.pierce > 0:
                        s.hit.add(e)
                        s.pierce -= 1
                    else:
                        s.alive = False
                        break
            if not s.alive:
                continue
            # shooting down rockets and blowing up breakables in the way of flames
            if k in ("bullet", "hmg", "vulcan", "pellet", "flame"):
                for es in self.eshots:
                    if es.kind == "erocket" and es.alive and abs(es.x - s.x) < 6 and abs(es.y - s.y) < 6:
                        es.alive = False
                        self.fx.boom(es.x, es.y, "s")
                        self.event("boom", size="s", x=es.x, team=0)
                        if k != "flame":
                            s.alive = False
                        break
            if k == "flame" and s.t % 4 == 0:
                for b in L.blocks_near(s.x):
                    if b.alive and b.hp is not None and b.rect.colliderect(sr):
                        self.hurt_block(b, 1, s)
        self.pshots = [s for s in self.pshots if s.alive]

    def boom_shot(self, s):
        r, dmg, size = EXPLOSIVE[s.kind]
        s.alive = False
        self.explode(s.x, s.y, r, dmg, 0, size, s)

    def steer(self, s, hits):
        d = s.data
        if d["target"] is None or not d["target"].alive:
            best, bd = None, 170
            for r, e, part in hits:
                dx, dy = r.centerx - s.x, r.centery - s.y
                if dx * d["facing"] < -10:
                    continue
                dist = math.hypot(dx, dy)
                if dist < bd:
                    best, bd = e, dist
            d["target"] = best
        sp = min(4.4, math.hypot(s.vx, s.vy) + 0.16)
        ang = math.atan2(s.vy, s.vx)
        if d["target"] is not None:
            tx, ty = d["target"].center()
            want = math.atan2(ty - s.y, tx - s.x)
            diff = (want - ang + math.pi) % (2 * math.pi) - math.pi
            ang += max(-0.11, min(0.11, diff))
        s.vx, s.vy = math.cos(ang) * sp, math.sin(ang) * sp
        if s.t % 2 == 0:
            self.fx.smoke(s.x - s.vx * 2, s.y - s.vy * 2, 1, vy=-0.1)

    def do_ray(self, s, hits):
        """A laser beam: straight out to 230 px or the first wall, through everything on the way."""
        L = self.level
        x, y = s.x, s.y
        dx, dy = s.vx, s.vy
        n = 0
        while n < 230:
            n += 3
            px, py = x + dx * n, y + dy * n
            if L.solid(px, py):
                self.fx.sparks(px, py, 1, (160, 255, 170))
                break
        s.data["len"] = n
        seen = set()
        for r, e, part in hits:
            if e in seen or not e.alive:
                continue
            # does the segment pass through r?
            if r.clipline(x, y, x + dx * n, y + dy * n):
                seen.add(e)
                e.hurt(self, 1, "ray", s, part)

    def do_zap(self, s, hits):
        """Chain lightning: to the nearest target ahead, then hop to up to three more."""
        pts = [(s.x, s.y)]
        done = set()
        cx, cy = s.x, s.y
        facing = 1 if s.vx >= 0 else -1
        for hop in range(4):
            best, bd = None, (130 if hop == 0 else 80)
            for r, e, part in hits:
                if e in done or not e.alive:
                    continue
                dx, dy = r.centerx - cx, r.centery - cy
                if hop == 0 and (dx * facing < 0 or abs(dy) > abs(dx) + 30):
                    continue
                dist = math.hypot(dx, dy)
                if dist < bd:
                    best, bd = (e, r, part), dist
            if best is None:
                break
            e, r, part = best
            done.add(e)
            e.hurt(self, s.dmg, "zap", s, part)
            cx, cy = r.centerx, r.centery
            pts.append((cx, cy))
        if len(pts) == 1:
            pts.append((s.x + facing * 50, s.y + self.rng.uniform(-6, 6)))
        s.data["pts"] = pts

    def tick_eshots(self):
        L = self.level
        targets = []
        for p in self.players:
            if p.playing:
                t = p.vehicle if p.vehicle is not None else p
                for r, part in t.hitboxes():
                    targets.append((r, t))
        for s in self.eshots:
            if not s.alive:
                continue
            s.t += 1
            s.life -= 1
            k = s.kind
            if k in ("egrenade", "eshell", "ebomb", "ehex"):
                s.vy += GRAV * (0.5 if k in ("eshell", "ehex") else 1)
            elif k == "emissile" and s.data:
                tgt = self.target_for(s.data["from"]) if s.data.get("from") else None
                if tgt is not None and s.t < 90:
                    tx, ty = tgt.center()
                    ang = math.atan2(s.vy, s.vx)
                    want = math.atan2(ty - s.y, tx - s.x)
                    diff = (want - ang + math.pi) % (2 * math.pi) - math.pi
                    ang += max(-0.04, min(0.04, diff))
                    sp = math.hypot(s.vx, s.vy)
                    s.vx, s.vy = math.cos(ang) * sp, math.sin(ang) * sp
                if s.t % 3 == 0:
                    self.fx.smoke(s.x, s.y, 1, vy=-0.1)
            elif k == "efire":
                s.vx *= 0.97
                s.vy = s.vy * 0.97 - 0.02
            elif k == "esine":
                d = s.data
                d["ph"] += d["w"]
                s.y = d["y0"] + math.sin(d["ph"]) * d["a"]
            elif k == "earc":
                g = L.ground_y(s.x + s.vx)
                if g is None:
                    s.alive = False
                    continue
                s.y = g - 4
            s.x += s.vx
            s.y += s.vy
            if s.life <= 0 or not (self.cam_x - 80 < s.x < self.cam_x + self.vw + 80) or \
                    s.y > self.cam_y + self.vh + 40:
                s.alive = False
                continue
            if k == "erocket" and s.t % 3 == 0:
                self.fx.smoke(s.x - s.vx * 3, s.y, 1, vy=-0.2)
            if k not in ("efire", "earc") and L.solid(s.x, s.y):
                s.alive = False
                if k in ENEMY_BOOM:
                    r, size = ENEMY_BOOM[k]
                    self.explode(s.x, s.y - 2, r, 1, 1, size, s)
                else:
                    self.fx.sparks(s.x, s.y, 2, (255, 150, 150))
                continue
            sr = s.rect()
            for r, t in targets:
                if r.colliderect(sr):
                    if k in ENEMY_BOOM:
                        rr, size = ENEMY_BOOM[k]
                        s.alive = False
                        self.explode(s.x, s.y, rr, 1, 1, size, s)
                    else:
                        t.hurt(self, s.dmg, "fire" if k == "efire" else "bullet", s)
                        if k != "efire":
                            s.alive = False
                    break
        self.eshots = [s for s in self.eshots if s.alive]

    # ------------------------------------------------------------ drawing
    def draw(self, surf):
        ox, oy = self.fx.offset()
        cx, cy = int(self.cam_x) - ox, int(self.cam_y) - oy
        th = self.theme
        th.draw_back(surf, cx, cy)
        for x, y, kind, data in sorted_in(self.level.props, cx - 90, cx + self.vw + 90):
            th.draw_prop(surf, x, y, kind, data, cx, cy)
        self.terrain.draw(surf, cx, cy, self.vw)
        self.fx.draw_back(surf, cx, cy)
        for b in self.level.blocks_near(cx - 40, cx + self.vw + 40):
            if b.alive and b.hp is not None:
                th.draw_block(surf, b, cx, cy)
        lo, hi = cx - 70, cx + self.vw + 70
        for h in self.hostages:
            if lo < h.x < hi:
                h.draw(surf, self, cx, cy)
        for it in self.items:
            if lo < it.x < hi:
                it.draw(surf, self, cx, cy)
        if self.boss is not None and not self.boss.gone:
            self.boss.draw(surf, self, cx, cy)
        for e in self.enemies:
            if e is not self.boss and lo < e.x < hi:
                e.draw(surf, self, cx, cy)
        for v in self.vehicles:
            if v.pilot is None and lo < v.x < hi:
                v.draw(surf, self, cx, cy)
        for p in self.players:
            if p.vehicle is not None:
                p.vehicle.draw(surf, self, cx, cy)
            else:
                p.draw(surf, self, cx, cy)
        self.draw_shots(surf, cx, cy)
        self.fx.draw(surf, cx, cy)
        for x, y, kind, data in sorted_in(self.level.fore, cx - 90, cx + self.vw + 90):
            th.draw_prop(surf, x, y, kind, data, cx, cy)
        th.draw_front(surf, cx, cy)
        if self.fx.flash:
            surf.fill(self.fx.flash_now(), special_flags=pygame.BLEND_RGB_ADD)

    def draw_shots(self, surf, cx, cy):
        for s in self.pshots:
            x, y = int(s.x - cx), int(s.y - cy)
            k = s.kind
            if k == "bullet":
                surf.fill((255, 240, 150), (x - 2, y - 1, 4, 2))
                surf.fill((255, 255, 255), (x - 1, y - 1, 2, 2))
            elif k in ("hmg", "vulcan"):
                ex, ey = x - int(s.vx * 1.2), y - int(s.vy * 1.2)
                pygame.draw.line(surf, (255, 190, 80), (ex, ey), (x, y), 2)
                surf.fill((255, 255, 220), (x - 1, y - 1, 2, 2))
            elif k == "pellet":
                surf.fill((255, 230, 120), (x - 1, y - 1, 3, 3))
            elif k == "packet":
                pygame.draw.circle(surf, (20, 30, 50), (x, y), 4)
                pygame.draw.circle(surf, (90, 200, 255), (x, y), 3)
                surf.fill((255, 255, 255), (x - 1, y - 1, 2, 2))
            elif k == "flame":
                rr = int(s.r)
                k2 = s.t / max(1, s.t + s.life)
                col = (255, 250, 180) if k2 < 0.25 else (255, 190, 70) if k2 < 0.55 else (230, 90, 40)
                pygame.draw.circle(surf, col, (x, y), rr)
                if k2 < 0.6:
                    pygame.draw.circle(surf, (255, 255, 230), (x, y), max(1, rr // 2))
            elif k == "ray":
                n = s.data["len"]
                ex, ey = int(s.x + s.vx * n - cx), int(s.y + s.vy * n - cy)
                pygame.draw.line(surf, (40, 200, 90), (x, y), (ex, ey), 5)
                pygame.draw.line(surf, (140, 255, 170), (x, y), (ex, ey), 3)
                pygame.draw.line(surf, (255, 255, 255), (x, y), (ex, ey), 1)
            elif k == "zap":
                pts = s.data["pts"]
                if pts:
                    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                        mid = []
                        for i in range(1, 5):
                            t = i / 5
                            mid.append((ax + (bx - ax) * t + self.rng.uniform(-4, 4) - cx,
                                        ay + (by - ay) * t + self.rng.uniform(-4, 4) - cy))
                        line = [(ax - cx, ay - cy)] + mid + [(bx - cx, by - cy)]
                        pygame.draw.lines(surf, (150, 100, 255), False, line, 3)
                        pygame.draw.lines(surf, (235, 220, 255), False, line, 1)
            elif k in ("grenade", "bomb"):
                g = self.cache.get("gren")
                if g is None:
                    from .art import grenade_sprite
                    g = self.cache["gren"] = grenade_sprite()
                rg = pygame.transform.rotate(g, (s.t * 25) % 360) if k == "grenade" else g
                surf.blit(rg, (x - rg.get_width() // 2, y - rg.get_height() // 2))
            elif k == "shell":
                pygame.draw.circle(surf, (20, 20, 30), (x, y), 4)
                pygame.draw.circle(surf, (255, 220, 120), (x, y), 3)
        for s in self.eshots:
            x, y = int(s.x - cx), int(s.y - cy)
            k = s.kind
            if k in ("ebullet", "epop"):
                c = (255, 120, 220) if k == "epop" else (255, 110, 90)
                pygame.draw.circle(surf, (60, 10, 20), (x, y), 3)
                pygame.draw.circle(surf, c, (x, y), 2)
                surf.fill((255, 255, 255), (x, y - 1, 1, 1))
            elif k == "erocket":
                pygame.draw.line(surf, (20, 20, 30), (x - 6, y), (x + 6, y), 5)
                pygame.draw.line(surf, (200, 200, 210), (x - 5, y), (x + 5, y), 3)
                surf.fill((255, 80, 60), (x + (5 if s.vx > 0 else -6), y - 1, 2, 3))
                if s.t % 4 < 2:
                    surf.fill((255, 200, 80), (x - (8 if s.vx > 0 else -6), y - 1, 3, 3))
            elif k in ("egrenade", "ebomb"):
                pygame.draw.circle(surf, (20, 20, 30), (x, y), 4)
                pygame.draw.circle(surf, (150, 110, 200), (x, y), 3)
                surf.fill((255, 214, 60), (x - 1, y - 3, 2, 1))
            elif k == "eshell":
                pygame.draw.circle(surf, (20, 20, 30), (x, y), 4)
                pygame.draw.circle(surf, (255, 120, 80), (x, y), 3)
            elif k == "eorb":
                pygame.draw.circle(surf, (60, 10, 40), (x, y), 5)
                pygame.draw.circle(surf, (255, 90, 200), (x, y), 4)
                pygame.draw.circle(surf, (255, 220, 250), (x, y), 2)
            elif k == "efire":
                pygame.draw.circle(surf, (255, 150, 60), (x, y), int(s.r))
                pygame.draw.circle(surf, (255, 240, 160), (x, y), max(1, int(s.r) // 2))
            elif k == "esine":
                pygame.draw.circle(surf, (20, 40, 60), (x, y), 4)
                pygame.draw.circle(surf, (110, 230, 255), (x, y), 3)
                surf.fill((255, 255, 255), (x - 1, y - 1, 2, 2))
            elif k == "earc":
                rng = self.rng
                pts = [(x + rng.randint(-2, 2), y + 4 - i * 3) for i in range(5)]
                pygame.draw.lines(surf, (90, 200, 255), False, pts, 3)
                pygame.draw.lines(surf, (240, 250, 255), False, pts, 1)
                surf.fill((255, 255, 200), (x - 4, y + 3, 9, 1))
            elif k == "ehex":
                g = self.cache.get(("hex", s.data["c"]))
                if g is None:
                    from overclock import font
                    g = self.cache[("hex", s.data["c"])] = font.render(s.data["c"], (190, 220, 255), 1,
                                                                         (20, 40, 140))
                surf.blit(g, (x - g.get_width() // 2, y - g.get_height() // 2))
            elif k == "emissile":
                pygame.draw.circle(surf, (20, 20, 30), (x, y), 4)
                pygame.draw.circle(surf, (230, 230, 240), (x, y), 3)
                surf.fill((255, 60, 60), (x - 1, y - 1, 2, 2))
            else:
                pygame.draw.circle(surf, (255, 110, 90), (x, y), 3)
