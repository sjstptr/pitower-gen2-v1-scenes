"""The game around the stages: boot, title and menus, HUD, stage flow, chips, continues, scores, ending.

The 3D picture is drawn S times the 240x320 logical size (S=1 on the Pi's screen, bigger in a PC
window). Text and the HUD go on a 240x320 layer that is scaled up on top, so the pixel font stays crisp.
"""
import json
import math
import os

import pygame

from overclock import font
from . import VERSION, models as M, perks
from .audio import Audio
from .const import (DIFF_ORDER, DIFFICULTIES, FAR, H, STAGES, TAU, W, WEAPON_COL, WEAPON_INFO, WEAPON_LETTER,
                    WEAPONS, ZSTART, clamp, rng, scale_rgb)
from .controls import DEFAULT_RAW
from .render import Backdrop, Camera, Glow, Tunnel, draw_mesh, line3, scanlines, vignette
from .world import ROLL_CD, ROLL_TICKS, SHIP_SC, SHIP_TILT, World

WHITE, GREY, DIM = (255, 255, 255), (150, 156, 175), (90, 96, 115)
GOLD, CYAN, RED, ORANGE, PINK = (255, 215, 90), (110, 230, 255), (255, 80, 90), (255, 160, 60), (255, 80, 220)
GREEN = (110, 255, 150)

GAME_LABELS = {"overclock": "OVERCLOCK", "overclock3d": "THIRD DIMENSION", "cacheprizes": "CACHE PRIZES",
               "rootaccess": "ROOT ACCESS",
               "defragged": "DEFRAGGED", "frontsidebust": "FRONT SIDE BUST"}


def switch_label(name):
    """The title menu line for a scene the game can hand over to: the case's launcher, or another game."""
    return "LAUNCHER" if name == "launcher" else "PLAY " + GAME_LABELS.get(name, name.upper())


BOOT_LINES = [
    ("PITOWER BIOS V2.8", WHITE), ("", WHITE),
    ("GPU: VIDEOCORE VII ......... OK", GREY), ("VRAM TEST .................. OK", GREY),
    ("Z-BUFFER ................... OK", GREY), ("VECTOR UNIT ........ WARMING UP", GREY),
    ("", WHITE), ("TRACING RENDER PIPELINE...", ORANGE), ("5 STAGES COMPROMISED.", RED), ("", WHITE),
    ("LOADING OVERCLOCK3D.EXE", CYAN),
]


