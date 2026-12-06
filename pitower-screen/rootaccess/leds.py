"""The case's 35 LEDs during ROOT ACCESS: life filling one half of the strip in red and the class's
resource the other half (POWER in blue, HEAT in orange), like the two globes on screen, with flashes on
top: red when you're hit, violet for a nova or a THERMAL SPIKE, white for a SUPERNOVA or LN2, yellow for
an elite, and a gold sweep for a GOLDEN SAMPLE, a level up or the OOM KILLER going down."""
import numpy as np

from .const import LED_COUNT

RED = np.array([1.0, 0.04, 0.06])
BLUE = np.array([0.1, 0.45, 1.0])
WHITE = np.array([1.0, 1.0, 1.0])
GOLD = np.array([1.0, 0.6, 0.1])
VIOLET = np.array([0.7, 0.25, 1.0])
CYAN = np.array([0.2, 0.9, 1.0])
ORANGE = np.array([1.0, 0.4, 0.05])
YELLOW = np.array([1.0, 0.85, 0.2])


class GameLeds:
    def __init__(self, n=LED_COUNT):
        self.n = n
        self.idx = np.arange(n, dtype=np.float64)
        self.flash = np.zeros((n, 3))
        self.gold_t = -9.0
        self.last = None

    def frame(self, game, t):
        n = self.n
        dt = 0.05 if self.last is None else min(0.2, max(0.0, t - self.last))
        self.last = t
        p = game.world.hero
        half = n // 2
        out = np.zeros((n, 3))
        frac = max(0.0, p.hp / p.life_max)
        hp = int(round(half * frac))
        pw = int(round(half * max(0.0, p.power / 100)))
        out[:hp] = RED * 0.55
        out[n - pw:] = np.array(p.info["res_col"], np.float64) / 255 * 0.6
        if frac < 0.3 and int(t * 4) % 2:
            out[:half] = RED * 0.9
        demo = game.mode == "title"
        out[half] = VIOLET * (0.25 + 0.2 * np.sin(t * 3)) if demo else CYAN * 0.3
        self.flash *= max(0.0, 1.0 - dt * 4)
        for kind, v in game.led_events:
            if kind == "hurt":
                self.flash = np.maximum(self.flash, RED[None, :] * 0.8)
            elif kind == "nova":
                self.flash = np.maximum(self.flash, VIOLET[None, :] * 0.7)
            elif kind == "super":
                self.flash = np.maximum(self.flash, WHITE[None, :])
            elif kind == "blink":
                self.flash = np.maximum(self.flash, CYAN[None, :] * 0.5)
            elif kind == "bigkill":
                self.flash = np.maximum(self.flash, ORANGE[None, :] * 0.6)
            elif kind == "elite":
                self.flash = np.maximum(self.flash, YELLOW[None, :] * 0.8)
            elif kind in ("cache", "patch", "potion"):
                self.flash = np.maximum(self.flash, CYAN[None, :] * 0.6)
            elif kind == "death":
                self.flash = np.maximum(self.flash, RED[None, :])
            elif kind in ("golden", "level", "bosskill") or (kind == "loot" and v == 3):
                self.gold_t = t
                if kind == "bosskill":
                    self.flash = np.maximum(self.flash, WHITE[None, :])
        game.led_events.clear()
        out = np.maximum(out, self.flash)
        g = t - self.gold_t
        if g < 1.6:                     # a gold sweep, back and forth
            pos = (np.sin(g * 6) * 0.5 + 0.5) * (n - 1)
            band = np.clip(1 - np.abs(self.idx - pos) / 5, 0, 1)[:, None]
            out = np.maximum(out, GOLD * band * (1.6 - g) / 1.6 * 1.2)
        return np.clip(out, 0, 1)
