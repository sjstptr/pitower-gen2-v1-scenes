"""The five missions, laid out in code.

Each builder gets a Level and a Builder, draws the ground, scatters props, and schedules what turns up
where (troopers, hostages, crates, vehicles, arena fights, bosses). Ground runs at about y = 400; the
camera shows a little below and a lot above, so there's room for things to drop in from overhead.
"""
from .places import THEMES
from .enemies import BloatTank, Drone, Gunboat, Jet, Trooper, Truck, Turret
from .level import Level
from .vehicles import BigIron, Blower, Rackmount

MISSIONS = [
    {"name": "SOUTHBRIDGE JUNGLE", "theme": "jungle", "song": "m1", "brief": "THE BLOAT ARMY HAS DUG IN WHERE THE "
     "CHIPSET MEETS THE JUNGLE. PUNCH THROUGH TO THE BUS."},
    {"name": "THE FRONT SIDE BUS", "theme": "bus", "song": "m2", "brief": "THEY'VE HIJACKED THE BUS. GET ON IT, "
     "GET TO THE FRONT, STOP THE ENGINE."},
    {"name": "HEATSINK DESERT", "theme": "desert", "song": "m3", "brief": "ACROSS THE FINS, IN THE HEAT. "
     "SOMETHING BIG LIVES UNDER THE SAND."},
    {"name": "COOLANT COAST", "theme": "coast", "song": "m4", "brief": "TAKE THE DOCKS, THEN FLY THE COOLANT "
     "SEA TO THEIR FLAGSHIP."},
    {"name": "THE CPU", "theme": "cpu", "song": "m5", "brief": "THE GENERAL IS ON THE DIE. END THIS."},
]


class Builder:
    """Helpers for laying out a mission. Spawns are events: they happen when the camera gets near."""

    def __init__(self, L):
        self.L = L

    def gy(self, world, x, y=None):
        return y if y is not None else world.spawn_y(x)

    def trooper(self, x, kind="rifle", gag=None, y=None, facing=-1, at=None, **kw):
        def fn(w):
            w.add_enemy(Trooper(x, self.gy(w, x, y), kind, gag=gag, facing=facing, **kw))
        self.L.at(x - 60 if at is None else at, fn)

    def runner(self, at, kind="rifle", n=1, gap=26, side=1, y=None):
        """Troopers running in from the edge of the screen."""
        def fn(w):
            for i in range(n):
                x = (w.cam_x + w.vw + 16 + i * gap) if side > 0 else (w.cam_x - 16 - i * gap)
                t = Trooper(x, self.gy(w, x, y), kind, facing=-side, enter=-side * 0.9)
                w.add_enemy(t)
        self.L.at(at, fn)

    def para(self, at, xs, kind="rifle"):
        def fn(w):
            for i, dx in enumerate(xs):
                t = Trooper(w.cam_x + dx, w.cam_y - 30 - i * 14, kind, para=True)
                w.add_enemy(t)
            w.event("planes")
        self.L.at(at, fn)

    def hostage(self, x, gift, y=None, cage=False):
        from .actors import Hostage

        def fn(w):
            yy = self.gy(w, x, y)
            c = None
            if cage:
                c = w.level.block(x - 10, yy - 26, 20, 26, "cage", hp=8, score=100)
                w.level.rebucket()
            w.hostages.append(Hostage(x, yy, gift, caged=c))
        self.L.at(x - 80, fn)

    def vehicle(self, x, cls, y=None):
        def fn(w):
            v = cls(x, self.gy(w, x, y))
            v.on_ground = True
            w.vehicles.append(v)
        self.L.at(x - 90, fn)

    def item(self, x, kind, y=None):
        self.L.at(x - 60, lambda w: w.spawn_item(kind, x, self.gy(w, x, y) - 1, vy=0))

    def enemy(self, at, make):
        self.L.at(at, lambda w: w.add_enemy(make(w)))

    def hut(self, x, w_=40, h=48, troopers=2, item=None, kinds=("rifle", "grenadier")):
        """A DIP-chip stilt hut. Troopers come out of the door; shoot it down for what's inside."""
        L = self.L

        def release(world, n=troopers):
            for i in range(n):
                tx = x - w_ // 2 - 4 - i * 8
                t = Trooper(tx, self.gy(world, tx), kinds[i % len(kinds)], facing=-1)
                t.vy = -2.2 - i * 0.4
                t.vx = -0.4 - i * 0.2
                t.on_ground = False
                world.add_enemy(t)

        def place(world):
            gy = self.gy(world, x)
            b = world.level.block(x - w_ // 2, gy - h, w_, h, "hut", hp=30, score=500,
                                  data={"item": item, "then": lambda wd: release(wd, 1)})
            world.level.rebucket()
            world.later(40, lambda wd: b.alive and release(wd))
        L.at(x - 80, place)

    def jumper(self, at, n=1, kind="rifle", gap=30, y=None):
        """Troopers leaping up onto the train from beside the track, just ahead."""
        def fn(w):
            for i in range(n):
                x = w.cam_x + w.vw - 30 - i * gap
                g = self.gy(w, x, y)
                t = Trooper(x, g + 40, kind, facing=-1)
                t.vy = -5.6
                t.on_ground = False
                w.add_enemy(t)
                w.fx.smoke(x, g + 6, 2)
            w.event("hop", x=w.cam_x + w.vw)
        self.L.at(at, fn)

    def lock(self, at, right, waves, gap=50, on_clear=None):
        self.L.at(at, lambda w: w.lock_arena(right, waves, gap, on_clear))

    def boss(self, at, right, make, on_clear=None):
        def fn(w):
            def start(world):
                b = make(world)
                b.arena = right
                world.boss = b
                world.add_enemy(b)
                world.event("boss", name=b.name)
            w.lock_arena(right, [start], gap=0, on_clear=on_clear)
        self.L.at(at, fn)


