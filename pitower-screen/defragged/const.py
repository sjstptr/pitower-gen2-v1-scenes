"""Sizes, colours, speeds and scores."""
W, H = 240, 320
LED_COUNT = 35
TICKS = 60                      # game ticks a second

COLS, ROWS = 12, 22             # a drive's cluster map
HIDDEN = 3                      # rows above the map where fragments come in

EMPTY = -1
JUNK = 6                        # fragmented clusters that belong to no file (a drive's mess, versus garbage)
BAD = 7                         # bad sectors: never move, only a full row (or CHKDSK) gets rid of them
FILE_NAMES = ["SYS", "EXE", "DLL", "DOC", "IMG", "WAV"]
FILE_COL = [(70, 150, 255), (80, 225, 120), (185, 110, 255), (255, 205, 70), (255, 95, 165), (255, 145, 55)]
JUNK_COL = (128, 134, 152)
BAD_COL = (200, 40, 50)
CELL_COL = FILE_COL + [JUNK_COL, BAD_COL]
READ_COL, WRITE_COL = (255, 70, 70), (90, 255, 120)       # the defrag map's "reading" and "writing" colours

WHITE, GREY, DIM, FAINT = (255, 255, 255), (150, 156, 175), (90, 96, 115), (40, 44, 60)
GOLD, CYAN, RED, ORANGE, PINK, GREEN = (255, 215, 90), (110, 230, 255), (255, 80, 90), (255, 160, 60), \
    (255, 80, 220), (110, 255, 150)
PLAYER_COL = [(110, 230, 255), (255, 120, 200)]

# ticks per row by level (level 1 first); past the end it stays at the last
GRAVITY = [48, 42, 37, 32, 27, 23, 19, 15, 12, 10, 8, 7, 6, 5, 4, 4, 3, 3, 2, 2, 2, 1]
SPEEDS = ["FLOPPY", "3600 RPM", "4200 RPM", "5400 RPM", "7200 RPM", "10K RPM", "15K RPM", "SATA SSD", "NVME",
          "NVME GEN4", "NVME GEN5", "RAMDISK", "L3 CACHE", "L2 CACHE", "L1 CACHE", "REGISTERS"]
ROWS_PER_LEVEL = 10

DAS, ARR = 10, 2                # ticks before a held direction repeats, and between repeats
SOFT = 2                        # ticks per row while soft dropping
LOCK = 30                       # ticks on the ground before a fragment sets
LOCK_RESETS = 15                # moves and turns on the ground that restart that count
ARE = 6                         # ticks between one fragment setting and the next appearing
CLEAR_T = 22                    # a full row reads (red), then writes (green), then it's gone
SETTLE_EVERY = 2                # ticks per row while loose fragments drop
OC_TICKS = 12 * TICKS           # how long OVERCLOCK lasts

ROW_SCORE = [0, 100, 300, 600, 1000, 1500]
CONTIG_SCORE = 500              # a cleared row with one file across 2/3 of it (a whole row: x3)
ALLCLEAR_SCORE = 5000           # an empty drive after a clear
SEND = [0, 0, 1, 2, 3, 4]       # versus: junk rows sent for 1..5 rows at once (chains and CONTIGUOUS add more)

DIFF_SKILL = {"EASY": 0, "NORMAL": 1, "HARD": 2}


def speed_name(level):
    return SPEEDS[min(level - 1, len(SPEEDS) - 1)]


def gravity(level):
    return GRAVITY[max(0, min(level - 1, len(GRAVITY) - 1))]


def scale_rgb(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


def mix(a, b, k):
    return tuple(int(x + (y - x) * k) for x, y in zip(a, b))
