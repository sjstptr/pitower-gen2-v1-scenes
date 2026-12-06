"""Sound for DEFRAGGED: OVERCLOCK's synthesizer with a hard drive's clicks, whirs and seeks.

The songs use the "seek" drum style: drive-head clicks in bursts where the hi-hats would be. Clears are
a write (a rising chord); each DEFRAG PASS in a chain is a step higher; CHKDSK grinds; a full disk
spins down.
"""
import numpy as np

from overclock import audio as base
from overclock.audio import SR, cat, env, expdecay, mfreq, noise, osc, smooth, sweep


def _dec(x, tau):
    return x * expdecay(len(x), tau)


def _click(vol=1.0, f=3000):
    return np.diff(osc(sweep(f, f * 0.6, 0.012), 0.012, "square"), prepend=0) * expdecay(int(SR * 0.012), 0.003) * vol


def _chord(notes, dur, wave="square", vol=0.1, tau=0.2):
    n = int(SR * dur)
    x = sum(osc(mfreq(m), dur, wave, 0.25) + osc(mfreq(m) * 1.004, dur, wave, 0.25) * 0.6 for m in notes)
    return x * env(n, 0.004, tau, 0.3, 0.03) * vol


def _sfx():
    s = base._sfx()                     # franchise sounds: menu, select, oc, warn, 1UP...
    n = lambda d: int(SR * d)
    s["move"] = _click(0.09, 2600)
    s["rotate"] = _dec(cat(osc(880, 0.018, "square", 0.25), osc(1175, 0.022, "square", 0.25)), 0.03) * 0.06
    s["land"] = _click(0.12, 1500)
    s["lock"] = (osc(sweep(220, 90, 0.07), 0.07, "square", 0.4) * 0.5 + smooth(noise(0.07), 3) * 0.5) \
        * expdecay(n(0.07), 0.018) * 0.16
    hard = (osc(sweep(300, 60, 0.12), 0.12, "sine") + smooth(noise(0.12), 2) * 0.7) * expdecay(n(0.12), 0.035) * 0.3
    c = _click(0.15, 2000)
    hard[:len(c)] += c
    s["hard"] = hard
    # clears: a chord that rises with the rows, like a write head sweeping across
    for k, notes in enumerate(([72, 76, 79], [72, 76, 79, 84], [74, 77, 81, 86], [76, 79, 83, 88],
                               [79, 83, 86, 91]), 1):
        rush = smooth(noise(0.25), 3) * np.linspace(0.0, 1.0, n(0.25)) ** 2 * 0.25
        s["clear%d" % k] = cat(rush * 0.5, _chord(notes, 0.28 + 0.04 * k, "square", 0.05)) * (0.9 + 0.05 * k)
    for k in range(2, 7):           # DEFRAG PASS x2..x6: a quick run up, a step higher each time
        root = 67 + 2 * k
        s["chain%d" % k] = cat(*[_dec(osc(mfreq(root + i), 0.04, "square", 0.25), 0.04) for i in (0, 4, 7, 12)],
                               _chord([root + 12, root + 16, root + 19], 0.3, "tri", 0.12)) * 0.5
    s["contig"] = cat(*[_dec(osc(mfreq(m), 0.05, "tri") + osc(mfreq(m) * 2, 0.05, "sine") * 0.4, 0.06)
                        for m in (84, 88, 91, 96)], _chord([84, 88, 91, 96], 0.5, "tri", 0.1, 0.3)) * 0.5
    s["whole"] = cat(s["contig"], _chord([86, 90, 93, 98], 0.6, "square", 0.06, 0.4))
    s["allclear"] = cat(*[_chord([m, m + 4, m + 7], 0.11, "square", 0.06) for m in (60, 64, 67, 72)],
                        _chord([72, 76, 79, 84], 0.9, "saw", 0.05, 0.5))
    s["swap"] = _dec(cat(osc(660, 0.025, "square", 0.25), osc(990, 0.03, "square", 0.25)), 0.04) * 0.07
    # CHKDSK: the head grinding back and forth over a whining motor
    d = 0.75
    t = np.arange(n(d)) / SR
    clicks = np.zeros(n(d))
    c = _click(1.0, 2400)
    for i in range(0, n(d) - len(c), int(SR * 0.028)):
        clicks[i:i + len(c)] += c * (0.6 + 0.4 * np.sin(i / SR * 40))
    whine = osc(sweep(300, 900, d, 0.7), d, "saw") * 0.15 + osc(120 + 20 * np.sin(t * 30), d, "square", 0.3) * 0.1
    s["chkdsk"] = (clicks * 0.6 + whine) * env(n(d), 0.01, None, 1.0, 0.1) * 0.35
    s["wipe"] = (smooth(noise(0.4), 4) + osc(sweep(800, 60, 0.4), 0.4, "saw") * 0.6) * expdecay(n(0.4), 0.12) * 0.4
    s["garbage"] = (osc(sweep(60, 140, 0.18), 0.18, "square", 0.5) * 0.5 + smooth(noise(0.18), 6)) \
        * expdecay(n(0.18), 0.07) * 0.32
    s["bad"] = (osc(110, 0.22, "square", 0.5) + osc(117, 0.22, "saw") * 0.6) * env(n(0.22), 0.004, None, 1.0, 0.04) \
        * 0.08
    s["levelup"] = cat(*[_dec(osc(mfreq(m), 0.05, "square", 0.25), 0.05) for m in (72, 76, 79, 84, 88)]) * 0.12
    s["spinup"] = osc(sweep(80, 1400, 1.0, 1.6), 1.0, "saw") * env(n(1.0), 0.05, None, 1.0, 0.1) * 0.08
    s["scramble"] = (smooth(noise(0.35), 1) * (np.arange(n(0.35)) % int(SR * 0.03) < SR * 0.015)
                     + osc(sweep(1500, 200, 0.35), 0.35, "square", 0.2) * 0.4) * expdecay(n(0.35), 0.15) * 0.18
    s["diskfull"] = cat(osc(sweep(900, 40, 1.4, 0.6), 1.4, "saw") * np.linspace(1, 0, n(1.4)) * 0.18,
                        _click(0.25, 1800), np.zeros(n(0.15)), _click(0.2, 1500))
    s["bosshit"] = (osc(sweep(400, 90, 0.2), 0.2, "square", 0.4) * 0.6 + smooth(noise(0.2), 2) * 0.6) \
        * expdecay(n(0.2), 0.06) * 0.3
    s["tick"] = _click(0.15, 3200)
    for i, f in enumerate((620, 700, 780, 860)):
        s["blip%d" % i] = osc(f, 0.028, "square", 0.5) * expdecay(n(0.028), 0.012) * 0.05
    return s


