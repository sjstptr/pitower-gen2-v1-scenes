"""Sound for FRONT SIDE BUST: OVERCLOCK's synthesizer turned up for a war.

Every gun has its own report, troopers yelp when they go down, metal clangs, wood splinters, and the
explosions come in three sizes. The songs mostly use the "march" drum style (snare ruffs and rolls)
with brass stabs over the top.
"""
import numpy as np

from overclock import audio as base
from overclock.audio import SR, cat, env, expdecay, mfreq, noise, osc, smooth, sweep

_rng = np.random.default_rng(77)


def _n(d):
    return int(SR * d)


def _dec(x, tau):
    return x * expdecay(len(x), tau)


def _chord(notes, dur, wave="square", vol=0.1, tau=0.2):
    n = _n(dur)
    x = sum(osc(mfreq(m), dur, wave, 0.25) + osc(mfreq(m) * 1.004, dur, wave, 0.25) * 0.6 for m in notes)
    return x * env(n, 0.004, tau, 0.3, 0.03) * vol


def _gun(dur, f0, f1, grit, body, tau, vol):
    """A gunshot: a noise crack over a falling square thump."""
    x = smooth(noise(dur), grit) * 0.9 + osc(sweep(f0, f1, dur), dur, "square", 0.4) * body
    return x * expdecay(_n(dur), tau) * vol


def _yelp(f0, f1, dur, vib, vol):
    """A cartoon yelp: a falling, wobbling, buzzy voice."""
    t = np.arange(_n(dur)) / SR
    f = sweep(f0, f1, dur, 0.8) * (1 + 0.06 * np.sin(2 * np.pi * vib * t))
    x = smooth(osc(f, dur, "square", 0.3), 3) * 0.8 + smooth(osc(f * 2.01, dur, "saw"), 4) * 0.25
    return x * env(_n(dur), 0.01, None, 1.0, 0.08) * vol


def _clang(f, dur, vol):
    x = sum(osc(f * k, dur, "sine") * a for k, a in ((1, 1), (2.76, 0.6), (5.4, 0.4), (8.9, 0.2)))
    return (x + noise(dur) * expdecay(_n(dur), 0.004) * 1.5) * expdecay(_n(dur), dur / 4) * vol


