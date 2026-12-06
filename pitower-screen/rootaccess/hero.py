"""The hero: class, level, experience, gear, bag, skill choices and everything saved between sessions,
plus the live state a fight needs (position, life, POWER or HEAT, cooldowns)."""
from . import items
from .classes import INFO, OC, ORDER, RAY, SKILLS as CLASS_SKILLS
from .items import MAX_LEVEL, SLOTS, Item

__all__ = ["BAG", "Hero", "ORDER", "SKILLS", "OC", "RAY"]

BAG = 20

SKILLS = CLASS_SKILLS[RAY]          # the RAY TRACER's table, for older callers; a hero's own is hero.skills


class Hero:
    R = 0.28
    SPEED = 3.9

    def __init__(self, data=None, cls=None):
        d = data or {}
        self.cls = cls or d.get("cls", RAY)
        self.info = INFO[self.cls]
        self.skills = CLASS_SKILLS[self.cls]
        self.level = d.get("level", 1)
        self.xp = d.get("xp", 0)
        self.bytes = d.get("bytes", 0)
        self.gear = {s: None for s in SLOTS}
        for s, it in d.get("gear", {}).items():
            self.gear[s] = Item.from_dict(it) if it else None
        if not data:
            wname, dmg, aps = self.info["start"]
            self.gear["FOCUS"] = Item("FOCUS", wname, items.STOCK, 1, [], dmg, aps, name=wname)
        self.bag = [Item.from_dict(it) if it else None for it in d.get("bag", [])][:BAG]
        self.bag += [None] * (BAG - len(self.bag))
        self.variant = {k: 0 for k in self.skills}
        self.variant.update(d.get("variant", {}))
        self.ring_unlocked = d.get("ring_unlocked", 3)
        self.ring = d.get("ring", 3)
        self.clears = d.get("clears", 0)
        self.kills = d.get("kills", 0)
        self.page = d.get("page", 1)
        self.recompute()
        self.reset_fight()

    def to_dict(self):
        return {"cls": self.cls, "level": self.level, "xp": self.xp, "bytes": self.bytes,
                "gear": {s: (it.to_dict() if it else None) for s, it in self.gear.items()},
                "bag": [it.to_dict() if it else None for it in self.bag], "variant": dict(self.variant),
                "ring_unlocked": self.ring_unlocked, "ring": self.ring, "clears": self.clears, "kills": self.kills,
                "page": self.page}

    def recompute(self):
        self.st = items.stats(self.level, self.gear, self.cls)
        self.legends = self.st["legends"]
        self.life_max = self.st["life"]
        extra = 2 if ("quantum" in self.legends or "nitro" in self.legends) else 0
        self.blink_max = (2 if self.variant.get("blink") == 3 else 1) + extra

    def reset_fight(self, x=0.0, y=0.0):
        self.x, self.y = x, y
        self.fx, self.fy = 0.7, 0.7
        self.vx = self.vy = 0.0
        self.right = True
        self.hp = self.life_max
        self.power = self.info["res_start"]        # POWER for the RAY TRACER, HEAT for the OVERCLOCKER
        self.heat_t = 0.0                           # seconds since the OVERCLOCKER last hit something
        self.swings = 0                             # HAMMER swings, for AFTERSHOCK
        self.swing_t = 0.0                          # the HAMMER pose
        self.dash = 0.0                             # seconds of BOOST left
        self.dash_dir = (1.0, 0.0)
        self.dash_hit = set()
        self.dash_trail = 0.0
        self.spin_a = 0.0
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
        return self.level >= self.skills[skill][2][0][1]

    def variants(self, skill):
        """Indices of the variants unlocked for a skill."""
        return [i for i, v in enumerate(self.skills[skill][2]) if self.level >= v[1]]

    def variant_name(self, skill):
        return self.skills[skill][2][self.variant[skill]][0]

    def add_xp(self, n):
        """-> list of things unlocked by any level-ups."""
        if self.level >= MAX_LEVEL:
            return []
        self.xp += n
        news = []
        while self.level < MAX_LEVEL and self.xp >= items.xp_to_next(self.level):
            self.xp -= items.xp_to_next(self.level)
            self.level += 1
            for k, (name, _, vs) in self.skills.items():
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
        if self.cls == OC:
            return (1.4 if self.variant["blink"] == 3 else 2.2) * self.cdr()
        return (0.9 if self.variant["blink"] == 3 else 1.5) * self.cdr()

    def is_oc(self):
        return self.cls == OC

    # ---------------------------------------------------------------- gear maths for this class
    def score(self, item):
        return items.score(self.level, self.gear, item, self.cls)

    def compare(self, item):
        return items.compare(self.level, self.gear, item, self.cls)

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
            s *= 0.75 if self.cls == OC else 0.55
        return s
