"""OVERCLOCK: THIRD DIMENSION as a screen.py scene: the tunnel shooter on the front screen, its effects
on the case LEDs. Works like overclock_scene.py (same sound, pad, snapshot and exit handling); high
scores and settings are kept in /var/lib/pitower-screen/overclock3d.json.
"""
from overclock_scene import Overclock


class Overclock3D(Overclock):
    NAME = "overclock3d"
    OTHER = "overclock"
    SONGS = ["title", "stage0", "boss", "stage1", "stage2", "stage3", "stage4", "final"]

    def make_game(self, audio):
        from overclock3d.game import Game
        return Game("pi", audio=audio, save_path=self.save_path, S=1, max_sparks=160, max_debris=80,
                    max_bullets=200)
