"""One stage in play: the player and their weapons, enemies, bullets, pickups, scoring, bombs and overclock."""
import math

import pygame

from . import bg, font
from .art import WEAPON_COL
from .const import H, TAU, W, angle_to, clamp, rng
from .fx import FX

ADD = pygame.BLEND_ADD
WEAPONS = ("PULSE", "SCATTER", "RAIL", "SWARM")
# enemy bullet colours per stage, picked to stand out from each background
STAGE_COLOURS = [("pink", "orange"), ("orange", "yellow"), ("pink", "yellow"), ("pink", "violet"), ("lime", "pink")]
HIT_R = 1.6          # the player's hitbox: just the cockpit
GRAZE_R = 13.0


class Bullet:
    __slots__ = ("x", "y", "vx", "vy", "r", "spr", "grazed", "ax", "ay", "turn", "life", "t", "kind", "spd")

    def __init__(self, x, y, vx, vy, r, spr, kind="s"):
        self.x, self.y, self.vx, self.vy, self.r, self.spr = x, y, vx, vy, r, spr
        self.grazed = False
        self.ax = self.ay = self.turn = 0.0
        self.life = 900
        self.t = 0
        self.kind = kind
        self.spd = 0.0


class Shot:
    __slots__ = ("x", "y", "vx", "vy", "dmg", "spr", "life", "pierce", "hits", "add")

    def __init__(self, x, y, vx, vy, dmg, spr, life=60, pierce=0, add=True):
        self.x, self.y, self.vx, self.vy, self.dmg, self.spr = x, y, vx, vy, dmg, spr
        self.life, self.pierce, self.hits, self.add = life, pierce, None, add


class Missile:
    __slots__ = ("x", "y", "a", "v", "target", "dmg", "life", "t")

    def __init__(self, x, y, a, v, dmg, target=None):
        self.x, self.y, self.a, self.v, self.dmg, self.target = x, y, a, v, dmg, target
        self.life, self.t = 150, 0


class Pickup:
    """kind: 'bit' (score), 'bit2' (big score), 'pod' (weapon, cycles), 'bomb', 'life'."""
    __slots__ = ("x", "y", "vx", "vy", "kind", "t", "value", "magnet")

    def __init__(self, x, y, vx, vy, kind, value=0):
        self.x, self.y, self.vx, self.vy, self.kind, self.value = x, y, vx, vy, kind, value
        self.t = 0
        self.magnet = False


class Player:
    def __init__(self):
        self.x, self.y = W / 2, H - 40
        self.alive = True
        self.invuln = 120
        self.respawn = 0
        self.entering = 40
        self.fire_cd = 0.0
        self.missile_cd = 0.0
        self.load = 0
        self.load_t = 0
        self.was_focus = False
        self.focus = False
        self.drones = []
        self.tilt = 0
        self.t = 0


