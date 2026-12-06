"""Drawing a frame of the world: the pre-drawn floor, walls and everyone else sorted by depth, then the
lighting (a per-tile light grid with baked shadows, sampled into a quarter-size light map, smoothed up
and multiplied over the scene), then everything that glows added on top with a soft bloom, then the
things that should read clearly whatever the light: telegraphs, beams, rings and damage numbers.
The HUD is drawn over this by ui.py."""
import bisect
import math
import time

import numpy as np
import pygame

from . import items
from .boss import reap_cone
from .classes import OC
from .const import (BOSS, CAM_X, CAM_Y, CHAMPION, FLOOR, GH, GW, H, HH, HW, LQ, QH, QW, RANK_COLS, RARE, STUB_H,
                    TH, TW, W, WALL, WALL_H)
from .dungeon import STONE
from .ui import digits

ADD = pygame.BLEND_ADD
MULT = pygame.BLEND_MULT
ISO = HW * 1.4142                 # a world circle of radius 1 is an ellipse this wide (and half as tall)


def flicker(kind, t, ph):
    if kind == "vent":
        return 0.82 + 0.1 * math.sin(t * 9.1 + ph) + 0.08 * math.sin(t * 23.7 + ph * 2)
    if kind == "crystal":
        return 0.9 + 0.1 * math.sin(t * 1.3 + ph)
    return 0.75 + 0.25 * (0.5 + 0.5 * math.sin(t * 2.4 + ph)) ** 2


def c255(col, k=200):
    return tuple(int(max(0, min(255, c * k))) for c in col)


