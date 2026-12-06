"""Sound for ROOT ACCESS: OVERCLOCK's synthesizer playing slow, dark minor songs for the descent, a
pounding one for THE OOM KILLER, and effects for every skill: PHOTON zaps, the NOVA's whoomph, BLINK's
swish, TRACE's hum, the SUPERNOVA; the OVERCLOCKER's HAMMER thuds, THERMAL SPIKE's roar, BOOST's rev, FAN
SPIN's whirr and LN2's hiss and crackle; loot chimes by rarity and the boss's tells."""
import numpy as np

from overclock import audio as base
from overclock.audio import SR, cat, env, expdecay, noise, osc, smooth, sweep

_rng = np.random.default_rng(77)


def _dec(x, tau):
    return x * expdecay(len(x), tau)


def _bell(f, dur, vol=1.0):
    n = int(SR * dur)
    t = np.arange(n) / SR
    x = (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t / (dur * 0.25))
         + 0.25 * np.sin(2 * np.pi * f * 5.4 * t) * np.exp(-t / (dur * 0.12)))
    return x * np.exp(-t / (dur * 0.35)) * vol


def _sfx():
    s = base._sfx()
    n = lambda d: int(SR * d)
    s["photon"] = (osc(sweep(2400, 900, 0.06), 0.06, "tri") * 0.7 + osc(sweep(4800, 1800, 0.06), 0.06, "sine") * 0.3) \
        * expdecay(n(0.06), 0.018) * 0.12
    s["cannon"] = (osc(sweep(600, 120, 0.25), 0.25, "saw") * 0.6 + smooth(noise(0.25), 3) * 0.5) \
        * expdecay(n(0.25), 0.08) * 0.32
    s["nova"] = (smooth(noise(0.35), 6) * 0.7 + osc(sweep(180, 900, 0.35, 0.6), 0.35, "saw") * 0.35) \
        * np.sin(np.linspace(0, np.pi, n(0.35))) ** 0.6 * 0.32
    s["blink"] = (osc(sweep(400, 2600, 0.14), 0.14, "sine") * 0.5 + smooth(noise(0.14), 2) * 0.4) \
        * np.sin(np.linspace(0, np.pi, n(0.14))) * 0.2
    s["trace_on"] = osc(sweep(300, 1200, 0.1), 0.1, "saw") * expdecay(n(0.1), 0.05) * 0.1
    hum = osc(220, 0.26, "saw") * 0.4 + osc(331, 0.26, "square", 0.3) * 0.2 + osc(660 * (1 + 0.02 * np.sin(
        np.arange(n(0.26)) / SR * 2 * np.pi * 30)), 0.26, "sine") * 0.3
    s["trace"] = smooth(hum, 2) * env(n(0.26), 0.02, None, 1.0, 0.05) * 0.1
    s["charge"] = osc(sweep(150, 1200, 0.45, 1.4), 0.45, "saw") * env(n(0.45), 0.02, None, 1.0, 0.03) * 0.12
    s["super"] = s["boom_l"] * 0.9
    s["hole"] = (osc(sweep(900, 40, 0.9), 0.9, "sine") * 0.6 + smooth(noise(0.9), 10) * 0.6) \
        * env(n(0.9), 0.02, None, 1.0, 0.3) * 0.4
    # the OVERCLOCKER
    s["swing"] = (smooth(noise(0.12), 3) * np.sin(np.linspace(0, np.pi, n(0.12))) ** 2 * 0.5
                  + osc(sweep(160, 60, 0.12), 0.12, "sine") * expdecay(n(0.12), 0.04) * 0.9) * 0.22
    s["quake"] = (osc(sweep(90, 35, 0.35), 0.35, "saw") * 0.5 + smooth(noise(0.35), 8) * 0.7) \
        * expdecay(n(0.35), 0.12) * 0.3
    s["spike"] = (smooth(noise(0.5), 5) * 0.8 + osc(sweep(70, 180, 0.5, 0.5), 0.5, "saw") * 0.4) \
        * env(n(0.5), 0.005, None, 1.0, 0.25) * 0.32
    s["boost"] = (osc(sweep(120, 520, 0.25, 1.6), 0.25, "saw") * 0.35 + osc(sweep(240, 1040, 0.25, 1.6), 0.25,
                  "square", 0.4) * 0.15 + smooth(noise(0.25), 3) * 0.3) * env(n(0.25), 0.01, None, 1.0, 0.08) * 0.22
    s["ram"] = (osc(sweep(140, 50, 0.15), 0.15, "square", 0.5) * 0.6 + smooth(noise(0.15), 2) * 0.6) \
        * expdecay(n(0.15), 0.05) * 0.25
    s["spin_on"] = osc(sweep(200, 900, 0.15), 0.15, "saw") * expdecay(n(0.15), 0.08) * 0.1
    whirr = smooth(noise(0.26), 2) * (0.6 + 0.4 * np.sin(np.arange(n(0.26)) / SR * 2 * np.pi * 24)) \
        + osc(140, 0.26, "saw") * 0.25
    s["spin"] = whirr * env(n(0.26), 0.02, None, 1.0, 0.05) * 0.14
    crackle = noise(1.1) * (_rng.random(n(1.1)) < 0.02)
    s["freeze"] = (np.diff(smooth(noise(1.1), 1), prepend=0) * 0.6 * np.linspace(1, 0, n(1.1)) ** 2
                   + crackle * 0.5 + osc(sweep(2400, 600, 1.1), 1.1, "sine") * 0.12) \
               * env(n(1.1), 0.005, None, 1.0, 0.4) * 0.32
    s["heal"] = cat(*[_dec(osc(f, 0.05, "tri"), 0.05) for f in (523, 659, 784, 1047)]) * 0.22
    s["empty"] = osc(sweep(300, 120, 0.12), 0.12, "square", 0.5) * expdecay(n(0.12), 0.04) * 0.08
    s["pop"] = (osc(sweep(500, 120, 0.08), 0.08, "square", 0.3) * 0.5 + smooth(noise(0.08), 2) * 0.5) \
        * expdecay(n(0.08), 0.025) * 0.18
    s["spam"] = osc(sweep(900, 1500, 0.07), 0.07, "square", 0.25) * expdecay(n(0.07), 0.03) * 0.06
    s["arc"] = (np.diff(noise(0.15), prepend=0) * (np.arange(n(0.15)) % 300 < 120) + osc(1800, 0.15, "square", 0.1)
                * 0.2) * expdecay(n(0.15), 0.05) * 0.25
    s["mortar"] = osc(sweep(200, 700, 0.3), 0.3, "sine") * env(n(0.3), 0.01, None, 1.0, 0.05) * 0.12
    s["alert"] = cat(osc(330, 0.08, "square", 0.5), osc(247, 0.14, "square", 0.5)) * expdecay(n(0.22), 0.1) * 0.08
    s["elite"] = cat(*[_bell(f, 0.12, 0.25) for f in (784, 988)], _bell(1319, 0.5, 0.3))
    s["level"] = cat(*[_bell(f, 0.09, 0.25) for f in (523, 659, 784, 1047, 1319)], _bell(1568, 0.8, 0.35))
    s["pickup"] = _dec(cat(osc(1175, 0.03, "tri"), osc(1568, 0.05, "tri")), 0.05) * 0.18
    s["bytes"] = _dec(cat(osc(1760, 0.02, "square", 0.25), osc(2349, 0.04, "square", 0.25)), 0.04) * 0.05
    s["orb"] = cat(*[_dec(osc(f, 0.04, "sine"), 0.04) for f in (880, 1175, 1480)]) * 0.2
    s["binned"] = cat(_bell(1319, 0.15, 0.3), _bell(1760, 0.5, 0.3))
    s["golden"] = cat(*[_bell(f, 0.07, 0.25) for f in (1047, 1319, 1568, 2093, 2637)], _bell(3136, 1.2, 0.35))
    s["cache"] = cat(smooth(noise(0.08), 4) * 0.4, _bell(988, 0.3, 0.3)) * 0.8
    s["patch"] = cat(*[_dec(osc(f, 0.06, "square", 0.25), 0.08) for f in (392, 523, 659, 784, 1047)]) * 0.18
    s["descend"] = (osc(sweep(800, 80, 0.8), 0.8, "saw") * 0.4 + smooth(noise(0.8), 8) * 0.5) \
        * env(n(0.8), 0.02, None, 1.0, 0.2) * 0.3
    s["death"] = s["death"] * 1.0
    s["boss_rise"] = (osc(sweep(40, 120, 2.0), 2.0, "saw") * 0.5 + smooth(noise(2.0), 16) * 0.6) \
        * env(n(2.0), 0.3, None, 1.0, 0.4) * 0.4
    s["windup"] = osc(sweep(180, 700, 0.5, 1.5), 0.5, "square", 0.4) * env(n(0.5), 0.02, None, 1.0, 0.05) * 0.08
    s["reap"] = (smooth(noise(0.3), 3) * np.sin(np.linspace(0, np.pi, n(0.3))) * 0.8
                 + osc(sweep(900, 200, 0.3), 0.3, "saw") * 0.3) * 0.35
    s["dash"] = smooth(noise(0.4), 5) * np.sin(np.linspace(0, np.pi, n(0.4))) * 0.5
    s["sigkill"] = (osc(1000, 0.4, "sine") * 0.6 + osc(1500, 0.4, "square", 0.5) * 0.15) \
        * env(n(0.4), 0.005, None, 1.0, 0.08) * 0.14
    s["fork"] = cat(*[osc(f, 0.05, "square", 0.5) * expdecay(n(0.05), 0.03) for f in (220, 440, 880)]) * 0.15
    s["bosskill"] = s["boom_l"] * 1.0
    return s


DARK = {"drums": "half", "lead": 0.8, "lead_wave": "tri", "arp": True, "pad": 0.03, "bass": "octave"}
SONGS = {
    "title": dict(DARK, bpm=92, key="A", prog=["Am", "F", "C", "E", "Am", "F", "Dm", "E"], seed=901, lead=0.7),
    "swap": dict(DARK, bpm=108, key="D", prog=["Dm", "Bb", "Gm", "A", "Dm", "Bb", "C", "A"], seed=913),
    "swap2": dict(DARK, bpm=114, key="E", prog=["Em", "C", "Am", "B", "Em", "C", "D", "B"], seed=929, drums="break"),
    "boss": {"bpm": 156, "key": "C", "prog": ["Cm", "Ab", "Cm", "G", "Fm", "Ab", "G", "G"], "seed": 941,
             "drums": "boss", "bass": "octave", "lead": 1.0, "lead_wave": "saw", "lead_det": 0.006, "arp": True,
             "pad": 0.025},
}
ALL_SONGS = ["title", "swap", "boss", "swap2"]


class Audio(base.Audio):
    def __init__(self, enabled=True):
        super().__init__(enabled, songs=SONGS, sfx=_sfx)
