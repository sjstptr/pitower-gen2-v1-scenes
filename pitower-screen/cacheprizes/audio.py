"""Sound for CACHE PRIZES: OVERCLOCK's synthesizer with game-show effects and funky, brassy songs.

Applause is hundreds of tiny synthesized claps; the laugh track is a sawtooth "HA HA HA"; the bomb is a
test-card tone; the prize bell, buzzer and air horn are all built from sine and square waves.
"""
import numpy as np

from overclock import audio as base
from overclock.audio import SR, cat, env, expdecay, noise, osc, smooth, sweep

_rng = np.random.default_rng(31)


def _dec(x, tau):
    return x * expdecay(len(x), tau)


def _bell(f, dur, vol=1.0):
    n = int(SR * dur)
    t = np.arange(n) / SR
    x = (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t / (dur * 0.25))
         + 0.25 * np.sin(2 * np.pi * f * 5.4 * t) * np.exp(-t / (dur * 0.12)))
    return x * np.exp(-t / (dur * 0.35)) * vol


def _claps(dur, rate, shape):
    """Applause: lots of short band-limited noise bursts at random times."""
    n = int(SR * dur)
    out = np.zeros(n + 600)
    clap = np.diff(_rng.uniform(-1, 1, 500), prepend=0) * np.exp(-np.arange(500) / (SR * 0.004))
    clap = smooth(clap, 2)
    count = int(rate * dur)
    for i in _rng.integers(0, n, count):
        k = shape(i / n)
        if _rng.random() < k:
            out[i:i + 500] += clap * _rng.uniform(0.3, 1.0)
    out = out[:n]
    return out / (np.max(np.abs(out)) or 1)


def _laugh():
    """HA HA HA: a gravelly sawtooth voice, pitch dropping on each syllable, with breath on the H."""
    parts = []
    for i, f0 in enumerate((240, 215, 190, 170)):
        d = 0.11
        n = int(SR * d)
        f = np.linspace(f0, f0 * 0.85, n) * (1 + 0.03 * np.sin(np.arange(n) / SR * 2 * np.pi * 30))
        voice = osc(f, d, "saw") * 0.6 + osc(f * 2, d, "square", 0.3) * 0.2
        voice = smooth(voice, 3) * env(n, 0.012, 0.05, 0.6, 0.03)
        breath = smooth(noise(0.03), 2) * np.linspace(0.6, 0, int(SR * 0.03))
        parts += [breath * 0.5, voice, np.zeros(int(SR * 0.045))]
    return cat(*parts) * 0.5


