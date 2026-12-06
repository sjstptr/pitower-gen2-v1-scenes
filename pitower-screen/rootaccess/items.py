"""Loot: the silicon lottery. Every item is a slot, a base, a rarity (STOCK, TUNED, BINNED, GOLDEN
SAMPLE), an item level and a handful of affixes; GOLDEN SAMPLES also carry a power that changes how a
skill works. Also the hero's stats, worked out from level and gear, and how an item would change them."""
import random

from .classes import INFO, OC, RAY

SLOTS = ["FOCUS", "HEAD", "CHEST", "HANDS", "FEET", "CHIP"]
STOCK, TUNED, BINNED, GOLDEN = range(4)
RARITY_NAMES = ["STOCK", "TUNED", "BINNED", "GOLDEN SAMPLE"]
RARITY_COLS = [(200, 200, 205), (100, 150, 255), (255, 228, 80), (255, 150, 30)]
RARITY_MULT = [1.0, 1.06, 1.12, 1.2]

# FOCUS (weapon) bases per class: name, attacks per second, damage factor
WEAPONS = INFO[RAY]["weapons"]
ARMORS = {
    "HEAD": (["VISOR", "HOOD", "HEATSINK CROWN"], 1.0),
    "CHEST": (["CHASSIS", "COAT", "FIBER VEST"], 1.5),
    "HANDS": (["GRIPS", "GAUNTLETS", "GLOVES"], 0.8),
    "FEET": (["TREADS", "BOOTS", "SKATES"], 0.8),
    "CHIP": (["CHIP", "CORE", "CRYSTAL"], 0.0),
}

# affix: label, roll(ilvl, rnd), slots it can roll on
SKILLS = ("photon", "nova", "trace", "super")


def _r(lo, hi):
    return lambda L, rnd: int(round(rnd.uniform(lo(L), hi(L))))


AFFIXES = {
    "compute": ("+{} COMPUTE", _r(lambda L: 3 + 1.2 * L, lambda L: 5 + 1.8 * L), SLOTS),
    "uptime": ("+{} UPTIME", _r(lambda L: 2 + 0.7 * L, lambda L: 4 + 1.1 * L), SLOTS),
    "crit": ("+{}% CRIT CHANCE", _r(lambda L: 2, lambda L: 4 + L / 8), ("HEAD", "HANDS", "CHIP")),
    "critdmg": ("+{}% CRIT DAMAGE", _r(lambda L: 8, lambda L: 18 + L), ("FOCUS", "HANDS", "CHIP")),
    "clock": ("+{}% CLOCK SPEED", _r(lambda L: 3, lambda L: 7), ("FOCUS", "HANDS", "CHIP")),
    "latency": ("-{}% COOLDOWNS", _r(lambda L: 3, lambda L: 7), ("HEAD", "CHIP", "FEET", "FOCUS")),
    "watts": ("+{} POWER PER SECOND", _r(lambda L: 1, lambda L: 3), ("FOCUS", "HEAD", "CHIP")),
    "shield": ("+{} SHIELDING", _r(lambda L: 4 + 1.5 * L, lambda L: 8 + 3 * L), ("HEAD", "CHEST", "HANDS", "FEET")),
    "ecc": ("+{} LIFE PER HIT", _r(lambda L: 1 + 0.4 * L, lambda L: 2 + 0.8 * L), ("FOCUS", "HANDS", "CHIP")),
    "move": ("+{}% MOVE SPEED", _r(lambda L: 4, lambda L: 10), ("FEET",)),
    "elite": ("+{}% DAMAGE TO ELITES", _r(lambda L: 5, lambda L: 12), ("FOCUS", "CHIP", "CHEST")),
    "photon": ("+{}% PHOTON DAMAGE", _r(lambda L: 8, lambda L: 16), ("HEAD", "CHEST", "HANDS")),
    "nova": ("+{}% NOVA DAMAGE", _r(lambda L: 8, lambda L: 16), ("HEAD", "CHEST", "FEET")),
    "trace": ("+{}% TRACE DAMAGE", _r(lambda L: 8, lambda L: 16), ("HEAD", "CHEST", "HANDS")),
    "super": ("+{}% SUPERNOVA DAMAGE", _r(lambda L: 8, lambda L: 16), ("HEAD", "CHEST", "FEET")),
}

