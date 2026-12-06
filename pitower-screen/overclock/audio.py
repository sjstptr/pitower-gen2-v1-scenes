"""Chiptune sound effects and music, synthesised with numpy at start-up (no audio files).

If there's no sound device (the Pi's case has no speaker), everything here quietly does nothing.
"""
import random

import numpy as np
import pygame

SR = 22050
_rng = np.random.default_rng(7)


def osc(freq, dur, wave="square", duty=0.5):
    n = int(SR * dur)
    if np.isscalar(freq):
        ph = np.arange(n) * freq / SR
    else:
        ph = np.cumsum(np.asarray(freq, np.float64)[:n]) / SR
    f = ph % 1.0
    if wave == "square":
        return np.where(f < duty, 1.0, -1.0)
    if wave == "tri":
        return 4 * np.abs(f - 0.5) - 1
    if wave == "saw":
        return 2 * f - 1
    return np.sin(2 * np.pi * ph)


def sweep(f0, f1, dur, curve=1.0):
    k = np.linspace(0, 1, int(SR * dur)) ** curve
    return f0 * (f1 / f0) ** k


def noise(dur):
    return _rng.uniform(-1, 1, int(SR * dur))


def smooth(x, n):
    """Cheap low-pass: moving average over n samples."""
    if n <= 1:
        return x
    c = np.cumsum(np.concatenate([[0.0], x]))
    out = (c[n:] - c[:-n]) / n
    return np.concatenate([out, np.zeros(n - 1)])


def env(n, attack=0.002, decay=None, sustain=1.0, release=0.02):
    e = np.ones(n) * sustain
    a = max(1, int(SR * attack))
    e[:a] = np.linspace(0, 1, a)[: n] if a <= n else np.linspace(0, 1, n)
    if decay:
        t = np.arange(n - a) / SR
        e[a:] = sustain + (1 - sustain) * np.exp(-t / decay)
    r = min(n, max(1, int(SR * release)))
    e[n - r:] *= np.linspace(1, 0, r)
    return e


def expdecay(n, tau):
    """n samples of exp(-t / tau)."""
    return np.exp(-np.arange(n) / (SR * tau))


def cat(*parts):
    return np.concatenate(parts)


