"""One round of the show, a room at a time: the players, the horde, shots, bullets, prizes, doors, the boss.

Room states:
  intro     the doors shut behind you; a moment to get your bearings
  fight     the room's script sends the horde through the doors
  vault     the bonus room: prizes rain down against the clock
  clear     everything's down; the exits light up with what's behind them; walk through one
  exit      the camera pans to the next room
  boss      the round's boss
  bossdead  it's going up in flames; then done = "boss"
"""
import math

import pygame

from overclock import font
from overclock.fx import FX
from . import rooms, weapons
from .bosses import BOSSES
from .art import BARS
from .const import (CX, CY, DIRV, DOOR, DOOR_AT, FX0, FX1, FY0, FY1, H, OPP, POWER_TIME, PRIZE_BY_ID, PRIZES,
                    ROUNDS, SIDES, TAU, TOP, W, WEAPON_COL, WEAPONS, clamp, door_spawn, rng)
from .controls import PSnap
from .enemies import TYPES, Forkling, Popup, Thief
from .player import DASH_SPEED, DASH_TICKS, INV_HIT, INV_SPAWN
from .studio import Door

ADD = pygame.BLEND_ADD
CELL = 20
BARS_TEXT = "WE'LL BE RIGHT BACK"
NO_INPUT = PSnap()
GW, GH = W // CELL + 1, H // CELL + 1

HOST_KILLS = ["WHAT A HIT!", "THE CROWD GOES WILD!", "LOOK AT THAT COMBO!", "UNBELIEVABLE!", "NOW THAT'S TELEVISION!"]
HOST_HURT = ["OOH! THAT'S GOTTA HURT!", "TECHNICAL DIFFICULTIES!", "STAY WITH US, FOLKS!", "OUCH! NOT ON LIVE TV!"]
HOST_START = {
    "FIGHT": ["LET'S PLAY CACHE PRIZES!", "CONTESTANT, ARE YOU READY?", "HERE THEY COME, FOLKS!"],
    "PRIZES": ["IT'S RAINING PRIZES!", "GRAB EVERYTHING YOU CAN!"],
    "WEAPONS": ["THE ARMORY! TAKE YOUR PICK!", "NEW TOYS FOR OUR CONTESTANT!"],
    "DANGER": ["DANGER ROOM! DOUBLE POINTS!", "OOH, RISKY! DOUBLE OR NOTHING!"],
    "VAULT": ["THE VAULT IS OPEN! GRAB IT ALL!"],
}


class Bullet:
    __slots__ = ("x", "y", "vx", "vy", "r", "img", "grazed", "kind")

    def __init__(self, x, y, vx, vy, r, img, kind="disc"):
        self.x, self.y, self.vx, self.vy, self.r, self.img = x, y, vx, vy, r, img
        self.grazed = False
        self.kind = kind


class Pickup:
    __slots__ = ("kind", "data", "x", "y", "z", "vz", "life", "t", "vx", "vy")

    def __init__(self, kind, x, y, data=None, life=480, z=10.0):
        self.kind, self.data = kind, data
        self.x, self.y = x, y
        self.z, self.vz = z, 0.0
        self.life = life
        self.t = 0
        self.vx = self.vy = 0.0


def next_extend(at):
    """Extra lives at 500,000, 1.5 million, 3 million, 5 million, then every 3 million."""
    for step in (500000, 1500000, 3000000, 5000000):
        if at < step:
            return step
    return at + 3000000


