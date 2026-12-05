"""OVERCLOCK: ROOT ACCESS as a screen.py scene: `screen-style rootaccess`, or PLAY ROOT ACCESS on any
other OVERCLOCK game's title menu, or Start on a pad once it was the last game played.

The title screen plays a demo until a pad is touched. Sound goes through the desktop's sound server
like the other OVERCLOCK games (overclock_scene.py). The hero is saved in
/var/lib/pitower-screen/rootaccess.json. EXIT GAME on the title menu (or SAVE AND QUIT, then EXIT GAME)
goes back to the scene that was showing before; PLAY <game> swaps to another OVERCLOCK game. Every 30 s
it logs how long each part of a frame took (journalctl -u lcd_script), with the screen link's own timing.
"""
import importlib.util
import logging
import os
import threading
import time

import numpy as np

from common import LED_COUNT, rgb_to_565

STATE_DIR = os.path.dirname(os.environ.get("SCREEN_STYLE_FILE", "/var/lib/pitower-screen/style"))
LOG_EVERY = 30
IDLE_QUIET = 90
log = logging.getLogger("pitower-screen")


class RootAccess:
    period = 1.0 / 30
    is_game = True
    screen = None                # screen.py hands over the screen link, for its timing

    def __init__(self, previous="info"):
        from overclock_scene import GAMES, LAST_GAME, _sound_server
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
        from rootaccess.audio import ALL_SONGS
        from rootaccess.controls import Controls
        from rootaccess.game import Game
        from rootaccess.leds import GameLeds
        self.pg = pygame
        self.previous = previous
        self.game = Game("pi", audio=bool(server), save_path=os.path.join(STATE_DIR, "rootaccess.json"))
        self.game.switch_to = [g for g in GAMES if g != "rootaccess" and importlib.util.find_spec(g) is not None]
        try:                                     # Start on a pad brings this game back next time
            with open(LAST_GAME, "w") as f:
                f.write("rootaccess\n")
        except OSError:
            pass
        audio = self.game.audio
        log.info("rootaccess: sound %s", "through " + server if audio.enabled else "off")
        if audio.enabled:
            threading.Thread(target=audio.prerender, daemon=True, name="rootaccess-music", args=(ALL_SONGS,)).start()
        self.ctl = Controls(keyboard=False)
        self.lights = GameLeds(LED_COUNT)
        self.snap = os.path.join(STATE_DIR, "rootaccess-snap")
        self.left = False
        self.last_t = None
        self.last_input = time.monotonic()
        self._reset_stats(time.monotonic())

    def _reset_stats(self, now):
        self.stats_from = now
        self.frames = 0
        self.acc = {}
        self.worst = 0.0
        self.send0 = (self.screen.send_s, self.screen.wait_s, self.screen.sends) if self.screen else None

    def frame(self, t):
        pg = self.pg
        t0 = time.monotonic()
        for ev in pg.event.get():
            self.ctl.handle(ev)
            if ev.type in (pg.JOYDEVICEADDED, pg.JOYDEVICEREMOVED):
                log.info("rootaccess: pad %s: %s", "added" if ev.type == pg.JOYDEVICEADDED else "removed",
                         self.ctl.pad_name)
        inp = self.ctl.poll()
        if inp.any or inp.held:
            self.last_input = t0
        g = self.game
        g.tick(inp, self.period)
        g.audio.set_quiet(t0 - self.last_input > IDLE_QUIET and g.mode == "title")
        if (g.exit_requested or g.switch_requested) and not self.left:
            self.left = True
            from common import write_style
            try:
                write_style(g.switch_requested or self.previous or "info")
            except OSError:
                pass
        surf = g.draw(self.period)
        t1 = time.monotonic()
        rgb = pg.surfarray.pixels3d(surf)
        out = rgb_to_565(np.ascontiguousarray(rgb.transpose(1, 0, 2)))
        del rgb
        now = time.monotonic()
        if self.send0 is None and self.screen:          # screen.py sets .screen after __init__
            self.send0 = (self.screen.send_s, self.screen.wait_s, self.screen.sends)
        if self.last_t is not None:
            g.fps = 0.9 * g.fps + 0.1 / max(1e-3, t - self.last_t)
        self.last_t = t
        self.frames += 1
        self.worst = max(self.worst, now - t0)
        for k, v in g.timing().items():
            self.acc[k] = self.acc.get(k, 0.0) + v
        self.acc["565"] = self.acc.get("565", 0.0) + now - t1
        self.acc["total"] = self.acc.get("total", 0.0) + now - t0
        if self.frames % 15 == 0 and os.path.exists(self.snap):
            try:
                os.remove(self.snap)
                pg.image.save(pg.transform.scale(surf, (480, 640)), self.snap + ".png")
            except Exception:
                log.exception("rootaccess: snapshot failed")
        if now - self.stats_from >= LOG_EVERY:
            f = self.frames
            parts = " ".join("%s %.1f" % (k, 1000 * v / f) for k, v in self.acc.items() if k != "total")
            w = g.world
            line = "rootaccess: %.1f fps, %.1f ms of work per frame (worst %.1f): %s; mode %s, %d enemies, " \
                   "%d particles" % (f / (now - self.stats_from), 1000 * self.acc["total"] / f, 1000 * self.worst,
                                     parts, g.mode, w.horde.n if w else 0, w.parts.n if w else 0)
            if self.screen and self.send0:
                s0, w0, n0 = self.send0
                sends = max(1, self.screen.sends - n0)
                line += "; screen send %.1f ms, show() waited %.1f ms per frame" % (
                    1000 * (self.screen.send_s - s0) / sends, 1000 * (self.screen.wait_s - w0) / f)
            log.info(line)
            self._reset_stats(now)
        return out

    def leds(self, t):
        return self.lights.frame(self.game, t)

    def close(self):
        """Another scene is taking over: save, and stop the sound so it doesn't play on underneath."""
        self.game.close()
