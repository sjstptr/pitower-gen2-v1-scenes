"""The people: a little pixel-art rig that draws soldiers, troopers and hostages in any pose.

A body is legs (thigh, shin and boot, stamped a pixel at a time), a torso polygon that can lean and
carry a belly, and a hand-drawn head. Arms and the gun in the hands are a separate layer, drawn for an
aim angle, so one body frame serves every weapon and direction. Everything gets a one-pixel dark
outline at the end, like hand-pixelled sprites. Frames are drawn once and cached, and mirrored for
facing left.

Body frames are 48x48 with the feet at FEET; arm layers are 40x40 with the front shoulder at the middle.
"""
import math

import pygame

from .const import INK

BODY = 48
FEET = (24, 45)
ARMS = 40
LT, LS = 5, 5                    # thigh and shin lengths

# ---------------------------------------------------------------- palettes
PALS = {
    "volt": {"skin": (244, 196, 150), "skin_d": (200, 140, 104), "hair": (40, 34, 44), "hair_d": (24, 20, 30),
             "band": (90, 220, 255), "band_d": (40, 150, 210), "top": (54, 88, 168), "top_d": (34, 56, 118),
             "top_l": (96, 132, 210), "sleeve": (74, 110, 70), "pants": (150, 140, 104), "pants_d": (110, 100, 76),
             "boot": (92, 62, 44), "belt": (60, 44, 34), "style": "bandana", "belly": 0},
    "amp": {"skin": (240, 184, 140), "skin_d": (196, 132, 98), "hair": (120, 52, 40), "hair_d": (84, 34, 28),
            "band": (255, 110, 200), "band_d": (200, 60, 150), "top": (150, 54, 112), "top_d": (104, 34, 80),
            "top_l": (196, 92, 156), "sleeve": (74, 110, 70), "pants": (96, 100, 124), "pants_d": (68, 70, 92),
            "boot": (70, 50, 48), "belt": (52, 40, 36), "style": "ponytail", "belly": 0},
    "trooper": {"skin": (236, 186, 144), "skin_d": (192, 136, 102), "hair": (60, 48, 40), "hair_d": (40, 30, 26),
                "band": (128, 84, 176), "band_d": (86, 54, 128), "top": (138, 104, 178), "top_d": (98, 70, 136),
                "top_l": (172, 140, 210), "sleeve": (138, 104, 178), "pants": (104, 80, 140),
                "pants_d": (76, 56, 108), "boot": (52, 42, 60), "belt": (70, 54, 40), "lens": (255, 226, 90),
                "style": "helmet", "belly": 2},
    "grunt2": {"skin": (220, 166, 126), "skin_d": (176, 120, 90), "hair": (60, 48, 40), "hair_d": (40, 30, 26),
               "band": (110, 76, 150), "band_d": (76, 50, 110), "top": (120, 112, 150), "top_d": (86, 80, 112),
               "top_l": (156, 150, 186), "sleeve": (120, 112, 150), "pants": (96, 84, 124), "pants_d": (70, 60, 94),
               "boot": (52, 42, 60), "belt": (70, 54, 40), "lens": (120, 255, 200), "style": "helmet", "belly": 3},
    "officer": {"skin": (236, 186, 144), "skin_d": (192, 136, 102), "hair": (40, 34, 30), "hair_d": (30, 24, 20),
                "band": (210, 50, 70), "band_d": (150, 30, 50), "top": (150, 116, 190), "top_d": (108, 80, 146),
                "top_l": (186, 156, 220), "sleeve": (150, 116, 190), "pants": (104, 80, 140),
                "pants_d": (76, 56, 108), "boot": (40, 32, 48), "belt": (200, 170, 60), "style": "beret",
                "belly": 3},
    "thread": {"skin": (244, 200, 160), "skin_d": (204, 150, 116), "hair": (90, 60, 40), "hair_d": (60, 40, 28),
               "band": (255, 214, 60), "band_d": (210, 160, 30), "top": (80, 170, 110), "top_d": (52, 124, 80),
               "top_l": (130, 210, 150), "sleeve": (80, 170, 110), "pants": (80, 170, 110), "pants_d": (52, 124, 80),
               "boot": (70, 60, 50), "belt": (52, 124, 80), "style": "hardhat", "belly": 0},
}

