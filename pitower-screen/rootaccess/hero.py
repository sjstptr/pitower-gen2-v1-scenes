"""The hero: a RAY TRACER's level, experience, gear, bag, skill choices and everything saved between
sessions, plus the live state a fight needs (position, life, power, cooldowns)."""
from . import items
from .items import MAX_LEVEL, SLOTS, Item

BAG = 20

# skill: (name, button, [(variant name, level it unlocks at, what it does), ...])
SKILLS = {
    "photon": ("PHOTON", "R1", [
        ("PHOTON", 1, "A FAST BOLT OF LIGHT. HITS RESTORE POWER."),
        ("SPLIT", 4, "THREE BOLTS IN A FAN, EACH A LITTLE WEAKER."),
        ("RICOCHET", 9, "BOUNCES OFF WALLS TWICE AND PASSES THROUGH ONE ENEMY."),
        ("COHERENT", 14, "PASSES THROUGH EVERYTHING AND HITS HARDER, BUT FIRES SLOWER."),
    ]),
    "nova": ("NOVA", "L1", [
        ("NOVA", 2, "A RING OF LIGHT BURSTS OUT FROM YOU."),
        ("SHOCKWAVE", 6, "THE RING KNOCKS ENEMIES BACK AND STUNS THEM."),
        ("ECHO", 11, "A SECOND RING BURSTS FROM THE SAME SPOT A MOMENT LATER."),
        ("SINGULARITY", 16, "PULLS NEARBY ENEMIES IN BEFORE THE RING GOES OFF."),
    ]),
    "blink": ("BLINK", "L2", [
        ("BLINK", 3, "TELEPORT A SHORT WAY. NOTHING CAN TOUCH YOU AS YOU GO."),
        ("SURGE", 7, "ENEMIES YOU BLINK THROUGH TAKE HEAVY DAMAGE."),
        ("AFTERIMAGE", 12, "LEAVES A DECOY THAT DRAWS ENEMIES, THEN BLOWS UP."),
        ("FLICKER", 17, "TWO CHARGES, AND THEY COME BACK FASTER."),
    ]),
    "trace": ("TRACE", "R2", [
        ("TRACE", 5, "HOLD FOR A BEAM THAT BOUNCES OFF WALLS ONCE."),
        ("PRISM", 8, "THE BEAM SPLITS INTO THREE WHERE IT FIRST BOUNCES."),
        ("HEAT", 13, "ENEMIES THE BEAM TOUCHES KEEP BURNING."),
        ("FOCUS", 18, "BOUNCES THREE TIMES, HITTING HARDER AFTER EACH."),
    ]),
    "super": ("SUPERNOVA", "TRI", [
        ("SUPERNOVA", 10, "CHARGE UP, THEN A HUGE BLAST ALL AROUND YOU."),
        ("PULSAR", 15, "THREE QUICKER BLASTS, ONE AFTER ANOTHER."),
        ("BLACK HOLE", 19, "A WELL THAT DRAGS ENEMIES IN AND CRUSHES THEM."),
    ]),
}
ORDER = ["photon", "nova", "blink", "trace", "super"]


