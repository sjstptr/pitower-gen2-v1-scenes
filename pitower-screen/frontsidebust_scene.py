"""OVERCLOCK: FRONT SIDE BUST as a screen.py scene: the run-and-gun on the front screen, the battlefield
on the case LEDs. Works like overclock_scene.py (same sound, pad, snapshot and exit handling); high
scores and settings are kept in /var/lib/pitower-screen/frontsidebust.json.

It's drop-in co-op: Start on a second pad during a mission brings AMP in beside VOLT.
"""
from overclock_scene import Overclock


class FrontSideBust(Overclock):
    NAME = "frontsidebust"
    SONGS = ["title", "m1", "m2", "m3", "m4", "m5", "boss", "ending"]

    def make_game(self, audio):
        from frontsidebust.game import Game
        return Game("pi", audio=audio, save_path=self.save_path, S=1)