# heads, facing right: H hair, h hair shade, B band/helmet, b its shade, S skin, s skin shade, E eye,
# W white, M mouth, L goggle lens
HEADS = {
    "bandana": ["...hHHHH..",
                "..hHHHHHH.",
                ".hHHHHHHHH",
                "bBBBBBBBBB",
                "hHSSSSSESS",
                "hsSSSSSESS",
                ".sSSSSSSSS",
                ".ssSSSSMS.",
                "..ssSSSS.."],
    "ponytail": ["...hHHHHH.",
                 "..hHHHHHHH",
                 ".hHHHHHHHH",
                 "bBBBBBBBBB",
                 "hHSSSSSESS",
                 "hHSSSSSESS",
                 ".hSSSSSSSS",
                 ".ssSSSSMS.",
                 "..ssSSSS.."],
    "helmet": ["...bBBBB..",
               "..bBBBBBB.",
               ".bBBBBWBBB",
               "bBBBBBBBBB",
               "bbBBBBBBBB",
               "bbLLLLLLLL",
               ".sSSSSSSSS",
               ".ssSSMMMS.",
               "..ssSSSS.."],
    "beret": ["..BBBBBB..",
              ".BBBBBBBB.",
              "bBBBBBBBBB",
              ".hHSSSSESS",
              ".hSSSSSESS",
              ".sSSSSSSSS",
              ".sSSHHHHS.",
              "..ssSSSS..",
              "...sss...."],
    "hardhat": ["...BBBB...",
                "..BBBWBB..",
                ".BBBBBBBB.",
                "BBBBBBBBBB",
                ".hSSSSSESS",
                ".hSSSSSESS",
                ".sSSSSSSSS",
                ".ssSSSMS..",
                "..ssSSS..."],
}


def outline(surf, col=INK):
    """surf with a one-pixel outline round everything that isn't transparent."""
    m = pygame.mask.from_surface(surf)
    sil = m.to_surface(setcolor=col + (255,), unsetcolor=(0, 0, 0, 0))
    out = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        out.blit(sil, (dx, dy))
    out.blit(surf, (0, 0))
    return out


def stamp(surf, col, p0, p1, thick=3):
    """A rounded limb from p0 to p1: a plus-shaped stamp every pixel along the way."""
    x0, y0 = p0
    x1, y1 = p1
    n = max(1, int(max(abs(x1 - x0), abs(y1 - y0)) + 0.5))
    for i in range(n + 1):
        x = int(round(x0 + (x1 - x0) * i / n))
        y = int(round(y0 + (y1 - y0) * i / n))
        if thick >= 4:
            surf.fill(col, (x - 1, y, 4, 2))
            surf.fill(col, (x, y - 1, 2, 4))
        elif thick == 3:
            surf.fill(col, (x - 1, y, 3, 1))
            surf.fill(col, (x, y - 1, 1, 3))
        elif thick == 2:
            surf.fill(col, (x, y, 2, 2))
        else:
            surf.fill(col, (x, y, 1, 1))


def pixmap(surf, rows, x, y, colors, flip=False):
    for j, row in enumerate(rows):
        n = len(row)
        for i, ch in enumerate(row):
            c = colors.get(ch)
            if c is not None:
                surf.fill(c, (x + (n - 1 - i if flip else i), y + j, 1, 1))


def _rot(vx, vy, deg):
    """Rotate a (forward, up) vector by deg (positive leans forward) into screen x, y."""
    a = math.radians(deg)
    # forward is +x, up is -y on screen; leaning forward tips the up vector towards +x
    return vx * math.cos(a) + vy * math.sin(a), -(vy * math.cos(a)) + vx * math.sin(a)


def _leg_end(hip, thigh, shin):
    kx = hip[0] + LT * math.sin(math.radians(thigh))
    ky = hip[1] + LT * math.cos(math.radians(thigh))
    fx = kx + LS * math.sin(math.radians(shin))
    fy = ky + LS * math.cos(math.radians(shin))
    return (kx, ky), (fx, fy)


