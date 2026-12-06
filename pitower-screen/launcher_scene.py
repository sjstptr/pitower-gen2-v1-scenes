"""The case launcher: every game and scene as a card on the front screen, picked with a gamepad.

Select on a pad opens it from any scene (screen.py watches for it), and each OVERCLOCK game's title menu
has a LAUNCHER line; `screen-style launcher` opens it too. Left and right go through the cards, up and
down jump between the games and the scenes, Cross or Start shows the one picked, and Circle or Select
goes back to whatever was showing. A scene's card comes alive after a moment (the launcher runs the scene
itself, small, and lends it the case LEDs). Left alone for a minute, it goes back on its own.

What's on offer comes from the list screen.py publishes for screen-style; the names, blurbs and colours
from catalog.py, and the pictures from thumbs/.
"""
import json
import logging
import math
import os
import threading

import numpy as np

import catalog
from common import LED_COUNT, rgb_to_565

STATE_DIR = os.path.dirname(os.environ.get("SCREEN_STYLE_FILE", "/var/lib/pitower-screen/style"))
BACK_FILE = os.path.join(STATE_DIR, "launcher-back")    # where Back goes, should the Pi restart meanwhile
SNAP = os.path.join(STATE_DIR, "launcher-snap")
W, H = 240, 320
CW, CH = 120, 160          # the middle card: a picture at half the screen's size
STEP_X = 98                # card spacing
IDLE_BACK = 60             # seconds without a press before it goes back by itself
LIVE_AFTER = 0.6           # seconds on a scene's card before it comes alive
GRACE = 0.3                # presses this soon after opening are the ones that opened it
# Scenes the launcher can run in a card, and where they live. (info is screen.py's own and refreshes
# every 2 s; its picture does.)
LIVE = {"christmas": ("christmas", "Christmas"), "matrix": ("matrix", "Matrix"), "aurora": ("aurora", "Aurora"),
        "swirl": ("swirl", "Swirl")}
TEXT, DIM, FAINT = (232, 236, 246), (128, 136, 160), (60, 66, 86)
log = logging.getLogger("pitower-screen")


def installed():
    """The scenes screen.py offers (it writes them for screen-style), in the launcher's order."""
    try:
        with open(os.path.join(STATE_DIR, "styles")) as f:
            names = [s.strip() for s in f if s.strip()]
    except OSError:
        names = catalog.GAMES + catalog.SCENES
    return catalog.ordered(names)


def saved_pad_map():
    """A pad set up in OVERCLOCK's OPTIONS > CONTROLLER works here too."""
    try:
        with open(os.path.join(STATE_DIR, "overclock.json")) as f:
            return json.load(f).get("pad") or None
    except (OSError, ValueError, AttributeError):
        return None


def wrap(text, width):
    lines, line = [], ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > width:
            lines.append(line)
            line = word
        else:
            line = word if not line else line + " " + word
    return lines + [line] if line else lines


class Blips:
    """Three little menu sounds, through the desktop's sound server when there is one."""

    def __init__(self, pg, enabled):
        self.sounds = {}
        if not enabled:
            return
        try:
            from overclock.audio import SR, expdecay, osc, sweep
            pg.mixer.quit()
            pg.mixer.init(SR, -16, 2, 512)
            n = lambda d: int(SR * d)                                         # noqa: E731
            waves = {
                "move": osc(1500, 0.03, "square", 0.25) * expdecay(n(0.03), 0.008) * 0.10,
                "jump": osc(sweep(700, 1100, 0.06), 0.06, "square", 0.25) * expdecay(n(0.06), 0.02) * 0.10,
                "go": osc(sweep(420, 1700, 0.22, 0.6), 0.22, "square", 0.3) * expdecay(n(0.22), 0.09) * 0.14,
                "back": osc(sweep(900, 300, 0.12), 0.12, "square", 0.3) * expdecay(n(0.12), 0.05) * 0.12,
            }
            for k, x in waves.items():
                a = (np.clip(x, -1, 1) * 32000).astype(np.int16)
                self.sounds[k] = pg.sndarray.make_sound(np.ascontiguousarray(np.column_stack([a, a])))
        except Exception:
            log.exception("launcher: no sound")
            self.sounds = {}

    def play(self, name):
        s = self.sounds.get(name)
        if s:
            s.play()


