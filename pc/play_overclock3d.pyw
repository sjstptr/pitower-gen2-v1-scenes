#!/usr/bin/env python3
"""OVERCLOCK: THIRD DIMENSION on a PC: the PiTower screen in a window, twin-stick pad or keyboard, with sound.

The game draws its vectors at the window's own resolution, so lines stay sharp at any size.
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
# The game lives with the PiTower scenes in ../pitower-screen/overclock3d; a copy next to this file works too.
GAME_DIR = os.path.join(os.path.dirname(HERE), "pitower-screen")
sys.path.insert(0, GAME_DIR if os.path.isdir(os.path.join(GAME_DIR, "overclock3d")) else HERE)

import pygame  # noqa: E402

from overclock3d import models  # noqa: E402
from overclock3d.audio import ALL_SONGS  # noqa: E402
from overclock3d.const import H, LED_COUNT, W  # noqa: E402
from overclock3d.controls import Controls  # noqa: E402
from overclock3d.game import Game  # noqa: E402
from overclock3d.leds import GameLeds  # noqa: E402

STRIP = 20          # LED preview width, in game pixels
STEP = 1.0 / 60
MAX_RENDER = 4      # draw at most 4x the screen's size; bigger windows scale that up


def led_strip(levels, on):
    s = pygame.Surface((STRIP, H))
    s.fill((10, 10, 14))
    pygame.draw.line(s, (34, 34, 44), (0, 0), (0, H))
    if not on:
        return s
    pitch = H / LED_COUNT
    for i, (r, g, b) in enumerate(levels):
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


def make_icon():
    """The ship, drawn in wireframe on a dark disc."""
    from overclock3d.render import Camera, draw_mesh
    s = pygame.Surface((64, 64), pygame.SRCALPHA)
    pygame.draw.circle(s, (8, 10, 26, 255), (32, 32), 31)
    pygame.draw.circle(s, (255, 60, 210, 255), (32, 32), 31, 2)
    cam = Camera(1)
    cam.f = 330.0
    cam.ox, cam.oy = 32, 30
    cam.x, cam.y = 0.0, 0.55
    draw_mesh(s, cam, models.SHIP, 0.0, 0.0, 10.0, models.rot(0, -0.32, 0.0), 1.0, (90, 230, 255), (255, 70, 220),
              width=2, bright=1.0)
    return s


class Window:
    def __init__(self):
        info = pygame.display.Info()
        self.desk = (info.current_w, info.current_h)
        self.full = False
        self.open()

    def open(self):
        if self.full:
            try:
                self.surf = pygame.display.set_mode(self.desk, pygame.NOFRAME)
                self._move((0, 0))
                sw, sh = self.surf.get_size()
                self.scale = max(1, min(sw // (W + STRIP), sh // H))
                return
            except pygame.error:
                self.full = False
        self.scale = max(1, min(4, (self.desk[1] - 110) // H))
        self.surf = pygame.display.set_mode(((W + STRIP) * self.scale, H * self.scale))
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

    @property
    def render_scale(self):
        return min(MAX_RENDER, self.scale)

    def present(self, frame, strip):
        s, k = self.surf, self.scale
        sw, sh = s.get_size()
        x0 = (sw - (W + STRIP) * k) // 2
        y0 = (sh - H * k) // 2
        if self.full:
            s.fill((0, 0, 0))
        if frame.get_width() == W * k:
            s.blit(frame, (x0, y0))
        else:
            s.blit(pygame.transform.smoothscale(frame, (W * k, H * k)), (x0, y0))
        s.blit(pygame.transform.scale(strip, (STRIP * k, H * k)), (x0 + W * k, y0))
        pygame.display.flip()


def main():
    pygame.init()
    pygame.display.set_caption("OVERCLOCK: THIRD DIMENSION")
    pygame.display.set_icon(make_icon())
    win = Window()
    save = os.path.join(HERE, "save", "overclock3d.json")
    game = Game("pc", audio=True, save_path=save, S=win.render_scale)
    ctl = Controls(game.save.data.get("pad"))
    game.controls = ctl
    leds = GameLeds()
    threading.Thread(target=game.audio.prerender, args=([n for n in ALL_SONGS if n != "title"],),
                     daemon=True).start()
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
                    game.set_scale(win.render_scale)
                elif ev.key == pygame.K_F12:
                    folder = os.path.join(HERE, "screenshots")
                    os.makedirs(folder, exist_ok=True)
                    name = time.strftime("overclock3d-%Y%m%d-%H%M%S.png")
                    pygame.image.save(game.screen, os.path.join(folder, name))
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
