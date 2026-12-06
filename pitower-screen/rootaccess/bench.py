"""Benchmark: the bot plays a demo hero (who can't be hurt) while the horde round it is topped up to
rising sizes, and each step reports the frame work (update + draw + RGB565 conversion) the way the
case screen would need it.

    cd /opt/pitower-screen && python3 -m rootaccess.bench [--fx] [--oc] [seconds per step] [targets...]

--fx sets off a SUPERNOVA every two seconds and a NOVA every half second: the particle-heavy case.
--oc plays an OVERCLOCKER instead (with --fx: LN2 every two seconds, a THERMAL SPIKE every half second).
"""
import os
import sys
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import numpy as np  # noqa: E402
import pygame  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from rootaccess import skills, skills_oc  # noqa: E402
from rootaccess.const import SPAM, THREAD, ZOMBIE  # noqa: E402
from rootaccess.game import Game  # noqa: E402


def rgb_to_565(a):
    """Same as common.rgb_to_565 (which needs Pillow, not there on every PC)."""
    a = a.astype(np.uint16)
    return (((a[..., 0] & 0xF8) << 8) | ((a[..., 1] & 0xFC) << 3) | (a[..., 2] >> 3)).astype(">u2")


def top_up(w, target):
    """Wake packs a little way off (out of sight) until `target` enemies are awake."""
    h = w.horde
    awake = int(h.awake[:h.n].sum())
    if awake >= target:
        return
    cand = np.argwhere((w.fdist >= 8) & (w.fdist <= 18) & ~w.visible)
    if not len(cand):
        return
    ty, tx = cand[w.rnd.randrange(len(cand))]
    kind = w.rnd.choice((ZOMBIE, ZOMBIE, THREAD, SPAM))
    for _ in range(min(10, target - awake)):
        x, y = tx + w.rnd.uniform(0, 1), ty + w.rnd.uniform(0, 1)
        if w.walkable(x, y):
            w.spawn(kind, x, y, awake=True)


def main():
    args = sys.argv[1:]
    fx = "--fx" in args
    cls = "overclocker" if "--oc" in args else None
    args = [a for a in args if a not in ("--fx", "--oc")]
    secs = float(args[0]) if args else 20
    targets = [int(a) for a in args[1:]] or [40, 100, 160, 250]
    pygame.display.init()
    pygame.display.set_mode((1, 1))
    dt = 1 / 30
    print("target  enemies  on-screen  particles   avg ms   p95 ms  worst ms   update  draw  light  glow  565")
    for tg in targets:
        g = Game("pi", seed=7, audio=False, god=True, cls=cls)
        g.autoplay = True
        g.mode = "play"
        w = g.world
        w.hero.level = max(w.hero.level, 10)
        times, parts = [], {}
        onscreen, pcount = [], []
        warm = int(6 / dt)
        for f in range(warm + int(secs / dt)):
            t0 = time.perf_counter()
            if f % 15 == 0:
                top_up(w, tg)
            g.tick(None, dt)
            if g.world is not w:                 # the bot found the way down
                w = g.world
            if fx and cls and f % 60 == 30:
                skills_oc.ln2(w)
            elif fx and cls and f % 15 == 0:
                w.hero.power = 100
                skills_oc.spike(w, w.hero.x, w.hero.y)
            elif fx and f % 60 == 30:
                skills.release(w)
            elif fx and f % 15 == 0:
                w.hero.power = 100
                skills.nova(w, 1.0)
            surf = g.draw(dt)
            t1 = time.perf_counter()
            rgb = pygame.surfarray.pixels3d(surf)
            rgb_to_565(np.ascontiguousarray(rgb.transpose(1, 0, 2)))
            del rgb
            t2 = time.perf_counter()
            if f < warm or g.mode != "play":
                continue
            times.append(t2 - t0)
            tm = g.timing()
            for k in ("update", "draw", "light", "glow", "565"):
                v = {"update": tm["player"] + tm["horde"] + tm["rest"], "565": t2 - t1}.get(k, tm.get(k, 0))
                parts[k] = parts.get(k, 0) + v
            onscreen.append(g.render.timing["onscreen"])
            pcount.append(w.parts.n)
        a = np.array(times) * 1000
        n = len(times)
        print("%6d  %7d  %9d  %9d  %7.1f  %7.1f  %8.1f   %s" % (
            tg, w.horde.n, int(np.mean(onscreen)), int(np.mean(pcount)), a.mean(), np.percentile(a, 95), a.max(),
            "  ".join("%5.1f" % (parts[k] / n * 1000) for k in ("update", "draw", "light", "glow", "565"))), flush=True)


if __name__ == "__main__":
    main()
