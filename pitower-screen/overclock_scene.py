"""OVERCLOCK as a screen.py scene: the game on the PiTower's front screen, its effects on the case LEDs.

Needs pygame on the Pi (python3-pygame, which Pi OS ships) and a USB or Bluetooth gamepad.
High scores and settings are kept in /var/lib/pitower-screen/overclock.json. EXIT GAME on the
title menu goes back to the scene that was showing before (screen.py sets `previous`), and the
title menu's LAUNCHER line opens the case launcher (launcher_scene.py), to pick another game or scene.
Without the launcher, the menu offers the other OVERCLOCK games instead (overclock3d_scene.py, THIRD
DIMENSION, cacheprizes_scene.py, CACHE PRIZES, rootaccess_scene.py, ROOT ACCESS, defragged_scene.py,
DEFRAGGED, and frontsidebust_scene.py, FRONT SIDE BUST).

Sound: the case has no speaker, so the game plays through the desktop's sound server (PipeWire),
i.e. whatever speaker the Pi is using, Bluetooth included. Without a desktop session it's silent.
After IDLE_QUIET seconds of nobody touching the pad on the title screen or demo it goes quiet, and
any button brings the sound back. screen.py calls close() when another scene takes over.
"""
import importlib
import importlib.util
import logging
import os
import threading
import time

import numpy as np

from common import LED_COUNT, rgb_to_565

STATE_DIR = os.path.dirname(os.environ.get("SCREEN_STYLE_FILE", "/var/lib/pitower-screen/style"))
LAST_GAME = os.path.join(STATE_DIR, "last-game")    # which game Start on a pad launches
STEP = 1.0 / 60
IDLE_QUIET = 90
GAMES = ("overclock", "overclock3d", "cacheprizes", "rootaccess", "defragged", "frontsidebust")
log = logging.getLogger("pitower-screen")


def _sound_server():
    """The desktop's PulseAudio-compatible socket (PipeWire), run by the user who owns the state
    folder (pi). None if that user's desktop isn't running."""
    try:
        uid = os.stat(STATE_DIR).st_uid
    except OSError:
        return None
    path = "/run/user/%d/pulse/native" % uid
    return "unix:" + path if uid and os.path.exists(path) else None


def menu_switches(name):
    """What a game's title menu can hand over to: the launcher, or failing that the other games."""
    if importlib.util.find_spec("launcher_scene") is not None:
        return ["launcher"]
    return [g for g in GAMES if g != name and importlib.util.find_spec(g) is not None]


def last_game():
    try:
        with open(LAST_GAME) as f:
            name = f.read().strip()
        return name if name in GAMES else GAMES[0]
    except OSError:
        return GAMES[0]