class Run:
    """One playthrough: score, lives, weapons, chips. Survives from stage to stage."""

    def __init__(self, difficulty="NORMAL", stage=0, practice=False):
        self.difficulty = difficulty
        self.diff = DIFFICULTIES[difficulty]
        self.practice = practice
        self.stage = stage
        self.loop = 0
        self.score = 0
        self.lives = self.diff["lives"] - 1
        self.start_bombs = 3
        self.bombs = 3
        self.max_bombs = 5
        self.weapons = {"PULSE": 1}
        self.weapon = "PULSE"
        if stage > 0:            # practice from a later stage: start with a few toys
            self.weapons["PULSE"] = min(4, 1 + stage)
            for wpn in rng.sample(WEAPONS[1:], min(4, stage)):
                self.weapons[wpn] = min(4, 1 + stage // 2)
        self.chips = {}
        self.shield_max = 6
        self.shield = 6
        self.roll_charges = 1
        self.chain = self.chain_t = 0
        self.best_chain = 0
        self.oc = 0.0
        self.oc_time = 0
        self.grazes = self.bits = self.dodges = self.kills = 0
        self.continues = 0
        self.deaths = 0
        self.ticks = 0
        self.next_extend = 500000

    def roll_max(self):
        return 1 + self.chips.get("ROLLCELL", 0)

    def roll_cooldown(self):
        return int(ROLL_CD * 0.75 ** self.chips.get("GYRO", 0))

    def oc_full(self):
        return (8 + 3 * self.chips.get("HEATSINK", 0)) * 60

    def mult(self):
        return 1 + min(self.chain, 70) // 10

    def add_score(self, pts, world=None):
        self.score += pts
        self.best_chain = max(self.best_chain, self.chain)
        while self.score >= self.next_extend:
            self.lives += 1
            self.next_extend += 700000 if self.next_extend < 1200000 else 1000000
            if world:
                world.say("EXTEND! 1UP", 90)
                world.audio.play("oneup", gap=1)
                world.fx.events.append(("oneup", 0.5, 1.0))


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
        for k, v in {"music": 6, "sfx": 8, "autofire": False, "shake": True, "leds": True, "difficulty": "NORMAL",
                     "glow": "LOW" if platform == "pi" else "HIGH", "crt": platform != "pi",
                     "depth": "FREE"}.items():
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

    def add(self, diff, name, score, stage, loop):
        table = self.data["scores"][diff]
        table.append({"name": name, "score": score, "stage": stage, "loop": loop})
        table.sort(key=lambda e: -e["score"])
        del table[8:]
        self.write()

    def best(self, diff):
        t = self.data["scores"].get(diff) or []
        return t[0]["score"] if t else 0


class Attract:
    """The menus' background: a flight down the tunnel, cycling through the stages, the ship showing off."""

    def __init__(self, S):
        self.cam = Camera(S)
        self.backdrop = Backdrop(S, seed=3)
        self.stage = 0
        self.tunnel = Tunnel(STAGES[0])
        self.scroll = 0.0
        self.t = 0
        self.roll = 0.0
        self.roll_t = 0

    def set_scale(self, S):
        self.cam.set_scale(S)
        self.backdrop.set_scale(S)

    def update(self):
        self.t += 1
        self.scroll += 0.9
        if self.t % 600 == 0:
            self.stage = (self.stage + 1) % len(STAGES)
            self.tunnel = Tunnel(STAGES[self.stage])
        if self.roll_t:
            self.roll_t -= 1
            k = 1 - self.roll_t / ROLL_TICKS
            self.roll = TAU * k * k * (3 - 2 * k)
        elif self.t % 240 == 120:
            self.roll_t = ROLL_TICKS

    def ship_pos(self):
        t = self.t
        return math.sin(t * 0.013) * 4.0, math.sin(t * 0.021) * 2.5 - 1.0, ZSTART + math.sin(t * 0.009) * 2.0

    def draw(self, surf, glow, strength, ship=True):
        x, y, z = self.ship_pos()
        vx = math.cos(self.t * 0.013) * 0.052
        spec = STAGES[self.stage]
        amp = spec["bend"]
        bend = (amp * 0.0005 * math.sin(self.scroll * 0.0035), amp * 0.00025 * math.sin(self.scroll * 0.0027 + 1))
        self.cam.follow(x, y, z, roll=-vx * 0.3, bend=bend)
        self.backdrop.draw(surf, self.cam, spec["accent"], sun=spec["shape"][0] != "poly", t=self.t)
        self.tunnel.draw(surf, self.cam, self.scroll, self.t)
        if ship:
            draw_mesh(surf, self.cam, M.SHIP, x, y, z, M.rot(0, SHIP_TILT, -vx * 12 + self.roll), SHIP_SC,
                      (70, 215, 255), (255, 60, 210), width=max(1, round(self.cam.S * 1.25)), bright=1.0)
            for sx in (-0.62, 0.62):
                ca, sa = math.cos(-vx * 12 + self.roll), math.sin(-vx * 12 + self.roll)
                ex = sx * SHIP_SC
                px, py = x + ex * ca, y + ex * sa
                z0 = z - 1.2 * SHIP_SC
                line3(surf, self.cam, (255, 120, 230), (px, py, z0), (px, py, z0 - rng.uniform(0.9, 1.6)),
                      max(1, int(self.cam.S * 2.5)))
        glow.apply(surf, strength)


class Game:
    def __init__(self, platform="pc", audio=True, save_path=None, S=1, max_sparks=260, max_debris=120,
                 max_bullets=260):
        self.platform = platform
        self.S = S
        self.audio = Audio(enabled=audio)
        self.save = Save(save_path, platform)
        self.settings = self.save.data["settings"]
        self.max_sparks, self.max_debris, self.max_bullets = max_sparks, max_debris, max_bullets
        self.ui = pygame.Surface((W, H), pygame.SRCALPHA)
        self.attract = Attract(S)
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
        self.bot = None
        self.practice_stage = 0
        self._logo = None
        self.cheat = None                  # tests: "god" keeps the player alive

    # ================================================================ plumbing
    def set_scale(self, S):
        self.S = S
        size = (W * S, H * S)
        self.screen = pygame.Surface(size)
        self.glow = Glow(size, 4)
        self.attract.set_scale(S)
        self._vig = vignette(size, S)
        self._scan = scanlines(size, S) if S >= 2 else None
        if getattr(self, "world", None) is not None:
            self.world.cam.set_scale(S)
            self.world.backdrop.set_scale(S)

    def glow_strength(self):
        return {"OFF": 0, "LOW": 1, "HIGH": 2}.get(self.settings.get("glow", "HIGH"), 1)

    def _apply_volume(self):
        self.audio.sfx_vol = self.settings["sfx"] / 10
        self.audio.set_music_vol(self.settings["music"] / 10 * 0.8)

    def set_mode(self, m):
        self.mode, self.mt = m, 0
        self.menu_i = 0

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
        self.ui.fill((0, 0, 0, 0))
        getattr(self, "draw_" + self.mode)()
        s = self.screen
        if self.S == 1:
            s.blit(self.ui, (0, 0))
        else:
            s.blit(pygame.transform.scale(self.ui, s.get_size()), (0, 0))
        if self.settings.get("crt"):
            s.blit(self._vig, (0, 0), special_flags=pygame.BLEND_MULT)
            if self._scan is not None:
                s.blit(self._scan, (0, 0), special_flags=pygame.BLEND_MULT)
        return s

    def diff_name(self):
        return self.settings.get("difficulty", "NORMAL")

    def shade(self, alpha, rect=None):
        pygame.draw.rect(self.ui, (0, 0, 0, alpha), rect or (0, 0, W, H))

    def menu_bg(self, alpha=120, ship=True):
        self.attract.draw(self.screen, self.glow, self.glow_strength(), ship)
        if alpha:
            self.shade(alpha)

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
        self.screen.fill((0, 0, 0))
        s = self.ui
        n = min(len(BOOT_LINES), self.mt // 7 + 1)
        for i, (line, col) in enumerate(BOOT_LINES[:n]):
            font.draw(s, line, 8, 14 + i * 11, col, outline=None)
        if (self.mt // 15) % 2:
            font.draw(s, "_", 8 + font.width(BOOT_LINES[n - 1][0]) + 2, 14 + (n - 1) * 11, WHITE, outline=None)

    # ================================================================ title
    def title_items(self):
        items = ["START", "DIFFICULTY  %s" % self.diff_name()]
        if self.save.data.get("unlocked", 0) > 0:
            items.append("PRACTICE  STAGE %d" % (self.practice_stage + 1))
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
            top = min(4, self.save.data.get("unlocked", 0))
            self.practice_stage = (self.practice_stage + (-1 if inp.left else 1)) % (top + 1)
            self.audio.play("menu", gap=1)
            return
        if not inp.confirm:
            return
        self.audio.play("select", gap=1)
        if item == "START":
            self.new_run(0)
        elif item.startswith("PRACTICE"):
            self.new_run(self.practice_stage, practice=True)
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
            # THIRD DIMENSION, extruded back towards a vanishing point like an 80s logo
            sub = "THIRD DIMENSION"
            front = font.render(sub, (130, 245, 255), 2, outline=None)
            fw, fh = front.get_size()
            ext = pygame.Surface((fw + 8, fh + 8), pygame.SRCALPHA)
            for k in range(5, 0, -1):
                c = scale_rgb((255, 60, 210), 0.35 + 0.13 * (5 - k))
                ext.blit(font.render(sub, c, 2, outline=None), (4 + int(k * 0.6), 4 + k))
            ext.blit(font.render(sub, (10, 20, 40), 2, outline=None), (3, 3))
            ext.blit(front, (4, 4))
            top = font.render(sub, WHITE, 2, outline=None)
            hl = top.subsurface((0, 0, fw, fh // 2 - 2))
            ext.blit(hl, (4, 4))
            self._logo = (out, ext)
        return self._logo

    def draw_title(self):
        self.menu_bg(90)
        s = self.ui
        lg, sub = self.logo()
        y = 34 + int(math.sin(self.mt * 0.04) * 2)
        self.shade(110, (0, y - 10, W, 80))
        s.blit(lg, (W // 2 - lg.get_width() // 2, y))
        s.blit(sub, (W // 2 - sub.get_width() // 2, y + 30))
        font.draw(s, "A PITOWER SHOOTER  EPISODE II", W // 2, y + 60, GREY, font="tiny", align="center")
        items = self.title_items()
        y0 = 150 if len(items) <= 8 else 142
        self.shade(120, (30, y0 - 8, W - 60, len(items) * 14 + 12))
        for i, item in enumerate(items):
            yy = y0 + i * 14
            sel = i == self.menu_i
            col = GOLD if sel else GREY
            if sel:
                font.draw(s, ">", W // 2 - 70, yy, GOLD)
                if "  " in item:
                    font.draw(s, "<", W // 2 + 66, yy, GOLD)
            font.draw(s, item, W // 2, yy, col, align="center")
        best = self.save.best(self.diff_name())
        font.draw(s, "HI %08d" % best, W // 2, H - 22, WHITE, align="center")
        font.draw(s, "V" + VERSION, W - 4, H - 10, DIM, align="right", outline=None)
        if self.controls and self.controls.pad_name:
            font.draw(s, "PAD OK", 4, H - 10, (90, 200, 120), outline=None)

    # ================================================================ runs and stages
    def new_run(self, stage, practice=False):
        self.demo = False
        self.run = Run(self.diff_name(), stage, practice)
        self.start_stage(stage)

    def start_demo(self):
        from .bot import Bot
        self.demo = True
        self.run = Run("NORMAL", rng.randrange(5), practice=True)
        for wpn in WEAPONS:
            self.run.weapons[wpn] = 3
        self.run.weapon = rng.choice(WEAPONS)
        self.run.chips["ROLLCELL"] = 1
        self.run.roll_charges = 2
        self.start_stage(self.run.stage)
        self.bot = Bot(self)
        self.audio.song(None)

    def start_stage(self, stage):
        r = self.run
        r.stage = stage
        r.shield = r.shield_max
        r.roll_charges = r.roll_max()
        r.oc_time = 0
        self.world = World(self, r, stage)
        self.paused = False
        self.set_mode("play")
        if not self.demo:
            self.audio.song("stage%d" % stage)
            if not r.practice and stage > self.save.data.get("unlocked", 0):
                self.save.data["unlocked"] = stage
                self.save.write()

    def tick_play(self, inp):
        w = self.world
        if self.demo:
            if inp.any or self.mt > 60 * 45 or w.state in ("over", "clear"):
                self.demo = False
                self.world = None
                self.set_mode("title")
                self.idle = 0
                self.audio.song("title")
                return
            inp = self.bot.snapshot()
        elif self.bot is not None:
            inp = self.bot.snapshot()          # tests drive the game with the bot
        if self.paused:
            self._tick_pause(inp)
            return
        if inp.start and w.state != "over":
            self.paused = True
            self.pause_i = 0
            self.audio.play("menu", gap=1)
            if self.audio.enabled:
                self.audio.music_ch.pause()
            return
        self.run.ticks += 1
        if self.cheat == "god":
            self.run.shield = self.run.shield_max
            self.run.lives = max(self.run.lives, 2)
        w.tick(inp)
        if w.state == "clear" and w.state_t > 110:
            self.audio.jingle("clear")
            self.tally = self._tally()
            self.set_mode("tally")
        elif w.state == "over" and w.state_t > 70:
            self.audio.song(None)
            self.set_mode("cont")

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
        w.draw(self.screen)
        self.draw_hud()
        if w.st < 170 and w.state == "play" and w.t < 200:
            self._draw_stage_card(w.t)
        if w.state == "warning":
            self._draw_warning(w.state_t)
        if w.state == "over":
            font.draw(self.ui, "SIGNAL LOST", W // 2, H // 2 - 4, RED, 2, align="center")
        if w.state == "clear" and w.state_t > 30:
            font.draw(self.ui, "PIPELINE CLEAR", W // 2, 120, GOLD, 2, align="center")
        if self.demo:
            if (self.mt // 30) % 2:
                font.draw(self.ui, "DEMO", W // 2, H // 2 + 40, GOLD, 2, align="center")
            font.draw(self.ui, "PRESS ANY BUTTON", W // 2, H // 2 + 62, GREY, align="center")
        if self.paused:
            self._draw_pause()

    def _draw_stage_card(self, t):
        s = self.ui
        st = STAGES[self.run.stage]
        k = min(1.0, t / 20) if t < 160 else max(0.0, (200 - t) / 40)
        if k <= 0:
            return
        self.shade(int(150 * k), (0, 108, W, 62))
        loop = "  LOOP %d" % (self.run.loop + 1) if self.run.loop else ""
        font.draw(s, "STAGE %02d%s" % (self.run.stage + 1, loop), W // 2, 114, GREY, align="center")
        name = st["name"][: max(0, int(t / 2))]
        font.draw(s, name, W // 2, 128, GOLD, 2, align="center")
        font.draw(s, st["sub"], W // 2, 152, DIM, align="center")

    def _draw_warning(self, t):
        s = self.ui
        if (t // 12) % 2 == 0:
            pygame.draw.rect(s, (90, 0, 10, 170), (0, 118, W, 44))
            for x in range(-20, W + 20, 16):
                o = (t * 2) % 16
                pygame.draw.polygon(s, (200, 30, 40), [(x + o, 118), (x + o + 8, 118), (x + o, 126), (x + o - 8, 126)])
                pygame.draw.polygon(s, (200, 30, 40), [(x - o, 154), (x - o + 8, 154), (x - o, 162), (x - o - 8, 162)])
            font.draw(s, "WARNING", W // 2, 128, (255, 90, 90), 2, align="center")
        font.draw(s, STAGES[self.run.stage]["boss"] + " DETECTED", W // 2, 168, (255, 200, 200), align="center")

    def _draw_pause(self):
        s = self.ui
        self.shade(170)
        font.draw(s, "PAUSED", W // 2, 70, WHITE, 2, align="center")
        for i, item in enumerate(["RESUME", "RETIRE"]):
            font.draw(s, item, W // 2, 104 + i * 16, GOLD if i == self.pause_i else GREY, align="center")
        r = self.run
        y = 150
        font.draw(s, "WEAPONS", W // 2, y, DIM, align="center")
        x = W // 2 - (len(r.weapons) * 44) // 2
        for wpn in WEAPONS:
            if wpn in r.weapons:
                font.draw(s, "%s%d" % (WEAPON_LETTER[wpn], r.weapons[wpn]), x + 22, y + 12, WEAPON_COL[wpn],
                          align="center")
                x += 44
        font.draw(s, "ROLL x%d   RECHARGE %.1fS" % (r.roll_max(), r.roll_cooldown() / 60), W // 2, y + 30, CYAN,
                  align="center")
        if r.chips:
            font.draw(s, "CHIPS", W // 2, y + 50, DIM, align="center")
            line = "  ".join("%s%s" % (perks.LABELS.get(k, k), "x%d" % v if v > 1 else "") for k, v in r.chips.items())
            for i in range(0, len(line), 36):
                font.draw(s, line[i:i + 36].strip(), W // 2, y + 62 + (i // 36) * 10, GREY, align="center")

    # ================================================================ HUD
    @staticmethod
    def mini_ship(s, x, y, col):
        pygame.draw.lines(s, col, True, [(x + 4, y), (x + 8, y + 6), (x + 4, y + 4), (x, y + 6)])

    def draw_hud(self):
        s, r, w = self.ui, self.run, self.world
        font.draw(s, "SCORE", 4, 3, DIM, font="tiny")
        font.draw(s, "%08d" % r.score, 4, 10, WHITE)
        best = max(self.save.best(r.difficulty), r.score)
        font.draw(s, "HIGH SCORE", W // 2 + 22, 3, DIM, font="tiny", align="center")
        font.draw(s, "%08d" % best, W // 2 + 22, 10, (255, 230, 150), align="center")
        for i in range(min(max(r.lives, 0), 5)):
            self.mini_ship(s, W - 12 - i * 11, 4, CYAN)
        if r.chain >= 2:
            m = r.mult()
            col = GOLD if m >= 4 else WHITE
            font.draw(s, "x%d" % m, 4, 20, col)
            font.draw(s, "%d" % r.chain, 20, 20, GREY)
            pygame.draw.rect(s, (60, 60, 70), (4, 29, 40, 2))
            pygame.draw.rect(s, col, (4, 29, int(40 * r.chain_t / 110), 2))
        # boss bar
        b = w.boss
        if b is not None and not b.dead and b.state != "enter":
            font.draw(s, b.title, 4, 34, (255, 150, 150), font="tiny")
            pygame.draw.rect(s, (12, 0, 4), (4, 41, W - 8, 5))
            k = max(0.0, b.hp / b.max_hp)
            pygame.draw.rect(s, (230, 40, 60) if not b.invuln else (120, 120, 140), (5, 42, int((W - 10) * k), 3))
            for th, _ in b.PHASES[1:]:
                x = 5 + int((W - 10) * th)
                pygame.draw.line(s, WHITE, (x, 41), (x, 45))
            secs = max(0, b.timer // 60)
            if secs < 20:
                font.draw(s, "%02d" % secs, W - 4, 33, RED, align="right")
            if b.label_t > 0 and (b.label_t > 20 or b.label_t % 4 < 2):
                font.draw(s, b.label, W // 2, 50, (255, 200, 200), align="center")
        elif w.midboss is not None and not w.midboss.dead and w.midboss.z < 120:
            e = w.midboss
            font.draw(s, e.label, 4, 34, (255, 200, 150), font="tiny")
            pygame.draw.rect(s, (12, 0, 4), (4, 41, 100, 4))
            pygame.draw.rect(s, (255, 150, 60), (5, 42, int(98 * max(0.0, e.hp / e.max_hp)), 2))
        if w.toast_t and (w.toast_t > 15 or w.toast_t % 4 < 2):
            font.draw(s, w.toast, W // 2, 62, WHITE, align="center")
        # ---- bottom left: shield and weapons
        font.draw(s, "SHIELD", 4, 284, DIM, font="tiny")
        low = r.shield <= 2 and (self.mt // 8) % 2
        for i in range(r.shield_max):
            on = i < r.shield
            c = (RED if low else GREEN) if on else (40, 50, 50)
            pygame.draw.rect(s, (0, 0, 0), (3 + i * 6, 290, 6, 9))
            pygame.draw.rect(s, c, (4 + i * 6, 291, 4, 7))
        wpn = r.weapon
        lv = r.weapons.get(wpn, 1)
        col = WEAPON_COL[wpn]
        font.draw(s, "%s PWR: %s" % (wpn, "MAX" if lv >= 4 else "LV%d" % lv), 4, 302, col)
        x = 4
        for wn in WEAPONS:
            have = wn in r.weapons
            c = WEAPON_COL[wn] if have else (45, 48, 60)
            if wn == wpn:
                pygame.draw.rect(s, c, (x - 1, 311, 9, 9), 1)
            font.draw(s, WEAPON_LETTER[wn], x + 1, 312, c, outline=None)
            x += 11
        # ---- bottom right: stage, bombs, rolls, overclock
        font.draw(s, "STAGE %02d" % (r.stage + 1), W - 4, 284, GREY, align="right", font="tiny")
        for i in range(r.bombs):
            cx = W - 8 - i * 9
            pygame.draw.circle(s, (12, 10, 24), (cx, 295), 4)
            pygame.draw.circle(s, (80, 130, 255), (cx, 295), 3)
            s.set_at((cx - 1, 294), (220, 235, 255))
        font.draw(s, "B", W - 12 - r.bombs * 9, 292, DIM, font="tiny")
        # roll charges: chevrons, plus the recharge bar for the next one
        p = w.player
        rx = W - 6
        for i in range(r.roll_max()):
            have = i < r.roll_charges
            c = CYAN if have else (40, 60, 70)
            x0 = rx - i * 10
            pygame.draw.lines(s, c, False, [(x0, 302), (x0 - 4, 305), (x0, 308)], 2)
            pygame.draw.lines(s, c, False, [(x0 - 4, 302), (x0 - 8, 305), (x0 - 4, 308)], 1)
        if r.roll_charges < r.roll_max():
            k = 1 - max(0, p.roll_cd) / max(1, r.roll_cooldown())
            bx = rx - r.roll_max() * 10 - 32
            pygame.draw.rect(s, (25, 35, 45), (bx, 304, 28, 3))
            pygame.draw.rect(s, CYAN, (bx, 304, int(28 * k), 3))
        font.draw(s, "ROLL", rx - r.roll_max() * 10 - (36 if r.roll_charges < r.roll_max() else 2), 302, DIM,
                  font="tiny", align="right")
        mx, my, mw = W - 56, 314, 52
        font.draw(s, "OC", mx - 12, 312, ORANGE if r.oc >= 1 or r.oc_time else DIM, font="tiny")
        pygame.draw.rect(s, (0, 0, 0), (mx - 1, my - 1, mw + 2, 5))
        pygame.draw.rect(s, (40, 30, 26), (mx, my, mw, 3))
        if r.oc_time > 0:
            pygame.draw.rect(s, (255, 120, 40) if (self.mt // 3) % 2 else (255, 200, 80),
                             (mx, my, int(mw * r.oc_time / r.oc_full()), 3))
        else:
            pygame.draw.rect(s, (255, 160, 60) if r.oc >= 1 else (170, 100, 50), (mx, my, int(mw * r.oc), 3))
            if r.oc >= 1 and (self.mt // 20) % 2:
                font.draw(s, "OC READY", W // 2 + 12, 312, ORANGE, align="center", font="tiny")

    # ================================================================ stage clear tally
    def _tally(self):
        w, r = self.world, self.run
        rows = []
        if w.boss_bonus:
            rows.append(("BOSS DELETED", w.boss_bonus, False))
        elif w.boss_fled:
            rows.append(("BOSS ESCAPED", 0, False))
        if w.no_miss:
            rows.append(("NO MISS", 20000 * (w.stage + 1), True))
        if w.gates_total:
            rows.append(("FIREWALLS %d/%d" % (w.gates_ok, w.gates_total), 1500 * w.gates_ok
                         + (10000 if w.gates_ok == w.gates_total else 0), True))
        rows.append(("PERFECT DODGES %d" % w.dodges, 1000 * w.dodges, True))
        rows.append(("BOMBS LEFT x%d" % r.bombs, 3000 * r.bombs, True))
        rows.append(("KILLS %d" % w.kills, w.kills * 50, True))
        return rows

    def tick_tally(self, inp):
        self.attract.update()
        if self.mt == 1:
            for label, pts, add in self.tally:
                if add:
                    self.run.add_score(int(pts * self.run.diff["score"]))
        if (inp.confirm and self.mt > 40) or self.mt > 360:
            self.world = None
            if self.run.stage >= len(STAGES) - 1:
                self.set_mode("ending")
                self.audio.song("title")
            elif self.run.practice:
                self.end_run(clear=True)
            else:
                self.offer = perks.offer(self.run)
                self.chip_i = 1 if len(self.offer) > 1 else 0
                self.solder_t = 0
                self.set_mode("chips")
                self.audio.song("title")

    def draw_tally(self):
        self.menu_bg(150, ship=True)
        s = self.ui
        font.draw(s, "STAGE %02d CLEAR" % (self.run.stage + 1), W // 2, 40, GOLD, 2, align="center")
        font.draw(s, STAGES[self.run.stage]["name"], W // 2, 62, GREY, align="center")
        for i, (label, pts, add) in enumerate(self.tally):
            if self.mt > 20 + i * 18:
                y = 96 + i * 16
                font.draw(s, label, 16, y, GREY)
                font.draw(s, "+%d" % (int(pts * self.run.diff["score"]) if add else pts), W - 16, y, WHITE,
                          align="right")
        if self.mt > 20 + len(self.tally) * 18:
            font.draw(s, "SCORE %08d" % self.run.score, W // 2, 228, WHITE, align="center")
            if (self.mt // 20) % 2:
                font.draw(s, "PRESS FIRE", W // 2, 264, GREY, align="center")

    # ================================================================ chip select
    def tick_chips(self, inp):
        self.attract.update()
        if self.solder_t:
            self.solder_t += 1
            if self.solder_t > 70:
                self.start_stage(self.run.stage + 1)
            return
        if not self.offer:
            self.start_stage(self.run.stage + 1)
            return
        n = len(self.offer)
        if inp.left:
            self.chip_i = (self.chip_i - 1) % n
            self.audio.play("menu", gap=1)
        if inp.right:
            self.chip_i = (self.chip_i + 1) % n
            self.audio.play("menu", gap=1)
        if inp.confirm and self.mt > 20:
            perks.apply(self.run, self.offer[self.chip_i])
            self.solder_t = 1
            self.audio.play("solder", gap=1)
            self.led_events.append(("chip", 0.5, 1.0))

    def draw_chips(self):
        self.menu_bg(130)
        s = self.ui
        font.draw(s, "UPGRADE", W // 2, 30, GOLD, 2, align="center")
        font.draw(s, "SOLDER ONE CHIP TO YOUR SHIP", W // 2, 52, GREY, align="center")
        n = len(self.offer)
        for i, c in enumerate(self.offer):
            cx = W // 2 + (i - (n - 1) / 2) * 76
            sel = i == self.chip_i
            y = 108 + (min(40, self.solder_t) if self.solder_t and sel else 0)
            perks.draw_chip(s, int(cx), y, c, sel, self.mt)
            have = self.run.chips.get(c, 0)
            if have:
                font.draw(s, "x%d" % have, int(cx), 132, DIM, align="center")
        c = self.offer[self.chip_i]
        name, _, _, col, _, desc = perks.CHIPS[c]
        pygame.draw.rect(s, (0, 0, 0, 220), (8, 156, W - 16, 56))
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
        r = self.run
        font.draw(s, "ROLL x%d  RECHARGE %.1fS  SHIELD %d" % (r.roll_max(), r.roll_cooldown() / 60, r.shield_max),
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
        nxt = STAGES[min(self.run.stage + 1, len(STAGES) - 1)]
        font.draw(s, "NEXT: " + nxt["name"], W // 2, 290, DIM, align="center")

    # ================================================================ continue / game over / entry
    def tick_cont(self, inp):
        left = 10 - self.mt // 60
        if inp.bomb or inp.back:
            self.mt = (self.mt // 60 + 1) * 60
        if inp.confirm and self.mt > 30:
            r = self.run
            r.continues += 1
            r.score = 0
            r.next_extend = 500000
            r.lives = r.diff["lives"] - 1
            r.bombs = r.start_bombs
            w = self.world
            w.state = w.prev_state
            w.player.respawn = 1
            self.set_mode("play")
            if w.boss is not None or w.state == "warning":
                self.audio.song("final" if r.stage == 4 else "boss")
            else:
                self.audio.song("stage%d" % r.stage)
            return
        if left < 0:
            self.end_run()

    def draw_cont(self):
        self.world.draw(self.screen)
        self.shade(180)
        s = self.ui
        font.draw(s, "CONTINUE?", W // 2, 110, WHITE, 2, align="center")
        font.draw(s, str(max(0, 9 - self.mt // 60)), W // 2, 140, GOLD, 4, align="center")
        font.draw(s, "FIRE: CONTINUE (SCORE RESETS)", W // 2, 190, GREY, align="center")
        font.draw(s, "BOMB: COUNT FASTER", W // 2, 202, DIM, align="center")

    def end_run(self, clear=False):
        r = self.run
        self.world = None
        self.final = (r.score, r.stage, r.loop)
        self.ending_clear = clear
        self.after_over = "title"
        if not r.practice and self.save.qualifies(r.difficulty, r.score):
            self.entry = [0, 0, 0]
            self.entry_i = 0
            self.after_over = "entry"
        self.set_mode("over")
        if not clear:
            self.audio.jingle("over")

    def tick_over(self, inp):
        self.attract.update()
        if (inp.confirm and self.mt > 60) or self.mt > 240:
            self.set_mode(self.after_over)
            self.audio.song("title")

    def draw_over(self):
        self.screen.fill((0, 0, 0))
        s = self.ui
        msg = "WELL PLAYED" if self.ending_clear else "GAME OVER"
        font.draw(s, msg, W // 2, 120, GOLD if self.ending_clear else RED, 3, align="center")
        font.draw(s, "SCORE %08d" % self.final[0], W // 2, 170, WHITE, align="center")
        font.draw(s, "REACHED STAGE %d" % (self.final[1] + 1), W // 2, 184, GREY, align="center")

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
                self.save.add(r.difficulty, name, r.score, r.stage, r.loop)
                self.audio.play("select", gap=1)
                self.score_diff = r.difficulty
                self.set_mode("scores")
        if inp.back and self.entry_i > 0:
            self.entry_i -= 1

    def draw_entry(self):
        self.screen.fill((0, 0, 0))
        s = self.ui
        font.draw(s, "NEW HIGH SCORE", W // 2, 70, GOLD, 2, align="center")
        font.draw(s, "%08d" % self.run.score, W // 2, 100, WHITE, 2, align="center")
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
        self.menu_bg(170)
        s = self.ui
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
            st = "%s%d" % ("L%d-" % (e.get("loop", 0) + 1) if e.get("loop") else "S", e.get("stage", 0) + 1)
            font.draw(s, st, W - 20, y, GREY, align="right")

    def option_items(self):
        st = self.settings
        items = [("MUSIC", "%d" % st["music"]), ("SOUND FX", "%d" % st["sfx"]), ("NEON GLOW", st["glow"]),
                 ("CRT FILTER", "ON" if st["crt"] else "OFF"), ("THROTTLE", st["depth"]),
                 ("AUTO FIRE", "ON" if st["autofire"] else "OFF"), ("SCREEN SHAKE", "ON" if st["shake"] else "OFF")]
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
        elif key == "NEON GLOW":
            opts = ["OFF", "LOW", "HIGH"]
            st["glow"] = opts[(opts.index(st["glow"]) + d) % 3] if st["glow"] in opts else "LOW"
        elif key == "CRT FILTER":
            st["crt"] = not st["crt"]
        elif key == "THROTTLE":
            st["depth"] = "SPRING" if st["depth"] == "FREE" else "FREE"
        elif key == "AUTO FIRE":
            st["autofire"] = not st["autofire"]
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

    OPTION_HELP = {
        "NEON GLOW": "BLOOM AROUND THE LINES",
        "CRT FILTER": "DARK CORNERS AND SCANLINES",
        "THROTTLE": "SPRING: RIGHT STICK SNAPS BACK",
        "AUTO FIRE": "R1 FIRES WITHOUT HOLDING",
    }

    def draw_options(self):
        self.menu_bg(170)
        s = self.ui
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

    REMAP_ORDER = ["fire", "bomb", "cycle", "roll", "oc", "start"]
    REMAP_NAMES = {"fire": "FIRE", "bomb": "BOMB", "cycle": "NEXT WEAPON", "roll": "BARREL ROLL",
                   "oc": "OVERCLOCK", "start": "PAUSE"}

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
        self.screen.fill((0, 0, 0))
        s = self.ui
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

    HOWTO = [
        ("MOVE", "L STICK / WASD"),
        ("THROTTLE", "R STICK / R F"),
        ("FIRE", "R1 / J SPACE"),
        ("BOMB", "R2 / K X"),
        ("NEXT WEAPON", "L1 / L TAB"),
        ("BARREL ROLL", "L2 / SHIFT"),
        ("OVERCLOCK", "TRIANGLE Y / O"),
        ("PAUSE", "START / ENTER"),
    ]
    TIPS = [
        "BARREL ROLL: UNTOUCHABLE FOR A",
        "  MOMENT. ROLL THROUGH A SHOT FOR",
        "  A PERFECT DODGE. IT RECHARGES.",
        "GRAZE AND DODGE TO FILL OC, THEN",
        "  OVERCLOCK: FASTER, HARDER, 2X.",
        "PODS CYCLE P S R M A. NEW LETTER",
        "  = NEW WEAPON, SAME = LEVEL UP.",
        "FLY THROUGH THE GREEN RING IN",
        "  EACH FIREWALL. RED IS A WALL.",
        "KILL UP CLOSE FOR DOUBLE POINTS.",
        "BEAT A BOSS, SOLDER ON A CHIP.",
    ]

    def tick_howto(self, inp):
        self.attract.update()
        if inp.back or (inp.confirm and self.mt > 10):
            self.set_mode("title")
            self.menu_i = 5

    def draw_howto(self):
        self.menu_bg(200, ship=False)
        s = self.ui
        font.draw(s, "HOW TO PLAY", W // 2, 10, GOLD, 2, align="center")
        for i, (k, v) in enumerate(self.HOWTO):
            y = 34 + i * 11
            font.draw(s, k, 8, y, CYAN)
            font.draw(s, v, W - 8, y, WHITE, align="right")
        for i, t in enumerate(self.TIPS):
            font.draw(s, t, 8, 128 + i * 11, GREY if t.startswith(" ") else WHITE)
        y = 128 + len(self.TIPS) * 11 + 6
        for i, wpn in enumerate(WEAPONS):
            font.draw(s, WEAPON_LETTER[wpn], 8, y + i * 9, WEAPON_COL[wpn], font="tiny")
            font.draw(s, WEAPON_INFO[wpn], 16, y + i * 9, GREY, font="tiny")

    # ================================================================ ending
    def tick_ending(self, inp):
        self.attract.update()
        if self.mt == 1:
            self.ending_choice = 0
        if self.mt > 300:
            if inp.up or inp.down:
                self.ending_choice = 1 - self.ending_choice
                self.audio.play("menu", gap=1)
            if inp.confirm:
                if self.ending_choice == 0:
                    self.run.loop += 1
                    self.start_stage(0)
                else:
                    self.end_run(clear=True)

    def draw_ending(self):
        self.menu_bg(170)
        s = self.ui
        r = self.run
        lines = [
            (20, "BLACK SCREEN DELETED", GOLD, 1),
            (60, "SIGNAL RESTORED", WHITE, 2),
            (110, "SCORE  %08d" % r.score, WHITE, 1),
            (130, "TIME  %d:%02d" % (r.ticks // 3600, (r.ticks // 60) % 60), GREY, 1),
            (150, "PERFECT DODGES  %d" % r.dodges, GREY, 1),
            (170, "BEST CHAIN  %d" % r.best_chain, GREY, 1),
            (190, "CONTINUES  %d" % r.continues, GREY, 1),
        ]
        for i, (t, text, col, sc) in enumerate(lines):
            if self.mt > t:
                y = 40 + i * 18 + (14 if i > 1 else 0)
                font.draw(s, text, W // 2, y, col, sc, align="center")
        if self.mt > 300:
            font.draw(s, "LOOP %d: OVERCLOCKED HARDER" % (r.loop + 2), W // 2, 230, ORANGE, align="center")
            for i, item in enumerate(["KEEP GOING", "FINISH"]):
                font.draw(s, item, W // 2, 252 + i * 14, GOLD if i == self.ending_choice else GREY, align="center")


__all__ = ["Game", "Run", "Save", "FAR"]