def _sfx():
    s = {}
    n = lambda d: int(SR * d)
    s["pulse"] = osc(sweep(1400, 500, 0.05), 0.05, "square", 0.25) * expdecay(n(0.05), 0.018) * 0.16
    s["scatter"] = (smooth(noise(0.07), 2) * 0.8 + osc(sweep(400, 120, 0.07), 0.07, "square")) \
        * expdecay(n(0.07), 0.025) * 0.18
    s["rail"] = (osc(sweep(3000, 200, 0.22, 0.5), 0.22, "saw") * 0.7 + noise(0.22) * 0.35) \
        * expdecay(n(0.22), 0.07) * 0.32
    s["missile"] = smooth(noise(0.16), 6) * np.linspace(0.2, 1, n(0.16)) * expdecay(n(0.16), 0.08) * 0.7
    s["hit"] = osc(1900, 0.018, "square", 0.5) * expdecay(n(0.018), 0.006) * 0.06
    s["boom_s"] = (smooth(noise(0.22), 5) + osc(sweep(140, 40, 0.22), 0.22, "sine") * 0.8) \
        * expdecay(n(0.22), 0.07) * 0.42
    s["boom_m"] = (smooth(noise(0.45), 7) + osc(sweep(110, 30, 0.45), 0.45, "sine")) \
        * expdecay(n(0.45), 0.13) * 0.5
    crackle = noise(1.4) * (_rng.random(n(1.4)) < 0.03)
    s["boom_l"] = (smooth(noise(1.4), 12) * 1.2 + osc(sweep(90, 22, 1.4), 1.4, "sine") * 1.2 + crackle) \
        * expdecay(n(1.4), 0.4) * 0.55
    s["graze"] = osc(2600, 0.03, "sine") * expdecay(n(0.03), 0.01) * 0.07
    s["bit"] = cat(osc(1568, 0.025, "square", 0.25), osc(2093, 0.03, "square", 0.25)) \
        * expdecay(n(0.055), 0.03) * 0.05
    arp = [523, 659, 784, 1047, 1319]
    s["power"] = cat(*[osc(f, 0.055, "square", 0.25) * expdecay(n(0.055), 0.04) for f in arp]) * 0.2
    glitch = cat(*[osc(_rng.uniform(80, 900), 0.04, "square", 0.5) for _ in range(12)])
    s["bomb"] = cat((osc(sweep(900, 40, 0.5), 0.5, "saw") * 0.6 + smooth(noise(0.5), 3) * 0.8)
                    * expdecay(n(0.5), 0.25), glitch * expdecay(len(glitch), 0.2) * 0.5) * 0.45
    s["oc"] = (osc(sweep(220, 1760, 0.7, 0.7), 0.7, "saw") * 0.5 + osc(sweep(330, 2640, 0.7, 0.7), 0.7, "square", 0.25)
               * 0.3) * env(n(0.7), 0.01, 0.4, 0.4, 0.1) * 0.3
    s["death"] = cat(*[osc(f, 0.06, "square", 0.5) * 0.6 for f in (880, 660, 520, 390, 300, 220, 160, 110)]) \
        * expdecay(n(0.48), 0.25) * 0.35 + cat(smooth(noise(0.48), 4)) * expdecay(n(0.48), 0.15) * 0.3
    siren = cat(*[osc(f, 0.18, "square", 0.5) for f in (740, 554) * 4])
    s["warn"] = siren * 0.16
    s["menu"] = osc(990, 0.03, "square", 0.25) * expdecay(n(0.03), 0.015) * 0.12
    s["select"] = cat(osc(1047, 0.04, "square", 0.25), osc(1568, 0.07, "square", 0.25)) \
        * expdecay(n(0.11), 0.06) * 0.16
    sz = noise(0.5) * (0.3 + 0.7 * (_rng.random(n(0.5)) < 0.2))
    s["solder"] = np.diff(sz, prepend=0) * expdecay(n(0.5), 0.2) * 0.25
    s["oneup"] = cat(*[osc(f, 0.07, "square", 0.5) * expdecay(n(0.07), 0.08)
                       for f in (784, 988, 1175, 1568, 1319, 1568)]) * 0.2
    s["shield"] = osc(sweep(1200, 300, 0.25), 0.25, "tri") * expdecay(n(0.25), 0.08) * 0.35
    s["lock"] = osc(1760, 0.02, "square", 0.25) * expdecay(n(0.02), 0.01) * 0.07
    s["boss_shot"] = osc(sweep(500, 200, 0.06), 0.06, "square", 0.5) * expdecay(n(0.06), 0.02) * 0.07
    s["phase"] = (osc(sweep(80, 600, 0.6), 0.6, "saw") * 0.6 + smooth(noise(0.6), 4) * 0.4) \
        * env(n(0.6), 0.05, 0.3, 0.5, 0.2) * 0.35
    s["chain"] = osc(sweep(1500, 2500, 0.05), 0.05, "square", 0.25) * expdecay(n(0.05), 0.02) * 0.08
    s["pod"] = cat(osc(660, 0.04, "square", 0.25), osc(990, 0.05, "square", 0.25)) * expdecay(n(0.09), 0.05) * 0.14
    s["clank"] = (osc(2200, 0.03, "square", 0.5) * 0.5 + noise(0.03)) * expdecay(n(0.03), 0.008) * 0.06
    return s


# ---------------------------------------------------------------- music

NOTES = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7,
         "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}


def chord(name):
    """'Am' -> (root pitch class, [intervals])."""
    root = name[:2] if len(name) > 1 and name[1] in "#b" else name[:1]
    q = name[len(root):]
    iv = {"": [0, 4, 7], "m": [0, 3, 7], "dim": [0, 3, 6], "7": [0, 4, 7, 10], "m7": [0, 3, 7, 10],
          "sus": [0, 5, 7], "5": [0, 7, 12]}[q]
    return NOTES[root], iv


def mfreq(m):
    return 440.0 * 2 ** ((m - 69) / 12)