# ---------------------------------------------------------------- poses
def pose(legs=((0, 0), (0, 0)), lean=0, hip=None, head_dy=0, tail=0, lie=0, mouth=False, cable=False, sit=False):
    return {"legs": legs, "lean": lean, "hip": hip, "head_dy": head_dy, "tail": tail, "lie": lie, "mouth": mouth,
            "cable": cable, "sit": sit}


def run_pose(i, n=8, stride=34, lean=10):
    p = i / n
    legs = []
    for ph in (p, p + 0.5):
        th = stride * math.sin(2 * math.pi * ph)
        bend = 8 + 62 * max(0.0, math.cos(2 * math.pi * ph))
        legs.append((th, th - bend))
    return pose(tuple(legs), lean=lean, tail=i % 4)


POSES = {
    "idle": [pose(((6, 2), (-6, -2)), tail=0), pose(((6, 2), (-6, -2)), tail=1),
             pose(((8, 0), (-8, -4)), head_dy=1, tail=2), pose(((8, 0), (-8, -4)), head_dy=1, tail=3)],
    "run": [run_pose(i) for i in range(8)],
    "jump": [pose(((55, -5), (15, -45)), lean=6, hip=(0, -17), tail=2),
             pose(((25, 15), (-15, -30)), lean=2, hip=(0, -15), tail=3)],
    "crouch": [pose(((78, -12), (22, -96)), lean=14, tail=0), pose(((78, -12), (22, -96)), lean=14, head_dy=1, tail=1)],
    "crawl": [pose(((70 + 14 * math.sin(i * math.pi / 2), -12), (24 - 14 * math.sin(i * math.pi / 2), -94)),
                   lean=16, tail=i) for i in range(4)],
    "die": [pose(((20, 40), (-10, 20)), lean=-28, tail=1, mouth=True),
            pose(((50, 70), (20, 60)), lean=-62, hip=(-2, -9), tail=2, mouth=True),
            pose(((80, 90), (70, 90)), lean=-90, hip=(-4, -4), lie=1, mouth=True),
            pose(((88, 90), (86, 90)), lean=-90, hip=(-4, -3), lie=1)],
    "fly": [pose(((60, 20), (30, -20)), lean=-50, hip=(0, -16), tail=i, mouth=True) for i in range(4)],
    "panic": [run_pose(i, stride=40, lean=-6) for i in range(8)],
    "sit": [pose(((85, 0), (80, 5)), lean=-4, hip=(-2, -7), sit=True, tail=i % 2) for i in range(2)],
    "sleep": [pose(((88, 90), (86, 90)), lean=-90, hip=(-4, -3), lie=1), ],
    "tied": [pose(((85, 2), (80, 8)), lean=-6, hip=(-2, -7), sit=True, cable=True, head_dy=i % 2) for i in range(2)],
    "hop": [pose(((30, -20), (-20, -50)), lean=0, hip=(0, -16), mouth=True)],
}


