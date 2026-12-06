"""Everything the case can show, as the launchers present it: a name, whether it's a game or a scene,
a line about it, an accent colour, and for a game the script that runs it on a PC (in pc/). The case
launcher (launcher_scene.py) and the desktop launcher (pitower_launcher.py) both read this; screen.py
decides what's actually installed.

A picture of each lives in thumbs/NAME.png (240x320, a frame of the screen). A scene that isn't
listed here still shows up in the launchers, under its own name."""
import os

GAMES = ["overclock", "overclock3d", "cacheprizes", "rootaccess", "defragged", "frontsidebust"]
SCENES = ["info", "christmas", "matrix", "aurora", "swirl"]
LAUNCHER = "launcher"          # the case launcher is a scene too, but it isn't in the cycle or the lists

# name: (title, "game" or "scene", what it is, accent colour, the PC launcher script for a game)
ENTRIES = {
    "overclock": ("OVERCLOCK", "game", "A VERTICAL SHOOTER ACROSS A MOTHERBOARD. FIVE STAGES, A BOSS AT THE END "
                  "OF EACH, AND CHIPS TO SOLDER ON BETWEEN THEM.", (90, 200, 255), "play_overclock.pyw"),
    "overclock3d": ("THIRD DIMENSION", "game", "FLY THE NEON WIREFRAME TUNNELS OF A GRAPHICS CARD. A TWIN-STICK "
                    "TUNNEL SHOOTER.", (255, 110, 220), "play_overclock3d.pyw"),
    "cacheprizes": ("CACHE PRIZES", "game", "A TWIN-STICK ARENA SHOOTER ON A TV GAME SHOW, FOR ONE OR TWO PADS.",
                    (255, 200, 60), "play_cacheprizes.pyw"),
    "rootaccess": ("ROOT ACCESS", "game", "AN ISOMETRIC ACTION RPG: TWO CLASSES, LOOT, ELITES AND A BOSS AT THE "
                   "BOTTOM OF THE SWAP.", (90, 220, 255), "play_rootaccess.pyw"),
    "defragged": ("DEFRAGGED", "game", "A FALLING-FRAGMENT PUZZLER ON A DISK DEFRAGMENTER'S MAP. CHAIN DEFRAG "
                  "PASSES, BEAT THE FRAGMENTER, OR TAKE ON A FRIEND.", (110, 255, 150), "play_defragged.pyw"),
    "frontsidebust": ("FRONT SIDE BUST", "game", "A RUN-AND-GUN ACROSS FIVE MISSIONS: A TANK, A WALKING SERVER "
                      "RACK, A HOVER BIKE, HOSTAGES TO FREE AND A FRIEND TO DROP IN.", (255, 170, 60),
                      "play_frontsidebust.pyw"),
    "info": ("SYSTEM INFO", "scene", "ELECROW'S STOCK PANEL: CPU, MEMORY, DISK AND NETWORK, WITH THE STOCK LED "
             "CYCLE.", (120, 210, 150), None),
    "christmas": ("CHRISTMAS", "scene", "LIVE STATS UNDER TWINKLING LIGHTS AND SNOW. THE LEDS TWINKLE LIKE OLD "
                  "COLOURED BULBS.", (255, 90, 80), None),
    "matrix": ("MATRIX", "scene", "FALLING GREEN CODE, WITH GREEN RAIN ON THE LEDS.", (80, 255, 120), None),
    "aurora": ("AURORA", "scene", "NORTHERN LIGHTS OVER A SNOWY TREELINE. THE LEDS CARRY THE CURTAINS' COLOURS.",
               (120, 255, 210), None),
    "swirl": ("SWIRL", "scene", "A FULL-SPECTRUM COLOUR SWIRL, ECHOED ROUND THE LEDS.", (255, 140, 255), None),
}
THUMBS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "thumbs")


def entry(name):
    """(title, kind, blurb, colour, PC script) for a scene, with plain defaults for unknown ones."""
    return ENTRIES.get(name) or (name.upper(), "scene", "", (180, 190, 210), None)


def ordered(names):
    """Games first, then scenes, each in the order above; anything unknown at the end. No launcher."""
    known = [n for n in GAMES + SCENES if n in names]
    return known + [n for n in names if n not in known and n != LAUNCHER]


def thumb_path(name):
    p = os.path.join(THUMBS, name + ".png")
    return p if os.path.exists(p) else None