RHYTHMS = [
    [(0, 3), (3, 3), (6, 2), (8, 4), (12, 2), (14, 2)],
    [(0, 2), (2, 2), (4, 4), (8, 2), (10, 2), (12, 4)],
    [(0, 6), (6, 2), (8, 2), (10, 2), (12, 4)],
    [(0, 1), (2, 1), (4, 2), (6, 2), (8, 3), (11, 1), (12, 4)],
    [(0, 4), (4, 2), (6, 2), (8, 6), (14, 2)],
    [(0, 3), (3, 1), (4, 4), (8, 3), (11, 1), (12, 2), (14, 2)],
]

SONGS = {
    "title": {"bpm": 112, "key": "A", "prog": ["Am", "F", "C", "G", "Am", "F", "G", "E"], "seed": 3,
              "drums": "half", "lead": 0.8, "arp": True},
    "stage0": {"bpm": 150, "key": "E", "prog": ["Em", "C", "G", "D", "Em", "C", "Am", "B"], "seed": 11,
               "drums": "drive", "lead": 1.0, "arp": True},
    "stage1": {"bpm": 144, "key": "D", "prog": ["Dm", "Bb", "F", "C", "Gm", "Bb", "C", "A"], "seed": 23,
               "drums": "drive", "lead": 1.0, "arp": True},
    "stage2": {"bpm": 160, "key": "F#", "prog": ["F#m", "D", "A", "E", "F#m", "D", "E", "C#"], "seed": 37,
               "drums": "break", "lead": 1.0, "arp": True},
    "stage3": {"bpm": 152, "key": "C", "prog": ["Cm", "Ab", "Eb", "Bb", "Fm", "Ab", "Bb", "G"], "seed": 41,
               "drums": "drive", "lead": 1.0, "arp": True},
    "stage4": {"bpm": 166, "key": "B", "prog": ["Bm", "G", "D", "A", "Em", "G", "A", "F#"], "seed": 59,
               "drums": "break", "lead": 1.0, "arp": True},
    "boss": {"bpm": 172, "key": "A", "prog": ["Am", "Bb", "Am", "E", "Dm", "Bb", "E", "E"], "seed": 71,
             "drums": "boss", "lead": 1.0, "arp": True},
    "final": {"bpm": 178, "key": "C", "prog": ["Cm", "Db", "Bb", "G", "Cm", "Ab", "Db", "G"], "seed": 83,
              "drums": "boss", "lead": 1.0, "arp": True},
}


