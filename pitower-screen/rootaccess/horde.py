"""The horde: every enemy is a row in a set of numpy arrays, so a few hundred of them stay cheap.
Packs sleep where the floor put them until the RAY TRACER comes into view (or hurts one of them),
then the whole pack wakes and follows the flow field. SPAMBOTs hang back and shoot; elites carry
powers (OVERCLOCKED, FIREWALLED, CORRUPTING, ARCING, MORTAR). The boss is a row too, but boss.py
steers it."""
import math

import numpy as np

from .const import (ARCING, BOSS, CORRUPTING, FIREWALLED, GH, GW, KINDS, MORTAR, NORMAL, OVERCLOCKED, SPAM)

KSPEED = np.array([k[1] for k in KINDS], np.float32)
KHP = np.array([k[2] for k in KINDS], np.float32)
KRAD = np.array([k[3] for k in KINDS], np.float32)
KDMG = np.array([k[4] for k in KINDS], np.float32)
KCOL = np.array([k[5] for k in KINDS], np.float32) / 255.0
KXP = np.array([k[6] for k in KINDS], np.float32)


class Horde:
    CAP = 700

    def __init__(self):
        n = self.CAP
        self.n = 0
        self.next_uid = 1
        f = lambda: np.zeros(n, np.float32)
        self.pos = np.zeros((n, 2), np.float32)
        self.vel = np.zeros((n, 2), np.float32)
        self.hp, self.hpmax, self.flash, self.cool, self.phase = f(), f(), f(), f(), f()
        self.stun, self.burn, self.burn_t, self.dmg, self.spd, self.rad = f(), f(), f(), f(), f(), f()
        self.ta, self.tb, self.tc, self.shield = f(), f(), f(), f()
        self.cold = f()                            # seconds left frosted by LN2
        self.kind = np.zeros(n, np.int8)
        self.rank = np.zeros(n, np.int8)
        self.power = np.zeros(n, np.int8)
        self.last = np.zeros(n, np.int8)           # which skill hit it last
        self.pack = np.zeros(n, np.int32)
        self.uid = np.zeros(n, np.int32)
        self.awake = np.zeros(n, bool)
        self._arrays = [self.pos, self.vel, self.hp, self.hpmax, self.flash, self.cool, self.phase, self.stun,
                        self.burn, self.burn_t, self.dmg, self.spd, self.rad, self.ta, self.tb, self.tc, self.shield,
                        self.cold, self.kind, self.rank, self.power, self.last, self.pack, self.uid, self.awake]

    def add(self, x, y, kind, hp, dmg, rnd, rank=NORMAL, power=0, pack=0, awake=False, rad=None):
        if self.n >= self.CAP:
            return -1
        i = self.n
        self.pos[i] = (x, y)
        self.vel[i] = 0
        self.hp[i] = self.hpmax[i] = hp
        self.dmg[i] = dmg
        self.kind[i] = kind
        self.rank[i] = rank
        self.power[i] = power
        self.pack[i] = pack
        self.awake[i] = awake
        self.rad[i] = KRAD[kind] if rad is None else rad
        self.spd[i] = 1.35 if power & OVERCLOCKED else 1.0
        self.flash[i] = self.stun[i] = self.burn[i] = self.burn_t[i] = self.cold[i] = 0
        self.cool[i] = 0.6
        self.phase[i] = rnd.random() * 4
        self.ta[i] = rnd.uniform(0.5, 2.0)
        self.tb[i] = rnd.uniform(0.5, 1.5)
        self.tc[i] = rnd.uniform(1.0, 3.0)
        self.shield[i] = -rnd.uniform(1.0, 5.0)
        self.last[i] = 0
        self.uid[i] = self.next_uid
        self.next_uid += 1
        self.n += 1
        return i

    def index(self, uid):
        hit = np.nonzero(self.uid[:self.n] == uid)[0]
        return int(hit[0]) if len(hit) else -1

    def compact(self, keep):
        k = int(keep.sum())
        n = self.n
        for a in self._arrays:
            a[:k] = a[:n][keep]
        self.n = k


class Shots:
    """Enemy projectiles: SPAMBOT spam and the boss's shards."""
    CAP = 400

    def __init__(self):
        n = self.CAP
        self.n = 0
        self.pos = np.zeros((n, 2), np.float32)
        self.vel = np.zeros((n, 2), np.float32)
        self.life = np.zeros(n, np.float32)
        self.dmg = np.zeros(n, np.float32)
        self.kind = np.zeros(n, np.int8)

    def fire(self, x, y, vx, vy, dmg, kind=0, life=3.0):
        if self.n >= self.CAP:
            return
        i = self.n
        self.pos[i] = (x, y)
        self.vel[i] = (vx, vy)
        self.life[i] = life
        self.dmg[i] = dmg
        self.kind[i] = kind
        self.n += 1

    def update(self, w, dt):
        n = self.n
        if not n:
            return
        p = self.pos[:n]
        p += self.vel[:n] * dt
        self.life[:n] -= dt
        xi = np.clip(p[:, 0].astype(np.int32), 0, GW - 1)
        yi = np.clip(p[:, 1].astype(np.int32), 0, GH - 1)
        wall = w.d.solid[yi, xi]
        hero = w.hero
        d = np.hypot(p[:, 0] - hero.x, p[:, 1] - hero.y)
        hit = (d < hero.R + 0.12) & ~wall
        for i in np.nonzero(hit)[0]:
            w.hurt_hero(float(self.dmg[i]), "shot")
        for i in np.nonzero(wall)[0][:6]:
            w.parts.burst(float(p[i, 0]), float(p[i, 1]), 8, 5, 1.5, (1.2, 0.4, 0.9), 0.25, up=20, rnd=w.nrnd)
        keep = (self.life[:n] > 0) & ~wall & ~(hit & (hero.inv <= 0))
        if not keep.all():
            k = int(keep.sum())
            for a in (self.pos, self.vel, self.life, self.dmg, self.kind):
                a[:k] = a[:n][keep]
            self.n = k


