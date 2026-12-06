"""The show around the missions: boot, title and menus, briefings, the HUD, continues, tallies, scores.

START           mission 1 to 5 in a row; a second pad joins in at any time by pressing Start
MISSION SELECT  practise any mission you've reached (no high scores)
Everyone out of lives: CONTINUE? counts down from 10. Continues are free, and the high score table
says how many you used.

Everything is drawn at the screen's 240x320 and scaled up whole on a PC (render scale S), so the pixel
art stays crisp.
"""
import json
import os

import pygame

from overclock import font
from . import VERSION
from .art import WEAPON_COL, Items, grenade_sprite, logo_word
from .audio import Audio
from .places import THEMES
from .bot import Bot
from .const import (CYAN, DIFFS, DIM, GOLD, GREEN, GREY, H, INK, ORANGE, PLAYER_COL, PLAYER_NAMES, RED, TICKS,
                    W, WHITE, YELLOW, scale_rgb)
from .controls import DEFAULT_RAW, REMAP_ORDER
from .missions import MISSIONS
from .rig import Rig
from .weapons import WEAPONS
from .world import World

BOOT_LINES = [
    ("PITOWER BIOS V2.8", WHITE), ("", WHITE),
    ("CPU: 4 CORES ............... OK", GREY), ("MEMORY TEST .......... 8192M OK", GREY),
    ("FRONT SIDE BUS ......... ERROR", RED), ("", WHITE),
    ("UNKNOWN DEVICES ON THE BUS", ORANGE), ("BLOAT ARMY ............ 4096", GREY),
    ("HUNG THREADS ............. 37", GREY), ("", WHITE),
    ("RECOMMENDED ACTION:", WHITE), ("SEND IN THE SPARK SQUAD", GREEN),
]
GAME_LABELS = {"overclock": "OVERCLOCK", "overclock3d": "THIRD DIMENSION", "cacheprizes": "CACHE PRIZES",
               "rootaccess": "ROOT ACCESS", "defragged": "DEFRAGGED", "frontsidebust": "FRONT SIDE BUST"}
DIFF_NAMES = ["EASY", "NORMAL", "HARD"]
THREAD_BONUS = 500
CLEAR_BONUS = 10000


def switch_label(name):
    """The title menu line for a scene the game can hand over to: the case's launcher, or another game."""
    return "LAUNCHER" if name == "launcher" else "PLAY " + GAME_LABELS.get(name, name.upper())


class Save:
    TABLES = ("arcade",)

    def __init__(self, path, platform):
        self.path = path
        self.data = {"scores": {}, "settings": {}, "pad": None, "reached": 1}
        try:
            with open(path) as f:
                self.data.update(json.load(f))
        except (OSError, ValueError, TypeError):
            pass
        s = self.data["settings"]
        for k, v in {"music": 6, "sfx": 8, "shake": True, "leds": True, "diff": "NORMAL",
                     "crt": platform != "pi"}.items():
            s.setdefault(k, v)
        for t in self.TABLES:
            self.data["scores"].setdefault(t, [])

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

    def qualifies(self, table, e):
        t = self.data["scores"][table]
        if e.get("score", 0) <= 0:
            return False
        return len(t) < 8 or e["score"] > t[-1]["score"]

    def add(self, table, e):
        t = self.data["scores"][table]
        t.append(e)
        t.sort(key=lambda x: -x["score"])
        del t[8:]
        self.write()

    def best(self, table):
        t = self.data["scores"].get(table) or []
        return t[0] if t else None


def vignette(size):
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


def wrap(text, width, f="tiny"):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if font.width(t, 1, f) > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = t
    if cur:
        lines.append(cur)
    return lines