def _sfx():
    s = base._sfx()                     # franchise sounds: explosions, menu, 1UP, warn...
    n = lambda d: int(SR * d)
    s["blaster"] = osc(sweep(1700, 650, 0.05), 0.05, "square", 0.3) * expdecay(n(0.05), 0.016) * 0.11
    s["spread"] = (smooth(noise(0.07), 2) * 0.8 + osc(sweep(500, 140, 0.07), 0.07, "square")) \
        * expdecay(n(0.07), 0.025) * 0.15
    s["laser"] = (osc(sweep(2600, 800, 0.08), 0.08, "saw") * 0.6 + osc(sweep(3900, 1200, 0.08), 0.08, "tri") * 0.3) \
        * expdecay(n(0.08), 0.025) * 0.13
    s["rocket"] = (smooth(noise(0.18), 5) * np.linspace(0.3, 1, n(0.18)) + osc(sweep(90, 60, 0.18), 0.18, "sine") * 0.5) \
        * expdecay(n(0.18), 0.08) * 0.3
    s["rocket_boom"] = (smooth(noise(0.3), 6) + osc(sweep(130, 40, 0.3), 0.3, "sine")) * expdecay(n(0.3), 0.09) * 0.45
    s["plasma"] = smooth(noise(0.06), 3) * env(n(0.06), 0.005, 0.02, 0.3, 0.02) * 0.12
    s["disc"] = (osc(2100, 0.1, "tri") + osc(3170, 0.1, "sine") * 0.6 + osc(sweep(900, 400, 0.1), 0.1, "saw") * 0.2) \
        * expdecay(n(0.1), 0.03) * 0.1
    s["pop"] = (osc(sweep(700, 180, 0.07), 0.07, "sine") * 0.8 + smooth(noise(0.07), 2) * 0.4) * expdecay(n(0.07), 0.02) * 0.3
    s["popkid"] = _dec(cat(osc(520, 0.03, "square", 0.25), osc(780, 0.04, "square", 0.25)), 0.04) * 0.08
    s["popup"] = cat(_bell(1319, 0.18, 0.5), _bell(988, 0.3, 0.5)) * 0.25
    s["flashbulb"] = (osc(sweep(1800, 5200, 0.09), 0.09, "sine") * 0.3 + noise(0.09) * np.linspace(1, 0, n(0.09))) \
        * expdecay(n(0.09), 0.03) * 0.16
    s["flash"] = (smooth(noise(0.5), 2) + osc(sweep(4000, 300, 0.5), 0.5, "saw") * 0.4) * expdecay(n(0.5), 0.12) * 0.4
    s["ratchet"] = np.diff(noise(0.6), prepend=0) * (np.arange(n(0.6)) % int(SR * 0.04) < 90) \
        * np.linspace(1, 0.3, n(0.6)) * 0.3
    s["tick"] = (np.diff(noise(0.012), prepend=0)) * expdecay(n(0.012), 0.003) * 0.25
    s["thud"] = (osc(sweep(90, 35, 0.22), 0.22, "sine") + smooth(noise(0.22), 8) * 0.6) * expdecay(n(0.22), 0.07) * 0.5
    s["windup"] = osc(sweep(180, 620, 0.35, 1.5), 0.35, "square", 0.4) * env(n(0.35), 0.02, None, 1.0, 0.05) * 0.07
    s["charge2"] = (smooth(noise(0.3), 4) * 0.6 + osc(sweep(120, 70, 0.3), 0.3, "saw") * 0.5) * expdecay(n(0.3), 0.12) * 0.3
    s["charge"] = osc(sweep(200, 1400, 0.8, 1.4), 0.8, "saw") * env(n(0.8), 0.05, None, 1.0, 0.05) * 0.1
    s["beam"] = (osc(sweep(140, 90, 0.7), 0.7, "saw") * 0.6 + smooth(noise(0.7), 3) * 0.5) * expdecay(n(0.7), 0.35) * 0.3
    s["buzzer"] = (osc(110, 0.45, "square", 0.5) + osc(116.5, 0.45, "square", 0.5)) \
        * env(n(0.45), 0.005, None, 1.0, 0.04) * 0.09
    s["horn"] = (osc(440 * (1 + 0.01 * np.sin(np.arange(n(0.6)) / SR * 40)), 0.6, "saw")
                 + osc(554, 0.6, "saw") * 0.8 + osc(659, 0.6, "square", 0.4) * 0.4) \
        * env(n(0.6), 0.02, 0.3, 0.6, 0.1) * 0.12
    s["ding"] = _bell(1568, 0.5, 0.3)
    s["jackpot"] = cat(*[_bell(f, 0.09, 0.25) for f in (1047, 1319, 1568, 2093)], _bell(2637, 0.7, 0.3))
    s["coin"] = _dec(cat(osc(988, 0.04, "square", 0.25), osc(1319, 0.08, "square", 0.25)), 0.06) * 0.08
    s["heal"] = cat(*[_dec(osc(f, 0.05, "tri"), 0.05) for f in (523, 659, 784, 1047)]) * 0.22
    s["key"] = cat(*[_dec(osc(f, 0.04, "tri") + osc(f * 2, 0.04, "sine") * 0.3, 0.05) for f in (1760, 2217, 2637)]) * 0.2
    s["cycle"] = _dec(cat(osc(880, 0.025, "square", 0.25), osc(1320, 0.03, "square", 0.25)), 0.03) * 0.09
    s["empty"] = (osc(sweep(300, 120, 0.12), 0.12, "square", 0.5)) * expdecay(n(0.12), 0.04) * 0.1
    s["dash"] = smooth(noise(0.16), 5) * np.sin(np.linspace(0, np.pi, n(0.16))) * 0.5 \
        + osc(sweep(300, 900, 0.16), 0.16, "sine") * np.sin(np.linspace(0, np.pi, n(0.16))) * 0.08
    s["whoosh"] = smooth(noise(0.45), 9) * np.sin(np.linspace(0, np.pi, n(0.45))) ** 1.5 * 0.7
    s["doors"] = cat(smooth(noise(0.25), 14) * np.linspace(0.2, 1, n(0.25)) * 0.5,
                     (osc(sweep(120, 60, 0.12), 0.12, "square") * 0.4 + noise(0.12) * 0.4) * expdecay(n(0.12), 0.03)) * 0.4
    s["dodge"] = _dec(cat(osc(2093, 0.04, "square", 0.25), osc(2637, 0.04, "square", 0.25),
                          osc(3136, 0.06, "square", 0.25)), 0.08) * 0.1
    s["hurt"] = (osc(sweep(600, 120, 0.25), 0.25, "square", 0.5) * 0.6 + smooth(noise(0.25), 3) * 0.6) \
        * expdecay(n(0.25), 0.08) * 0.32
    tone = osc(1000, 0.7, "sine") * env(n(0.7), 0.005, None, 1.0, 0.08) * 0.35
    static = smooth(noise(0.7), 1) * np.linspace(1, 0, n(0.7)) ** 2 * 0.6
    s["bomb"] = (tone + static + (osc(sweep(400, 40, 0.7), 0.7, "saw") * expdecay(n(0.7), 0.2) * 0.4)) * 0.6
    s["applause"] = _claps(2.2, 2600, lambda k: min(1.0, k * 6) * (1 - k) ** 0.8) * 0.45
    s["laugh"] = _laugh()
    s["fanfare"] = cat(*[(osc(f, d, "saw") * 0.5 + osc(f * 1.005, d, "saw") * 0.5 + osc(f / 2, d, "square", 0.4) * 0.4)
                         * env(n(d), 0.01, 0.2, 0.6, 0.04) for f, d in ((523, 0.1), (659, 0.1), (784, 0.1), (1047, 0.45))]) * 0.12
    for i, f in enumerate((620, 700, 780, 860)):
        s["blip%d" % i] = osc(f, 0.028, "square", 0.5) * expdecay(n(0.028), 0.012) * 0.05
    return s


