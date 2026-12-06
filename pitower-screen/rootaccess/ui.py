"""Everything drawn flat on top of the world: the HUD (life and power globes, the skill bar, experience,
the minimap, the elite or boss bar, messages and prompts), the GEAR and SKILLS screens, the pause menu,
the title screen, and SEGMENTATION FAULT when you die. Sized for the case's 240x320 portrait screen."""
import math

import numpy as np
import pygame

from overclock import font
from . import items, skills as ray_skills, skills_oc
from .classes import INFO, OC
from .const import AREA, GH, GW, H, PAGES, RANK_COLS, RING_NAMES, W
from .hero import ORDER

SKILL_COLS = {"photon": (90, 200, 255), "nova": (200, 120, 255), "blink": (90, 235, 255), "trace": (255, 235, 190),
              "super": (255, 210, 120), "potion": (110, 255, 170)}
BUTTONS = {"photon": "R1", "nova": "L1", "blink": "L2", "trace": "R2", "super": "tri", "potion": "sq"}
DIM = (110, 116, 134)
TEXT = (226, 230, 240)
GOLD = (255, 205, 90)


class Digits:
    """Damage numbers from the tiny font, cached per character and colour."""

    def __init__(self):
        self.cache = {}

    def draw(self, surf, x, y, v, col):
        if v < 1:
            v = 1
        if v < 1000:
            text = str(int(round(v)))
        elif v < 10000:
            text = "%.1fK" % (v / 1000)
        elif v < 1e6:
            text = "%dK" % (v / 1000)
        else:
            text = "%.1fM" % (v / 1e6)
        col = tuple(min(255, (c // 24) * 24 + 12) for c in col)
        x -= len(text) * 2
        for ch in text:
            key = (ch, col)
            g = self.cache.get(key)
            if g is None:
                g = font.render(ch, col, 1, (0, 0, 0), "tiny")
                if len(self.cache) > 800:
                    self.cache.clear()
                self.cache[key] = g
            surf.blit(g, (x - 1, y - 1))
            x += 4


digits = Digits()


def text(s, t, x, y, col=TEXT, align="left", big=False, scale=1):
    return font.draw(s, t, x, y, col, scale=scale, align=align, font="big" if big else "tiny")


def panel(s, rect, edge=(70, 80, 110), fill=(10, 12, 20)):
    pygame.draw.rect(s, fill, rect)
    pygame.draw.rect(s, edge, rect, 1)


def dim(s, k=90):
    d = pygame.Surface(s.get_size())
    d.fill((k, k, k + 14))
    s.blit(d, (0, 0), special_flags=pygame.BLEND_MULT)


def button(s, x, y, name):
    """A PlayStation-style button glyph centred on x, y. Returns its width."""
    if name in ("act", "back", "sq", "tri"):
        pygame.draw.circle(s, (24, 26, 36), (x, y), 5)
        pygame.draw.circle(s, (80, 86, 110), (x, y), 5, 1)
        if name == "act":
            pygame.draw.line(s, (130, 170, 255), (x - 2, y - 2), (x + 2, y + 2))
            pygame.draw.line(s, (130, 170, 255), (x - 2, y + 2), (x + 2, y - 2))
        elif name == "back":
            pygame.draw.circle(s, (255, 110, 110), (x, y), 2, 1)
        elif name == "sq":
            pygame.draw.rect(s, (255, 140, 220), (x - 2, y - 2, 5, 5), 1)
        else:
            pygame.draw.polygon(s, (110, 240, 170), [(x, y - 3), (x + 3, y + 2), (x - 3, y + 2)], 1)
        return 11
    t = name.upper()
    wd = len(t) * 4 + 3
    pygame.draw.rect(s, (24, 26, 36), (x - wd // 2, y - 4, wd, 9))
    pygame.draw.rect(s, (80, 86, 110), (x - wd // 2, y - 4, wd, 9), 1)
    text(s, t, x, y - 2, (210, 220, 240), align="center")
    return wd


def hint_row(s, y, pairs):
    """A row of 'glyph label' hints centred across the screen."""
    widths = []
    for b, label in pairs:
        widths.append((11 if b in ("act", "back", "sq", "tri") else len(b) * 4 + 3) + 3 + len(label) * 4 + 8)
    x = (W - sum(widths) + 8) // 2
    for (b, label), wd in zip(pairs, widths):
        bw = 11 if b in ("act", "back", "sq", "tri") else len(b) * 4 + 3
        button(s, x + bw // 2, y + 2, b)
        text(s, label, x + bw + 3, y, DIM)
        x += wd


# ---------------------------------------------------------------- skill icons
_icons = {}


def skill_icon(skill, col, cls=None):
    key = (skill, col, cls)
    ic = _icons.get(key)
    if ic is None:
        ic = pygame.Surface((11, 9))
        ic.set_colorkey((0, 0, 0))
        dark = tuple(c // 2 for c in col)
        if cls == OC and skill == "photon":          # HAMMER
            pygame.draw.line(ic, dark, (2, 8), (6, 3))
            pygame.draw.rect(ic, col, (5, 0, 5, 4))
        elif cls == OC and skill == "nova":          # THERMAL SPIKE
            pygame.draw.line(ic, col, (5, 0), (5, 6))
            pygame.draw.line(ic, col, (4, 5), (6, 5))
            pygame.draw.line(ic, dark, (0, 8), (10, 8))
            for xx in (1, 3, 7, 9):
                ic.set_at((xx, 6 + (xx % 3 == 0)), col)
        elif cls == OC and skill == "blink":         # BOOST
            for yy, x0 in ((2, 3), (4, 0), (6, 3)):
                pygame.draw.line(ic, dark if yy != 4 else col, (x0, yy), (6, yy))
            pygame.draw.polygon(ic, col, [(6, 1), (10, 4), (6, 7)])
        elif cls == OC and skill == "trace":         # FAN SPIN
            for a in range(3):
                ang = a / 3 * 6.283
                pygame.draw.line(ic, col, (5, 4), (5 + round(math.cos(ang) * 4.5), 4 + round(math.sin(ang) * 3.5)))
                ic.set_at((5 + round(math.cos(ang + 0.6) * 4), 4 + round(math.sin(ang + 0.6) * 3)), dark)
            ic.set_at((5, 4), (255, 255, 255))
        elif cls == OC and skill == "super":         # LN2: a snowflake
            for a in range(3):
                ang = a / 3 * 3.1416
                dx, dy = round(math.cos(ang) * 4), round(math.sin(ang) * 4)
                pygame.draw.line(ic, col, (5 - dx, 4 - dy), (5 + dx, 4 + dy))
            ic.set_at((5, 4), (255, 255, 255))
        elif skill == "photon":
            pygame.draw.line(ic, tuple(c // 2 for c in col), (1, 6), (6, 3))
            pygame.draw.circle(ic, col, (8, 3), 2)
        elif skill == "nova":
            pygame.draw.ellipse(ic, col, (1, 1, 9, 7), 1)
            ic.set_at((5, 4), col)
        elif skill == "blink":
            pygame.draw.line(ic, col, (1, 4), (8, 4))
            pygame.draw.line(ic, col, (6, 2), (8, 4))
            pygame.draw.line(ic, col, (6, 6), (8, 4))
            ic.set_at((1, 2), col)
            ic.set_at((2, 6), col)
        elif skill == "trace":
            pygame.draw.lines(ic, col, False, [(0, 7), (4, 1), (7, 6), (10, 2)])
        elif skill == "super":
            for a in range(8):
                ang = a / 8 * 6.283
                pygame.draw.line(ic, col, (5, 4), (5 + round(math.cos(ang) * 4), 4 + round(math.sin(ang) * 3.5)))
        else:
            pygame.draw.polygon(ic, col, [(5, 0), (8, 5), (5, 8), (2, 5)])
            ic.set_at((4, 4), (255, 255, 255))
        _icons[key] = ic
    return ic


# ---------------------------------------------------------------- the HUD
class Minimap:
    MW, MH = 80, 40
    K = 1.6                       # tiles per pixel across

    def __init__(self, world):
        self.w = world
        u, v = np.meshgrid(np.arange(self.MW), np.arange(self.MH))
        a = (u - self.MW / 2 + 0.5) * self.K / 2
        b = (v + 0.5) * self.K
        I = np.floor(b + a).astype(np.int32)
        J = np.floor(b - a).astype(np.int32)
        self.valid = (I >= 0) & (I < GW) & (J >= 0) & (J < GH)
        self.I, self.J = np.clip(I, 0, GW - 1), np.clip(J, 0, GH - 1)
        self.surf = pygame.Surface((self.MW, self.MH))
        self.surf.set_colorkey((0, 0, 0))
        self.seen = -1
        g = world.d.grid
        self.kind = np.where(g == 0, 1, np.where(g == 1, 2, 0)).astype(np.int8)
        self.pal = np.array([[0, 0, 0], [44, 54, 80], [120, 134, 175]], np.uint8)

    def pos(self, x, y):
        return self.MW / 2 + (x - y) / self.K, (x + y) / (2 * self.K)

    def draw(self, s, x0, y0, t):
        w = self.w
        if self.seen != w.explored_n:
            self.seen = w.explored_n
            st = np.where(w.explored, self.kind, 0)[self.J, self.I]
            st[~self.valid] = 0
            pygame.surfarray.blit_array(self.surf, self.pal[st].transpose(1, 0, 2))
        s.blit(self.surf, (x0, y0))
        ex = w.explored

        def dot(x, y, col, r=0):
            u, v = self.pos(x, y)
            if r:
                pygame.draw.circle(s, col, (int(x0 + u), int(y0 + v)), r)
            else:
                s.set_at((int(x0 + u), int(y0 + v)), col)
        for c in w.d.chests:
            if ex[c[1], c[0]] and tuple(c) not in w.opened:
                dot(c[0] + 0.5, c[1] + 0.5, (90, 220, 255))
        for c in w.d.shrines:
            if ex[c[1], c[0]] and tuple(c) not in w.used:
                dot(c[0] + 0.5, c[1] + 0.5, (110, 255, 150))
        st = w.d.stairs
        if st is not None and ex[st[1], st[0]] and int(t * 3) % 2:
            dot(st[0] + 0.5, st[1] + 0.5, (120, 220, 255), 1)
        h = w.horde
        n = h.n
        if n:
            el = np.nonzero((h.rank[:n] > 0) & ex[h.pos[:n, 1].astype(np.int32), h.pos[:n, 0].astype(np.int32)])[0]
            for i in el[:12]:
                dot(float(h.pos[i, 0]), float(h.pos[i, 1]), RANK_COLS[int(h.rank[i])])
        dot(w.hero.x, w.hero.y, (255, 255, 255), 1)


def _globe(s, x, y, r, frac, col, label=None):
    pygame.draw.circle(s, (8, 8, 14), (x, y), r + 2)
    pygame.draw.circle(s, (70, 70, 90), (x, y), r + 2, 1)
    frac = max(0.0, min(1.0, frac))
    top = y + r - int(2 * r * frac)
    s.set_clip(pygame.Rect(x - r, top, 2 * r + 1, y + r - top + 1))
    pygame.draw.circle(s, col, (x, y), r)
    pygame.draw.circle(s, tuple(min(255, c + 60) for c in col), (x - r // 3, y - r // 3), r // 3)
    s.set_clip(None)
    if 0 < frac < 1:
        pygame.draw.line(s, tuple(min(255, c + 90) for c in col), (x - r + 2, top), (x + r - 2, top))
    pygame.draw.line(s, (255, 255, 255), (x - r // 2, y - r + 3), (x - r // 4, y - r + 2))
    if label:
        text(s, label, x, y - 2, (255, 255, 255), align="center")


def hud(s, g):
    w = g.world
    p = w.hero
    t = w.t
    # low life: the edges pulse red
    frac = p.hp / p.life_max
    if frac < 0.3 and p.dead <= 0:
        k = (0.3 - frac) / 0.3 * (0.6 + 0.4 * math.sin(t * 8))
        s.blit(g.red_edge(int(k * 8)), (0, 0), special_flags=pygame.BLEND_ADD)
    _globe(s, 20, H - 20, 16, frac, (200, 28, 40), str(int(max(0, p.hp))) if p.hp < p.life_max else None)
    _globe(s, W - 20, H - 20, 16, p.power / 100, p.info["res_col"], str(int(p.power)))
    # skill bar
    x0, y0 = 42, H - 26
    for k, sk in enumerate(ORDER + ["potion"]):
        x = x0 + k * 26
        col = p.info["skill_cols"].get(sk) or SKILL_COLS[sk]
        if sk != "potion" and not p.unlocked(sk):
            panel(s, (x, y0, 24, 20), (40, 42, 54), (12, 12, 18))
            text(s, "L%d" % p.skills[sk][2][0][1], x + 12, y0 + 8, (80, 84, 100), align="center")
            continue
        ready, left = (skills_oc if p.cls == OC else ray_skills).ready(p, sk)
        active = (sk == "trace" and p.channel) or (sk == "super" and p.charge > 0)
        edge = (255, 255, 255) if active else (col if ready else (50, 56, 74))
        panel(s, (x, y0, 24, 20), edge, (14, 16, 26))
        if left > 0:
            hh = int(18 * min(1.0, left))
            pygame.draw.rect(s, (36, 40, 60), (x + 1, y0 + 19 - hh, 22, hh))
        s.blit(skill_icon(sk, col if ready else (90, 96, 120), p.cls), (x + 7, y0 + 2))
        b = BUTTONS[sk]
        if b in ("sq", "tri"):
            button(s, x + 12, y0 + 14, b)
        else:
            text(s, b, x + 12, y0 + 12, (200, 210, 230) if ready else (90, 96, 120), align="center")
        if sk == "blink" and p.blink_max > 1:
            for c in range(p.blink_max):
                s.set_at((x + 2 + c * 2, y0 + 2), col if c < p.blink_charges else (50, 56, 74))
    # experience
    pygame.draw.rect(s, (20, 18, 10), (x0, H - 4, 154, 3))
    need = items.xp_to_next(p.level)
    if p.level < items.MAX_LEVEL:
        pygame.draw.rect(s, (230, 180, 60), (x0, H - 4, int(154 * min(1.0, p.xp / need)), 3))
    else:
        pygame.draw.rect(s, (140, 120, 80), (x0, H - 4, 154, 3))
    text(s, "L%d" % p.level, x0, y0 - 8, GOLD)
    # buffs
    y = H - 46
    from .world import PATCHES
    for key, left in p.buffs.items():
        name, _, col = PATCHES[key]
        text(s, "%s %d" % (name.split(": ")[1], left + 0.99), 3, y, col)
        y -= 7
    # where we are
    if w.arena:
        where = "OOM KILLER  R%d" % w.ring
    else:
        where = "%s %d/%d  R%d" % (AREA, w.page, PAGES, w.ring)
    text(s, where, 3, 3, (170, 190, 230))
    text(s, "%d BYTES" % p.bytes, 3, 11, GOLD)
    g.minimap.draw(s, W - 82, 2, t)
    # the elite or boss being fought
    i = w.focus()
    if i >= 0:
        h = w.horde
        boss = w.boss is not None and h.kind[i] == 4
        if boss:
            name, powers, col = "THE OOM KILLER", ["PHASE %d" % w.boss.phase], (255, 80, 70)
        else:
            info = w.packs.get(int(h.pack[i])) or {}
            name = info.get("name", "ELITE")
            powers = info.get("powers", []) if int(h.rank[i]) != 3 else ["MINION"]
            col = RANK_COLS[int(h.rank[i])] or (255, 255, 255)
        f = float(h.hp[i] / h.hpmax[i])
        y = 46
        text(s, name, W // 2, y, col, align="center", big=boss)
        y += 9 if boss else 7
        bw = 200 if boss else 150
        bx = (W - bw) // 2
        pygame.draw.rect(s, (30, 8, 10), (bx, y, bw, 5 if boss else 4))
        pygame.draw.rect(s, (220, 40, 40) if boss else col, (bx, y, int(bw * max(0.0, f)), 5 if boss else 4))
        pygame.draw.rect(s, (90, 90, 110), (bx - 1, y - 1, bw + 2, (5 if boss else 4) + 2), 1)
        if boss:
            for m in (0.5, 0.25):
                pygame.draw.line(s, (255, 255, 255), (bx + int(bw * m), y), (bx + int(bw * m), y + 4))
        if powers:
            text(s, "  ".join(powers), W // 2, y + 7, (200, 170, 140), align="center")
    # messages
    y = 72
    for tx, col, ttl, big in w.toasts:
        c = col if ttl > 0.5 else tuple(int(v * ttl * 2) for v in col)
        text(s, tx, W // 2, y, c, align="center", big=big)
        y += 10 if big else 8
    # what Cross would do here
    tgt = w.interact_target()
    if tgt and p.dead <= 0:
        kind = tgt[0]
        if kind == "down":
            if w.arena:
                label = "DESCEND TO RING %d" % max(0, w.ring - 1)
            elif w.page >= PAGES:
                label = "ENTER THE OOM KILLER'S LAIR"
            else:
                label = "DESCEND TO PAGE %d" % (w.page + 1)
        else:
            label = {"cache": "OPEN CACHE", "patch": "APPLY PATCH"}[kind]
        wd = len(label) * 4 + 16
        x = (W - wd) // 2
        panel(s, (x - 3, H - 46, wd + 6, 12), (90, 110, 150), (10, 12, 20))
        button(s, x + 5, H - 40, "act")
        text(s, label, x + 13, H - 42, TEXT)
    if g.show_stats and g.stats_line:
        text(s, g.stats_line, 3, 20, (160, 255, 170))


# ---------------------------------------------------------------- GEAR and SKILLS
def _tabs(s, g, which):
    panel(s, (0, 0, W, H), (60, 70, 100), (8, 9, 16))
    for k, (name, key) in enumerate((("GEAR", "gear"), ("SKILLS", "skills"))):
        x = 6 + k * 56
        on = key == which
        panel(s, (x, 3, 52, 13), (120, 160, 255) if on else (50, 56, 80), (20, 26, 46) if on else (10, 12, 20))
        text(s, name, x + 26, 6, TEXT if on else DIM, align="center", big=True)
    button(s, 124, 9, "L1")
    button(s, 140, 9, "R1")
    p = g.hero
    text(s, "L%d %s" % (p.level, p.info["name"]), W - 4, 3, GOLD, align="right")
    text(s, "%d BYTES" % p.bytes, W - 4, 10, GOLD, align="right")


def gear(s, g):
    p = g.hero
    _tabs(s, g, "gear")
    area, idx = g.inv_cur
    # equipped
    for k, slot in enumerate(items.SLOTS):
        x, y = 4 + k * 39, 21
        it = p.gear[slot]
        sel = area == "gear" and idx == k
        panel(s, (x, y, 36, 31), (255, 255, 255) if sel else (it.color if it else (40, 44, 60)), (16, 18, 28))
        text(s, p.info["focus"] if slot == "FOCUS" else slot, x + 18, y + 2, DIM, align="center")
        if it:
            s.blit(g.art.icon(it), (x + 10, y + 11))
    st = p.st
    text(s, "DPS %d   LIFE %d   SHIELD %d%%" % (items.dps(st), st["life"],
                                                  100 * items.damage_reduction(st, p.level)), W // 2, 56, TEXT,
         align="center")
    # the bag
    for k in range(20):
        c, r = k % 5, k // 5
        x, y = 5 + c * 46, 66 + r * 30
        it = p.bag[k]
        sel = area == "bag" and idx == k
        panel(s, (x, y, 44, 28), (255, 255, 255) if sel else (it.color if it else (36, 40, 54)), (14, 16, 24))
        if it:
            s.blit(g.art.icon(it), (x + 14, y + 6))
            if p.score(it) > 0.02:
                pygame.draw.polygon(s, (90, 255, 120), [(x + 38, y + 4), (x + 41, y + 8), (x + 35, y + 8)])
            if it.legend:
                s.set_at((x + 3, y + 3), (255, 150, 40))
                s.set_at((x + 4, y + 3), (255, 150, 40))
    # the tooltip
    it = p.gear[items.SLOTS[idx]] if area == "gear" else p.bag[idx]
    y = 190
    panel(s, (3, y, W - 6, 112), (60, 70, 100), (12, 14, 22))
    if it is None:
        text(s, "EMPTY", W // 2, y + 50, DIM, align="center", big=True)
    else:
        text(s, it.name, 8, y + 4, it.color, big=True)
        yy = y + 14
        for line, col in it.lines(p.cls):
            if col is None:
                yy += 2
                continue
            text(s, line, 8, yy, col)
            yy += 7
        if area == "bag":
            d, tg = p.compare(it)
            yy = y + 103
            text(s, "DPS %+.1f%%" % (d * 100), 8, yy, (90, 255, 120) if d >= 0 else (255, 100, 90))
            text(s, "TOUGHNESS %+.1f%%" % (tg * 100), 80, yy, (90, 255, 120) if tg >= 0 else (255, 100, 90))
            text(s, "%d B" % it.value(), W - 8, yy, GOLD, align="right")
        else:
            text(s, "EQUIPPED", W - 8, y + 103, DIM, align="right")
    if area == "bag":
        hint_row(s, 307, (("act", "EQUIP"), ("sq", "SALVAGE"), ("tri", "SALVAGE JUNK"), ("back", "CLOSE")))
    else:
        hint_row(s, 307, (("act", "TAKE OFF"), ("back", "CLOSE")))


def skills(s, g):
    p = g.hero
    _tabs(s, g, "skills")
    y = 22
    for k, sk in enumerate(ORDER):
        name, btn, vs = p.skills[sk]
        sel = g.sk_cur == k
        rect = (3, y, W - 6, 55)
        col = p.info["skill_cols"][sk]
        panel(s, rect, (255, 255, 255) if sel else (50, 56, 80), (16, 18, 28) if sel else (11, 12, 20))
        s.blit(skill_icon(sk, col, p.cls), (8, y + 4))
        b = BUTTONS[sk]
        if b in ("sq", "tri"):
            button(s, 28, y + 8, b)
        else:
            text(s, b, 28, y + 6, DIM, align="center")
        if not p.unlocked(sk):
            text(s, name, 40, y + 4, (100, 104, 120), big=True)
            text(s, "UNLOCKS AT LEVEL %d" % vs[0][1], 40, y + 16, DIM)
        else:
            v = p.variant[sk]
            vname, _, desc = vs[v]
            text(s, vname, 40, y + 4, col, big=True)
            if vname != name:
                text(s, "(%s)" % name, 42 + len(vname) * 6, y + 5, DIM)
            for j, line in enumerate(items.wrap(desc, 56)[:3]):
                text(s, line, 8, y + 18 + j * 7, TEXT)
            # which variants there are: lit if unlocked, the chosen one boxed, spread to fit the panel
            labels = [vn if p.level >= lvl else "L%d %s" % (lvl, vn) for vn, lvl, _ in vs]
            used = sum(len(t) * 4 - 1 for t in labels)
            gap = max(4, min(22, (W - 18 - used) // max(1, len(labels) - 1)))
            x = 9
            yy = y + 43
            for j, ((vn, lvl, _), lab) in enumerate(zip(vs, labels)):
                wd = len(lab) * 4 - 1
                if j == v:
                    pygame.draw.rect(s, col, (x - 3, yy - 2, wd + 6, 10), 1)
                text(s, lab, x, yy, col if p.level >= lvl else (80, 84, 100))
                x += wd + gap
            if sel and len(p.variants(sk)) > 1:
                text(s, "<", W - 22, y + 5, TEXT, big=True)
                text(s, ">", W - 12, y + 5, TEXT, big=True)
        y += 57
    hint_row(s, 309, (("left", "CHANGE"), ("back", "CLOSE")))


# ---------------------------------------------------------------- menus
def menu(s, title, entries, cur, y=110, sub=None, col=(120, 230, 255)):
    text(s, title, W // 2, y, col, align="center", big=True, scale=2)
    y += 22
    if sub:
        text(s, sub, W // 2, y, DIM, align="center")
        y += 10
    y += 6
    for k, e in enumerate(entries):
        on = k == cur
        if on:
            pygame.draw.rect(s, (24, 34, 60), (30, y - 3, W - 60, 13))
            pygame.draw.rect(s, (100, 150, 255), (30, y - 3, W - 60, 13), 1)
        text(s, e, W // 2, y, (255, 255, 255) if on else DIM, align="center", big=True)
        y += 16
    return y


def pause(s, g):
    dim(s, 80)
    w = g.world
    where = "THE OOM KILLER'S LAIR" if w.arena else "%s  PAGE %d OF %d" % (AREA, w.page, PAGES)
    menu(s, "PAUSED", ["RESUME", "GEAR", "SKILLS", "SAVE AND QUIT"], g.pause_cur, 96,
         "RING %d %s   %s" % (w.ring, RING_NAMES[w.ring], where))
    hint_row(s, 206, (("act", "OK"), ("back", "RESUME")))


def death(s, g):
    dim(s, 120)
    k = min(1.0, g.world.hero.dead / 1.5)
    col = (int(255 * k), int(60 * k), int(50 * k))
    text(s, "SEGMENTATION", W // 2, 108, col, align="center", big=True, scale=2)
    text(s, "FAULT", W // 2, 128, col, align="center", big=True, scale=2)
    text(s, "(CORE DUMPED)", W // 2, 150, DIM, align="center")
    if g.world.hero.dead > 1.5:
        hint_row(s, 190, (("act", "REBOOT AT THE START OF THIS PAGE"),))


def title(s, g):
    dim(s, 100)
    t = g.t
    glow = int(200 + 55 * math.sin(t * 2))
    text(s, "OVERCLOCK", W // 2, 40, (glow, glow, 255), align="center", big=True)
    text(s, "ROOT", W // 2, 56, (90, 220, 255), align="center", big=True, scale=3)
    text(s, "ACCESS", W // 2, 82, (90, 220, 255), align="center", big=True, scale=3)
    text(s, "AN OVERCLOCK DUNGEON CRAWL", W // 2, 110, DIM, align="center")
    entries = g.title_entries()
    y = 138
    step = 17 if len(entries) <= 6 else 15 if len(entries) == 7 else 14
    info = INFO[g.title_cls]
    for k, (key, label) in enumerate(entries):
        on = k == g.title_cur
        if on:
            pygame.draw.rect(s, (24, 34, 60), (24, y - 3, W - 48, 13))
            pygame.draw.rect(s, (100, 150, 255), (24, y - 3, W - 48, 13), 1)
        col = (255, 255, 255) if on else DIM
        if key == "cls":
            col = info["res_col"] if not on else tuple(min(255, c + 90) for c in info["res_col"])
        text(s, label, W // 2, y, col, align="center", big=True)
        y += step
    if g.confirm:
        panel(s, (20, 220, 200, 44), (255, 120, 90), (20, 10, 12))
        text(s, g.confirm, W // 2, 228, (255, 160, 140), align="center", big=True)
        hint_row(s, 246, (("act", "YES"), ("back", "NO")))
    else:
        h = g.saved_hero
        if h is not None:
            text(s, "L%d %s   %d KILLS   %d CLEARS" % (h.level, info["name"], h.kills, h.clears), W // 2,
                 max(238, y + 4), DIM, align="center")
        else:
            for k, line in enumerate(items.wrap(info["blurb"], 54)):
                text(s, line, W // 2, max(238, y + 4) + k * 8, DIM, align="center")
        hint_row(s, 300, (("act", "OK"), ("up", "CHOOSE"), ("left", "CLASS")))
    text(s, "V%s" % g.version, W - 3, H - 8, (60, 64, 80), align="right")


def loading(s, title_text, sub):
    s.fill((4, 5, 10))
    text(s, "PAGING IN", W // 2, 130, (90, 220, 255), align="center", big=True, scale=2)
    text(s, title_text, W // 2, 160, TEXT, align="center", big=True)
    text(s, sub, W // 2, 172, DIM, align="center")
