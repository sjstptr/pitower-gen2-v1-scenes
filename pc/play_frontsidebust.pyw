#!/usr/bin/env python3
"""OVERCLOCK: FRONT SIDE BUST on a PC: the PiTower screen in a window, keyboard or gamepads, with sound.

Keyboard: arrows or WASD move and aim (up aims up, down crouches), Z or J fires, X, K or Space jumps,
C or L throws a grenade, V, I or Shift gets in or out of a vehicle, Enter or P pauses, Esc goes back.
A second player joins at any time by pressing Start on a pad (or Enter, if player one is on a pad).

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
# The game lives with the PiTower scenes in ../pitower-screen/frontsidebust; a copy next to this file works too.
GAME_DIR = os.path.join(os.path.dirname(HERE), "pitower-screen")
sys.path.insert(0, GAME_DIR if os.path.isdir(os.path.join(GAME_DIR, "frontsidebust")) else HERE)

import pygame  # noqa: E402

from frontsidebust.audio import ALL_SONGS  # noqa: E402
from frontsidebust.const import H, INK, LED_COUNT, W  # noqa: E402
from frontsidebust.controls import Controls  # noqa: E402
from frontsidebust.game import Game  # noqa: E402
from frontsidebust.leds import GameLeds  # noqa: E402
from frontsidebust.rig import Rig  # noqa: E402

STRIP = 20          # LED preview width, in game pixels
STEP = 1.0 / 60


def icon():
    """VOLT on the run with his sidearm, a blast going off behind him (the same picture as frontsidebust.ico)."""
    src = pygame.Surface((48, 48), pygame.SRCALPHA)
    Rig().draw(src, 20, 44, "volt", "run", 1, False, gun="pistol", angle=0)
    fig = src.subsurface(src.get_bounding_rect()).copy()
    c = pygame.Surface((32, 32), pygame.SRCALPHA)
    for r, col in ((11, INK), (10, (255, 110, 40)), (7, (255, 170, 60)), (4, (255, 230, 120)), (2, (255, 255, 230))):
        pygame.draw.circle(c, col, (21, 11), r)
    for dx, dy, r in ((-8, 4, 3), (7, 8, 3), (3, -9, 2)):
        pygame.draw.circle(c, INK, (21 + dx, 11 + dy), r + 1)
        pygame.draw.circle(c, (255, 140, 50), (21 + dx, 11 + dy), r)
    c.blit(fig, (1, 32 - fig.get_height()))
    return c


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

    def present(self, frame, strip):
        s, k = self.surf, self.scale
        sw, sh = s.get_size()
        x0 = (sw - (W + STRIP) * k) // 2
        y0 = (sh - H * k) // 2
        if self.full:
            s.fill((0, 0, 0))
        if frame.get_size() != (W * k, H * k):
            frame = pygame.transform.scale(frame, (W * k, H * k))
        s.blit(frame, (x0, y0))
        s.blit(pygame.transform.scale(strip, (STRIP * k, H * k)), (x0 + W * k, y0))
        pygame.display.flip()


def main():
    pygame.init()
    pygame.display.set_caption("OVERCLOCK: FRONT SIDE BUST")
    pygame.display.set_icon(icon())
    save = os.path.join(HERE, "save", "frontsidebust.json")
    game = Game("pc", audio=True, save_path=save)
    win = Window(game)
    ctl = Controls(game.save.data.get("pad"))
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
                    name = time.strftime("frontsidebust-%Y%m%d-%H%M%S.png")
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
