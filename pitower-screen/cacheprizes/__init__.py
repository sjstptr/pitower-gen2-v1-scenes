"""OVERCLOCK: CACHE PRIZES, a twin-stick arena shooter game show for the PiTower's 240x320 front screen.

The third OVERCLOCK game. The SPARK is a contestant on the hottest show on the system bus, live from
the CPU's cache: single-screen studio rooms, hordes pouring in through the doors, prizes on the floor,
and a route picked door by door down to each round's boss. One or two players.

The game draws into a 240x320 pygame Surface at a fixed 60 ticks a second (scaled up on a PC).
Front ends:
  pc/play_cacheprizes.pyw   a window on a PC, keyboard, mouse or gamepads, with sound and an LED preview
  cacheprizes_scene.py      a scene for screen.py on the Pi (front screen + case LEDs)
It shares the pixel font, effects and synthesizer with OVERCLOCK (the overclock package).
"""
VERSION = "1.0"