def wave_runners(kind="rifle", n=3, side=1, gap=24):
    def w(world):
        for i in range(n):
            x = (world.cam_x + world.vw + 14 + i * gap) if side > 0 else (world.cam_x - 14 - i * gap)
            g = world.spawn_y(x)
            world.add_enemy(Trooper(x, g, kind, facing=-side, enter=-side * 0.9))
    return w


def wave_mixed(kinds, side=1, gap=22):
    def w(world):
        for i, k in enumerate(kinds):
            s = side if side else (1 if i % 2 == 0 else -1)
            x = (world.cam_x + world.vw + 14 + i * gap) if s > 0 else (world.cam_x - 14 - i * gap)
            g = world.spawn_y(x)
            world.add_enemy(Trooper(x, g, k, facing=-s, enter=-s * 0.9))
    return w


def wave_para(xs, kind="rifle"):
    def w(world):
        for i, dx in enumerate(xs):
            world.add_enemy(Trooper(world.cam_x + dx, world.cam_y - 20 - i * 16, kind, para=True))
        world.event("planes")
    return w


def wave_truck(squad=4, kinds=("rifle", "rifle", "grenadier", "wrench")):
    def w(world):
        x = world.cam_x + world.vw + 40
        world.add_enemy(Truck(x, world.spawn_y(x), world.cam_x + world.vw - 40, squad, kinds))
        world.event("engine")
    return w


def wave_tank(dx=40):
    def w(world):
        x = world.cam_x + world.vw + dx
        world.add_enemy(BloatTank(x, world.spawn_y(x), stop=world.cam_x + world.vw - 30))
        world.event("engine")
    return w


def wave_drones(n=3):
    def w(world):
        for i in range(n):
            world.add_enemy(Drone(world.cam_x + world.vw + 20 + i * 30, world.cam_y + 70 + (i % 2) * 30, i * 1.3))
    return w


