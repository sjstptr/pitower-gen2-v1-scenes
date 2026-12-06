"""The show around the rooms: boot, title and menus, HUD, joining in, the prize tally, chips, continues,
high scores and the grand prize.

Everything is drawn at the screen's 240x320 and scaled up whole on a PC (render scale S), so the pixel
art stays crisp. A second pad (or the keyboard on a PC) presses Start during a game to join as 2P.
"""
import json
import math
import os

import pygame

from overclock import font
from . import VERSION, perks
from .art import Art, BARS
from .audio import Audio
from .const import (CX, DIFF_ORDER, DIFFICULTIES, FX0, FX1, FY0, FY1, H, PLAYER_COL, PRIZE_BY_ID, ROUNDS, TOP, W,
                    WEAPON_COL, WEAPON_INFO, WEAPON_LETTER, WEAPONS, clamp, rng, scale_rgb)
from .controls import DEFAULT_RAW
from .player import Player
from .studio import Door, Studio
from .world import World

WHITE, GREY, DIM = (255, 255, 255), (150, 156, 175), (90, 96, 115)
GOLD, CYAN, RED, ORANGE, PINK = (255, 215, 90), (110, 230, 255), (255, 80, 90), (255, 160, 60), (255, 80, 220)
GREEN = (110, 255, 150)

BOOT_LINES = [
    ("PITOWER BIOS V2.8", WHITE), ("", WHITE),
    ("CPU: 4 CORES ............... OK", GREY), ("L1 CACHE ................... OK", GREY),
    ("L2 CACHE ................... OK", GREY), ("L3 CACHE ......... LIGHTS ON!", GREY),
    ("BROADCAST SIGNAL ......... LIVE", GREY), ("", WHITE), ("TUNING TO CHANNEL 3...", ORANGE),
    ("NOW SHOWING:", WHITE), ("CACHE PRIZES", GOLD),
]
GAME_LABELS = {"overclock": "OVERCLOCK", "overclock3d": "THIRD DIMENSION", "cacheprizes": "CACHE PRIZES",
               "rootaccess": "ROOT ACCESS",
               "defragged": "DEFRAGGED", "frontsidebust": "FRONT SIDE BUST"}


def switch_label(name):
    """The title menu line for a scene the game can hand over to: the case's launcher, or another game."""
    return "LAUNCHER" if name == "launcher" else "PLAY " + GAME_LABELS.get(name, name.upper())