SEEK = {"drums": "seek", "lead": 1.0, "arp": True}

SONGS = {
    "title": dict(SEEK, bpm=116, key="D", prog=["Dm", "Bb", "F", "C", "Dm", "Bb", "Gm", "A"], seed=601, pad=0.03,
                  lead_wave="tri"),
    "endless": dict(SEEK, bpm=128, key="A", prog=["Am", "F", "C", "G", "Am", "F", "Dm", "E"], seed=613,
                    bass="octave"),
    "drive": dict(SEEK, bpm=134, key="E", prog=["Em", "C", "G", "D", "Em", "C", "Am", "B"], seed=619),
    "drive2": dict(SEEK, bpm=140, key="F#", prog=["F#m", "D", "A", "E", "F#m", "D", "Bm", "C#"], seed=627,
                   bass="octave", lead_det=0.006),
    "boss": dict(SEEK, bpm=158, key="C#", prog=["C#m", "A", "C#m", "G#", "F#m", "A", "G#", "G#"], seed=631,
                 bass="octave", pad=0.025),
    "versus": dict(SEEK, bpm=146, key="G", prog=["Gm", "Eb", "Bb", "F", "Gm", "Eb", "Cm", "D"], seed=641,
                   bass="funk"),
    "bench": dict(SEEK, bpm=152, key="B", prog=["Bm", "G", "D", "A", "Bm", "G", "Em", "F#"], seed=653,
                  bass="octave", lead_wave="saw", lead_det=0.008),
}

ALL_SONGS = ["title", "endless", "drive", "drive2", "boss", "versus", "bench"]


class Audio(base.Audio):
    def __init__(self, enabled=True):
        super().__init__(enabled, songs=SONGS, sfx=_sfx)
