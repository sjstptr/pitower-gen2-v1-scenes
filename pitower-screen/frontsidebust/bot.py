"""A stand-in player for the attract-mode demo (and the tests): runs right, shoots what's nearest, jumps
what's coming, grabs vehicles and throws a grenade at anything big."""
import random

from .controls import PSnap


class Bot:
    def __init__(self, idx, seed=None):
        self.idx = idx
        self.rng = random.Random(idx * 7 + 3 if seed is None else seed)
        self.t = 0
        self.bomb_cd = 120
        self.jump_hold = 0
        self.stuck = 0
        self.last_x = None
        self.wander = 0
        self.focus = None
        self.focus_t = 0
        self.ignore = {}             # targets given up on for a while (id -> until)

    def snap(self, world):
        self.t += 1
        s = PSnap("bot")
        s.active = True
        p = world.player(self.idx)
        if p is None or p.state != "play":
            return s
        me = p.vehicle if p.vehicle is not None else p
        mx, my = me.x, me.y - 12
        if self.bomb_cd:
            self.bomb_cd -= 1
        # what to shoot
        best, bd = None, 1e9
        for e in world.enemies:
            if self.ignore.get(id(e), 0) > self.t:
                continue
            if e.alive and e.shootable and world.on_screen(e.x, -4):
                hb = e.hitboxes()
                if not hb:
                    continue
                r = hb[0][0]
                if not world.cam_y - 10 < r.centery < world.cam_y + world.vh:
                    continue
                d = abs(r.centerx - mx) + abs(r.centery - my) * 0.6
                if d < bd:
                    best, bd = (e, r), d
        if best is None:
            for b in world.level.blocks_near(world.cam_x, world.cam_x + world.vw):
                if b.alive and b.hp is not None and world.on_screen(b.rect.centerx, -4) and b.rect.centerx > mx - 10:
                    d = abs(b.rect.centerx - mx)
                    if d < bd:
                        best, bd = (b, b.rect), d
        if p.vehicle is not None and p.vehicle.flies:
            return self.fly(world, s, me, best)
        # where to go
        held = world.lock is not None and world.cam_x + world.vw >= world.lock["right"] - 1
        if held or world.cam_x + world.vw >= world.level.end - 4:
            goal = world.cam_x + world.vw * 0.32
        else:
            goal = world.cam_x + world.vw * 0.75
        if p.vehicle is None:
            for v in world.vehicles:
                if v.pilot is None and world.on_screen(v.x, -10) and v.hp > 0:
                    goal = v.x
                    if abs(v.x - p.x) < 12 and self.t % 4 == 0:
                        s.ride = True
                    break
        move = 0
        up = low = False
        if best is not None:
            e, r = best
            ex, ey = r.centerx, r.centery
            if e is self.focus:
                self.focus_t += 1
            else:
                self.focus, self.focus_t = e, 0
            if self.focus_t > 360 and e is not world.boss:      # can't get it from anywhere: leave it
                self.ignore[id(e)] = self.t + 300
                self.focus_t = 0
            face = 1 if ex > mx else -1
            dx = abs(ex - mx)
            if ey < my - 34 and dx < 24 + (my - ey) * 0.7:
                up = True
            low = r.top > me.y - 16 and p.vehicle is None and dx < 150
            if face != me.facing and dx > 8 and not up:
                move = face
            elif dx > 110 and abs(goal - mx) > 12:
                move = 1 if goal > mx else -1
            elif dx < 34 and getattr(e, "big", False):
                move = -face
            elif self.focus_t > 150 and dx > 20 and (self.focus_t // 120) % 2:
                move = face                 # can't hit it from here: go and get it
            s.fire_held = True
            s.fire = self.t % 6 == 0
            if (getattr(e, "big", False) or self.focus_t > 120) and dx < 130 and self.bomb_cd == 0 and not up:
                s.bomb = True
                self.bomb_cd = 70 + self.rng.randint(0, 50)
        else:
            if goal > mx + 6:
                move = 1
            elif goal < mx - 40:
                move = -1
        # dodging: jump bullets and ground arcs coming at us
        jump = False
        for sh in world.eshots:
            ddx = sh.x - mx
            if abs(ddx) < 36 and ddx * sh.vx < 0 and abs(sh.y - my) < 14:
                jump = True
                break
            if sh.kind == "earc" and abs(ddx) < 30 and ddx * sh.vx < 0:
                jump = True
                break
        # stuck against something
        if move and self.last_x is not None and abs(me.x - self.last_x) < 0.05:
            self.stuck += 1
        else:
            self.stuck = 0
        self.last_x = me.x
        if self.stuck > 12:
            jump = True
            s.fire_held = True
            s.fire = self.t % 6 == 0
        if self.wander > 0:
            self.wander -= 1
            move = -1
        elif self.rng.random() < 0.003:
            self.wander = 20
        if jump and me.on_ground:
            s.jump = True
            self.jump_hold = 14
        if self.jump_hold:
            self.jump_hold -= 1
            s.jump_held = True
        if low and not move and not jump:
            s.down = True
        if best is not None and p.vehicle is None and p.on_ground and getattr(p.floor, "oneway", False):
            r = best[1]
            if r.top > p.y + 4 and abs(r.centerx - p.x) < 60:    # it's down there: drop through
                s.down = s.jump = True
        s.right, s.left, s.up = move > 0, move < 0, up
        if s.up or s.right or s.left:
            s.held.add("x")
        return s

    def fly(self, world, s, me, best):
        """On a BLOWER: hang back on the left, line the guns up with the target, slip sideways from fire."""
        tx = world.cam_x + 64
        ty = world.cam_y + world.vh * 0.45
        face = 1
        if best is not None:
            e, r = best
            ex, ey = r.centerx, r.centery
            face = 1 if ex > me.x else -1
            ty = ey + 7
            if r.top > me.y + 6 and abs(ex - me.x) < 30 and self.bomb_cd == 0:
                s.bomb = True
                self.bomb_cd = 24
            if abs(ex - me.x) < 40 and r.top > me.y:
                tx = me.x                   # it's under us: hold still and bomb it
            s.fire_held = True
            s.fire = self.t % 6 == 0
        for sh in world.eshots:
            dx, dy = sh.x - me.x, sh.y - (me.y - 7)
            if abs(dx) < 50 and abs(dy) < 16 and (dx * sh.vx < 0 or abs(dx) < 10):
                ty = me.y + (24 if dy < 0 else -24)
                break
        ty = max(world.cam_y + 40, min(world.cam_y + world.vh - 30, ty))
        mv = 0
        if face != me.facing:
            mv = face
        elif me.x < tx - 10:
            mv = 1
        elif me.x > tx + 10:
            mv = -1
        s.right, s.left = mv > 0, mv < 0
        s.up, s.down = me.y > ty + 4, me.y < ty - 4
        return s