class Live:
    """A scene running small inside its card. It's built on a thread of its own, so the carousel
    doesn't stall while it starts up."""

    def __init__(self, name):
        self.name, self.view, self.failed = name, None, False
        self.next, self.shown, self.since = 0.0, False, None
        threading.Thread(target=self._build, daemon=True, name="launcher-live").start()

    def _build(self):
        try:
            module, cls = LIVE[self.name]
            self.view = getattr(__import__(module), cls)()
        except Exception:
            log.exception("launcher: %s won't run in its card", self.name)
            self.failed = True

    def close(self):
        view, self.view = self.view, None
        close = getattr(view, "close", None)
        if close:
            try:
                close()
            except Exception:
                pass


class Launcher:
    period = 1.0 / 30
    is_game = True             # it has the pad, like a game: Start and Select are its own while it's up
    KEYBOARD = False           # the PC preview turns the keyboard on

    def __init__(self, previous=None):
        from overclock_scene import _sound_server
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        server = _sound_server()
        os.environ["SDL_AUDIODRIVER"] = "pulseaudio" if server else "dummy"
        if server:
            os.environ["PULSE_SERVER"] = server
        os.environ.setdefault("SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", "1")
        os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
        import pygame
        pygame.display.init()
        pygame.joystick.init()
        pygame.display.set_mode((1, 1))
        from overclock import font
        from overclock.controls import Controls
        self.pg, self.font = pygame, font
        self.previous = previous            # the last plain scene (screen.py sets it): where games go back to
        self.opened_from = None             # the scene it was opened over (screen.py sets it): where Back goes
        self.names = installed() or ["info"]
        self.entries = [catalog.entry(n) for n in self.names]
        self.ctl = Controls(saved_pad_map(), keyboard=self.KEYBOARD)
        self.blips = Blips(pygame, bool(server))
        self.surf = pygame.Surface((W, H))
        self._make_art()
        self.t0 = None
        self.cur = 0               # unbounded: the card is cur % n, so the carousel goes round
        self.pos = 0.0             # where the carousel is, easing towards cur
        self.settled_at = 0.0
        self.last_input = 0.0
        self.live = None
        self.live_surf = pygame.Surface((CW, CH))
        self.leaving = None        # (scene, when) once a card is picked or Back pressed
        self.colour = np.array(self.entries[0][3], np.float32)
        self.flash = 0.0
        self.last_t = None
        self.frames = 0

    # ------------------------------------------------------------ art
    def _make_art(self):
        pg = self.pg
        y = np.linspace(0, 1, H)[None, :, None]
        top, bottom = np.array([8, 10, 22]), np.array([2, 3, 8])
        bg = (top * (1 - y) + bottom * y) * np.ones((W, 1, 1))
        self.bg = pg.surfarray.make_surface(bg.astype(np.uint8))
        self.dots = pg.Surface((W, H + 16))
        self.dots.set_colorkey((0, 0, 0))
        for yy in range(0, H + 16, 16):
            for xx in range(8, W, 16):
                self.dots.set_at((xx, yy), (26, 30, 48))
        gx, gy = np.meshgrid(np.linspace(-1, 1, 260), np.linspace(-1, 1, 300), indexing="ij")
        fall = np.clip(1 - np.sqrt(gx * gx + gy * gy), 0, 1) ** 2.2
        self.glows, self.thumbs, self.smalls = [], [], []
        for name, (title, kind, _, col, _) in zip(self.names, self.entries):
            self.glows.append(pg.surfarray.make_surface((fall[..., None] * np.array(col) * 0.30).astype(np.uint8)))
            pic = None
            path = catalog.thumb_path(name)
            if path:
                try:
                    pic = pg.image.load(path).convert()
                    if pic.get_size() != (CW, CH):
                        pic = pg.transform.smoothscale(pic, (CW, CH))
                except Exception:
                    log.exception("launcher: can't load %s", path)
                    pic = None
            if pic is None:                                   # a plain card with the name on it
                pic = pg.Surface((CW, CH))
                pic.fill(tuple(c // 5 for c in col))
                self.font.draw(pic, title[:18], CW // 2, CH // 2 - 4, col, align="center")
            self.thumbs.append(pic)
            self.smalls.append(pg.transform.smoothscale(pic, (CW * 11 // 20, CH * 11 // 20)))

    # ------------------------------------------------------------ input
    def _index(self, k=None):
        return (self.cur if k is None else k) % len(self.names)

    def _start(self, t):
        self.t0 = self.last_input = self.settled_at = t
        back = self.opened_from or self.previous
        if back:
            try:
                with open(BACK_FILE, "w") as f:
                    f.write(back + "\n")
            except OSError:
                pass
        else:
            try:
                with open(BACK_FILE) as f:
                    back = f.read().strip()
            except OSError:
                back = None
            self.opened_from = back if back in self.names else None
        here = self.opened_from or self.previous
        if here in self.names:
            self.cur = self.names.index(here)
        self.pos = float(self.cur)
        self.colour = np.array(self.entries[self._index()][3], np.float32)
        self.ctl.poll()                     # whatever's held now (the Select that opened it) isn't a press

    def _move(self, step, sound="move"):
        self.cur += step
        self.settled_at = self.t
        self.blips.play(sound)
        self.flash = 0.6
        self._drop_live()

    def _jump(self):
        """Up or down: the first card of the other group (games, scenes)."""
        n = len(self.names)
        kind = self.entries[self._index()][1]
        target = next((i for i, e in enumerate(self.entries) if e[1] != kind), None)
        if target is None:
            return
        delta = (target - self._index()) % n
        if delta > n // 2:
            delta -= n
        self._move(delta, "jump")

    def _input(self, t):
        pg = self.pg
        for ev in pg.event.get():
            self.ctl.handle(ev)
        inp = self.ctl.poll()
        if t - self.t0 < GRACE or self.leaving:
            return
        if inp.any or inp.left or inp.right or inp.up or inp.down:
            self.last_input = t
        if inp.left:
            self._move(-1)
        elif inp.right:
            self._move(1)
        elif inp.up or inp.down:
            self._jump()
        elif inp.confirm:
            self._leave(self.names[self._index()], "go")
        elif inp.back or inp.bomb:
            self._leave(self.opened_from or self.previous or "info", "back")
        elif t - self.last_input > IDLE_BACK:
            self._leave(self.opened_from or self.previous or "info", None)

    def _leave(self, name, sound):
        from common import write_style
        try:
            write_style(name)
        except OSError as e:
            log.warning("launcher: couldn't switch to %s: %s", name, e)
            return
        if sound:
            self.blips.play(sound)
        self.leaving = (name, self.t, sound == "go")
        log.info("launcher: %s", name)

    # ------------------------------------------------------------ live cards
    def _drop_live(self):
        if self.live:
            self.live.close()
            self.live = None

    def _update_live(self, t):
        name = self.names[self._index()]
        if self.live is None:
            if name in LIVE and t - self.settled_at >= LIVE_AFTER and abs(self.pos - self.cur) < 0.02:
                self.live = Live(name)
            return
        lv = self.live
        if lv.failed or lv.view is None or t < lv.next:
            return
        try:
            f = lv.view.frame(t)
        except Exception:
            log.exception("launcher: %s failed in its card", name)
            lv.failed = True
            return
        lv.next = max(lv.next + lv.view.period, t)
        v = np.asarray(f, np.uint16).T                               # x first, for surfarray
        rgb = np.empty((CW, CH, 3), np.uint16)
        for c, (shift, mask) in enumerate(((8, 0xF8), (3, 0xFC), (-3, 0xF8))):
            ch = ((v >> shift) if shift > 0 else (v << -shift)) & mask
            rgb[..., c] = (ch[0::2, 0::2] + ch[1::2, 0::2] + ch[0::2, 1::2] + ch[1::2, 1::2]) >> 2   # 2x2 average
        self.pg.surfarray.blit_array(self.live_surf, rgb.astype(np.uint8))
        if not lv.shown:
            lv.shown, lv.since = True, t

    # ------------------------------------------------------------ drawing
    def _text(self, s, x, y, col=TEXT, scale=1, align="center", tiny=False):
        return self.font.draw(self.surf, s, x, y, col, scale=scale, align=align, font="tiny" if tiny else "big")

    def _button(self, x, y, name):
        """A pad glyph centred on x, y; returns its width."""
        pg, s = self.pg, self.surf
        if name in ("act", "back"):
            pg.draw.circle(s, (24, 26, 36), (x, y), 5)
            pg.draw.circle(s, (80, 86, 110), (x, y), 5, 1)
            if name == "act":
                pg.draw.line(s, (130, 170, 255), (x - 2, y - 2), (x + 2, y + 2))
                pg.draw.line(s, (130, 170, 255), (x - 2, y + 2), (x + 2, y - 2))
            else:
                pg.draw.circle(s, (255, 110, 110), (x, y), 2, 1)
            return 11
        pg.draw.rect(s, (24, 26, 36), (x - 7, y - 4, 15, 9))
        pg.draw.rect(s, (80, 86, 110), (x - 7, y - 4, 15, 9), 1)
        c = (210, 220, 240)
        if name == "lr":
            pg.draw.polygon(s, c, [(x - 5, y), (x - 2, y - 2), (x - 2, y + 2)])
            pg.draw.polygon(s, c, [(x + 5, y), (x + 2, y - 2), (x + 2, y + 2)])
        else:
            pg.draw.polygon(s, c, [(x, y - 3), (x - 2, y - 1), (x + 2, y - 1)])
            pg.draw.polygon(s, c, [(x, y + 3), (x - 2, y + 1), (x + 2, y + 1)])
        return 15

    def _hints(self, y, pairs):
        widths = [(11 if b in ("act", "back") else 15) + 3 + len(label) * 4 + 8 for b, label in pairs]
        x = (W - sum(widths) + 8) // 2
        for (b, label), wd in zip(pairs, widths):
            bw = 11 if b in ("act", "back") else 15
            self._button(x + bw // 2, y + 2, b)
            self._text(label, x + bw + 3, y, DIM, align="left", tiny=True)
            x += wd

    def _card(self, i, d, t):
        """Card i, d cards from the middle (fractional while the carousel moves)."""
        pg, s = self.pg, self.surf
        a = min(1.0, abs(d))
        k = 1 - 0.45 * a
        w, h = int(CW * k), int(CH * k)
        cx = int(W / 2 + d * STEP_X)
        cy = 112
        rect = pg.Rect(cx - w // 2, cy - h // 2, w, h)
        if rect.right < 0 or rect.left > W:
            return
        middle = a < 0.5
        live = self.live if middle and self.live and self.live.shown and i == self._index() else None
        if a < 0.01:
            pic = self.thumbs[i]
            if live:
                mix = min(1.0, (t - live.since) / 0.35)
                if mix < 1:
                    pic = pic.copy()
                    self.live_surf.set_alpha(int(255 * mix))
                    pic.blit(self.live_surf, (0, 0))
                    self.live_surf.set_alpha(None)
                else:
                    pic = self.live_surf
        elif (w, h) == self.smalls[i].get_size():
            pic = self.smalls[i]
        else:
            pic = pg.transform.smoothscale(self.thumbs[i], (w, h))
        col = self.entries[i][3]
        if middle:
            s.blit(self.glows[i], (cx - 130, cy - 150), special_flags=pg.BLEND_ADD)
        s.blit(pic, rect)
        if a > 0.02:                     # the cards either side are dimmed
            shade = pg.Surface((w, h))
            g = int(255 - 150 * a)
            shade.fill((g, g, g))
            s.blit(shade, rect, special_flags=pg.BLEND_MULT)
        if middle:
            pulse = 0.75 + 0.25 * math.sin(t * 3.2)
            edge = tuple(int(c * pulse) for c in col)
            pg.draw.rect(s, edge, rect.inflate(6, 6), 2, border_radius=4)
            pg.draw.rect(s, (0, 0, 0), rect.inflate(2, 2), 1)
        else:
            pg.draw.rect(s, tuple(c // 3 for c in col), rect.inflate(4, 4), 1, border_radius=3)

    def _draw(self, t):
        pg, s = self.pg, self.surf
        s.blit(self.bg, (0, 0))
        s.blit(self.dots, (0, -int(t * 6) % 16))
        n = len(self.names)
        i = self._index()
        title, kind, blurb, col, _ = self.entries[i]
        # header: PITOWER, and the two groups with the current one lit
        self._text("PITOWER", W // 2, 5, (150, 160, 190), align="center")
        gx = W // 2
        for label, k, x in (("GAMES", "game", gx - 34), ("SCENES", "scene", gx + 34)):
            on = kind == k
            self._text(label, x, 19, col if on else FAINT, align="center", tiny=True)
            if on:
                ww = len(label) * 4
                pg.draw.line(s, col, (x - ww // 2, 26), (x + ww // 2 - 2, 26))
        # the carousel: neighbours first, the middle card on top
        base = int(math.floor(self.pos + 0.5))
        for k in sorted(range(-2, 3), key=lambda k: -abs(base + k - self.pos)):
            self._card((base + k) % n, base + k - self.pos, t)
        # what it is
        self._text(title, W // 2, 202, TEXT, scale=2, align="center")
        tags = ["GAME" if kind == "game" else "SCENE"]
        here = self.opened_from or self.previous
        if self.names[i] == here:
            tags.append("NOW PLAYING" if kind == "game" else "ON SCREEN")
        widths = [len(x) * 4 + 7 for x in tags]
        x = (W - sum(widths) - 6 * (len(tags) - 1)) // 2
        for tag, wd in zip(tags, widths):
            c = col if tag in ("GAME", "SCENE") else (255, 220, 120)
            pg.draw.rect(s, tuple(v // 6 for v in c), (x, 222, wd, 11), border_radius=3)
            pg.draw.rect(s, c, (x, 222, wd, 11), 1, border_radius=3)
            self._text(tag, x + wd // 2 + 1, 225, c, align="center", tiny=True)
            x += wd + 6
        for k, line in enumerate(wrap(blurb, 54)[:3]):
            self._text(line, W // 2, 242 + k * 9, DIM, align="center", tiny=True)
        # where you are among them
        gap = 8
        games = sum(1 for e in self.entries if e[1] == "game")
        total = n * 8 + (gap if 0 < games < n else 0)
        x = (W - total) // 2 + 4
        for k in range(n):
            if k == games and 0 < games < n:
                x += gap
            on = k == i
            c = self.entries[k][3] if on else FAINT
            pg.draw.circle(s, c, (x, 282), 3 if on else 2)
            x += 8
        self._hints(302, (("act", "PLAY" if kind == "game" else "SHOW"), ("back", "BACK"), ("lr", "CHOOSE"),
                          ("ud", "GAMES/SCENES")))
        if self.leaving and self.leaving[2]:
            self._zoom(t)

    def _zoom(self, t):
        """The picked card grows to fill the screen while the scene starts up."""
        pg, s = self.pg, self.surf
        i = self._index()
        k = min(1.0, (t - self.leaving[1]) / 0.25)
        k = k * k * (3 - 2 * k)
        w, h = int(CW + (W - CW) * k), int(CH + (H - CH) * k)
        cy = int(112 + (H / 2 - 112) * k)
        pic = self.live_surf if self.live and self.live.shown else self.thumbs[i]
        s.blit(pg.transform.smoothscale(pic, (w, h)), (W // 2 - w // 2, cy - h // 2))
        if k >= 1:
            dots = "." * (1 + int(t * 3) % 3)
            self.font.draw(s, "STARTING" + dots, W // 2 - 26, H - 14, TEXT, align="left", font="tiny")

    # ------------------------------------------------------------ scene interface
    def frame(self, t):
        if self.t0 is None:
            self._start(t)
        dt = 0.0 if self.last_t is None else min(0.1, t - self.last_t)
        self.last_t = self.t = t
        self._input(t)
        self.pos += (self.cur - self.pos) * min(1.0, dt * 14)
        if abs(self.cur - self.pos) < 0.003:
            self.pos = float(self.cur)
        target = np.array(self.entries[self._index()][3], np.float32)
        self.colour += (target - self.colour) * min(1.0, dt * 8)
        self.flash = max(0.0, self.flash - dt * 3)
        if not self.leaving:
            self._update_live(t)
        self._draw(t)
        self.frames += 1
        if self.frames % 15 == 0 and os.path.exists(SNAP):        # touch it: the next frame is saved as -snap.png
            try:
                os.remove(SNAP)
                self.pg.image.save(self.pg.transform.scale(self.surf, (W * 2, H * 2)), SNAP + ".png")
            except Exception:
                log.exception("launcher: snapshot failed")
        rgb = self.pg.surfarray.pixels3d(self.surf)
        out = rgb_to_565(np.ascontiguousarray(rgb.transpose(1, 0, 2)))
        del rgb
        return out

    def leds(self, t):
        lv = self.live
        if lv and lv.shown and lv.view is not None and hasattr(lv.view, "leds") and not self.leaving:
            try:
                return lv.view.leds(t)
            except Exception:
                pass
        i = np.arange(LED_COUNT, dtype=np.float32)
        wave = (0.5 + 0.5 * np.cos(i / LED_COUNT * 4 * math.pi - t * 2.5)) ** 3
        level = 0.18 + 0.55 * wave + self.flash * 0.4
        if self.leaving and self.leaving[2]:
            level = np.full_like(level, 0.9)
        return np.clip(self.colour[None, :] / 255 * level[:, None], 0, 1)

    def close(self):
        self._drop_live()
        try:
            self.pg.mixer.quit()
        except Exception:
            pass
