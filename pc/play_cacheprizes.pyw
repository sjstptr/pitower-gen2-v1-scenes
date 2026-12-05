#!/usr/bin/env python3
"""OVERCLOCK: CACHE PRIZES on a PC: the PiTower screen in a window, for one or two players.

Twin-stick pads work best (left stick moves, right stick aims and fires). On the keyboard: WASD moves,
the arrow keys aim and fire, or hold the left mouse button to fire at the pointer (right button dashes,
the wheel changes weapon). A second pad, or the keyboard, presses Start during a game to join as 2P.

The strip on the right previews what the case's 35 LEDs would do (OPTIONS > LED PREVIEW).
F11 fullscreen, F12 screenshot (saved in screenshots/ next to this file), M mutes the music.
High scores and settings are kept in save/ next to this file.

Needs Python 3 with pygame and numpy:  pip install -r requirements.txt
"""
import os
import sys
import threading
import time

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
HERE = os.path.dirname(os.path.abspath(__file__))
# The game lives with the PiTower scenes in ../pitower-screen/cacheprizes; a copy next to this file works too.
GAME_DIR = os.path.join(os.path.dirname(HERE), "pitower-screen")
sys.path.insert(0, GAME_DIR if os.path.isdir(os.path.join(GAME_DIR, "cacheprizes")) else HERE)

import pygame  # noqa: E402

from cacheprizes.audio import ALL_SONGS  # noqa: E402
from cacheprizes.const import H, LED_COUNT, W  # noqa: E402
from cacheprizes.controls import Controls  # noqa: E402
from cacheprizes.game import Game  # noqa: E402
from cacheprizes.leds import GameLeds  # noqa: E402

STRIP = 20          # LED preview width, in game pixels
STEP = 1.0 / 60