def _sfx():
    s = base._sfx()            # franchise sounds: menu, select, boom_s/m/l, power, oneup, warn, phase...
    n = _n
    # ---- guns
    s["pistol"] = _gun(0.09, 900, 160, 2, 0.6, 0.025, 0.24)
    s["hmg"] = _gun(0.07, 700, 120, 2, 0.8, 0.018, 0.22)
    s["vulcan"] = _gun(0.06, 500, 90, 3, 0.9, 0.015, 0.2)
    s["gatling"] = _gun(0.05, 1100, 300, 2, 0.6, 0.012, 0.18)
    s["scatter"] = cat(_gun(0.22, 300, 50, 4, 1.0, 0.06, 0.4), np.zeros(n(0.12)),
                       _dec(osc(1200, 0.02, "square") + noise(0.02), 0.006) * 0.08,
                       np.zeros(n(0.05)), _dec(osc(900, 0.02, "square") + noise(0.02), 0.006) * 0.08)
    s["packet"] = (smooth(noise(0.3), 5) * np.linspace(1, 0.3, n(0.3)) + osc(sweep(200, 700, 0.3), 0.3, "saw") * 0.3) \
        * expdecay(n(0.3), 0.12) * 0.3
    s["thermal"] = smooth(noise(0.2), 9) * env(n(0.2), 0.02, None, 1.0, 0.08) * 0.45
    s["ray"] = osc(sweep(2400, 1800, 0.06), 0.06, "saw") * 0.12 \
        + osc(sweep(1200, 900, 0.06), 0.06, "square", 0.2) * 0.06
    zap = np.zeros(n(0.22))
    for i in range(0, len(zap) - n(0.01), n(0.018)):
        zap[i:i + n(0.01)] += noise(0.01)[: n(0.01)] * _rng.uniform(0.3, 1.0)
    s["zap"] = (zap * 0.6 + osc(sweep(1600, 200, 0.22), 0.22, "square", 0.3) * 0.25) * expdecay(n(0.22), 0.08) * 0.35
    s["cannon"] = (smooth(noise(0.5), 8) * 1.2 + osc(sweep(120, 30, 0.5), 0.5, "sine") * 1.4) \
        * expdecay(n(0.5), 0.12) * 0.42
    s["throw"] = smooth(noise(0.16), 6) * np.sin(np.linspace(0, np.pi, n(0.16))) * 0.16
    s["bounce"] = _clang(700, 0.08, 0.07)
    s["stab"] = cat(smooth(noise(0.05), 1) * np.linspace(0, 1, n(0.05)) * 0.3,
                    _dec(osc(sweep(400, 120, 0.08), 0.08, "square") + smooth(noise(0.08), 3), 0.025) * 0.22)
    s["swish"] = smooth(noise(0.14), 3) * np.sin(np.linspace(0, np.pi, n(0.14))) ** 2 * 0.18
    s["empty"] = cat(_dec(osc(2000, 0.015, "square"), 0.004), np.zeros(n(0.06)), _dec(osc(1600, 0.015, "square"),
                                                                                       0.004)) * 0.08
    s["ting"] = _clang(1800, 0.18, 0.12)
    s["jump"] = osc(sweep(300, 600, 0.06), 0.06, "square", 0.25) * expdecay(n(0.06), 0.03) * 0.04
    # ---- people
    for i, (f0, f1, d, v) in enumerate(((900, 320, 0.38, 26), (760, 260, 0.45, 32), (1100, 420, 0.3, 22),
                                        (680, 200, 0.55, 18))):
        s["yelp%d" % i] = _yelp(f0, f1, d, v, 0.16)
    s["burn"] = cat(_yelp(1200, 1500, 0.2, 40, 0.14), _yelp(1500, 500, 0.4, 44, 0.14))
    s["pdead"] = cat(_yelp(600, 180, 0.5, 20, 0.2), smooth(noise(0.2), 4) * expdecay(n(0.2), 0.05) * 0.2)
    s["respawn"] = cat(*[_dec(osc(mfreq(m), 0.045, "square", 0.25), 0.05) for m in (67, 71, 74, 79)]) * 0.12
    s["freed"] = cat(*[_dec(osc(mfreq(m), 0.07, "square", 0.5) + osc(mfreq(m + 12), 0.07, "tri") * 0.5, 0.08)
                       for m in (72, 79, 76, 84)]) * 0.15
    s["alert"] = cat(osc(1400, 0.04, "square", 0.25), osc(1900, 0.06, "square", 0.25)) * expdecay(n(0.1), 0.05) * 0.08
    s["panic"] = _yelp(1300, 1500, 0.3, 30, 0.1)
    # ---- pickups
    s["weapon"] = cat(*[_dec(osc(mfreq(m), 0.05, "square", 0.25), 0.05) for m in (60, 64, 67, 72)],
                      _chord([72, 76, 79, 84], 0.4, "square", 0.05, 0.25)) * 0.9
    s["ammo"] = cat(_clang(900, 0.06, 0.06), _clang(1300, 0.08, 0.06))
    s["points"] = s["bit"]
    s["fix"] = cat(*[_clang(1200 + 200 * (i % 2), 0.05, 0.05) for i in range(5)],
                   _chord([79, 83, 86], 0.2, "square", 0.05, 0.15))
    # ---- machines
    s["enter"] = cat(_clang(400, 0.12, 0.14), (osc(sweep(60, 140, 0.5), 0.5, "saw") * 0.4 + smooth(noise(0.5), 5) * 0.4)
                     * env(n(0.5), 0.05, None, 1.0, 0.1) * 0.25)
    s["exit"] = _clang(500, 0.15, 0.12)
    s["vhit"] = _clang(300, 0.2, 0.16)
    s["vwreck"] = cat(s["warn"][: n(0.36)] * 0.8, s["boom_l"][: n(0.9)])
    s["engine"] = (osc(70 + 10 * np.sin(np.arange(n(0.8)) / SR * 40), 0.8, "square", 0.3) * 0.4
                   + smooth(noise(0.8), 10) * 0.5) * env(n(0.8), 0.1, None, 1.0, 0.3) * 0.2
    s["hop"] = s["pod"]
    s["planes"] = smooth(noise(1.0), 14) * np.sin(np.linspace(0, np.pi, n(1.0))) * 0.35 \
        + osc(sweep(260, 200, 1.0), 1.0, "saw") * np.sin(np.linspace(0, np.pi, n(1.0))) * 0.05
    s["crash"] = (smooth(noise(0.25), 2) * 0.8 + osc(sweep(220, 70, 0.25), 0.25, "square", 0.4) * 0.4) \
        * expdecay(n(0.25), 0.06) * 0.3
    # ---- the enemy's guns
    s["eshot"] = _gun(0.07, 600, 200, 3, 0.4, 0.02, 0.1)
    s["esnipe"] = _gun(0.18, 1400, 200, 1, 0.5, 0.04, 0.22)
    s["ebazooka"] = s["missile"]
    s["ecannon"] = (smooth(noise(0.3), 6) + osc(sweep(90, 40, 0.3), 0.3, "sine")) * expdecay(n(0.3), 0.08) * 0.3
    s["ethrow"] = s["throw"] * 0.7
    s["drop"] = osc(sweep(1800, 600, 0.5), 0.5, "sine") * env(n(0.5), 0.05, None, 1.0, 0.05) * 0.06
    s["tell"] = osc(sweep(200, 300, 0.15), 0.15, "square", 0.5) * expdecay(n(0.15), 0.08) * 0.08
    s["charge"] = osc(sweep(200, 1600, 0.5, 0.6), 0.5, "saw") * env(n(0.5), 0.02, None, 1.0, 0.05) * 0.1
    s["zapboom"] = s["zap"] * 1.3
    s["arc"] = (np.diff(noise(0.3), prepend=0) * (_rng.random(n(0.3)) < 0.3) * 0.6
                + osc(sweep(120, 80, 0.3), 0.3, "saw") * 0.3) * expdecay(n(0.3), 0.12) * 0.3
    s["suck"] = (smooth(noise(2.0), 4) * 0.5 + osc(sweep(200, 900, 2.0, 0.7), 2.0, "saw") * 0.2) \
        * env(n(2.0), 0.3, None, 1.0, 0.4) * 0.2
    s["boss_in"] = s["warn"]
    s["splash"] = (smooth(noise(0.35), 3) * 0.7 + smooth(noise(0.35), 12) * 0.6) \
        * env(n(0.35), 0.005, None, 1.0, 0.25) * expdecay(n(0.35), 0.14) * 0.3
    t = np.arange(n(0.9)) / SR
    s["roar"] = (smooth(noise(0.9), 7) * (0.6 + 0.4 * np.sin(2 * np.pi * 23 * t))
                 + osc(sweep(110, 55, 0.9), 0.9, "saw") * 0.5) * env(n(0.9), 0.08, None, 1.0, 0.3) * 0.32
    s["bossdie"] = cat(s["boom_l"], s["boom_l"][: n(0.6)] * 0.7)
    s["go"] = cat(*[_dec(osc(mfreq(m), 0.06, "square", 0.25), 0.06) for m in (76, 76, 84)]) * 0.14
    s["count"] = osc(1320, 0.05, "square", 0.25) * expdecay(n(0.05), 0.03) * 0.1
    s["tally"] = osc(2000, 0.015, "square", 0.25) * expdecay(n(0.015), 0.006) * 0.06
    s["join"] = cat(*[_dec(osc(mfreq(m), 0.05, "square", 0.25), 0.05) for m in (72, 79, 84, 91)]) * 0.14
    return s