GAME_SHOW = {"scale": "major", "drums": "funk", "bass": "funk", "lead": 1.0, "arp": True}

SONGS = {
    "title": dict(GAME_SHOW, bpm=124, key="C", prog=["C", "Am", "F", "G", "C", "Am", "Dm", "G"], seed=501,
                  brass=0.045),
    "round0": dict(GAME_SHOW, bpm=132, key="F", prog=["F", "Dm", "Bb", "C", "F", "Dm", "Gm", "C"], seed=517,
                   brass=0.04),
    "round1": dict(GAME_SHOW, bpm=138, key="D", prog=["D", "Bm", "G", "A", "D", "Bm", "Em", "A"], seed=523,
                   brass=0.045),
    "round2": {"bpm": 142, "key": "A", "prog": ["Am", "F", "G", "Em", "Am", "F", "Dm", "E"], "seed": 541,
               "drums": "funk", "bass": "funk", "lead": 1.0, "arp": True, "brass": 0.04},
    "round3": {"bpm": 148, "key": "E", "prog": ["Em", "C", "D", "B", "Em", "C", "Am", "B"], "seed": 557,
               "drums": "break", "bass": "funk", "lead": 1.0, "arp": True, "brass": 0.035},
    "vault": dict(GAME_SHOW, bpm=168, key="G", prog=["G", "Em", "C", "D", "G", "Em", "C", "D"], seed=563,
                  drums="boss", brass=0.05),
    "boss": {"bpm": 160, "key": "B", "prog": ["Bm", "G", "Bm", "F#", "Em", "G", "F#", "F#"], "seed": 571,
             "drums": "boss", "bass": "funk", "lead": 1.0, "arp": True, "brass": 0.04},
    "final": {"bpm": 170, "key": "C#", "prog": ["C#m", "A", "B", "G#", "C#m", "A", "D", "G#"], "seed": 587,
              "drums": "boss", "lead": 1.0, "arp": True, "brass": 0.045, "pad": 0.03},
}

ALL_SONGS = ["title", "round0", "boss", "round1", "round2", "round3", "vault", "final"]


class Audio(base.Audio):
    def __init__(self, enabled=True):
        super().__init__(enabled, songs=SONGS, sfx=_sfx)
        if self.enabled:
            self.blips = [self.sounds["blip%d" % i] for i in range(4)]