# GOLDEN SAMPLE powers: slot, name, base, what it does, the class it drops for (None: everyone)
LEGENDS = {
    "mirror": ("FOCUS", "INFINITE MIRROR", "QUARTZ STAFF", "TRACE REFLECTS 3 MORE TIMES AND HITS 30% HARDER AFTER EACH",
               RAY),
    "fermi": ("FOCUS", "FERMI LENS", "LENS ORB", "PHOTON PIERCES EVERY ENEMY AND HITS 15% HARDER FOR EACH ONE", RAY),
    "quantum": ("FEET", "QUANTUM TREADS", "TREADS", "BLINK HAS 2 MORE CHARGES AND FIRES A NOVA WHERE YOU LAND", RAY),
    "dwarf": ("CHIP", "WHITE DWARF", "CORE", "EVERY NOVA BOLT THAT HITS TAKES 0.2S OFF SUPERNOVA'S COOLDOWN", RAY),
    "ecc": ("CHEST", "ECC CHASSIS", "CHASSIS", "EVERY KILL RESTORES 3% LIFE AND 3 POWER OR HEAT", None),
    "thermal": ("HANDS", "THERMAL GRIPS", "GRIPS", "ENEMIES KILLED BY TRACE EXPLODE FOR 200% WEAPON DAMAGE", RAY),
    "halo": ("HEAD", "HALO OF RECURSION", "VISOR", "NOVA REACHES MUCH FURTHER AND SETS ENEMIES BURNING", RAY),
    "cannon": ("HANDS", "PHOTON CANNON", "GAUNTLETS",
               "EVERY 4TH PHOTON IS A HUGE BOLT THAT BLOWS UP FOR 400% WEAPON DAMAGE", RAY),
    "golden": ("CHIP", "GOLDEN RATIO", "CRYSTAL", "+10% CRIT CHANCE. CRITS TAKE 0.1S OFF EVERY COOLDOWN", None),
    "delid": ("FOCUS", "THE DELIDDER", "HEATSINK HAMMER", "EVERY HAMMER SWING ALSO SENDS A SHOCKWAVE FORWARD FOR 100% "
              "WEAPON DAMAGE", OC),
    "paste": ("HANDS", "THERMAL PASTE MITTS", "GLOVES",
              "HAMMER BUILDS DOUBLE HEAT, AND EVERY HIT AT FULL HEAT HEALS YOU", OC),
    "nitro": ("FEET", "NITRO BOOTS", "BOOTS", "BOOST HAS 2 MORE CHARGES AND ENDS IN A THERMAL SPIKE", OC),
    "waterblock": ("CHEST", "CUSTOM WATERBLOCK", "CHASSIS", "FAN SPIN BURNS HALF AS MUCH HEAT AND HEALS YOU AS IT HITS",
                   OC),
    "bios": ("HEAD", "MODDED BIOS", "HEATSINK CROWN", "THERMAL SPIKE REACHES 70% FURTHER AND HITS 50% HARDER", OC),
    "dewar": ("CHIP", "DEWAR CORE", "CORE", "LN2 COOLS DOWN TWICE AS FAST AND ITS FREEZE LASTS TWICE AS LONG", OC),
}

PREFIX = {"compute": "OVERCLOCKED", "uptime": "STABLE", "crit": "PRECISE", "critdmg": "BRUTAL", "clock": "SNAPPY",
          "latency": "LOW-LATENCY", "watts": "CHARGED", "shield": "SHIELDED", "ecc": "SELF-HEALING", "move": "NIMBLE",
          "elite": "HUNTING", "photon": "BRIGHT", "nova": "RADIANT", "trace": "MIRRORED", "super": "STELLAR"}
SYL_A = ["HEX", "VOLT", "NULL", "FLUX", "CRYO", "ION", "ARC", "ECHO", "KERN", "BYTE", "GLITCH", "RAD", "SYN", "LUX"]
SYL_B = ["FIRE", "BANE", "SHARD", "MAW", "WARD", "GRIP", "SPIRE", "CALL", "VEIL", "COIL", "FANG", "LOOM", "SPARK"]


