"""A contestant: what they carry from room to room (score, lives, weapons, chips) and their body on the floor."""
import math

from .const import PLAYER_COL, SHOTS_PER_FILL, WEAPONS

DASH_TICKS = 11
DASH_SPEED = 4.3
DASH_CD = 80              # ticks to recharge one dash
SPEED = 1.5
INV_HIT = 100             # invulnerable after a hit
INV_SPAWN = 150


class Player:
    def __init__(self, idx):
        self.idx = idx
        self.col = PLAYER_COL[idx]
        self.joined = False
        self.dev = None
        self.bot = None
        self.score = 0
        self.chips = {}
        self.out = False
        self.lives = 0
        self.weapons = {}
        self.weapon = "BLASTER"
        self.body_reset()
        self.alive = False             # not playing until they join

    # ------------------------------------------------------------ the run
    def join(self, diff, dev=None, keep_score=False):
        self.joined = True
        self.dev = dev
        if not keep_score:
            self.score = 0
            self.continues = 0
            self.kills = 0
            self.prizes_won = 0
            self.best_combo = 0
            self.deaths = 0
            self.next_extend = 500000
            self.chips = {}
        self.lives = diff["lives"] - 1
        self.hp_max = diff["hp"] + self.chips.get("ARMOR", 0)
        self.hp = self.hp_max
        self.bombs = 2 + self.chips.get("BAY", 0)
        self.weapons = {}          # name -> [level, shots left]
        self.weapon = "BLASTER"
        self.dash_charges = self.dash_max()
        self.dash_cd = 0
        self.oc = 0.0
        self.oc_time = 0
        self.combo = self.combo_t = 0
        self.out = False
        self.round_prizes = []
        self.body_reset()

    def body_reset(self):
        self.x = self.y = 0.0
        self.vx = self.vy = 0.0
        self.aim = -math.pi / 2
        self.lock = False             # R1 held: facing stays put while you strafe
        self.alive = not self.out
        self.respawn = 0
        self.inv = 0
        self.dash_t = 0
        self.dash_dx = self.dash_dy = 0.0
        self.fire_cd = 0
        self.power = {}               # ORBIT / SHIELD / SPEED / MAGNET -> ticks left
        self.orbit_a = 0.0
        self.trail = []
        self.blink = 0
        self.firing = False
        self.hurt_flash = 0
        self.dashed_through = set()

    def place(self, x, y):
        self.x, self.y = float(x), float(y)
        self.vx = self.vy = 0.0
        self.dash_t = 0
        self.trail.clear()

    # ------------------------------------------------------------ numbers that chips change
    def dash_max(self):
        return 1 + self.chips.get("DASHCELL", 0)

    def dash_cooldown(self):
        return int(DASH_CD * 0.75 ** self.chips.get("QUICK", 0))

    def speed(self):
        k = SPEED * 1.1 ** self.chips.get("SERVO", 0)
        if self.power.get("SPEED"):
            k *= 1.3
        if self.oc_time:
            k *= 1.08
        return k

    def fire_mult(self):
        """Multiplies the gap between shots."""
        k = 0.87 ** self.chips.get("CLK", 0)
        return k * (0.62 if self.oc_time else 1.0)

    def dmg_mult(self):
        return 1.15 ** self.chips.get("DMG", 0) * (1.5 if self.oc_time else 1.0)

    def magnet(self):
        return 26 + 22 * self.chips.get("MAGNET", 0) + (70 if self.power.get("MAGNET") else 0)

    def oc_full(self):
        return (8 + 3 * self.chips.get("HEATSINK", 0)) * 60

    def mult(self):
        return min(8, 1 + self.combo // 8)

    def capacity(self, name):
        return int(SHOTS_PER_FILL[name] * 1.5 ** self.chips.get("AMMO", 0))

    def owned(self):
        return ["BLASTER"] + [w for w in WEAPONS if w in self.weapons]

    def give_weapon(self, name):
        """Pick up a weapon pod. Returns the level it's at now."""
        cur = self.weapons.get(name)
        if cur is None:
            self.weapons[name] = [1 + self.chips.get("FIRMWARE", 0), self.capacity(name)]
            self.weapons[name][0] = min(3, self.weapons[name][0])
        else:
            cur[0] = min(3, cur[0] + 1)
            cur[1] = self.capacity(name)
        self.weapon = name
        return self.weapons[name][0]

    def level(self):
        w = self.weapons.get(self.weapon)
        return w[0] if w else 1

    def invulnerable(self):
        return self.inv > 0 or self.dash_t > 0 or self.power.get("SHIELD", 0) > 0 or not self.alive
