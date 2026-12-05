"""Sound for THIRD DIMENSION: OVERCLOCK's synthesizer with new effects and synthwave-leaning songs."""
import numpy as np

from overclock import audio as base
from overclock.audio import SR, cat, env, expdecay, noise, osc, smooth, sweep


def _dec(x, tau):
    """x with an exponential fade of time constant tau (sized to x, so joined notes line up)."""
    return x * expdecay(len(x), tau)


def _sfx():
    s = base._sfx()            # keep the franchise sounds (explosions, menus, bomb, 1UP...)
    n = lambda d: int(SR * d)
    s["laser"] = (osc(sweep(2400, 700, 0.07), 0.07, "square", 0.3) * 0.6
                  + osc(sweep(1800, 500, 0.07), 0.07, "saw") * 0.4) * expdecay(n(0.07), 0.022) * 0.13
    s["pellet"] = (smooth(noise(0.09), 2) * 0.9 + osc(sweep(300, 90, 0.09), 0.09, "square")) \
        * expdecay(n(0.09), 0.03) * 0.17
    s["arc"] = (np.sign(osc(sweep(90, 60, 0.12), 0.12, "sine")) * (noise(0.12) > 0.2) * 0.6
                + osc(sweep(1600, 300, 0.12), 0.12, "saw") * 0.3) * expdecay(n(0.12), 0.05) * 0.2
    s["roll"] = smooth(noise(0.34), 9) * np.sin(np.linspace(0, np.pi, n(0.34))) ** 1.5 * 0.9 \
        + osc(sweep(300, 900, 0.34), 0.34, "sine") * np.sin(np.linspace(0, np.pi, n(0.34))) * 0.12
    s["dodge"] = _dec(cat(osc(2093, 0.04, "square", 0.25), osc(2637, 0.04, "square", 0.25),
                          osc(3136, 0.06, "square", 0.25)), 0.08) * 0.1
    s["deflect"] = (osc(3000, 0.05, "tri") + osc(4500, 0.05, "sine") * 0.5) * expdecay(n(0.05), 0.015) * 0.12
    s["lockon"] = _dec(cat(osc(1320, 0.03, "square", 0.25), osc(1760, 0.05, "square", 0.25)), 0.04) * 0.09
    s["warp"] = (osc(sweep(110, 1760, 0.9, 0.6), 0.9, "saw") * 0.5 + smooth(noise(0.9), 4) * 0.3) \
        * env(n(0.9), 0.02, 0.5, 0.4, 0.2) * 0.32
    s["hurt"] = (osc(sweep(600, 120, 0.25), 0.25, "square", 0.5) * 0.6 + smooth(noise(0.25), 3) * 0.6) \
        * expdecay(n(0.25), 0.08) * 0.32
    s["gate"] = _dec(cat(osc(880, 0.05, "tri"), osc(1175, 0.05, "tri"), osc(1760, 0.09, "tri")), 0.1) * 0.2
    s["wall"] = (smooth(noise(0.3), 5) + osc(sweep(200, 50, 0.3), 0.3, "square") * 0.5) * expdecay(n(0.3), 0.1) * 0.4
    s["alarm"] = cat(osc(1046, 0.07, "square", 0.5), np.zeros(n(0.04)), osc(1046, 0.07, "square", 0.5)) * 0.07
    s["charge"] = osc(sweep(200, 1400, 0.8, 1.4), 0.8, "saw") * env(n(0.8), 0.05, None, 1.0, 0.05) * 0.1
    s["beam"] = (osc(sweep(140, 90, 0.7), 0.7, "saw") * 0.6 + smooth(noise(0.7), 3) * 0.5) * expdecay(n(0.7), 0.35) * 0.3
    s["sheet"] = (osc(sweep(900, 300, 0.25), 0.25, "saw") * 0.4 + smooth(noise(0.25), 2) * 0.3) * expdecay(n(0.25), 0.1) * 0.18
    s["pick"] = _dec(cat(osc(988, 0.04, "square", 0.25), osc(1319, 0.04, "square", 0.25),
                         osc(1976, 0.07, "square", 0.25)), 0.09) * 0.16
    return s


SONGS = {
    "title": {"bpm": 104, "key": "F#", "prog": ["F#m", "D", "A", "E", "F#m", "D", "B", "C#"], "seed": 303,
              "drums": "gated", "lead": 1.0, "arp": True, "pad": 0.05, "bass": "octave", "lead_wave": "saw",
              "lead_det": 0.006},
    "stage0": {"bpm": 128, "key": "A", "prog": ["Am", "F", "C", "G", "Am", "F", "G", "E"], "seed": 311,
               "drums": "gated", "lead": 1.0, "arp": True, "pad": 0.04, "bass": "octave", "lead_wave": "saw",
               "lead_det": 0.005},
    "stage1": {"bpm": 134, "key": "E", "prog": ["Em", "C", "D", "Bm", "Em", "C", "Am", "B"], "seed": 337,
               "drums": "gated", "lead": 1.0, "arp": True, "pad": 0.04, "bass": "octave"},
    "stage2": {"bpm": 118, "key": "D", "prog": ["Dm", "Bb", "F", "C", "Dm", "Bb", "Gm", "A"], "seed": 349,
               "drums": "gated", "lead": 1.0, "arp": True, "pad": 0.05, "bass": "octave", "lead_wave": "saw",
               "lead_det": 0.007},
    "stage3": {"bpm": 140, "key": "C", "prog": ["Cm", "Ab", "Bb", "Gm", "Cm", "Ab", "Fm", "G"], "seed": 367,
               "drums": "drive", "lead": 1.0, "arp": True, "pad": 0.035, "bass": "octave"},
    "stage4": {"bpm": 146, "key": "G", "prog": ["Gm", "Eb", "Bb", "F", "Gm", "Eb", "Cm", "D"], "seed": 389,
               "drums": "break", "lead": 1.0, "arp": True, "pad": 0.04, "bass": "octave", "lead_wave": "saw",
               "lead_det": 0.006},
    "boss": {"bpm": 160, "key": "B", "prog": ["Bm", "C", "Bm", "F#", "Em", "C", "F#", "F#"], "seed": 401,
             "drums": "boss", "lead": 1.0, "arp": True, "pad": 0.035, "bass": "octave"},
    "final": {"bpm": 168, "key": "C#", "prog": ["C#m", "D", "B", "G#", "C#m", "A", "D", "G#"], "seed": 419,
              "drums": "boss", "lead": 1.0, "arp": True, "pad": 0.04, "bass": "octave", "lead_wave": "saw",
              "lead_det": 0.006},
}

ALL_SONGS = ["title", "stage0", "boss", "stage1", "stage2", "stage3", "stage4", "final"]


class Audio(base.Audio):
    def __init__(self, enabled=True):
        super().__init__(enabled, songs=SONGS, sfx=_sfx)
