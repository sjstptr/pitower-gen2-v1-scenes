"""Room scripts: what comes through which door, and when, for each kind of room; and the door choices.

A room's plan is a list of (tick, action, args). Actions:
  pack    side, type, count      a stream of enemies through one door
  rush    count                  forklings through every door at once ("HERE THEY COME!")
  pop     count                  pop-up ads open on the floor
  thief   side                   a key thief makes a run for it
  pod     -                      a weapon pod drops in
  power   -                      a power-up drops in
"""
from .const import OPP, SIDES, rng

# Kinds of room. The door you pick shows the kind on a plate next to it.
KINDS = {
    "FIGHT": {"label": "FIGHT", "col": (235, 235, 245), "spawn": 1.0, "prize_every": 330, "score": 1},
    "PRIZES": {"label": "PRIZES", "col": (255, 210, 70), "spawn": 1.1, "prize_every": 110, "score": 1},
    "WEAPONS": {"label": "WEAPONS", "col": (110, 230, 255), "spawn": 1.1, "prize_every": 380, "score": 1},
    "DANGER": {"label": "DANGER X2", "col": (255, 70, 80), "spawn": 1.55, "prize_every": 260, "score": 2},
    "VAULT": {"label": "VAULT", "col": (255, 215, 60), "spawn": 0.0, "prize_every": 20, "score": 1},
    "BOSS": {"label": "BOSS", "col": (255, 60, 60), "spawn": 0.0, "prize_every": 0, "score": 1},
}
VAULT_KEYS = 3

# Which specials each round can send (forklings always come).
UNLOCK = [
    ["forkbomb", "bouncer", "cambot"],
    ["forkbomb", "bouncer", "cambot", "roadie", "sign", "snake"],
    ["forkbomb", "bouncer", "cambot", "roadie", "sign", "snake", "popup"],
    ["forkbomb", "bouncer", "cambot", "roadie", "sign", "snake", "popup"],
]
WEIGHT = {"forkbomb": 3, "bouncer": 2.5, "cambot": 2.5, "roadie": 2, "sign": 2, "snake": 1.2, "popup": 1.3}


def _weighted(pool):
    tot = sum(WEIGHT[k] for k in pool)
    x = rng.uniform(0, tot)
    for k in pool:
        x -= WEIGHT[k]
        if x <= 0:
            return k
    return pool[-1]


def plan(rnd, idx, kind, spawn_scale=1.0, loop=0):
    """The script for room `idx` (0-based) of round `rnd`."""
    ev = []
    if kind == "VAULT":
        for t in range(90, 22 * 60, 360):
            ev.append((t, "pack", (rng.choice(SIDES), "fork", 4 + rnd)))
        return ev
    k = KINDS[kind]["spawn"] * spawn_scale * (1 + 0.3 * loop)
    r = min(3, rnd + (1 if kind == "DANGER" else 0))
    if rnd == 0:            # the first round eases you in, room by room
        pool = UNLOCK[0][:1 + idx]
    else:
        pool = UNLOCK[r]
    pack = lambda: max(3, int((rng.randint(6, 10) + 1.5 * rnd + idx * 0.5) * k ** 0.5 + 0.5))
    specials = lambda: max(1, int((1 + rnd * 0.4 + idx * 0.2) * k * rng.uniform(0.7, 1.3) + 0.5))
    sides = list(SIDES)
    rng.shuffle(sides)
    ev.append((60, "pack", (sides[0], "fork", pack())))
    ev.append((90, "pack", (sides[1], "fork", pack())))
    t = 60 * 3.2
    end = 60 * (30 + 2 * min(rnd, 2))
    mid_done = False
    while t < end:
        if not mid_done and t > end * 0.5:
            mid_done = True
            a, b = rng.sample(SIDES, 2)
            ev.append((int(t), "pack", (a, _weighted(pool), specials())))
            ev.append((int(t) + 30, "pack", (b, _weighted(pool), specials())))
            ev.append((int(t) + 60, "pack", (rng.choice(SIDES), "fork", pack())))
        elif rng.random() < 0.55:
            ev.append((int(t), "pack", (rng.choice(SIDES), "fork", pack())))
            if rng.random() < 0.35 * k:
                ev.append((int(t) + 20, "pack", (rng.choice(SIDES), "fork", pack())))
        else:
            et = _weighted(pool)
            if et == "popup":
                ev.append((int(t), "pop", (1 + (rnd >= 3 and rng.random() < 0.5),)))
            else:
                n = specials() if et != "snake" else 1
                ev.append((int(t), "pack", (rng.choice(SIDES), et, n)))
        t += rng.uniform(2.1, 3.2) * 60 / k ** 0.6
    ev.append((int(end) + 30, "rush", (max(4, int((5 + 1.5 * rnd + idx) * k ** 0.5)),)))
    if rnd > 0 or idx > 0:
        et = _weighted(pool)
        if et == "popup":                   # pop-ups appear on the floor; they don't walk in through a door
            ev.append((int(end) + 90, "pop", (1,)))
        else:
            ev.append((int(end) + 90, "pack", (rng.choice(SIDES), et, specials() if et != "snake" else 1)))
    # a key thief makes a break for it in some rooms (always in DANGER rooms)
    if kind == "DANGER" or rng.random() < 0.45:
        ev.append((rng.randint(6, 20) * 60, "thief", (rng.choice(SIDES),)))
    if kind == "DANGER" and rng.random() < 0.5:
        ev.append((rng.randint(22, 28) * 60, "thief", (rng.choice(SIDES),)))
    if kind == "WEAPONS":
        ev.append((40, "pod", ()))
        ev.append((100, "pod", ()))
        for t in range(14 * 60, int(end), 12 * 60):
            ev.append((t, "pod", ()))
    elif rng.random() < 0.6:
        ev.append((rng.randint(8, 22) * 60, "pod", ()))
    if kind == "DANGER":
        ev.append((50, "power", ()))
    if rng.random() < 0.5:
        ev.append((rng.randint(10, 26) * 60, "power", ()))
    ev.sort(key=lambda e: e[0])
    return ev


def choices(entry, rnd, room_idx, rooms_needed, keys, weapons_owned):
    """{side: kind} for the doors that open when a room is cleared."""
    exits = [s for s in SIDES if s != entry]
    if room_idx >= rooms_needed:
        return {OPP[entry]: "BOSS"}
    pool = {"FIGHT": 3.0, "PRIZES": 2.6, "WEAPONS": 1.4 + 1.2 * (weapons_owned < 2), "DANGER": 1.5}
    out = {}
    rng.shuffle(exits)
    if keys >= VAULT_KEYS:
        out[exits.pop()] = "VAULT"
    for s in exits:
        tot = sum(pool.values())
        x = rng.uniform(0, tot)
        for kname, wgt in pool.items():
            x -= wgt
            if x <= 0:
                break
        out[s] = kname
        pool.pop(kname)
    return out