# ================================================================ mission 1
def mission1(L, b):
    from .bosses import Gunship, Juggernaut
    L.start = (40, 400)
    L.ground([(-60, 400), (250, 400), (300, 392), (330, 388), (520, 388), (560, 396), (640, 404), (760, 404),
              (800, 396), (980, 396), (1020, 404), (1160, 404), (1190, 400), (1700, 400), (1760, 402), (1900, 402),
              (1940, 394), (2060, 394), (2100, 404), (2700, 404), (2740, 420), (2860, 420), (2900, 404),
              (3720, 404)])
    L.end = 3700
    L.bottom = 470
    # ---- the clearing: a campfire card game, a hostage and the first crate
    for x, h, v in ((50, 96, 1), (176, 120, 2), (300, 84, 3), (470, 110, 4), (620, 130, 5)):
        L.prop(x, 400 if x < 290 else 388 if x < 540 else 404, "palm", h=h, v=v)
    L.prop(250, 400, "temple", w=120, h=96, v=1)
    for x in (110, 360, 700):
        L.prop(x, 404 if x > 600 else 400 if x < 290 else 388, "fern", front=True, v=x)
    L.prop(150, 400, "rock", v=1)
    L.prop(420, 388, "fire")
    b.trooper(404, gag="cards", facing=1)
    b.trooper(436, gag="cards", facing=-1)
    b.trooper(470, gag="nap")
    b.hostage(336, "M")
    L.at(470, lambda w: w.level.block(492, 370, 18, 18, "crate", hp=4, data={"item": "bombs"}) and w.level.rebucket())
    b.runner(620, "rifle", 2)
    # ---- branches and a sniper's perch
    L.platform(650, 730, 354, "branch")
    L.platform(770, 860, 330, "branch")
    L.platform(860, 920, 360, "bar")
    for x, h, v in ((760, 150, 6), (890, 100, 7), (1080, 120, 8)):
        L.prop(x, 404 if x < 790 else 396, "palm", h=h, v=v)
    b.trooper(700, "rifle", y=354)
    b.trooper(815, "sniper", y=330)
    b.trooper(760, "grenadier")
    b.runner(860, "rifle", 2)
    L.block(930, 380, 26, 16, "sandbag", hp=10, score=100)
    b.enemy(900, lambda w: Turret(964, 396))
    b.trooper(1000, "rifle", gag="read", facing=-1)
    b.hostage(1060, "bombs")
    b.trooper(1110, "wrench")
    b.runner(1120, "wrench", 1)
    # ---- the village of chip huts
    L.prop(1180, 404, "sign", v=1)
    b.hut(1240, item="coin")
    b.hut(1340, item="T", kinds=("rifle", "wrench"))
    b.hostage(1404, "P", cage=True)
    b.hut(1470, item="chip", troopers=3)
    b.trooper(1520, "rifle", gag="fire")
    L.prop(1540, 400, "fire")
    b.trooper(1560, "rifle", gag="sit", facing=-1)
    for x, h, v in ((1290, 140, 9), (1420, 110, 10), (1600, 130, 11)):
        L.prop(x, 400, "palm", h=h, v=v)
    b.lock(1640, 1700, [wave_runners("rifle", 3), wave_truck(), wave_para((60, 120, 180)),
                        wave_mixed(("wrench", "rifle", "grenadier"), side=0)])
    # ---- BIG IRON, waiting by the path
    b.hostage(1740, "fix")
    b.vehicle(1790, BigIron)
    L.prop(1730, 402, "fern", front=True, v=3)
    for x, h, v in ((1840, 120, 12), (1990, 150, 13), (2160, 100, 14)):
        L.prop(x, 402 if x < 1930 else 394 if x < 2080 else 404, "palm", h=h, v=v)
    b.enemy(1880, lambda w: BloatTank(w.cam_x + w.vw + 30, 402, stop=1990))
    b.trooper(1960, "bazooka", y=394)
    b.trooper(2000, "rifle", y=394)
    L.block(2040, 364, 30, 30, "stone")
    b.trooper(2055, "bazooka", y=364)
    b.runner(2080, "rifle", 3)
    b.enemy(2100, lambda w: Drone(w.cam_x + w.vw + 20, w.cam_y + 80, 0))
    b.enemy(2120, lambda w: Drone(w.cam_x + w.vw + 50, w.cam_y + 110, 1.5))
    b.hostage(2200, "chip")
    b.enemy(2220, lambda w: BloatTank(w.cam_x + w.vw + 30, 404, stop=2330))
    b.runner(2260, "shield", 1)
    b.runner(2290, "rifle", 2)
    b.trooper(2330, "officer", drop="bombs")
    # ---- the gunship
    L.prop(2440, 404, "temple", w=140, h=110, v=2)
    b.boss(2420, 2600, lambda w: Gunship(w, mid=True))
    # ---- the ravine and the temple steps
    L.platform(2700, 2900, 400, "branch")
    L.prop(2760, 420, "rock", v=2)
    L.prop(2840, 420, "rock", v=3)
    b.trooper(2790, "rifle", y=400)
    b.trooper(2830, "grenadier", y=400)
    b.runner(2750, "wrench", 2)
    L.block(2980, 380, 40, 24, "stone")
    L.block(3020, 356, 40, 48, "stone")
    L.block(3060, 332, 40, 72, "stone")
    b.trooper(3035, "shield", y=356)
    b.trooper(3075, "rifle", y=332)
    b.trooper(3080, "sniper", y=332)
    b.hostage(3140, "S")
    b.enemy(3150, lambda w: Drone(w.cam_x + w.vw + 20, w.cam_y + 90, 2.0))
    b.runner(3180, "rifle", 2)
    b.trooper(3220, "officer", drop="bombs")
    for x, h, v in ((3120, 150, 15), (3260, 120, 16), (3400, 140, 17)):
        L.prop(x, 404, "palm", h=h, v=v)
    b.hostage(3300, "bombs")
    # ---- the P.S.U. JUGGERNAUT
    b.boss(3460, 3700, lambda w: Juggernaut(w))


# ================================================================ mission 2
def wave_jumpers(n=3, kind="rifle"):
    def w(world):
        for i in range(n):
            x = world.cam_x + world.vw - 24 - i * 34
            g = world.spawn_y(x)
            t = Trooper(x, g + 40, kind if i % 2 == 0 else "grenadier", facing=-1)
            t.vy = -5.6 - i * 0.2
            t.on_ground = False
            world.add_enemy(t)
        world.event("hop", x=world.cam_x + world.vw)
    return w


