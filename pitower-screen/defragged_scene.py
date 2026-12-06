"""OVERCLOCK: DEFRAGGED as a screen.py scene: the falling-fragment puzzle game on the front screen, the
drive's stack on the case LEDs. Works like overclock_scene.py (same sound, pad, snapshot and exit
handling); high scores and settings are kept in /var/lib/pitower-screen/defragged.json.

VERSUS takes two pads: the one that picked VERSUS is 1P, and pressing A on the other makes it 2P.
With one pad, it's against the CPU.
"""
from overclock_scene import Overclock


class Defragged(Overclock):
    NAME = "defragged"
    SONGS = ["title", "endless", "drive", "drive2", "boss", "versus", "bench"]

    def make_game(self, audio):
        from defragged.game import Game
        return Game("pi", audio=audio, save_path=self.save_path, S=1)