class Renderer:
    def __init__(self, world, art):
        self.w, self.art = world, art
        self.base = pygame.Surface((W, H))
        self.lsurf = pygame.Surface((QW, QH))
        self.lbig = pygame.Surface((W, H))
        self.gsurf = pygame.Surface((QW, QH))
        self.gbig = pygame.Surface((W, H))
        self.cam = list(self._target())
        self.ox = self.oy = 0
        self.timing = {}
        self._build_floor()
        self._build_walls()
        ys, xs = np.mgrid[0:QH, 0:QW].astype(np.float32)
        self.qsx = (xs + 0.5) * LQ - CAM_X
        self.qsy = (ys + 0.5) * LQ - CAM_Y
        vx, vy = (xs + 0.5) / QW - 0.5, (ys + 0.5) / QH - 0.5
        self.vignette = np.clip(1.15 - 1.1 * (vx * vx * 1.6 + vy * vy * 1.1), 0.35, 1.0)[..., None].astype(np.float32)
        self.solid = (world.d.grid != FLOOR)[..., None]
        self.beam = {}
        self.kshadow = {0: art.shadows[0.3], 1: art.shadows[0.22], 2: art.shadows[0.46], 3: art.shadows[0.28],
                        4: art.shadows[0.72]}
        if world.d.arena:
            cx, cy, _ = world.d.arena
            jj, ii = np.mgrid[0:GH, 0:GW].astype(np.float32)
            self.adist = np.hypot(ii + 0.5 - cx, jj + 0.5 - cy)
        else:
            self.adist = None

    def to_screen(self, x, y, z=0.0):
        return (x - y) * HW + self.ox, (x + y) * HH + self.oy - z

    # ---------------------------------------------------------------- the static level
    def _target(self):
        p = self.w.hero
        return (p.x - p.y) * HW, (p.x + p.y) * HH

    def _build_floor(self):
        d, art = self.w.d, self.art
        self.fx0 = GH * HW
        fs = pygame.Surface(((GW + GH) * HW, (GW + GH) * HH + TH))
        fs.fill((0, 0, 0))
        rows = d.grid
        for j in range(GH):
            for i in range(GW):
                if rows[j, i] != FLOOR:
                    continue
                px, py = (i - j) * HW + self.fx0, (i + j) * HH
                fs.blit(art.floors[int(d.mat[j, i])][(i * 7 + j * 13) % 4], (px - HW, py))
        for j in range(GH):                              # circuit traces
            for i in range(GW):
                b = int(d.trace[j, i])
                if not b:
                    continue
                cx, cy = (i - j) * HW + self.fx0, (i + j) * HH + HH
                for bit, (dx, dy) in ((1, (1, 0)), (2, (-1, 0)), (4, (0, 1)), (8, (0, -1))):
                    if b & bit:
                        ex, ey = cx + (dx - dy) * HW // 2, cy + (dx + dy) * HH // 2
                        pygame.draw.line(fs, (40, 130, 150), (cx, cy + 1), (ex, ey + 1))
                        pygame.draw.line(fs, (110, 240, 255), (cx, cy), (ex, ey))
                if b in (1, 2, 4, 8):                    # a via where a trace ends
                    pygame.draw.rect(fs, (180, 250, 255), (cx - 1, cy - 1, 3, 2))
        self.floor = fs

    def _build_walls(self):
        d = self.w.d
        g, mat = d.grid, d.mat
        rows = {}
        for j in range(GH):
            for i in range(GW):
                if g[j, i] != WALL:
                    continue
                cave = False
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        y, x = j + dy, i + dx
                        if 0 <= x < GW and 0 <= y < GH and g[y, x] == FLOOR and mat[y, x] == STONE:
                            cave = True
                style = "rock" if cave else "stack"
                v = (i * 31 + j * 17) % 4
                rows.setdefault(i + j + 1, []).append(((i - j) * HW, i, j, style, v))
        self.wall_rows = {}
        for r, lst in rows.items():
            lst.sort()
            self.wall_rows[r] = ([e[0] for e in lst], lst)

    # ---------------------------------------------------------------- a frame
    def draw(self, dt):
        w, art = self.w, self.art
        p = w.hero
        t0 = time.perf_counter()
        tx, ty = self._target()
        k = min(1.0, 12 * dt)
        self.cam[0] += (tx - self.cam[0]) * k
        self.cam[1] += (ty - self.cam[1]) * k
        sh = w.shake
        cx = int(round(self.cam[0] + (w.rnd.uniform(-sh, sh) if sh else 0)))
        cy = int(round(self.cam[1] + (w.rnd.uniform(-sh, sh) if sh else 0)))
        ox, oy = CAM_X - cx, CAM_Y - cy           # world-projection -> screen offset
        self.ox, self.oy = ox, oy
        s = self.base
        s.fill((0, 0, 0))
        s.blit(self.floor, (ox - self.fx0, oy))
        vis = w.visible
        explored = w.explored
        h = w.horde
        n = h.n
        glow = []

        # floor level: the way down, loot, shadows
        flat = []
        st = w.d.stairs
        if st is not None and explored[st[1], st[0]]:
            sx, sy = (st[0] - st[1]) * HW + ox - HW, (st[0] + st[1]) * HH + oy
            spr, em = art.downlink
            flat.append((spr, (sx, sy)))
            glow.append((em, (sx, sy), None, ADD))
        for dr in w.drops:
            sx, sy = (dr.x - dr.y) * HW + ox, (dr.x + dr.y) * HH + oy - dr.z
            if not (-10 < sx < W + 10 and -10 < sy < H + 10) or not vis[int(dr.y), int(dr.x)]:
                continue
            if dr.kind == "item":
                flat.append((art.loot[dr.item.rarity], (int(sx) - 3, int(sy) - 4)))
            elif dr.kind == "bytes":
                flat.append((art.bytes, (int(sx) - 3, int(sy) - 3)))
            else:
                glow.append((art.orb, (int(sx) - 3, int(sy) - 6), None, ADD))
        ex = ey = None
        if n:
            pos = h.pos[:n]
            ex = (pos[:, 0] - pos[:, 1]) * HW + ox
            ey = (pos[:, 0] + pos[:, 1]) * HH + oy
            xi = np.clip(pos[:, 0].astype(np.int32), 0, GW - 1)
            yi = np.clip(pos[:, 1].astype(np.int32), 0, GH - 1)
            on = (ex > -20) & (ex < W + 20) & (ey > -8) & (ey < H + 44) & vis[yi, xi]
            idx = np.nonzero(on)[0]
        else:
            idx = []
        psx, psy = int((p.x - p.y) * HW + ox), int((p.x + p.y) * HH + oy)
        kinds = h.kind
        kshadow = self.kshadow
        for i in idx:
            sd = kshadow[int(kinds[i])]
            flat.append((sd, (int(ex[i]) - sd.get_width() // 2, int(ey[i]) - sd.get_height() // 2), None, MULT))
        if p.dead <= 0:
            sd = art.shadows[0.28]
            flat.append((sd, (psx - sd.get_width() // 2, psy - sd.get_height() // 2), None, MULT))
        s.blits(flat, doreturn=False)

        # upright: walls, props, caches, shrines, the horde, the boss and the hero, back to front
        items_ = []
        pd = p.x + p.y
        r0 = int((cy - CAM_Y) / HH) - 1
        r1 = int((cy - CAM_Y + H + WALL_H + TH) / HH) + 2
        xlo, xhi = cx - CAM_X - TW, cx - CAM_X + W + TW
        for r in range(r0, r1):
            row = self.wall_rows.get(r)
            if not row:
                continue
            xs, lst = row
            for e in lst[bisect.bisect_left(xs, xlo):bisect.bisect_right(xs, xhi)]:
                px, i, j, style, v = e
                if not explored[j, i]:
                    continue
                sx = px + ox - HW
                stub = 0 < r - pd < 3.6 and abs(sx + HW - psx) < 22
                spr, em = art.walls[(style, v, stub)]
                hgt = STUB_H if stub else WALL_H
                pos = (sx, (i + j) * HH + oy - hgt)
                items_.append((r - 0.001, spr, pos))
                if em is not None and vis[j, i]:
                    glow.append((em, pos, None, ADD))
        for L in w.d.lights:
            if not explored[L.y, L.x]:
                continue
            sx, sy = (L.x - L.y) * HW + ox, (L.x + L.y + 1) * HH + oy
            if -20 < sx < W + 20 and -20 < sy < H + 20:
                spr, em = art.props[L.kind]
                pos = (sx - 7, sy - 16)
                items_.append((L.x + L.y + 1.0, spr, pos))
                glow.append((em, pos, None, ADD))
        for lst, sprites, opened, dy in ((w.d.chests, art.cache, w.opened, 13), (w.d.shrines, art.patch, w.used, 23)):
            for c in lst:
                if not explored[c[1], c[0]]:
                    continue
                sx, sy = (c[0] - c[1]) * HW + ox, (c[0] + c[1] + 1) * HH + oy
                if -20 < sx < W + 20 and -30 < sy < H + 30:
                    spr, em = sprites[tuple(c) in opened]
                    pos = (sx - spr.get_width() // 2, sy - dy)
                    items_.append((c[0] + c[1] + 1.0, spr, pos))
                    glow.append((em, pos, None, ADD))
        t = w.t
        boss = w.boss
        for i in idx:
            kd = int(kinds[i])
            right, left = art.enemies[kd]
            if kd == BOSS:
                frames = right if (p.x - h.pos[i, 0]) - (p.y - h.pos[i, 1]) >= 0 else left
                spr, em = frames[boss.frame if boss is not None else 0]
            else:
                vx, vy = h.vel[i]
                frames = right if vx - vy >= 0 else left
                spr, em = frames[int(h.phase[i]) % 4]
            rank = int(h.rank[i])
            if h.flash[i] > 0:
                spr = art.flash(spr)
            elif h.cold[i] > 0:                  # frosted by LN2
                spr = art.tinted(spr, (110, 200, 255))
            elif rank in (CHAMPION, RARE):
                spr = art.tinted(spr, RANK_COLS[rank])
            sw, shh = spr.get_size()
            pos = (int(ex[i]) - sw // 2, int(ey[i]) - shh + 2)
            items_.append((float(h.pos[i, 0] + h.pos[i, 1]), spr, pos))
            glow.append((em, pos, None, ADD))
        right, left = art.player
        for dc in w.decoys:
            sx, sy = self.to_screen(dc.x, dc.y)
            spr, em = (right if dc.right else left)[0]
            pos = (int(sx) - 8, int(sy) - 21)
            items_.append((dc.x + dc.y, art.tinted(spr, (60, 200, 255)), pos))
            glow.append((em, pos, None, ADD))
        if p.dead <= 0:
            right, left = art.players[p.cls]
            facing = p.right
            if p.cls == OC and p.channel:        # FAN SPIN: whirling, hammer out
                facing = int(t / 0.06) % 2 == 0
                f = 6
            elif p.cls == OC and p.swing_t > 0.07:
                f = 6
            else:
                f = 2 + int(p.anim) % 4 if p.walking else int(t * 2) % 2
            frames = right if facing else left
            spr, em = frames[f]
            if p.hurt > 0 and int(t * 30) % 2:
                spr = art.flash(spr)
            elif p.inv > 0.2 and int(t * 20) % 2:
                spr = art.tinted(spr, (80, 200, 255))
            ppos = (psx - 8, psy - 21)
            items_.append((pd, spr, ppos))
            glow.append((em, ppos, None, ADD))
        items_.sort(key=lambda e: e[0])
        s.blits([(e[1], e[2]) for e in items_], doreturn=False)
        t1 = time.perf_counter()

        self._light(cx, cy, ox, oy, idx)
        t2 = time.perf_counter()
        self._glow(glow, ox, oy)
        self._overlays(ox, oy, idx)
        t3 = time.perf_counter()
        self.timing = {"draw": t1 - t0, "light": t2 - t1, "glow": t3 - t2, "sprites": len(items_),
                       "onscreen": len(idx)}
        return s

    # ---------------------------------------------------------------- lighting
    def _light(self, cx, cy, ox, oy, idx):
        w = self.w
        d = w.d
        L = d.ambient.copy()
        t = w.t
        ex = w.explored
        for lt in d.lights:
            if not ex[lt.y, lt.x]:
                continue
            y0, y1, x0, x1 = lt.window
            L[y0:y1, x0:x1] += lt.arr * flicker(lt.kind, t, lt.phase)
        p = w.hero
        R = 8
        x0, y0 = max(0, int(p.x) - R), max(0, int(p.y) - R)
        x1, y1 = min(GW, int(p.x) + R + 1), min(GH, int(p.y) + R + 1)
        ys, xs = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        v = np.clip(1.0 - np.hypot(xs + 0.5 - p.x, ys + 0.5 - p.y) / R, 0, 1) ** 1.2 * 0.95
        v *= w.visible[y0:y1, x0:x1]
        L[y0:y1, x0:x1] += v[..., None] * np.array([0.8, 0.85, 1.0], np.float32)
        b = w.boss
        if b is not None and b.pressure is not None and self.adist is not None:
            out = self.adist > b.pressure
            L[out] = L[out] * np.array([1.0, 0.4, 0.35], np.float32) + np.array([0.25, 0.02, 0.02], np.float32)
        L *= w.fog[..., None]
        solid = self.solid
        for _ in range(2):                         # walls take the light of the floor in front of them
            nb = np.maximum(np.maximum(np.roll(L, 1, 0), np.roll(L, -1, 0)),
                            np.maximum(np.roll(L, 1, 1), np.roll(L, -1, 1)))
            L = np.where(solid, np.maximum(L, nb * 0.92), L)
        # sample the grid at the floor under each light-map pixel
        a = (self.qsx + cx) / HW
        bq = (self.qsy + cy) / HH
        fx = (a + bq) * 0.5 - 0.5
        fy = (bq - a) * 0.5 - 0.5
        x0 = np.clip(np.floor(fx).astype(np.int32), 0, GW - 2)
        y0 = np.clip(np.floor(fy).astype(np.int32), 0, GH - 2)
        tx = np.clip(fx - x0, 0, 1)[..., None]
        ty = np.clip(fy - y0, 0, 1)[..., None]
        top = L[y0, x0] * (1 - tx) + L[y0, x0 + 1] * tx
        bot = L[y0 + 1, x0] * (1 - tx) + L[y0 + 1, x0 + 1] * tx
        lm = top * (1 - ty) + bot * ty
        # moving lights straight onto the light map
        sp = self._splat
        for bo in w.bolts:
            sp(lm, bo.x, bo.y, 0, 2.0, np.minimum(bo.col, 1.0) * 0.6)
        sh = w.shots
        for i in range(min(sh.n, 24)):
            sp(lm, float(sh.pos[i, 0]), float(sh.pos[i, 1]), 0, 1.6, np.array([0.8, 0.2, 0.6], np.float32))
        for fl in w.flashes:
            sp(lm, fl[0], fl[1], 0, fl[2], np.array(fl[3], np.float32) * (fl[4] / fl[5]) * 1.4)
        for x0_, y0_, x1_, y1_, mult, col in w.beams:
            ln = math.hypot(x1_ - x0_, y1_ - y0_)
            k = max(1, int(ln / 1.3))
            c = np.minimum(np.array(col, np.float32), 1.2) * 0.4
            for j in range(k + 1):
                f = j / k
                sp(lm, x0_ + (x1_ - x0_) * f, y0_ + (y1_ - y0_) * f, 0, 1.6, c)
        for rg in w.rings:
            if rg.delay > 0 or rg.r < 0.3:
                continue
            c = np.minimum(np.array(rg.col, np.float32), 1.0) * (0.35 if rg.r < rg.rmax else 0.35 * rg.fade / 0.15)
            for j in range(8):
                a_ = j / 8 * 6.283
                sp(lm, rg.x + math.cos(a_) * rg.r, rg.y + math.sin(a_) * rg.r, 0, 1.6, c)
        for wl in w.wells:
            sp(lm, wl.x, wl.y, 0, 3.0 if wl.kind == "hole" else 2.0, np.array([0.5, 0.25, 0.9], np.float32))
        for f in w.fields:                        # the OVERCLOCKER: molten floor, swings, shockwaves, heat
            k = min(1.0, f.t / 0.6) * (0.85 + 0.15 * math.sin(t * 9 + f.x))
            sp(lm, f.x, f.y, 0, f.r * 2.2, np.array([0.75, 0.3, 0.08], np.float32) * k)
        for sw in w.swings:
            sp(lm, sw[0] + math.cos(sw[2]) * 1.0, sw[1] + math.sin(sw[2]) * 1.0, 0, 2.2,
               np.array([0.6, 0.35, 0.12], np.float32) * (sw[5] / sw[6]))
        for q in w.quakes:
            sp(lm, q.x, q.y, 0, 1.6, np.array([0.55, 0.3, 0.1], np.float32))
        if p.cls == OC and p.dead <= 0:
            if p.channel:
                sp(lm, p.x, p.y, 0, 4.0, np.array([0.35, 0.45, 0.6], np.float32))
            elif p.power > 40:
                sp(lm, p.x, p.y, 0, 2.4, np.array([0.5, 0.2, 0.05], np.float32) * ((p.power - 40) / 60))
        h = w.horde
        for i in idx:
            rank = int(h.rank[i])
            if rank in (CHAMPION, RARE):
                c = np.array(RANK_COLS[rank], np.float32) / 255 * 0.45
                sp(lm, float(h.pos[i, 0]), float(h.pos[i, 1]), 0, 1.4, c)
            elif int(h.kind[i]) == BOSS:
                sp(lm, float(h.pos[i, 0]), float(h.pos[i, 1]), 0, 3.0, np.array([0.6, 0.12, 0.1], np.float32))
        st = d.stairs
        if st is not None and ex[st[1], st[0]]:
            pulse = 0.8 + 0.2 * math.sin(t * 3)
            sp(lm, st[0] + 0.5, st[1] + 0.5, 0, 2.5, np.array([0.2, 0.55, 0.9], np.float32) * pulse)
        for dr in w.drops:
            if dr.kind == "orb":
                sp(lm, dr.x, dr.y, 0, 1.0, np.array([0.6, 0.1, 0.12], np.float32))
        if p.charge > 0:
            sp(lm, p.x, p.y, 0, 3.0, np.array([0.5, 0.8, 1.2], np.float32) * (1 - p.charge / max(p.charge0, 1e-3)))
        lm *= self.vignette
        if w.flash_screen > 0:
            lm += w.flash_screen * 1.2
        if p.dead > 0:
            lm *= np.array([1.0, 0.45, 0.4], np.float32)
        np.clip(lm, 0, 1, out=lm)
        pygame.surfarray.blit_array(self.lsurf, (lm * 255).astype(np.uint8).transpose(1, 0, 2))
        pygame.transform.smoothscale(self.lsurf, (W, H), self.lbig)
        self.base.blit(self.lbig, (0, 0), special_flags=MULT)

    def _splat(self, arr, x, y, z, radius, col):
        """Add a soft elliptical blob for a light `radius` tiles wide at world (x, y)."""
        sx = ((x - y) * HW + self.ox) / LQ
        sy = ((x + y) * HH + self.oy - z) / LQ
        rq = radius * 17.0 / LQ
        kern = self.art.kern
        kk = min(kern, key=lambda r: abs(r - rq))
        k = kern[kk]
        kh, kw = k.shape
        x0, y0 = int(sx) - kw // 2, int(sy) - kh // 2
        ax0, ay0 = max(0, x0), max(0, y0)
        ax1, ay1 = min(arr.shape[1], x0 + kw), min(arr.shape[0], y0 + kh)
        if ax0 >= ax1 or ay0 >= ay1:
            return
        arr[ay0:ay1, ax0:ax1] += k[ay0 - y0:ay1 - y0, ax0 - x0:ax1 - x0, None] * col

    # ---------------------------------------------------------------- glow
    def _beam(self, rarity):
        b = self.beam.get(rarity)
        if b is None:
            c = items.RARITY_COLS[rarity] if rarity >= 0 else (80, 190, 255)
            hgt = 60 if rarity in (items.GOLDEN, -1) else 34
            b = pygame.Surface((5, hgt))
            for y in range(hgt):
                f = (y / hgt) ** 1.5
                b.fill(tuple(int(v * f * 0.5) for v in c), (0, y, 5, 1))
                b.fill(tuple(int(v * f) for v in c), (2, y, 1, 1))
            self.beam[rarity] = b
        return b

    def _glow(self, glow, ox, oy):
        w, art = self.w, self.art
        s = self.base
        g = np.zeros((QH, QW, 3), np.float32)
        t = w.t
        sp = self._splat
        for bo in w.bolts:
            sx, sy = self.to_screen(bo.x, bo.y, 8)
            col = c255(bo.col)
            r = 3 if bo.big else 2
            glow.append((art.glow_dot(col, r), (int(sx) - r, int(sy) - r), None, ADD))
            tx, ty = sx - bo.vx * 0.7, sy - bo.vy * 0.35
            glow.append((art.glow_dot(col, 1), (int(tx) - 1, int(ty) - 1), None, ADD))
            sp(g, bo.x, bo.y, 8, 0.9 if not bo.big else 1.6, np.array(bo.col, np.float32) * 0.5)
        sh = w.shots
        for i in range(sh.n):
            sx, sy = self.to_screen(float(sh.pos[i, 0]), float(sh.pos[i, 1]), 9)
            if -4 < sx < W + 4 and -4 < sy < H + 4:
                glow.append((art.glow_dot((255, 80, 190), 2), (int(sx) - 2, int(sy) - 2), None, ADD))
        for dr in w.drops:
            if dr.kind == "item" and dr.item.rarity >= items.BINNED and dr.z <= 0:
                sx, sy = self.to_screen(dr.x, dr.y)
                if -10 < sx < W + 10 and -10 < sy < H + 70:
                    b = self._beam(dr.item.rarity)
                    glow.append((b, (int(sx) - 2, int(sy) - b.get_height()), None, ADD))
                    pulse = 0.6 + 0.4 * math.sin(t * 5 + dr.x)
                    sp(g, dr.x, dr.y, 10, 1.2, np.array(dr.item.color, np.float32) / 255 * pulse
                       * (1.0 if dr.item.rarity == items.GOLDEN else 0.5))
        st = w.d.stairs
        if st is not None and w.explored[st[1], st[0]]:
            sx, sy = self.to_screen(st[0] + 0.5, st[1] + 0.5)
            b = self._beam(-1)
            glow.append((b, (int(sx) - 2, int(sy) - b.get_height() + 2), None, ADD))
        for lt in w.d.lights:
            if w.visible[lt.y, lt.x]:
                col = np.array(lt.color, np.float32) * 0.45 * flicker(lt.kind, t, lt.phase)
                sp(g, lt.x + 0.5, lt.y + 0.5, 12, 0.8, col)
        p = w.hero
        if p.dead <= 0:
            sp(g, p.x, p.y, 20, 0.5, np.array([0.3, 0.7, 1.0], np.float32) * 0.5)
        for fl in w.flashes:
            sp(g, fl[0], fl[1], 6, fl[2] * 0.4, np.array(fl[3], np.float32) * (fl[4] / fl[5]))
        for x0, y0, x1, y1, mult, col in w.beams:
            ln = math.hypot(x1 - x0, y1 - y0)
            k = max(1, int(ln / 1.5))
            c = np.array(col, np.float32) * 0.3
            for j in range(k + 1):
                f = j / k
                sp(g, x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, 9, 0.7, c)
        # particles: a sharp pixel each, and a share of the bloom
        pt = w.parts
        n = pt.n
        on = None
        if n:
            P = pt.p[:n]
            sx = ((P[:, 0] - P[:, 1]) * HW + ox).astype(np.int32)
            sy = ((P[:, 0] + P[:, 1]) * HH + oy - P[:, 2]).astype(np.int32)
            on = (sx >= 0) & (sx < W) & (sy >= 0) & (sy < H)
            fade = (pt.life[:n] / pt.life0[:n])[:, None] ** 0.8
            col = pt.col[:n] * fade
            qs = (sy[on] // LQ) * QW + sx[on] // LQ
            cq = col[on] * 0.2
            for c in range(3):
                g[..., c] += np.bincount(qs, weights=cq[:, c], minlength=QW * QH).reshape(QH, QW)
        g = np.clip(g, 0, 1)
        pygame.surfarray.blit_array(self.gsurf, (g * 255).astype(np.uint8).transpose(1, 0, 2))
        pygame.transform.smoothscale(self.gsurf, (W, H), self.gbig)
        s.blit(self.gbig, (0, 0), special_flags=ADD)
        s.blits(glow, doreturn=False)
        if on is not None and on.any():
            px = pygame.surfarray.pixels3d(s)
            xs, ys = sx[on], sy[on]
            add = np.minimum(col[on] * 255, 255).astype(np.int16)
            cur = px[xs, ys].astype(np.int16) + add
            px[xs, ys] = np.minimum(cur, 255).astype(np.uint8)
            del px

    # ---------------------------------------------------------------- telegraphs, beams, rings, numbers
    def _disc(self, x, y, r, col, fill):
        d = self.art.disc(r, col, fill)
        sx, sy = self.to_screen(x, y)
        self.base.blit(d, (int(sx) - d.get_width() // 2, int(sy) - d.get_height() // 2), special_flags=ADD)

    def _poly(self, pts, fill, edge):
        """A flat shape on the floor (world points), added on top."""
        sp = [self.to_screen(x, y) for x, y in pts]
        xs, ys = [q[0] for q in sp], [q[1] for q in sp]
        x0, y0 = int(min(xs)) - 1, int(min(ys)) - 1
        wd, ht = int(max(xs)) - x0 + 2, int(max(ys)) - y0 + 2
        if wd <= 0 or ht <= 0 or wd > 2 * W or ht > 2 * H:
            return
        tmp = pygame.Surface((wd, ht))
        loc = [(q[0] - x0, q[1] - y0) for q in sp]
        pygame.draw.polygon(tmp, fill, loc)
        pygame.draw.polygon(tmp, edge, loc, 1)
        self.base.blit(tmp, (x0, y0), special_flags=ADD)

    def _swing(self, x, y, ang, half, reach, ttl, ttl0, heat):
        """A HAMMER swing: a bright band sweeping across the arc, fading out."""
        prog = 1 - ttl / ttl0
        k = min(1.0, ttl / ttl0 * 1.6)
        a0 = ang - half
        a1 = a0 + 2 * half * min(1.0, 0.35 + prog * 1.6)
        steps = 12 if half > 2 else 7
        outer = [(x + math.cos(a0 + (a1 - a0) * j / steps) * reach, y + math.sin(a0 + (a1 - a0) * j / steps) * reach)
                 for j in range(steps + 1)]
        r2 = reach * 0.45
        inner = [(x + math.cos(a1 - (a1 - a0) * j / steps) * r2, y + math.sin(a1 - (a1 - a0) * j / steps) * r2)
                 for j in range(steps + 1)]
        hot = min(1.0, heat - 1.0) if heat > 1.0 else 0.0
        self._poly(outer + inner, (int(90 * k), int((42 - 24 * hot) * k), int(12 * k)),
                   (int(230 * k), int((150 - 80 * hot) * k), int((70 - 50 * hot) * k)))

    def _spin(self, p):
        """FAN SPIN: blades whirling round the hero."""
        s = self.base
        reach = 2.6 if p.variant["trace"] == 3 else 1.9
        cx, cy = self.to_screen(p.x, p.y, 8)
        rx = reach * ISO
        pygame.draw.ellipse(s, (40, 60, 90), (cx - rx, cy - rx / 2, 2 * rx, rx), 1)
        for j in range(3):
            a = p.spin_a + j * 2.094
            ex, ey = self.to_screen(p.x + math.cos(a) * reach, p.y + math.sin(a) * reach, 8)
            mx, my = self.to_screen(p.x + math.cos(a - 0.35) * reach * 0.8, p.y + math.sin(a - 0.35) * reach * 0.8, 8)
            pygame.draw.line(s, (70, 100, 150), (cx, cy), (mx, my), 2)
            pygame.draw.line(s, (170, 210, 255), (cx, cy), (ex, ey), 2)
            pygame.draw.line(s, (255, 255, 255), (cx, cy), (ex, ey), 1)

    def _overlays(self, ox, oy, idx):
        w, s = self.w, self.base
        t = w.t
        for hz in w.hazards:
            if hz.kind == "pool":
                k = 0.6 + 0.4 * math.sin(t * 4 + hz.x)
                grow = 1.0 if hz.delay <= 0 else 1 - hz.delay / hz.delay0
                self._disc(hz.x, hz.y, hz.r * grow, (int(80 * k), int(200 * k), int(70 * k)), True)
            else:
                prog = 1 - hz.delay / hz.delay0
                col = (255, 60, 50) if hz.kind == "sigkill" else (255, 150, 50)
                self._disc(hz.x, hz.y, hz.r, col, False)
                self._disc(hz.x, hz.y, max(0.1, hz.r * prog), tuple(c // 2 for c in col), True)
                if hz.kind == "sigkill":
                    sx, sy = self.to_screen(hz.x, hz.y)
                    pygame.draw.line(s, col, (sx - 4, sy - 2), (sx + 4, sy + 2))
                    pygame.draw.line(s, col, (sx - 4, sy + 2), (sx + 4, sy - 2))
        h = w.horde
        for i in idx:
            if h.shield[i] > 0:
                self._disc(float(h.pos[i, 0]), float(h.pos[i, 1]), float(h.rad[i]) + 0.3, (255, 140, 40), False)
        b = w.boss
        if b is not None and not b.dead:
            cone = reap_cone(b)
            if cone:
                x, y, ang, arc, rng = cone
                pts = [(x, y)] + [(x + math.cos(ang + (k / 10 - 0.5) * 2 * arc) * rng,
                                   y + math.sin(ang + (k / 10 - 0.5) * 2 * arc) * rng) for k in range(11)]
                k = 1 - b.t / 0.6
                self._poly(pts, (int(60 + 80 * k), 8, 8), (255, 60, 40))
            if b.lane is not None:
                x0, y0, x1, y1 = b.lane
                dx, dy = x1 - x0, y1 - y0
                m = math.hypot(dx, dy) or 1
                nx, ny = -dy / m * 0.75, dx / m * 0.75
                fill = (90, 12, 10) if b.state == "lane" else (40, 6, 5)
                self._poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], fill,
                           (255, 70, 50))
            if b.pressure is not None:
                cx, cy, _ = w.d.arena
                rx = b.pressure * ISO
                sx, sy = self.to_screen(cx, cy)
                k = int(150 + 100 * (0.5 + 0.5 * math.sin(t * 6)))
                pygame.draw.ellipse(s, (k, 40, 30), (sx - rx, sy - rx / 2, 2 * rx, rx), 2)
            for x0, y0, x1, y1 in b.scythes:
                a, c = self.to_screen(x0, y0, 10), self.to_screen(x1, y1, 10)
                pygame.draw.line(s, (200, 30, 20), a, c, 4)
                pygame.draw.line(s, (255, 170, 150), a, c, 1)
        for f in w.fields:
            k = min(1.0, f.t / 0.6) * (0.75 + 0.25 * math.sin(t * 7 + f.y))
            self._disc(f.x, f.y, f.r, (int(60 * k), int(16 * k), int(3 * k)), True)
            self._disc(f.x, f.y, f.r * 0.62, (int(80 * k), int(30 * k), int(6 * k)), True)
            self._disc(f.x, f.y, f.r * 0.3, (int(70 * k), int(36 * k), int(10 * k)), True)
        for sw in w.swings:
            self._swing(*sw)
        p = w.hero
        if p.cls == OC and p.channel and p.dead <= 0:
            self._spin(p)
        for wl in w.wells:
            sx, sy = self.to_screen(wl.x, wl.y)
            r = (1.0 if wl.kind == "hole" else 0.6) * (0.8 + 0.2 * math.sin(t * 20))
            rx = r * ISO
            pygame.draw.ellipse(s, (10, 0, 20), (sx - rx, sy - rx / 2, 2 * rx, rx))
            pygame.draw.ellipse(s, (180, 110, 255), (sx - rx, sy - rx / 2, 2 * rx, rx), 1)
        for rg in w.rings:
            if rg.delay > 0 or rg.r < 0.2:
                continue
            k = 1.0 if rg.r < rg.rmax else rg.fade / 0.15
            rx = rg.r * ISO
            sx, sy = self.to_screen(rg.x, rg.y, 4)
            pygame.draw.ellipse(s, c255(rg.col, 190 * k), (sx - rx, sy - rx / 2, 2 * rx, rx), rg.width)
            if rx > 6:
                pygame.draw.ellipse(s, c255(rg.col, 90 * k), (sx - rx + 3, sy - rx / 2 + 2, 2 * rx - 6, rx - 4), 1)
        for x0, y0, x1, y1, mult, col in w.beams:
            a, c = self.to_screen(x0, y0, 9), self.to_screen(x1, y1, 9)
            wd = 3 if mult < 1.5 else 4
            pygame.draw.line(s, c255(col, 150), a, c, wd)
            pygame.draw.line(s, c255(col, 255), a, c, 1)
            jit = w.rnd.uniform(-1, 1)
            pygame.draw.line(s, (255, 255, 255), (a[0], a[1] + jit), (c[0], c[1] + jit), 1)
        for x0, y0, x1, y1, ttl in w.arcs:
            a, c = self.to_screen(x0, y0, 12), self.to_screen(x1, y1, 10)
            pts = [a]
            for j in range(1, 5):
                f = j / 5
                pts.append((a[0] + (c[0] - a[0]) * f + w.rnd.uniform(-4, 4), a[1] + (c[1] - a[1]) * f
                            + w.rnd.uniform(-4, 4)))
            pts.append(c)
            pygame.draw.lines(s, (120, 200, 255), False, pts, 2)
            pygame.draw.lines(s, (240, 250, 255), False, pts, 1)
        # the nearest item's name
        best, bd = None, 2.2
        for dr in w.drops:
            if dr.kind == "item" and dr.z <= 0:
                d = math.hypot(dr.x - p.x, dr.y - p.y)
                if d < bd:
                    best, bd = dr, d
        if best is not None:
            from overclock import font
            sx, sy = self.to_screen(best.x, best.y, 12)
            font.draw(s, best.item.name, int(sx), int(sy) - 6, best.item.color, align="center", font="tiny")
        for x, y, z, v, col, ttl in w.numbers:
            sx, sy = self.to_screen(x, y, z)
            digits.draw(s, int(sx), int(sy), v, col if ttl > 0.25 else tuple(int(c * ttl * 4) for c in col))