def led_strip(levels, on):
    s = pygame.Surface((STRIP, H))
    s.fill((10, 10, 14))
    pygame.draw.line(s, (34, 34, 44), (0, 0), (0, H))
    if not on:
        return s
    pitch = H / LED_COUNT
    for i, (r, g, b) in enumerate(levels):
        # the real LEDs run at Elecrow's low brightness cap, where they look brighter than linear
        c = tuple(int(255 * min(1.0, v) ** (1 / 2.2)) for v in (r, g, b))
        y = int(pitch * (i + 0.5))
        if max(c) > 20:
            glow = pygame.Surface((14, 14))
            for rad, k in ((7, 0.18), (5, 0.35)):
                pygame.draw.circle(glow, tuple(int(v * k) for v in c), (7, 7), rad)
            s.blit(glow, (STRIP // 2 - 7, y - 7), special_flags=pygame.BLEND_ADD)
        pygame.draw.circle(s, (24, 24, 30), (STRIP // 2, y), 3)
        pygame.draw.circle(s, c, (STRIP // 2, y), 2)
    return s


class Window:
    def __init__(self, game):
        self.game = game
        info = pygame.display.Info()
        self.desk = (info.current_w, info.current_h)
        self.full = False
        self.x0 = self.y0 = 0
        self.open()

    def open(self):
        if self.full:
            # "borderless fullscreen": a frameless window the size of the desktop. Unlike a real
            # fullscreen mode switch, Windows can't refuse it, and alt-tab stays instant.
            try:
                self.surf = pygame.display.set_mode(self.desk, pygame.NOFRAME)
                self._move((0, 0))
                sw, sh = self.surf.get_size()
                self.scale = max(1, min(sw // (W + STRIP), sh // H))
                self.game.set_scale(self.scale)
                return
            except pygame.error:
                self.full = False
        self.scale = max(1, min(4, (self.desk[1] - 110) // H))
        self.surf = pygame.display.set_mode(((W + STRIP) * self.scale, H * self.scale))
        self.game.set_scale(self.scale)
        self._move(None)

    @staticmethod
    def _move(pos):
        try:
            from pygame._sdl2.video import WINDOWPOS_CENTERED, Window as SDLWindow
            SDLWindow.from_display_module().position = pos if pos else WINDOWPOS_CENTERED
        except Exception:
            pass

    def toggle(self):
        self.full = not self.full
        try:
            self.open()
        except pygame.error:
            self.full = False
            self.open()

    def mouse_to_game(self, pos):
        """Window pixel -> game pixel, or None off the picture."""
        k = self.scale
        x, y = (pos[0] - self.x0) / k, (pos[1] - self.y0) / k
        return (x, y) if 0 <= x < W and 0 <= y < H else None

    def present(self, frame, strip):
        s, k = self.surf, self.scale
        sw, sh = s.get_size()
        self.x0 = (sw - (W + STRIP) * k) // 2
        self.y0 = (sh - H * k) // 2
        if self.full:
            s.fill((0, 0, 0))
        if frame.get_size() != (W * k, H * k):
            frame = pygame.transform.scale(frame, (W * k, H * k))
        s.blit(frame, (self.x0, self.y0))
        s.blit(pygame.transform.scale(strip, (STRIP * k, H * k)), (self.x0 + W * k, self.y0))
        pygame.display.flip()


def main():
    pygame.init()
    pygame.display.set_caption("OVERCLOCK: CACHE PRIZES")
    save = os.path.join(HERE, "save", "cacheprizes.json")
    game = Game("pc", audio=True, save_path=save)
    icon = pygame.Surface((32, 32), pygame.SRCALPHA)
    host = game.art.host[0]
    k = 30 / max(host.get_size())
    host = pygame.transform.scale(host, (int(host.get_width() * k), int(host.get_height() * k)))
    icon.blit(host, (16 - host.get_width() // 2, 16 - host.get_height() // 2))
    pygame.display.set_icon(icon)
    win = Window(game)
    ctl = Controls(game.save.data.get("pad"))
    ctl.mouse_map = win.mouse_to_game
    game.controls = ctl
    leds = GameLeds()
    threading.Thread(target=game.audio.prerender, args=([s for s in ALL_SONGS if s != "title"],), daemon=True).start()
    clock = pygame.time.Clock()
    acc, start = 0.0, time.perf_counter()
    muted_music = None
    while not game.quit_requested:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                game.quit_requested = True
            elif ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_F11 or (ev.key == pygame.K_RETURN and ev.mod & pygame.KMOD_ALT):
                    win.toggle()
                    continue
                elif ev.key == pygame.K_F12:
                    folder = os.path.join(HERE, "screenshots")
                    os.makedirs(folder, exist_ok=True)
                    name = time.strftime("cacheprizes-%Y%m%d-%H%M%S.png")
                    pygame.image.save(pygame.transform.scale(game.base, (W * 3, H * 3)), os.path.join(folder, name))
                    game.audio.play("select", gap=1)
                elif ev.key == pygame.K_m:
                    if muted_music is None:
                        muted_music = game.settings["music"]
                        game.settings["music"] = 0
                    else:
                        game.settings["music"], muted_music = muted_music, None
                    game._apply_volume()
            ctl.handle(ev)
        acc += clock.tick(60) / 1000.0
        steps = 0
        while acc >= STEP and steps < 4:
            game.tick(ctl.poll())
            acc -= STEP
            steps += 1
        if steps == 4:
            acc = 0.0
        # the game draws its own crosshair while you're aiming with the mouse
        pygame.mouse.set_visible(not (game.mode == "play" and ctl.mouse_pos is not None and not game.demo))
        frame = game.draw()
        on = game.settings.get("leds", True)
        levels = leds.frame(game, time.perf_counter() - start) if on else None
        if not on:
            game.led_events.clear()
        win.present(frame, led_strip(levels if on else [], on))
    if muted_music is not None:          # M mutes this session only
        game.settings["music"] = muted_music
    game.save.write()
    pygame.quit()


if __name__ == "__main__":
    main()