class World:
    def __init__(self, game, run):
        self.game = game
        self.run = run
        self.art = game.art
        self.audio = game.audio
        self.studio = game.studio
        self.fx = FX(self.art, game.max_sparks)
        self.round = run.round
        self.loop = run.loop
        d = run.diff
        self.hp_scale = 1.0 + 0.6 * self.loop
        self.speed_scale = d["speed"] * (1 + 0.08 * self.loop) * (1 + 0.04 * self.round)
        self.fire_scale = d["fire"] * (1 + 0.12 * self.round) * (1 + 0.25 * self.loop)
        self.bullet_scale = d["bullet"] * (1 + 0.05 * self.round)
        self.max_enemies = game.max_enemies
        self.max_bullets = game.max_bullets
        self.players = run.players
        self.enemies, self.new = [], []
        self.shots, self.bullets, self.pickups = [], [], []
        self.boss = None
        self.doors = {s: Door() for s in SIDES}
        self.exits = {}
        self.state, self.st = "intro", 0
        self.kind, self.entry = "FIGHT", "S"
        self.events, self.room_t = [], 0
        self.queues = {s: [] for s in SIDES}
        self.qcd = {s: 0 for s in SIDES}
        self.prize_cd = 200
        self.grid = {}
        self.tick_n = 0
        self.pan = None
        self.bg = None
        self.host = None          # [text, ticks shown, duration]
        self.banner = None        # [text, colour, ticks, duration, small text]
        self.bomb_t = 0
        self.done = None
        self.layer = pygame.Surface((W, H))
        self.vault_t = 0
        self.say_cd = 0
        self.no_hit = True
        self.room_score = 0

    # ================================================================ rooms
    def start_round(self):
        self.start_room("FIGHT", "S", first=True)
        self.banner_show(ROUNDS[self.round % len(ROUNDS)]["name"], (255, 255, 255), 150,
                         "ROUND %d" % (self.round + 1))
        self.audio.song(ROUNDS[self.round % len(ROUNDS)]["song"])

    def start_room(self, kind, entry, first=False):
        self.kind, self.entry = kind, entry
        self.state, self.st = "intro", 0
        self.bg = self.studio.background(self.round, kind)
        self.enemies.clear(); self.new.clear(); self.shots.clear(); self.bullets.clear()
        self.pickups = [p for p in self.pickups if p.kind == "key"]
        for pk in self.pickups:
            pk.x, pk.y = CX, CY
        self.fx.clear()
        self.room_t = 0
        self.no_hit = True
        self.room_score = 0
        for s in SIDES:
            self.queues[s] = []
            self.doors[s].mode = "closed"
            self.doors[s].open = 0.0
        self.doors[entry].open = 1.0
        self.exits = {}
        self.boss = None
        spec = rooms.KINDS[kind]
        self.prize_cd = 150 if kind != "BOSS" else 10 ** 9
        self.prize_every = spec["prize_every"]
        self.score_k = spec["score"]
        self.events = [] if kind == "BOSS" else rooms.plan(self.round, self.run.room_idx, kind,
                                                            self.run.diff["spawn"], self.loop)
        ex, ey = DOOR_AT[entry]
        dx, dy = DIRV[entry]
        live = [p for p in self.players if p.joined and not p.out]
        for i, p in enumerate(live):
            off = (i - (len(live) - 1) / 2) * 18
            px = ex - dx * 18 + (off if dx == 0 else 0)
            py = ey - dy * 18 + (off if dy == 0 else 0)
            p.place(px, py)
            p.aim = math.atan2(-dy, -dx)
            p.dashed_through.clear()
        if kind == "BOSS":
            self.boss = BOSSES[ROUNDS[self.round % len(ROUNDS)]["boss"]](self)
            self.audio.song(None)
        elif kind == "VAULT":
            self.vault_t = 22 * 60
            self.audio.song("vault")
        elif not first:
            self.say(rng.choice(HOST_START.get(kind, HOST_START["FIGHT"])))
            if self.audio.current != ROUNDS[self.round % len(ROUNDS)]["song"]:
                self.audio.song(ROUNDS[self.round % len(ROUNDS)]["song"])

    def room_label(self):
        k = rooms.KINDS[self.kind]
        if self.kind == "BOSS":
            return self.boss.NAME if self.boss else "BOSS"
        if self.kind == "VAULT":
            return "BONUS ROUND"
        return "ROOM %d  %s" % (self.run.room_idx + 1, k["label"])

    def open_exits(self):
        owned = max((len(p.weapons) for p in self.players if p.joined), default=0)
        rn = ROUNDS[self.round % len(ROUNDS)]["rooms"]
        self.exits = rooms.choices(self.entry, self.round, self.run.room_idx, rn, self.run.keys, owned)
        for s, k in self.exits.items():
            self.doors[s].mode = "exit"
        self.audio.play("doors", gap=1)

    def leave(self, side):
        kind = self.exits[side]
        if kind == "VAULT":
            self.run.keys -= rooms.VAULT_KEYS
        elif self.kind not in ("VAULT",):
            self.run.room_idx += 1
        self.state, self.st = "exit", 0
        old = self.bg
        self.pan = (old, side, kind)
        self.bg_next = self.studio.background(self.round, kind)
        self.audio.play("whoosh", gap=1)
        for s in SIDES:
            self.doors[s].mode = "closed"

    # ================================================================ helpers the enemies use
    def spawn(self, cls, x, y, side=None, **kw):
        e = cls(self, x, y, side, **kw)
        self.new.append(e)
        return e

    def shoot(self, x, y, ang, speed, size="s", color="pink"):
        if len(self.bullets) >= self.max_bullets:
            return None
        sp = speed * self.bullet_scale
        img = self.art.bullets[(size, color)]
        r = {"s": 2.4, "m": 3.4, "l": 5.0}[size]
        b = Bullet(x, y, math.cos(ang) * sp, math.sin(ang) * sp, r, img)
        self.bullets.append(b)
        return b

    def shoot_img(self, x, y, ang, speed, img, r, kind="img"):
        if len(self.bullets) >= self.max_bullets:
            return None
        sp = speed * self.bullet_scale
        b = Bullet(x, y, math.cos(ang) * sp, math.sin(ang) * sp, r, img, kind)
        self.bullets.append(b)
        return b

    def aim_at(self, x, y):
        best, bd = None, 1e9
        for p in self.players:
            if p.joined and p.alive:
                d = (p.x - x) ** 2 + (p.y - y) ** 2
                if d < bd:
                    best, bd = p, d
        if best is None:
            return math.pi / 2
        return math.atan2(best.y - y, best.x - x)

    def nearest_player(self, x, y):
        best, bd = None, 1e9
        for p in self.players:
            if p.joined and p.alive:
                d = (p.x - x) ** 2 + (p.y - y) ** 2
                if d < bd:
                    best, bd = p, d
        return best

    def far_door(self, x, y):
        ps = [p for p in self.players if p.joined and p.alive] or [None]
        def score(s):
            dx, dy = DOOR_AT[s]
            near = (dx - x) ** 2 + (dy - y) ** 2
            far = min(((dx - p.x) ** 2 + (dy - p.y) ** 2) for p in ps) if ps[0] else 0
            return far - near * 0.5
        return max(SIDES, key=score)

    def thief_escaped(self, e):
        self.say("THE THIEF GOT AWAY WITH A KEY!", 2)
        self.audio.play("buzzer", gap=10)

    def draw_text(self, surf, s, x, y, col):
        font.draw(surf, s, x, y, col, align="center")

    def say(self, text, prio=1, dur=130):
        """A line from the host, in the panel at the bottom."""
        if self.host and self.host[1] < self.host[2] - 30 and prio <= self.host[3]:
            return
        if self.say_cd > 0 and prio <= 1:
            return
        self.host = [text, 0, dur, prio]
        self.say_cd = dur + 120

    def banner_show(self, text, col, dur=90, small=None):
        self.banner = [text, col, 0, dur, small]

    def led(self, kind, x, s=1.0):
        self.fx.events.append((kind, clamp(x / W, 0.0, 1.0), s))

    # ================================================================ scoring
    def add_score(self, p, pts, x=None, y=None, show=False):
        pts = int(pts * self.run.diff["score"])
        if p.oc_time:
            pts *= 2
        p.score += pts
        self.room_score += pts
        while p.score >= p.next_extend:
            p.lives += 1
            p.next_extend = next_extend(p.next_extend)
            self.banner_show("EXTRA LIFE!", (110, 255, 150), 80, "%dP" % (p.idx + 1))
            self.audio.play("oneup", gap=1)
            self.led("oneup", p.x)
        if show and x is not None:
            self.fx.text(x, y - 6, str(pts), (255, 240, 160), 36)
        return pts

    # ================================================================ damage
    def damage(self, e, dmg, owner):
        if e.dead:
            return
        e.hp -= dmg
        e.flash = 4
        if e.hp <= 0:
            self.kill(e, owner)

    def kill(self, e, owner, quiet=False):
        if e.dead:
            return
        e.dead = True
        e.on_death(self)
        big = e.R >= 7 or isinstance(e, (Popup, Thief))
        if not quiet:
            size = 0.7 if e.R <= 4 else 1.4 if e.R <= 6 else 2.2
            self.fx.explode(e.x, e.y, size, "orange" if e.R > 4 else "red", led=False)
            self.led("boom", e.x, min(1.0, 0.2 + size * 0.25))
            self.audio.play("pop" if e.R <= 4 else "boom_s" if e.R <= 6 else "boom_m", gap=2 if e.R <= 4 else 3)
        if owner is not None:
            owner.kills += 1
            owner.combo += 1
            owner.combo_t = 100 + 30 * owner.chips.get("CHAIN", 0)
            owner.best_combo = max(owner.best_combo, owner.combo)
            pts = e.SCORE * owner.mult() * self.score_k
            self.add_score(owner, pts, e.x, e.y, show=big)
            owner.oc = min(1.0, owner.oc + (0.0035 if e.R <= 4 else 0.012) * (1.5 if owner.chips.get("GRAZE") else 1))
            if owner.combo in (25, 50, 100, 150, 200):
                self.say(rng.choice(HOST_KILLS))
                self.fx.text(owner.x, owner.y - 14, "%d COMBO!" % owner.combo, (255, 220, 90), 50)
        # drops
        lucky = 1 + 0.5 * max((p.chips.get("LUCKY", 0) for p in self.players if p.joined), default=0)
        if e.R <= 4:
            if rng.random() < 0.16 * lucky:
                self.drop_pickup("coin", e.x, e.y)
        else:
            for _ in range(rng.randint(1, 3)):
                self.drop_pickup("coin", e.x + rng.uniform(-5, 5), e.y + rng.uniform(-5, 5))
            if big and rng.random() < 0.08 * lucky:
                self.drop_pickup("weapon", e.x, e.y)
            elif big and rng.random() < 0.06 * lucky:
                self.drop_pickup("power", e.x, e.y)

    def blast(self, x, y, r, owner, dmg=3.0):
        """An explosion. owner None: it's the enemy's, and hurts players. Otherwise it hurts enemies."""
        if owner is None:
            for p in self.players:
                if p.joined and p.alive and (p.x - x) ** 2 + (p.y - y) ** 2 < (r + 3) ** 2:
                    self.hurt(p)
            return
        r2 = r * r
        for e in self.enemies:
            if not e.dead and (e.x - x) ** 2 + (e.y - y) ** 2 < r2 + e.r * e.r:
                self.damage(e, dmg, owner)
        if self.boss is not None:
            self.boss.blast(self, x, y, r, dmg, owner)

    def hurt(self, p, n=1):
        if not p.alive or p.invulnerable():
            return
        p.hp -= n
        p.inv = INV_HIT
        p.hurt_flash = 12
        p.combo = 0
        self.no_hit = False
        self.fx.shake = max(self.fx.shake, 3.0)
        self.led("hit", p.x)
        if p.hp <= 0:
            if p.chips.get("SAFE") and p.bombs > 0:
                p.hp = 1
                self.say("SAFE MODE! SAVED BY THE BOMB!", 2)
                self.bomb(p, free=False)
                return
            self.die(p)
        else:
            self.audio.play("hurt", gap=4)
            self.fx.sparks_at(p.x, p.y, 12, 2.0, "white")
            if rng.random() < 0.35:
                self.say(rng.choice(HOST_HURT))

    def die(self, p):
        p.alive = False
        p.respawn = 100
        p.deaths += 1
        p.power.clear()
        p.oc_time = 0
        p.dash_t = 0
        self.fx.explode(p.x, p.y, 3.0, "cyan" if p.idx == 0 else "pink")
        self.fx.shake = 6
        self.audio.play("death", gap=1)
        self.led("death", p.x)
        cur = p.weapons.get(p.weapon)
        if cur:
            cur[0] -= 1
            if cur[0] <= 0:
                del p.weapons[p.weapon]
                p.weapon = "BLASTER"
        p.lives -= 1
        if p.lives < 0:
            p.lives = 0
            p.out = True
            self.say("TECHNICAL DIFFICULTIES! %dP IS OFF THE AIR!" % (p.idx + 1), 3, 160)
        else:
            self.say(rng.choice(["WE'LL FIX IT IN POST!", "AND WE'RE BACK!", "A NEW BODY, SAME CONTESTANT!"]), 2)

    def respawn(self, p):
        p.alive = True
        p.hp = p.hp_max
        p.inv = INV_SPAWN
        p.dash_charges = p.dash_max()
        # a shockwave clears a little space
        self.fx.ring(p.x, p.y, 4, 3.0, 18, p.col)
        for e in self.enemies:
            d2 = (e.x - p.x) ** 2 + (e.y - p.y) ** 2
            if d2 < 45 ** 2 and not e.dead:
                if e.R <= 4:
                    self.kill(e, None)
                else:
                    d = math.sqrt(d2) or 1
                    e.vx, e.vy = (e.x - p.x) / d * 3, (e.y - p.y) / d * 3
                    e.stun = 30
        self.bullets = [b for b in self.bullets if (b.x - p.x) ** 2 + (b.y - p.y) ** 2 > 60 ** 2]

    def bomb(self, p, free=False):
        if not free:
            if p.bombs <= 0:
                self.audio.play("buzzer", gap=10)
                return
            p.bombs -= 1
        self.bomb_t = 40
        self.bullets.clear()
        p.inv = max(p.inv, 60)
        self.audio.play("bomb", gap=1)
        self.led("bomb", W / 2)
        self.fx.shake = 5
        for e in list(self.enemies):
            if not e.dead:
                self.damage(e, 10 if not e.BOSSLIKE else 4, p)
                e.stun = max(e.stun, 60)
        if self.boss is not None:
            self.boss.bombed(self, p)
        self.say("WE'LL BE RIGHT BACK!", 2, 90)

    def weapon_empty(self, p, name):
        self.fx.text(p.x, p.y - 14, name + " EMPTY", (255, 150, 150), 50)
        own = p.owned()
        p.weapon = own[-1] if len(own) > 1 else "BLASTER"
        self.audio.play("empty", gap=4)

    # ================================================================ pickups
    def drop_pickup(self, kind, x, y, data=None):
        x = clamp(x, FX0 + 8, FX1 - 8)
        y = clamp(y, FY0 + 8, FY1 - 8)
        if kind == "coin":
            pk = Pickup("coin", x, y, None, 420, z=6)
            pk.vx, pk.vy = rng.uniform(-0.8, 0.8), rng.uniform(-0.8, 0.8)
        elif kind == "weapon":
            if data is None:
                lucky = any(p.chips.get("LUCKY") for p in self.players if p.joined)
                pool = WEAPONS
                if lucky:
                    have = set().union(*(set(p.weapons) for p in self.players if p.joined))
                    pool = [w for w in WEAPONS if w not in have] or WEAPONS
                data = rng.choice(pool)
            pk = Pickup("weapon", x, y, data, 720, z=14)
        elif kind == "power":
            data = data or rng.choice(["ORBIT", "SHIELD", "SPEED", "MAGNET", "HEART", "HEART", "BOMB"])
            pk = Pickup("power", x, y, data, 720, z=14)
        elif kind == "prize":
            if data is None:
                tot = sum(p[3] for p in PRIZES)
                r = rng.uniform(0, tot)
                for pr in PRIZES:
                    r -= pr[3]
                    if r <= 0:
                        data = pr[0]
                        break
                data = data or "RAM"
            pk = Pickup("prize", x, y, data, 480, z=30)
        elif kind == "key":
            pk = Pickup("key", x, y, None, 10 ** 9, z=12)
        elif kind == "life":
            pk = Pickup("life", x, y, None, 900, z=14)
        else:
            pk = Pickup(kind, x, y, data, 600)
        self.pickups.append(pk)
        return pk

    def free_spot(self, margin=20):
        for _ in range(20):
            x = rng.uniform(FX0 + margin, FX1 - margin)
            y = rng.uniform(FY0 + margin, FY1 - margin)
            if all((p.x - x) ** 2 + (p.y - y) ** 2 > 40 ** 2 for p in self.players if p.joined and p.alive):
                return x, y
        return CX, CY

    def collect(self, p, pk):
        k = pk.kind
        if k == "coin":
            self.add_score(p, 100)
            p.oc = min(1.0, p.oc + 0.006)
            self.audio.play("coin", gap=2)
        elif k == "prize":
            pid, name, pts, _ = PRIZE_BY_ID[pk.data]
            pts = self.add_score(p, pts * self.score_k)
            p.round_prizes.append(pk.data)
            p.prizes_won += 1
            p.oc = min(1.0, p.oc + 0.04)
            self.fx.text(pk.x, pk.y - 8, str(pts), (255, 230, 120), 50)
            self.fx.sparks_at(pk.x, pk.y, 14, 1.8, "gold")
            self.audio.play("ding" if pts < 5000 else "jackpot", gap=2)
            self.led("prize", pk.x)
            if pts >= 3500 or rng.random() < 0.25:
                self.say(name + "!" if pts < 7000 else "IT'S " + name + "!!", 2 if pts >= 7000 else 1, 110)
        elif k == "weapon":
            lvl = p.give_weapon(pk.data)
            label = pk.data + (" MAX" if lvl >= 3 else " LV%d" % lvl)
            self.fx.text(p.x, p.y - 14, label, WEAPON_COL[pk.data], 60)
            self.audio.play("power", gap=2)
            self.led("pod", pk.x)
        elif k == "power":
            d = pk.data
            if d == "HEART":
                p.hp = min(p.hp_max, p.hp + 1)
                self.fx.text(p.x, p.y - 14, "+1 SIGNAL", (255, 120, 150), 50)
                self.audio.play("heal", gap=2)
            elif d == "BOMB":
                p.bombs = min(4 + p.chips.get("BAY", 0), p.bombs + 1)
                self.fx.text(p.x, p.y - 14, "+1 BOMB", (140, 170, 255), 50)
                self.audio.play("power", gap=2)
            else:
                p.power[d] = POWER_TIME[d] * 60
                self.fx.text(p.x, p.y - 14, d + "!", (255, 220, 90), 60)
                self.audio.play("power", gap=2)
            self.led("pod", pk.x)
        elif k == "key":
            self.run.keys += 1
            self.fx.text(p.x, p.y - 14, "KEY %d/%d" % (self.run.keys, rooms.VAULT_KEYS), (255, 215, 60), 60)
            self.audio.play("key", gap=2)
            self.led("prize", pk.x)
            if self.run.keys == rooms.VAULT_KEYS:
                self.say("THREE KEYS! LOOK FOR THE VAULT DOOR!", 2)
        elif k == "life":
            p.lives += 1
            self.banner_show("EXTRA LIFE!", (110, 255, 150), 80, "%dP" % (p.idx + 1))
            self.audio.play("oneup", gap=1)
            self.led("oneup", pk.x)

    # ================================================================ the tick
    def tick(self, snaps):
        self.tick_n += 1
        self.st += 1
        if self.say_cd > 0:
            self.say_cd -= 1
        if self.host:
            self.host[1] += 1
            if self.host[1] >= self.host[2]:
                self.host = None
            elif self.host[1] % 4 == 0 and self.host[1] < len(self.host[0]) * 2:
                self.audio.play("blip%d" % rng.randrange(4), gap=0)
        if self.banner:
            self.banner[2] += 1
            if self.banner[2] >= self.banner[3]:
                self.banner = None
        if self.bomb_t:
            self.bomb_t -= 1
        for d in self.doors.values():
            d.tick()
        if self.state == "exit":
            self.tick_exit()
            return
        for p in self.players:
            if p.joined:
                self.tick_player(p, snaps.get(p.idx))
        self.tick_director()
        self.tick_enemies()
        if self.boss is not None:
            self.boss.tick(self)
        self.tick_shots()
        self.tick_bullets()
        self.tick_pickups()
        self.fx.update()
        self.tick_state()

    def tick_exit(self):
        _, side, kind = self.pan
        if self.st >= 36:
            self.pan = None
            self.start_room(kind, OPP[side])

    def tick_state(self):
        st = self.state
        if st == "intro":
            showing = self.banner is not None and self.banner[2] < self.banner[3]
            if self.st == 1 and self.kind not in ("BOSS",) and not showing:     # (the round's name goes first)
                self.banner_show(self.room_label(), rooms.KINDS[self.kind]["col"], 80)
            if self.st >= (150 if self.kind == "BOSS" else 70):
                self.doors[self.entry].mode = "closed"
                self.state, self.st = ("boss" if self.kind == "BOSS" else "vault" if self.kind == "VAULT"
                                       else "fight"), 0
                if self.kind == "BOSS":
                    self.boss.begin(self)
            elif self.st == 20:
                self.doors[self.entry].mode = "closed"
        elif st == "fight":
            self.room_t += 1
            if self.room_t % 60 == 0:
                # a safety net: anything stuck outside the floor for 15 seconds gets written out of the show
                for e in self.enemies:
                    if not e.dead and e.BLOCKS and e.t > 900 and not (FX0 - 2 <= e.x <= FX1 + 2 and FY0 - 2 <= e.y <= FY1 + 2):
                        self.kill(e, None, quiet=True)
            if self.room_t > 120 and not self.events and not any(self.queues.values()) \
                    and not any(e.BLOCKS for e in self.enemies):
                self.room_clear()
        elif st == "vault":
            self.room_t += 1
            self.vault_t -= 1
            if self.vault_t % 18 == 0 and self.vault_t > 30:
                x, y = rng.uniform(FX0 + 14, FX1 - 14), rng.uniform(FY0 + 14, FY1 - 14)
                self.drop_pickup("prize" if rng.random() < 0.7 else "coin", x, y)
            if self.vault_t <= 0:
                for e in self.enemies:
                    if not e.dead:
                        self.kill(e, None)
                self.banner_show("TIME!", (255, 215, 60), 70)
                self.room_clear(vault=True)
        elif st == "clear":
            if self.st == 50:
                self.open_exits()
            if self.st > 50:
                for p in self.players:
                    if p.joined and p.alive:
                        for side in self.exits:
                            if self.in_door(p, side):
                                self.leave(side)
                                return
        elif st == "boss":
            if self.boss is not None and self.boss.dead:
                self.state, self.st = "bossdead", 0
                self.bullets.clear()
                for e in self.enemies:
                    if not e.dead:
                        self.kill(e, None)
                self.audio.song(None)
                self.say("WHAT A SHOW! " + self.boss.NAME + " IS OFF THE AIR!", 3, 170)
                self.led("bossdown", CX)
        elif st == "bossdead":
            if self.st > 200:
                self.done = "boss"
        if st not in ("exit",) and self.players_out():
            self.done = "over"

    def players_out(self):
        joined = [p for p in self.players if p.joined]
        return bool(joined) and all(p.out for p in joined)

    def room_clear(self, vault=False):
        self.state, self.st = "clear", 0
        self.shots.clear()                  # nothing left to hit: tidy the floor for the door choice
        if not vault:
            self.banner_show("ROOM CLEAR!", (110, 255, 150), 90)
            bonus = 5000 * (self.run.room_idx + 1) * (2 if self.no_hit else 1)
            for p in self.players:
                if p.joined and not p.out:
                    self.add_score(p, bonus)
            self.fx.text(CX, CY + 20, "BONUS %d" % int(bonus * self.run.diff["score"]), (255, 230, 120), 90)
            if self.no_hit:
                self.fx.text(CX, CY + 32, "NO HIT X2", (110, 255, 150), 90)
        self.audio.play("applause", gap=1)
        self.audio.play("fanfare", gap=1)
        self.led("clear", CX)
        self.say(rng.choice(["ROOM CLEAR! PICK A DOOR, ANY DOOR!", "WHAT'S BEHIND DOOR NUMBER THREE?",
                             "CLEAR! WHERE TO NEXT, CONTESTANT?"]), 2)

    def in_door(self, p, side):
        if side == "N":
            return p.y < FY0 - 2 and abs(p.x - CX) < DOOR
        if side == "S":
            return p.y > FY1 + 2 and abs(p.x - CX) < DOOR
        if side == "W":
            return p.x < FX0 - 2 and abs(p.y - CY) < DOOR
        return p.x > FX1 + 2 and abs(p.y - CY) < DOOR

    # ------------------------------------------------------------ director
    def tick_director(self):
        if self.state not in ("fight", "vault", "boss"):
            return
        t = self.room_t
        alive = len(self.enemies)
        while self.events and self.events[0][0] <= t:
            if alive > self.max_enemies * 0.8 and self.events[0][1] in ("pack", "rush"):
                self.room_t -= 1             # too crowded: hold the next wave back a moment
                break
            _, act, args = self.events.pop(0)
            self.run_event(act, args)
        for s in SIDES:
            q = self.queues[s]
            if q:
                self.doors[s].mode = "spawn"
                if self.doors[s].open > 0.6:
                    self.qcd[s] -= 1
                    if self.qcd[s] <= 0 and len(self.enemies) + len(self.new) < self.max_enemies:
                        cls = q.pop(0)
                        x, y = door_spawn(s, rng.uniform(-1, 1))
                        self.spawn(cls, x, y, s)
                        self.qcd[s] = 5 if cls is Forkling else 22
            elif self.doors[s].mode == "spawn":
                self.doors[s].mode = "closed"
        if self.kind not in ("BOSS",) and self.prize_every:
            self.prize_cd -= 1
            if self.prize_cd <= 0:
                self.prize_cd = int(self.prize_every * rng.uniform(0.75, 1.25))
                x, y = self.free_spot(24)
                self.drop_pickup("prize", x, y)

    def run_event(self, act, args):
        if act == "pack":
            side, et, n = args
            self.queues[side].extend([TYPES[et]] * n)
        elif act == "rush":
            for s in SIDES:
                self.queues[s].extend([Forkling] * args[0])
            self.say("HERE THEY COME!", 2, 90)
            self.audio.play("horn", gap=1)
        elif act == "pop":
            for _ in range(args[0]):
                x, y = self.free_spot(30)
                self.spawn(Popup, x, y)
                self.audio.play("popup", gap=2)
        elif act == "thief":
            self.queues[args[0]].insert(0, Thief)
            self.say("A KEY THIEF! DON'T LET IT GET AWAY!", 2)
        elif act == "pod":
            x, y = self.free_spot(30)
            self.drop_pickup("weapon", x, y)
        elif act == "power":
            x, y = self.free_spot(30)
            self.drop_pickup("power", x, y)

    # ------------------------------------------------------------ players
    def tick_player(self, p, s):
        if p.out:
            return
        if not p.alive:
            p.respawn -= 1
            if p.respawn <= 0:
                self.respawn(p)
            return
        if p.inv:
            p.inv -= 1
        if p.hurt_flash:
            p.hurt_flash -= 1
        for k in list(p.power):
            p.power[k] -= 1
            if p.power[k] <= 0:
                del p.power[k]
        if p.oc_time:
            p.oc_time -= 1
        if p.combo_t:
            p.combo_t -= 1
            if p.combo_t == 0:
                p.combo = 0
        if p.dash_charges < p.dash_max():
            p.dash_cd += 1
            if p.dash_cd >= p.dash_cooldown():
                p.dash_charges += 1
                p.dash_cd = 0
        if p.chips.get("REGEN") and p.hp < p.hp_max and self.tick_n % 1200 == 0:
            p.hp += 1
        if s is None:
            s = NO_INPUT
        moving = s.mx * s.mx + s.my * s.my > 0.02
        # aim: the right stick (or the mouse) aims and fires; R1 fires the way you're facing
        firing = False
        if s.tx is not None:
            p.aim = math.atan2(s.ty - p.y, s.tx - p.x)
            firing = True
            p.lock = False
        elif s.aiming():
            p.aim = math.atan2(s.ay, s.ax)
            firing = True
            p.lock = False
        elif s.fire:
            p.lock = True
            firing = True
        else:
            p.lock = False
            if moving:
                p.aim = math.atan2(s.my, s.mx)
        p.firing = firing
        # dash
        if s.dash and p.dash_charges > 0 and p.dash_t == 0:
            if moving:
                m = math.hypot(s.mx, s.my)
                p.dash_dx, p.dash_dy = s.mx / m, s.my / m
            else:
                p.dash_dx, p.dash_dy = math.cos(p.aim), math.sin(p.aim)
            p.dash_t = DASH_TICKS
            p.dash_charges -= 1
            p.dash_cd = 0 if p.dash_charges == p.dash_max() - 1 else p.dash_cd
            p.dashed_through.clear()
            self.audio.play("dash", gap=2)
            self.led("dash", p.x)
        if p.dash_t > 0:
            p.dash_t -= 1
            p.vx, p.vy = p.dash_dx * DASH_SPEED, p.dash_dy * DASH_SPEED
            p.trail.append((p.x, p.y, 10))
            if p.chips.get("STRIKE"):
                for e in self.near(p.x, p.y, 1):
                    if not e.dead and id(e) not in p.dashed_through and \
                            (e.x - p.x) ** 2 + (e.y - p.y) ** 2 < (e.r + 7) ** 2:
                        p.dashed_through.add(id(e))
                        self.damage(e, 5 * p.dmg_mult(), p)
        else:
            sp = p.speed()
            p.vx += (s.mx * sp - p.vx) * 0.4
            p.vy += (s.my * sp - p.vy) * 0.4
        p.trail = [(x, y, t - 1) for x, y, t in p.trail if t > 1]
        p.x += p.vx
        p.y += p.vy
        self.keep_player_in(p)
        if p.fire_cd > 0:
            p.fire_cd -= 1
        if firing and p.fire_cd <= 0 and self.state not in ("exit", "bossdead"):
            p.fire_cd = weapons.fire(self, p)
        if s.bomb:
            self.bomb(p)
        if s.cycle:
            own = p.owned()
            if len(own) > 1:
                i = own.index(p.weapon) if p.weapon in own else 0
                p.weapon = own[(i + 1) % len(own)]
                lvl = p.level()
                self.fx.text(p.x, p.y - 14, p.weapon if p.weapon == "BLASTER" else
                             "%s %s" % (p.weapon, "MAX" if lvl >= 3 else "LV%d" % lvl), WEAPON_COL[p.weapon], 40)
                self.audio.play("cycle", gap=2)
        if s.oc and p.oc >= 1.0 and not p.oc_time:
            p.oc = 0.0
            p.oc_time = p.oc_full()
            self.audio.play("oc", gap=1)
            self.led("oc", p.x)
            self.banner_show("OVERCLOCK!", (255, 160, 60), 70, "%dP" % (p.idx + 1))
            self.say("OVERCLOCKED! THE CROWD GOES WILD!", 2)
        # orbit blades
        if p.power.get("ORBIT"):
            p.orbit_a += 0.13
            for i in range(3):
                a = p.orbit_a + i * TAU / 3
                bx, by = p.x + math.cos(a) * 17, p.y + math.sin(a) * 17
                for e in self.near(bx, by, 1):
                    if not e.dead and (e.x - bx) ** 2 + (e.y - by) ** 2 < (e.r + 4) ** 2:
                        last = e.touched.get(p.idx, -99)
                        if self.tick_n - last > 8:
                            e.touched[p.idx] = self.tick_n
                            self.damage(e, 1.5 * p.dmg_mult(), p)
                for b in self.bullets:
                    if (b.x - bx) ** 2 + (b.y - by) ** 2 < 36:
                        b.r = -1
                if self.boss is not None:
                    self.boss.orbit_hit(self, p, bx, by)
        # bodies
        if not p.invulnerable():
            for e in self.near(p.x, p.y, 1):
                if not e.dead and not e.entering and (e.x - p.x) ** 2 + (e.y - p.y) ** 2 < (e.r + 4) ** 2:
                    self.hurt(p)
                    break
            if p.alive and self.boss is not None and self.boss.touches(p.x, p.y, 4):
                self.hurt(p)
        elif p.power.get("SHIELD"):
            for e in self.near(p.x, p.y, 1):
                if not e.dead and (e.x - p.x) ** 2 + (e.y - p.y) ** 2 < (e.r + 9) ** 2:
                    d = math.hypot(e.x - p.x, e.y - p.y) or 1
                    e.vx, e.vy = (e.x - p.x) / d * 2.5, (e.y - p.y) / d * 2.5
                    e.stun = max(e.stun, 12)

    def keep_player_in(self, p):
        r = 5
        lo_x, hi_x, lo_y, hi_y = FX0 + r, FX1 - r, FY0 + r, FY1 - r
        open_ = [s for s, d in self.doors.items() if d.mode == "exit" and d.open > 0.5] if self.state == "clear" else []
        for side in open_:
            if side == "N" and abs(p.x - CX) < DOOR - r:
                lo_y = TOP
            elif side == "S" and abs(p.x - CX) < DOOR - r:
                hi_y = H
            elif side == "W" and abs(p.y - CY) < DOOR - r:
                lo_x = 0
            elif side == "E" and abs(p.y - CY) < DOOR - r:
                hi_x = W
        # inside a doorway, the doorway's sides are walls
        if p.y < FY0 or p.y > FY1:
            lo_x, hi_x = max(lo_x, CX - DOOR + r), min(hi_x, CX + DOOR - r)
        if p.x < FX0 or p.x > FX1:
            lo_y, hi_y = max(lo_y, CY - DOOR + r), min(hi_y, CY + DOOR - r)
        p.x = clamp(p.x, lo_x, hi_x)
        p.y = clamp(p.y, lo_y, hi_y)

    # ------------------------------------------------------------ enemies
    def build_grid(self):
        g = {}
        for e in self.enemies:
            if e.dead:
                continue
            k = (int(e.x) // CELL, int(e.y) // CELL)
            lst = g.get(k)
            if lst is None:
                g[k] = [e]
            else:
                lst.append(e)
        self.grid = g

    def near(self, x, y, reach=1):
        cx, cy = int(x) // CELL, int(y) // CELL
        g = self.grid
        out = []
        for gy in range(cy - reach, cy + reach + 1):
            for gx in range(cx - reach, cx + reach + 1):
                lst = g.get((gx, gy))
                if lst:
                    out.extend(lst)
        return out

    def tick_enemies(self):
        for e in self.enemies:
            if not e.dead:
                e.tick(self)
        if self.new:
            self.enemies.extend(self.new)
            self.new.clear()
        self.enemies = [e for e in self.enemies if not e.dead]
        self.build_grid()
        # keep the horde from piling into one blob
        g = self.grid
        for (gx, gy), lst in g.items():
            cand = lst + (g.get((gx + 1, gy)) or []) + (g.get((gx, gy + 1)) or []) + (g.get((gx + 1, gy + 1)) or []) \
                + (g.get((gx - 1, gy + 1)) or [])
            n = len(lst)
            for i in range(n):
                a = lst[i]
                if not a.SOLID or a.entering:
                    continue
                for j in range(i + 1, len(cand)):
                    b = cand[j]
                    if not b.SOLID or b.entering:
                        continue
                    dx, dy = b.x - a.x, b.y - a.y
                    rr = a.r + b.r
                    d2 = dx * dx + dy * dy
                    if d2 < rr * rr:
                        d = math.sqrt(d2) or 0.01
                        push = (rr - d) * 0.3 / d
                        ka = b.r / rr
                        a.x -= dx * push * ka
                        a.y -= dy * push * ka
                        b.x += dx * push * (1 - ka)
                        b.y += dy * push * (1 - ka)

    # ------------------------------------------------------------ shots
    def tick_shots(self):
        keep = []
        boss = self.boss
        for s in self.shots:
            if not s.move():
                if s.kind == "rocket":
                    weapons.rocket_blast(self, s)
                elif s.kind in ("blaster", "laser", "spread"):
                    self.fx.sparks_at(clamp(s.x, FX0, FX1), clamp(s.y, FY0, FY1), 2, 1.2, "white", life=(4, 8))
                continue
            alive = True
            for e in self.near(s.x, s.y, 1):
                if e.dead or e.entering:
                    continue
                if s.hit is not None and id(e) in s.hit:
                    continue
                rr = s.r + e.r
                if (e.x - s.x) ** 2 + (e.y - s.y) ** 2 < rr * rr:
                    if s.kind == "rocket":
                        self.damage(e, s.dmg, s.owner)
                        weapons.rocket_blast(self, s)
                        alive = False
                        break
                    self.damage(e, s.dmg, s.owner)
                    self.audio.play("hit", gap=2)
                    if s.hit is not None:
                        s.hit.add(id(e))
                        s.pierce -= 1
                        if s.pierce < 0:
                            alive = False
                            break
                    else:
                        alive = False
                        self.fx.sparks_at(s.x, s.y, 2, 1.0, "white", life=(4, 8))
                        break
            if alive and boss is not None and not boss.dead and not (s.hit is not None and id(boss) in s.hit):
                if boss.shot_hit(self, s):
                    if s.kind == "rocket":
                        weapons.rocket_blast(self, s)
                        alive = False
                    elif s.kind == "plasma":
                        s.hit.add(id(boss))       # plasma washes on through, but only scalds once
                    else:
                        alive = False
            if alive:
                keep.append(s)
        self.shots = keep

    # ------------------------------------------------------------ enemy bullets
    def tick_bullets(self):
        keep = []
        live = [p for p in self.players if p.joined and p.alive]
        for b in self.bullets:
            if b.r < 0:
                self.fx.sparks_at(b.x, b.y, 2, 1.0, "yellow", life=(4, 8))
                continue
            b.x += b.vx
            b.y += b.vy
            if b.x < FX0 - 4 or b.x > FX1 + 4 or b.y < FY0 - 4 or b.y > FY1 + 4:
                continue
            hit = False
            for p in live:
                dx, dy = b.x - p.x, b.y - p.y
                d2 = dx * dx + dy * dy
                if d2 < (b.r + 2.5) ** 2:
                    if p.dash_t > 0:
                        if not b.grazed:
                            b.grazed = True
                            self.close_call(p, b)
                        continue
                    if not p.invulnerable():
                        self.hurt(p)
                        hit = True
                        break
            if not hit:
                keep.append(b)
        self.bullets = keep

    def close_call(self, p, b):
        p.oc = min(1.0, p.oc + 0.05 * (2 if p.chips.get("GRAZE") else 1))
        self.add_score(p, 300)
        self.fx.text(p.x, p.y - 14, "CLOSE CALL!", (120, 240, 255), 40)
        self.audio.play("dodge", gap=6)

    # ------------------------------------------------------------ pickups
    def tick_pickups(self):
        keep = []
        live = [p for p in self.players if p.joined and p.alive]
        for pk in self.pickups:
            pk.t += 1
            pk.life -= 1
            if pk.life <= 0:
                continue
            if pk.z > 0 or pk.vz:
                pk.vz -= 0.5
                pk.z += pk.vz
                if pk.z <= 0:
                    pk.z = 0
                    pk.vz = -pk.vz * 0.4 if abs(pk.vz) > 1.2 else 0.0
            if pk.vx or pk.vy:
                pk.x = clamp(pk.x + pk.vx, FX0 + 5, FX1 - 5)
                pk.y = clamp(pk.y + pk.vy, FY0 + 5, FY1 - 5)
                pk.vx *= 0.9
                pk.vy *= 0.9
                if abs(pk.vx) + abs(pk.vy) < 0.05:
                    pk.vx = pk.vy = 0.0
            took = False
            for p in live:
                dx, dy = p.x - pk.x, p.y - pk.y
                d2 = dx * dx + dy * dy
                if d2 < 10 * 10:
                    self.collect(p, pk)
                    took = True
                    break
                m = p.magnet() if pk.kind in ("coin", "prize") else 22
                if d2 < m * m:
                    d = math.sqrt(d2) or 1
                    pull = 2.2 if pk.kind == "coin" else 1.4
                    pk.x += dx / d * pull
                    pk.y += dy / d * pull
            if not took:
                keep.append(pk)
        self.pickups = keep

    # ================================================================ drawing
    def draw(self, surf):
        L = self.layer
        if self.state == "exit" and self.pan is not None:
            self.draw_pan(L)
        else:
            L.blit(self.bg, (0, 0))
            self.studio.draw(L, self)
            self.draw_exits(L)
            self.draw_pickups(L)
            ground = [e for e in self.enemies if not e.SOLID or e.R >= 10]
            if self.boss is not None:
                self.boss.draw_under(L, self)
            for e in ground:
                e.draw(L, self)
            for e in self.enemies:
                if e.SOLID and e.R < 10:
                    e.draw(L, self)
            if self.boss is not None:
                self.boss.draw(L, self)
            self.draw_players(L)
            for s in self.shots:
                weapons.draw_shot(L, self.art, s)
            for b in self.bullets:
                img = b.img
                L.blit(img, (int(b.x) - img.get_width() // 2, int(b.y) - img.get_height() // 2))
            self.fx.draw(L)
            self.fx.draw_texts(L)
            if self.boss is not None:
                self.boss.draw_over(L, self)
        if self.bomb_t:
            self.draw_bomb(L)
        ox, oy = self.fx.offset(self.game.settings.get("shake", True))
        surf.fill((0, 0, 0))
        surf.blit(L, (ox, oy))
        self.draw_banner(surf)
        self.draw_host(surf)

    def draw_pan(self, L):
        old, side, kind = self.pan
        k = min(1.0, self.st / 36)
        k = k * k * (3 - 2 * k)
        dx, dy = DIRV[side]
        fw, fh = W, H - TOP
        L.fill((0, 0, 0))
        clip = L.get_clip()
        L.set_clip(pygame.Rect(0, TOP, W, H - TOP))
        ox, oy = int(-dx * fw * k), int(-dy * fh * k)
        L.blit(old, (ox, oy))
        L.blit(self.bg_next, (ox + dx * fw, oy + dy * fh))
        L.set_clip(clip)
        for p in self.players:
            if p.joined and not p.out:
                img = self.art.players[p.idx]
                L.blit(img, (int(CX + ox * 0) - 7, int(CY) - 7))

    def draw_exits(self, L):
        if self.state != "clear" or not self.exits:
            return
        t = self.tick_n
        for side, kind in self.exits.items():
            spec = rooms.KINDS[kind]
            col = spec["col"]
            label = spec["label"]
            x, y = DOOR_AT[side]
            bob = int(2 * math.sin(t * 0.15))
            if side == "N":
                lx, ly, al = CX, FY0 + 14, "center"
                ax, ay, ang = CX, FY0 + 6 - bob, -math.pi / 2
            elif side == "S":
                lx, ly, al = CX, FY1 - 22, "center"
                ax, ay, ang = CX, FY1 - 6 + bob, math.pi / 2
            elif side == "W":
                lx, ly, al = FX0 + 6, CY - 22, "left"
                ax, ay, ang = FX0 + 6 - bob, CY, math.pi
            else:
                lx, ly, al = FX1 - 6, CY - 22, "right"
                ax, ay, ang = FX1 - 6 + bob, CY, 0.0
            font.draw(L, label, lx, ly, col, align=al)
            if kind == "VAULT":
                L.blit(self.art.icons["KEY"], (lx - 6 if al == "center" else lx if al == "left" else lx - 12, ly - 13))
            ca, sa = math.cos(ang), math.sin(ang)
            pts = [(ax + ca * 4, ay + sa * 4), (ax - sa * 4 - ca * 2, ay + ca * 4 - sa * 2),
                   (ax + sa * 4 - ca * 2, ay - ca * 4 - sa * 2)]
            pygame.draw.polygon(L, col if (t // 8) % 2 else (90, 255, 140), pts)

    def draw_pickups(self, L):
        art = self.art
        for pk in self.pickups:
            if pk.life < 90 and (pk.life // 4) % 2:
                continue
            x, y = int(pk.x), int(pk.y - pk.z)
            k = pk.kind
            if k == "coin":
                img = art.coin[(pk.t // 6) % 4]
            elif k == "prize":
                L.blit(art.spot, (int(pk.x) - 11, int(pk.y) - 2), special_flags=ADD)
                img = art.prizes[pk.data]
                y += int(2 * math.sin(pk.t * 0.12)) - 3
            elif k == "weapon":
                img = art.pods[pk.data]
                g = art.glow_for("white", 8)
                L.blit(g, (x - 8, y - 8), special_flags=ADD)
            elif k == "power":
                img = art.icons[pk.data]
                g = art.glow_for("gold", 8)
                L.blit(g, (x - 8, y - 8), special_flags=ADD)
            elif k == "key":
                img = art.icons["KEY"]
                y += int(2 * math.sin(pk.t * 0.15))
            elif k == "life":
                img = art.icons["LIFE"]
            else:
                continue
            L.blit(img, (x - img.get_width() // 2, y - img.get_height() // 2))

    def draw_players(self, L):
        art = self.art
        for p in self.players:
            if not p.joined or p.out or not p.alive:
                continue
            for i, (x, y, t) in enumerate(p.trail):
                g = art.glow_for("cyan" if p.idx == 0 else "pink", 3 + t // 3)
                L.blit(g, (int(x) - g.get_width() // 2, int(y) - g.get_height() // 2), special_flags=ADD)
            if p.inv and not p.dash_t and (p.inv // 3) % 2 and not p.power.get("SHIELD"):
                continue
            ca, sa = math.cos(p.aim), math.sin(p.aim)
            # gun barrel under the body
            gx, gy = p.x + ca * 9, p.y + sa * 9
            pygame.draw.line(L, (40, 44, 60), (p.x, p.y), (gx, gy), 4)
            pygame.draw.line(L, (200, 205, 225), (p.x + ca * 3, p.y + sa * 3), (gx, gy), 2)
            if p.firing and (self.tick_n // 2) % 2:
                L.blit(art.glow_for("white", 3), (int(gx) - 3, int(gy) - 3), special_flags=ADD)
            img = art.players[p.idx]
            if p.hurt_flash and p.hurt_flash % 2:
                img = art.player_white
            L.blit(img, (int(p.x) - 7, int(p.y) - 7))
            # the eye looks where you aim
            ex, ey = int(p.x + ca * 1.6), int(p.y + sa * 1.6)
            L.fill((14, 14, 26), (ex - 2, ey - 2, 4, 4))
            L.fill((255, 255, 255), (int(p.x + ca * 2.4) - 1, int(p.y + sa * 2.4) - 1, 2, 2))
            if p.oc_time and (self.tick_n // 3) % 2:
                L.blit(art.glow_for("orange", 8), (int(p.x) - 8, int(p.y) - 8), special_flags=ADD)
            if p.power.get("SHIELD"):
                left = p.power["SHIELD"]
                if left > 90 or (left // 4) % 2:
                    pygame.draw.circle(L, (120, 200, 255), (int(p.x), int(p.y)), 10, 1)
                    L.blit(art.glow_for("blue", 12), (int(p.x) - 12, int(p.y) - 12), special_flags=ADD)
            if p.power.get("ORBIT"):
                for i in range(3):
                    a = p.orbit_a + i * TAU / 3
                    bx, by = p.x + math.cos(a) * 17, p.y + math.sin(a) * 17
                    L.blit(art.glow_for("gold", 4), (int(bx) - 4, int(by) - 4), special_flags=ADD)
                    pygame.draw.circle(L, (255, 240, 200), (int(bx), int(by)), 2)
            # under the contestant: ammo left and dash charges
            y0 = int(p.y) + 9
            slot = p.weapons.get(p.weapon)
            if slot:
                k = slot[1] / p.capacity(p.weapon)
                L.fill((30, 30, 40), (int(p.x) - 7, y0, 14, 2))
                L.fill(WEAPON_COL[p.weapon], (int(p.x) - 7, y0, max(1, int(14 * k)), 2))
                y0 += 3
            n = p.dash_max()
            for i in range(n):
                x = int(p.x) - (n * 4 - 1) // 2 + i * 4
                c = (120, 240, 255) if i < p.dash_charges else (50, 60, 80)
                L.fill(c, (x, y0, 3, 2))
            if sum(1 for q in self.players if q.joined) > 1:
                font.draw(L, "%dP" % (p.idx + 1), int(p.x), int(p.y) - 18, p.col, align="center")

    def draw_bomb(self, L):
        k = self.bomb_t / 40
        if self.bomb_t > 28:
            bars = pygame.Surface((FX1 - FX0, FY1 - FY0))
            bw = (FX1 - FX0) / 7
            for i, c in enumerate(BARS):
                bars.fill(c, (int(i * bw), 0, int(bw) + 1, int((FY1 - FY0) * 0.7)))
            for i, c in enumerate(BARS[::-1]):
                bars.fill(c, (int(i * bw), int((FY1 - FY0) * 0.7), int(bw) + 1, 30))
            L.blit(bars, (FX0, FY0))
            font.draw(L, BARS_TEXT, CX, CY - 4, (255, 255, 255), align="center")
        else:
            fade = pygame.Surface((W, H - TOP))
            v = int(120 * k)
            fade.fill((v, v, v))
            L.blit(fade, (0, TOP), special_flags=ADD)

    def draw_banner(self, surf):
        b = self.banner
        if not b:
            return
        text, col, t, dur, small = b
        if t < 8:
            dx = int((8 - t) * 30)
        elif t > dur - 8:
            dx = -int((t - (dur - 8)) * 30)
        else:
            dx = 0
        y = CY - 30
        pygame.draw.rect(surf, (0, 0, 0), (0, y - 4, W, 26 if small else 18))
        pygame.draw.line(surf, col, (0, y - 4), (W, y - 4))
        pygame.draw.line(surf, col, (0, y + (21 if small else 13)), (W, y + (21 if small else 13)))
        if small:
            font.draw(surf, small, CX + dx, y, (200, 200, 210), align="center")
            y += 9
        font.draw(surf, text, CX + dx, y + 1, col, align="center")

    def draw_host(self, surf):
        h = self.host
        if not h:
            return
        text, t, dur = h[0], h[1], h[2]
        shown = text[:max(0, t // 2)]
        y = H - 30
        if t < 6:
            y += (6 - t) * 5
        elif t > dur - 6:
            y += (t - (dur - 6)) * 5
        pygame.draw.rect(surf, (10, 8, 24), (2, y, W - 4, 28), border_radius=4)
        pygame.draw.rect(surf, (255, 200, 70), (2, y, W - 4, 28), 1, border_radius=4)
        talking = len(shown) < len(text) and (t // 4) % 2
        surf.blit(self.art.host[1 if talking else 0], (5, y + 2))
        lines = wrap(shown, 32)
        for i, ln in enumerate(lines[:2]):
            font.draw(surf, ln, 31, y + 5 + i * 10, (255, 255, 255))


def wrap(text, n):
    words = text.split(" ")
    out, cur = [], ""
    for w in words:
        if len(cur) + len(w) + (1 if cur else 0) > n:
            out.append(cur)
            cur = w
        else:
            cur = cur + " " + w if cur else w
    if cur:
        out.append(cur)
    return out
