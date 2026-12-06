"""The show around the cluster map: boot, title and menus, the four modes, the HUD, high scores.

ENDLESS     pick a starting speed and keep going; the drive spins up every 10 rows
CAMPAIGN    defragment a run of drives, pick up a utility after each, then face the FRAGMENTER
BENCHMARK   40 rows against the clock
VERSUS      two pads (or one against the CPU): rows you clear land on the other drive as junk

Everything is drawn at the screen's 240x320 and scaled up whole on a PC (render scale S), so the pixel
art stays crisp.
"""
import json
import math
import os
import random

import pygame

from overclock import font
from . import VERSION
from .art import Art, BossFace, DefragBG, FallingWord, legend, meter
from .audio import Audio
from .bot import DEMO, Bot
from .const import (COLS, CYAN, DIFF_SKILL, DIM, FILE_COL, GOLD, GREEN, GREY, H, HIDDEN, ORANGE, PINK, PLAYER_COL,
                    RED, ROWS, TICKS, W, WHITE, scale_rgb, speed_name)
from .controls import DEFAULT_RAW, REMAP_ORDER, merge
from .drives import DRIVES, UTILITIES, Boss, make_mess, rules_for
from .well import Act, Well

BOOT_LINES = [
    ("PITOWER BIOS V2.8", WHITE), ("", WHITE),
    ("CPU: 4 CORES ............... OK", GREY), ("MEMORY TEST .......... 8192M OK", GREY),
    ("DETECTING DRIVES ...... 6 FOUND", GREY), ("", WHITE),
    ("SCANNING DRIVE C: ...", ORANGE), ("FILES OUT OF ORDER ..... 81442", GREY),
    ("FRAGMENTATION ............ 97%", RED), ("", WHITE),
    ("RECOMMENDED ACTION:", WHITE), ("DEFRAGMENT NOW", GREEN),
]
GAME_LABELS = {"overclock": "OVERCLOCK", "overclock3d": "THIRD DIMENSION", "cacheprizes": "CACHE PRIZES",
               "rootaccess": "ROOT ACCESS", "defragged": "DEFRAGGED", "frontsidebust": "FRONT SIDE BUST"}
KINDS = ["ENDLESS", "CAMPAIGN", "BENCHMARK", "VERSUS"]
CPU_LEVELS = ["EASY", "NORMAL", "HARD"]
BENCH_ROWS = 40
PANEL = 150                     # the HUD's left edge in one-player games


def switch_label(name):
    """The title menu line for a scene the game can hand over to: the case's launcher, or another game."""
    return "LAUNCHER" if name == "launcher" else "PLAY " + GAME_LABELS.get(name, name.upper())


