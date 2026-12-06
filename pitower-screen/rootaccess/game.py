"""OVERCLOCK: ROOT ACCESS as one object the Pi scene and the PC window both drive: tick(input, dt),
draw(dt). Modes: the title (a bot plays a demo hero behind it), loading a floor, play, the pause menu,
the GEAR and SKILLS screens, and SEGMENTATION FAULT. Each class keeps its own hero, saved as JSON between
sessions (version 2: {"heroes": {class: hero}, "current": class}; a version 1 save's one hero is a RAY
TRACER and moves across, with a copy of the old file kept beside it)."""
import json
import os
import random
import shutil

import pygame

from . import VERSION, items
from .art import Art
from .audio import Audio
from .bot import Bot
from .classes import CLASS_ORDER, INFO, RAY
from .const import AREA, BOSS_PAGE, CAM_X, CAM_Y, H, PAGES, RING_NAMES, W
from .hero import ORDER, Hero
from .render import Renderer
from .ui import Minimap
from .world import World, screen_to_world
from . import ui

IDLE_TITLE = 180.0        # seconds of nobody playing before the game saves and goes back to the title
AUTOSAVE = 60.0
DEMO_TIME = 150.0
GAME_LABELS = {"overclock": "OVERCLOCK", "overclock3d": "THIRD DIMENSION", "cacheprizes": "CACHE PRIZES",
               "rootaccess": "ROOT ACCESS",
               "defragged": "DEFRAGGED", "frontsidebust": "FRONT SIDE BUST"}


def switch_label(name):
    """The title menu line for a scene the game can hand over to: the case's launcher, or another game."""
    return "LAUNCHER" if name == "launcher" else "PLAY " + GAME_LABELS.get(name, name.upper())