class Game:
    LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .-!?"

    def __init__(self, platform="pc", audio=True, save_path=None, S=1):
        self.platform = platform
        self.audio = Audio(enabled=audio)
        self.save = Save(save_path, platform)
        self.settings = self.save.data["settings"]
        self.rig = Rig()
        self.items = Items()
        self.cache = {}
        self.base = pygame.Surface((W, H))
        self.S = 0
        self.set_scale(S)
        self._apply_volume()
        self.controls = None
        self.mode, self.mt = "boot", 0
        self.menu_i = 0
        self.world = None
        self.seats = {}                    # player idx -> device
        self.carry = {}                    # player idx -> what they take from one mission to the next
        self.bots = {}
        self.mission = 0
        self.practice = False
        self.led_events = []
        self.quit_requested = False
        self.exit_requested = False        # Pi: leave the game, back to the screen's other scenes
        self.switch_to = []                # Pi: the launcher, offered on the title menu
        self.switch_requested = None
        self.paused = False
        self.pause_i = 0
        self.idle = 0
        self.demo = False
        self.demo_n = 0
        self.banners = []
        self.entry_queue = []
        self.over = None
        self.tally = None
        self.cont_t = 0
        self.title_theme = THEMES["jungle"]()
        self.title_x = 0.0
        self.sel_i = 0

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

    def tick(self, inp):
        self.mt += 1
        self.audio.tick()
        getattr(self, "tick_" + self.mode)(inp)
        if len(self.led_events) > 80:
            del self.led_events[:-80]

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

    def menu_bg(self, alpha=120):
        """The jungle scrolling slowly by behind the menus."""
        th = self.title_theme
        th.update()
        self.title_x += 0.35
        th.draw_back(self.base, self.title_x, th.base_cam + 40)
        if alpha:
            self.shade(alpha)

    def confirm_dev(self, inp):
        for dev, s in inp.devs.items():
            if s.start or s.confirm:
                return dev
        return next(iter(inp.devs), None)

    def menu_move(self, inp, n):
        if inp.up:
            self.menu_i = (self.menu_i - 1) % n
            self.audio.play("menu", gap=1)
        if inp.down:
            self.menu_i = (self.menu_i + 1) % n
            self.audio.play("menu", gap=1)

    def draw_menu(self, items, y0, step=13, sel_col=GOLD):
        s = self.base
        for i, item in enumerate(items):
            yy = y0 + i * step
            sel = i == self.menu_i
            font.draw(s, item, W // 2, yy, sel_col if sel else GREY, align="center")
            if sel:
                w = font.width(item)
                font.draw(s, ">", W // 2 - w // 2 - 10, yy, sel_col)

    def logo(self):
        lg = self.cache.get("logo")
        if lg is None:
            a = logo_word("FRONT SIDE", 3, (255, 214, 60), (120, 40, 20), (30, 10, 10))
            b = logo_word("BUST", 5, (255, 120, 60), (110, 20, 20), (30, 8, 8))
            lg = pygame.Surface((max(a.get_width(), b.get_width()), a.get_height() + b.get_height() - 4),
                                pygame.SRCALPHA)
            lg.blit(a, ((lg.get_width() - a.get_width()) // 2, 0))
            lg.blit(b, ((lg.get_width() - b.get_width()) // 2, a.get_height() - 4))
            self.cache["logo"] = lg
        return lg

    # ================================================================ boot
    def tick_boot(self, inp):
        if inp.any and self.mt > 10:
            self.mt = 999
        if self.mt % 7 == 1 and self.mt < len(BOOT_LINES) * 7:
            self.audio.play("tally", gap=1)
        if self.mt > len(BOOT_LINES) * 7 + 60:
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
        if self.mt > len(BOOT_LINES) * 7:
            self.menu_bg(110)
            lg = self.logo()
            s.blit(lg, (W // 2 - lg.get_width() // 2, H // 2 - lg.get_height() // 2))

    # ================================================================ title
    def title_items(self):
        items = ["START", "MISSION SELECT", "OPTIONS", "HIGH SCORES", "HOW TO PLAY"]
        for name in self.switch_to:
            items.append(switch_label(name))
        items.append("QUIT" if self.platform == "pc" else "EXIT GAME")
        return items

    def tick_title(self, inp):
        items = self.title_items()
        self.menu_i = min(self.menu_i, len(items) - 1)
        self.idle = 0 if inp.any else self.idle + 1
        if self.idle > TICKS * 25:
            self.idle = 0
            self.start_demo()
            return
        self.menu_move(inp, len(items))
        if not inp.confirm:
            return
        item = items[self.menu_i]
        self.audio.play("select", gap=1)
        dev = self.confirm_dev(inp)
        if item == "START":
            self.start_game(dev, 0, practice=False)
        elif item == "MISSION SELECT":
            self.sel_dev = dev
            self.set_mode("select")
            self.menu_i = max(0, min(4, self.save.data.get("reached", 1) - 1))
        elif item == "OPTIONS":
            self.set_mode("options")
        elif item == "HIGH SCORES":
            self.set_mode("scores")
        elif item == "HOW TO PLAY":
            self.set_mode("howto")
        elif any(switch_label(name) == item for name in self.switch_to):
            self.switch_requested = next(name for name in self.switch_to if switch_label(name) == item)
        elif self.platform == "pc":
            self.quit_requested = True
        else:
            self.exit_requested = True

    def draw_squad(self, s, y, t):
        """VOLT and AMP, ready to go."""
        r = self.rig
        r.draw(s, W // 2 - 22, y, "volt", "idle", t // 14, False, gun="multicore", angle=0)
        r.draw(s, W // 2 + 22, y, "amp", "idle", t // 14 + 2, True, gun="pistol", angle=22.5)

    def draw_title(self):
        self.menu_bg(70)
        s = self.base
        font.draw(s, "OVERCLOCK", W // 2, 12, (200, 220, 255), 1, align="center")
        lg = self.logo()
        s.blit(lg, (W // 2 - lg.get_width() // 2, 24))
        font.draw(s, "A PITOWER RUN AND GUN  EPISODE VI", W // 2, 24 + lg.get_height() + 2, GREY, font="tiny",
                  align="center")
        items = self.title_items()
        y0 = 132
        self.shade(130, (40, y0 - 8, W - 80, len(items) * 13 + 12))
        self.draw_menu(items, y0)
        gy = H - 46
        s.fill((30, 60, 34), (0, gy, W, H - gy))
        s.fill((80, 190, 90), (0, gy, W, 2))
        self.draw_squad(s, gy, self.mt)
        best = self.save.best("arcade")
        font.draw(s, "HI %08d" % (best["score"] if best else 0), W // 2, H - 30, WHITE, align="center")
        font.draw(s, "V" + VERSION, W - 4, H - 10, DIM, align="right", outline=None)
        if self.controls:
            n = len(self.controls.pads)
            if n:
                font.draw(s, "PAD OK" if n == 1 else "%d PADS" % n, 4, H - 10, (90, 200, 120), outline=None)

    # ================================================================ mission select
    def tick_select(self, inp):
        reached = max(1, min(5, self.save.data.get("reached", 1)))
        self.menu_move(inp, len(MISSIONS) + 1)
        if inp.back:
            self.set_mode("title")
            self.menu_i = 1
            return
        if inp.confirm:
            if self.menu_i == len(MISSIONS):
                self.set_mode("title")
                self.menu_i = 1
            elif self.menu_i < reached:
                self.audio.play("select", gap=1)
                self.start_game(self.confirm_dev(inp), self.menu_i, practice=True)
            else:
                self.audio.play("empty", gap=1)

    def draw_select(self):
        self.menu_bg(170)
        s = self.base
        reached = max(1, min(5, self.save.data.get("reached", 1)))
        font.draw(s, "MISSION SELECT", W // 2, 24, GOLD, 2, align="center")
        font.draw(s, "PRACTICE: NO HIGH SCORES", W // 2, 46, DIM, align="center", font="tiny")
        for i, m in enumerate(MISSIONS):
            y = 70 + i * 34
            sel = i == self.menu_i
            open_ = i < reached
            if sel:
                self.shade(110, (14, y - 6, W - 28, 30))
                font.draw(s, ">", 18, y + 4, GOLD)
            font.draw(s, "MISSION %d" % (i + 1), 30, y, GOLD if sel else GREY)
            font.draw(s, m["name"] if open_ else "LOCKED", 30, y + 11, WHITE if open_ else DIM)
        font.draw(s, "BACK", W // 2, 70 + len(MISSIONS) * 34, GOLD if self.menu_i == len(MISSIONS) else GREY,
                  align="center")

    # ================================================================ starting
    def lives(self):
        return DIFFS[self.settings["diff"]]["lives"]

    def new_carry(self):
        return {"points": 0, "lives": self.lives(), "kills": 0, "threads": 0, "cont": 0}

    def start_game(self, dev, mission=0, practice=False):
        self.demo = False
        self.bots = {}
        self.seats = {0: dev}
        self.carry = {0: self.new_carry()}
        self.mission = mission
        self.practice = practice
        self.start_mission()

    def start_mission(self):
        seats = sorted(self.seats.items())
        diff = self.settings["diff"] if not self.demo else "NORMAL"
        self.world = World(self, self.mission, seats, diff=diff, lives=self.lives())
        for p in self.world.players:
            c = self.carry.get(p.idx)
            if c:
                p.points, p.lives, p.kills, p.threads = c["points"], c["lives"], c["kills"], c["threads"]
        self.banners = []
        self.paused = False
        self.set_mode("brief")
        self.audio.song(MISSIONS[self.mission]["song"])

    def start_demo(self):
        self.demo = True
        self.demo_n += 1
        self.bots = {0: Bot(0, seed=self.demo_n), 1: Bot(1, seed=self.demo_n + 50)}
        self.seats = {0: "bot", 1: "bot"}
        self.carry = {0: dict(self.new_carry(), lives=99), 1: dict(self.new_carry(), lives=99)}
        self.mission = (self.demo_n - 1) % 2
        self.practice = True
        self.start_mission()
        self.set_mode("play")
        self.audio.song(MISSIONS[self.mission]["song"])
        self.banner("DEMO", WHITE, 99999)

    def stop_demo(self):
        self.demo = False
        self.world = None
        self.banners = []
        self.set_mode("title")
        self.audio.song("title")

    # ================================================================ the briefing
    def tick_brief(self, inp):
        if self.mt > 40 and (inp.confirm or inp.start):
            self.mt = max(self.mt, 200)
        if self.mt == 200:
            self.audio.play("go", gap=1)
        if self.mt > 236:
            self.set_mode("play")
            self.banner("GO!", YELLOW, 50, 3)

    def draw_brief(self):
        s = self.base
        w = self.world
        w.draw(s)
        self.shade(150)
        m = MISSIONS[self.mission]
        t = self.mt
        font.draw(s, "MISSION %d" % (self.mission + 1), W // 2, 60, GOLD, 3, align="center")
        name = m["name"]
        sc = 2 if font.width(name, 2) < W - 16 else 1
        font.draw(s, name, W // 2, 96, WHITE, sc, align="center")
        text = m["brief"][: max(0, (t - 30) // 2)]
        for i, line in enumerate(wrap(text, W - 40)):
            font.draw(s, line, 20, 132 + i * 10, CYAN, font="tiny")
        if t > 200:
            k = (t - 200) / 36
            font.draw(s, "GET READY", W // 2, 210, scale_rgb(YELLOW, 1 - k * 0.3), 2, align="center")
        elif t > 60 and (t // 20) % 2:
            font.draw(s, "PRESS A", W // 2, 250, GREY, align="center")
        if self.practice and not self.demo:
            font.draw(s, "PRACTICE", W // 2, 30, DIM, align="center")

    # ================================================================ playing
    def banner(self, text, col, life=90, scale=2, y=110):
        self.banners = [b for b in self.banners if b[4] != y]
        self.banners.append([text, col, life, scale, y])

    def player_inputs(self, inp):
        if self.demo:
            return {i: b.snap(self.world) for i, b in self.bots.items()}
        return {i: inp.devs.get(dev) for i, dev in self.seats.items()}

    def tick_play(self, inp):
        w = self.world
        if self.demo:
            if inp.any and self.mt > 10:
                self.stop_demo()
                return
            if self.mt > TICKS * 70 or (w.won and w.clear_t > 120):
                self.stop_demo()
                return
        if self.paused:
            self._tick_pause(inp)
            return
        if not self.demo:
            for dev, s in inp.devs.items():
                if not s.start:
                    continue
                idx = next((i for i, d in self.seats.items() if d == dev), None)
                if idx is None:
                    self.join(dev)
                else:
                    p = w.player(idx)
                    if p is not None and p.state == "out":
                        self.continue_player(p)
                    elif not w.won:
                        self.paused = True
                        self.pause_i = 0
                        self.audio.play("select", gap=1)
                        return
        w.tick(self.player_inputs(inp))
        if not self.settings["shake"]:
            w.fx.shake = 0
        self.on_events(w.events)
        w.events.clear()
        for b in self.banners:
            b[2] -= 1
        self.banners = [b for b in self.banners if b[2] > 0]
        if self.demo:
            for p in w.players:
                p.lives = max(p.lives, 5)
            return
        if w.won and w.clear_t > 170:
            self.start_tally()
            return
        if w.players and all(p.state == "out" for p in w.players):
            self.set_mode("continue")
            self.cont_t = 10 * TICKS + TICKS - 1
            self.audio.song(None)

    def join(self, dev):
        free = next((i for i in (0, 1) if i not in self.seats), None)
        if free is None:
            return
        self.seats[free] = dev
        self.carry[free] = self.new_carry()
        p = self.world.add_player(free, dev, self.lives())
        p.invuln = 150
        self.audio.play("join", gap=1)
        self.banner("%s JOINS!" % PLAYER_NAMES[free], PLAYER_COL[free], 80, 2, 150)

    def continue_player(self, p):
        p.lives = self.lives()
        self.carry.setdefault(p.idx, self.new_carry())["cont"] += 1
        p.respawn(self.world)
        self.audio.play("join", gap=1)

    # ---- events: sounds, LEDs, banners
    YELPS = ["yelp0", "yelp1", "yelp2", "yelp3"]

    def on_events(self, events):
        a = self.audio
        w = self.world
        for kind, d in events:
            led = None
            if kind == "shot":
                a.play(d.get("snd", "pistol"), 0.55 if d.get("snd") in ("hmg", "vulcan", "ray", "gatling") else 0.8,
                       gap=3 if d.get("snd") in ("hmg", "vulcan", "ray", "gatling") else 2)
                led = "shot"
            elif kind == "hit":
                a.play("hit", 0.6, gap=3)
                if w.boss is not None and d.get("big"):
                    led = "hit_boss"
            elif kind == "kill":
                if d.get("trooper"):
                    a.play("burn" if d.get("how") == "fire" else w.rng.choice(self.YELPS), 0.9, gap=5)
                elif d.get("big"):
                    a.play("boom_m", gap=3)
            elif kind == "boom":
                a.play({"s": "boom_s", "m": "boom_m", "l": "boom_l", "xl": "boom_l"}.get(d.get("size"), "boom_m"),
                       gap=3)
                led = "boom"
            elif kind in ("throw", "bounce", "stab", "swish", "ting", "alert", "panic", "hop", "engine", "planes",
                          "crash", "eshot", "esnipe", "ebazooka", "ecannon", "ethrow", "drop", "missile", "tell",
                          "charge", "arc", "suck", "enter", "exit", "vhit", "vwreck", "ammo", "points", "fix",
                          "empty", "respawn", "cannon", "splash", "roar", "thermal"):
                vol = 0.45 if kind in ("eshot", "jump", "tell", "alert") else 0.85
                a.play(kind, vol, gap=4 if kind in ("eshot", "bounce", "vhit") else 2)
                if kind == "vwreck":
                    led = "boom"
                    self.banner("EJECT!", RED, 60, 2, 150)
                elif kind == "enter":
                    self.banner(d.get("v", ""), CYAN, 70, 2, 150)
            elif kind == "jump":
                a.play("jump", 0.4, gap=4)
            elif kind == "zapboom":
                a.play("zapboom", gap=3)
                led = "zap"
            elif kind == "freed":
                a.play("freed", gap=4)
                led = "freed"
            elif kind == "weapon":
                a.play("weapon", gap=2)
                self.banner(d["name"], d.get("col", WHITE), 70, 2, 150)
                led = "weapon"
            elif kind == "oneup":
                a.play("oneup", gap=2)
                self.banner("1UP", GREEN, 70, 2, 150)
                led = "oneup"
            elif kind == "pdead":
                a.play("pdead", gap=2)
                led = "pdead"
            elif kind == "go":
                a.play("go", gap=2)
                led = "go"
            elif kind == "boss":
                a.song("boss")
                a.play("warn", gap=2)
                self.banner("WARNING", RED, 150, 3, 96)
                self.banner(d.get("name", ""), WHITE, 150, 1, 126)
            elif kind == "boss_in":
                a.play("phase", 0.6, gap=2)
            elif kind == "phase":
                a.play("phase", gap=2)
                led = "phase"
            elif kind == "bossdie":
                a.play("bossdie", gap=2)
                led = "bossdie"
            elif kind == "midclear":
                a.song(MISSIONS[self.mission]["song"])
            elif kind == "clear":
                a.jingle("clear")
                led = "clear"
                self.banner("AREA SECURED", GOLD, 170, 2, 110)
            elif kind in ("mjump", "mland", "mstomp", "mpunch"):
                a.play({"mjump": "jump", "mland": "vhit", "mstomp": "boom_m", "mpunch": "stab"}[kind], 0.8, gap=3)
            if led:
                self.led_events.append((led, d))

    # ---- pause
    PAUSE_ITEMS = ["RESUME", "RESTART MISSION", "QUIT TO TITLE"]

    def _tick_pause(self, inp):
        self.menu_i = self.pause_i
        self.menu_move(inp, len(self.PAUSE_ITEMS))
        self.pause_i = self.menu_i
        if inp.back or inp.start:
            self.paused = False
            return
        if not inp.confirm:
            return
        item = self.PAUSE_ITEMS[self.pause_i]
        self.audio.play("select", gap=1)
        self.paused = False
        if item == "RESTART MISSION":
            self.start_mission()
        elif item == "QUIT TO TITLE":
            self.world = None
            self.set_mode("title")
            self.audio.song("title")

    # ---- continue
    def tick_continue(self, inp):
        w = self.world
        w.tick({})
        w.events.clear()
        for dev, s in inp.devs.items():
            if s.start or s.confirm:
                idx = next((i for i, d in self.seats.items() if d == dev), None)
                if idx is None and len(self.seats) < 2:
                    self.join(dev)
                    self.set_mode("play")
                    self.audio.song(MISSIONS[self.mission]["song"] if w.boss is None else "boss")
                    return
                if idx is not None:
                    self.continue_player(w.player(idx))
                    self.set_mode("play")
                    self.audio.song(MISSIONS[self.mission]["song"] if w.boss is None else "boss")
                    return
        self.cont_t -= 1
        if self.cont_t % TICKS == 0:
            self.audio.play("count", gap=1)
        if self.cont_t <= 0 or (inp.back and self.mt > 30):
            self.finish(False)

    def draw_continue(self):
        self.draw_play()
        s = self.base
        self.shade(120)
        font.draw(s, "CONTINUE?", W // 2, 110, WHITE, 3, align="center")
        n = max(0, self.cont_t // TICKS)
        font.draw(s, str(n), W // 2, 146, RED if n < 4 else GOLD, 5, align="center")
        if (self.mt // 20) % 2:
            font.draw(s, "PRESS START", W // 2, 210, WHITE, align="center")

    # ---- the mission's over
    def start_tally(self):
        w = self.world
        rows = []
        for p in w.players:
            bonus = CLEAR_BONUS * (self.mission + 1)
            th = (p.threads - self.carry.get(p.idx, {}).get("threads", 0))
            rows.append({"idx": p.idx, "kills": p.kills - self.carry.get(p.idx, {}).get("kills", 0), "threads": th,
                         "tbonus": th * THREAD_BONUS, "cbonus": bonus, "shown": 0})
        self.tally = rows
        self.set_mode("tally")
        if not self.practice:
            self.save.data["reached"] = max(self.save.data.get("reached", 1), min(5, self.mission + 2))
            self.save.write()

    def tick_tally(self, inp):
        if self.mt == 1:
            self.audio.song(None)
        if 60 < self.mt < 200 and self.mt % 4 == 0:
            self.audio.play("tally", gap=1)
        if (inp.confirm and self.mt > 60) or self.mt > TICKS * 7:
            w = self.world
            for r in self.tally:
                p = w.player(r["idx"])
                p.add_points(w, r["tbonus"] + r["cbonus"])
            for p in w.players:
                c = self.carry.setdefault(p.idx, self.new_carry())
                c["points"], c["kills"], c["threads"] = p.points, p.kills, p.threads
                c["lives"] = p.lives if p.state != "out" else self.lives()
            if self.practice or self.demo:
                self.world = None
                self.set_mode("title")
                self.audio.song("title")
            elif self.mission + 1 < len(MISSIONS):
                self.mission += 1
                self.start_mission()
            else:
                self.set_mode("ending")
                self.audio.song("ending")

    def draw_tally(self):
        s = self.base
        self.world.draw(s)
        self.shade(170)
        font.draw(s, "MISSION %d" % (self.mission + 1), W // 2, 40, GOLD, 2, align="center")
        font.draw(s, "CLEARED", W // 2, 62, GOLD, 3, align="center")
        t = self.mt
        for k, r in enumerate(self.tally):
            x0 = 16
            y = 110 + k * 84
            col = PLAYER_COL[r["idx"]]
            font.draw(s, PLAYER_NAMES[r["idx"]], x0, y, col, 2)
            rows = [("KILLS", str(r["kills"])), ("THREADS SAVED", "%d x %d" % (r["threads"], THREAD_BONUS)),
                    ("CLEAR BONUS", str(r["cbonus"]))]
            for i, (a, b) in enumerate(rows):
                if t > 40 + i * 30:
                    font.draw(s, a, x0, y + 22 + i * 12, GREY)
                    font.draw(s, b, W - 16, y + 22 + i * 12, WHITE, align="right")
        if t > 150 and (t // 20) % 2:
            font.draw(s, "PRESS A", W // 2, H - 24, WHITE, align="center")

    def finish(self, won):
        """The game's over (or all five missions are done): results, then initials if it made the table."""
        w = self.world
        entries = []
        if not self.practice and not self.demo and w is not None:
            for p in w.players:
                c = self.carry.get(p.idx, self.new_carry())
                e = {"score": p.points, "name": "???", "mission": 6 if won else self.mission + 1,
                     "cont": c.get("cont", 0), "diff": self.settings["diff"][0], "p": p.idx}
                if self.save.qualifies("arcade", e):
                    entries.append(e)
        self.over = {"won": won, "scores": [(p.idx, p.points) for p in w.players] if w is not None else []}
        self.entry_queue = entries
        self.set_mode("over")
        if not won:
            self.audio.jingle("over")

    def tick_over(self, inp):
        if (inp.confirm and self.mt > 60) or self.mt > TICKS * 8:
            self.next_entry()

    def next_entry(self):
        if self.entry_queue:
            self.entry_e = self.entry_queue.pop(0)
            self.entry = [0, 0, 0]
            self.entry_i = 0
            self.set_mode("entry")
        else:
            self.world = None
            self.set_mode("scores" if self.over and any(sc for _, sc in self.over["scores"]) else "title")
            self.audio.song("title")

    def draw_over(self):
        s = self.base
        if self.world is not None:
            self.world.draw(s)
        self.shade(180)
        o = self.over
        if o["won"]:
            font.draw(s, "ALL MISSIONS", W // 2, 80, GOLD, 2, align="center")
            font.draw(s, "CLEARED", W // 2, 104, GOLD, 3, align="center")
        else:
            font.draw(s, "GAME OVER", W // 2, 90, RED, 3, align="center")
        for k, (idx, sc) in enumerate(o["scores"]):
            font.draw(s, PLAYER_NAMES[idx], 40, 160 + k * 24, PLAYER_COL[idx], 1)
            font.draw(s, "%08d" % sc, W - 40, 160 + k * 24, WHITE, 1, align="right")
        if self.mt > 60 and (self.mt // 20) % 2:
            font.draw(s, "PRESS A", W // 2, 250, GREY, align="center")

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
                e = self.entry_e
                e["name"] = "".join(self.LETTERS[i] for i in self.entry)
                self.save.add("arcade", e)
                self.audio.play("select", gap=1)
                self.next_entry()
        if inp.back and self.entry_i > 0:
            self.entry_i -= 1

    def draw_entry(self):
        s = self.base
        s.fill((0, 0, 0))
        e = self.entry_e
        col = PLAYER_COL[e.get("p", 0)]
        font.draw(s, "NEW HIGH SCORE", W // 2, 60, GOLD, 2, align="center")
        font.draw(s, PLAYER_NAMES[e.get("p", 0)], W // 2, 86, col, align="center")
        font.draw(s, "%08d" % e["score"], W // 2, 104, WHITE, 2, align="center")
        font.draw(s, "ENTER YOUR INITIALS", W // 2, 140, GREY, align="center")
        for i in range(3):
            x = W // 2 - 30 + i * 30
            sel = i == self.entry_i
            font.draw(s, self.LETTERS[self.entry[i]], x, 166, GOLD if sel else WHITE, 3, align="center")
            if sel and (self.mt // 10) % 2:
                pygame.draw.rect(s, GOLD, (x - 8, 192, 16, 2))
        font.draw(s, "UP/DOWN LETTER   A NEXT", W // 2, 230, DIM, align="center")

    def tick_ending(self, inp):
        self.title_x += 0.6
        if (inp.confirm and self.mt > 300) or self.mt > TICKS * 30:
            self.finish(True)

    def draw_ending(self):
        self.menu_bg(110)
        s = self.base
        t = self.mt
        lines = [(10, "THE GENERAL IS DOWN.", WHITE, 1), (60, "THE BUS IS OURS AGAIN.", WHITE, 1),
                 (110, "EVERY THREAD WALKS FREE.", WHITE, 1), (180, "FRONT SIDE", GOLD, 2), (200, "BUSTED", GOLD, 3)]
        y = 40
        for at, text, col, sc in lines:
            if t > at:
                font.draw(s, text, W // 2, y, col, sc, align="center")
            y += 16 if sc == 1 else 22 if sc == 2 else 30
            if at == 110:
                y += 20
        gy = H - 60
        s.fill((30, 60, 34), (0, gy, W, H - gy))
        s.fill((80, 190, 90), (0, gy, W, 2))
        x = (t * 0.6) % (W + 120) - 60
        r = self.rig
        r.draw(s, x, gy, "volt", "run", int(t / 3.5), False, gun="multicore")
        r.draw(s, x - 26, gy, "amp", "run", int(t / 3.5) + 3, False, gun="pistol")
        for i in range(4):
            r.draw(s, x - 56 - i * 18, gy, "thread", "run", int(t / 3) + i, False)
        if t > 260:
            font.draw(s, "THANKS FOR PLAYING", W // 2, H - 34, CYAN, align="center")
        if t > 300 and (t // 20) % 2:
            font.draw(s, "PRESS A", W // 2, H - 18, WHITE, align="center")

    # ================================================================ drawing the game
    def draw_play(self):
        s = self.base
        w = self.world
        w.draw(s)
        self.draw_hud(s, w)
        for text, col, life, sc, y in self.banners:
            if text == "DEMO":
                if (self.mt // 30) % 2:
                    font.draw(s, "DEMO PLAY", W // 2, H - 22, WHITE, 1, align="center")
                continue
            if life < 20 and life % 4 < 2:
                continue
            font.draw(s, text, W // 2, y, col, sc, align="center")
        if self.paused:
            self.shade(150)
            font.draw(s, "PAUSED", W // 2, 100, WHITE, 3, align="center")
            self.menu_i = self.pause_i
            self.draw_menu(self.PAUSE_ITEMS, 150, 16)

    def hud_icons(self):
        ic = self.cache.get("hud_icons")
        if ic is None:
            g = grenade_sprite()
            heads = []
            for col in PLAYER_COL:
                h = pygame.Surface((7, 7), pygame.SRCALPHA)
                h.fill(INK, (0, 0, 7, 7))
                h.fill((240, 190, 150), (1, 2, 5, 4))
                h.fill(col, (1, 1, 5, 2))
                h.fill(INK, (4, 3, 1, 1))
                heads.append(h)
            ic = self.cache["hud_icons"] = {"gren": g, "heads": heads}
        return ic

    def hud_row(self, p, idx, ic):
        """Weapon and ammo (or the vehicle and its shells), grenades, lives."""
        row = pygame.Surface((W // 2 + 10, 9), pygame.SRCALPHA)
        v = p.vehicle
        if v is not None:
            text = v.name + (" x%d" % v.shells if hasattr(v, "shells") else "")
            col = CYAN
        else:
            wp = WEAPONS[p.weapon]
            text = wp["name"] if p.ammo is None else "%s %d" % (wp["name"], p.ammo)
            col = WEAPON_COL.get(p.weapon, WHITE) if p.weapon != "pistol" else GREY
        font.draw(row, text, 0, 1, col, font="tiny")
        x = font.width(text, 1, "tiny") + 4
        row.blit(ic["gren"], (x, 0))
        x += ic["gren"].get_width() + 1
        font.draw(row, str(p.bombs), x, 1, WHITE, font="tiny")
        x += font.width(str(p.bombs), 1, "tiny") + 4
        for i in range(min(p.lives, 4)):
            row.blit(ic["heads"][idx], (x, 1))
            x += 8
        if p.lives > 4:
            font.draw(row, "+%d" % (p.lives - 4), x, 1, WHITE, font="tiny")
            x += font.width("+%d" % (p.lives - 4), 1, "tiny")
        return row.subsurface((0, 0, min(row.get_width(), x), 9))

    def draw_hud(self, s, w):
        ic = self.hud_icons()
        self.shade(90, (0, 0, W, 28))
        for idx in (0, 1):
            right = idx == 1
            x = W - 4 if right else 4
            al = "right" if right else "left"
            col = PLAYER_COL[idx]
            p = w.player(idx)
            if p is None:
                if not self.demo and (self.mt // 30) % 2:
                    font.draw(s, "2P PRESS START" if right else "1P PRESS START", x, 4, scale_rgb(col, 0.8),
                              align=al, font="tiny")
                continue
            font.draw(s, "%s %07d" % ("1P" if idx == 0 else "2P", p.points), x, 3, col, align=al)
            if p.state == "out":
                if (self.mt // 20) % 2:
                    font.draw(s, "CONTINUE? START", x, 15, WHITE, align=al, font="tiny")
                continue
            row = self.hud_row(p, idx, ic)
            s.blit(row, (x - row.get_width() if right else x, 13))
            v = p.vehicle
            if v is not None:
                k = max(0.0, v.hp / v.max_hp)
                bw = 44
                bx = W - 4 - bw if right else 4
                s.fill(INK, (bx - 1, 22, bw + 2, 4))
                s.fill((60, 60, 70), (bx, 23, bw, 2))
                s.fill(GREEN if k > 0.5 else ORANGE if k > 0.25 else RED, (bx, 23, int(bw * k), 2))
        # the boss's health
        b = w.boss
        if b is not None and b.state != "enter" and not b.gone:
            k = max(0.0, b.hp / b.max_hp)
            y = H - 16
            self.shade(110, (0, y - 10, W, 26))
            font.draw(s, b.name, W // 2, y - 8, WHITE, align="center", font="tiny")
            s.fill(INK, (19, y - 1, W - 38, 8))
            s.fill((70, 20, 30), (20, y, W - 40, 6))
            col = RED if b.phase == 1 else ORANGE if (self.mt // 4) % 2 else RED
            s.fill(col, (20, y, int((W - 40) * k), 6))
            s.fill(scale_rgb(col, 1.4), (20, y, int((W - 40) * k), 1))
        # GO
        if w.go_t and (w.go_t // 12) % 2 and not w.won:
            gx, gy = W - 34, 150
            font.draw(s, "GO", gx, gy, YELLOW, 2)
            pygame.draw.polygon(s, INK, [(gx + 24, gy - 2), (gx + 33, gy + 6), (gx + 24, gy + 14)])
            pygame.draw.polygon(s, YELLOW, [(gx + 25, gy), (gx + 31, gy + 6), (gx + 25, gy + 12)])

    # ================================================================ scores, options, how to play
    def tick_scores(self, inp):
        if inp.back or (inp.confirm and self.mt > 10):
            self.set_mode("title")
            self.menu_i = 3

    def draw_scores(self):
        self.menu_bg(175)
        s = self.base
        font.draw(s, "HIGH SCORES", W // 2, 30, GOLD, 2, align="center")
        table = self.save.data["scores"].get("arcade", [])
        if not table:
            font.draw(s, "NO SCORES YET", W // 2, 120, GREY, align="center")
        for i, e in enumerate(table):
            y = 70 + i * 22
            col = GOLD if i == 0 else WHITE
            font.draw(s, "%d." % (i + 1), 14, y, GREY)
            font.draw(s, e["name"], 34, y, col)
            font.draw(s, "%08d" % e["score"], 150, y, col, align="right")
            m = e.get("mission", 1)
            tag = "ALL CLEAR" if m > 5 else "MISSION %d" % m
            font.draw(s, tag, W - 12, y, GREY, align="right", font="tiny")
            extra = "%s  %s" % (e.get("diff", "N"), "1 CREDIT" if not e.get("cont") else "%d CONT" % e["cont"])
            font.draw(s, extra, W - 12, y + 9, DIM, align="right", font="tiny")

    def option_items(self):
        st = self.settings
        items = [("DIFFICULTY", st["diff"]), ("MUSIC", "%d" % st["music"]), ("SOUND FX", "%d" % st["sfx"]),
                 ("CRT FILTER", "ON" if st["crt"] else "OFF"), ("SCREEN SHAKE", "ON" if st["shake"] else "OFF")]
        if self.platform == "pc":
            items.append(("LED PREVIEW", "ON" if st["leds"] else "OFF"))
        items += [("CONTROLLER", "SET UP"), ("BACK", "")]
        return items

    def tick_options(self, inp):
        items = self.option_items()
        self.menu_move(inp, len(items))
        key = items[self.menu_i][0]
        st = self.settings
        d = 1 if inp.right or inp.confirm else -1 if inp.left else 0
        if inp.back or (key == "BACK" and inp.confirm):
            self.save.write()
            self.set_mode("title")
            self.menu_i = 2
            return
        if not d:
            return
        if key == "DIFFICULTY":
            i = DIFF_NAMES.index(st["diff"]) if st["diff"] in DIFF_NAMES else 1
            st["diff"] = DIFF_NAMES[(i + d) % 3]
        elif key in ("MUSIC", "SOUND FX"):
            k = "music" if key == "MUSIC" else "sfx"
            st[k] = (st[k] + 1) % 11 if inp.confirm else max(0, min(10, st[k] + d))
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

    OPTION_HELP = {"DIFFICULTY": {"EASY": "5 LIVES, SLOWER BULLETS, HALF SCORE", "NORMAL": "3 LIVES",
                                  "HARD": "TOUGHER, FASTER, MORE POINTS"},
                   "CRT FILTER": "DARK CORNERS, AND SCANLINES ON A PC", "SCREEN SHAKE": "EXPLOSIONS SHAKE THE PICTURE"}

    def draw_options(self):
        self.menu_bg(175)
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
        if isinstance(help_, dict):
            help_ = help_.get(self.settings["diff"])
        if help_:
            font.draw(s, help_, W // 2, H - 46, CYAN, align="center", font="tiny")
        pad = self.controls.pad_name if self.controls else None
        font.draw(s, ("PAD: " + pad[:30]) if pad else "NO GAMEPAD FOUND", W // 2, H - 28, DIM, align="center")

    REMAP_NAMES = {"fire": "FIRE", "jump": "JUMP", "bomb": "GRENADE", "ride": "VEHICLE IN/OUT", "start": "PAUSE"}

    def tick_remap(self, inp):
        if not self.controls or not self.controls.joys:
            if inp.back or inp.confirm or self.mt > 180:
                self.set_mode("options")
            return
        for b in self.controls.take_raw():
            act = REMAP_ORDER[self.remap_i]
            self.remap[act] = [b]
            self.remap_i += 1
            self.audio.play("select", gap=1)
            if self.remap_i >= len(REMAP_ORDER):
                m = {k: list(v) for k, v in DEFAULT_RAW.items()}
                m.update(self.remap)
                taken = {x for k in REMAP_ORDER for x in m[k]}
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
        for i, act in enumerate(REMAP_ORDER):
            y = 90 + i * 18
            done = i < self.remap_i
            col = (90, 200, 120) if done else GOLD if i == self.remap_i else DIM
            font.draw(s, self.REMAP_NAMES[act], 30, y, col)
            if done:
                font.draw(s, "BUTTON %d" % self.remap[act][0], W - 30, y, WHITE, align="right")
        if self.remap_i < len(REMAP_ORDER) and (self.mt // 15) % 2:
            font.draw(s, "PRESS: " + self.REMAP_NAMES[REMAP_ORDER[self.remap_i]], W // 2, 220, WHITE, align="center")
        font.draw(s, "THE D-PAD AND STICK MOVE: NO SET UP", W // 2, 250, DIM, align="center", font="tiny")

    HOWTO = [
        ("MOVE / AIM UP", "D-PAD / ARROWS"),
        ("CROUCH", "DOWN"),
        ("AIM DOWN", "DOWN IN THE AIR"),
        ("FIRE", "X RB R2 / Z"),
        ("JUMP", "A / X"),
        ("GRENADE", "B LB L2 / C"),
        ("VEHICLE IN/OUT", "Y / V"),
        ("PAUSE", "START / ENTER"),
    ]
    TIPS = [
        "FIRE UP CLOSE TO STAB.",
        "FREE THE HUNG THREADS (TIED UP IN",
        "  RIBBON CABLE): THEY GIVE YOU GEAR.",
        "LETTERED CRATES ARE GUNS: M P T R S Z.",
        "WALK INTO A VEHICLE AND PRESS Y.",
        "  IT TAKES THE HITS. BAIL OUT BEFORE",
        "  IT BLOWS. DOWN+JUMP: DROP THROUGH.",
        "A SECOND PAD JOINS ANY TIME: START.",
    ]

    def tick_howto(self, inp):
        if inp.back or (inp.confirm and self.mt > 10):
            self.set_mode("title")
            self.menu_i = 4

    def draw_howto(self):
        self.menu_bg(205)
        s = self.base
        font.draw(s, "HOW TO PLAY", W // 2, 8, GOLD, 2, align="center")
        for i, (k, v) in enumerate(self.HOWTO):
            y = 30 + i * 11
            font.draw(s, k, 6, y, CYAN)
            font.draw(s, v, W - 6, y, WHITE, align="right")
        for i, t in enumerate(self.TIPS):
            font.draw(s, t, 6, 126 + i * 11, GREY if t.startswith(" ") else WHITE)
        y = 126 + len(self.TIPS) * 11 + 10
        for i, k in enumerate("MPTRSZ"):
            x = 10 + (i % 3) * 76
            yy = y + (i // 3) * 16
            c = self.items.get(k)
            s.blit(c, (x, yy))
            font.draw(s, WEAPONS[k]["name"], x + c.get_width() + 3, yy + 3, WEAPON_COL[k], font="tiny")
        gy = H - 30
        self.draw_squad(s, gy, self.mt)


__all__ = ["Game", "Save"]