def clock(ticks, cs=True):
    s = ticks / TICKS
    return "%d:%02d.%02d" % (s // 60, s % 60, (s * 100) % 100) if cs else "%d:%02d" % (s // 60, s % 60)


class Save:
    TABLES = ("endless", "campaign", "bench")

    def __init__(self, path, platform):
        self.path = path
        self.data = {"scores": {}, "settings": {}, "pad": None, "drives": 1}
        try:
            with open(path) as f:
                self.data.update(json.load(f))
        except (OSError, ValueError, TypeError):
            pass
        s = self.data["settings"]
        for k, v in {"music": 6, "sfx": 8, "shake": True, "leds": True, "ghost": True, "level": 1, "cpu": "NORMAL",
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

    @staticmethod
    def key(table, e):
        return e["time"] if table == "bench" else -e["score"]

    def qualifies(self, table, e):
        t = self.data["scores"][table]
        if table != "bench" and e.get("score", 0) <= 0:
            return False
        return len(t) < 8 or self.key(table, e) < self.key(table, t[-1])

    def add(self, table, e):
        t = self.data["scores"][table]
        t.append(e)
        t.sort(key=lambda x: self.key(table, x))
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


def to_act(s):
    a = Act()
    if s is not None:
        a.left, a.right, a.down = s.left, s.right, s.down
        a.hard, a.rcw, a.rccw, a.swap, a.oc, a.chk = s.hard, s.rcw, s.rccw, s.swap, s.oc, s.chk
    return a


class Fx:
    """One board's sparks, floating words, just-set flashes and shake."""

    def __init__(self):
        self.parts = []
        self.pops = []
        self.flash = {}
        self.shake = 0.0

    def update(self):
        keep = []
        for p in self.parts:
            p[0] += p[2]
            p[1] += p[3]
            p[3] += 0.12
            p[5] -= 1
            if p[5] > 0:
                keep.append(p)
        self.parts = keep[-220:]
        for p in self.pops:
            p[2] -= 0.35 if p[4] > 20 else 0.1
            p[4] -= 1
        self.pops = [p for p in self.pops if p[4] > 0]
        for k in list(self.flash):
            self.flash[k] -= 1
            if self.flash[k] <= 0:
                del self.flash[k]
        self.shake *= 0.82

    def burst(self, x, y, col, n=6, speed=1.6, life=34):
        for _ in range(n):
            a = random.uniform(0, math.tau)
            v = random.uniform(0.3, 1.0) * speed
            self.parts.append([x, y, math.cos(a) * v, math.sin(a) * v - 1.0, col, random.randint(life // 2, life)])

    def pop(self, text, x, y, col, scale=1, life=70):
        # stack new words under older ones that are still near the start
        for p in self.pops:
            if abs(p[2] - y) < 9 * scale and p[4] > life - 20:
                y += 10 * scale
        self.pops.append([text, x, y, col, life, scale])

    def draw(self, surf):
        for x, y, _, _, col, life in self.parts:
            surf.fill(col if life > 6 else scale_rgb(col, 0.5), (int(x), int(y), 2, 2))
        for text, x, y, col, life, sc in self.pops:
            if life < 12 and life % 2:
                continue
            font.draw(surf, text, int(x), int(y), col, sc, align="center")


class View:
    """Where a well is drawn."""

    def __init__(self, x, y, cs, small=False):
        self.x, self.y, self.cs, self.small = x, y, cs, small


class Game:
    LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .-!?"

    def __init__(self, platform="pc", audio=True, save_path=None, S=1):
        self.platform = platform
        self.audio = Audio(enabled=audio)
        self.save = Save(save_path, platform)
        self.settings = self.save.data["settings"]
        self.art = Art()
        self.bg = DefragBG()
        self.word = FallingWord()
        self.base = pygame.Surface((W, H))
        self.S = 0
        self.set_scale(S)
        self._apply_volume()
        self.controls = None
        self.mode, self.mt = "boot", 0
        self.menu_i = 0
        self.kind = None
        self.wells, self.views, self.fx, self.seats, self.bots = [], [], [], [], []
        self.boss = None
        self.face = None
        self.camp = None
        self.countdown = 0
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
        self.vs_wins = [0, 0]
        self.vs_p2 = None
        self.vs_p1 = None
        self.drive_i = 0
        self.util_pick = []
        self.score_table = "endless"
        self.entry_queue = []
        self.result = None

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
        if len(self.led_events) > 60:
            del self.led_events[:-60]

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
        self.bg.update(2)
        self.bg.draw(self.base)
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

    def draw_menu(self, items, y0, step=13, sel_col=GOLD, arrows=True):
        s = self.base
        for i, item in enumerate(items):
            yy = y0 + i * step
            sel = i == self.menu_i
            font.draw(s, item, W // 2, yy, sel_col if sel else GREY, align="center")
            if sel:
                w = font.width(item)
                font.draw(s, ">", W // 2 - w // 2 - 10, yy, sel_col)
                if arrows and "<" not in item and "  " in item:
                    font.draw(s, "<", W // 2 + w // 2 + 4, yy, sel_col)

    # ================================================================ boot
    def tick_boot(self, inp):
        if inp.any and self.mt > 10:
            self.mt = 999
        if self.mt % 7 == 1 and self.mt < len(BOOT_LINES) * 7:
            self.audio.play("tick", gap=1)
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
        if self.mt > len(BOOT_LINES) * 7:              # the map comes up, scrambled
            self.bg.draw(s)
            self.shade(140)
            font.draw(s, "DEFRAGMENTING...", W // 2, H // 2 - 4, WHITE, 2, align="center")

    # ================================================================ title
    def title_items(self):
        items = list(KINDS) + ["OPTIONS", "HIGH SCORES", "HOW TO PLAY"]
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
        if item == "ENDLESS":
            self.kind = "endless"
            self.set_mode("setup")
            self.menu_i = 0
        elif item == "CAMPAIGN":
            self.set_mode("drives")
            self.drive_i = 0
        elif item == "BENCHMARK":
            self.start_bench()
        elif item == "VERSUS":
            self.vs_p1, self.vs_p2 = dev, None
            self.set_mode("vsjoin")
        elif item == "OPTIONS":
            self.set_mode("options")
        elif item == "HIGH SCORES":
            self.score_table = "endless"
            self.set_mode("scores")
        elif item == "HOW TO PLAY":
            self.set_mode("howto")
        elif any(switch_label(name) == item for name in self.switch_to):
            self.switch_requested = next(name for name in self.switch_to if switch_label(name) == item)
        elif self.platform == "pc":
            self.quit_requested = True
        else:
            self.exit_requested = True

    def draw_title(self):
        self.menu_bg(150)
        s = self.base
        lg = self.art.logo()
        y = 14
        self.shade(120, (0, 6, W, 80))
        s.blit(lg, (W // 2 - lg.get_width() // 2, y))
        self.word.draw(s, self.art, W // 2 - self.word.w // 2, y + 24, self.mt * 0.6)
        font.draw(s, "A PITOWER PUZZLER  EPISODE V", W // 2, y + 58, GREY, font="tiny", align="center")
        items = self.title_items()
        y0 = 100
        self.shade(120, (30, y0 - 8, W - 60, len(items) * 13 + 12))
        self.draw_menu(items, y0)
        blurb = {0: "HOW LONG CAN YOU KEEP UP?", 1: "SIX DRIVES. ONE FRAGMENTER.", 2: "40 ROWS. HOW FAST?",
                 3: "TWO PADS, OR YOU AGAINST THE CPU"}.get(self.menu_i)
        if blurb:
            font.draw(s, blurb, W // 2, H - 44, CYAN, font="tiny", align="center")
        best = self.save.best("endless")
        font.draw(s, "HI %08d" % (best["score"] if best else 0), W // 2, H - 30, WHITE, align="center")
        font.draw(s, "V" + VERSION, W - 4, H - 10, DIM, align="right", outline=None)
        if self.controls:
            n = len(self.controls.pads)
            if n:
                font.draw(s, "PAD OK" if n == 1 else "%d PADS" % n, 4, H - 10, (90, 200, 120), outline=None)

    # ================================================================ setting up a game
    def make_wells(self, kind, rules, seats, cols=COLS, rows=ROWS, seed=None):
        seed = random.randrange(1 << 30) if seed is None else seed
        self.kind = kind
        self.wells = [Well(cols, rows, seed=seed, rules=rules) for _ in seats]
        self.seats = list(seats)
        self.bots = [Bot(DEMO if self.demo else DIFF_SKILL[self.settings["cpu"]], seed=seed + i)
                     if seat == "cpu" else None for i, seat in enumerate(seats)]
        self.fx = [Fx() for _ in seats]
        self.views = []
        if len(seats) == 1:
            cs = max(6, min(13, 136 // cols, 242 // rows))
            bw = cols * cs
            self.views.append(View(6 + (138 - bw) // 2, 20, cs))
        else:
            cs = 8
            bw = cols * cs
            self.views = [View(8, 76, cs, True), View(W - 8 - bw, 76, cs, True)]
        self.boss = None
        self.face = None
        self.paused = False
        self.countdown = 100
        self.result = None

    def start_endless(self, dev=None):
        self.demo = False
        self.make_wells("endless", {"level": self.settings["level"]}, [dev or "all"])
        self.set_mode("play")
        self.audio.song("endless")

    def start_bench(self):
        self.demo = False
        self.make_wells("bench", {"level": 1, "level_up": False, "goal_rows": BENCH_ROWS}, ["all"])
        self.set_mode("play")
        self.audio.song("bench")

    def start_versus(self, p2):
        self.demo = False
        seed = random.randrange(1 << 30)
        self.make_wells("versus", {"level": 3, "versus": True, "chk": 1}, [self.vs_p1, p2], seed=seed)
        self.set_mode("play")
        self.audio.song("versus")

    def start_demo(self):
        self.demo = True
        self.demo_n += 1
        if self.demo_n % 2:
            self.make_wells("endless", {"level": 5}, ["cpu"])
            w = self.wells[0]
            make_mess(w, 5, 0, random.Random())
        else:
            self.make_wells("versus", {"level": 4, "versus": True}, ["cpu", "cpu"])
        self.countdown = 30
        self.set_mode("play")

    # ---------------------------------------------------------------- the campaign
    def start_campaign(self, at, practice):
        self.demo = False
        self.camp = {"utils": {}, "restores": 2, "score": 0, "time": 0, "practice": practice, "start": at}
        self.start_drive(at)

    def start_drive(self, i):
        d = DRIVES[i]
        self.drive_i = i
        c = self.camp
        rules = rules_for(d, c["utils"])
        self.make_wells("campaign", rules, ["all"], cols=d["cols"], rows=d["rows"])
        w = self.wells[0]
        rng = random.Random(w.seed)
        c["frags"] = make_mess(w, d["junk"], d["bad"], rng)
        if d.get("boss"):
            self.boss = Boss(rng)
            self.face = BossFace()
        self.set_mode("intro")
        self.audio.song("boss" if d.get("boss") else "drive2" if i >= 3 else "drive")

    def tick_intro(self, inp):
        self.bg.update(4)
        if (inp.confirm or inp.start) and self.mt > 30 or self.mt > TICKS * 6:
            self.set_mode("play")

    def draw_intro(self):
        self.menu_bg(170)
        s = self.base
        d = DRIVES[self.drive_i]
        boss = d.get("boss")
        font.draw(s, "DRIVE %s:" % d["key"], W // 2, 60, RED if boss else CYAN, 2, align="center")
        font.draw(s, d["name"], W // 2, 84, WHITE, 2, align="center")
        font.draw(s, d["blurb"], W // 2, 110, GREY, align="center")
        if boss:
            self.face.update(1, 0)
            self.face.draw(s, self.art, W // 2 - 48, 132, 6, self.mt / TICKS)
            font.draw(s, "CLEAR ROWS TO WEAR IT DOWN", W // 2, 214, GOLD, align="center")
            font.draw(s, "IT FIGHTS BACK", W // 2, 228, RED, align="center")
        else:
            rows = [("MAP", "%dx%d" % (d["cols"], d["rows"])), ("SPEED", speed_name(d["level"])),
                    ("FILES", str(d["files"])), ("FRAGMENTED ROWS", str(d["junk"])),
                    ("BAD SECTORS", str(d["bad"])), ("PAR", "%d:%02d" % (d["par"] // 60, d["par"] % 60))]
            for i, (k, v) in enumerate(rows):
                font.draw(s, k, 40, 136 + i * 14, GREY)
                font.draw(s, v, W - 40, 136 + i * 14, WHITE, align="right")
            font.draw(s, "CLEAR EVERY GREY CLUSTER", W // 2, 232, GOLD, align="center")
        c = self.camp
        if not c["practice"]:
            font.draw(s, "RESTORE POINTS %d" % c["restores"], W // 2, 256, GREEN, align="center")
        if (self.mt // 20) % 2:
            font.draw(s, "PRESS A", W // 2, 284, WHITE, align="center")

    def tick_drives(self, inp):
        self.bg.update(2)
        top = min(len(DRIVES), self.save.data.get("drives", 1))
        n = len(DRIVES) + 1
        self.menu_move(inp, n)
        if inp.back:
            self.set_mode("title")
            self.menu_i = 1
            return
        if not inp.confirm:
            return
        if self.menu_i == len(DRIVES):
            self.set_mode("title")
            self.menu_i = 1
            return
        if self.menu_i >= top:
            self.audio.play("bad", gap=1)
            return
        self.audio.play("select", gap=1)
        self.start_campaign(self.menu_i, practice=self.menu_i > 0)

    def draw_drives(self):
        self.menu_bg(175)
        s = self.base
        font.draw(s, "CAMPAIGN", W // 2, 22, GOLD, 2, align="center")
        font.draw(s, "MY COMPUTER", W // 2, 44, GREY, align="center")
        top = min(len(DRIVES), self.save.data.get("drives", 1))
        for i, d in enumerate(DRIVES):
            y = 66 + i * 30
            sel = i == self.menu_i
            locked = i >= top
            col = DIM if locked else (RED if d.get("boss") else CYAN)
            box = pygame.Rect(24, y, W - 48, 26)
            pygame.draw.rect(s, (30, 26, 60) if sel else (14, 14, 30), box)
            pygame.draw.rect(s, GOLD if sel else (50, 46, 90), box, 1)
            # a little drive icon
            pygame.draw.rect(s, scale_rgb(col, 0.6), (30, y + 6, 22, 14))
            pygame.draw.rect(s, col, (30, y + 6, 22, 14), 1)
            s.fill(GREEN if not locked and (self.mt // 6 + i) % 9 == 0 else (40, 60, 40), (46, y + 15, 3, 2))
            font.draw(s, "%s:" % d["key"], 58, y + 4, col)
            font.draw(s, "LOCKED" if locked else d["name"], 76, y + 4, DIM if locked else WHITE)
            if not locked:
                tag = "START CAMPAIGN" if i == 0 else "PRACTICE"
                font.draw(s, tag, 76, y + 15, GOLD if sel else GREY, font="tiny")
        y = 66 + len(DRIVES) * 30 + 6
        sel = self.menu_i == len(DRIVES)
        font.draw(s, "BACK", W // 2, y, GOLD if sel else GREY, align="center")
        if sel:
            font.draw(s, ">", W // 2 - 22, y, GOLD)

    # ---------------------------------------------------------------- versus: who's playing
    def tick_vsjoin(self, inp):
        self.bg.update(2)
        for dev, sn in inp.devs.items():
            if dev != self.vs_p1 and (sn.start or sn.confirm) and self.vs_p2 is None:
                self.vs_p2 = dev
                self.audio.play("oneup", gap=1)
                return
        p1 = inp.devs.get(self.vs_p1)
        if p1 is None:                     # 1P's pad went away: whoever presses next is 1P
            if inp.confirm:
                self.vs_p1 = self.confirm_dev(inp)
            return
        if self.vs_p2 is None and (p1.left or p1.right) and (inp.left or inp.right):
            i = CPU_LEVELS.index(self.settings["cpu"])
            self.settings["cpu"] = CPU_LEVELS[(i + (1 if inp.right else -1)) % 3]
            self.audio.play("menu", gap=1)
        if inp.back:
            if self.vs_p2 is not None:
                self.vs_p2 = None
            else:
                self.set_mode("title")
                self.menu_i = 3
            return
        if (p1.start or p1.confirm) and self.mt > 10:
            self.vs_wins = [0, 0]
            self.save.write()
            self.start_versus(self.vs_p2 or "cpu")

    def draw_vsjoin(self):
        self.menu_bg(170)
        s = self.base
        font.draw(s, "VERSUS", W // 2, 30, GOLD, 2, align="center")
        font.draw(s, "ROWS YOU CLEAR LAND ON THEIR", W // 2, 58, GREY, align="center", font="tiny")
        font.draw(s, "DRIVE AS JUNK. FIRST TO 2 WINS.", W // 2, 66, GREY, align="center", font="tiny")
        for i in range(2):
            x = 64 + i * 112
            box = pygame.Rect(x - 50, 90, 100, 120)
            pygame.draw.rect(s, (16, 16, 36), box)
            pygame.draw.rect(s, PLAYER_COL[i], box, 1)
            font.draw(s, "%dP" % (i + 1), x, 98, PLAYER_COL[i], 2, align="center")
            if i == 0:
                who = "KEYBOARD" if self.vs_p1 == "kb" else "PAD"
                font.draw(s, who, x, 130, WHITE, align="center")
                font.draw(s, "READY", x, 150, GREEN, align="center")
            elif self.vs_p2 is not None:
                font.draw(s, "KEYBOARD" if self.vs_p2 == "kb" else "PAD", x, 130, WHITE, align="center")
                font.draw(s, "READY", x, 150, GREEN, align="center")
            else:
                font.draw(s, "CPU", x, 124, WHITE, align="center")
                font.draw(s, "< %s >" % self.settings["cpu"], x, 140, GOLD, align="center")
                if (self.mt // 20) % 2:
                    font.draw(s, "OR PRESS A", x, 170, GREY, align="center", font="tiny")
                    font.draw(s, "ON ANOTHER PAD", x, 178, GREY, align="center", font="tiny")
        font.draw(s, "1P: START TO PLAY", W // 2, 232, WHITE, align="center")
        font.draw(s, "B: BACK", W // 2, 248, DIM, align="center")

    # ---------------------------------------------------------------- endless: starting speed
    def tick_setup(self, inp):
        self.bg.update(2)
        st = self.settings
        if inp.left or inp.right:
            st["level"] = max(1, min(15, st["level"] + (1 if inp.right else -1)))
            self.audio.play("menu", gap=1)
        if inp.back:
            self.set_mode("title")
            return
        if inp.confirm and self.mt > 5:
            self.save.write()
            self.start_endless()

    def draw_setup(self):
        self.menu_bg(170)
        s = self.base
        font.draw(s, "ENDLESS", W // 2, 40, GOLD, 2, align="center")
        font.draw(s, "STARTING SPEED", W // 2, 100, GREY, align="center")
        lv = self.settings["level"]
        font.draw(s, "< %d >" % lv, W // 2, 120, WHITE, 3, align="center")
        font.draw(s, speed_name(lv), W // 2, 150, CYAN, 2, align="center")
        font.draw(s, "THE DRIVE SPINS UP EVERY 10 ROWS", W // 2, 190, GREY, align="center", font="tiny")
        font.draw(s, "A: START    B: BACK", W // 2, 250, DIM, align="center")

    # ================================================================ playing
    def acts(self, inp):
        out = []
        for i, w in enumerate(self.wells):
            seat = self.seats[i]
            if self.demo or seat == "cpu":
                out.append(self.bots[i].act(w) if self.bots[i] else Act())
            elif seat == "all" or len(self.wells) == 1:
                out.append(to_act(merge(inp.devs.values())))
            else:
                out.append(to_act(inp.devs.get(seat)))
        return out

    def tick_play(self, inp):
        for f in self.fx:
            f.update()
        if self.face is not None and self.boss is not None:
            self.face.update(self.boss.phase, self.boss.hurt)
        if self.demo:
            if inp.any or self.mt > TICKS * 45 or any(w.dead for w in self.wells):
                self.demo = False
                self.set_mode("title")
                self.audio.song("title")
            else:
                self._advance(inp)
            return
        if self.paused:
            self._tick_pause(inp)
            return
        if inp.start and self.countdown <= 0 and not self.result:
            self.paused = True
            self.pause_i = 0
            self.audio.play("menu", gap=1)
            return
        self._advance(inp)

    def _advance(self, inp):
        if self.countdown > 0:
            self.countdown -= 1
            if self.countdown in (90, 60, 30) and not self.demo:
                self.audio.play("tick", gap=1)
            if self.countdown == 0 and not self.demo:
                self.audio.play("select", gap=1)
            return
        if self.result:
            self._tick_result()
            return
        acts = self.acts(inp)
        for i, w in enumerate(self.wells):
            w.tick(acts[i])
            self.on_events(i, w.events)
        if self.kind == "versus":
            a, b = self.wells
            if a.sent and not b.dead:
                b.incoming.append(a.sent)
            if b.sent and not a.dead:
                a.incoming.append(b.sent)
        if self.boss is not None:
            w = self.wells[0]
            n0 = len(w.events)
            self.boss.tick(w)
            for kind, d in self.boss.events:
                self.on_boss(kind, d)
            self.on_events(0, w.events[n0:])    # the boss's attacks land as the well's own events
            if self.boss.dead:
                w.won = True
        self.check_end()

    def check_end(self):
        if self.result:
            return
        ws = self.wells
        if self.kind == "versus":
            dead = [i for i, w in enumerate(ws) if w.dead]
            if dead:
                self.result = ("vsround", 1 - dead[0] if len(dead) == 1 else -1)
        elif ws[0].dead:
            self.result = ("diskfull", 0)
        elif ws[0].won:
            self.result = ("bench" if self.kind == "bench" else "bossdown" if self.boss else "dug", 0)
        if self.result:
            self.rt = 0
            if self.result[0] == "vsround" and self.result[1] >= 0:
                self.vs_wins[self.result[1]] += 1
                self.audio.jingle("clear" if self.seats[self.result[1]] != "cpu" else "over")
            elif self.result[0] == "diskfull":
                self.audio.song(None)
                self.audio.play("diskfull", gap=1)
            elif self.result[0] in ("bench", "dug", "bossdown"):
                self.audio.jingle("clear")

    def _tick_result(self):
        self.rt += 1
        kind, who = self.result
        if kind == "diskfull" and self.rt == 60:
            self.audio.jingle("over")
        if self.rt < (150 if kind in ("diskfull", "vsround") else 120):
            return
        if kind == "vsround":
            if max(self.vs_wins) >= 2:
                self.set_mode("vsover")
                self.menu_i = 0
            else:
                self.start_versus(self.seats[1])
            return
        if kind == "diskfull":
            if self.kind == "campaign" and not self.camp["practice"] and self.camp["restores"] > 0:
                self.set_mode("restore")
            else:
                self.finish()
            return
        if kind == "bench":
            self.finish()
        elif kind == "dug":
            self.make_tally()
        elif kind == "bossdown":
            self.make_tally()

    # ---------------------------------------------------------------- events -> sound, effects, LEDs
    def cell_xy(self, i, x, y):
        v = self.views[i]
        return v.x + x * v.cs + v.cs // 2, v.y + (y - HIDDEN) * v.cs + v.cs // 2

    def on_events(self, i, events):
        fx, v, w = self.fx[i], self.views[i], self.wells[i]
        quiet = self.demo
        play = (lambda *a, **k: None) if quiet else self.audio.play
        bw = w.cols * v.cs
        cx = v.x + bw // 2
        for kind, d in events:
            if kind == "move":
                play("move", 0.6, gap=1)
            elif kind == "rotate":
                play("rotate", gap=1)
            elif kind == "land":
                play("land", gap=2)
            elif kind == "lock":
                play("lock", gap=1)
                for c in d["cells"]:
                    fx.flash[c] = 8
            elif kind == "hard":
                play("hard", gap=1)
                if self.settings["shake"]:
                    fx.shake = max(fx.shake, 2.0)
                for x, y in d["cells"]:
                    if (x, y + 1) not in d["cells"]:
                        px, py = self.cell_xy(i, x, y)
                        fx.burst(px, py + v.cs // 2, FILE_COL[d["file"]], 2, 1.0, 16)
            elif kind == "clear":
                n, c = d["n"], d["chain"]
                play("clear%d" % min(5, n), gap=1)
                if c > 1:
                    play("chain%d" % min(6, c), gap=1)
                    fx.pop("DEFRAG PASS x%d" % c, cx, v.y + 40, GOLD, 1 if v.small else 1)
                for y in d["rows"]:
                    for x in range(0, w.cols, 2 if v.small else 1):
                        px, py = self.cell_xy(i, x, y)
                        val = w.board.g[y][x]
                        fx.burst(px, py, FILE_COL[val] if 0 <= val < len(FILE_COL) else GREY, 1, 1.8, 30)
                ry = self.cell_xy(i, 0, d["rows"][0])[1]
                fx.pop("+%d" % d["pts"], cx, ry - 6, WHITE)
                if d.get("whole"):
                    play("whole", gap=1)
                    fx.pop("WHOLE FILE!", cx, ry - 18, GOLD, 1)
                elif d["contig"]:
                    play("contig", gap=1)
                    fx.pop("CONTIGUOUS!", cx, ry - 18, CYAN, 1)
                if n >= 4 and not v.small:
                    fx.pop(("", "", "", "", "QUAD WRITE!", "PENTA WRITE!")[min(5, n)], cx, ry - 30, PINK)
                self.led_events.append((i, "clear", d))
                if self.boss is not None:
                    self.boss.hit(self.boss.damage(d) * (2 if w.oc_t > 0 else 1))
                if self.settings["shake"] and n >= 3:
                    fx.shake = max(fx.shake, 1.5 + n * 0.5)
            elif kind == "allclear":
                play("allclear", gap=1)
                fx.pop("DISK", cx, v.y + 70, GOLD, 2, 120)
                fx.pop("DEFRAGMENTED", cx, v.y + 90, GOLD, 1, 120)
                self.led_events.append((i, "allclear", d))
            elif kind == "levelup":
                play("levelup", gap=1)
                fx.pop("SPEED UP: " + speed_name(d["level"]), cx, v.y + 110, GREEN)
                self.led_events.append((i, "levelup", d))
            elif kind == "oc":
                play("oc", gap=1)
                fx.pop("OVERCLOCK!", cx, v.y + 60, ORANGE, 1 if v.small else 2)
                self.led_events.append((i, "oc", d))
            elif kind == "chkdsk":
                play("chkdsk", gap=1)
                fx.pop("CHKDSK", cx, v.y + 50, ORANGE, 2 if not v.small else 1)
                self.led_events.append((i, "chkdsk", d))
            elif kind == "chkdsk_wipe":
                play("wipe", gap=1)
                if self.settings["shake"]:
                    fx.shake = max(fx.shake, 4.0)
                for x in range(w.cols):
                    px, py = self.cell_xy(i, x, w.board.h - 2)
                    fx.burst(px, py, ORANGE, 3, 2.2, 30)
            elif kind == "chk_up":
                play("oneup", gap=1)
                fx.pop("+1 CHKDSK", cx, v.y + 130, ORANGE)
            elif kind == "swap":
                play("swap", gap=1)
            elif kind == "garbage":
                play("garbage", gap=1)
                if self.settings["shake"]:
                    fx.shake = max(fx.shake, 2.5)
                self.led_events.append((i, "garbage", d))
            elif kind == "bad":
                play("bad", gap=1)
                for x, y in d["cells"]:
                    px, py = self.cell_xy(i, x, y)
                    fx.burst(px, py, RED, 6, 1.5, 24)
                self.led_events.append((i, "bad", d))
            elif kind == "dead":
                self.led_events.append((i, "dead", d))

    def on_boss(self, kind, d):
        fx, v = self.fx[0], self.views[0]
        cx = v.x + self.wells[0].cols * v.cs // 2
        if kind == "boss_warn":
            self.audio.play("warn", gap=1)
        elif kind == "boss_attack":
            a = d["attack"]
            self.audio.play({"SPIN UP": "spinup", "SCRAMBLE": "scramble"}.get(a, "bosshit"), gap=1)
            fx.pop(a + "!", cx, v.y + 100, PINK, 1, 80)
        elif kind == "boss_hit":
            self.audio.play("bosshit", gap=1)
            self.led_events.append((None, "boss_hit", d))
        elif kind == "boss_dead":
            self.audio.play("boom_l", gap=1)
            self.audio.play("allclear", gap=1)

    # ---------------------------------------------------------------- pause
    PAUSE_ITEMS = ["RESUME", "RESTART", "QUIT TO TITLE"]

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
        if item == "RESTART":
            self.restart()
        elif item == "QUIT TO TITLE":
            self.set_mode("title")
            self.audio.song("title")

    def restart(self):
        k = self.kind
        if k == "endless":
            self.start_endless(self.seats[0])
        elif k == "bench":
            self.start_bench()
        elif k == "versus":
            self.vs_wins = [0, 0]
            self.start_versus(self.seats[1])
        elif k == "campaign":
            self.start_drive(self.drive_i)

    # ---------------------------------------------------------------- the end of a game
    def finish(self):
        """A one-player game is over: the results, then initials if it made the table."""
        w = self.wells[0]
        k = self.kind
        if k == "endless":
            e = {"score": w.score, "level": w.level, "rows": w.lines, "name": "???"}
            table = "endless"
        elif k == "bench":
            done = w.won
            e = {"time": w.ticks, "pieces": w.pieces, "name": "???"} if done else None
            table = "bench"
        else:
            c = self.camp
            if c["practice"]:
                e = None
            else:
                e = {"score": c["score"] + (w.score if not w.won else 0), "drive": DRIVES[self.drive_i]["key"],
                     "name": "???"}
            table = "campaign"
        self.over = {"table": table, "entry": e, "won": w.won, "kind": k}
        self.set_mode("over")

    def tick_over(self, inp):
        self.bg.update(2)
        if (inp.confirm and self.mt > 50) or self.mt > TICKS * 10:
            o = self.over
            if o["entry"] and self.save.qualifies(o["table"], o["entry"]):
                self.entry = [0, 0, 0]
                self.entry_i = 0
                self.set_mode("entry")
            else:
                self.score_table = o["table"]
                self.set_mode("scores" if o["entry"] else "title")
                self.audio.song("title")

    def draw_over(self):
        self.menu_bg(190)
        s = self.base
        o = self.over
        w = self.wells[0]
        if o["kind"] == "bench" and o["won"]:
            font.draw(s, "BENCHMARK", W // 2, 70, GOLD, 2, align="center")
            font.draw(s, "COMPLETE", W // 2, 92, GOLD, 2, align="center")
            font.draw(s, clock(w.ticks), W // 2, 130, WHITE, 3, align="center")
            pps = w.pieces / max(1, w.ticks / TICKS)
            font.draw(s, "%d FRAGMENTS  %.2f A SECOND" % (w.pieces, pps), W // 2, 170, GREY, align="center")
            best = self.save.best("bench")
            if best:
                font.draw(s, "BEST " + clock(best["time"]), W // 2, 190, CYAN, align="center")
            return
        if o["kind"] == "campaign" and o["won"]:
            font.draw(s, "CAMPAIGN", W // 2, 70, GOLD, 2, align="center")
            font.draw(s, "COMPLETE", W // 2, 92, GOLD, 2, align="center")
            font.draw(s, "%08d" % (o["entry"]["score"] if o["entry"] else 0), W // 2, 130, WHITE, 2,
                      align="center")
            return
        font.draw(s, "DISK FULL", W // 2, 70, RED, 3, align="center")
        if o["kind"] == "endless":
            font.draw(s, "%08d" % w.score, W // 2, 120, WHITE, 2, align="center")
            rows = [("SPEED", speed_name(w.level)), ("ROWS", str(w.lines)), ("BEST PASS", "x%d" % max(1, w.best_chain)),
                    ("CONTIGUOUS", str(w.contigs))]
        elif o["kind"] == "bench":
            rows = [("ROWS", "%d / %d" % (w.lines, BENCH_ROWS)), ("TIME", clock(w.ticks))]
        else:
            d = DRIVES[self.drive_i]
            sc = o["entry"]["score"] if o["entry"] else w.score
            font.draw(s, "%08d" % sc, W // 2, 120, WHITE, 2, align="center")
            rows = [("DRIVE", "%s: %s" % (d["key"], d["name"])), ("LEFT TO CLEAR", "%d%%" % self.frag_pct())]
        for i, (k, v) in enumerate(rows):
            font.draw(s, k, 40, 156 + i * 15, GREY)
            font.draw(s, v, W - 40, 156 + i * 15, WHITE, align="right")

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
                o = self.over
                o["entry"]["name"] = "".join(self.LETTERS[i] for i in self.entry)
                self.save.add(o["table"], o["entry"])
                self.audio.play("select", gap=1)
                self.score_table = o["table"]
                self.set_mode("scores")
                self.audio.song("title")
        if inp.back and self.entry_i > 0:
            self.entry_i -= 1

    def draw_entry(self):
        s = self.base
        s.fill((0, 0, 0))
        o = self.over
        e = o["entry"]
        font.draw(s, "NEW BEST TIME" if o["table"] == "bench" else "NEW HIGH SCORE", W // 2, 70, GOLD, 2,
                  align="center")
        font.draw(s, clock(e["time"]) if o["table"] == "bench" else "%08d" % e["score"], W // 2, 100, WHITE, 2,
                  align="center")
        font.draw(s, "ENTER YOUR INITIALS", W // 2, 140, GREY, align="center")
        for i in range(3):
            x = W // 2 - 30 + i * 30
            sel = i == self.entry_i
            font.draw(s, self.LETTERS[self.entry[i]], x, 166, GOLD if sel else WHITE, 3, align="center")
            if sel and (self.mt // 10) % 2:
                pygame.draw.rect(s, GOLD, (x - 8, 192, 16, 2))
        font.draw(s, "UP/DOWN LETTER   A NEXT", W // 2, 230, DIM, align="center")

    # ---------------------------------------------------------------- campaign between drives
    def frag_pct(self):
        c = self.camp
        if not c or not c.get("frags"):
            return 0
        return int(100 * self.wells[0].frag_left() / c["frags"])

    def make_tally(self):
        w = self.wells[0]
        d = DRIVES[self.drive_i]
        c = self.camp
        secs = w.ticks // TICKS
        speed = max(0, d["par"] - secs) * 20 * w.level
        c["score"] += w.score + speed
        c["time"] += w.ticks
        self.tally = {"drive": d, "score": w.score, "speed": speed, "secs": secs, "boss": bool(d.get("boss"))}
        if self.drive_i + 1 > self.save.data.get("drives", 1) - 1 and self.drive_i + 1 < len(DRIVES):
            self.save.data["drives"] = self.drive_i + 2
            self.save.write()
        self.set_mode("tally")

    def tick_tally(self, inp):
        self.bg.update(4)
        if self.mt == 1:
            self.audio.song("title")
        if not ((inp.confirm and self.mt > 60) or self.mt > TICKS * 8):
            return
        c = self.camp
        if self.tally["boss"]:
            self.set_mode("ending")
            return
        if c["practice"]:
            self.set_mode("drives")
            self.menu_i = self.drive_i
            self.audio.song("title")
            return
        self.make_utils()
        self.set_mode("utility")

    def draw_tally(self):
        self.menu_bg(170)
        s = self.base
        t = self.tally
        d = t["drive"]
        if t["boss"]:
            font.draw(s, "FRAGMENTER", W // 2, 50, RED, 2, align="center")
            font.draw(s, "COMPACTED", W // 2, 72, GOLD, 2, align="center")
        else:
            font.draw(s, "DRIVE %s:" % d["key"], W // 2, 50, CYAN, 2, align="center")
            font.draw(s, "DEFRAGMENTED", W // 2, 72, GOLD, 2, align="center")
        rows = [("TIME", "%d:%02d" % (t["secs"] // 60, t["secs"] % 60)),
                ("PAR", "%d:%02d" % (d["par"] // 60, d["par"] % 60)), ("DRIVE SCORE", "%d" % t["score"]),
                ("SPEED BONUS", "%d" % t["speed"])]
        for i, (k, v) in enumerate(rows):
            if self.mt > 20 + i * 15:
                font.draw(s, k, 34, 116 + i * 16, GREY)
                font.draw(s, v, W - 34, 116 + i * 16, WHITE, align="right")
        if self.mt > 90 and not self.camp["practice"]:
            font.draw(s, "TOTAL %08d" % self.camp["score"], W // 2, 196, GOLD, align="center")
        # the drive's map, all tidy now
        if self.mt > 30:
            k = min(1.0, (self.mt - 30) / 60)
            n = int(48 * k)
            for i in range(48):
                col = FILE_COL[i * 6 // 48] if i < n else (30, 34, 60)
                s.fill(col, (24 + (i % 24) * 8, 220 + (i // 24) * 8, 7, 7))
        if self.mt > 60 and (self.mt // 20) % 2:
            font.draw(s, "PRESS A", W // 2, 270, WHITE, align="center")

    def make_utils(self):
        c = self.camp
        pool = [k for k, (_, cap) in UTILITIES.items() if c["utils"].get(k, 0) < cap]
        random.shuffle(pool)
        self.util_pick = pool[:3]
        self.menu_i = 0

    def tick_utility(self, inp):
        self.bg.update(2)
        n = len(self.util_pick)
        self.menu_move(inp, n)
        if inp.confirm and self.mt > 20 and n:
            k = self.util_pick[self.menu_i]
            c = self.camp
            c["utils"][k] = c["utils"].get(k, 0) + 1
            if k == "RESTORE POINT":
                c["restores"] += 1
            self.audio.play("power", gap=1)
            self.start_drive(self.drive_i + 1)

    def draw_utility(self):
        self.menu_bg(175)
        s = self.base
        font.draw(s, "INSTALL A UTILITY", W // 2, 40, GOLD, 2, align="center")
        font.draw(s, "NEXT: DRIVE %s: %s" % (DRIVES[self.drive_i + 1]["key"], DRIVES[self.drive_i + 1]["name"]),
                  W // 2, 64, GREY, align="center", font="tiny")
        for i, k in enumerate(self.util_pick):
            y = 90 + i * 56
            sel = i == self.menu_i
            box = pygame.Rect(20, y, W - 40, 48)
            pygame.draw.rect(s, (34, 26, 66) if sel else (14, 14, 30), box)
            pygame.draw.rect(s, GOLD if sel else (60, 50, 100), box, 1)
            have = self.camp["utils"].get(k, 0)
            font.draw(s, k + (" +" if have else ""), 32, y + 10, GOLD if sel else WHITE)
            font.draw(s, UTILITIES[k][0], 32, y + 28, CYAN if sel else GREY, font="tiny")
            # a disk-shaped icon
            pygame.draw.rect(s, (60, 70, 120), (W - 50, y + 10, 22, 26))
            s.fill((180, 190, 220), (W - 46, y + 10, 14, 8))
            s.fill(FILE_COL[i % 6], (W - 46, y + 24, 14, 9))

    def tick_restore(self, inp):
        self.bg.update(2)
        self.menu_move(inp, 2)
        if inp.confirm and self.mt > 20:
            if self.menu_i == 0:
                self.camp["restores"] -= 1
                self.audio.play("oneup", gap=1)
                self.start_drive(self.drive_i)
            else:
                self.finish()

    def draw_restore(self):
        self.menu_bg(185)
        s = self.base
        font.draw(s, "DISK FULL", W // 2, 70, RED, 3, align="center")
        font.draw(s, "ROLL BACK TO A RESTORE POINT?", W // 2, 130, WHITE, align="center")
        font.draw(s, "%d LEFT" % self.camp["restores"], W // 2, 146, GREEN, align="center")
        self.draw_menu(["TRY THE DRIVE AGAIN", "GIVE UP"], 180, 16)

    def tick_ending(self, inp):
        self.bg.update(6)
        if self.mt == 1:
            self.audio.song("title")
        if (inp.confirm and self.mt > 240) or self.mt > TICKS * 20:
            self.finish()

    def draw_ending(self):
        self.menu_bg(150)
        s = self.base
        t = self.mt
        lines = [(10, "THE FRAGMENTER IS", WHITE, 1), (50, "COMPACTED INTO A", WHITE, 1),
                 (90, "SINGLE CLUSTER.", WHITE, 1), (150, "ALL DRIVES", GOLD, 2), (180, "DEFRAGMENTED", GOLD, 2)]
        y = 36
        for at, text, col, sc in lines:
            if t > at:
                font.draw(s, text, W // 2, y, col, sc, align="center")
            y += 16 if sc == 1 else 24
            if at == 90:
                y += 26
        if t > 120:
            # all that's left of it: one cluster, pulsing
            k = 0.6 + 0.4 * math.sin(t * 0.1)
            s.blit(self.art.cells(9)[0 if (t // 40) % 2 else 7], (W // 2 - 4, 92))
            s.fill(scale_rgb((255, 255, 255), k * 0.3), (W // 2 - 4, 92, 8, 8), special_flags=pygame.BLEND_RGB_ADD)
        if t > 220:
            font.draw(s, "TOTAL %08d" % self.camp["score"], W // 2, 196, WHITE, align="center")
            c = self.camp["time"] // TICKS
            font.draw(s, "TIME %d:%02d" % (c // 60, c % 60), W // 2, 212, GREY, align="center")
        if t > 240 and (t // 20) % 2:
            font.draw(s, "PRESS A", W // 2, 270, WHITE, align="center")

    # ---------------------------------------------------------------- versus, between rounds
    def tick_vsover(self, inp):
        self.bg.update(2)
        self.menu_move(inp, 2)
        if inp.confirm and self.mt > 40:
            if self.menu_i == 0:
                self.vs_wins = [0, 0]
                self.start_versus(self.seats[1])
            else:
                self.set_mode("title")
                self.menu_i = 3
                self.audio.song("title")

    def draw_vsover(self):
        self.menu_bg(175)
        s = self.base
        win = 0 if self.vs_wins[0] > self.vs_wins[1] else 1
        cpu = self.seats[win] == "cpu"
        font.draw(s, "CPU" if cpu else "%dP" % (win + 1), W // 2, 80, PLAYER_COL[win], 4, align="center")
        font.draw(s, "WINS", W // 2, 120, WHITE, 2, align="center")
        font.draw(s, "%d - %d" % tuple(self.vs_wins), W // 2, 150, GREY, 2, align="center")
        self.draw_menu(["REMATCH", "TITLE"], 200, 16)

    # ================================================================ drawing a game
    def draw_play(self):
        s = self.base
        s.fill((6, 7, 18))
        self.bg_play()
        for i, w in enumerate(self.wells):
            self.draw_well(i)
        if len(self.wells) == 1:
            self.draw_panel()
        else:
            self.draw_vs_hud()
        for f in self.fx:
            f.draw(s)
        if self.countdown > 0 and not self.demo:
            n = self.countdown // 30
            txt = ("GO!", "1", "2", "3")[min(3, n)] if self.countdown < 90 else "READY"
            v = self.views[0] if len(self.views) == 1 else None
            cx = v.x + self.wells[0].cols * v.cs // 2 if v else W // 2
            font.draw(s, txt, cx, 140, GOLD, 3, align="center")
        if self.result:
            self.draw_result()
        if self.demo:
            if (self.mt // 30) % 2:
                font.draw(s, "DEMO", W // 2, H - 22 if len(self.wells) == 1 else 4, GOLD, 2, align="center")
        if self.paused:
            self.shade(160)
            font.draw(s, "PAUSED", W // 2, 100, WHITE, 2, align="center")
            self.menu_i = self.pause_i
            self.draw_menu(self.PAUSE_ITEMS, 140, 16)

    def bg_play(self):
        """Faint columns of bits drifting behind the boards, faster when a drive is overclocked."""
        s = self.base
        oc = any(w.oc_t > 0 for w in self.wells)
        t = self.mt * (3 if oc else 1)
        col = (40, 24, 20) if oc else (16, 18, 40)
        for i in range(0, W, 12):
            y = (t * (1 + (i * 7) % 3) // 2 + i * 37) % (H + 40) - 40
            for k in range(5):
                s.fill(col, (i + 3, y + k * 8, 3, 5))

    def draw_well(self, i):
        s = self.base
        w, v, fx = self.wells[i], self.views[i], self.fx[i]
        bw, bh = w.cols * v.cs, w.rows * v.cs
        sh = (0, 0)
        if fx.shake > 0.4:
            sh = (random.randint(-1, 1) * int(fx.shake), random.randint(-1, 1) * int(fx.shake))
        if self.kind == "versus":
            title = "DRIVE %s:" % "CD"[i]
            accent = scale_rgb(PLAYER_COL[i], 0.7)
        elif self.kind == "campaign":
            d = DRIVES[self.drive_i]
            title = "DEFRAG %s: %s" % (d["key"], d["name"])
            accent = (150, 20, 40) if d.get("boss") else None
        elif self.kind == "bench":
            title = "BENCHMARK"
            accent = (20, 110, 90)
        else:
            title = "DEFRAG C:"
            accent = None
        if w.oc_t > 0:
            accent = (200, 90, 20) if (self.mt // 4) % 2 else (150, 50, 10)
        self.art.window(s, (v.x, v.y, bw, bh), title, accent=accent, small=v.small)
        if w.danger() > 0.3 and not w.dead:
            k = 0.5 + 0.5 * math.sin(self.mt * 0.25)
            pygame.draw.rect(s, scale_rgb(RED, 0.5 + 0.5 * k), (v.x - 2, v.y - 2, bw + 4, bh + 4), 1)
        self.art.board(s, w, v.x, v.y, v.cs, ghost=self.settings["ghost"], t=self.mt, flash=fx.flash, shake=sh)
        res = self.result
        if res and (res[0] == "diskfull" or res[0] == "vsround" and res[1] != i) and w.dead:
            # every cluster goes bad, bottom row first
            k = min(1.0, self.rt / 60)
            rows = int(w.rows * k)
            red = self.art.cells(v.cs)[7]
            for vy in range(w.rows - rows, w.rows):
                for x in range(w.cols):
                    if w.board.g[vy + HIDDEN][x] >= 0:
                        s.blit(red, (v.x + x * v.cs, v.y + vy * v.cs))
        b = self.boss
        if b is not None and b.warning and (self.mt // 8) % 3:
            # the FRAGMENTER is about to strike: say with what, right across the map
            band = pygame.Rect(v.x, v.y + 34, bw, 22)
            s.fill((120, 10, 90), band)
            pygame.draw.rect(s, PINK, band, 1)
            font.draw(s, "!! %s !!" % b.warning, band.centerx, band.y + 3, WHITE, align="center")
            meter(s, (band.x + 4, band.bottom - 6, band.w - 8, 3), b.warn_t / b.WARN, PINK, back=(60, 0, 40))
        # under the board: the status bar
        if not v.small:
            y = v.y + bh + 4
            label, col = self.status(w)
            blink = (self.mt // 3) % 2 and w.state in ("clear", "settle", "chkdsk")
            s.fill(GREEN if blink else (20, 60, 30), (v.x, y + 2, 4, 4))
            font.draw(s, label, v.x + 8, y, col)
            if self.kind == "campaign" and self.boss is None:
                k = 1 - self.frag_pct() / 100
                meter(s, (v.x, y + 12, bw, 6), k, GREEN, segs=10)
        if w.incoming and self.kind == "versus":
            n = sum(w.incoming)
            hh = min(bh, n * v.cs)
            bx = v.x - 5 if i == 0 else v.x + bw + 2
            s.fill(RED if (self.mt // 6) % 2 else ORANGE, (bx, v.y + bh - hh, 3, hh))

    def status(self, w):
        if w.dead:
            return "DISK FULL", RED
        if w.state == "clear":
            return ("READING..." if w.st < 10 else "WRITING..."), (RED if w.st < 10 else GREEN)
        if w.state == "settle":
            return "COMPACTING...", CYAN
        if w.state == "chkdsk":
            return "CHKDSK...", ORANGE
        if w.oc_t > 0:
            return "OVERCLOCKED", ORANGE
        if w.spin_t > 0:
            return "SPUN UP!", PINK
        if w.danger() > 0.5:
            return "DISK NEARLY FULL", RED
        if self.kind == "campaign" and self.boss is None:
            return "%d%% FRAGMENTED" % self.frag_pct(), GREY
        return "DEFRAGMENTING", GREY

    def draw_panel(self):
        """The one-player HUD on the right."""
        s = self.base
        w = self.wells[0]
        x0, x1 = PANEL, W - 4
        pw = x1 - x0
        cx = (x0 + x1) // 2
        # NEXT
        font.draw(s, "NEXT", x0, 18, CYAN, font="tiny")
        box = pygame.Rect(x0, 25, pw, 64)
        pygame.draw.rect(s, (12, 12, 30), box)
        pygame.draw.rect(s, (50, 46, 90), box, 1)
        shown = w.queue[:w.rules["next"]]
        if shown:
            self.art.piece(s, shown[0].name, shown[0].file, 0, 0, 7, center=(x0 + 28, 50))
        for k, p in enumerate(shown[1:4]):
            self.art.piece(s, p.name, p.file, 0, 0, 4, center=(x0 + 66, 34 + k * 19))
        # SWAP
        font.draw(s, "SWAP", x0, 93, CYAN, font="tiny")
        box = pygame.Rect(x0, 100, pw, 34)
        pygame.draw.rect(s, (12, 12, 30), box)
        pygame.draw.rect(s, (50, 46, 90), box, 1)
        if w.hold is not None:
            self.art.piece(s, w.hold.name, w.hold.file, 0, 0, 6, center=(cx, 117), dim=w.hold_used)
        y = 140
        if self.boss is not None:
            b = self.boss
            self.face.draw(s, self.art, cx - 32, y, 4, self.mt / TICKS, hurt=b.hurt, warn=b.warning is not None)
            y += 50
            font.draw(s, "FRAGMENTER", cx, y, RED, font="tiny", align="center")
            meter(s, (x0, y + 8, pw, 7), b.shown_hp / b.HP, RED, segs=8)
            y += 18
            if b.warning and (self.mt // 6) % 2:
                font.draw(s, b.warning, cx, y, PINK, font="tiny", align="center")
            y += 10
            font.draw(s, "%08d" % (self.camp["score"] + w.score), cx, y, WHITE, align="center")
            y += 14
        else:
            font.draw(s, "SCORE", x0, y, GREY, font="tiny")
            sc = w.score + (self.camp["score"] if self.kind == "campaign" and self.camp else 0)
            font.draw(s, "%08d" % sc, x1, y + 7, WHITE, align="right")
            y += 20
            if self.kind == "bench":
                font.draw(s, "TIME", x0, y, GREY, font="tiny")
                font.draw(s, clock(w.ticks), x1, y + 7, GOLD, align="right")
                y += 20
                font.draw(s, "ROWS LEFT", x0, y, GREY, font="tiny")
                font.draw(s, "%d" % max(0, BENCH_ROWS - w.lines), x1, y + 7, WHITE, align="right")
                y += 20
            else:
                best = self.save.best("endless")
                if self.kind == "endless":
                    hi = max(best["score"] if best else 0, w.score)
                    font.draw(s, "HI", x0, y, GREY, font="tiny")
                    font.draw(s, "%08d" % hi, x1, y + 7, GOLD, align="right")
                    y += 20
                else:
                    font.draw(s, "TIME", x0, y, GREY, font="tiny")
                    font.draw(s, clock(w.ticks, False), x1, y + 7, WHITE, align="right")
                    y += 20
                font.draw(s, "SPEED", x0, y, GREY, font="tiny")
                font.draw(s, speed_name(w.level), x1, y + 7, CYAN, align="right")
                y += 20
                font.draw(s, "ROWS", x0, y, GREY, font="tiny")
                font.draw(s, str(w.lines), x1, y + 7, WHITE, align="right")
                y += 20
        # OVERCLOCK and CHKDSK
        y = max(y, 230)
        full = w.oc_meter >= 100
        font.draw(s, "OVERCLOCK", x0, y, ORANGE if full or w.oc_t else GREY, font="tiny")
        if w.oc_t:
            meter(s, (x0, y + 7, pw, 7), w.oc_t / (12 * TICKS), ORANGE)
        else:
            col = ORANGE if not full or (self.mt // 5) % 2 else WHITE
            meter(s, (x0, y + 7, pw, 7), w.oc_meter / 100, col, segs=4)
        if full and not w.oc_t:
            font.draw(s, "PRESS Y", x1, y, WHITE, font="tiny", align="right")
        y += 20
        font.draw(s, "CHKDSK", x0, y, GREY, font="tiny")
        for k in range(w.rules["chk_max"]):
            r = (x0 + 30 + k * 13, y - 1, 11, 8)
            pygame.draw.rect(s, (60, 50, 30), r, 1)
            if k < w.chk:
                s.fill(ORANGE, (r[0] + 1, r[1] + 1, 9, 6))
        if self.kind == "campaign" and not self.camp["practice"]:
            y += 12
            font.draw(s, "RESTORE", x0, y, GREY, font="tiny")
            for k in range(self.camp["restores"]):
                s.fill(GREEN, (x0 + 34 + k * 8, y, 5, 5))
        legend(s, 6, H - 20, W - 8)

    def draw_vs_hud(self):
        s = self.base
        for i, w in enumerate(self.wells):
            v = self.views[i]
            bw = w.cols * v.cs
            x0 = v.x
            col = PLAYER_COL[i]
            who = "CPU" if self.seats[i] == "cpu" else "%dP" % (i + 1)
            font.draw(s, who, x0, 3, col, 2)
            for k in range(2):
                r = (x0 + bw - 22 + k * 12, 5, 9, 9)
                pygame.draw.rect(s, col, r, 1)
                if k < self.vs_wins[i]:
                    s.fill(col, (r[0] + 2, r[1] + 2, 5, 5))
            font.draw(s, "%07d" % w.score, x0 + bw, 20, WHITE, font="tiny", align="right")
            # next and swap
            nx = x0
            box = pygame.Rect(nx, 32, 44, 24)
            pygame.draw.rect(s, (12, 12, 30), box)
            pygame.draw.rect(s, (50, 46, 90), box, 1)
            if w.queue:
                self.art.piece(s, w.queue[0].name, w.queue[0].file, 0, 0, 4, center=box.center)
            box2 = pygame.Rect(nx + 48, 32, 30, 24)
            pygame.draw.rect(s, (12, 12, 30), box2)
            pygame.draw.rect(s, (50, 46, 90), box2, 1)
            if w.hold is not None:
                self.art.piece(s, w.hold.name, w.hold.file, 0, 0, 4, center=box2.center, dim=w.hold_used)
            if len(w.queue) > 1:
                self.art.piece(s, w.queue[1].name, w.queue[1].file, 0, 0, 3, center=(nx + bw - 8, 44))
            font.draw(s, "NEXT", nx + 1, 26, DIM, font="tiny")
            font.draw(s, "SWAP", nx + 49, 26, DIM, font="tiny")
            y = v.y + w.rows * v.cs + 6
            full = w.oc_meter >= 100
            if w.oc_t:
                meter(s, (x0, y, bw, 5), w.oc_t / (12 * TICKS), ORANGE)
            else:
                meter(s, (x0, y, bw, 5), w.oc_meter / 100, ORANGE if not full or (self.mt // 5) % 2 else WHITE)
            for k in range(w.rules["chk_max"]):
                r = (x0 + k * 10, y + 8, 8, 6)
                pygame.draw.rect(s, (60, 50, 30), r, 1)
                if k < w.chk:
                    s.fill(ORANGE, (r[0] + 1, r[1] + 1, 6, 4))
            font.draw(s, speed_name(w.level), x0 + bw, y + 8, GREY, font="tiny", align="right")
        font.draw(s, "VS", W // 2, 150, GOLD, align="center")
        legend(s, 6, H - 20, W - 8)

    def draw_result(self):
        s = self.base
        kind, who = self.result
        t = self.rt
        if kind == "vsround" and t > 30:
            if who < 0:
                text, col = "DRAW", WHITE
            else:
                text = ("CPU" if self.seats[who] == "cpu" else "%dP" % (who + 1)) + " WINS"
                col = PLAYER_COL[who]
            self.shade(120, (0, 120, W, 50))
            font.draw(s, text, W // 2, 130, col, 3, align="center")
        elif kind == "diskfull" and t > 50:
            v = self.views[0]
            cx = v.x + self.wells[0].cols * v.cs // 2
            self.shade(140, (v.x, 120, self.wells[0].cols * v.cs, 50))
            font.draw(s, "DISK", cx, 126, RED, 2, align="center")
            font.draw(s, "FULL", cx, 146, RED, 2, align="center")
        elif kind in ("dug", "bench", "bossdown") and t > 20:
            v = self.views[0]
            cx = v.x + self.wells[0].cols * v.cs // 2
            self.shade(140, (v.x, 120, self.wells[0].cols * v.cs, 50))
            if kind == "bench":
                font.draw(s, "DONE!", cx, 126, GOLD, 2, align="center")
                font.draw(s, clock(self.wells[0].ticks), cx, 148, WHITE, align="center")
            else:
                font.draw(s, "DRIVE", cx, 126, GOLD, 2, align="center")
                font.draw(s, "CLEAN!" if kind == "dug" else "SAVED!", cx, 146, GOLD, 2, align="center")

    # ================================================================ scores, options, how to play
    def tick_scores(self, inp):
        self.bg.update(2)
        tables = list(Save.TABLES)
        if inp.left or inp.right:
            i = tables.index(self.score_table)
            self.score_table = tables[(i + (1 if inp.right else -1)) % len(tables)]
            self.audio.play("menu", gap=1)
        if inp.back or (inp.confirm and self.mt > 10):
            self.set_mode("title")
            self.menu_i = 5

    def draw_scores(self):
        self.menu_bg(175)
        s = self.base
        names = {"endless": "ENDLESS", "campaign": "CAMPAIGN", "bench": "BENCHMARK"}
        font.draw(s, "HIGH SCORES", W // 2, 30, GOLD, 2, align="center")
        font.draw(s, "< %s >" % names[self.score_table], W // 2, 54, CYAN, align="center")
        table = self.save.data["scores"].get(self.score_table, [])
        if not table:
            font.draw(s, "NO SCORES YET", W // 2, 120, GREY, align="center")
        for i, e in enumerate(table):
            y = 80 + i * 16
            col = GOLD if i == 0 else WHITE
            font.draw(s, "%d." % (i + 1), 22, y, GREY)
            font.draw(s, e["name"], 44, y, col)
            if self.score_table == "bench":
                font.draw(s, clock(e["time"]), 150, y, col, align="right")
                font.draw(s, "%d PCS" % e.get("pieces", 0), W - 20, y, GREY, align="right")
            else:
                font.draw(s, "%08d" % e["score"], 150, y, col, align="right")
                tag = speed_name(e.get("level", 1))[:8] if self.score_table == "endless" else \
                    "DRIVE " + e.get("drive", "?")
                font.draw(s, tag, W - 20, y + 1, GREY, align="right", font="tiny")

    def option_items(self):
        st = self.settings
        items = [("MUSIC", "%d" % st["music"]), ("SOUND FX", "%d" % st["sfx"]),
                 ("LANDING GUIDE", "ON" if st["ghost"] else "OFF"),
                 ("CRT FILTER", "ON" if st["crt"] else "OFF"), ("SCREEN SHAKE", "ON" if st["shake"] else "OFF")]
        if self.platform == "pc":
            items.append(("LED PREVIEW", "ON" if st["leds"] else "OFF"))
        items += [("CONTROLLER", "SET UP"), ("BACK", "")]
        return items

    def tick_options(self, inp):
        self.bg.update(2)
        items = self.option_items()
        self.menu_move(inp, len(items))
        key = items[self.menu_i][0]
        st = self.settings
        d = 1 if inp.right or inp.confirm else -1 if inp.left else 0
        if inp.back or (key == "BACK" and inp.confirm):
            self.save.write()
            self.set_mode("title")
            self.menu_i = 4
            return
        if not d:
            return
        if key in ("MUSIC", "SOUND FX"):
            k = "music" if key == "MUSIC" else "sfx"
            st[k] = (st[k] + 1) % 11 if inp.confirm else max(0, min(10, st[k] + d))
        elif key == "LANDING GUIDE":
            st["ghost"] = not st["ghost"]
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

    OPTION_HELP = {"LANDING GUIDE": "SHOWS WHERE THE FRAGMENT WILL LAND",
                   "CRT FILTER": "DARK CORNERS, AND SCANLINES ON A PC", "SCREEN SHAKE": "BIG CLEARS SHAKE THE PICTURE"}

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
        if help_:
            font.draw(s, help_, W // 2, H - 46, CYAN, align="center", font="tiny")
        pad = self.controls.pad_name if self.controls else None
        font.draw(s, ("PAD: " + pad[:30]) if pad else "NO GAMEPAD FOUND", W // 2, H - 28, DIM, align="center")

    REMAP_NAMES = {"rcw": "TURN CLOCKWISE", "rccw": "TURN ANTICLOCKWISE", "swap": "SWAP", "oc": "OVERCLOCK",
                   "chk": "CHKDSK", "start": "PAUSE"}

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
        ("MOVE", "D-PAD / ARROWS"),
        ("DROP FASTER", "DOWN"),
        ("DROP NOW", "UP / SPACE"),
        ("TURN", "A B / X Z"),
        ("SWAP", "X L1 R1 / C"),
        ("OVERCLOCK", "Y / F"),
        ("CHKDSK", "L2 R2 / E"),
        ("PAUSE", "START / ENTER"),
    ]
    TIPS = [
        "FILL A ROW TO DEFRAGMENT IT.",
        "AFTER A CLEAR, LOOSE CHUNKS OF ONE",
        "  FILE DROP AS ONE. MORE ROWS FULL?",
        "  DEFRAG PASS x2, x3... WORTH MORE.",
        "LINE UP ONE FILE ACROSS 2/3 OF A",
        "  ROW: CONTIGUOUS! A WHOLE ROW: MORE.",
        "OVERCLOCK: DOUBLE POINTS, FASTER DROP.",
        "CHKDSK WIPES THE BOTTOM 3 ROWS",
        "  AND FIXES BAD SECTORS (RED X).",
    ]

    def tick_howto(self, inp):
        self.bg.update(2)
        if inp.back or (inp.confirm and self.mt > 10):
            self.set_mode("title")
            self.menu_i = 6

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
        y = 126 + len(self.TIPS) * 11 + 8
        legend(s, 8, y, W - 12)
        font.draw(s, "SAME COLOUR = SAME FILE", W // 2, y + 24, DIM, align="center", font="tiny")


__all__ = ["Game", "Save"]