class World:
    def __init__(self, game, run, stage):
        self.g, self.run = game, run
        self.art, self.audio = game.art, game.audio
        self.stage = stage
        self.fx = FX(self.art, max_sparks=game.max_sparks)
        self.bg = bg.make(stage)
        self.enemies, self.bullets, self.shots, self.missiles, self.pickups = [], [], [], [], []
        self.player = Player()
        self.t = 0
        self.boss = None
        self.boss_dead_t = 0
        self.state = "play"          # play, warning, boss, clear, over
        self.state_t = 0
        self.bsod = 0
        self.bomb_t = 0
        self.dead_t = 0
        self.no_miss = True
        self.bombs_used = 0
        self.kills = 0
        self.boss_time = 0
        d = run.diff
        loop = run.loop
        self.bspeed = d["bspeed"] * (1 + 0.04 * stage) * (1 + 0.15 * loop)
        self.rate = d["rate"] * (1 + 0.05 * stage) * (1 + 0.3 * loop)
        self.density = d["density"] * (1 + 0.25 * loop)
        self.hp_mult = (1 + 0.12 * stage) * (1 + 0.4 * loop)
        self.revenge = loop > 0 or run.difficulty == "HARD"   # enemies spit a bullet when they die
        self.c1, self.c2 = STAGE_COLOURS[stage % len(STAGE_COLOURS)]
        self.boss_fled = False
        self.boss_bonus = 0
        self.subs = []
        from . import stages
        self.script = stages.script(stage, self)
        self.wait = 60
        self.led_events = self.fx.events
        self._update_drones()

    def go(self, gen):
        """Run a wave alongside the stage timeline."""
        self.subs.append([gen, 1])

    def _subs_tick(self):
        for s in list(self.subs):
            if s[1] > 1:
                s[1] -= 1
                continue
            try:
                s[1] = next(s[0]) or 1
            except StopIteration:
                self.subs.remove(s)

    def on_boss_kill(self, boss):
        run = self.run
        self.boss_bonus = int((30000 + 20000 * self.stage) * (1 + run.loop) * run.diff["score"])
        run.add_score(self.boss_bonus, self)
        self.fx.text(W / 2, boss.y + 40, "%s DELETED" % boss.title, (255, 230, 140), 150)
        self.fx.text(W / 2, boss.y + 54, "+%d" % self.boss_bonus, (255, 230, 140), 150)
        self.audio.song(None)
        self.fx.events.append(("bossdown", boss.x, 1.0))
        nb = 70
        for i in range(nb):
            a = rng.uniform(0, TAU)
            v = rng.uniform(1, 4)
            pk = Pickup(boss.x, boss.y, math.cos(a) * v, math.sin(a) * v, "bit2" if i % 5 == 0 else "bit")
            self.pickups.append(pk)

    # ================================================================ helpers for enemies and bosses
    @property
    def px(self):
        return self.player.x

    @property
    def py(self):
        return self.player.y

    def aim(self, x, y):
        return angle_to(x, y, self.player.x, self.player.y)

    def n(self, k):
        """Scale a bullet count by difficulty."""
        return max(1, int(round(k * self.density)))

    def shoot(self, x, y, a, speed, size="s", color="pink", needle=False, ax=0.0, ay=0.0, turn=0.0, life=900):
        if self.state == "clear" or self.bomb_t > 0:
            return None
        sp = speed * self.bspeed
        if needle:
            spr = self.art.needles[color if color in self.art.needles else "pink"][int(round(a / TAU * 32)) % 32]
            r = 2.0
        else:
            spr = self.art.bullets[(size, color)]
            r = {"s": 2.2, "m": 3.0, "l": 4.8}[size]
        b = Bullet(x, y, math.cos(a) * sp, math.sin(a) * sp, r, spr, "n" if needle else size)
        b.ax, b.ay, b.turn, b.life = ax, ay, turn, life
        b.spd = sp
        self.bullets.append(b)
        return b

    def fan(self, x, y, a, count, spread, speed, **kw):
        count = self.n(count)
        if count == 1:
            return [self.shoot(x, y, a, speed, **kw)]
        return [self.shoot(x, y, a - spread / 2 + spread * i / (count - 1), speed, **kw) for i in range(count)]

    def ring(self, x, y, count, speed, offset=0.0, **kw):
        count = self.n(count)
        return [self.shoot(x, y, offset + TAU * i / count, speed, **kw) for i in range(count)]

    def add(self, e):
        self.enemies.append(e)
        return e

    def alive_enemies(self):
        return [e for e in self.enemies if not e.dead]

    # ================================================================ tick
    def tick(self, inp):
        self.t += 1
        self.state_t += 1
        run, p = self.run, self.player
        self.bg.update()
        self.audio.tick()

        if self.state == "play":
            if self.wait > 0:
                self.wait -= 1
            else:
                try:
                    w = next(self.script)
                    self.wait = w if isinstance(w, int) else 1
                except StopIteration:
                    self.state, self.state_t = "warning", 0
                    self.audio.song(None)
                    self.audio.play("warn", gap=1)
                    self.fx.events.append(("warning", W / 2, 1.0))
        elif self.state == "warning":
            if self.state_t in (60, 120):
                self.audio.play("warn", gap=1)
            if self.state_t >= 170:
                from . import bosses
                self.boss = self.add(bosses.make(self.stage, self))
                self.state, self.state_t = "boss", 0
                self.audio.song("final" if self.stage == 4 else "boss")
        elif self.state == "boss":
            self.boss_time += 1
            b = self.boss
            if b.dead and not self.boss_dead_t:
                self.boss_dead_t = 1
                self.cancel_bullets(bits=True)
                for e in self.enemies:
                    if not e.dead and not e.is_boss:
                        e.die(self)
            if self.boss_dead_t:
                self.boss_dead_t += 1
                k = self.boss_dead_t
                if not self.boss_fled:
                    if k < 110 and k % 7 == 0:
                        self.fx.explode(b.x + rng.uniform(-30, 30), b.y + rng.uniform(-24, 24), 3,
                                        rng.choice(("orange", "white", "yellow")), led=k % 14 == 0)
                        self.audio.play("boom_m", gap=6)
                    if k == 110:
                        self.fx.explode(b.x, b.y, 8, "white")
                        self.fx.explode(b.x, b.y, 6, "orange", led=False)
                        self.fx.ring(b.x, b.y, 10, 6, 40, (255, 255, 255))
                        self.fx.shake = 12
                        self.audio.play("boom_l", gap=1)
                        for pk in self.pickups:
                            pk.magnet = True
                if k > 230 and p.alive:
                    self.state, self.state_t = "clear", 0
        self._subs_tick()
        self._player_tick(inp)
        self._shots_tick()
        self._enemies_tick()
        self._bullets_tick()
        self._pickups_tick()
        self.fx.update()
        self._score_tick()
        if self.bsod > 0:
            self.bsod -= 1
        if self.bomb_t > 0:
            self.bomb_t -= 1
            for b in self.bullets:
                self._bit_from_bullet(b)
            self.bullets.clear()
            if self.bomb_t % 6 == 0:
                for e in self.enemies:
                    if not e.dead and e.onscreen():
                        e.hit(self, 6 * (0.4 if e.is_boss else 1.0), e.x, e.y)

    # ---------------------------------------------------------------- player
    def _update_drones(self):
        n = min(2, self.run.chips.get("DRONE", 0))
        p = self.player
        while len(p.drones) < n:
            p.drones.append([p.x, p.y + 10, 0.0])
        del p.drones[n:]

    def _player_tick(self, inp):
        p, run = self.player, self.run
        p.t += 1
        if not p.alive:
            p.respawn -= 1
            if p.respawn == 0:
                if run.lives < 0:
                    self.state, self.state_t = "over", 0
                    return
                p.alive, p.x, p.y, p.invuln, p.entering = True, W / 2, H + 20, 150, 40
                run.bombs = max(run.bombs, run.start_bombs)
            return
        if p.invuln > 0:
            p.invuln -= 1
        if p.entering > 0:
            p.entering -= 1
            p.y += (H - 46 - p.y) * 0.12
            return
        p.focus = inp.focus
        speed = (1.05 if p.focus else 2.25) * (1 + 0.12 * run.chips.get("SERVO", 0))
        p.x = clamp(p.x + inp.mx * speed, 6, W - 6)
        p.y = clamp(p.y + inp.my * speed, 10, H - 10)
        p.tilt = int(inp.mx * 2)
        # drones trail the ship
        for i, d in enumerate(p.drones):
            side = -1 if i == 0 else 1
            tx = p.x + side * (11 if p.focus else 19)
            ty = p.y + (5 if p.focus else 9)
            d[0] += (tx - d[0]) * 0.25
            d[1] += (ty - d[1]) * 0.25
        # overclock
        if inp.oc and run.oc >= 1.0 and run.oc_time <= 0:
            run.oc_time = int((7 + 3 * run.chips.get("HEATSINK", 0)) * 60)
            run.oc = 0.0
            self.audio.play("oc", gap=1)
            self.fx.events.append(("oc", p.x, 1.0))
            self.fx.ring(p.x, p.y, 6, 4, 22, (255, 140, 40))
            self.fx.text(p.x, p.y - 20, "OVERCLOCK!", (255, 170, 60), 60)
        # bomb
        if inp.bomb:
            self.bomb()
        firing = inp.fire or self.g.settings.get("autofire")
        self._fire(firing, p.focus)
        p.was_focus = p.focus

    def bomb(self, auto=False):
        run, p = self.run, self.player
        if run.bombs <= 0 or self.bomb_t > 0 or not p.alive:
            return False
        run.bombs -= 1
        self.bombs_used += 1
        self.bomb_t = 70
        self.bsod = 48
        p.invuln = max(p.invuln, 160)
        self.fx.shake = 6
        self.audio.play("bomb", gap=1)
        self.fx.events.append(("bomb", p.x, 1.0))
        for e in self.enemies:
            if not e.dead and e.onscreen():
                e.hit(self, 60 * (0.35 if e.is_boss else 1.0), e.x, e.y)
        if auto:
            self.fx.text(p.x, p.y - 24, "WATCHDOG!", (120, 160, 255), 60)
        return True

    def damage_mult(self):
        run = self.run
        return (1 + 0.2 * run.chips.get("DMG", 0)) * (1.25 if run.oc_time > 0 else 1.0)

    def _fire(self, firing, focus):
        p, run, art = self.player, self.run, self.art
        rate = (1 + 0.15 * run.chips.get("CLK", 0)) * (1.6 if run.oc_time > 0 else 1.0)
        dm = self.damage_mult()
        pierce = run.chips.get("PIERCE", 0)
        wpn, lv = run.weapon, run.level
        p.fire_cd -= rate
        p.missile_cd -= rate
        if p.fire_cd < -1:
            p.fire_cd = -1
        # swarm: hold focus to load a volley, let go to launch it
        if wpn == "SWARM":
            cap = 6 + 2 * lv
            if focus:
                p.load_t += 1
                if p.load < cap and p.load_t % 7 == 0:
                    p.load += 1
                    self.audio.play("lock", gap=1)
            elif p.was_focus and p.load > 0:
                self._volley(p.load, dm * 1.15)
                p.load = p.load_t = 0
            elif p.missile_cd <= 0 and firing:
                self._volley((2, 2, 3, 4)[lv - 1], dm, spread=False)
                p.missile_cd = (34, 30, 26, 22)[lv - 1]
        if not firing or p.fire_cd > 0:
            return
        x, y = p.x, p.y - 8
        if wpn == "PULSE":
            p.fire_cd += 6 if lv < 3 else 5
            k = 0.25 if focus else 1.0
            spec = [(-4, 0, 5 if lv == 4 else 4, art.shot_pulse), (4, 0, 5 if lv == 4 else 4, art.shot_pulse)]
            if lv >= 2:
                spec += [(-6, -8, 3, art.shot_pulse_small), (6, 8, 3, art.shot_pulse_small)]
            if lv >= 3:
                spec += [(-8, -16, 2, art.shot_pulse_small), (8, 16, 2, art.shot_pulse_small)]
            for dx, ang, dmg, spr in spec:
                a = math.radians(-90 + ang * k)
                self.shots.append(Shot(x + dx, y, math.cos(a) * 9, math.sin(a) * 9, dmg * dm, spr, 40, pierce))
            self.audio.play("pulse", 0.7, gap=3)
        elif wpn == "SCATTER":
            p.fire_cd += (9, 9, 8, 7)[lv - 1]
            n = (5, 7, 9, 11)[lv - 1]
            spread = math.radians(10 if focus else 20)
            life = 40 if focus else 28     # focused: a tight choke that reaches the top of the screen
            for i in range(n):
                a = -math.pi / 2 + (-spread + 2 * spread * i / (n - 1)) + rng.uniform(-0.04, 0.04)
                v = rng.uniform(6.2, 7.8)
                self.shots.append(Shot(x + rng.uniform(-2, 2), y, math.cos(a) * v, math.sin(a) * v,
                                       (4 if lv == 4 else 3.5) * dm, art.shot_scatter, life, pierce))
            self.audio.play("scatter", 0.6, gap=4)
        elif wpn == "RAIL":
            p.fire_cd += (15, 13, 12, 10)[lv - 1]
            self._rail(x, y, -math.pi / 2, (22, 24, 26, 30)[lv - 1] * dm, 3 if lv < 3 else 4, main=True)
            if lv >= 3:
                side = math.radians(4 if focus else 12)
                for s in (-1, 1):
                    self._rail(x + s * 5, y + 2, -math.pi / 2 + s * side, (10, 13)[lv - 3] * dm, 2)
            self.audio.play("rail", 0.55, gap=6)
        elif wpn == "SWARM":
            p.fire_cd += 7
            for dx in (-3, 3):
                self.shots.append(Shot(x + dx, y, 0, -8.5, 3 * dm, art.shot_pulse_small, 45, pierce))
            self.audio.play("pulse", 0.45, gap=4)
        for d in p.drones:
            if self.t % 2 == 0:
                self.shots.append(Shot(d[0], d[1] - 4, 0, -8, 2.5 * dm, art.shot_pulse_small, 45, pierce))

    def _rail(self, x, y, a, dmg, width, main=False):
        """An instant bolt of light: hits everything along its line, all at once."""
        dx, dy = math.cos(a), math.sin(a)
        length = (y + 20) / max(0.2, -dy)
        x1, y1 = x + dx * length, y + dy * length
        for e in self.enemies:
            if e.dead or not e.onscreen():
                continue
            ex, ey = e.x - x, e.y - y
            t = ex * dx + ey * dy
            if t < 0:
                continue
            d = abs(ex * dy - ey * dx)
            if d <= e.r + width:
                e.hit(self, dmg, x + dx * t, y + dy * t)
        col = WEAPON_COL["RAIL"] if main else (170, 130, 255)
        self.fx.beam(x, y, x1, y1, width + (1 if main else 0), col, 10 if main else 8)
        self.fx.flash(x, y - 2, 8 if main else 5, "violet", 6)

    def _volley(self, count, dm, spread=True):
        p = self.player
        targets = sorted((e for e in self.enemies if not e.dead and e.onscreen() and not e.untargetable),
                         key=lambda e: (e.x - p.x) ** 2 + (e.y - p.y) ** 2)
        for i in range(count):
            if spread:
                a = -math.pi / 2 + (i - (count - 1) / 2) * (1.6 / max(1, count))
            else:
                a = -math.pi / 2 + (-0.5 if i % 2 == 0 else 0.5) + rng.uniform(-0.15, 0.15)
            tgt = targets[i % len(targets)] if targets else None
            self.missiles.append(Missile(p.x + rng.uniform(-4, 4), p.y - 4, a, 2.2, 9 * dm, tgt))
        if count >= 6:
            self.fx.text(p.x, p.y - 22, "VOLLEY x%d" % count, (255, 160, 80), 40)
        self.audio.play("missile", 1.0, gap=3)

    def kill_player(self):
        p, run = self.player, self.run
        if not p.alive or p.invuln > 0 or self.state == "clear":
            return
        if run.shield > 0:
            run.shield -= 1
            p.invuln = 100
            self.audio.play("shield", gap=1)
            self.fx.ring(p.x, p.y, 4, 3, 20, (120, 200, 255))
            self.fx.text(p.x, p.y - 20, "SHIELD", (120, 200, 255), 40)
            self.cancel_bullets(radius=60)
            self.fx.events.append(("shield", p.x, 1.0))
            return
        if run.chips.get("WATCHDOG") and run.bombs > 0:
            self.bomb(auto=True)
            return
        p.alive = False
        p.respawn = 80
        run.lives -= 1
        run.level = max(1, run.level - 1)
        run.chain, run.chain_t = 0, 0
        run.oc_time = 0
        p.load = 0
        self.no_miss = False
        self.fx.explode(p.x, p.y, 4, "cyan")
        self.fx.sparks_at(p.x, p.y, 40, 4, "white", (20, 40))
        self.fx.shake = 8
        self.audio.play("death", gap=1)
        self.fx.events.append(("death", p.x, 1.0))
        self.cancel_bullets(bits=False)
        # drop a weapon pod so a death isn't the end of a good weapon
        self.pickups.append(Pickup(p.x, p.y - 30, 0, -0.6, "pod", WEAPONS.index(run.weapon)))

    # ---------------------------------------------------------------- shots
    def _shots_tick(self):
        enemies = [e for e in self.enemies if not e.dead and e.onscreen()]
        keep = []
        for s in self.shots:
            s.x += s.vx
            s.y += s.vy
            s.life -= 1
            if s.life <= 0 or s.y < -10 or s.x < -10 or s.x > W + 10:
                continue
            alive = True
            for e in enemies:
                if e.dead:
                    continue
                dx, dy = s.x - e.x, s.y - e.y
                if dx * dx + dy * dy < (e.r + 3) ** 2:
                    if s.hits is not None and id(e) in s.hits:
                        continue
                    e.hit(self, s.dmg, s.x, s.y)
                    if s.pierce > 0:
                        s.pierce -= 1
                        if s.hits is None:
                            s.hits = set()
                        s.hits.add(id(e))
                    else:
                        alive = False
                        break
            if alive:
                keep.append(s)
        self.shots = keep
        keep = []
        for m in self.missiles:
            m.t += 1
            m.life -= 1
            tgt = m.target
            if tgt is None or tgt.dead or not tgt.onscreen():
                best, bd = None, 1e9
                for e in enemies:
                    if e.dead or e.untargetable:
                        continue
                    d = (e.x - m.x) ** 2 + (e.y - m.y) ** 2
                    if d < bd:
                        best, bd = e, d
                m.target = tgt = best
            if tgt is not None and m.t > 6:
                want = math.atan2(tgt.y - m.y, tgt.x - m.x)
                diff = (want - m.a + math.pi) % TAU - math.pi
                m.a += clamp(diff, -0.13, 0.13)
            m.v = min(6.5, m.v + 0.25)
            m.x += math.cos(m.a) * m.v
            m.y += math.sin(m.a) * m.v
            if m.t % 2 == 0:
                self.fx.sparks_at(m.x, m.y, 1, 0.4, "orange", (6, 10))
            hit = None
            for e in enemies:
                if not e.dead and (e.x - m.x) ** 2 + (e.y - m.y) ** 2 < (e.r + 3) ** 2:
                    hit = e
                    break
            if hit:
                hit.hit(self, m.dmg, m.x, m.y)
                for e in enemies:
                    if e is not hit and not e.dead and (e.x - m.x) ** 2 + (e.y - m.y) ** 2 < (e.r + 14) ** 2:
                        e.hit(self, m.dmg * 0.4, m.x, m.y)
                self.fx.flash(m.x, m.y, 10, "orange", 8)
                self.fx.sparks_at(m.x, m.y, 6, 2, "orange", (8, 14))
                continue
            if m.life > 0 and -20 < m.y < H + 20 and -20 < m.x < W + 20:
                keep.append(m)
        self.missiles = keep

    # ---------------------------------------------------------------- enemies
    def _enemies_tick(self):
        p = self.player
        for e in self.enemies:
            if not e.dead:
                e.tick(self)
                if (p.alive and e.contact and not e.dead and p.invuln <= 0 and
                        (e.x - p.x) ** 2 + (e.y - p.y) ** 2 < (e.r * 0.7 + HIT_R) ** 2):
                    self.kill_player()
        self.enemies = [e for e in self.enemies if not e.gone]

    def on_kill(self, e):
        run = self.run
        self.kills += 1
        run.chain += 1
        run.chain_t = 110
        mult = run.mult()
        pts = int(e.score * mult * (2 if run.oc_time > 0 else 1) * run.diff["score"])
        run.add_score(pts, self)
        if e.score >= 1000:
            self.fx.text(e.x, e.y - 8, str(pts), (255, 230, 140), 45)
        if run.chain and run.chain % 10 == 0 and mult <= 8:
            self.audio.play("chain", gap=1)
            self.fx.text(e.x, e.y + 6, "x%d" % mult, (255, 200, 80), 40)
        if run.oc_time <= 0:
            run.oc = min(1.0, run.oc + 0.006 * e.size)
        nb = int(round(e.bits * (1 + 0.5 * run.chips.get("SCAV", 0))))
        for i in range(nb):
            a = rng.uniform(0, TAU)
            v = rng.uniform(0.5, 2.2)
            big = e.size >= 3 and i % 4 == 0
            self.pickups.append(Pickup(e.x, e.y, math.cos(a) * v, math.sin(a) * v - 0.8,
                                       "bit2" if big else "bit"))
        if e.drop:
            self.drop(e.drop, e.x, e.y)
        if self.revenge and not e.is_boss and e.y < H - 80 and self.player.alive and e.size < 4:
            self.shoot(e.x, e.y, self.aim(e.x, e.y), 1.6, "s", "white")

    def drop(self, kind, x, y):
        if kind == "pod":
            start = WEAPONS.index(self.run.weapon) if self.run.chips.get("LUCKY") else rng.randrange(4)
            self.pickups.append(Pickup(x, y, rng.uniform(-0.5, 0.5), -1.2, "pod", start))
        else:
            self.pickups.append(Pickup(x, y, 0, -1.0, kind))

    # ---------------------------------------------------------------- bullets
    def _bullets_tick(self):
        p = self.player
        px, py = p.x, p.y
        alive = p.alive and p.entering <= 0
        vulnerable = alive and p.invuln <= 0
        gr = GRAZE_R * (1.5 if self.run.chips.get("GRAZER") else 1.0)
        gr2 = gr * gr
        keep = []
        graze = 0
        hit = False
        for b in self.bullets:
            if b.turn:
                c, s = math.cos(b.turn), math.sin(b.turn)
                b.vx, b.vy = b.vx * c - b.vy * s, b.vx * s + b.vy * c
            b.vx += b.ax
            b.vy += b.ay
            b.x += b.vx
            b.y += b.vy
            b.t += 1
            if b.t > b.life or b.x < -16 or b.x > W + 16 or b.y < -24 or b.y > H + 16:
                continue
            if alive:
                dx, dy = b.x - px, b.y - py
                d2 = dx * dx + dy * dy
                if d2 < gr2:
                    rr = b.r + HIT_R
                    if d2 < rr * rr and vulnerable:
                        # kill_player clears or thins the bullet list itself (death, shield, watchdog bomb)
                        self.kill_player()
                        hit = True
                        break
                    if not b.grazed:
                        b.grazed = True
                        graze += 1
                        self.fx.sparks_at(b.x, b.y, 1, 1.0, "white", (5, 9))
            keep.append(b)
        if not hit:
            self.bullets = keep
        if graze:
            run = self.run
            run.grazes += graze
            run.add_score(20 * graze, self)
            if run.oc_time <= 0:
                run.oc = min(1.0, run.oc + 0.011 * graze * (2 if run.chips.get("GRAZER") else 1))
            self.audio.play("graze", gap=3)

    def cancel_bullets(self, bits=True, radius=None):
        keep = []
        for b in self.bullets:
            if radius is not None and (b.x - self.px) ** 2 + (b.y - self.py) ** 2 > radius * radius:
                keep.append(b)
                continue
            if bits:
                self._bit_from_bullet(b)
            else:
                self.fx.sparks_at(b.x, b.y, 1, 0.6, "pink", (6, 10))
        self.bullets = keep

    def _bit_from_bullet(self, b):
        if len(self.pickups) < 260:
            pk = Pickup(b.x, b.y, 0, -0.5, "bit")
            pk.magnet = True
            self.pickups.append(pk)

    # ---------------------------------------------------------------- pickups
    def _pickups_tick(self):
        p, run = self.player, self.run
        mag = 42 + 40 * run.chips.get("MAGNET", 0)
        mag2 = mag * mag
        keep = []
        for k in self.pickups:
            k.t += 1
            if k.kind in ("bit", "bit2"):
                dx, dy = p.x - k.x, p.y - k.y
                d2 = dx * dx + dy * dy
                if p.alive and (k.magnet or d2 < mag2 or (k.t > 20 and p.y < 90)):
                    k.magnet = k.magnet or d2 < mag2
                    d = math.sqrt(d2) or 1
                    sp = 5.5 if k.magnet else 3.0
                    k.vx += (dx / d * sp - k.vx) * 0.25
                    k.vy += (dy / d * sp - k.vy) * 0.25
                    if d < 9:
                        self._collect_bit(k)
                        continue
                else:
                    k.vx *= 0.92
                    k.vy = k.vy * 0.92 + 0.06
                k.x += k.vx
                k.y += k.vy
                if k.y > H + 8 or k.t > 900:
                    continue
            else:
                # pods drift down, sway and bounce, then leave after a while
                k.y += k.vy
                k.vy = min(0.55, k.vy + 0.03)
                k.x += k.vx + math.sin(k.t * 0.05) * 0.4
                if k.x < 8 or k.x > W - 8:
                    k.vx = -k.vx
                    k.x = clamp(k.x, 8, W - 8)
                if p.alive and (p.x - k.x) ** 2 + (p.y - k.y) ** 2 < 13 * 13:
                    self._collect_item(k)
                    continue
                if k.y > H + 12:
                    continue
            keep.append(k)
        self.pickups = keep

    def _collect_bit(self, k):
        run = self.run
        v = 10 if k.kind == "bit" else 100
        run.add_score(int(v * run.mult() * (2 if run.oc_time > 0 else 1)), self)
        run.bits += 1
        if run.oc_time <= 0:
            run.oc = min(1.0, run.oc + (0.0012 if k.kind == "bit" else 0.01))
        self.audio.play("bit", gap=3)

    def pod_weapon(self, k):
        return WEAPONS[(k.value + k.t // 100) % 4]

    def _collect_item(self, k):
        run, p = self.run, self.player
        self.fx.ring(k.x, k.y, 3, 2.5, 14, (255, 255, 255))
        if k.kind == "pod":
            w = self.pod_weapon(k)
            if w == run.weapon:
                if run.level < 4:
                    run.level += 1
                    self.fx.text(p.x, p.y - 20, "LEVEL %d" % run.level, WEAPON_COL[w], 50)
                else:
                    run.add_score(10000, self)
                    self.fx.text(p.x, p.y - 20, "MAX +10000", WEAPON_COL[w], 50)
            else:
                run.weapon = w
                self.fx.text(p.x, p.y - 20, w, WEAPON_COL[w], 50)
            p.load = 0
            self.audio.play("power", gap=1)
            self.fx.events.append(("pod", p.x, 1.0))
        elif k.kind == "bomb":
            if run.bombs < run.max_bombs:
                run.bombs += 1
                self.fx.text(p.x, p.y - 20, "BOMB +1", (120, 160, 255), 50)
            else:
                run.add_score(5000, self)
                self.fx.text(p.x, p.y - 20, "+5000", (120, 160, 255), 50)
            self.audio.play("pod", gap=1)
        elif k.kind == "life":
            run.lives += 1
            self.fx.text(p.x, p.y - 20, "1UP!", (120, 255, 140), 60)
            self.audio.play("oneup", gap=1)
            self.fx.events.append(("oneup", p.x, 1.0))

    def _score_tick(self):
        run = self.run
        if run.chain_t > 0:
            run.chain_t -= 1
            if run.chain_t == 0:
                run.chain = 0
        if run.oc_time > 0:
            run.oc_time -= 1

    # ================================================================ drawing
    def draw(self, surf):
        art = self.art
        self.bg.draw(surf)
        for e in self.enemies:
            if e.ground and not e.dead:
                e.draw(surf, art)
        for e in self.enemies:
            if not e.ground and not e.dead:
                e.draw(surf, art)
        self._draw_pickups(surf)
        for s in self.shots:
            w2, h2 = s.spr.get_width() // 2, s.spr.get_height() // 2
            surf.blit(s.spr, (int(s.x) - w2, int(s.y) - h2), special_flags=ADD if s.add else 0)
        rot = art.missile_rot
        for m in self.missiles:
            spr = rot[int(round(m.a / TAU * 32)) % 32]
            surf.blit(spr, (int(m.x) - spr.get_width() // 2, int(m.y) - spr.get_height() // 2))
        self._draw_player(surf)
        self.fx.draw(surf)
        for b in self.bullets:
            spr = b.spr
            surf.blit(spr, (int(b.x) - spr.get_width() // 2, int(b.y) - spr.get_height() // 2))
        self.fx.draw_texts(surf)
        if self.bsod > 0:
            self._draw_bsod(surf)

    def _draw_pickups(self, surf):
        art = self.art
        for k in self.pickups:
            x, y = int(k.x), int(k.y)
            if k.kind == "bit":
                surf.blit(art.bits[0], (x - 2, y - 2), special_flags=ADD)
            elif k.kind == "bit2":
                surf.blit(art.bits[1], (x - 3, y - 3), special_flags=ADD)
            else:
                if k.kind == "pod":
                    spr = art.pods[self.pod_weapon(k)]
                    g = art.glow_for("white", 8)
                elif k.kind == "bomb":
                    spr, g = art.pod_bomb, art.glow_for("blue", 8)
                else:
                    spr, g = art.pod_life, art.glow_for("green", 8)
                if k.t % 30 < 15:
                    surf.blit(g, (x - g.get_width() // 2, y - g.get_height() // 2), special_flags=ADD)
                surf.blit(spr, (x - 6, y - 6))

    def _draw_player(self, surf):
        p, art, run = self.player, self.art, self.run
        if not p.alive:
            return
        for d in p.drones:
            surf.blit(art.drone, (int(d[0]) - 3, int(d[1]) - 3))
        if p.invuln > 0 and p.entering <= 0 and (p.invuln // 3) % 2 == 0 and self.bomb_t <= 0:
            return
        x, y = int(p.x), int(p.y)
        if run.oc_time > 0:
            g = art.glow_for("orange", 16)
            surf.blit(g, (x - 16, y - 14), special_flags=ADD)
            if p.t % 3 == 0:
                self.fx.sparks_at(p.x + rng.uniform(-5, 5), p.y + 8, 1, 1.0, "orange", (8, 14),
                                  spread=0.6, angle=math.pi / 2)
        flame = art.flame[(p.t // 2) % 3]
        surf.blit(flame, (x - 2, y + 7))
        surf.blit(art.ship, (x - 7, y - 8))
        if run.shield > 0:
            pygame.draw.circle(surf, (90, 160, 255), (x, y), 13, 1)
        if p.focus:
            pygame.draw.circle(surf, (255, 60, 90), (x, y), 3)
            pygame.draw.circle(surf, (255, 255, 255), (x, y), 1)
            if run.weapon == "SWARM" and p.load:
                for i in range(p.load):
                    a = -math.pi / 2 + (i - (p.load - 1) / 2) * 0.35
                    surf.set_at((int(x + math.cos(a) * 16), int(y + math.sin(a) * 16)), (255, 170, 80))

    def _draw_bsod(self, surf):
        k = self.bsod / 48
        if k > 0.55:
            surf.fill((0, 40, 170))
            font.draw(surf, ":(", 20, 60, (255, 255, 255), 3, outline=None)
            font.draw(surf, "YOUR MALWARE RAN INTO", 20, 110, (255, 255, 255), outline=None)
            font.draw(surf, "A PROBLEM AND NEEDS", 20, 120, (255, 255, 255), outline=None)
            font.draw(surf, "TO BE DELETED.", 20, 130, (255, 255, 255), outline=None)
            font.draw(surf, "%d%% COMPLETE" % min(100, int((1 - k) * 220)), 20, 150, (255, 255, 255), outline=None)
            font.draw(surf, "STOP CODE: BSOD_BOMB", 20, 175, (190, 210, 255), outline=None)
            if self.bsod % 4 < 2:
                for _ in range(4):
                    y = rng.randrange(H)
                    surf.blit(surf, (rng.randrange(-12, 12), y), (0, y, W, rng.randrange(2, 10)))
        else:
            tint = pygame.Surface((W, H))
            tint.fill((0, int(60 * k / 0.55), int(200 * k / 0.55)))
            surf.blit(tint, (0, 0), special_flags=ADD)
