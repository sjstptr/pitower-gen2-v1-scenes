"""The game around the stages: boot screen, title and menus, HUD, stage flow, chips, continues, scores, ending."""
import json
import math
import os

import pygame

from . import VERSION, bg, chips, font
from .art import WEAPON_COL, Art
from .audio import Audio
from .const import DIFF_ORDER, DIFFICULTIES, H, STAGES, W, clamp, rng
from .controls import ACTIONS
from .world import World

WHITE, GREY, DIM = (255, 255, 255), (150, 156, 175), (90, 96, 115)
GOLD, CYAN, RED, ORANGE = (255, 215, 90), (110, 230, 255), (255, 80, 90), (255, 160, 60)

GAME_LABELS = {"overclock": "OVERCLOCK", "overclock3d": "THIRD DIMENSION", "cacheprizes": "CACHE PRIZES",
               "rootaccess": "ROOT ACCESS",
               "defragged": "DEFRAGGED", "frontsidebust": "FRONT SIDE BUST"}


def switch_label(name):
    """The title menu line for a scene the game can hand over to: the case's launcher, or another game."""
    return "LAUNCHER" if name == "launcher" else "PLAY " + GAME_LABELS.get(name, name.upper())


BOOT_LINES = [
    ("PITOWER BIOS V2.8", WHITE), ("", WHITE),
    ("CPU: 4X CORTEX-A76 ......... OK", GREY), ("MEMORY TEST ................ OK", GREY),
    ("NVME0 ...................... OK", GREY), ("CASE FAN ............ SPINNING", GREY),
    ("", WHITE), ("SCANNING FOR MALWARE...", ORANGE), ("47 THREATS FOUND.", RED), ("", WHITE),
    ("LOADING OVERCLOCK.EXE", CYAN),
]


class Run:
    """One playthrough: score, lives, weapon, chips. Survives from stage to stage."""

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
        self.weapon, self.level = "PULSE", 1
        if stage > 0:           # practice from a later stage: start a bit stronger
            self.level = min(4, 1 + stage)
        self.chips = {}
        self.shield = 0
        self.chain = self.chain_t = 0
        self.best_chain = 0
        self.oc = 0.0
        self.oc_time = 0
        self.grazes = self.bits = 0
        self.continues = 0
        self.deaths = 0
        self.ticks = 0
        self.next_extend = 400000

    def mult(self):
        return 1 + min(self.chain, 70) // 10

    def add_score(self, pts, world=None):
        self.score += pts
        self.best_chain = max(self.best_chain, self.chain)
        while self.score >= self.next_extend:
            self.lives += 1
            self.next_extend += 600000 if self.next_extend < 1000000 else 1000000
            if world:
                world.fx.text(W / 2, 150, "EXTEND! 1UP", (120, 255, 140), 90)
                world.audio.play("oneup", gap=1)
                world.fx.events.append(("oneup", W / 2, 1.0))


class Save:
    def __init__(self, path):
        self.path = path
        self.data = {"scores": {}, "settings": {}, "pad": None, "unlocked": 0}
        try:
            with open(path) as f:
                self.data.update(json.load(f))
        except (OSError, ValueError, TypeError):
            pass
        s = self.data["settings"]
        for k, v in {"music": 6, "sfx": 8, "autofire": False, "shake": True, "leds": True,
                     "difficulty": "NORMAL"}.items():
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


