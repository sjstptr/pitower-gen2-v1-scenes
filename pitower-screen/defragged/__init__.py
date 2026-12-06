"""OVERCLOCK: DEFRAGGED, a falling-block puzzle game for the PiTower's 240x320 front screen.

The fifth OVERCLOCK game. The drive is a cluster map; file fragments of two to five clusters fall into
it. Fill a row to defragment it. Every fragment belongs to a file, and after rows clear, the loose
pieces of each file drop together as one, which can fill more rows: DEFRAG PASS chains. A row made of
a single file is CONTIGUOUS and scores big. Modes: ENDLESS, a CAMPAIGN of fragmented drives ending in
a boss, BENCHMARK (40 rows against the clock) and VERSUS for two pads (or against the CPU).

The game draws into a 240x320 pygame Surface at a fixed 60 ticks a second (scaled up on a PC).
Front ends:
  pc/play_defragged.pyw   a window on a PC, keyboard or gamepads, with sound and an LED preview
  defragged_scene.py      a scene for screen.py on the Pi (front screen + case LEDs)
It shares the pixel font and synthesizer with OVERCLOCK (the overclock package).
"""
VERSION = "1.0"