class Run:
    """One game: both players' seats, the round, the keys. Survives from round to round."""

    def __init__(self, difficulty="NORMAL", rnd=0, practice=False):
        self.difficulty = difficulty
        self.diff = DIFFICULTIES[difficulty]
        self.practice = practice
        self.round = rnd
        self.loop = 0
        self.room_idx = 0
        self.keys = 0
        self.ticks = 0
        self.players = [Player(0), Player(1)]

    def joined(self):
        return [p for p in self.players if p.joined]

    def seat(self, idx, dev, keep_score=False):
        p = self.players[idx]
        p.join(self.diff, dev, keep_score)
        if self.round > 0 and not keep_score:       # practice from a later round: a few toys to start with
            for wpn in rng.sample(WEAPONS, min(3, self.round + 1)):
                p.weapons[wpn] = [min(3, 1 + self.round // 2), p.capacity(wpn)]
        return p

    def best_score(self):
        return max((p.score for p in self.players if p.joined), default=0)


class Save:
    def __init__(self, path, platform):
        self.path = path
        self.data = {"scores": {}, "settings": {}, "pad": None, "unlocked": 0}
        try:
            with open(path) as f:
                self.data.update(json.load(f))
        except (OSError, ValueError, TypeError):
            pass
        s = self.data["settings"]
        for k, v in {"music": 6, "sfx": 8, "shake": True, "leds": True, "difficulty": "NORMAL",
                     "crt": platform != "pi"}.items():
            s.setdefault(k, v)
        for d in DIFF_ORDER:
            self.data["scores"].setdefault(d, [])

    def write(self):
        if not self.path:
            return
        try:
            os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w") as f:
                json.dump(self.data, f, indent=1)
            os.replace(tmp, self.path)
        except OSError:
            pass

    def qualifies(self, diff, score):
        table = self.data["scores"][diff]
        return score > 0 and (len(table) < 8 or score > table[-1]["score"])

    def add(self, diff, name, score, rnd, loop):
        table = self.data["scores"][diff]
        table.append({"name": name, "score": score, "round": rnd, "loop": loop})
        table.sort(key=lambda e: -e["score"])
        del table[8:]
        self.write()

    def best(self, diff):
        t = self.data["scores"].get(diff) or []
        return t[0]["score"] if t else 0


def vignette(size):
    """A multiply overlay that darkens the corners like an old curved screen."""
    small = pygame.Surface((W // 4, H // 4))
    for y in range(H // 4):
        for x in range(W // 4):
            dx = (x - W / 8 + 0.5) / (W / 8)
            dy = (y - H / 8 + 0.5) / (H / 8)
            d = dx * dx * 0.6 + dy * dy * 0.45
            c = int(255 * max(0.4, min(1.0, 1.12 - d * 0.5)))
            small.set_at((x, y), (c, c, c))
    return pygame.transform.smoothscale(small, size)


def scanlines(size, S):
    s = pygame.Surface(size)
    s.fill((255, 255, 255))
    for y in range(0, size[1], S):
        pygame.draw.line(s, (200, 200, 212), (0, y), (size[0], y), max(1, S // 2))
    return s


class Attract:
    """The menus' backdrop: a studio with its lights chasing and a conga line of forklings."""

    def __init__(self, studio):
        self.studio = studio
        self.t = 0
        self.round = 0
        self.kind = "FIGHT"
        self.state = "attract"
        self.st = 0
        self.bomb_t = 0
        self.tick_n = 0
        self.doors = {s: Door() for s in "NESW"}

    def update(self):
        self.t += 1
        self.tick_n = self.t
        if self.bomb_t:
            self.bomb_t -= 1
        if self.t % 600 == 0:
            self.round = (self.round + 1) % len(ROUNDS)

    def draw(self, surf, art, conga=True):
        surf.blit(self.studio.background(self.round, "FIGHT"), (0, 0))
        self.draw_rig(surf)
        self.studio.draw(surf, self)
        if conga:
            n = 14
            x0, y0, x1, y1 = self.CONGA
            per = 2 * ((x1 - x0) + (y1 - y0))
            for i in range(n):
                d = (self.t * 0.8 + i * 13) % per
                x, y = self._perim(d)
                img = art.fork[(self.t // 8 + i) % 2]
                surf.blit(img, (int(x) - 4, int(y) - 4))
        # spotlights sweeping the floor
        for k in range(2):
            a = math.sin(self.t * 0.013 + k * 2.2) * 0.6
            sx = W * (0.25 + 0.5 * k)
            tip = (sx, TOP)
            cx = sx + math.sin(a) * 160
            pts = [tip, (cx - 30, H), (cx + 30, H)]
            cone = pygame.Surface((W, H))
            pygame.draw.polygon(cone, (26, 22, 10), pts)
            surf.blit(cone, (0, 0), special_flags=pygame.BLEND_ADD)

    def draw_rig(self, surf):
        """The lighting truss along the top of the menus, with the two spotlights hanging off it."""
        surf.fill((6, 6, 10), (0, 0, W, TOP))
        rail = (46, 46, 58)
        for y in (5, 15):
            pygame.draw.line(surf, rail, (0, y), (W, y))
        for x in range(-4, W + 10, 10):
            pygame.draw.line(surf, (30, 30, 40), (x, 5), (x + 10, 15))
        pygame.draw.line(surf, (20, 20, 28), (0, TOP - 1), (W, TOP - 1))
        for k in range(2):
            sx = int(W * (0.25 + 0.5 * k))
            pygame.draw.rect(surf, (24, 24, 32), (sx - 6, TOP - 11, 12, 9))
            pygame.draw.rect(surf, (60, 60, 74), (sx - 6, TOP - 11, 12, 9), 1)
            pygame.draw.line(surf, (60, 60, 74), (sx, 15), (sx, TOP - 11))
            pygame.draw.rect(surf, (255, 236, 170), (sx - 4, TOP - 3, 8, 2))

    CONGA = (FX0 + 10, 124, FX1 - 10, FY1 - 26)      # round the menu, under the logo

    @classmethod
    def _perim(cls, d):
        x0, y0, x1, y1 = cls.CONGA
        w, h = x1 - x0, y1 - y0
        if d < w:
            return x0 + d, y0
        d -= w
        if d < h:
            return x1, y0 + d
        d -= h
        if d < w:
            return x1 - d, y1
        d -= w
        return x0, y1 - d


class Game:
    def __init__(self, platform="pc", audio=True, save_path=None, S=1, max_sparks=240, max_enemies=70,
                 max_bullets=220):
        self.platform = platform
        self.audio = Audio(enabled=audio)
        self.save = Save(save_path, platform)
        self.settings = self.save.data["settings"]
        self.max_sparks, self.max_enemies, self.max_bullets = max_sparks, max_enemies, max_bullets
        self.art = Art()
        self.studio = Studio()
        self.attract = Attract(self.studio)
        self.base = pygame.Surface((W, H))
        self.S = 0
        self.set_scale(S)
        self._apply_volume()
        self.controls = None
        self.mode, self.mt = "boot", 0
        self.menu_i = 0
        self.run = None
        self.world = None
        self.led_events = []
        self.quit_requested = False
        self.exit_requested = False        # Pi: leave the game, back to the screen's other scenes
        self.switch_to = []                # Pi: the other OVERCLOCK games, offered on the title menu
        self.switch_requested = None
        self.paused = False
        self.pause_i = 0
        self.idle = 0
        self.demo = False
        self.bots = None
        self.practice_round = 0
        self._logo = None
        self.cheat = None                  # tests: "god" keeps the players alive
        self.chip_queue = []
        self.entry_queue = []

    # ================================================================ plumbing
    def set_scale(self, S):
        S = max(1, int(S))
        if S == self.S:
            return
        self.S = S
        self.screen = pygame.Surface((W * S, H * S)) if S > 1 else self.base
        self._vig = vignette((W * S, H * S))
        self._scan = scanlines((W * S, H * S), S) if S >= 2 else None

    def _apply_volume(self):
        self.audio.sfx_vol = self.settings["sfx"] / 10
        self.audio.set_music_vol(self.settings["music"] / 10 * 0.8)

    def set_mode(self, m):
        self.mode, self.mt = m, 0
        self.menu_i = 0

    def diff_name(self):
        return self.settings.get("difficulty", "NORMAL")

    def tick(self, inp):
        self.mt += 1
        self.audio.tick()
        if self.world:
            self.led_events.extend(self.world.fx.events)
            self.world.fx.events.clear()
        getattr(self, "tick_" + self.mode)(inp)
        if len(self.led_events) > 40:
            del self.led_events[:-40]

    def draw(self):
        getattr(self, "draw_" + self.mode)()
        s = self.screen
        if self.S > 1:
            pygame.transform.scale(self.base, s.get_size(), s)
        if self.settings.get("crt"):
            s.blit(self._vig, (0, 0), special_flags=pygame.BLEND_MULT)
            if self._scan is not None:
                s.blit(self._scan, (0, 0), special_flags=pygame.BLEND_MULT)
        return s

    def shade(self, alpha, rect=None):
        r = pygame.Rect(rect or (0, 0, W, H))
        sh = pygame.Surface(r.size, pygame.SRCALPHA)
        sh.fill((0, 0, 0, alpha))
        self.base.blit(sh, r.topleft)

    def menu_bg(self, alpha=120, conga=True):
        self.attract.draw(self.base, self.art, conga)
        if alpha:
            self.shade(alpha)

    def confirm_dev(self, inp):
        """Which device pressed OK/Start this tick (the one that becomes 1P)."""
        for dev, s in inp.devs.items():
            if s.start or getattr(s, "confirm", False):
                return dev
        return next(iter(inp.devs), None)

    # ================================================================ boot
    def tick_boot(self, inp):
        if inp.any and self.mt > 10:
            self.mt = 999
        if self.mt == 1:
            self.audio.play("menu", gap=1)
        if self.mt > len(BOOT_LINES) * 7 + 50:
            self.set_mode("title")
            self.audio.song("title")

    def draw_boot(self):
        s = self.base
        s.fill((0, 0, 0))
        n = min(len(BOOT_LINES), self.mt // 7 + 1)
        for i, (line, col) in enumerate(BOOT_LINES[:n]):
            font.draw(s, line, 8, 14 + i * 11, col, outline=None)
        if (self.mt // 15) % 2:
            font.draw(s, "_", 8 + font.width(BOOT_LINES[n - 1][0]) + 2, 14 + (n - 1) * 11, WHITE, outline=None)
        if self.mt > len(BOOT_LINES) * 7:              # the test card, just before the show
            bw = W / 7
            for i, c in enumerate(BARS):
                s.fill(scale_rgb(c, 0.8), (int(i * bw), 160, int(bw) + 1, 90))

    # ================================================================ title
    def title_items(self):
        items = ["START", "DIFFICULTY  %s" % self.diff_name()]
        if self.save.data.get("unlocked", 0) > 0:
            items.append("PRACTICE  ROUND %d" % (self.practice_round + 1))
        items += ["OPTIONS", "HIGH SCORES", "HOW TO PLAY"]
        for name in self.switch_to:
            items.append(switch_label(name))
        items.append("QUIT" if self.platform == "pc" else "EXIT GAME")
        return items

    def tick_title(self, inp):
        self.attract.update()
        items = self.title_items()
        self.menu_i = min(self.menu_i, len(items) - 1)
        self.idle = 0 if inp.any else self.idle + 1
        if self.idle > 60 * 25:
            self.start_demo()
            return
        if inp.up:
            self.menu_i = (self.menu_i - 1) % len(items)
            self.audio.play("menu", gap=1)
        if inp.down:
            self.menu_i = (self.menu_i + 1) % len(items)
            self.audio.play("menu", gap=1)
        item = items[self.menu_i]
        if item.startswith("DIFFICULTY") and (inp.left or inp.right or inp.confirm):
            i = DIFF_ORDER.index(self.diff_name())
            i = (i + (-1 if inp.left else 1)) % len(DIFF_ORDER)
            self.settings["difficulty"] = DIFF_ORDER[i]
            self.save.write()
            self.audio.play("menu", gap=1)
            return
        if item.startswith("PRACTICE") and (inp.left or inp.right):
            top = min(len(ROUNDS) - 1, self.save.data.get("unlocked", 0))
            self.practice_round = (self.practice_round + (-1 if inp.left else 1)) % (top + 1)
            self.audio.play("menu", gap=1)
            return
        if not inp.confirm:
            return
        self.audio.play("select", gap=1)
        if item == "START":
            self.new_run(0, dev=self.confirm_dev(inp))
        elif item.startswith("PRACTICE"):
            self.new_run(self.practice_round, practice=True, dev=self.confirm_dev(inp))
        elif item == "OPTIONS":
            self.set_mode("options")
        elif item == "HIGH SCORES":
            self.score_diff = self.diff_name()
            self.set_mode("scores")
        elif item == "HOW TO PLAY":
            self.set_mode("howto")
        elif any(switch_label(name) == item for name in self.switch_to):
            self.switch_requested = next(name for name in self.switch_to if switch_label(name) == item)
        elif self.platform == "pc":
            self.quit_requested = True
        else:
            self.exit_requested = True

    def logo(self):
        if self._logo is None:
            txt = font.render("OVERCLOCK", WHITE, 3, outline=None)
            w, h = txt.get_size()
            grad = pygame.Surface((w, h))
            for y in range(h):
                k = y / h
                c = (int(255 - 40 * k), int(250 - 120 * k), int(150 - 150 * k)) if k < 0.55 else \
                    (int(255 - 20 * k), int(150 - 60 * k), int(60 + 120 * k))
                pygame.draw.line(grad, c, (0, y), (w, y))
            col = txt.copy()
            col.blit(grad, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
            out = pygame.Surface((w + 4, h + 4), pygame.SRCALPHA)
            sh = font.render("OVERCLOCK", (40, 10, 30), 3, outline=None)
            for dx, dy in ((0, 3), (2, 3), (-2, 3), (2, 0), (-2, 0), (0, -2)):
                out.blit(sh, (2 + dx, 2 + dy))
            out.blit(col, (2, 2))
            # CACHE PRIZES on a marquee sign
            sub = font.render("CACHE PRIZES", (255, 220, 90), 2, (90, 30, 0))
            sw, shh = sub.get_size()
            sign = pygame.Surface((sw + 16, shh + 12), pygame.SRCALPHA)
            pygame.draw.rect(sign, (120, 10, 40), sign.get_rect(), border_radius=5)
            pygame.draw.rect(sign, (255, 90, 120), sign.get_rect(), 1, border_radius=5)
            sign.blit(sub, (8, 6))
            self._logo = (out, sign)
        return self._logo

    def draw_sign_bulbs(self, sign_rect):
        x0, y0, w, h = sign_rect
        pts = []
        for x in range(x0 + 3, x0 + w - 2, 6):
            pts += [(x, y0 + 1), (x, y0 + h - 2)]
        for y in range(y0 + 6, y0 + h - 4, 6):
            pts += [(x0 + 1, y), (x0 + w - 2, y)]
        for i, (x, y) in enumerate(pts):
            on = (i // 2 + self.mt // 5) % 3 == 0
            self.base.fill((255, 250, 200) if on else (150, 80, 40), (x - 1, y - 1, 2, 2))

    def draw_title(self):
        self.menu_bg(90)
        s = self.base
        lg, sign = self.logo()
        y = 34 + int(math.sin(self.mt * 0.04) * 2)
        self.shade(110, (0, y - 10, W, 88))
        s.blit(lg, (W // 2 - lg.get_width() // 2, y))
        sx = W // 2 - sign.get_width() // 2
        s.blit(sign, (sx, y + 30))
        self.draw_sign_bulbs((sx, y + 30, sign.get_width(), sign.get_height()))
        font.draw(s, "A PITOWER SHOOTER  EPISODE III", W // 2, y + 66, GREY, font="tiny", align="center")
        items = self.title_items()
        y0 = 140 if len(items) <= 8 else 132
        self.shade(130, (26, y0 - 8, W - 52, len(items) * 14 + 12))
        for i, item in enumerate(items):
            yy = y0 + i * 14
            sel = i == self.menu_i
            col = GOLD if sel else GREY
            if sel:
                font.draw(s, ">", W // 2 - 76, yy, GOLD)
                if "  " in item:
                    font.draw(s, "<", W // 2 + 72, yy, GOLD)
            font.draw(s, item, W // 2, yy, col, align="center")
        best = self.save.best(self.diff_name())
        font.draw(s, "HI %08d" % best, W // 2, H - 22, WHITE, align="center")
        font.draw(s, "V" + VERSION, W - 4, H - 10, DIM, align="right", outline=None)
        if self.controls:
            n = len(self.controls.pads)
            if n:
                font.draw(s, "PAD OK" if n == 1 else "%d PADS" % n, 4, H - 10, (90, 200, 120), outline=None)

    # ================================================================ runs and rounds
    def new_run(self, rnd, practice=False, dev=None):
        self.demo = False
        self.bots = None
        self.run = Run(self.diff_name(), rnd, practice)
        self.run.seat(0, dev if dev is not None else "kb")
        self.start_round(rnd)

    def start_demo(self):
        from .bot import Bot
        self.demo = True
        self.run = Run("NORMAL", rng.randrange(len(ROUNDS)), practice=True)
        n = 2 if rng.random() < 0.4 else 1
        for i in range(n):
            p = self.run.seat(i, "bot%d" % i)
            for wpn in rng.sample(WEAPONS, 3):
                p.weapons[wpn] = [rng.randint(1, 3), p.capacity(wpn)]
            p.weapon = rng.choice(list(p.weapons))
        self.run.room_idx = rng.randrange(2)
        self.bots = [Bot(self, p) for p in self.run.players if p.joined]
        self.start_round(self.run.round, demo_room=True)
        self.audio.song(ROUNDS[self.run.round]["song"])

    def start_round(self, rnd, demo_room=False):
        r = self.run
        r.round = rnd
        if not demo_room:
            r.room_idx = 0
        for p in r.joined():
            if p.out:
                continue
            p.hp = p.hp_max
            p.bombs = max(p.bombs, 2 + p.chips.get("BAY", 0))
            p.dash_charges = p.dash_max()
            p.oc_time = 0
            p.round_prizes = []
            p.round_kills0 = p.kills
            p.round_deaths0 = p.deaths
        self.world = World(self, r)
        if demo_room:
            self.world.start_room(rng.choice(["FIGHT", "PRIZES", "DANGER"]), rng.choice("NESW"), first=True)
        else:
            self.world.start_round()
        self.paused = False
        self.set_mode("play")
        if not self.demo and not r.practice and rnd > self.save.data.get("unlocked", 0):
            self.save.data["unlocked"] = rnd
            self.save.write()

    def snaps_for(self, inp):
        """Each seated player's input this tick, from their own device."""
        r = self.run
        out = {}
        if self.bots is not None:
            for b in self.bots:
                out[b.p.idx] = b.snapshot()
            return out
        taken = {p.dev for p in r.players if p.joined}
        for p in r.players:
            if not p.joined:
                continue
            s = inp.devs.get(p.dev)
            if s is None:                      # their pad went away: take over any spare device that's in use
                for dev, ds in inp.devs.items():
                    if dev not in taken and ds.active:
                        p.dev = dev
                        s = ds
                        break
            out[p.idx] = s
        return out

    def tick_play(self, inp):
        w, r = self.world, self.run
        if self.demo:
            if inp.any or self.mt > 60 * 50 or w.done:
                self.demo = False
                self.bots = None
                self.world = None
                self.set_mode("title")
                self.idle = 0
                self.audio.song("title")
                return
        if self.paused:
            self._tick_pause(inp)
            return
        snaps = self.snaps_for(inp)
        if not self.demo and self.bots is None:
            # Start: the player's own device pauses; a spare device joins as the other player
            seated = {p.dev: p for p in r.players if p.joined}
            for dev, s in inp.devs.items():
                if not s.start:
                    continue
                p = seated.get(dev)
                if p is not None and not p.out:
                    self.paused = True
                    self.pause_i = 0
                    self.audio.play("menu", gap=1)
                    if self.audio.enabled:
                        self.audio.music_ch.pause()
                    return
                if p is not None and p.out:
                    self.continue_player(p)
                elif p is None:
                    free = next((q for q in r.players if not q.joined), None) or \
                        next((q for q in r.players if q.joined and q.out), None)
                    if free is not None and w.state not in ("exit",):
                        self.join_player(free, dev)
        r.ticks += 1
        if self.cheat == "god":
            for p in r.joined():
                p.hp = p.hp_max
                p.lives = max(p.lives, 2)
                p.out = False
        w.tick(snaps)
        if w.done == "boss":
            self.audio.jingle("clear")
            self.tally = self.make_tally()
            self.set_mode("tally")
        elif w.done == "over":
            self.audio.song(None)
            self.set_mode("cont")

    def join_player(self, p, dev):
        r = self.run
        keep = p.joined
        if keep:
            p.continues += 1
        r.seat(p.idx, dev, keep_score=False)
        if keep:
            p.score = 0
        w = self.world
        live = [q for q in r.players if q.joined and q.alive and q is not p]
        x, y = (live[0].x + 14, live[0].y) if live else (CX, (FY0 + FY1) // 2)
        p.place(clamp(x, FX0 + 8, FX1 - 8), y)
        p.inv = 150
        p.alive = True
        w.banner_show("%dP JOINS THE SHOW!" % (p.idx + 1), PLAYER_COL[p.idx], 80)
        w.say("A NEW CONTESTANT! GIVE 'EM A HAND!", 2)
        self.audio.play("fanfare", gap=1)

    def continue_player(self, p):
        p.continues += 1
        c = p.continues
        self.run.seat(p.idx, p.dev, keep_score=True)
        p.continues = c
        p.score = 0
        p.next_extend = 500000
        w = self.world
        live = [q for q in self.run.players if q.joined and q.alive and q is not p]
        x, y = (live[0].x + 14, live[0].y) if live else (CX, (FY0 + FY1) // 2)
        p.place(clamp(x, FX0 + 8, FX1 - 8), y)
        p.inv = 150
        p.alive = True
        w.banner_show("%dP IS BACK ON THE AIR!" % (p.idx + 1), PLAYER_COL[p.idx], 80)
        self.audio.play("fanfare", gap=1)

    def _tick_pause(self, inp):
        if inp.up or inp.down:
            self.pause_i = 1 - self.pause_i
            self.audio.play("menu", gap=1)
        if inp.start or inp.back or (inp.confirm and self.pause_i == 0):
            self.paused = False
            if self.audio.enabled:
                self.audio.music_ch.unpause()
            return
        if inp.confirm and self.pause_i == 1:
            self.paused = False
            self.audio.song(None)
            self.end_run()

    def draw_play(self):
        w = self.world
        w.draw(self.base)
        self.draw_hud()
        c = self.controls
        if c is not None and c.mouse_pos is not None and not self.demo and not self.paused:
            x, y = int(c.mouse_pos[0]), int(c.mouse_pos[1])
            col = PLAYER_COL[next((p.idx for p in self.run.players if p.joined and p.dev == "kb"), 0)]
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                pygame.draw.line(self.base, (0, 0, 0), (x + dx * 3, y + dy * 3), (x + dx * 6, y + dy * 6), 3)
                pygame.draw.line(self.base, col, (x + dx * 3, y + dy * 3), (x + dx * 6, y + dy * 6))
            self.base.set_at((x, y), col)
        if self.demo:
            s = self.base
            if (self.mt // 30) % 2:
                font.draw(s, "DEMO", W // 2, H // 2 + 40, GOLD, 2, align="center")
            font.draw(s, "PRESS ANY BUTTON", W // 2, H // 2 + 62, GREY, align="center")
        if self.paused:
            self._draw_pause()

    def _draw_pause(self):
        s = self.base
        self.shade(180)
        font.draw(s, "PAUSED", W // 2, 50, WHITE, 2, align="center")
        for i, item in enumerate(["RESUME", "RETIRE"]):
            font.draw(s, item, W // 2, 82 + i * 16, GOLD if i == self.pause_i else GREY, align="center")
        y = 126
        for p in self.run.joined():
            font.draw(s, "%dP" % (p.idx + 1), 12, y, PLAYER_COL[p.idx])
            x = 36
            for wpn in p.owned():
                lvl = p.weapons[wpn][0] if wpn in p.weapons else 0
                font.draw(s, WEAPON_LETTER[wpn] + (str(lvl) if lvl else ""), x, y, WEAPON_COL[wpn])
                x += 18
            font.draw(s, "DASH x%d  %.1fS" % (p.dash_max(), p.dash_cooldown() / 60), W - 12, y, CYAN, align="right")
            y += 12
            if p.chips:
                line = "  ".join("%s%s" % (perks.CHIPS[k][4], "x%d" % v if v > 1 else "") for k, v in p.chips.items())
                for i in range(0, len(line), 36):
                    font.draw(s, line[i:i + 36].strip(), W // 2, y, GREY, align="center")
                    y += 10
            y += 10
        font.draw(s, "KEYS %d/3" % self.run.keys, W // 2, y + 4, GOLD, align="center")

    # ================================================================ HUD
    def draw_hud(self):
        s, r, w = self.base, self.run, self.world
        s.fill((8, 6, 18), (0, 0, W, TOP))
        spec = ROUNDS[r.round % len(ROUNDS)]
        pygame.draw.line(s, scale_rgb(spec["col"], 0.8), (0, TOP - 1), (W, TOP - 1))
        joined = r.joined()
        two = len(joined) > 1 or (len(joined) == 1 and joined[0].idx == 1)
        if not two:
            p = r.players[0]
            self.hud_player(p, 2, False)
            best = max(self.save.best(r.difficulty), p.score)
            font.draw(s, "HI", W - 74, 2, DIM)
            font.draw(s, "%08d" % best, W - 2, 2, (255, 230, 150), align="right")
            self.hud_keys(W - 30, 13)
            if self.controls is not None and len(self.controls.devices()) > 1 and (self.mt // 40) % 3 == 0 \
                    and not self.demo:
                font.draw(s, "2P START", W - 2, 13, PINK, align="right", font="tiny")
        else:
            self.hud_player(r.players[0], 2, False)
            self.hud_player(r.players[1], W - 2, True)
            self.hud_keys(W // 2 - 8, 13)
        b = w.boss
        if b is not None and not b.dead and b.state != "enter":
            font.draw(s, b.NAME, CX, TOP + 2, (255, 170, 170), align="center", font="tiny")
            pygame.draw.rect(s, (12, 0, 4), (FX0 + 2, TOP + 9, FX1 - FX0 - 4, 4))
            k = max(0.0, b.hp / b.max_hp)
            pygame.draw.rect(s, (230, 40, 60) if not b.invuln else (120, 120, 140),
                             (FX0 + 3, TOP + 10, int((FX1 - FX0 - 6) * k), 2))

    def hud_keys(self, x, y):
        s = self.base
        s.blit(self.art.icons["KEY"], (x, y - 1))
        font.draw(s, "%d" % self.run.keys, x + 14, y, GOLD)

    def hud_player(self, p, x, right):
        s = self.base
        col = PLAYER_COL[p.idx]
        al = "right" if right else "left"
        if not p.joined or p.out:
            if p.out or (self.mt // 30) % 2:
                msg = "%dP CONTINUE: START" % (p.idx + 1) if p.out else "%dP PRESS START" % (p.idx + 1)
                font.draw(s, msg, x, 2, col, align=al, font="tiny" if p.out else "big")
            if p.out:
                font.draw(s, "%08d" % p.score, x, 11, DIM, align=al)
            return
        font.draw(s, "%dP" % (p.idx + 1), x, 2, col, align=al)
        font.draw(s, "%08d" % p.score, x + (-18 if right else 18), 2, WHITE, align=al)
        # second row: signal bars, lives, bombs, overclock
        y = 13
        items = []
        bars = []
        for i in range(p.hp_max):
            h = 3 + i * 2
            bars.append((i * 4, 9 - h, 3, h, i < p.hp))
        items.append(("bars", p.hp_max * 4, bars))
        items.append(("lives", 22, None))
        items.append(("bombs", max(1, p.bombs) * 6 + 2, None))
        items.append(("oc", 30, None))
        if p.combo >= 8:
            items.append(("combo", 22, None))
        cx = x
        for kind, wd, data in items:
            x0 = cx - wd if right else cx
            if kind == "bars":
                low = p.hp <= 1 and (self.mt // 8) % 2
                for bx, by, bw, bh, on in data:
                    c = (RED if low else GREEN) if on else (40, 50, 60)
                    s.fill(c, (x0 + bx, y + by, bw, bh))
            elif kind == "lives":
                pygame.draw.circle(s, col, (x0 + 4, y + 4), 4)
                pygame.draw.circle(s, (14, 14, 26), (x0 + 4, y + 4), 2)
                font.draw(s, "x%d" % min(p.lives, 9), x0 + 10, y + 1, WHITE, font="tiny")
            elif kind == "bombs":
                for i in range(p.bombs):
                    bx = x0 + i * 6
                    s.fill((40, 40, 52), (bx, y + 1, 5, 7))
                    for k, c in enumerate(BARS[:3]):
                        s.fill(c, (bx + 1 + k, y + 2, 1, 4))
            elif kind == "oc":
                full = p.oc >= 1 or p.oc_time
                pygame.draw.rect(s, (0, 0, 0), (x0, y + 2, 28, 5))
                pygame.draw.rect(s, (40, 30, 26), (x0 + 1, y + 3, 26, 3))
                if p.oc_time:
                    k = p.oc_time / p.oc_full()
                    c = (255, 120, 40) if (self.mt // 3) % 2 else (255, 200, 80)
                else:
                    k = p.oc
                    c = (255, 160, 60) if full and (self.mt // 10) % 2 else (170, 100, 50)
                pygame.draw.rect(s, c, (x0 + 1, y + 3, int(26 * k), 3))
                if full and not p.oc_time and (self.mt // 20) % 2:
                    font.draw(s, "OC", x0 + 14, y + 1, ORANGE, align="center", font="tiny")
            elif kind == "combo":
                font.draw(s, "x%d" % p.mult(), x0 + 2, y + 1, GOLD if p.mult() >= 4 else WHITE, font="tiny")
            cx = cx - wd - 3 if right else cx + wd + 3

    # ================================================================ round tally
    def make_tally(self):
        rows = []
        for p in self.run.joined():
            counts = {}
            for pid in p.round_prizes:
                counts[pid] = counts.get(pid, 0) + 1
            prize_pts = sum(PRIZE_BY_ID[k][2] * n for k, n in counts.items())
            bonus = [("BOMBS LEFT x%d" % p.bombs, 5000 * p.bombs),
                     ("BEST COMBO %d" % p.best_combo, 100 * min(p.best_combo, 300))]
            if p.deaths == getattr(p, "round_deaths0", p.deaths) and not p.out:
                bonus.append(("NO LIVES LOST", 25000 * (self.run.round + 1)))
            rows.append((p, counts, prize_pts, bonus))
        return rows

    def tick_tally(self, inp):
        self.attract.update()
        if self.mt == 1:
            for p, counts, prize_pts, bonus in self.tally:
                for _, pts in bonus:
                    p.score += int(pts * self.run.diff["score"])
        if (inp.confirm and self.mt > 50) or self.mt > 480:
            self.world = None
            r = self.run
            if r.round >= len(ROUNDS) - 1:
                self.set_mode("ending")
                self.audio.song("title")
            elif r.practice:
                self.end_run(clear=True)
            else:
                self.chip_queue = [p for p in r.joined() if not p.out]
                self.next_chip_pick()
                self.audio.song("title")

    def draw_tally(self):
        self.menu_bg(170, conga=False)
        s = self.base
        r = self.run
        font.draw(s, "ROUND %d COMPLETE!" % (r.round + 1), W // 2, 24, GOLD, 2, align="center")
        font.draw(s, "TONIGHT'S PRIZES", W // 2, 46, GREY, align="center")
        cols = len(self.tally)
        rows_all = 1
        for p, counts, prize_pts, bonus in self.tally:
            per_row = max(1, (W - 24 if cols == 1 else 108) // 26)
            rows_all = max(rows_all, (len(counts) + per_row - 1) // per_row)
        for ci, (p, counts, prize_pts, bonus) in enumerate(self.tally):
            x0 = 12 if cols == 1 else 6 + ci * 120
            cw = W - 24 if cols == 1 else 108
            y = 62
            font.draw(s, "%dP" % (p.idx + 1), x0, y, PLAYER_COL[p.idx])
            y += 12
            items = sorted(counts.items(), key=lambda kv: -PRIZE_BY_ID[kv[0]][2])
            per_row = max(1, cw // 26)
            shown = min(len(items), int(self.mt / 6))
            for i, (pid, n) in enumerate(items[:shown]):
                ix = x0 + (i % per_row) * 26
                iy = y + (i // per_row) * 24
                img = self.art.prizes[pid]
                s.blit(self.art.spot, (ix + 2, iy + 10), special_flags=pygame.BLEND_ADD)
                s.blit(img, (ix + 4, iy))
                font.draw(s, "x%d" % n, ix + 12, iy + 15, WHITE, font="tiny", align="center")
            if not items:
                font.draw(s, "NO PRIZES!", x0, y + 4, DIM)
            y += rows_all * 24 + 6                       # both columns line up
            font.draw(s, "PRIZES %d" % int(prize_pts * r.diff["score"]), x0, y, GOLD)
            y += 16
            for i, (label, pts) in enumerate(bonus):
                if self.mt > 40 + i * 20:
                    font.draw(s, label, x0, y, GREY, font="tiny" if cols > 1 else "big")
                    font.draw(s, "+%d" % int(pts * r.diff["score"]), x0 + cw, y + (7 if cols > 1 else 0), WHITE,
                              align="right", font="tiny" if cols > 1 else "big")
                y += 16 if cols == 1 else 18
            font.draw(s, "SCORE %08d" % p.score, x0 + (cw // 2 if cols > 1 else 0), y + 8, WHITE,
                      align="center" if cols > 1 else "left")
        if self.mt > 60 and (self.mt // 20) % 2:
            font.draw(s, "PRESS FIRE", W // 2, H - 24, GREY, align="center")

    # ================================================================ chip select (one player at a time)
    def next_chip_pick(self):
        r = self.run
        if not self.chip_queue:
            self.start_round(r.round + 1)
            return
        self.chip_p = self.chip_queue.pop(0)
        self.offer = perks.offer(self.chip_p)
        self.chip_i = 1 if len(self.offer) > 1 else 0
        self.solder_t = 0
        self.set_mode("chips")

    def tick_chips(self, inp):
        self.attract.update()
        if self.solder_t:
            self.solder_t += 1
            if self.solder_t > 70:
                self.next_chip_pick()
            return
        if not self.offer:
            self.next_chip_pick()
            return
        n = len(self.offer)
        if inp.left:
            self.chip_i = (self.chip_i - 1) % n
            self.audio.play("menu", gap=1)
        if inp.right:
            self.chip_i = (self.chip_i + 1) % n
            self.audio.play("menu", gap=1)
        if inp.confirm and self.mt > 20:
            perks.apply(self.chip_p, self.offer[self.chip_i])
            self.solder_t = 1
            self.audio.play("solder", gap=1)
            self.led_events.append(("chip", 0.5, 1.0))

    def draw_chips(self):
        self.menu_bg(140, conga=False)
        s = self.base
        p = self.chip_p
        font.draw(s, "SPONSOR GIFT", W // 2, 30, GOLD, 2, align="center")
        two = len(self.run.joined()) > 1
        font.draw(s, ("%dP: " % (p.idx + 1) if two else "") + "SOLDER ON ONE CHIP", W // 2, 52,
                  PLAYER_COL[p.idx] if two else GREY, align="center")
        n = len(self.offer)
        for i, c in enumerate(self.offer):
            cx = W // 2 + (i - (n - 1) / 2) * 76
            sel = i == self.chip_i
            y = 108 + (min(40, self.solder_t) if self.solder_t and sel else 0)
            perks.draw_chip(s, int(cx), y, c, sel, self.mt)
            have = p.chips.get(c, 0)
            if have:
                font.draw(s, "x%d" % have, int(cx), 132, DIM, align="center")
        c = self.offer[self.chip_i]
        name, _, _, col, _, desc = perks.CHIPS[c]
        pygame.draw.rect(s, (0, 0, 0), (8, 156, W - 16, 56))
        pygame.draw.rect(s, col, (8, 156, W - 16, 56), 1)
        font.draw(s, name, W // 2, 164, col, align="center")
        words, lines, cur = desc.split(), [], ""
        for wd in words:
            if len(cur) + len(wd) + 1 > 34:
                lines.append(cur)
                cur = wd
            else:
                cur = (cur + " " + wd).strip()
        lines.append(cur)
        for i, ln in enumerate(lines):
            font.draw(s, ln, W // 2, 180 + i * 10, WHITE, align="center")
        font.draw(s, "DASH x%d  RECHARGE %.1fS  SIGNAL %d" % (p.dash_max(), p.dash_cooldown() / 60, p.hp_max),
                  W // 2, 222, CYAN, align="center", font="tiny")
        if self.solder_t:
            k = self.solder_t
            if k < 40 and k % 2 == 0:
                cx = W // 2 + (self.chip_i - (n - 1) / 2) * 76
                for _ in range(3):
                    x, y = int(cx + rng.uniform(-24, 24)), int(108 + min(40, k) + 15)
                    pygame.draw.circle(s, (255, 240, 120), (x, y), 2)
            font.draw(s, "SOLDERED!", W // 2, 244, GOLD, 2, align="center")
        else:
            font.draw(s, "< >  CHOOSE     FIRE  SOLDER", W // 2, 250, GREY, align="center")
        nxt = ROUNDS[min(self.run.round + 1, len(ROUNDS) - 1)]
        font.draw(s, "NEXT: ROUND %d  %s" % (self.run.round + 2, nxt["name"]), W // 2, 290, DIM, align="center")

    # ================================================================ continue / game over / entry
    def tick_cont(self, inp):
        left = 10 - self.mt // 60
        if inp.bomb or inp.back:
            self.mt = (self.mt // 60 + 1) * 60
        if inp.confirm and self.mt > 30:
            for p in self.run.joined():
                self.continue_player(p)
            self.world.done = None
            self.set_mode("play")
            w = self.world
            if w.boss is not None:
                self.audio.song(w.boss.SONG)
            else:
                self.audio.song(ROUNDS[self.run.round % len(ROUNDS)]["song"])
            return
        if left < 0:
            self.end_run()

    def draw_cont(self):
        self.world.draw(self.base)
        self.draw_hud()
        self.shade(180)
        s = self.base
        font.draw(s, "CONTINUE?", W // 2, 110, WHITE, 2, align="center")
        font.draw(s, str(max(0, 9 - self.mt // 60)), W // 2, 140, GOLD, 4, align="center")
        font.draw(s, "FIRE: CONTINUE (SCORE RESETS)", W // 2, 190, GREY, align="center")
        font.draw(s, "BOMB: COUNT FASTER", W // 2, 202, DIM, align="center")

    def end_run(self, clear=False):
        r = self.run
        self.world = None
        self.final = [(p.idx, p.score) for p in r.joined()]
        self.ending_clear = clear
        self.entry_queue = []
        if not r.practice:
            for idx, score in sorted(self.final, key=lambda t: -t[1]):
                if self.save.qualifies(r.difficulty, score):
                    self.entry_queue.append(idx)
        self.set_mode("over")
        if not clear:
            self.audio.jingle("over")

    def tick_over(self, inp):
        self.attract.update()
        if (inp.confirm and self.mt > 60) or self.mt > 240:
            self.next_entry()
            self.audio.song("title")

    def next_entry(self):
        if self.entry_queue:
            self.entry_p = self.entry_queue.pop(0)
            self.entry = [0, 0, 0]
            self.entry_i = 0
            self.set_mode("entry")
        else:
            self.score_diff = self.run.difficulty if self.run else self.diff_name()
            self.set_mode("scores" if self.run and not self.run.practice else "title")

    def draw_over(self):
        s = self.base
        s.fill((0, 0, 0))
        msg = "THAT'S A WRAP!" if self.ending_clear else "GAME OVER"
        font.draw(s, msg, W // 2, 110, GOLD if self.ending_clear else RED, 2 if self.ending_clear else 3,
                  align="center")
        for i, (idx, score) in enumerate(self.final):
            font.draw(s, "%dP  %08d" % (idx + 1, score), W // 2, 160 + i * 14, PLAYER_COL[idx], align="center")
        font.draw(s, "REACHED ROUND %d" % (self.run.round + 1), W // 2, 196, GREY, align="center")

    LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .-!?"

    def tick_entry(self, inp):
        L = len(self.LETTERS)
        if inp.up:
            self.entry[self.entry_i] = (self.entry[self.entry_i] + 1) % L
            self.audio.play("menu", gap=1)
        if inp.down:
            self.entry[self.entry_i] = (self.entry[self.entry_i] - 1) % L
            self.audio.play("menu", gap=1)
        if inp.left and self.entry_i > 0:
            self.entry_i -= 1
        if (inp.right or inp.confirm) and self.mt > 10:
            if self.entry_i < 2:
                self.entry_i += 1
                self.audio.play("menu", gap=1)
            elif inp.confirm:
                name = "".join(self.LETTERS[i] for i in self.entry)
                r = self.run
                p = r.players[self.entry_p]
                self.save.add(r.difficulty, name, p.score, r.round, r.loop)
                self.audio.play("select", gap=1)
                self.next_entry()
        if inp.back and self.entry_i > 0:
            self.entry_i -= 1

    def draw_entry(self):
        s = self.base
        s.fill((0, 0, 0))
        p = self.run.players[self.entry_p]
        two = len(self.final) > 1
        font.draw(s, ("%dP " % (p.idx + 1) if two else "") + "NEW HIGH SCORE", W // 2, 70,
                  PLAYER_COL[p.idx] if two else GOLD, 2, align="center")
        font.draw(s, "%08d" % p.score, W // 2, 100, WHITE, 2, align="center")
        font.draw(s, "ENTER YOUR INITIALS", W // 2, 140, GREY, align="center")
        for i in range(3):
            x = W // 2 - 30 + i * 30
            sel = i == self.entry_i
            font.draw(s, self.LETTERS[self.entry[i]], x, 166, GOLD if sel else WHITE, 3, align="center")
            if sel and (self.mt // 10) % 2:
                pygame.draw.rect(s, GOLD, (x - 8, 192, 16, 2))
        font.draw(s, "UP/DOWN LETTER   FIRE NEXT", W // 2, 230, DIM, align="center")

    # ================================================================ scores, options, how to play
    def tick_scores(self, inp):
        self.attract.update()
        if inp.left or inp.right:
            i = DIFF_ORDER.index(self.score_diff)
            self.score_diff = DIFF_ORDER[(i + (1 if inp.right else -1)) % len(DIFF_ORDER)]
            self.audio.play("menu", gap=1)
        if inp.back or (inp.confirm and self.mt > 10):
            self.set_mode("title")

    def draw_scores(self):
        self.menu_bg(170, conga=False)
        s = self.base
        font.draw(s, "HIGH SCORES", W // 2, 30, GOLD, 2, align="center")
        font.draw(s, "< %s >" % self.score_diff, W // 2, 54, CYAN, align="center")
        table = self.save.data["scores"].get(self.score_diff, [])
        if not table:
            font.draw(s, "NO SCORES YET", W // 2, 120, GREY, align="center")
        for i, e in enumerate(table):
            y = 80 + i * 16
            col = GOLD if i == 0 else WHITE
            font.draw(s, "%d." % (i + 1), 22, y, GREY)
            font.draw(s, e["name"], 44, y, col)
            font.draw(s, "%08d" % e["score"], 150, y, col, align="right")
            st = "%sR%d" % ("S%d-" % (e.get("loop", 0) + 1) if e.get("loop") else "", e.get("round", 0) + 1)
            font.draw(s, st, W - 20, y, GREY, align="right")

    def option_items(self):
        st = self.settings
        items = [("MUSIC", "%d" % st["music"]), ("SOUND FX", "%d" % st["sfx"]),
                 ("CRT FILTER", "ON" if st["crt"] else "OFF"), ("SCREEN SHAKE", "ON" if st["shake"] else "OFF")]
        if self.platform == "pc":
            items.append(("LED PREVIEW", "ON" if st["leds"] else "OFF"))
        items += [("CONTROLLER", "SET UP"), ("BACK", "")]
        return items

    def tick_options(self, inp):
        self.attract.update()
        items = self.option_items()
        if inp.up:
            self.menu_i = (self.menu_i - 1) % len(items)
            self.audio.play("menu", gap=1)
        if inp.down:
            self.menu_i = (self.menu_i + 1) % len(items)
            self.audio.play("menu", gap=1)
        key = items[self.menu_i][0]
        st = self.settings
        d = 1 if inp.right or inp.confirm else -1 if inp.left else 0
        if inp.back or (key == "BACK" and inp.confirm):
            self.save.write()
            self.set_mode("title")
            self.menu_i = 3
            return
        if not d:
            return
        if key in ("MUSIC", "SOUND FX"):
            k = "music" if key == "MUSIC" else "sfx"
            st[k] = (st[k] + 1) % 11 if inp.confirm else clamp(st[k] + d, 0, 10)
        elif key == "CRT FILTER":
            st["crt"] = not st["crt"]
        elif key == "SCREEN SHAKE":
            st["shake"] = not st["shake"]
        elif key == "LED PREVIEW":
            st["leds"] = not st["leds"]
        elif key == "CONTROLLER" and inp.confirm:
            self.remap = {}
            self.remap_i = 0
            if self.controls:
                self.controls.take_raw()
            self.set_mode("remap")
            return
        self._apply_volume()
        self.audio.play("menu", gap=1)

    OPTION_HELP = {"CRT FILTER": "DARK CORNERS, AND SCANLINES ON A PC", "SCREEN SHAKE": "EXPLOSIONS SHAKE THE PICTURE"}

    def draw_options(self):
        self.menu_bg(170, conga=False)
        s = self.base
        font.draw(s, "OPTIONS", W // 2, 30, GOLD, 2, align="center")
        items = self.option_items()
        for i, (k, v) in enumerate(items):
            y = 70 + i * 17
            sel = i == self.menu_i
            col = GOLD if sel else GREY
            font.draw(s, k, 30, y, col)
            if v:
                font.draw(s, v, W - 30, y, WHITE if sel else GREY, align="right")
            if sel:
                font.draw(s, ">", 20, y, GOLD)
        help_ = self.OPTION_HELP.get(items[self.menu_i][0])
        if help_:
            font.draw(s, help_, W // 2, H - 46, CYAN, align="center", font="tiny")
        pad = self.controls.pad_name if self.controls else None
        font.draw(s, ("PAD: " + pad[:30]) if pad else "NO GAMEPAD FOUND", W // 2, H - 28, DIM, align="center")

    REMAP_ORDER = ["fire", "bomb", "cycle", "dash", "oc", "start"]
    REMAP_NAMES = {"fire": "FIRE", "bomb": "BOMB", "cycle": "NEXT WEAPON", "dash": "DASH", "oc": "OVERCLOCK",
                   "start": "PAUSE / JOIN"}

    def tick_remap(self, inp):
        if not self.controls or not self.controls.joys:
            if inp.back or inp.confirm or self.mt > 180:
                self.set_mode("options")
            return
        for b in self.controls.take_raw():
            act = self.REMAP_ORDER[self.remap_i]
            self.remap[act] = [b]
            self.remap_i += 1
            self.audio.play("select", gap=1)
            if self.remap_i >= len(self.REMAP_ORDER):
                m = {k: list(v) for k, v in DEFAULT_RAW.items()}
                m.update(self.remap)
                taken = {x for k in self.REMAP_ORDER for x in m[k]}
                m["back"] = [x for x in DEFAULT_RAW["back"] if x not in taken] or [8]
                self.controls.custom = m
                self.save.data["pad"] = m
                self.save.write()
                self.set_mode("options")
                self.menu_i = len(self.option_items()) - 2
            break
        if self.mt > 60 * 20:
            self.set_mode("options")

    def draw_remap(self):
        s = self.base
        s.fill((0, 0, 0))
        font.draw(s, "CONTROLLER SET UP", W // 2, 40, GOLD, align="center")
        if not self.controls or not self.controls.joys:
            font.draw(s, "NO GAMEPAD FOUND", W // 2, 140, RED, align="center")
            font.draw(s, "PLUG ONE IN AND TRY AGAIN", W // 2, 156, GREY, align="center")
            return
        font.draw(s, "ONLY NEEDED FOR PADS THAT", W // 2, 60, DIM, align="center", font="tiny")
        font.draw(s, "DON'T WORK OUT OF THE BOX", W // 2, 68, DIM, align="center", font="tiny")
        for i, act in enumerate(self.REMAP_ORDER):
            y = 90 + i * 18
            done = i < self.remap_i
            col = (90, 200, 120) if done else GOLD if i == self.remap_i else DIM
            font.draw(s, self.REMAP_NAMES[act], 40, y, col)
            if done:
                font.draw(s, "BUTTON %d" % self.remap[act][0], W - 40, y, WHITE, align="right")
        if self.remap_i < len(self.REMAP_ORDER) and (self.mt // 15) % 2:
            font.draw(s, "PRESS: " + self.REMAP_NAMES[self.REMAP_ORDER[self.remap_i]], W // 2, 220, WHITE,
                      align="center")
        font.draw(s, "THE RIGHT STICK AIMS: NO SET UP", W // 2, 250, DIM, align="center", font="tiny")

    HOWTO = [
        ("MOVE", "L STICK / WASD"),
        ("AIM + FIRE", "R STICK / ARROWS"),
        ("FIRE AHEAD", "R1 / J"),
        ("BOMB", "R2 / E"),
        ("NEXT WEAPON", "L1 / Q"),
        ("DASH", "L2 / SPACE"),
        ("OVERCLOCK", "TRIANGLE Y / F"),
        ("PAUSE / 2P JOIN", "START / ENTER"),
    ]
    TIPS = [
        "CLEAR A ROOM, THEN WALK THROUGH",
        "  A LIT DOOR. EACH SAYS WHAT'S",
        "  BEHIND IT. 3 KEYS OPEN A VAULT.",
        "GRAB PRIZES BEFORE THEY BLINK OUT.",
        "DASH: UNTOUCHABLE FOR A MOMENT.",
        "  DASH THROUGH A SHOT: CLOSE CALL.",
        "PODS: NEW LETTER = NEW WEAPON,",
        "  SAME LETTER = LEVEL UP + AMMO.",
        "CATCH KEY THIEVES BEFORE THEY RUN.",
        "BEAT A BOSS, SOLDER ON A CHIP.",
    ]

    def tick_howto(self, inp):
        self.attract.update()
        if inp.back or (inp.confirm and self.mt > 10):
            self.set_mode("title")
            self.menu_i = 5

    def draw_howto(self):
        self.menu_bg(205, conga=False)
        s = self.base
        font.draw(s, "HOW TO PLAY", W // 2, 8, GOLD, 2, align="center")
        for i, (k, v) in enumerate(self.HOWTO):
            y = 30 + i * 11
            font.draw(s, k, 6, y, CYAN)
            font.draw(s, v, W - 6, y, WHITE, align="right")
        for i, t in enumerate(self.TIPS):
            font.draw(s, t, 6, 122 + i * 11, GREY if t.startswith(" ") else WHITE)
        y = 122 + len(self.TIPS) * 11 + 4
        for i, wpn in enumerate(WEAPONS):
            s.blit(self.art.pods[wpn], (5, y + i * 13 - 2))
            font.draw(s, WEAPON_INFO[wpn], 20, y + i * 13 + 1, GREY, font="tiny")

    # ================================================================ the grand prize
    def tick_ending(self, inp):
        self.attract.update()
        if self.mt < 400 and (self.mt // 8) % 2 == 0:
            self.attract.bomb_t = 2          # every bulb in the studio flashing
        if self.mt == 1:
            self.ending_choice = 0
            self.audio.play("applause", gap=1)
        if self.mt == 200:
            self.audio.play("jackpot", gap=1)
        if self.mt > 360:
            if inp.up or inp.down:
                self.ending_choice = 1 - self.ending_choice
                self.audio.play("menu", gap=1)
            if inp.confirm:
                if self.ending_choice == 0:
                    self.run.loop += 1
                    self.start_round(0)
                else:
                    self.end_run(clear=True)

    def draw_ending(self):
        self.menu_bg(160)
        s = self.base
        r = self.run
        t = self.mt
        s.blit(pygame.transform.scale(self.art.host[(t // 6) % 2 if t < 200 else 0], (48, 52)), (W // 2 - 24, 14))
        lines = [(20, "THE SPONSOR'S OFF THE AIR!", WHITE, 1), (90, "AND YOU'VE WON...", GREY, 1),
                 (190, "THE GRAND PRIZE!", GOLD, 2)]
        y = 76
        for at, text, col, sc in lines:
            if t > at:
                font.draw(s, text, W // 2, y, col, sc, align="center")
            y += 14 if sc == 1 else 22
        if t > 220:
            font.draw(s, "A LIFETIME SUPPLY OF CACHE", W // 2, y, PINK, align="center")
            y += 18
        if t > 260:
            for p in r.joined():
                font.draw(s, "%dP  %08d  PRIZES %d" % (p.idx + 1, p.score, p.prizes_won), W // 2, y,
                          PLAYER_COL[p.idx], align="center")
                y += 12
            font.draw(s, "TIME %d:%02d   KEYS %d" % (r.ticks // 3600, (r.ticks // 60) % 60, r.keys), W // 2, y + 4,
                      GREY, align="center")
        if t > 360:
            font.draw(s, "SEASON %d: HARDER, FASTER" % (r.loop + 2), W // 2, 236, ORANGE, align="center")
            for i, item in enumerate(["KEEP GOING", "FINISH"]):
                font.draw(s, item, W // 2, 256 + i * 14, GOLD if i == self.ending_choice else GREY, align="center")


__all__ = ["Game", "Run", "Save"]