def think(w, dt):
    """Move, wake, shoot and bite: one tick of the whole horde."""
    h, p = w.horde, w.hero
    n = h.n
    if not n:
        return
    pos, vel = h.pos[:n], h.vel[:n]
    kind = h.kind[:n]
    xi = np.clip(pos[:, 0].astype(np.int32), 0, GW - 1)
    yi = np.clip(pos[:, 1].astype(np.int32), 0, GH - 1)
    me = np.array([p.x, p.y], np.float32)
    to_p = me - pos
    dp = np.maximum(np.hypot(to_p[:, 0], to_p[:, 1]), 1e-4)
    vis = w.visible[yi, xi]
    sleepy = ~h.awake[:n] & vis & (dp < 7.5)
    if sleepy.any() and not p.dead:
        w.wake(np.nonzero(sleepy)[0])
    awake = h.awake[:n] & (not p.dead)
    boss = kind == BOSS
    # where everyone wants to go: down the flow field to the player, or straight at a decoy
    dist_t = w.fdist[yi, xi]
    tgt = np.stack([w.ftx[yi, xi], w.fty[yi, xi]], 1)
    close = (dist_t <= 1) | (dp < 1.4)
    tgt[close] = me
    lost = dist_t >= 9999
    for dc in w.decoys:
        dd = np.hypot(pos[:, 0] - dc.x, pos[:, 1] - dc.y)
        lure = awake & (dd < 7.0)
        tgt[lure] = (dc.x, dc.y)
        lost &= ~lure
    want = tgt - pos
    wl = np.maximum(np.hypot(want[:, 0], want[:, 1]), 1e-4)
    speed = KSPEED[kind] * h.spd[:n]
    desire = want / wl[:, None] * speed[:, None]
    desire[lost] = 0
    # SPAMBOTs keep their distance and shoot
    spam = (kind == SPAM) & awake
    if spam.any():
        back = spam & (dp < 3.4)
        desire[back] = -to_p[back] / dp[back, None] * speed[back, None]
        hold = spam & ~back & (dp < 6.5) & vis
        desire[hold] *= 0.1
        h.ta[:n][spam] -= dt
        fire = hold & (h.ta[:n] <= 0) & (h.stun[:n] <= 0)
        for i in np.nonzero(fire)[0]:
            # lead the target a little
            lx, ly = p.x + p.vx * 0.3, p.y + p.vy * 0.3
            dx, dy = lx - pos[i, 0], ly - pos[i, 1]
            m = math.hypot(dx, dy) or 1
            s = 5.0
            w.shots.fire(float(pos[i, 0]), float(pos[i, 1]), dx / m * s, dy / m * s, float(h.dmg[i]), 0)
            h.ta[i] = w.rnd.uniform(1.6, 2.3) * (0.7 if h.power[i] & OVERCLOCKED else 1.0)
            w.sound("spam")
    desire[~awake] = 0
    stunned = h.stun[:n] > 0
    desire[stunned] = 0
    # keep apart from each other (every other tick, only the awake ones near the player)
    w.sep_tick += 1
    if w.sep_tick % 2 == 0:
        act = np.nonzero(awake & (dp < 12) & ~boss)[0]
        if len(act) > 1:
            q = pos[act]
            diff = q[:, None, :] - q[None, :, :]
            d2 = (diff ** 2).sum(-1) + 1e-4
            rr = h.rad[act][:, None] + h.rad[act][None, :]
            push = np.where(d2 < rr * rr, (rr / np.sqrt(d2) - 1.0), 0.0)
            np.fill_diagonal(push, 0)
            w._sep = (h.uid[act].copy(), (diff * push[..., None]).sum(1))
        else:
            w._sep = None
    if w._sep is not None:
        uids, sep = w._sep                      # matched by id: rows move when enemies die
        idx = np.clip(np.searchsorted(h.uid[:n], uids), 0, n - 1)
        ok = h.uid[:n][idx] == uids
        desire[idx[ok]] += sep[ok] * 3.0
    keep_vel = vel[boss].copy() if boss.any() else None
    vel += (desire - vel) * min(1.0, 8 * dt)
    if keep_vel is not None:
        vel[boss] = keep_vel
    # black holes and singularities drag everyone in
    for wl_ in w.wells:
        dx, dy = wl_.x - pos[:, 0], wl_.y - pos[:, 1]
        dd = np.maximum(np.hypot(dx, dy), 0.2)
        pull = (dd < wl_.reach) & ~boss
        k = wl_.pull * dt * np.where(h.rank[:n] > 0, 0.5, 1.0)
        pos[pull, 0] += (dx[pull] / dd[pull]) * np.minimum(k[pull], dd[pull] * 0.9)
        pos[pull, 1] += (dy[pull] / dd[pull]) * np.minimum(k[pull], dd[pull] * 0.9)
    # step, sliding along walls
    walk = w.d.walk
    rad = h.rad[:n]
    nx = pos[:, 0] + vel[:, 0] * dt
    edge = np.clip((nx + np.sign(vel[:, 0]) * rad).astype(np.int32), 0, GW - 1)
    okx = walk[yi, edge]
    pos[okx, 0] = nx[okx]
    vel[~okx, 0] *= -0.2
    xi = np.clip(pos[:, 0].astype(np.int32), 0, GW - 1)
    ny = pos[:, 1] + vel[:, 1] * dt
    edge = np.clip((ny + np.sign(vel[:, 1]) * rad).astype(np.int32), 0, GH - 1)
    oky = walk[edge, xi]
    pos[oky, 1] = ny[oky]
    vel[~oky, 1] *= -0.2
    # stuck in a wall (knocked or pulled there): back to the middle of a walkable tile
    xi = np.clip(pos[:, 0].astype(np.int32), 0, GW - 1)
    yi = np.clip(pos[:, 1].astype(np.int32), 0, GH - 1)
    bad = ~walk[yi, xi] & ~boss
    if bad.any():
        for i in np.nonzero(bad)[0]:
            tx, ty = w.ftx[yi[i], xi[i]], w.fty[yi[i], xi[i]]
            if walk[int(ty) % GH, int(tx) % GW]:
                pos[i] = (tx, ty)
    # no standing inside the player; bite when in reach
    to_p = me - pos
    dp = np.maximum(np.hypot(to_p[:, 0], to_p[:, 1]), 1e-4)
    reach = rad + p.R
    inside = (dp < reach) & ~boss & (p.dead <= 0)
    if inside.any():
        pos[inside] -= to_p[inside] / dp[inside, None] * (reach[inside] - dp[inside])[:, None]
    h.cool[:n] -= dt
    h.stun[:n] = np.maximum(0, h.stun[:n] - dt)
    h.flash[:n] = np.maximum(0, h.flash[:n] - dt)
    h.shield[:n] -= dt
    burning = h.burn_t[:n] > 0
    if burning.any():
        h.hp[:n][burning] -= h.burn[:n][burning] * dt
        h.burn_t[:n] -= dt
        h.burn[:n][h.burn_t[:n] <= 0] = 0
    bite = awake & ~stunned & ~boss & (dp < reach + 0.14) & (h.cool[:n] <= 0)
    if bite.any():
        for i in np.nonzero(bite)[0]:
            w.hurt_hero(float(h.dmg[i]), "melee")
        h.cool[:n][bite] = np.where(h.power[:n][bite] & OVERCLOCKED, 0.7, 1.0)
    h.phase[:n] += dt * speed * 2.2
    # elite powers
    el = np.nonzero(awake & (h.power[:n] != 0))[0]
    for i in el:
        _powers(w, h, int(i), float(dp[i]), bool(vis[i]), dt)