def mission2(L, b):
    """The front side bus: a train of sixteen cars, from the caboose up to the locomotive."""
    from .bosses import Oscillator, ParityChecker
    th = L.theme
    D = th.deck
    spec = [("caboose", 200), ("flat", 220), ("box", 200), ("flat", 240), ("gondola", 200), ("tank", 180),
            ("flat", 250), ("box", 200), ("flat", 240), ("gun", 230), ("flat", 240), ("box", 200),
            ("gondola", 200), ("tank", 180), ("flat", 240), ("gun", 250)]
    cars = []
    x = -60
    for kind, ln in spec:
        cars.append((x, x + ln, kind))
        x += ln + 14
    th.cars = cars
    for c0, c1, kind in cars:
        L.prop(c0 + 34, D + 22, "bogie")
        L.prop(c1 - 34, D + 22, "bogie")
    L.ground([(cars[0][0], D), (cars[-1][1], D)])
    L.start = (40, D)
    L.bottom = D + 70
    L.end = cars[-1][1] - 10
    th.tunnels = [(cars[6][0] - 40, cars[8][1]), (cars[12][0], cars[14][1] - 60)]

    def car(i):
        return cars[i][0], cars[i][1]

    # 0: the caboose
    c0, c1 = car(0)
    L.block(c0 + 70, D - 34, 64, 34, "cabin")
    b.trooper(c0 + 160, "rifle", gag="chat", facing=1)
    b.trooper(c0 + 180, "rifle", gag="chat", facing=-1)
    # 1: a flatcar behind sandbags
    c0, c1 = car(1)
    L.block(c0 + 60, D - 14, 26, 14, "sandbag", hp=10, score=100)
    L.block(c0 + 150, D - 14, 26, 14, "sandbag", hp=10, score=100)
    b.trooper(c0 + 100, "rifle")
    b.trooper(c0 + 190, "grenadier")
    b.hostage(c0 + 128, "M")
    b.enemy(c0 + 20, lambda w: Drone(w.cam_x + w.vw + 20, w.cam_y + 90, 0))
    # 2: a boxcar to climb, troopers on the roof
    c0, c1 = car(2)
    L.block(c0 + 20, D - 30, c1 - c0 - 40, 30, "boxcar")
    b.trooper(c0 + 70, "rifle", y=D - 30)
    b.trooper(c0 + 140, "sniper", y=D - 30)
    b.jumper(c0 + 60, 2)
    # 3: RACKMOUNT on its flatbed
    c0, c1 = car(3)
    b.hostage(c0 + 40, "bombs")
    b.vehicle(c0 + 130, Rackmount)
    L.block(c0 + 196, D - 16, 16, 16, "crate", hp=4, data={"item": "chip"})
    b.runner(c0 + 120, "rifle", 2)
    b.para(c0 + 180, (80, 150, 200))
    # 4: a gondola of barrels
    c0, c1 = car(4)
    for k, dx in enumerate((30, 46, 120, 136)):
        L.block(c0 + dx, D - 16, 12, 16, "barrel", hp=3, score=50)
    b.trooper(c0 + 70, "grenadier")
    b.trooper(c0 + 90, "rifle")
    b.trooper(c0 + 160, "shield")
    b.enemy(c0 + 40, lambda w: Drone(w.cam_x + w.vw + 20, w.cam_y + 70, 1.0))
    b.enemy(c0 + 60, lambda w: Drone(w.cam_x + w.vw + 40, w.cam_y + 110, 2.0))
    # 5: a tanker
    c0, c1 = car(5)
    L.block(c0 + 14, D - 26, c1 - c0 - 28, 26, "tanker")
    b.trooper(c0 + 90, "bazooka", y=D - 26)
    b.jumper(c0 + 40, 2, "wrench")
    b.hostage(c1 - 10, "S")
    # 6: into the first tunnel: a tank on a flatcar, then a fight
    c0, c1 = car(6)
    b.enemy(c0 - 40, lambda w, x=c0 + 170: BloatTank(x, D, stop=x))
    b.trooper(c0 + 60, "rifle")
    b.lock(c0 + 120, c1 + 6, [wave_jumpers(3), wave_runners("rifle", 3), wave_jumpers(2, "wrench"),
                              wave_mixed(("shield", "rifle", "grenadier"))])
    # 7: a boxcar with a gun nest on top
    c0, c1 = car(7)
    L.block(c0 + 20, D - 30, c1 - c0 - 40, 30, "boxcar")
    b.enemy(c0 - 20, lambda w, x=c0 + 120: Turret(x, D - 30))
    b.trooper(c0 + 60, "rifle", y=D - 30)
    # 8: hostages and barrels
    c0, c1 = car(8)
    b.hostage(c0 + 50, "P", cage=True)
    b.hostage(c0 + 130, "fix")
    L.block(c0 + 90, D - 16, 12, 16, "barrel", hp=3, score=50)
    L.block(c0 + 180, D - 16, 12, 16, "barrel", hp=3, score=50)
    b.trooper(c0 + 100, "rifle")
    b.trooper(c0 + 200, "officer", drop="bombs")
    b.runner(c0 + 150, "wrench", 2)
    # 9: the PARITY CHECKER
    c0, c1 = car(9)
    b.boss(c0 + 40, c1 + 6, lambda w: ParityChecker(w))
    # 10: out of the tunnel: paratroopers, drones
    c0, c1 = car(10)
    b.para(c0 + 20, (60, 120, 170, 210))
    b.enemy(c0 + 80, lambda w: Drone(w.cam_x + w.vw + 20, w.cam_y + 80, 0.5))
    b.trooper(c0 + 100, "rifle")
    b.trooper(c0 + 160, "grenadier")
    b.hostage(c0 + 190, "chip")
    b.runner(c0 + 200, "rifle", 3)
    # 11: a boxcar
    c0, c1 = car(11)
    L.block(c0 + 20, D - 30, c1 - c0 - 40, 30, "boxcar")
    b.trooper(c0 + 50, "bazooka", y=D - 30)
    b.trooper(c0 + 150, "rifle", y=D - 30)
    b.jumper(c0 + 80, 2)
    # 12: barrels everywhere, into the second tunnel
    c0, c1 = car(12)
    for dx in (24, 36, 100, 112, 124, 170):
        L.block(c0 + dx, D - 16, 12, 16, "barrel", hp=3, score=50)
    b.trooper(c0 + 70, "shield")
    b.trooper(c0 + 150, "rifle")
    b.trooper(c0 + 190, "grenadier")
    # 13: a tanker, last weapon crate
    c0, c1 = car(13)
    L.block(c0 + 14, D - 26, c1 - c0 - 28, 26, "tanker")
    L.block(c0 + 80, D - 44, 18, 18, "crate", hp=4, data={"item": "T"})
    b.jumper(c0 + 50, 3)
    # 14: the last flatcar before the engine
    c0, c1 = car(14)
    b.hostage(c0 + 60, "bombs")
    b.hostage(c0 + 120, "Z")
    b.lock(c0 + 100, c1 + 6, [wave_jumpers(3), wave_runners("wrench", 2), wave_jumpers(3, "rifle"),
                              wave_drones(3)])
    # 15: THE OSCILLATOR
    c0, c1 = car(15)
    b.boss(c0 - 40, c1 - 10, lambda w: Oscillator(w))