class Game:
    def __init__(self, platform="pc", seed=None, audio=True, save_path=None, autoplay=False, god=False,
                 start_mode="title", cls=None):
        self.platform = platform
        self.seed = seed
        self.rnd = random.Random(seed)
        self.version = VERSION
        self.art = Art()
        self.audio = Audio(enabled=audio)
        self.save_path = save_path
        self.data = self._load()
        self.saved = {c: Hero(h) for c, h in self.data.get("heroes", {}).items() if c in INFO and h}
        cur = self.data.get("current", RAY)
        self.title_cls = cls or (cur if cur in INFO else RAY)
        self.autoplay = autoplay          # the bot plays the real hero too (testing, measuring)
        self.god = god
        self.show_stats = False
        self.stats_line = ""
        self.fps = 0.0
        self.frames = 0
        self.t = 0.0
        self.led_events = []
        self.exit_requested = False
        self.switch_to = []               # Pi: the other OVERCLOCK games, offered on the title menu
        self.switch_requested = None
        self.mode = "title"
        self.title_cur = 1                # CONTINUE (or NEW), under the class row
        self.title_ring = self.saved_hero.ring if self.saved_hero else 3
        self.confirm = None
        self.pause_cur = 0
        self.inv_cur = ("bag", 0)
        self.sk_cur = 0
        self.menu_from = "play"
        self.pending = None
        self.loading_shown = False
        self.idle = 0.0
        self.save_t = AUTOSAVE
        self._red = {}
        self.world = self.render = self.minimap = self.bot = None
        self.hero = None
        self._demo()
        if start_mode == "play":
            self.start(new=self.saved_hero is None)

    # ---------------------------------------------------------------- saving
    @property
    def saved_hero(self):
        """The saved hero of the class picked on the title screen, or None."""
        return self.saved.get(self.title_cls)

    def _load(self):
        if not self.save_path:
            return {}
        try:
            with open(self.save_path) as f:
                data = json.load(f)
        except (OSError, ValueError):
            return {}
        if not isinstance(data, dict):
            return {}
        if "hero" in data and "heroes" not in data:      # version 1: one hero, a RAY TRACER
            try:
                if not os.path.exists(self.save_path + ".v1"):
                    shutil.copyfile(self.save_path, self.save_path + ".v1")
            except OSError:
                pass
            h = data.pop("hero") or {}
            cls = h.setdefault("cls", RAY)
            data["heroes"] = {cls: h} if h else {}
            data["current"] = cls
            data["version"] = 2
        return data

    def save(self):
        if not self.save_path or self.hero is None or self.world is None or self.world.demo:
            return
        cls = self.hero.cls
        self.data.setdefault("heroes", {})[cls] = self.hero.to_dict()
        self.data["current"] = cls
        self.data["version"] = 2
        self.saved[cls] = Hero(self.data["heroes"][cls])
        try:
            os.makedirs(os.path.dirname(self.save_path) or ".", exist_ok=True)
            tmp = self.save_path + ".tmp"
            with open(tmp, "w") as f:
                json.dump(self.data, f)
            os.replace(tmp, self.save_path)
        except OSError:
            pass
        self.save_t = AUTOSAVE

    # ---------------------------------------------------------------- worlds
    def _use(self, world, bot):
        self.world = world
        self.render = Renderer(world, self.art)
        self.minimap = Minimap(world)
        self.bot = bot
        self.hero = world.hero

    def _demo(self, cls=None):
        """A throwaway hero for the title screen: the class picked there, some levels, some gear, random
        skill variants."""
        rnd = self.rnd
        cls = cls or self.title_cls
        lvl = rnd.randint(6, 15)
        hero = Hero(cls=cls)
        hero.add_xp(sum(items.xp_to_next(k) for k in range(1, lvl)))
        for slot in items.SLOTS:
            hero.gear[slot] = items.generate(rnd, lvl, items.roll_rarity(rnd, 2.0), slot, cls=cls)
        for sk in ORDER:
            have = hero.variants(sk)
            if have:
                hero.variant[sk] = rnd.choice(have)
        hero.recompute()
        page = rnd.choice((1, 1, 2, 3, BOSS_PAGE))
        w = World(hero, 3, page, seed=rnd.randrange(1 << 30), god=self.god, demo=True)
        w.toasts.clear()
        self._use(w, Bot(w, rnd, random_variants=True))
        self.demo_t = 0.0

    def start(self, new=False):
        if new or self.saved_hero is None:
            hero = Hero(cls=self.title_cls)
            ring, page = 3, 1
        else:
            hero = Hero(self.saved_hero.to_dict())
            ring = self.title_ring
            page = hero.page if ring == hero.ring else 1
        hero.ring = ring
        self.hero = hero
        self.pending = (hero, ring, page)
        self.mode = "loading"
        self.audio.song(None)

    def _build(self):
        hero, ring, page = self.pending
        self.pending = None
        hero.ring, hero.page = ring, page
        w = World(hero, ring, page, seed=self.rnd.randrange(1 << 30), god=self.god)
        self._use(w, Bot(w))
        if w.arena:
            w.toast("THE OOM KILLER'S LAIR", (255, 110, 90), 3.5, big=True)
        else:
            w.toast("%s %d/%d" % (AREA, page, PAGES), (150, 200, 255), 3.0, big=True)
        w.toast("RING %d: %s" % (ring, RING_NAMES[ring]), (140, 150, 180), 3.0)
        self.mode = "play"
        self.idle = 0.0
        self._music()
        self.save()

    def _music(self):
        w = self.world
        if self.mode == "title":
            self.audio.song("title")
        elif w.arena:
            self.audio.song("boss" if (w.boss and w.boss.state not in ("wait",) and not w.cleared) else None)
        else:
            self.audio.song("swap2" if w.page >= 3 else "swap")

    def _next_floor(self):
        w = self.world
        hero = w.hero
        if w.arena:
            ring, page = max(0, w.ring - 1), 1
        else:
            ring, page = w.ring, w.page + 1
        self.pending = (hero, ring, page)
        self.mode = "loading"
        self.audio.song(None)

    # ---------------------------------------------------------------- input
    def _act(self, inp):
        """The player's input as an action, or None if they aren't touching anything."""
        if inp is None:
            return None
        aim = None
        if inp.tx is not None:                      # PC mouse: at the pointer
            aim = screen_to_world(inp.tx - CAM_X, inp.ty - CAM_Y + 8)
        elif inp.aiming():
            aim = screen_to_world(inp.ax, inp.ay)
        held, hit = inp.held, inp.pressed
        touched = inp.any or bool(held) or abs(inp.mx) + abs(inp.my) > 0.2 or (aim is not None and not inp.mouse)
        if not touched:
            return None
        return {"move": screen_to_world(inp.mx, inp.my), "aim": aim,
                "fire": "fire" in held or (aim is not None and not inp.mouse),
                "nova": "nova" in held, "trace": "trace" in held, "blink": "blink" in hit, "super": "super" in hit,
                "potion": "potion" in hit, "act": "act" in hit}

    # ---------------------------------------------------------------- a tick
    def tick(self, inp, dt):
        self.t += dt
        self.audio.tick()
        m = self.mode
        if m == "title":
            self._title(inp, dt)
        elif m == "loading":
            if self.pending is not None and self.loading_shown:
                self._build()
        elif m == "play":
            self._play(inp, dt)
        elif m == "pause":
            self._pause(inp)
        elif m in ("gear", "skills"):
            self._inventory(inp)
        elif m == "dead":
            self._dead(inp, dt)
        w = self.world
        if w is not None:
            for name, vol, gap in w.sounds:
                self.audio.play(name, vol, gap)
            w.sounds.clear()
            self.led_events.extend(w.events)
            w.events.clear()

    def _title(self, inp, dt):
        w = self.world
        self.demo_t += dt
        self.audio.song("title")
        if w.hero.dead > 2.0:
            w.respawn()
        w.update(self.bot.act(dt), dt)
        if w.descend or self.demo_t > DEMO_TIME:
            self._demo()
            return
        if inp is None:
            return
        entries = self.title_entries()
        key = entries[min(self.title_cur, len(entries) - 1)][0]
        if self.confirm:
            if inp.hit("act"):
                self.confirm = None
                self.start(new=True)
                self.audio.play("select", gap=1)
            elif inp.hit("back"):
                self.confirm = None
                self.audio.play("menu", gap=1)
            return
        if inp.up:
            self.title_cur = (self.title_cur - 1) % len(entries)
            self.audio.play("menu", gap=1)
        elif inp.down:
            self.title_cur = (self.title_cur + 1) % len(entries)
            self.audio.play("menu", gap=1)
        elif (key == "cls" and inp.hit("act")) or (key != "ring" and (inp.left or inp.right)):
            k = CLASS_ORDER.index(self.title_cls) + (-1 if inp.left else 1)
            self.pick_class(CLASS_ORDER[k % len(CLASS_ORDER)])
            self.audio.play("menu", gap=1)
        elif key == "ring" and (inp.left or inp.right):
            lo = self.saved_hero.ring_unlocked
            self.title_ring = max(lo, min(3, self.title_ring + (1 if inp.left else -1)))
            self.audio.play("menu", gap=1)
        elif inp.hit("act") or inp.hit("start"):
            if key == "continue":
                self.start()
            elif key == "new":
                if self.saved_hero is not None:
                    self.confirm = "ERASE YOUR L%d %s?" % (self.saved_hero.level, INFO[self.title_cls]["name"])
                else:
                    self.start(new=True)
            elif key == "ring":
                self.start()
            elif key == "exit":
                self.exit_requested = True
            elif key.startswith("play:"):
                self.switch_requested = key[5:]
            self.audio.play("select", gap=1)
        elif inp.hit("back"):
            self.title_cur = len(entries) - 1

    def pick_class(self, cls):
        """The class row on the title screen: its saved hero (if any), and a demo of it behind the menu."""
        self.title_cls = cls
        h = self.saved_hero
        self.title_ring = h.ring if h else 3
        self._demo(cls)

    def title_entries(self):
        out = [("cls", "<  %s  >" % INFO[self.title_cls]["name"])]
        if self.saved_hero is not None:
            out.append(("continue", "CONTINUE"))
            if self.saved_hero.ring_unlocked < 3:
                out.append(("ring", "RING  < %d >  %s" % (self.title_ring, RING_NAMES[self.title_ring])))
        out.append(("new", "NEW " + INFO[self.title_cls]["name"]))
        for name in self.switch_to:
            out.append(("play:" + name, switch_label(name)))
        out.append(("exit", "QUIT" if self.platform == "pc" else "EXIT GAME"))
        return out

    def _play(self, inp, dt):
        w = self.world
        act = self._act(inp)
        if inp is not None and inp.hit("start"):
            self.mode, self.pause_cur = "pause", 0
            self.audio.play("menu", gap=1)
            return
        if inp is not None and inp.hit("select"):
            self._open("gear", "play")
            return
        if act is not None:
            self.idle = 0.0
        else:
            self.idle += dt
        if self.autoplay:
            act = self.bot.act(dt)
            if w.hero.dead > 2.0:
                w.respawn()
        elif act is None:
            act = {"move": (0.0, 0.0), "aim": None}
        boss_before = w.boss.state if w.boss else None
        w.update(act, dt)
        if w.boss and boss_before == "wait" and w.boss.state != "wait":
            self._music()
        if any(e[0] == "bosskill" for e in w.events):
            self.audio.jingle("clear")
        if any(e[0] in ("level", "bosskill") for e in w.events):
            self.save()
        if w.hero.dead > 1.5 and not self.autoplay:
            self.mode = "dead"
            self.audio.jingle("over")
        if w.descend:
            self._next_floor()
            return
        self.save_t -= dt
        if self.save_t <= 0:
            self.save()
        if self.idle > IDLE_TITLE and not self.autoplay:
            self.to_title()

    def to_title(self):
        self.save()
        self.mode = "title"
        self.title_cur = 0
        self._demo()

    def _dead(self, inp, dt):
        w = self.world
        w.update({"move": (0.0, 0.0), "aim": None}, dt)
        if inp is not None and (inp.hit("act") or inp.hit("start")):
            w.respawn()
            self.mode = "play"
            self._music()
            self.audio.play("select", gap=1)
        elif inp is None or not inp.any:
            self.idle += dt
            if self.idle > IDLE_TITLE:
                self.to_title()
        else:
            self.idle = 0.0

    def _pause(self, inp):
        if inp is None:
            return
        if inp.hit("start") or inp.hit("back"):
            self.mode = "play"
            self.audio.play("menu", gap=1)
            return
        if inp.up:
            self.pause_cur = (self.pause_cur - 1) % 4
            self.audio.play("menu", gap=1)
        elif inp.down:
            self.pause_cur = (self.pause_cur + 1) % 4
            self.audio.play("menu", gap=1)
        elif inp.hit("act"):
            self.audio.play("select", gap=1)
            if self.pause_cur == 0:
                self.mode = "play"
            elif self.pause_cur == 1:
                self._open("gear", "pause")
            elif self.pause_cur == 2:
                self._open("skills", "pause")
            else:
                self.to_title()

    def _open(self, tab, came_from):
        self.mode = tab
        self.menu_from = came_from
        self.audio.play("menu", gap=1)
        w = self.world
        w.hero.channel = False
        w.beams = []

    def _inventory(self, inp):
        if inp is None:
            return
        p = self.hero
        if inp.hit("back") or inp.hit("select") or inp.hit("start"):
            self.mode = self.menu_from
            self.audio.play("menu", gap=1)
            return
        if inp.hit("l1") or inp.hit("r1"):
            self.mode = "skills" if self.mode == "gear" else "gear"
            self.audio.play("menu", gap=1)
            return
        if self.mode == "skills":
            if inp.up or inp.down:
                self.sk_cur = (self.sk_cur + (1 if inp.down else -1)) % len(ORDER)
                self.audio.play("menu", gap=1)
            elif inp.left or inp.right or inp.hit("act"):
                sk = ORDER[self.sk_cur]
                have = p.variants(sk)
                if len(have) > 1:
                    k = have.index(p.variant[sk]) if p.variant[sk] in have else 0
                    k = (k + (-1 if inp.left else 1)) % len(have)
                    p.set_variant(sk, have[k])
                    self.audio.play("select", gap=1)
            return
        area, idx = self.inv_cur
        moved = True
        if area == "gear":
            if inp.left:
                idx = (idx - 1) % 6
            elif inp.right:
                idx = (idx + 1) % 6
            elif inp.down:
                area, idx = "bag", min(4, round(idx * 4 / 5))
            elif inp.up:
                area, idx = "bag", 15 + min(4, round(idx * 4 / 5))
            else:
                moved = False
        else:
            c, r = idx % 5, idx // 5
            if inp.left:
                c = (c - 1) % 5
            elif inp.right:
                c = (c + 1) % 5
            elif inp.down:
                if r == 3:
                    area, idx = "gear", min(5, round(c * 5 / 4))
                    c = None
                else:
                    r += 1
            elif inp.up:
                if r == 0:
                    area, idx = "gear", min(5, round(c * 5 / 4))
                    c = None
                else:
                    r -= 1
            else:
                moved = False
            if area == "bag" and c is not None:
                idx = r * 5 + c
        if moved:
            self.inv_cur = (area, idx)
            self.audio.play("menu", gap=1)
            return
        if area == "bag":
            it = p.bag[idx]
            if inp.hit("act") and it is not None:
                p.equip(idx)
                self.audio.play("pickup")
            elif inp.hit("potion") and it is not None:
                p.salvage(idx)
                self.audio.play("bytes")
            elif inp.hit("super"):
                n = 0
                for i, b in enumerate(p.bag):
                    if b is not None and b.rarity <= items.TUNED and p.score(b) <= 0.0:
                        p.salvage(i)
                        n += 1
                if n:
                    self.audio.play("bytes")
        elif inp.hit("act"):
            slot = items.SLOTS[idx]
            if p.gear[slot] is not None:
                i = p.free_slot()
                if i >= 0:
                    p.bag[i], p.gear[slot] = p.gear[slot], None
                    p.recompute()
                    p.hp = min(p.hp, p.life_max)
                    self.audio.play("pickup")

    # ---------------------------------------------------------------- drawing
    def red_edge(self, k):
        k = max(0, min(8, k))
        s = self._red.get(k)
        if s is None:
            import numpy as np
            ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
            e = np.clip(1.4 * np.maximum(np.abs(xs / W - 0.5) * 2, np.abs(ys / H - 0.5) * 2) - 0.55, 0, 1) ** 1.5
            a = np.zeros((W, H, 3), np.uint8)
            a[..., 0] = (e.T * 28 * k).clip(0, 255)
            s = pygame.surfarray.make_surface(a)
            self._red[k] = s
        return s

    def draw(self, dt):
        if self.mode == "loading":
            s = self.render.base if self.render else pygame.Surface((W, H))
            hero, ring, page = self.pending if self.pending else (None, 3, 1)
            ui.loading(s, "THE OOM KILLER'S LAIR" if page >= BOSS_PAGE else "%s %d/%d" % (AREA, page, PAGES),
                       "RING %d: %s" % (ring, RING_NAMES[ring]))
            self.loading_shown = True
            return s
        self.loading_shown = False
        r = self.render
        if self.frames % 10 == 0 and r.timing:
            self._stats_line()
        self.frames += 1
        moving = self.mode in ("play", "title", "dead")
        s = r.draw(dt if moving else 0.0)
        if self.mode == "title":
            ui.title(s, self)
        elif self.mode == "gear":
            ui.gear(s, self)
        elif self.mode == "skills":
            ui.skills(s, self)
        else:
            ui.hud(s, self)
            if self.mode == "pause":
                ui.pause(s, self)
            elif self.mode == "dead":
                ui.death(s, self)
        return s

    def _stats_line(self):
        tm, rt = self.world.timing, self.render.timing
        ms = lambda v: v * 1000
        upd = ms(sum(tm.values()))
        drw = ms(rt["draw"] + rt["light"] + rt["glow"])
        w = self.world
        self.stats_line = "%2.0fFPS UPD %.1f DRAW %.1f LIT %.1f E%d P%d" % (
            self.fps, upd, drw, ms(rt["light"]), w.horde.n, w.parts.n)

    def timing(self):
        out = dict(self.world.timing) if self.world else {}
        if self.render:
            out.update({k: v for k, v in self.render.timing.items() if k not in ("sprites", "onscreen")})
        return out

    def close(self):
        if self.mode not in ("title",):
            self.save()
        self.audio.close()