def body_frame(pal, p):
    """Draw one body. Returns (surface, front shoulder (x, y) in the frame)."""
    surf = pygame.Surface((BODY, BODY), pygame.SRCALPHA)
    ox, oy = FEET
    belly = pal.get("belly", 0)
    (t1, s1), (t2, s2) = p["legs"]
    if p["hip"] is None:
        ext = max(LT * math.cos(math.radians(t)) + LS * math.cos(math.radians(s)) for t, s in ((t1, s1), (t2, s2)))
        hip = (ox, oy - ext - 1)
    else:
        hip = (ox + p["hip"][0], oy + p["hip"][1])
    lean = p["lean"]
    lie = p["lie"]
    # legs: the back one first, in shade
    for (th, sh), pants, boot in (((t2, s2), pal["pants_d"], pal["boot"]), ((t1, s1), pal["pants"], pal["boot"])):
        bh = (hip[0] - 1 if pants == pal["pants_d"] else hip[0] + 1, hip[1])
        knee, foot = _leg_end(bh, th, sh)
        stamp(surf, pants, bh, knee, 4)
        stamp(surf, pants, knee, foot, 4)
        fx, fy = int(round(foot[0])), int(round(foot[1]))
        if lie:
            surf.fill(boot, (fx + 1, fy - 2, 3, 5))
        else:
            surf.fill(boot, (fx - 1, fy, 5, 3))
            surf.fill(boot, (fx - 1, fy - 1, 3, 1))
    # torso: waist at the hip, shoulders 9 up, leaning
    pts_local = [(-4, 0), (4 + belly, 0), (5 + belly, -3), (5, -7), (3, -8), (-4, -8), (-5, -5), (-5, -2)]
    pts = [(hip[0] + _rot(x, -y, lean)[0], hip[1] + _rot(x, -y, lean)[1]) for x, y in pts_local]
    pygame.draw.polygon(surf, pal["top"], pts)
    # shade the back, light the chest
    back = [pts[0], pts[7], pts[6], pts[5]]
    mid = [(hip[0] + _rot(-1, 0, lean)[0], hip[1] + _rot(-1, 0, lean)[1]),
           (hip[0] + _rot(-1, 8, lean)[0], hip[1] + _rot(-1, 8, lean)[1])]
    pygame.draw.polygon(surf, pal["top_d"], back + mid[::-1])
    hl0 = (hip[0] + _rot(3, 6, lean)[0], hip[1] + _rot(3, 6, lean)[1])
    hl1 = (hip[0] + _rot(4 + belly * 0.5, 3, lean)[0], hip[1] + _rot(4 + belly * 0.5, 3, lean)[1])
    pygame.draw.line(surf, pal["top_l"], hl0, hl1)
    b0 = (hip[0] + _rot(-4, 1, lean)[0], hip[1] + _rot(-4, 1, lean)[1])
    b1 = (hip[0] + _rot(4 + belly, 1, lean)[0], hip[1] + _rot(4 + belly, 1, lean)[1])
    pygame.draw.line(surf, pal["belt"], b0, b1, 2)
    if p["cable"]:                      # a hostage, wrapped in grey ribbon cable
        for k in (3, 6):
            c0 = (hip[0] + _rot(-6, k, lean)[0], hip[1] + _rot(-6, k, lean)[1])
            c1 = (hip[0] + _rot(6 + belly, k, lean)[0], hip[1] + _rot(6 + belly, k, lean)[1])
            pygame.draw.line(surf, (170, 174, 186), c0, c1, 2)
            pygame.draw.line(surf, (110, 114, 126), (c0[0], c0[1] + 1), (c1[0], c1[1] + 1))
    # head on top
    hx, hy = _rot(1, 12.5, lean)
    hc = (hip[0] + hx, hip[1] + hy + p["head_dy"])
    pal_map = {"H": pal["hair"], "h": pal["hair_d"], "B": pal["band"], "b": pal["band_d"], "S": pal["skin"],
               "s": pal["skin_d"], "E": INK, "W": (255, 255, 255), "M": (120, 40, 40) if p["mouth"] else pal["skin"],
               "L": pal.get("lens", (255, 230, 120))}
    style = pal["style"]
    rows = HEADS[style]
    head = pygame.Surface((10, 9), pygame.SRCALPHA)
    pixmap(head, rows, 0, 0, pal_map)
    if p["mouth"] and style in ("bandana", "ponytail", "beret", "hardhat"):
        head.fill((120, 40, 40), (6, 7, 2, 2))
    if lie:
        head = pygame.transform.rotate(head, 90)
    hw, hh = head.get_size()
    surf.blit(head, (int(round(hc[0] - hw / 2)), int(round(hc[1] - hh / 2))))
    # bandana tails or ponytail streaming behind
    tx, ty = int(round(hc[0] - 5)), int(round(hc[1] - 4.5))
    if not lie:
        t = p["tail"]
        if style == "bandana":
            wave = (0, 1, 0, -1)[t % 4]
            for i, (dx, dy) in enumerate(((-1, 3), (-2, 3 + max(0, wave)), (-3, 4 + wave), (-4, 4 + wave),
                                          (-5, 5 + wave))):
                surf.fill(pal["band"] if i < 3 else pal["band_d"], (tx + dx, ty + dy, 1, 2 if i < 2 else 1))
        elif style == "ponytail":
            wave = (0, 1, 1, 0)[t % 4]
            for i, (dx, dy) in enumerate(((-1, 2), (-2, 3), (-3, 4 + wave), (-4, 5 + wave), (-4, 6 + wave),
                                          (-5, 7 + wave))):
                surf.fill(pal["hair"] if i < 4 else pal["hair_d"], (tx + dx, ty + dy, 2 if i < 4 else 1, 1))
    sx, sy = _rot(2, 7, lean)
    shoulder = (int(round(hip[0] + sx)), int(round(hip[1] + sy)))
    return outline(surf), shoulder