class Overclock:
    period = 1.0 / 30          # the SPI link to the screen manages about 30 full frames a second
    is_game = True
    NAME = "overclock"         # scene name, and the package the game lives in
    SONGS = ["title", "stage0", "boss", "stage1", "stage2", "stage3", "stage4", "final"]

    def __init__(self, previous="info"):
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        server = _sound_server()               # looked up each time: the desktop may have come or gone
        os.environ["SDL_AUDIODRIVER"] = "pulseaudio" if server else "dummy"
        if server:
            os.environ["PULSE_SERVER"] = server
        # SDL drops gamepad presses while its window lacks focus, and the dummy window never has it.
        os.environ.setdefault("SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", "1")
        os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
        import pygame
        pygame.display.init()
        pygame.joystick.init()
        pygame.display.set_mode((1, 1))
        Controls = importlib.import_module(self.NAME + ".controls").Controls
        GameLeds = importlib.import_module(self.NAME + ".leds").GameLeds
        self.pg = pygame
        self.previous = previous
        self.save_path = os.path.join(STATE_DIR, self.NAME + ".json")
        self.snap = os.path.join(STATE_DIR, self.NAME + "-snap")   # touch it: the next frame is saved as -snap.png
        self.game = self.make_game(bool(server))
        self.game.switch_to = menu_switches(self.NAME)          # LAUNCHER on the title menu
        audio = self.game.audio
        log.info("%s: sound %s", self.NAME, "through " + server if audio.enabled else "off")
        if audio.enabled:
            threading.Thread(target=audio.prerender, daemon=True, name=self.NAME + "-music",
                             args=(self.SONGS,)).start()
        self.last_input = None
        self.ctl = Controls(self.game.save.data.get("pad"), keyboard=False)
        self.game.controls = self.ctl
        self.lights = GameLeds(LED_COUNT)
        self.clock = None
        self.left = False
        self.stats_from, self.frames, self.busy = time.monotonic(), 0, 0.0
        self.logged_presses = 0
        try:
            with open(LAST_GAME, "w") as f:
                f.write(self.NAME + "\n")
        except OSError:
            pass

    def make_game(self, audio):
        from overclock.game import Game
        return Game("pi", audio=audio, save_path=self.save_path, max_sparks=160)

    def _advance(self, t):
        for ev in self.pg.event.get():
            self.ctl.handle(ev)
            if ev.type in (self.pg.JOYBUTTONDOWN, self.pg.JOYHATMOTION) and self.logged_presses < 40:
                self.logged_presses += 1            # the first few presses, to diagnose pads
                log.info("%s: pad %s %s (mode %s)", self.NAME, "button" if ev.type == self.pg.JOYBUTTONDOWN else "hat",
                         getattr(ev, "button", getattr(ev, "value", "?")), self.game.mode)
            elif ev.type in (self.pg.JOYDEVICEADDED, self.pg.JOYDEVICEREMOVED):
                log.info("%s: pad %s: %s", self.NAME, "added" if ev.type == self.pg.JOYDEVICEADDED else "removed",
                         self.ctl.pad_name)
        if self.clock is None:
            self.clock = self.last_input = t
        g = self.game
        n = 0
        while self.clock <= t and n < 4:
            inp = self.ctl.poll()
            if inp.held or abs(inp.mx) + abs(inp.my) > 0.3:
                self.last_input = t
            g.tick(inp)
            self.clock += STEP
            n += 1
        if n == 4:                 # fell behind: don't try to catch up in a burst
            self.clock = t
        g.audio.set_quiet(t - self.last_input > IDLE_QUIET and (g.mode != "play" or g.demo))
        if not self.left:
            if getattr(g, "switch_requested", None):
                self.left = True
                self._switch(g.switch_requested)
            elif g.exit_requested:
                self.left = True
                self._switch(self.previous or "info")

    @staticmethod
    def _switch(name):
        from common import write_style
        try:
            write_style(name)
        except OSError:
            pass

    def frame(self, t):
        t0 = time.monotonic()
        self._advance(t)
        surf = self.game.draw()
        rgb = self.pg.surfarray.pixels3d(surf)
        out = rgb_to_565(np.ascontiguousarray(rgb.transpose(1, 0, 2)))
        del rgb
        now = time.monotonic()
        self.frames, self.busy = self.frames + 1, self.busy + now - t0
        if self.frames % 15 == 0 and os.path.exists(self.snap):
            try:
                os.remove(self.snap)
                self.pg.image.save(self.pg.transform.scale(surf, (480, 640)), self.snap + ".png")
            except Exception:
                log.exception("%s: snapshot failed", self.NAME)
        if now - self.stats_from >= 60:
            log.info("%s: %.1f fps, %.1f ms of game work per frame, mode %s%s, pad %s", self.NAME,
                     self.frames / (now - self.stats_from), 1000 * self.busy / self.frames, self.game.mode,
                     " (demo)" if self.game.demo else "", self.ctl.pad_name)
            self.stats_from, self.frames, self.busy = now, 0, 0.0
        return out

    def leds(self, t):
        return self.lights.frame(self.game, t)

    def close(self):
        """Another scene is taking over: stop the sound so it doesn't play on underneath."""
        self.game.audio.close()
