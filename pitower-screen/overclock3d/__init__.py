"""OVERCLOCK: THIRD DIMENSION, a wireframe tunnel shooter for the PiTower's 240x320 front screen.

The sequel to OVERCLOCK. The game draws vector graphics into a pygame Surface 240x320 times a render
scale (1 on the Pi, 2 to 4 on a PC), at a fixed 60 ticks a second. Front ends:
  pc/play_overclock3d.pyw   a window on a PC, keyboard or gamepad, with sound and an LED preview
  overclock3d_scene.py      a scene for screen.py on the Pi (front screen + case LEDs)
It shares the pixel font and the synthesizer with OVERCLOCK (the overclock package).
"""
VERSION = "1.0"
