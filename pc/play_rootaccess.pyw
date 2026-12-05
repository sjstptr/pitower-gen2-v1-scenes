#!/usr/bin/env python3
"""OVERCLOCK: ROOT ACCESS on a PC: the PiTower screen in a window, with the case LEDs in a strip
on the right.

Pad (PlayStation names): left stick moves, right stick aims and fires PHOTON, R1 PHOTON, L1 NOVA,
L2 BLINK, R2 TRACE (hold), Triangle SUPERNOVA, Square COOLANT, Cross use / pick / OK, Circle back,
Start pause, Select GEAR (L1 / R1 switch to SKILLS).

Keyboard and mouse: WASD move, the mouse aims (left button PHOTON, right button TRACE), arrow keys aim
and fire too, Q NOVA, Space BLINK, F SUPERNOVA, R COOLANT, E use, I or Tab GEAR (Q switches to
SKILLS), Enter or P pause, Esc back. F3 shows timings, F11 fullscreen, F12 a screenshot.

Run with --bot to let the bot play your hero (it saves to a separate file).
The hero is saved in pc/save/rootaccess.json. Needs Python 3 with pygame and numpy.
"""
import os
import sys
import time

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "pitower-screen"))

import pygame  # noqa: E402

from rootaccess.const import H, LED_COUNT, W  # noqa: E402
from rootaccess.controls import Controls  # noqa: E402
from rootaccess.game import Game  # noqa: E402
from rootaccess.leds import GameLeds  # noqa: E402

STRIP = 20
FPS = 60


def led_strip(levels):
    s = pygame.Surface((STRIP, H))
    s.fill((10, 10, 14))
    pitch = H / LED_COUNT
    for i, (r, g, b) in enumerate(levels):
        c = tuple(int(255 * min(1.0, v) ** (1 / 2.2)) for v in (r, g, b))
        y = int(pitch * (i + 0.5))
        pygame.draw.circle(s, (24, 24, 30), (STRIP // 2, y), 3)
        pygame.draw.circle(s, c, (STRIP // 2, y), 2)
    return s


def main():
    bot = "--bot" in sys.argv
    pygame.mixer.pre_init(22050, -16, 2, 512)
    pygame.init()
    pygame.display.set_caption("OVERCLOCK: ROOT ACCESS")
    info = pygame.display.Info()
    desk = (info.current_w, info.current_h)
    full = False

    def open_window():
        if full:
            win = pygame.display.set_mode(desk, pygame.NOFRAME)
        else:
            k = max(1, min(4, (desk[1] - 110) // H))
            win = pygame.display.set_mode(((W + STRIP) * k, H * k))
        sw, sh = win.get_size()
        k = max(1, min(sw // (W + STRIP), sh // H))
        return win, k, (sw - (W + STRIP) * k) // 2, (sh - H * k) // 2

    win, k, x0, y0 = open_window()
    save = os.path.join(HERE, "save", "rootaccess-bot.json" if bot else "rootaccess.json")
    game = Game("pc", save_path=save, autoplay=bot, start_mode="play" if bot else "title")
    icon = pygame.Surface((32, 32), pygame.SRCALPHA)          # the RAY TRACER in the title bar
    hero = game.art.player[0][0][0].copy()
    hero.set_colorkey((255, 0, 255))
    hero = pygame.transform.scale(hero, (hero.get_width() * 30 // hero.get_height(), 30))
    icon.blit(hero, (16 - hero.get_width() // 2, 1))
    pygame.display.set_icon(icon)
    ctl = Controls(keyboard=True)
    ctl.mouse_map = lambda pos: (((pos[0] - x0) / k, (pos[1] - y0) / k)
                                 if 0 <= (pos[0] - x0) / k < W and 0 <= (pos[1] - y0) / k < H else None)
    leds = GameLeds()
    clock = pygame.time.Clock()
    start = time.perf_counter()
    quit_ = False
    while not quit_:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                quit_ = True
            elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_F11:
                full = not full
                win, k, x0, y0 = open_window()
                continue
            elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_F3:
                game.show_stats = not game.show_stats
            elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_F12:
                os.makedirs(os.path.join(HERE, "screenshots"), exist_ok=True)
                pygame.image.save(pygame.transform.scale(game.render.base, (W * 3, H * 3)),
                                  os.path.join(HERE, "screenshots", time.strftime("rootaccess-%Y%m%d-%H%M%S.png")))
            ctl.handle(ev)
        dt = 1.0 / FPS
        game.tick(ctl.poll(), dt)
        if game.exit_requested:
            quit_ = True
        frame = game.draw(dt)
        game.fps = clock.get_fps()
        win.fill((0, 0, 0))
        win.blit(pygame.transform.scale(frame, (W * k, H * k)), (x0, y0))
        win.blit(pygame.transform.scale(led_strip(leds.frame(game, time.perf_counter() - start)), (STRIP * k, H * k)),
                 (x0 + W * k, y0))
        pygame.mouse.set_visible(ctl.mouse_pos is None or game.mode not in ("play",))
        pygame.display.flip()
        clock.tick(FPS)
    game.close()
    pygame.quit()


if __name__ == "__main__":
    main()