MARCH = {"drums": "march", "lead": 1.0, "arp": False}

SONGS = {
    "title": dict(MARCH, bpm=126, key="G", scale="major", prog=["G", "D", "Em", "C", "G", "D", "C", "D"], seed=701,
                  brass=0.045, lead_wave="square"),
    "m1": dict(MARCH, bpm=138, key="E", prog=["Em", "C", "D", "Em", "Em", "C", "Am", "B"], seed=711, brass=0.04,
               bass="funk"),
    "m2": dict(MARCH, bpm=150, key="A", prog=["Am", "F", "G", "Am", "Am", "F", "Dm", "E"], seed=727,
               bass="octave", brass=0.035, drums="break"),
    "m3": dict(MARCH, bpm=128, key="D", prog=["Dm", "Bb", "C", "Dm", "Dm", "Gm", "Bb", "A"], seed=733, brass=0.04,
               lead_wave="tri", pad=0.025),
    "m4": dict(MARCH, bpm=146, key="F", scale="major", prog=["F", "C", "Dm", "Bb", "F", "C", "Bb", "C"], seed=741,
               bass="funk", brass=0.04, arp=True),
    "m5": dict(MARCH, bpm=156, key="C#", prog=["C#m", "A", "B", "C#m", "C#m", "F#m", "A", "G#"], seed=751,
               bass="octave", brass=0.04, lead_det=0.006),
    "boss": dict(MARCH, bpm=162, key="B", prog=["Bm", "G", "Bm", "F#", "Em", "G", "F#", "F#"], seed=761,
                 drums="boss", bass="octave", brass=0.05, pad=0.02),
    "ending": dict(MARCH, bpm=112, key="C", scale="major", prog=["C", "G", "Am", "F", "C", "G", "F", "G"], seed=771,
                   brass=0.04, pad=0.03, lead_wave="tri"),
}

ALL_SONGS = list(SONGS)


class Audio(base.Audio):
    def __init__(self, enabled=True):
        super().__init__(enabled, songs=SONGS, sfx=_sfx)