def _powers(w, h, i, dp, vis, dt):
    pw = int(h.power[i])
    x, y = float(h.pos[i, 0]), float(h.pos[i, 1])
    if pw & FIREWALLED and h.shield[i] < -5.0:            # a shield for 2 s every 7 s
        h.shield[i] = 2.0
        w.sound("shield", 0.5)
    if pw & CORRUPTING:
        h.ta[i] -= dt
        if h.ta[i] <= 0 and dp < 10:
            h.ta[i] = 2.0
            w.add_hazard("pool", x, y, 0.85, delay=0.4, life=6.0, dmg=float(h.dmg[i]) * 1.2)
    if pw & ARCING:
        h.tb[i] -= dt
        if h.tb[i] <= 0 and dp < 3.6 and vis:
            h.tb[i] = 1.3
            w.arcs.append([x, y, w.hero.x, w.hero.y, 0.18])
            w.hurt_hero(float(h.dmg[i]) * 0.7, "arc")
            w.sound("arc", 0.6)
    if pw & MORTAR:
        h.tc[i] -= dt
        if h.tc[i] <= 0 and dp < 9 and vis:
            h.tc[i] = 3.2
            tx = w.hero.x + w.rnd.uniform(-0.8, 0.8)
            ty = w.hero.y + w.rnd.uniform(-0.8, 0.8)
            w.add_hazard("shell", tx, ty, 1.1, delay=1.1, life=0.0, dmg=float(h.dmg[i]) * 1.6, src=(x, y))
            w.sound("mortar", 0.6)