# ---------------------------------------------------------------- arms and what's in them
# guns pointing right. k dark, g mid, l light, a accent, o orange, y yellow, w wood, r red, c cyan
GUN_COLS = {"k": (36, 40, 52), "g": (88, 94, 110), "l": (150, 156, 172), "w": (130, 86, 52), "o": (255, 150, 50),
            "y": (255, 220, 80), "r": (220, 60, 60), "c": (110, 230, 255), "p": (200, 120, 255),
            "e": (90, 200, 120), "W": (240, 240, 240)}
# name: (rows, grip, muzzle, foregrip or None)
GUNS = {
    "pistol": (["kllllk",
                "kggggg",
                "kk....",
                "kk...."], (1, 2), (6, 1), None),
    "multicore": (["...kkk.......",
                   "kgllllllkkkkk",
                   "kgggggggllllk",
                   "kkyyykkkkkkk.",
                   "..yyy........"], (2, 3), (13, 2), (8, 2)),
    "packet": (["..kkkkkkkkkk.",
                "kkoggggggggok",
                "kkoggggggggok",
                "..kkkkkkkkkk.",
                "...kk..kk...."], (3, 4), (13, 1), (8, 4)),
    "thermal": (["..rr.........",
                 ".rrrr.kkkkk..",
                 ".rrrrkglllgkk",
                 ".rrrrkgggggok",
                 "..rr..kk....."], (6, 4), (13, 3), (10, 3)),
    "ray": (["....kkkkkk...",
             "kkgglcccccll.",
             "kgggglllllkkc",
             "kk..kk......."], (1, 2), (13, 2), (6, 3)),
    "scatter": (["..kkkkkkkkkk",
                 "kwwgggggllll",
                 "kwwwkkgggggk",
                 "kww...ww...."], (2, 3), (12, 1), (7, 3)),
    "zap": ([".....y.y.y..",
             "kkgggpgpgpgk",
             "kgggggggggkc",
             "kk..kk......"], (1, 3), (12, 2), (6, 3)),
    "rifle": (["...........",
               "kwwkkkkkkkk",
               "kwwwggglllk",
               "kw..kk.....",
               "....k......"], (4, 3), (11, 1), (8, 2)),
    "bazooka": ([".kkkkkkkkkkkk.",
                 "kgggggggggggggk",
                 "kgggggggggggggk",
                 ".kkkkkkkkkkkk.",
                 "....kk..kk...."], (5, 4), (14, 1), (10, 4)),
    "wrench": (["......lll",
                ".....ll.l",
                "....ll...",
                "...ll....",
                "..ll.....",
                ".kk......",
                "kk......."], (1, 6), (7, 0), None),
    "screwdriver": (["kyyyylllll."], (1, 0), (10, 0), None),
}


def _place(rows, grip, angle, hand, colors):
    """Rotated gun surface, its top-left in arm-layer coords, and where its muzzle and foregrip end up."""
    w = max(len(r) for r in rows)
    h = len(rows)
    g = pygame.Surface((w, h), pygame.SRCALPHA)
    pixmap(g, rows, 0, 0, colors)
    rg = pygame.transform.rotate(g, angle)
    a = math.radians(angle)
    cx, cy = w / 2, h / 2

    def where(px, py):
        dx, dy = px + 0.5 - cx, py + 0.5 - cy
        # pygame rotates anticlockwise on screen
        rx = dx * math.cos(a) + dy * math.sin(a)
        ry = -dx * math.sin(a) + dy * math.cos(a)
        return rx + rg.get_width() / 2, ry + rg.get_height() / 2

    gx, gy = where(*grip)
    top = (hand[0] - gx, hand[1] - gy)
    return rg, top, where