# ================================================================ mission 3
def mission3(L, b):
    """The heatsink desert: dunes of paste between giant fins; a tank; a walker; something underneath."""
    from .bosses2 import FinWalker, Sandworm
    L.start = (40, 400)
    L.ground([(-60, 400), (180, 400), (230, 392), (300, 388), (360, 394), (420, 404), (620, 404), (680, 396),
              (780, 396), (840, 404), (1180, 404), (1240, 396), (1340, 396), (1400, 404), (1800, 404),
              (1860, 396), (1960, 390), (2060, 396), (2120, 404), (2500, 404), (2560, 398), (2700, 398),
              (2760, 404), (3420, 404)])
    L.end = 3400
    L.bottom = 470
    for x, kind, v in ((60, "fan", 1), (150, "rock", 1), (270, "bones", 1), (520, "pipe", 1), (700, "rock", 2),
                       (900, "fan", 2), (1080, "spike", 1), (1100, "spike", 2), (1300, "bones", 2), (1520, "pipe", 2),
                       (1700, "rock", 3), (1990, "fan", 3), (2200, "spike", 3), (2230, "spike", 4),
                       (2420, "bones", 3), (2640, "pipe", 3), (2900, "rock", 4), (3050, "spike", 5),
                       (3100, "bones", 4), (3250, "fan", 4)):
        gy = None
        for f in L.floors:
            if f.x0 <= x <= f.x1:
                gy = f.y_at(x)
        L.prop(x, gy or 404, kind, v=v, h=30 + v * 8, w=50 + v * 6)
    # ---- the outpost: troopers baking in the sun
    b.trooper(200, gag="sit", facing=1)
    b.trooper(232, gag="nap")
    b.trooper(330, "rifle", gag="read", facing=-1)
    L.block(360, 370, 30, 24, "fin")
    b.trooper(375, "sniper", y=370)
    b.hostage(270, "S")
    b.runner(430, "rifle", 2)
    L.block(470, 386, 18, 18, "crate", hp=4, data={"item": "bombs"})
    b.trooper(540, "grenadier")
    b.enemy(500, lambda w: Drone(w.cam_x + w.vw + 20, w.cam_y + 90, 0.5))
    # ---- BIG IRON, half buried
    b.hostage(610, "fix")
    b.vehicle(680, BigIron)
    b.enemy(760, lambda w: BloatTank(w.cam_x + w.vw + 30, 404, stop=900))
    b.trooper(800, "bazooka")
    L.block(860, 380, 26, 24, "fin")
    b.trooper(873, "bazooka", y=380)
    b.runner(900, "rifle", 3)
    b.para(960, (60, 130, 190))
    L.block(1000, 390, 26, 14, "sandbag", hp=10, score=100)
    b.enemy(980, lambda w: Turret(1040, 404))
    b.hostage(1120, "chip")
    b.lock(1180, 1260, [wave_truck(), wave_tank(), wave_mixed(("bazooka", "rifle", "grenadier")),
                        wave_drones(2)])
    b.trooper(1300, "officer", drop="bombs", y=396)
    b.hostage(1360, "M", cage=True)
    b.runner(1380, "wrench", 2)
    # ---- the FIN WALKER
    b.boss(1480, 1680, lambda w: FinWalker(w))
    # ---- the fin canyons
    L.block(1760, 374, 40, 30, "fin")
    L.block(1800, 350, 40, 54, "fin")
    L.platform(1840, 1900, 350, "fin")
    b.trooper(1780, "rifle", y=374)
    b.trooper(1820, "sniper", y=350)
    b.trooper(1880, "grenadier", y=350)
    b.hostage(1930, "P")
    b.runner(1950, "rifle", 2)
    b.enemy(1970, lambda w: BloatTank(w.cam_x + w.vw + 30, 396, stop=2080))
    L.platform(2060, 2140, 360, "fin")
    L.platform(2160, 2240, 336, "fin")
    b.trooper(2100, "bazooka", y=360)
    b.trooper(2200, "sniper", y=336)
    b.enemy(2120, lambda w: Drone(w.cam_x + w.vw + 20, w.cam_y + 80, 0))
    b.enemy(2140, lambda w: Drone(w.cam_x + w.vw + 50, w.cam_y + 110, 1.4))
    b.hostage(2260, "bombs")
    for dx in (0, 14, 70):
        L.block(2300 + dx, 388, 12, 16, "barrel", hp=3, score=50)
    b.trooper(2330, "rifle")
    b.trooper(2350, "shield")
    b.runner(2380, "rifle", 2)
    b.para(2420, (50, 110, 170, 200))
    b.hostage(2470, "Z", cage=True)
    b.lock(2520, 2620, [wave_tank(), wave_runners("wrench", 3), wave_truck(5), wave_mixed(("shield", "rifle",
                                                                                            "bazooka"), side=0)])
    b.trooper(2680, "officer", drop="bombs", y=398)
    b.hostage(2760, "fix")
    L.block(2820, 380, 30, 24, "fin")
    b.trooper(2835, "bazooka", y=380)
    b.runner(2860, "rifle", 2)
    b.hostage(2940, "bombs")
    # ---- the SATA SANDWORM
    b.boss(2980, 3400, lambda w: Sandworm(w))