class Hero:
    R = 0.28
    SPEED = 3.9

    def __init__(self, data=None):
        d = data or {}
        self.level = d.get("level", 1)
        self.xp = d.get("xp", 0)
        self.bytes = d.get("bytes", 0)
        self.gear = {s: None for s in SLOTS}
        for s, it in d.get("gear", {}).items():
            self.gear[s] = Item.from_dict(it) if it else None
        if not data:
            self.gear["FOCUS"] = Item("FOCUS", "PRISM WAND", items.STOCK, 1, [], (5, 8), 1.4, name="PRISM WAND")
        self.bag = [Item.from_dict(it) if it else None for it in d.get("bag", [])][:BAG]
        self.bag += [None] * (BAG - len(self.bag))
        self.variant = {k: 0 for k in SKILLS}
        self.variant.update(d.get("variant", {}))
        self.ring_unlocked = d.get("ring_unlocked", 3)
        self.ring = d.get("ring", 3)
        self.clears = d.get("clears", 0)
        self.kills = d.get("kills", 0)
        self.page = d.get("page", 1)
        self.recompute()
        self.reset_fight()

    def to_dict(self):
        return {"level": self.level, "xp": self.xp, "bytes": self.bytes,
                "gear": {s: (it.to_dict() if it else None) for s, it in self.gear.items()},
                "bag": [it.to_dict() if it else None for it in self.bag], "variant": dict(self.variant),
                "ring_unlocked": self.ring_unlocked, "ring": self.ring, "clears": self.clears, "kills": self.kills,
                "page": self.page}

    def recompute(self):
        self.st = items.stats(self.level, self.gear)
        self.legends = self.st["legends"]
        self.life_max = self.st["life"]
        self.blink_max = (2 if self.variant.get("blink") == 3 else 1) + (2 if "quantum" in self.legends else 0)

    def reset_fight(self, x=0.0, y=0.0):
        self.x, self.y = x, y
        self.fx, self.fy = 0.7, 0.7
        self.vx = self.vy = 0.0
        self.right = True
        self.hp = self.life_max
        self.power = 100.0
        self.cd = {"photon": 0.0, "nova": 0.0, "trace": 0.0, "super": 0.0, "potion": 0.0}
        self.blink_charges = self.blink_max
        self.blink_cd = 0.0
        self.walking = False
        self.anim = 0.0
        self.inv = 0.0
        self.hurt = 0.0
        self.charge = self.charge0 = 0.0
        self.charge_kind = 0
        self.channel = False
        self.trace_t = 0.0
        self.photons = 0
        self.buffs = {}
        self.absorb = 0.0
        self.dead = 0.0

    # ---------------------------------------------------------------- progression
    def unlocked(self, skill):
        return self.level >= SKILLS[skill][2][0][1]

    def variants(self, skill):
        """Indices of the variants unlocked for a skill."""
        return [i for i, v in enumerate(SKILLS[skill][2]) if self.level >= v[1]]

    def variant_name(self, skill):
        return SKILLS[skill][2][self.variant[skill]][0]

    def add_xp(self, n):
        """-> list of things unlocked by any level-ups."""
        if self.level >= MAX_LEVEL:
            return []
        self.xp += n
        news = []
        while self.level < MAX_LEVEL and self.xp >= items.xp_to_next(self.level):
            self.xp -= items.xp_to_next(self.level)
            self.level += 1
            for k, (name, _, vs) in SKILLS.items():
                for vname, lvl, _ in vs:
                    if lvl == self.level:
                        news.append(vname if vname == name else "%s: %s" % (name, vname))
            self.recompute()
            self.hp = self.life_max
        if self.level >= MAX_LEVEL:
            self.xp = 0
        return news

    # ---------------------------------------------------------------- the bag
    def free_slot(self):
        for i, it in enumerate(self.bag):
            if it is None:
                return i
        return -1

    def take(self, item):
        i = self.free_slot()
        if i < 0:
            return False
        self.bag[i] = item
        return True

    def equip(self, i):
        it = self.bag[i]
        if it is None:
            return
        self.bag[i], self.gear[it.slot] = self.gear[it.slot], it
        frac = self.hp / self.life_max
        self.recompute()
        self.hp = max(1.0, frac * self.life_max)
        self.blink_charges = min(self.blink_charges, self.blink_max)

    def salvage(self, i):
        it = self.bag[i]
        if it is not None:
            self.bytes += it.value()
            self.bag[i] = None

    def blink_recharge(self):
        return (0.9 if self.variant["blink"] == 3 else 1.5) * self.cdr()

    def set_variant(self, skill, v):
        self.variant[skill] = v
        self.recompute()
        self.blink_charges = min(self.blink_charges, self.blink_max)

    def mult(self, skill):
        return self.st["mult"] * (1 + self.st.get(skill, 0.0) / 100)

    def cdr(self):
        return 1 - min(40.0, self.st["latency"]) / 100

    def speed(self):
        s = self.SPEED * (1 + self.st["move"] / 100)
        if "overclock" in self.buffs:
            s *= 1.25
        if self.channel:
            s *= 0.55
        return s