def arm_layer(pal, gun, angle, recoil=0, special=None, k=0):
    """Arms and gun at an aim angle (0 forward, 90 up, -90 down). special: 'throw', 'stab', 'panic',
    'thumb', 'wave', 'shield', 'none'. Returns (surface, muzzle (x, y), offset) with everything in
    arm-layer coords; the shoulder sits at (ARMS/2, ARMS/2)."""
    surf = pygame.Surface((ARMS, ARMS), pygame.SRCALPHA)
    c = ARMS // 2
    sh = (c, c)
    sleeve, sleeve_d = pal["sleeve"], tuple(int(v * 0.72) for v in pal["sleeve"])
    skin, skin_d = pal["skin"], pal["skin_d"]
    muzzle = (c + 6, c)
    if special == "none":
        return outline(surf), muzzle
    if special in ("throw", "stab", "thumb", "wave", "panic", "toss"):
        if special == "throw":        # wind up behind the head, then over the top
            hand = [(c - 4, c - 7), (c + 1, c - 9), (c + 7, c - 3)][min(k, 2)]
            elbow = ((c + hand[0]) / 2, (c + hand[1]) / 2 - 1)
            stamp(surf, sleeve, sh, elbow)
            stamp(surf, skin, elbow, hand, 2)
            if k < 2:
                pygame.draw.circle(surf, (90, 200, 120), (int(hand[0]) + 1, int(hand[1])), 2)
        elif special == "stab":       # the screwdriver, jabbed forward
            reach = (3, 7, 5)[min(k, 2)]
            hand = (c + reach, c + 1)
            stamp(surf, sleeve, sh, (c + reach / 2, c + 2))
            stamp(surf, skin, (c + reach / 2, c + 2), hand, 2)
            rg, top, where = _place(*GUNS["screwdriver"][:2], 0, hand, GUN_COLS)
            surf.blit(rg, (int(round(top[0])), int(round(top[1]))))
            surf.fill(skin, (int(hand[0]), int(hand[1]) - 1, 2, 2))
            muzzle = where(*GUNS["screwdriver"][2])
            muzzle = (top[0] + muzzle[0], top[1] + muzzle[1])
        elif special == "panic":      # both arms flailing over the head
            for dx, up in ((-3, (8, 10)[k % 2]), (2, (10, 8)[k % 2])):
                hand = (c + dx + (2 if k % 2 else -2), c - up)
                stamp(surf, sleeve if dx > 0 else sleeve_d, (c + dx, c), hand)
                surf.fill(skin if dx > 0 else skin_d, (int(hand[0]), int(hand[1]) - 1, 2, 2))
        elif special == "thumb":      # thumbs up
            hand = (c + 4, c - 5)
            stamp(surf, sleeve, sh, (c + 3, c - 1))
            stamp(surf, skin, (c + 3, c - 1), hand, 2)
            surf.fill(skin, (int(hand[0]) + 1, int(hand[1]) - 3, 1, 3))
        elif special in ("wave", "toss"):
            hand = (c + 2 + (k % 2) * 2, c - 8) if special == "wave" else (c + 6, c - 2 - k * 2)
            stamp(surf, sleeve, sh, ((c + hand[0]) / 2, (c + hand[1]) / 2))
            stamp(surf, skin, ((c + hand[0]) / 2, (c + hand[1]) / 2), hand, 2)
        return outline(surf), muzzle
    a = math.radians(angle)
    d = (math.cos(a), -math.sin(a))
    perp = (abs(math.sin(a)), math.cos(a))
    r = recoil
    hand = (c + d[0] * (6 - r) + perp[0] * 0.5, c + d[1] * (6 - r) + perp[1] * 0.5 + 1)
    elbow = (c + d[0] * 2 + perp[0] * 2.5, c + d[1] * 2 + perp[1] * 2.5)
    rows, grip, mz, fore = GUNS[gun]
    rg, top, where = _place(rows, grip, angle, hand, GUN_COLS)
    # the back arm reaches for the foregrip, behind the gun
    if fore is not None:
        fx, fy = where(*fore)
        fh = (top[0] + fx, top[1] + fy)
        bsh = (c - 3, c + 1)
        bel = ((bsh[0] + fh[0]) / 2, (bsh[1] + fh[1]) / 2 + 2)
        stamp(surf, sleeve_d, bsh, bel)
        stamp(surf, skin_d, bel, fh, 2)
    surf.blit(rg, (int(round(top[0])), int(round(top[1]))))
    stamp(surf, sleeve, sh, elbow)
    stamp(surf, skin, elbow, hand)
    surf.fill(skin, (int(round(hand[0])) - 1, int(round(hand[1])) - 1, 3, 3))
    mx, my = where(*mz)
    muzzle = (top[0] + mx, top[1] + my)
    return outline(surf), muzzle