# ================================================================ mission 4
def wave_jets(ys, gap=34):
    def w(world):
        for i, y in enumerate(ys):
            world.add_enemy(Jet(world.cam_x + world.vw + 30 + i * gap, world.cam_y + y, i * 1.1))
        world.event("planes")
    return w


def wave_boats(stops=(170,)):
    def w(world):
        for i, st in enumerate(stops):
            world.add_enemy(Gunboat(world.cam_x + world.vw + 40 + i * 60, world.level.water, st, rel=True))
        world.event("engine")
    return w


def mission4(L, b):
    """The coolant coast: the docks, the sub at the end of the quay, then the BLOWERs over open water to
    the flagship."""
    from .bosses2 import DimmShip, ThermalSub
    th = L.theme
    W = th.SEA
    L.water = W
    Q = 392
    L.start = (40, Q)
    quays = [(-60, 300), (380, 640), (730, 980), (1060, 1400)]
    for a, z in quays:
        L.ground([(a, Q), (z, Q)])
    for (a, z), (a2, _) in zip(quays, quays[1:]):
        L.platform(z - 4, a2 + 4, Q, "pier")
    end_q = quays[-1][1]
    th.open_from = end_q + 140
    L.bottom = 470
    sea_end = end_q + 2400
    L.end = sea_end
    for x in range(0, end_q, 46):
        if any(a + 4 < x < z - 4 for a, z in quays):
            L.prop(x, Q, "bollard", v=1)
    # ---- the docks
    L.block(120, Q - 18, 40, 18, "container", data={"col": (40, 120, 70)})
    L.block(126, Q - 36, 30, 18, "container", data={"col": (170, 60, 60)})
    b.trooper(140, "rifle", y=Q - 36)
    b.trooper(200, "rifle", gag="chat", facing=1)
    b.trooper(226, "rifle", gag="chat", facing=-1)
    b.hostage(90, "M")
    b.enemy(260, lambda w: Gunboat(w.cam_x + w.vw + 40, W, 340))
    b.runner(300, "rifle", 2)
    L.block(420, Q - 18, 60, 18, "container", data={"col": (50, 90, 170)})
    L.block(440, Q - 36, 40, 18, "container", data={"col": (40, 120, 70)})
    b.trooper(460, "bazooka", y=Q - 36)
    b.trooper(520, "grenadier")
    L.block(560, Q - 16, 18, 16, "crate", hp=4, data={"item": "bombs"})
    b.hostage(600, "chip")
    b.enemy(560, lambda w: Drone(w.cam_x + w.vw + 20, w.cam_y + 100, 0))
    b.enemy(620, lambda w: Gunboat(w.cam_x + w.vw + 40, W, 690))
    b.runner(650, "wrench", 2)
    L.block(760, Q - 18, 26, 18, "sandbag", hp=10, score=100)
    b.enemy(740, lambda w: Turret(800, Q))
    b.trooper(860, "shield")
    b.trooper(900, "rifle")
    b.hostage(940, "S", cage=True)
    b.para(880, (60, 120, 180))
    b.lock(960, 1000, [wave_runners("rifle", 3), wave_boats((150,)), wave_mixed(("wrench", "grenadier", "rifle")),
                       wave_drones(3)])
    L.block(1100, Q - 18, 50, 18, "container", data={"col": (170, 60, 60)})
    L.block(1110, Q - 36, 30, 18, "container", data={"col": (50, 90, 170)})
    b.trooper(1125, "sniper", y=Q - 36)
    b.trooper(1180, "officer", drop="bombs")
    b.hostage(1220, "fix")
    b.runner(1240, "rifle", 2)

    # ---- the THERMAL SUB, then up and away
    def take_off(w):
        for i in range(2):
            v = Blower(end_q - 30 - i * 40, Q - 4)
            w.vehicles.append(v)
        w.ride_cls = Blower
        w.fly_at = 0.5
        w.event("engine")
    b.boss(end_q - 100, end_q + 130, lambda w: ThermalSub(w), on_clear=take_off)
    # ---- open water
    x0 = end_q + 200
    b.lock(x0, x0 + 300, [wave_jets((60, 120, 180)), wave_drones(3), wave_jets((90, 150))], gap=60)
    b.enemy(x0 + 300, lambda w: Gunboat(w.cam_x + w.vw + 40, W, 180, rel=True))
    b.enemy(x0 + 420, lambda w: Jet(w.cam_x + w.vw + 30, w.cam_y + 80))
    b.enemy(x0 + 460, lambda w: Jet(w.cam_x + w.vw + 30, w.cam_y + 160, 2.0))
    for i, rx in enumerate((x0 + 560, x0 + 1100)):      # gun platforms standing in the sea
        L.block(rx - 20, 360, 40, 120, "quay")
        b.enemy(rx - 120, lambda w, x=rx: Turret(x, 360))
        L.prop(rx, 360, "buoy", front=True, v=i)
    b.enemy(x0 + 620, lambda w: Drone(w.cam_x + w.vw + 20, w.cam_y + 70, 0.4))
    b.enemy(x0 + 640, lambda w: Drone(w.cam_x + w.vw + 40, w.cam_y + 150, 1.9))
    b.lock(x0 + 800, x0 + 1000, [wave_boats((120, 190)), wave_jets((70, 110, 150, 190), 26), wave_drones(4)],
           gap=60)
    b.enemy(x0 + 1200, lambda w: Jet(w.cam_x + w.vw + 30, w.cam_y + 60))
    b.enemy(x0 + 1220, lambda w: Jet(w.cam_x + w.vw + 30, w.cam_y + 130, 1.0))
    b.enemy(x0 + 1240, lambda w: Jet(w.cam_x + w.vw + 30, w.cam_y + 200, 2.0))
    b.enemy(x0 + 1400, lambda w: Gunboat(w.cam_x + w.vw + 40, W, 160, rel=True))
    b.enemy(x0 + 1500, lambda w: Drone(w.cam_x + w.vw + 20, w.cam_y + 90, 0.4))
    b.lock(x0 + 1600, x0 + 1800, [wave_jets((60, 100, 140, 180, 220), 22), wave_boats((130, 200)),
                                  wave_jets((90, 170))], gap=60)
    # ---- the S.S. DIMM
    b.boss(sea_end - 260, sea_end, lambda w: DimmShip(w))