def _render(spec):
    r = random.Random(spec["seed"])
    bpm = spec["bpm"]
    step = 60.0 / bpm / 4
    prog = spec["prog"]
    bars = len(prog) * 2
    n_total = int(SR * step * 16 * bars)
    out = np.zeros(n_total + SR)
    key = NOTES[spec["key"]]
    scale = [0, 2, 4, 5, 7, 9, 11] if spec.get("scale") == "major" else [0, 2, 3, 5, 7, 8, 10]

    def put(start_step, sig, vol):
        i = int(start_step * step * SR)
        j = min(len(out), i + len(sig))
        out[i:j] += sig[: j - i] * vol

    def note(m, steps, wave, duty, vol, at, dec=None, sus=0.7, vib=0.0, det=0.0, att=0.004):
        dur = steps * step
        n = int(SR * dur)
        f = mfreq(m) * (1 + det)
        if vib:
            t = np.arange(n) / SR
            f = f * (1 + vib * np.sin(2 * np.pi * 5.5 * t) * np.clip((t - 0.12) * 6, 0, 1))
        sig = osc(f, dur, wave, duty) * env(n, att, dec, sus, min(0.03, dur / 3))
        put(at, sig, vol)

    # drums
    kick = osc(sweep(160, 42, 0.14), 0.14, "sine") * expdecay(int(SR * 0.14), 0.05)
    snare = (smooth(noise(0.14), 2) * 0.9 + osc(190, 0.14, "tri") * 0.4) * expdecay(int(SR * 0.14), 0.04)
    hat = np.diff(noise(0.035), prepend=0) * expdecay(int(SR * 0.035), 0.008)
    style = spec["drums"]
    if style == "gated":
        n_g = int(SR * 0.24)
        gated = (smooth(noise(0.24), 3) * 0.9 + osc(185, 0.24, "tri") * 0.3) * np.where(
            np.arange(n_g) < SR * 0.17, 0.9, np.linspace(0.9, 0, n_g))
    if style == "funk":
        ohat = np.diff(noise(0.12), prepend=0) * expdecay(int(SR * 0.12), 0.035)
    if style == "seek":                        # a hard drive's head: a tick, and a heavier clack
        click = np.diff(osc(sweep(3400, 2100, 0.012), 0.012, "square"), prepend=0) * expdecay(int(SR * 0.012), 0.003)
        clack = (smooth(noise(0.035), 2) * 0.7 + osc(sweep(1100, 520, 0.035), 0.035, "square") * 0.5) \
            * expdecay(int(SR * 0.035), 0.009)
        seeks = random.Random(spec["seed"] * 7 + 3)
    for bar in range(bars):
        b = bar * 16
        if style == "half":
            pats = {"k": [0, 10], "s": [8], "h": list(range(0, 16, 2))}
        elif style == "break":
            pats = {"k": [0, 6, 10], "s": [4, 12], "h": list(range(0, 16, 2)) + [15]}
        elif style == "boss":
            pats = {"k": [0, 4, 8, 12, 14], "s": [4, 12], "h": list(range(16))}
        elif style == "gated":                 # four on the floor, big snare (OVERCLOCK: THIRD DIMENSION)
            pats = {"k": [0, 4, 8, 12], "s": [4, 12], "h": list(range(16)), "big": True}
        elif style == "funk":                  # syncopated kick, ghost snares, open hats (OVERCLOCK: CACHE PRIZES)
            pats = {"k": [0, 3, 8, 10], "s": [4, 12], "g": [7, 9, 15], "o": [6, 14],
                    "h": [k for k in range(16) if k not in (6, 14)]}
        elif style == "seek":                  # drive-head clicks in bursts for hats (OVERCLOCK: DEFRAGGED)
            burst = seeks.choice(([1, 2, 3], [9, 10, 11], [5, 6, 13, 14], [2, 3, 10, 11], [13, 14, 15]))
            pats = {"k": [0, 7, 8, 11] if bar % 2 else [0, 8, 10], "s": [4, 12], "h": [2, 6, 10, 14],
                    "c": [k for k in range(16) if k % 4 == 0 or k in burst], "x": [k for k in burst if k % 2]}
        elif style == "march":                 # snare ruffs and rolls (OVERCLOCK: FRONT SIDE BUST)
            pats = {"k": [0, 6, 8] if bar % 2 else [0, 8, 11], "s": [4, 12], "h": list(range(0, 16, 2)),
                    "r": ([2.5, 3, 3.5] if bar % 2 == 0 else [10.5, 11, 11.5])
                    + ([12 + i * 0.5 for i in range(1, 8)] if bar % 4 == 3 else [])}
        else:
            pats = {"k": [0, 8, 10], "s": [4, 12], "h": list(range(0, 16, 2))}
        if bar % 8 == 7:
            pats["s"] = pats["s"] + [13, 14, 15]
        for k in pats["k"]:
            put(b + k, kick, 0.55)
        for k in pats["s"]:
            put(b + k, gated if pats.get("big") and k in (4, 12) else snare, 0.3)
        for k in pats["h"]:
            put(b + k, hat, 0.12 if k % 4 == 2 else 0.07)
        for k in pats.get("g", ()):
            put(b + k, snare, 0.07)
        for k in pats.get("o", ()):
            put(b + k, ohat, 0.1)
        for k in pats.get("c", ()):
            put(b + k, click, 0.2 if k % 4 else 0.12)
        for k in pats.get("x", ()):
            put(b + k, clack, 0.12)
        for i, k in enumerate(pats.get("r", ())):
            put(b + k, snare, 0.08 + 0.012 * i)

    # bass and arpeggio
    for bar in range(bars):
        root, iv = chord(prog[bar % len(prog)])
        base = 36 + ((root - 4) % 12) + 4      # around E2..D#3
        b = bar * 16
        if spec.get("bass") == "funk":         # popping funk bass: root, octave pops, a walk at the end
            for k, ln, up in ((0, 2, 0), (3, 1, 0), (6, 1, 12), (8, 2, 0), (10, 1, 7), (11, 1, 12), (13, 1, 10),
                              (14, 2, 0)):
                note(base + up, ln, "square", 0.3, 0.13, b + k, dec=0.06, sus=0.25)
                note(base + up - 12, ln, "tri", 0.5, 0.36, b + k, dec=0.09, sus=0.4)
        elif spec.get("bass") == "octave":     # pulsing synthwave bass: root and octave in eighths
            for k in range(0, 16, 2):
                m = base + (12 if k % 4 == 2 else 0)
                note(m, 2, "saw", 0.5, 0.16, b + k, dec=0.09, sus=0.35)
                note(m, 2, "saw", 0.5, 0.12, b + k, dec=0.09, sus=0.35, det=0.007)
                note(m - 12, 2, "tri", 0.5, 0.3, b + k, dec=0.12, sus=0.5)
        else:
            for k in range(0, 16, 2):
                m = base + (12 if k in (6, 14) else 0)
                note(m, 2, "tri", 0.5, 0.42, b + k, dec=0.12, sus=0.6)
                note(m, 1, "square", 0.5, 0.05, b + k, dec=0.04, sus=0.0)
        if spec.get("pad"):                    # slow detuned-saw chords, a bar at a time
            for i in iv[:3]:
                m = 60 + (root % 12) + i
                m = m - 12 if m > 71 else m
                for det in (-0.006, 0.006):
                    note(m, 16, "saw", 0.5, spec["pad"], b, sus=0.8, det=det, att=0.12)
        if spec.get("brass"):                  # brassy chord stabs on the off-beats
            for k in ((6, 14) if bar % 2 == 0 else (3, 10)):
                for i in iv[:3]:
                    m = 60 + (root % 12) + i
                    m = m - 12 if m > 71 else m
                    for det in (-0.005, 0.005):
                        note(m, 2, "saw", 0.5, spec["brass"], b + k, dec=0.08, sus=0.3, det=det, att=0.008)
        if spec["arp"]:
            tones = [60 + ((root - 0) % 12) + i for i in iv]
            tones = [t if t < 76 else t - 12 for t in tones]
            seq = tones + [tones[0] + 12] + tones[1:][::-1]
            for k in range(16):
                note(seq[k % len(seq)] + 12, 1, "square", 0.125, 0.045, b + k, dec=0.05, sus=0.2)

    # lead melody: motif A, A', B, A'' over each half of the progression
    if spec["lead"]:
        def pick(prev, root, iv, strong):
            chord_pcs = [(root + i) % 12 for i in iv]
            cands = []
            for m in range(64, 86):
                pc = m % 12
                if strong and pc not in chord_pcs:
                    continue
                if not strong and (pc - key) % 12 not in scale:
                    continue
                cands.append(m)
            cands.sort(key=lambda m: abs(m - prev) + r.random() * 3)
            return cands[0] if strong else r.choice(cands[:4])

        def phrase(start_bar, rhythm, contour_seed, end_root=False):
            rr = random.Random(contour_seed)
            prev = 72
            for bi in range(2):
                bar = start_bar + bi
                root, iv = chord(prog[bar % len(prog)])
                for j, (on, ln) in enumerate(rhythm):
                    strong = on in (0, 8) or ln >= 4
                    prev = pick(prev + rr.choice((-3, -2, -1, 1, 2, 3)), root, iv, strong)
                    if end_root and bi == 1 and j == len(rhythm) - 1:
                        prev = min((m for m in range(64, 86) if m % 12 == root), key=lambda m: abs(m - prev))
                    lw = spec.get("lead_wave", "square")
                    note(prev, ln, lw, 0.25, 0.17 if lw == "square" else 0.12, bar * 16 + on, dec=0.25, sus=0.55,
                         vib=0.006)
                    if spec.get("lead_det"):
                        note(prev, ln, lw, 0.25, 0.08, bar * 16 + on, dec=0.25, sus=0.55, vib=0.006,
                             det=spec["lead_det"])

        ra, rb = r.choice(RHYTHMS), r.choice(RHYTHMS)
        sa, sb = r.randrange(10 ** 6), r.randrange(10 ** 6)
        half = len(prog)
        for rep in range(2):
            base = rep * half
            plan = [(ra, sa, False), (ra, sa + 1, False), (rb, sb, False), (ra, sa, True)]
            for i in range(half // 2):
                rh, sd, end = plan[i % 4]
                if rep == 1 and i == 0:
                    sd += 7
                phrase(base + i * 2, rh, sd, end)

    out = out[:n_total]
    peak = np.max(np.abs(out)) or 1
    return out / peak * 0.8


def _jingle(kind):
    seq = {"clear": [(72, 1), (76, 1), (79, 1), (84, 3), (79, 1), (84, 5)],
           "over": [(76, 2), (72, 2), (69, 2), (64, 6)],
           "start": [(67, 1), (72, 1), (76, 1), (79, 1), (84, 4)]}[kind]
    step = 0.09
    parts = []
    for m, ln in seq:
        n = int(SR * ln * step)
        parts.append(osc(mfreq(m), ln * step, "square", 0.25) * env(n, 0.004, 0.15, 0.5, 0.02) * 0.25
                     + osc(mfreq(m - 12), ln * step, "tri") * env(n, 0.004, 0.2, 0.6, 0.02) * 0.3)
    return np.concatenate(parts + [np.zeros(int(SR * 0.3))])


class Audio:
    def __init__(self, enabled=True, songs=None, sfx=None):
        self.enabled = False
        self.songs = songs or SONGS
        self.music_vol, self.sfx_vol = 0.55, 0.8
        self.current = None
        self.last = {}
        self.frame = 0
        self._songs = {}
        self.quiet = False
        if not enabled:
            return
        try:
            pygame.mixer.quit()          # pygame.init() may have opened it with other settings
            pygame.mixer.init(SR, -16, 2, 512)
            pygame.mixer.set_num_channels(28)
            pygame.mixer.set_reserved(1)
            self.music_ch = pygame.mixer.Channel(0)
        except Exception:
            return
        self.enabled = True
        self.sounds = {k: self._sound(v) for k, v in (sfx or _sfx)().items()}
        for j in ("clear", "over", "start"):
            self.sounds["j_" + j] = self._sound(_jingle(j))

    @staticmethod
    def _sound(x):
        a = (np.clip(x, -1, 1) * 32000).astype(np.int16)
        return pygame.sndarray.make_sound(np.ascontiguousarray(np.column_stack([a, a])))

    def tick(self):
        self.frame += 1

    def play(self, name, vol=1.0, gap=2):
        """Play an effect; the same effect won't restart within `gap` ticks (stops shot spam)."""
        if not self.enabled or self.quiet or self.sfx_vol <= 0:
            return
        if self.frame - self.last.get(name, -99) < gap:
            return
        self.last[name] = self.frame
        s = self.sounds.get(name)
        if s:
            ch = s.play()
            if ch:
                ch.set_volume(min(1.0, vol * self.sfx_vol))

    def song(self, name):
        if not self.enabled:
            return
        if name == self.current:
            return
        self.current = name
        self.music_ch.stop()
        if name is None or self.quiet:
            return
        snd = self._songs.get(name)
        if snd is None:
            snd = self._songs[name] = self._sound(_render(self.songs[name]))
        self.music_ch.set_volume(self.music_vol)
        self.music_ch.play(snd, loops=-1)

    def jingle(self, name):
        if not self.enabled or self.quiet:
            return
        self.current = None
        self.music_ch.stop()
        self.music_ch.set_volume(self.music_vol)
        self.music_ch.play(self.sounds["j_" + name])

    def set_quiet(self, quiet):
        """Hush everything (an attract screen nobody's playing) without forgetting which song belongs on."""
        if quiet == self.quiet:
            return
        self.quiet = quiet
        if not self.enabled:
            return
        if quiet:
            self.music_ch.stop()
        elif self.current:
            name, self.current = self.current, None
            self.song(name)

    def close(self):
        """Stop all sound and let go of the audio device."""
        if self.enabled:
            self.enabled = False
            try:
                pygame.mixer.quit()
            except Exception:
                pass

    def set_music_vol(self, v):
        self.music_vol = v
        if self.enabled:
            self.music_ch.set_volume(v)

    def prerender(self, names):
        """Build songs ahead of time (call from a background thread)."""
        if not self.enabled:
            return
        for n in names:
            if n not in self._songs:
                try:
                    self._songs[n] = self._sound(_render(self.songs[n]))
                except Exception:
                    pass