SHIELD = None


def shield_surface():
    """A riot shield, carried in front: a tall slab with a viewport and the BLOAT spinner."""
    global SHIELD
    if SHIELD is None:
        s = pygame.Surface((8, 22), pygame.SRCALPHA)
        s.fill((96, 104, 124))
        s.fill((130, 140, 162), (1, 1, 2, 20))
        s.fill((60, 64, 80), (6, 1, 1, 20))
        s.fill((150, 220, 255), (2, 4, 4, 3))
        pygame.draw.circle(s, (255, 214, 60), (4, 13), 2, 1)
        SHIELD = outline(s)
    return SHIELD


# ---------------------------------------------------------------- the cache
class Rig:
    """Cached frames: body(palette, pose, i, flip) and arms(palette, gun, angle, recoil, special, k, flip)."""

    def __init__(self):
        self.bodies = {}
        self.arms = {}

    def body(self, pal, name, i, flip=False):
        frames = POSES[name]
        key = (pal, name, i % len(frames), flip)
        b = self.bodies.get(key)
        if b is None:
            if flip:
                s, sh = self.body(pal, name, i, False)
                b = (pygame.transform.flip(s, True, False), (BODY - 1 - sh[0], sh[1]))
            else:
                b = body_frame(PALS[pal], frames[i % len(frames)])
            self.bodies[key] = b
        return b

    def arm(self, pal, gun, angle, recoil=0, special=None, k=0, flip=False):
        key = (pal, gun, angle, recoil, special, k, flip)
        a = self.arms.get(key)
        if a is None:
            if flip:
                s, mz = self.arm(pal, gun, angle, recoil, special, k, False)
                a = (pygame.transform.flip(s, True, False), (ARMS - mz[0], mz[1]))
            else:
                a = arm_layer(PALS[pal], gun, angle, recoil, special, k)
            self.arms[key] = a
        return a

    def draw(self, surf, x, y, pal, pose_name, i, flip, gun=None, angle=0, recoil=0, special=None, k=0,
             arms_first=False):
        """Blit a person with their feet at (x, y). Returns the muzzle's screen position (or None)."""
        b, sh = self.body(pal, pose_name, i, flip)
        bx, by = int(x) - FEET[0], int(y) - FEET[1]
        mz = None
        layer = None
        if gun is not None or special is not None:
            layer, m = self.arm(pal, gun or "pistol", angle, recoil, special, k, flip)
            ax, ay = bx + sh[0] - ARMS // 2, by + sh[1] - ARMS // 2
            mz = (ax + m[0], ay + m[1])
        if layer is not None and arms_first:
            surf.blit(layer, (ax, ay))
        surf.blit(b, (bx, by))
        if layer is not None and not arms_first:
            surf.blit(layer, (ax, ay))
        return mz

    def muzzle(self, pal, pose_name, i, flip, gun, angle, x, y, recoil=0):
        b, sh = self.body(pal, pose_name, i, flip)
        _, m = self.arm(pal, gun, angle, recoil, None, 0, flip)
        return (int(x) - FEET[0] + sh[0] - ARMS // 2 + m[0], int(y) - FEET[1] + sh[1] - ARMS // 2 + m[1])