# ================================================================ mission 5
def mission5(L, b):
    """The CPU: across the die to the General. RACKMOUNT for the cache towers, BIG IRON for the bus."""
    from .bosses2 import BlueScreen
    L.start = (40, 400)
    L.ground([(-60, 400), (300, 400), (340, 392), (520, 392), (560, 400), (1500, 400), (1540, 392), (1700, 392),
              (1740, 400), (3320, 400)])
    L.end = 3300
    L.bottom = 470
    for x in range(30, 3300, 110):
        L.prop(x, 400 if not 340 <= x <= 520 else 392, "pillar", h=60 + (x * 7) % 50, v=(x // 110) % 4)
    for x in (400, 1300, 2300):
        L.prop(x, 380, "core", v=1)
    # ---- the pins
    b.trooper(150, "rifle", gag="cards", facing=1)
    b.trooper(176, "rifle", gag="cards", facing=-1)
    b.hostage(110, "Z")
    b.trooper(260, "grenadier")
    b.enemy(240, lambda w: Turret(330, 392))
    L.block(310, 378, 26, 14, "sandbag", hp=10, score=100)
    b.runner(360, "rifle", 2)
    b.hostage(420, "bombs")
    b.trooper(470, "shield", y=392)
    # ---- RACKMOUNT, and the cache towers
    b.vehicle(560, Rackmount)
    b.hostage(520, "fix", y=392)
    L.block(640, 360, 40, 40, "die")
    L.block(680, 320, 40, 80, "die")
    L.block(720, 350, 60, 50, "die")
    b.trooper(660, "rifle", y=360)
    b.trooper(700, "sniper", y=320)
    b.trooper(760, "bazooka", y=350)
    b.jumper(700, 2)
    b.enemy(720, lambda w: Drone(w.cam_x + w.vw + 20, w.cam_y + 80, 0))
    L.platform(840, 920, 340, "bus")
    L.platform(940, 1020, 316, "bus")
    b.trooper(880, "rifle", y=340)
    b.trooper(980, "sniper", y=316)
    b.hostage(1000, "P", y=316)
    b.para(900, (50, 120, 190))
    b.runner(1000, "wrench", 2)
    L.block(1080, 376, 18, 24, "barrel", hp=3, score=50)
    L.block(1100, 376, 18, 24, "barrel", hp=3, score=50)
    b.trooper(1120, "rifle")
    b.trooper(1140, "grenadier")
    b.lock(1200, 1300, [wave_jumpers(3), wave_para((60, 120, 180)), wave_mixed(("shield", "rifle", "bazooka")),
                        wave_jumpers(3, "wrench"), wave_drones(3)])
    L.block(1316, 372, 26, 28, "die")
    L.block(1342, 344, 48, 56, "die")
    b.trooper(1366, "bazooka", y=344)
    b.hostage(1420, "chip")
    b.runner(1450, "rifle", 3)
    # ---- BIG IRON, and the bus
    b.vehicle(1560, BigIron, y=392)
    b.hostage(1620, "S", y=392)
    b.enemy(1600, lambda w: BloatTank(w.cam_x + w.vw + 30, 400, stop=1800))
    b.trooper(1700, "bazooka", y=392)
    b.runner(1760, "rifle", 3)
    b.enemy(1820, lambda w: Turret(1900, 400))
    L.block(1880, 386, 26, 14, "sandbag", hp=10, score=100)
    b.enemy(1880, lambda w: Drone(w.cam_x + w.vw + 20, w.cam_y + 80, 1.0))
    b.hostage(1960, "M", cage=True)
    b.enemy(2000, lambda w: BloatTank(w.cam_x + w.vw + 30, 400, stop=2160))
    b.trooper(2040, "officer", drop="bombs")
    b.para(2080, (60, 110, 160, 210))
    L.platform(2120, 2200, 352, "bus")
    b.trooper(2160, "sniper", y=352)
    b.hostage(2240, "bombs")
    b.lock(2300, 2400, [wave_tank(), wave_truck(5), wave_runners("wrench", 3), wave_tank(60),
                        wave_mixed(("bazooka", "shield", "rifle", "grenadier"), side=0), wave_drones(4)])
    b.hostage(2460, "fix")
    b.runner(2500, "rifle", 3)
    L.block(2560, 370, 30, 30, "die")
    b.trooper(2575, "bazooka", y=370)
    b.enemy(2580, lambda w: BloatTank(w.cam_x + w.vw + 30, 400, stop=2700))
    b.hostage(2700, "1up")
    b.hostage(2760, "T")
    b.hostage(2800, "bombs")
    # ---- GENERAL PROTECTION FAULT
    b.boss(2900, 3300, lambda w: BlueScreen(w))


BUILDERS = [mission1, mission2, mission3, mission4, mission5]


def build(i, world):
    m = MISSIONS[i]
    theme = THEMES.get(m["theme"], THEMES["jungle"])()
    L = Level(theme)
    b = Builder(L)
    (BUILDERS[i] if i < len(BUILDERS) else BUILDERS[0])(L, b)
    L.finish()
    return L


VEHICLE_TYPES = (BigIron, Rackmount, Blower)
