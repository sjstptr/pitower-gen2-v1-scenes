"""OVERCLOCK: CACHE PRIZES as a screen.py scene: the game-show arena shooter on the front screen, the
studio's marquee on the case LEDs. Works like overclock_scene.py (same sound, pad, snapshot and exit
handling); high scores and settings are kept in /var/lib/pitower-screen/cacheprizes.json.

Two pads: the one that starts the game is 1P, and the second joins as 2P by pressing Start.
"""
from overclock_scene import Overclock


class CachePrizes(Overclock):
    NAME = "cacheprizes"
    SONGS = ["title", "round0", "boss", "round1", "round2", "round3", "vault", "final"]

    def make_game(self, audio):
        from cacheprizes.game import Game
        return Game("pi", audio=audio, save_path=self.save_path, S=1, max_sparks=160, max_enemies=60,
                    max_bullets=200)
