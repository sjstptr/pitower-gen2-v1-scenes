"""The classes you can play. Every class has the same five skill slots on the same buttons (a primary
attack, an area skill, a move, a held channel and a big cooldown), so the controls, cooldowns and the bot's
plumbing are shared; what's in each slot, the resource it runs on and its gear come from the tables here.

Inside the code the slots keep the RAY TRACER's names: "photon" (primary), "nova" (area), "blink" (move),
"trace" (channel) and "super" (the big one)."""

RAY, OC = "raytracer", "overclocker"
CLASS_ORDER = [RAY, OC]
ORDER = ["photon", "nova", "blink", "trace", "super"]

# slot: (name, button, [(variant name, level it unlocks at, what it does), ...])
SKILLS = {
    RAY: {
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
    },
    OC: {
        "photon": ("HAMMER", "R1", [
            ("HAMMER", 1, "SWING A HEATSINK HAMMER THROUGH EVERYTHING IN FRONT OF YOU. HITS BUILD HEAT."),
            ("WIDE SWING", 4, "SWINGS ALL THE WAY ROUND YOU, A LITTLE WEAKER."),
            ("AFTERSHOCK", 9, "EVERY THIRD SWING SENDS A SHOCKWAVE RIPPING FORWARD."),
            ("RED LINE", 14, "HITS HARDER THE HOTTER YOU RUN: DOUBLE AT FULL HEAT."),
        ]),
        "nova": ("THERMAL SPIKE", "L1", [
            ("THERMAL SPIKE", 2, "SLAM THE FLOOR: A RING OF FIRE BURSTS OUT AND SETS ENEMIES BURNING."),
            ("MELTDOWN", 6, "THE FLOOR STAYS MOLTEN FOR A FEW SECONDS, BURNING WHATEVER STANDS ON IT."),
            ("OVERPRESSURE", 11, "THE BLAST THROWS ENEMIES BACK AND STUNS THEM."),
            ("CHAIN REACTION", 16, "ENEMIES IT KILLS BLOW UP, AND SO ON."),
        ]),
        "blink": ("BOOST", "L2", [
            ("BOOST", 3, "CHARGE FORWARD AT BOOST CLOCK, SMASHING THROUGH EVERYTHING IN THE WAY."),
            ("RAM", 7, "HITS MUCH HARDER AND STUNS WHAT YOU HIT."),
            ("AFTERBURN", 12, "LEAVES A TRAIL OF FIRE BEHIND YOU."),
            ("TWIN TURBO", 17, "TWO CHARGES, AND THEY COME BACK FASTER."),
        ]),
        "trace": ("FAN SPIN", "R2", [
            ("FAN SPIN", 5, "HOLD TO SPIN LIKE A CASE FAN, SHREDDING EVERYTHING AROUND YOU. BURNS HEAT."),
            ("VORTEX", 8, "THE SPIN DRAGS ENEMIES IN TOWARDS YOU."),
            ("BLADE STORM", 13, "THROWS FAN BLADES OFF IN EVERY DIRECTION AS YOU SPIN."),
            ("TURBINE", 18, "A BIGGER, FASTER, HARDER-HITTING SPIN."),
        ]),
        "super": ("LN2", "TRI", [
            ("LN2", 10, "POUR LIQUID NITROGEN: EVERYTHING AROUND YOU FREEZES SOLID. VENTS ALL YOUR HEAT FOR "
                        "EXTRA DAMAGE."),
            ("COLD BOOT", 15, "ALSO OVERCLOCKS YOU FOR 6 SECONDS: FASTER ATTACKS AND MOVES."),
            ("THERMAL SHOCK", 19, "FROZEN ENEMIES TAKE DOUBLE DAMAGE."),
        ]),
    },
}

# what a class is: names, its resource, how it's built
INFO = {
    RAY: {
        "name": "RAY TRACER", "short": "TRACER",
        "blurb": "A CASTER WHO FIGHTS WITH LIGHT. KEEP YOUR DISTANCE AND BOUNCE BEAMS OFF THE WALLS.",
        "resource": "POWER", "res_col": (40, 140, 230), "res_start": 100.0,
        "life": (60, 8), "taken": 1.0, "watts": 9.0,
        "focus": "FOCUS",
        "weapons": [("PRISM WAND", 1.4, 0.82), ("QUARTZ STAFF", 0.95, 1.42), ("FIBER ROD", 1.15, 1.12),
                    ("LENS ORB", 1.25, 0.97)],
        "start": ("PRISM WAND", (5, 8), 1.4),
        "skill_cols": {"photon": (90, 200, 255), "nova": (200, 120, 255), "blink": (90, 235, 255),
                       "trace": (255, 235, 190), "super": (255, 210, 120)},
        "affix": {"photon": "PHOTON", "nova": "NOVA", "trace": "TRACE", "super": "SUPERNOVA",
                  "watts": "+{} POWER PER SECOND"},
        "prefix": {"photon": "BRIGHT", "nova": "RADIANT", "trace": "MIRRORED", "super": "STELLAR", "watts": "CHARGED"},
    },
    OC: {
        "name": "OVERCLOCKER", "short": "OVERCLOCKER",
        "blurb": "A BRAWLER WHO RUNS HOT. SWING TO BUILD HEAT, SPEND IT ON FIRE, THEN FREEZE THEM SOLID.",
        "resource": "HEAT", "res_col": (240, 100, 20), "res_start": 0.0,
        "life": (90, 9), "taken": 0.9, "watts": 0.0,
        "focus": "WEAPON",
        "weapons": [("HEATSINK HAMMER", 1.0, 1.32), ("TORQUE WRENCH", 1.35, 0.95), ("FAN AXE", 1.15, 1.12),
                    ("CROWBAR", 1.25, 1.02)],
        "start": ("TORQUE WRENCH", (5, 9), 1.35),
        "skill_cols": {"photon": (255, 150, 60), "nova": (255, 90, 40), "blink": (255, 200, 80),
                       "trace": (160, 220, 255), "super": (120, 220, 255)},
        "affix": {"photon": "HAMMER", "nova": "THERMAL SPIKE", "trace": "FAN SPIN", "super": "LN2",
                  "watts": "+{} HEAT PER HIT"},
        "prefix": {"photon": "HEAVY", "nova": "SEARING", "trace": "SPINNING", "super": "CRYOGENIC",
                   "watts": "VOLATILE"},
    },
}


def name(cls):
    return INFO[cls]["name"]