class Game:
    def __init__(self, platform="pc", audio=True, save_path=None, max_sparks=320):
        self.platform = platform
        self.screen = pygame.Surface((W, H))
        self.layer = pygame.Surface((W, H))
        self.art = Art()
        self.audio = Audio(enabled=audio)
        self.save = Save(save_path)
        self.settings = self.save.data["settings"]
        self.max_sparks = max_sparks
        self._apply_volume()
        self.controls = None            # the front end hands this over (for controller set-up)
        self.mode, self.mt = "boot", 0
        self.menu_i = 0
        self.title_bg = bg.make(0, seed=77)
        self.run = None
        self.world = None
        self.led_events = []
        self.quit_requested = False
        self.exit_requested = False     # Pi: leave the game, back to the screen's other scenes
        self.switch_to = []             # Pi: the other OVERCLOCK games, offered on the title menu
        self.switch_requested = None
        self.paused = False
        self.pause_i = 0
        self.idle = 0
        self.demo = False
        self.bot = None
        self.practice_stage = 0
        self._logo = None
        mini = pygame.transform.smoothscale(self.art.ship, (8, 9))
        self.life_icon = mini
        b = pygame.Surface((7, 7), pygame.SRCALPHA)
        pygame.draw.circle(b, (12, 10, 24), (3, 3), 3)
        pygame.draw.circle(b, (80, 130, 255), (3, 3), 2)
        b.set_at((2, 2), (220, 235, 255))
        self.bomb_icon = b

    # ================================================================ plumbing
    def _apply_volume(self):
        self.audio.sfx_vol = self.settings["sfx"] / 10
        self.audio.set_music_vol(self.settings["music"] / 10 * 0.8)

    def set_mode(self, m):
        self.mode, self.mt = m, 0
        self.menu_i = 0

    def tick(self, inp):
        self.mt += 1
        if self.world:
            self.led_events.extend(self.world.fx.events)
            self.world.fx.events.clear()
        getattr(self, "tick_" + self.mode)(inp)
        if len(self.led_events) > 40:
            del self.led_events[:-40]

    def draw(self):
        getattr(self, "draw_" + self.mode)()
        return self.screen

    def diff_name(self):
        return self.settings.get("difficulty", "NORMAL")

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
        s = self.screen
        s.fill((0, 0, 0))
        n = min(len(BOOT_LINES), self.mt // 7 + 1)
        for i, (line, col) in enumerate(BOOT_LINES[:n]):
            font.draw(s, line, 8, 14 + i * 11, col, outline=None)
        if (self.mt // 15) % 2:
            font.draw(s, "_", 8 + font.width(BOOT_LINES[n - 1][0]) + 2, 14 + (n - 1) * 11, WHITE, outline=None)

    # ================================================================ title
    def title_items(self):
        items = ["START", "DIFFICULTY  %s" % self.diff_name()]
        unlocked = self.save.data.get("unlocked", 0)
        if unlocked > 0:
            items.append("PRACTICE  STAGE %d" % (self.practice_stage + 1))
        items += ["OPTIONS", "HIGH SCORES", "HOW TO PLAY"]
        for name in self.switch_to:
            items.append(switch_label(name))
        items.append("QUIT" if self.platform == "pc" else "EXIT GAME")
        return items

    def tick_title(self, inp):
        self.title_bg.update()
        items = self.title_items()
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
        else:
            if self.platform == "pc":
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
            self._logo = out
        return self._logo

    def draw_title(self):
        s = self.screen
        self.title_bg.draw(s)
        shade = pygame.Surface((W, H))
        shade.fill((0, 0, 0))
        shade.set_alpha(140)
        s.blit(shade, (0, 0))
        lg = self.logo()
        y = 52 + int(math.sin(self.mt * 0.04) * 2)
        g = self.art.glow_for("orange", 32)
        for gx in (W // 2 - 60, W // 2, W // 2 + 60):
            s.blit(g, (gx - 32, y - 20), special_flags=pygame.BLEND_ADD)
        s.blit(lg, (W // 2 - lg.get_width() // 2, y))
        font.draw(s, "A PITOWER SHOOTER", W // 2, y + 30, GREY, align="center")
        # little ship doing a flyby
        fx = (self.mt * 1.5) % (W + 300) - 40
        if fx < W + 20:
            s.blit(self.art.ship, (int(fx), 128 + int(math.sin(self.mt * 0.05) * 6)))
        items = self.title_items()
        step = 14 if len(items) <= 9 else 13      # all four games listed: squeeze up off the HI score
        for i, item in enumerate(items):
            yy = 162 + i * step
            sel = i == self.menu_i
            col = GOLD if sel else GREY
            if sel:
                font.draw(s, ">", W // 2 - 66, yy, GOLD)
                if "  " in item:
                    font.draw(s, "<", W // 2 + 62, yy, GOLD)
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
        self.run.weapon = rng.choice(("PULSE", "SCATTER", "RAIL", "SWARM"))
        self.run.level = 3
        self.bot = Bot(self)
        self.start_stage(self.run.stage)
        self.audio.song(None)

    def start_stage(self, stage):
        self.run.stage = stage
        self.run.shield = self.run.chips.get("SHIELD", 0)
        self.world = World(self, self.run, stage)
        self.paused = False
        self.set_mode("play")
        if not self.demo:
            self.audio.song("stage%d" % stage)
            if not self.run.practice:
                if stage > self.save.data.get("unlocked", 0):
                    self.save.data["unlocked"] = stage
                    self.save.write()

    def tick_play(self, inp):
        w = self.world
        if self.demo:
            if inp.any or self.mt > 60 * 40 or w.state in ("over", "clear"):
                self.demo = False
                self.world = None
                self.set_mode("title")
                self.idle = 0
                self.audio.song("title")
                return
            inp = self.bot.snapshot()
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
        w.tick(inp)
        if w.state == "clear" and w.state_t > 20:
            self.audio.jingle("clear")
            self.tally = self._tally()
            self.set_mode("tally")
        elif w.state == "over" and w.state_t > 70:
            self.audio.song(None)
            self.set_mode("cont")

    def _tick_pause(self, inp):
        items = ["RESUME", "RETIRE"]
        if inp.up or inp.down:
            self.pause_i = 1 - self.pause_i
            self.audio.play("menu", gap=1)
        if inp.start or inp.back or (inp.confirm and self.pause_i == 0):
            self.paused = False
            if self.audio.enabled:
                self.audio.music_ch.unpause()
            return
        if inp.confirm and items[self.pause_i] == "RETIRE":
            self.paused = False
            self.audio.song(None)
            self.end_run()

    def draw_play(self):
        w, s = self.world, self.screen
        w.draw(self.layer)
        ox, oy = w.fx.offset(self.settings.get("shake", True))
        if ox or oy:
            s.fill((0, 0, 0))
        s.blit(self.layer, (ox, oy))
        self.draw_hud()
        if w.t < 170 and w.state == "play":
            self._draw_stage_card(w.t)
        if w.state == "warning":
            self._draw_warning(w.state_t)
        if w.state == "over":
            font.draw(s, "SIGNAL LOST", W // 2, H // 2 - 4, RED, 2, align="center")
        if self.demo:
            if (self.mt // 30) % 2:
                font.draw(s, "DEMO", W // 2, H // 2 + 40, GOLD, 2, align="center")
            font.draw(s, "PRESS ANY BUTTON", W // 2, H // 2 + 62, GREY, align="center")
        if self.paused:
            self._draw_pause()

    def _draw_stage_card(self, t):
        s = self.screen
        st = STAGES[self.run.stage]
        k = min(1.0, t / 20) if t < 140 else max(0.0, (170 - t) / 30)
        if k <= 0:
            return
        band = pygame.Surface((W, 60))
        band.fill((0, 0, 0))
        band.set_alpha(int(170 * k))
        s.blit(band, (0, 110))
        loop = "  LOOP %d" % (self.run.loop + 1) if self.run.loop else ""
        font.draw(s, "STAGE %d%s" % (self.run.stage + 1, loop), W // 2, 116, GREY, align="center")
        name = st["name"][: max(0, int(t / 2))]
        font.draw(s, name, W // 2, 130, GOLD, 2, align="center")
        font.draw(s, st["sub"], W // 2, 152, DIM, align="center")

    def _draw_warning(self, t):
        s = self.screen
        if (t // 12) % 2 == 0:
            band = pygame.Surface((W, 44))
            band.fill((90, 0, 10))
            band.set_alpha(170)
            s.blit(band, (0, 118))
            for x in range(-20, W + 20, 16):
                o = (t * 2) % 16
                pygame.draw.polygon(s, (200, 30, 40), [(x + o, 118), (x + o + 8, 118), (x + o, 126), (x + o - 8, 126)])
                pygame.draw.polygon(s, (200, 30, 40), [(x - o, 154), (x - o + 8, 154), (x - o, 162), (x - o - 8, 162)])
            font.draw(s, "WARNING", W // 2, 128, (255, 90, 90), 2, align="center")
        name = STAGES[self.run.stage]["boss"] + " DETECTED"
        font.draw(s, name, W // 2, 168, (255, 200, 200), align="center")

    def _draw_pause(self):
        s = self.screen
        shade = pygame.Surface((W, H))
        shade.fill((0, 0, 0))
        shade.set_alpha(170)
        s.blit(shade, (0, 0))
        font.draw(s, "PAUSED", W // 2, 100, WHITE, 2, align="center")
        for i, item in enumerate(["RESUME", "RETIRE"]):
            font.draw(s, item, W // 2, 140 + i * 16, GOLD if i == self.pause_i else GREY, align="center")
        r = self.run
        if r.chips:
            font.draw(s, "CHIPS", W // 2, 196, DIM, align="center")
            line = "  ".join("%s%s" % (chips.LABELS.get(k, k), "x%d" % v if v > 1 else "") for k, v in r.chips.items())
            for i in range(0, len(line), 36):
                font.draw(s, line[i:i + 36].strip(), W // 2, 208 + (i // 36) * 10, GREY, align="center")

    # ================================================================ HUD
    def draw_hud(self):
        s, r, w = self.screen, self.run, self.world
        font.draw(s, "%08d" % r.score, 3, 3, WHITE)
        for i in range(min(max(r.lives, 0), 7)):
            s.blit(self.life_icon, (W - 11 - i * 9, 2))
        for i in range(r.bombs):
            s.blit(self.bomb_icon, (W - 10 - i * 9, 13))
        if r.shield:
            font.draw(s, "S" * r.shield, W - 12 - r.bombs * 9, 12, (120, 200, 255), align="right")
        if r.chain >= 2:
            m = r.mult()
            col = GOLD if m >= 4 else WHITE
            font.draw(s, "x%d" % m, 3, 13, col)
            font.draw(s, "%d" % r.chain, 18, 13, GREY)
            pygame.draw.rect(s, (60, 60, 70), (3, 22, 40, 2))
            pygame.draw.rect(s, col, (3, 22, int(40 * r.chain_t / 110), 2))
        # boss bar
        b = w.boss
        if b is not None and not b.dead and b.phase >= 0:
            font.draw(s, b.title, 3, 27, (255, 150, 150), font="tiny", outline=(0, 0, 0))
            pygame.draw.rect(s, (12, 0, 4), (3, 34, W - 6, 5))
            k = max(0.0, b.hp / b.max_hp)
            pygame.draw.rect(s, (230, 40, 60) if not b.invuln else (120, 120, 140), (4, 35, int((W - 8) * k), 3))
            for th, _, _ in b.PHASES[1:]:
                x = 4 + int((W - 8) * th)
                pygame.draw.line(s, (255, 255, 255), (x, 34), (x, 38))
            secs = max(0, b.timer // 60)
            if secs < 20:
                font.draw(s, "%02d" % secs, W - 4, 26, RED, align="right")
            if b.label_t > 0:
                b.label_t -= 1
                if b.label_t > 20 or b.label_t % 4 < 2:
                    font.draw(s, b.label, W // 2, 44, (255, 200, 200), align="center")
        # weapon
        col = WEAPON_COL[r.weapon]
        font.draw(s, r.weapon, 3, H - 11, col)
        x0 = 4 + font.width(r.weapon) + 4
        for i in range(4):
            c = col if i < r.level else (50, 52, 64)
            pygame.draw.rect(s, (0, 0, 0), (x0 + i * 5 - 1, H - 10, 5, 7))
            pygame.draw.rect(s, c, (x0 + i * 5, H - 9, 3, 5))
        # overclock meter
        mx, my, mw = W - 66, H - 9, 50
        font.draw(s, "OC", mx - 14, H - 11, ORANGE if r.oc >= 1 or r.oc_time else GREY)
        pygame.draw.rect(s, (0, 0, 0), (mx - 1, my - 1, mw + 2, 6))
        pygame.draw.rect(s, (40, 30, 26), (mx, my, mw, 4))
        if r.oc_time > 0:
            full = (7 + 3 * r.chips.get("HEATSINK", 0)) * 60
            pygame.draw.rect(s, (255, 120, 40) if (self.mt // 3) % 2 else (255, 200, 80),
                             (mx, my, int(mw * r.oc_time / full), 4))
        else:
            pygame.draw.rect(s, (255, 160, 60) if r.oc >= 1 else (170, 100, 50), (mx, my, int(mw * r.oc), 4))
            if r.oc >= 1 and (self.mt // 20) % 2:
                font.draw(s, "READY", mx + mw // 2, my - 10, ORANGE, align="center", font="tiny")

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
        rows.append(("BOMBS LEFT x%d" % r.bombs, 3000 * r.bombs, True))
        bt = w.boss_time / 60
        rows.append(("BOSS TIME %d.%ds" % (int(bt), int(bt * 10) % 10), max(0, int((90 - bt) * 300)), True))
        rows.append(("KILLS %d" % w.kills, w.kills * 50, True))
        return rows

    def tick_tally(self, inp):
        if self.world:
            self.world.bg.update()
        if self.mt == 1:
            for label, pts, add in self.tally:
                if add:
                    self.run.add_score(int(pts * self.run.diff["score"]))
        if (inp.confirm and self.mt > 40) or self.mt > 330:
            self.world = None
            if self.run.stage >= len(STAGES) - 1:
                self.set_mode("ending")
                self.audio.song("title")
            elif self.run.practice:
                self.end_run(clear=True)
            else:
                self.offer = chips.offer(self.run)
                self.chip_i = 1
                self.solder_t = 0
                self.set_mode("chips")
                self.audio.song("title")

    def draw_tally(self):
        s = self.screen
        if self.world:
            self.world.bg.draw(s)
        shade = pygame.Surface((W, H))
        shade.set_alpha(150)
        s.blit(shade, (0, 0))
        font.draw(s, "STAGE %d CLEAR" % (self.run.stage + 1), W // 2, 50, GOLD, 2, align="center")
        for i, (label, pts, add) in enumerate(self.tally):
            if self.mt > 20 + i * 18:
                y = 100 + i * 16
                font.draw(s, label, 20, y, GREY)
                font.draw(s, "+%d" % int(pts * self.run.diff["score"]) if add else "+%d" % pts, W - 20, y, WHITE,
                          align="right")
        if self.mt > 20 + len(self.tally) * 18:
            font.draw(s, "SCORE %08d" % self.run.score, W // 2, 220, WHITE, align="center")
            if (self.mt // 20) % 2:
                font.draw(s, "PRESS FIRE", W // 2, 260, GREY, align="center")

    # ================================================================ chip select
    def tick_chips(self, inp):
        self.title_bg.update()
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
            chips.apply(self.run, self.offer[self.chip_i])
            self.solder_t = 1
            self.audio.play("solder", gap=1)
            self.led_events.append(("chip", W / 2, 1.0))

    def draw_chips(self):
        s = self.screen
        s.fill((4, 22, 14))
        self.title_bg.draw(s)
        shade = pygame.Surface((W, H))
        shade.set_alpha(120)
        s.blit(shade, (0, 0))
        font.draw(s, "UPGRADE", W // 2, 30, GOLD, 2, align="center")
        font.draw(s, "SOLDER ONE CHIP TO YOUR SHIP", W // 2, 52, GREY, align="center")
        n = len(self.offer)
        for i, c in enumerate(self.offer):
            cx = W // 2 + (i - (n - 1) / 2) * 74
            sel = i == self.chip_i
            draw_y = 112
            if self.solder_t and sel:
                draw_y += min(40, self.solder_t)
            chips.draw_chip(s, int(cx), draw_y, c, sel, self.mt)
            have = self.run.chips.get(c, 0)
            if have:
                font.draw(s, "x%d" % have, int(cx), 134, DIM, align="center")
        c = self.offer[self.chip_i]
        name, mx, _, col, desc = chips.CHIPS[c]
        pygame.draw.rect(s, (0, 0, 0), (8, 160, W - 16, 52))
        pygame.draw.rect(s, col, (8, 160, W - 16, 52), 1)
        font.draw(s, name, W // 2, 168, col, align="center")
        words, lines, cur = desc.split(), [], ""
        for wd in words:
            if len(cur) + len(wd) + 1 > 34:
                lines.append(cur)
                cur = wd
            else:
                cur = (cur + " " + wd).strip()
        lines.append(cur)
        for i, ln in enumerate(lines):
            font.draw(s, ln, W // 2, 184 + i * 10, WHITE, align="center")
        if self.solder_t:
            k = self.solder_t
            if k < 40 and k % 2 == 0:
                cx = W // 2 + (self.chip_i - (n - 1) / 2) * 74
                for _ in range(3):
                    g = self.art.glows[("yellow", 3)]
                    s.blit(g, (int(cx + rng.uniform(-24, 24)) - 3, int(112 + min(40, k) + 15)), special_flags=pygame.BLEND_ADD)
            font.draw(s, "SOLDERED!", W // 2, 240, GOLD, 2, align="center")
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
            r.next_extend = 400000
            r.lives = r.diff["lives"] - 1
            r.bombs = r.start_bombs
            w = self.world
            w.state = "boss" if w.boss is not None else "play"
            w.player.respawn = 1
            self.set_mode("play")
            self.audio.song(("final" if r.stage == 4 else "boss") if w.boss is not None else "stage%d" % r.stage)
            return
        if left < 0:
            self.end_run()

    def draw_cont(self):
        s = self.screen
        self.world.draw(s)
        shade = pygame.Surface((W, H))
        shade.set_alpha(180)
        s.blit(shade, (0, 0))
        font.draw(s, "CONTINUE?", W // 2, 110, WHITE, 2, align="center")
        left = max(0, 9 - self.mt // 60)
        font.draw(s, str(left), W // 2, 140, GOLD, 4, align="center")
        font.draw(s, "FIRE: CONTINUE (SCORE RESETS)", W // 2, 190, GREY, align="center")
        font.draw(s, "BOMB: COUNT FASTER", W // 2, 202, DIM, align="center")

    def end_run(self, clear=False):
        r = self.run
        self.world = None
        self.final = (r.score, r.stage, r.loop)
        self.ending_clear = clear
        if not r.practice and self.save.qualifies(r.difficulty, r.score):
            self.entry = [0, 0, 0]
            self.entry_i = 0
            self.set_mode("over")
            self.after_over = "entry"
        else:
            self.set_mode("over")
            self.after_over = "title"
        if not clear:
            self.audio.jingle("over")

    def tick_over(self, inp):
        if (inp.confirm and self.mt > 60) or self.mt > 240:
            if self.after_over == "entry":
                self.set_mode("entry")
                self.audio.song("title")
            else:
                self.set_mode("title")
                self.audio.song("title")

    def draw_over(self):
        s = self.screen
        s.fill((0, 0, 0))
        msg = "WELL PLAYED" if self.ending_clear else "GAME OVER"
        font.draw(s, msg, W // 2, 120, RED if not self.ending_clear else GOLD, 3, align="center")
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
        s = self.screen
        s.fill((0, 0, 0))
        font.draw(s, "NEW HIGH SCORE", W // 2, 70, GOLD, 2, align="center")
        font.draw(s, "%08d" % self.run.score, W // 2, 100, WHITE, 2, align="center")
        font.draw(s, "ENTER YOUR INITIALS", W // 2, 140, GREY, align="center")
        for i in range(3):
            x = W // 2 - 30 + i * 30
            sel = i == self.entry_i
            ch = self.LETTERS[self.entry[i]]
            font.draw(s, ch, x, 166, GOLD if sel else WHITE, 3, align="center")
            if sel and (self.mt // 10) % 2:
                pygame.draw.rect(s, GOLD, (x - 8, 192, 16, 2))
        font.draw(s, "UP/DOWN LETTER   FIRE NEXT", W // 2, 230, DIM, align="center")

    # ================================================================ scores, options, how to play
    def tick_scores(self, inp):
        self.title_bg.update()
        if inp.left or inp.right:
            i = DIFF_ORDER.index(self.score_diff)
            self.score_diff = DIFF_ORDER[(i + (1 if inp.right else -1)) % len(DIFF_ORDER)]
            self.audio.play("menu", gap=1)
        if inp.back or (inp.confirm and self.mt > 10):
            self.set_mode("title")

    def draw_scores(self):
        s = self.screen
        self.title_bg.draw(s)
        shade = pygame.Surface((W, H))
        shade.set_alpha(170)
        s.blit(shade, (0, 0))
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
        items = [("MUSIC", "%d" % st["music"]), ("SOUND FX", "%d" % st["sfx"]),
                 ("AUTO FIRE", "ON" if st["autofire"] else "OFF"), ("SCREEN SHAKE", "ON" if st["shake"] else "OFF")]
        if self.platform == "pc":
            items.append(("LED PREVIEW", "ON" if st["leds"] else "OFF"))
        items += [("CONTROLLER", "SET UP"), ("BACK", "")]
        return items

    def tick_options(self, inp):
        self.title_bg.update()
        items = self.option_items()
        if inp.up:
            self.menu_i = (self.menu_i - 1) % len(items)
            self.audio.play("menu", gap=1)
        if inp.down:
            self.menu_i = (self.menu_i + 1) % len(items)
            self.audio.play("menu", gap=1)
        key = items[self.menu_i][0]
        st = self.settings
        d = (1 if inp.right or inp.confirm else -1 if inp.left else 0)
        if inp.back:
            self.save.write()
            self.set_mode("title")
            self.menu_i = 3
            return
        if not d:
            return
        if key in ("MUSIC", "SOUND FX"):
            k = "music" if key == "MUSIC" else "sfx"
            if inp.confirm:
                st[k] = (st[k] + 1) % 11          # FIRE steps up and wraps round to 0
            else:
                st[k] = clamp(st[k] + d, 0, 10)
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
        elif key == "BACK" and inp.confirm:
            self.save.write()
            self.set_mode("title")
            self.menu_i = 3
            return
        self._apply_volume()
        self.audio.play("menu", gap=1)

    def draw_options(self):
        s = self.screen
        self.title_bg.draw(s)
        shade = pygame.Surface((W, H))
        shade.set_alpha(170)
        s.blit(shade, (0, 0))
        font.draw(s, "OPTIONS", W // 2, 40, GOLD, 2, align="center")
        for i, (k, v) in enumerate(self.option_items()):
            y = 90 + i * 18
            sel = i == self.menu_i
            col = GOLD if sel else GREY
            font.draw(s, k, 30, y, col)
            if v:
                font.draw(s, v, W - 30, y, WHITE if sel else GREY, align="right")
            if sel:
                font.draw(s, ">", 20, y, GOLD)
        pad = self.controls.pad_name if self.controls else None
        font.draw(s, ("PAD: " + pad[:30]) if pad else "NO GAMEPAD FOUND", W // 2, H - 30, DIM, align="center",
                  font="big")

    REMAP_ORDER = ["fire", "bomb", "oc", "focus", "start"]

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
                base = self.controls.base_map()
                m = {k: list(v) for k, v in base.items()}
                m.update(self.remap)
                taken = {x for k in self.REMAP_ORDER for x in m[k]}
                m["back"] = [x for x in base["back"] if x not in taken] or [8]
                self.controls.pad_map = self.controls.custom = m
                self.save.data["pad"] = m
                self.save.write()
                self.set_mode("options")
                self.menu_i = len(self.option_items()) - 2
            break
        if self.mt > 60 * 20:
            self.set_mode("options")

    def draw_remap(self):
        s = self.screen
        s.fill((0, 0, 0))
        font.draw(s, "CONTROLLER SET UP", W // 2, 40, GOLD, align="center")
        if not self.controls or not self.controls.joys:
            font.draw(s, "NO GAMEPAD FOUND", W // 2, 140, RED, align="center")
            font.draw(s, "PLUG ONE IN AND TRY AGAIN", W // 2, 156, GREY, align="center")
            return
        names = {"fire": "FIRE", "bomb": "BOMB", "oc": "OVERCLOCK", "focus": "FOCUS", "start": "PAUSE"}
        for i, act in enumerate(self.REMAP_ORDER):
            y = 90 + i * 18
            done = i < self.remap_i
            col = (90, 200, 120) if done else GOLD if i == self.remap_i else DIM
            font.draw(s, names[act], 40, y, col)
            if done:
                font.draw(s, "BUTTON %d" % self.remap[act][0], W - 40, y, WHITE, align="right")
        if self.remap_i < len(self.REMAP_ORDER) and (self.mt // 15) % 2:
            font.draw(s, "PRESS THE BUTTON FOR " + names[self.REMAP_ORDER[self.remap_i]], W // 2, 210, WHITE,
                      align="center")

    HOWTO = [
        ("MOVE", "STICK, D-PAD, ARROWS"),
        ("FIRE", "A  /  Z"),
        ("BOMB", "B  /  X"),
        ("OVERCLOCK", "Y  /  C"),
        ("FOCUS", "LB RB RT  /  SHIFT"),
        ("PAUSE", "START  /  ENTER"),
    ]
    TIPS = [
        "FOCUS: SLOW MOVE, TIGHT FIRE.",
        "BOMB: A FAKE CRASH SCREEN THAT",
        "  WIPES OUT EVERY BULLET.",
        "GRAZE BULLETS TO FILL THE OC BAR,",
        "  THEN OVERCLOCK FOR 2X SCORE.",
        "KILL FAST TO CHAIN UP TO x8.",
        "PODS CYCLE P S R M. SAME WEAPON",
        "  AS YOURS = LEVEL UP.",
        "SWARM: HOLD FOCUS TO LOAD A",
        "  MISSILE VOLLEY, LET GO TO FIRE.",
        "BEAT A BOSS, SOLDER ON A CHIP.",
    ]

    def tick_howto(self, inp):
        self.title_bg.update()
        if inp.back or (inp.confirm and self.mt > 10):
            self.set_mode("title")
            self.menu_i = 5

    def draw_howto(self):
        s = self.screen
        self.title_bg.draw(s)
        shade = pygame.Surface((W, H))
        shade.set_alpha(200)
        s.blit(shade, (0, 0))
        font.draw(s, "HOW TO PLAY", W // 2, 14, GOLD, 2, align="center")
        for i, (k, v) in enumerate(self.HOWTO):
            y = 42 + i * 12
            font.draw(s, k, 10, y, CYAN)
            font.draw(s, v, W - 10, y, WHITE, align="right")
        for i, t in enumerate(self.TIPS):
            font.draw(s, t, 10, 126 + i * 11, GREY if t.startswith(" ") else WHITE)
        font.draw(s, "PADS: SET BUTTONS IN OPTIONS", W // 2, H - 14, DIM, align="center")

    # ================================================================ ending
    def tick_ending(self, inp):
        self.title_bg.update()
        if self.mt == 1:
            self.ending_choice = 0
        if self.mt > 300:
            if inp.up or inp.down:
                self.ending_choice = 1 - self.ending_choice
                self.audio.play("menu", gap=1)
            if inp.confirm:
                if self.ending_choice == 0:
                    r = self.run
                    r.loop += 1
                    self.start_stage(0)
                else:
                    self.end_run(clear=True)

    def draw_ending(self):
        s = self.screen
        self.title_bg.draw(s)
        shade = pygame.Surface((W, H))
        shade.set_alpha(190)
        s.blit(shade, (0, 0))
        r = self.run
        lines = [
            (20, "KERNEL PANIC RESOLVED", GOLD, 1),
            (60, "SYSTEM RESTORED", WHITE, 2),
            (110, "SCORE  %08d" % r.score, WHITE, 1),
            (130, "TIME  %d:%02d" % (r.ticks // 3600, (r.ticks // 60) % 60), GREY, 1),
            (150, "GRAZES  %d" % r.grazes, GREY, 1),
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
                font.draw(s, item, W // 2, 252 + i * 14, GOLD if i == self.ending_choice else GREY,
                          align="center")