class Item:
    __slots__ = ("slot", "base", "rarity", "ilvl", "affixes", "dmg", "aps", "armor", "legend", "name")

    def __init__(self, slot, base, rarity, ilvl, affixes, dmg=None, aps=None, armor=0, legend=None, name=None):
        self.slot, self.base, self.rarity, self.ilvl = slot, base, rarity, ilvl
        self.affixes = affixes            # list of [key, value]
        self.dmg, self.aps, self.armor, self.legend = dmg, aps, armor, legend
        self.name = name or base

    def to_dict(self):
        return {k: getattr(self, k) for k in self.__slots__}

    @classmethod
    def from_dict(cls, d):
        return cls(d["slot"], d["base"], d["rarity"], d["ilvl"], [list(a) for a in d["affixes"]],
                   tuple(d["dmg"]) if d.get("dmg") else None, d.get("aps"), d.get("armor", 0), d.get("legend"),
                   d.get("name"))

    @property
    def color(self):
        return RARITY_COLS[self.rarity]

    def stat(self, key):
        return sum(v for k, v in self.affixes if k == key)

    def lines(self, cls=RAY):
        """The tooltip text, top to bottom: (text, colour), worded for the class wearing it."""
        slot = INFO[cls]["focus"] if self.slot == "FOCUS" else self.slot
        out = [("%s  %s" % (RARITY_NAMES[self.rarity], slot), self.color),
               ("ITEM LEVEL %d" % self.ilvl, (140, 140, 150))]
        if self.dmg:
            out.append(("%d-%d DAMAGE  %.2f PER SECOND" % (self.dmg[0], self.dmg[1], self.aps), (235, 235, 240)))
        elif self.armor:
            out.append(("%d SHIELDING" % self.armor, (235, 235, 240)))
        for k, v in self.affixes:
            out.append((affix_label(k, cls).format(v), (130, 170, 255)))
        if self.legend:
            out.append(("*", None))
            out.extend((t, (255, 160, 50)) for t in wrap(LEGENDS[self.legend][3], 30))
        return out

    def value(self):
        return int((3 + self.ilvl) * (1, 2, 5, 15)[self.rarity])


def affix_label(key, cls=RAY):
    """How an affix reads for a class: skill bonuses and POWER/HEAT name the class's own."""
    lab = INFO[cls]["affix"].get(key)
    if lab is None:
        return AFFIXES[key][0]
    return lab if "{}" in lab else "+{}% " + lab + " DAMAGE"


