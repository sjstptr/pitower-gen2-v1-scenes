"""Sizes, physics, colours and tuning."""
W, H = 240, 320                 # the case's front screen
VW, VH = W, H                   # the playfield view (a sideways case would make this 320x240)
TICKS = 60                      # game ticks a second

LED_COUNT = 35

# physics, in pixels and ticks
GRAV = 0.22
MAX_FALL = 4.8
RUN = 1.05                      # running speed
CRAWL = 0.5                     # crouched
JUMP_V = -4.45                  # about 45 px high
STEP_UP = 6                     # how far up a slope or ledge you walk without jumping
CAM_LEAD = 0.36                 # the lead player stays this far across the view

LIVES = 3
BOMBS = 10
RESPAWN_SAFE = 150              # ticks of blinking after coming back
EXTENDS = [100000, 300000, 600000, 1000000]   # then every 500,000

DIFFS = {
    # lives, enemy fire rate, enemy bullet speed, enemy health, score
    "EASY": {"lives": 5, "fire": 0.65, "bullet": 0.85, "hp": 0.8, "score": 0.5},
    "NORMAL": {"lives": 3, "fire": 1.0, "bullet": 1.0, "hp": 1.0, "score": 1.0},
    "HARD": {"lives": 3, "fire": 1.4, "bullet": 1.15, "hp": 1.3, "score": 1.6},
}

# colours
WHITE, BLACK = (255, 255, 255), (0, 0, 0)
HIT_TINT = (130, 130, 130)      # added to a sprite's colours for its hit flash: bright, still readable
GREY, DIM, FAINT = (160, 164, 180), (96, 100, 118), (44, 46, 60)
GOLD, CYAN, RED, ORANGE, PINK, GREEN = (255, 215, 90), (110, 230, 255), (255, 80, 80), (255, 160, 60), \
    (255, 110, 200), (110, 255, 150)
PURPLE, YELLOW, BLUE = (170, 110, 255), (255, 240, 120), (90, 140, 255)
INK = (18, 14, 26)              # sprite outlines
PLAYER_COL = [CYAN, PINK]
PLAYER_NAMES = ["VOLT", "AMP"]


def scale_rgb(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


def mix(a, b, k):
    return tuple(int(x + (y - x) * k) for x, y in zip(a, b))


def clamp(v, a, b):
    return a if v < a else b if v > b else v


def blink(t):
    """Flicker on alternate frames. The case draws once every two ticks, so t & 1 would always land on the same
    side there: a hit flash would be stuck on (or never show). This alternates frame by frame instead."""
    return (t >> 1) & 1