def wrap(text, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > width:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    return lines


def roll_rarity(rnd, bonus=1.0, floor=STOCK):
    w = [50, 34, 13 * bonus, 3 * bonus]
    for i in range(floor):
        w[i] = 0
    return rnd.choices(range(4), w)[0]


def generate(rnd, ilvl, rarity=None, slot=None, legend=None, bonus=1.0, cls=RAY):
    """A random item for a class (its weapons, its GOLDEN SAMPLES, its names)."""
    rarity = roll_rarity(rnd, bonus) if rarity is None else rarity
    if legend is None and rarity == GOLDEN:
        cands = [k for k, v in LEGENDS.items() if (slot is None or v[0] == slot) and v[4] in (None, cls)]
        legend = rnd.choice(cands) if cands else None
        if legend is None:
            rarity = BINNED
    if legend:
        slot = LEGENDS[legend][0]
    slot = slot or rnd.choice(SLOTS + ["FOCUS"])        # weapons a bit more often
    mult = RARITY_MULT[rarity]
    dmg = aps = None
    armor = 0
    if slot == "FOCUS":
        weapons = INFO[cls]["weapons"]
        names = [w for w in weapons if not legend or w[0] == LEGENDS[legend][2]] or weapons
        base, aps, f = rnd.choice(names)
        avg = (7 + 2.3 * ilvl) * f * mult * rnd.uniform(0.93, 1.07)
        dmg = (max(1, int(avg * 0.8)), max(2, int(avg * 1.2)))
    else:
        names, af = ARMORS[slot]
        base = LEGENDS[legend][2] if legend else rnd.choice(names)
        armor = int((6 + 4 * ilvl) * af * mult * rnd.uniform(0.9, 1.1))
    n = {STOCK: 0, TUNED: rnd.randint(1, 2), BINNED: rnd.randint(3, 4), GOLDEN: 4}[rarity]
    pool = [k for k, v in AFFIXES.items() if slot in v[2]]
    keys = []
    if rarity >= BINNED and "compute" in pool:
        keys.append("compute")
    while len(keys) < n and len(keys) < len(pool):
        k = rnd.choice(pool)
        if k not in keys and not (k in SKILLS and any(x in SKILLS for x in keys)):
            keys.append(k)
    affixes = [[k, max(1, int(AFFIXES[k][1](ilvl, rnd) * (1.15 if rarity == GOLDEN else 1)))] for k in keys]
    if rarity == STOCK:
        name = base
    elif rarity == TUNED:
        name = INFO[cls]["prefix"].get(keys[0], PREFIX[keys[0]]) + " " + base if keys else base
    elif rarity == BINNED:
        name = rnd.choice(SYL_A) + rnd.choice(SYL_B) + " " + base.split()[-1]
    else:
        name = LEGENDS[legend][1]
    return Item(slot, base, rarity, ilvl, affixes, dmg, aps, armor, legend, name)


# ---------------------------------------------------------------- the hero's numbers
BARE = Item("FOCUS", "BARE HANDS", STOCK, 1, [], (2, 4), 1.2)


def stats(level, gear, cls=RAY):
    """Everything the fight needs, from class, level and equipped items (a dict slot -> Item)."""
    info = INFO[cls]
    s = {"compute": 10 + 3 * (level - 1), "uptime": 8 + 2 * (level - 1), "crit": 5.0, "critdmg": 50.0,
         "clock": 0.0, "latency": 0.0, "watts": info["watts"], "shield": 0.0, "ecc": 0.0, "move": 0.0, "elite": 0.0,
         "photon": 0.0, "nova": 0.0, "trace": 0.0, "super": 0.0}
    legends = set()
    for it in gear.values():
        if it is None:
            continue
        s["shield"] += it.armor
        for k, v in it.affixes:
            s[k] += v
        if it.legend:
            legends.add(it.legend)
    if "golden" in legends:
        s["crit"] += 10
    w = gear.get("FOCUS") or BARE
    s["dmg"] = w.dmg
    s["aps"] = w.aps * (1 + s["clock"] / 100)
    base, per = info["life"]
    s["life"] = base + per * s["uptime"]
    s["taken"] = info["taken"]
    s["mult"] = 1 + s["compute"] / 100
    s["legends"] = legends
    s["level"] = level
    return s


def damage_reduction(st, mlvl):
    a = st["shield"]
    return a / (a + 50 * mlvl + 100)


def dps(st):
    avg = (st["dmg"][0] + st["dmg"][1]) / 2
    return avg * st["aps"] * st["mult"] * (1 + min(st["crit"], 75) / 100 * st["critdmg"] / 100)


def toughness(st, mlvl):
    return st["life"] / (1 - damage_reduction(st, mlvl)) / st["taken"]


def compare(level, gear, item, cls=RAY):
    """(DPS change, toughness change) as fractions, if `item` replaced what's in its slot."""
    now = stats(level, gear, cls)
    g2 = dict(gear)
    g2[item.slot] = item
    new = stats(level, g2, cls)
    return dps(new) / dps(now) - 1, toughness(new, level) / toughness(now, level) - 1


def score(level, gear, item, cls=RAY):
    """One number the bot uses to decide what to wear."""
    d, t = compare(level, gear, item, cls)
    return d + t * 0.6 + (0.25 if item.legend else 0)


def xp_to_next(level):
    return int(90 * level ** 1.55)


MAX_LEVEL = 20

if __name__ == "__main__":
    rnd = random.Random(1)
    for i in range(8):
        it = generate(rnd, 10)
        print(it.name, [t for t, _ in it.lines()])
