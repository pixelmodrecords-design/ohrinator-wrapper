#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OHRINATOR Instrument Engine – SEQUENCINATOR adapter v0.3.

Sound-source catalog taken from the OHRINATOR Wizard v11.32 catalog groups.
Wizard/MEL4/Drum logic stays outside this neutral sibling component.

Abweichungen dieser Paket-Kopie vom Original (vereinheitlichte Engine,
2026-12-19): Bei Additive Meow laeuft das Atemrauschen ueber einen
gesaeten RNG statt ungesaetem np.random.normal, damit die Katze
deterministisch rendert. Ausserdem sind die Output-Gains von Meow,
Church Bells und den PT-20-Instrumenten auf RMS-Mittel 0,085
kalibriert (Vel. 2, 0,5 s, MIDI 48/60/72) wie die anderen
Instrumente. Klangcharakter unveraendert.
"""
from __future__ import annotations

import math
import os
import tempfile
import wave
import numpy as np

SAMPLE_RATE = 44100
ENGINE_SOURCE = "OHRINATOR Wizard v11.32 · full sound-source catalog"

# Binding sound-source inventory from v11.32 V11_CATALOG_GROUPS, deduplicated.
# Roles/playstyles remain deliberately separate and are not exposed in v0.1.12.
INSTRUMENT_CATALOG = (
    # Tasteninstrumente
    ("piano", "Piano"),
    # Elektrische / elektronische Tasteninstrumente
    ("electric_piano", "E-Piano"),
    ("organ", "Organ"),
    ("rhodes", "Rhodes"),
    # Synthesizer
    ("acid_synth", "Acid Synth"),
    ("electronic_strings", "Electronic Strings"),
    ("legacy_pad", "Legacy Pad"),
    ("synth_bass", "Synth Bass"),
    ("synth_chords", "Synth Keys"),
    ("synth_lead", "Synth Lead"),
    ("synth_pluck", "Synth Pluck"),
    ("techno_synth", "Techno Synth"),
    ("meow_additive", "Additive Meow"),
    # Digital / Chiptune
    ("chip_bass", "Chip Bass"),
    ("chip_keys", "Chip Keys"),
    ("chip_synth", "Chip Synth"),
    ("church_bells", "Church Bells"),
    ("ek001_banjo", "EK-001 Banjo"),
    ("ek001_flute", "EK-001 Flute"),
    ("ek001_guitar", "EK-001 Guitar"),
    ("ek001_horn", "EK-001 Horn"),
    ("ek001_music_box", "EK-001 Music Box"),
    ("ek001_organ", "EK-001 Organ"),
    ("ek001_piano", "EK-001 Piano"),
    ("ek001_violin", "EK-001 Violin"),
    # Echte Saiteninstrumente
    ("clean_guitar", "Clean Guitar"),
    ("electric_bass", "E-Bass"),
    ("contrabass", "Kontrabass"),
    ("bossa_guitar", "Nylon Guitar"),
    ("rock_guitar", "Rock Guitar"),
    ("strings", "Strings"),
    # Blasinstrumente
    ("flute", "Flöte"),
    ("saxophone", "Saxophon"),
    # Weitere final abgenommene Instrumente
    ("voice_aah", "Voice AAH"),
    ("xylophone", "Xylophon"),
    # Casio PT-20 reconstructed additions
    ("pt20_piano", "PT-20 Piano"),
    ("pt20_organ", "PT-20 Organ"),
    ("pt20_flute", "PT-20 Flute"),
    ("pt20_guitar", "PT-20 Guitar"),
    ("pt20_violin", "PT-20 Violin"),
    ("pt20_harpsichord", "PT-20 Harpsichord"),
    ("pt20_horn", "PT-20 Horn"),
    ("pt20_banjo", "PT-20 Banjo"),
)
INSTRUMENTS = tuple(label for _, label in INSTRUMENT_CATALOG)
_LABEL_TO_ID = {label: iid for iid, label in INSTRUMENT_CATALOG}
# Backward-compatible visible labels from the pre-audit catalog.
_LABEL_TO_ID.update({
    "Bossa Guitar": "bossa_guitar",
    "Chip Chords": "chip_keys",
    "Mono Synth": "synth_lead",
})

# v11.32 canonical engine aliases.
ENGINE_ALIASES = {
    "clean_guitar": "electric_guitar",
    "rock_guitar": "electric_guitar",
    "bossa_guitar": "nylon_guitar",
    "mono_synth": "synth_lead",
    # Legacy visible labels remain accepted while the dropdown uses the audited names.
    "chip_chords": "chip_keys",
}

VELOCITY_GAIN = {1: 0.58, 2: 0.82, 3: 1.0}

# DAW-oriented technical output normalization. Applied after each instrument's
# existing synthesis; timbre, envelopes and velocity behavior remain untouched.
# Reference: velocity 2, 0.5 s notes at MIDI 48/60/72; target mean RMS 0.085.
# No musical boost cap is used. The only limiter is single-note headroom:
# velocity-3 peak <= 0.72 before track volume/mix processing.
INSTRUMENT_OUTPUT_GAIN = {
    "piano": 1.472,
    "electric_piano": 1.142,
    "organ": 0.903,
    "rhodes": 1.289,
    "acid_synth": 1.718,
    "electronic_strings": 1.257,
    "legacy_pad": 1.118,
    "synth_bass": 1.239,
    "synth_chords": 1.847,
    "synth_lead": 1.228,
    "synth_pluck": 2.157,
    "techno_synth": 0.818,
    "chip_bass": 0.574,
    "chip_keys": 0.574,
    "chip_synth": 0.574,
    "ek001_banjo": 0.615,
    "ek001_flute": 0.364,
    "ek001_guitar": 0.511,
    "ek001_horn": 0.306,
    "ek001_music_box": 0.611,
    "ek001_organ": 0.397,
    "ek001_piano": 0.404,
    "ek001_violin": 0.393,
    "clean_guitar": 1.417,
    "electric_bass": 1.072,
    "contrabass": 1.246,
    "bossa_guitar": 1.348,
    "rock_guitar": 1.109,
    "strings": 1.139,
    "flute": 0.910,
    "saxophone": 0.620,
    "voice_aah": 1.588,
    "xylophone": 1.000,
    # Church Bells nachkalibriert 2026-12-19: RMS-Mittel Vel. 2 war
    # 0,0612 bei Gain 1.000, Ziel 0,085 -> 1.388.
    "church_bells": 1.388,
    # Meow nachkalibriert 2026-12-19: RMS-Mittel Vel. 2 war 0,0712
    # bei Gain 1.150, Ziel 0,085 -> 1.374 (Paket-Kopie, s. Modulkopf).
    "meow_additive": 1.374,
    # PT-20 nachkalibriert 2026-12-19 (vorher alle Gain 1.000, d. h.
    # kein Eintrag): RMS-Mittel Vel. 2 lagen bei 0,089-0,178 statt
    # Ziel 0,085, die meisten also deutlich zu laut.
    "pt20_piano": 0.477,
    "pt20_organ": 0.951,
    "pt20_flute": 0.608,
    "pt20_guitar": 0.555,
    "pt20_violin": 0.608,
    "pt20_harpsichord": 0.742,
    "pt20_horn": 0.497,
    "pt20_banjo": 0.608,
}


def midi_to_frequency(midi: int) -> float:
    return 440.0 * (2.0 ** ((int(midi) - 69) / 12.0))


def _time(length):
    n = max(1, int(float(length) * SAMPLE_RATE))
    return np.arange(n, dtype=np.float64) / SAMPLE_RATE


def _env(length, attack=0.008, decay=0.12, sustain=0.55, release=0.12):
    n = max(1, int(float(length) * SAMPLE_RATE))
    e = np.ones(n) * sustain
    a = min(n, max(1, int(attack * SAMPLE_RATE)))
    d = min(max(0, n - a), max(1, int(decay * SAMPLE_RATE)))
    r = min(n, max(1, int(release * SAMPLE_RATE)))
    e[:a] = np.linspace(0, 1, a, endpoint=False)
    if d:
        e[a : a + d] = np.linspace(1, sustain, d, endpoint=False)
    e[-r:] *= np.linspace(1, 0, r)
    return e


def _norm(x, amp):
    p = float(np.max(np.abs(x))) if len(x) else 0.0
    return x * (amp / max(p, 1e-9)) if p > amp else x


def _partials(freq, t, parts, vibrato=0.0):
    phase_mod = vibrato * np.sin(2 * np.pi * 5.2 * t) if vibrato else 0.0
    return sum(a * np.sin(2 * np.pi * freq * k * t + phase_mod) for k, a in parts)


def _piano(freq, length, amp, kind="piano"):
    t = _time(length)
    if kind == "rhodes":
        parts = ((1, 1.0), (2, 0.55), (3, 0.20), (4, 0.07), (5, 0.02))
        s = _partials(freq, t, parts, 0.04)
        e = _env(length, 0.012, 0.20, 0.48, 0.16)
    elif kind == "electric":
        parts = ((1, 1.0), (2, 0.38), (3, 0.13), (4, 0.05))
        s = _partials(freq, t, parts, 0.025)
        s += 0.06 * np.sin(2 * np.pi * freq * 6 * t) * np.exp(-t * 18)
        e = _env(length, 0.006, 0.16, 0.52, 0.14)
    elif kind == "pop":
        parts = ((1, 1.0), (2, 0.42), (3, 0.16), (4, 0.07), (5, 0.025))
        s = _partials(freq, t, parts)
        s += 0.08 * np.sin(2 * np.pi * freq * 7 * t) * np.exp(-t * 22)
        e = _env(length, 0.004, 0.12, 0.42, 0.12)
    else:
        parts = (
            (1, 1.0),
            (2, 0.50),
            (3, 0.24),
            (4, 0.11),
            (5, 0.045),
            (6, 0.02),
        )
        s = _partials(freq, t, parts)
        s += 0.10 * np.sin(2 * np.pi * freq * 8 * t) * np.exp(-t * 25)
        e = _env(length, 0.003, 0.16, 0.38, 0.16)
    return _norm(s * e, amp)


def _organ(freq, length, amp):
    t = _time(length)
    s = _partials(freq, t, ((1, 1), (2, 0.55), (3, 0.30), (4, 0.18), (6, 0.09)))
    return _norm(s * _env(length, 0.018, 0.05, 0.88, 0.10), amp)


def _analog(freq, length, amp, kind="lead"):
    t = _time(length)
    ph = (freq * t) % 1.0
    saw = 2 * ph - 1
    sq = np.where(ph < 0.5, 1.0, -1.0)
    tri = 2 * np.abs(2 * ph - 1) - 1
    if kind == "bass":
        s = 0.58 * saw + 0.42 * sq
        e = _env(length, 0.004, 0.10, 0.68, 0.08)
    elif kind == "acid":
        s = 0.62 * saw + 0.25 * sq + 0.13 * np.sin(2 * np.pi * freq * 2 * t)
        sweep = np.exp(-t * 7.0)
        s *= 0.55 + 0.45 * sweep
        e = _env(length, 0.003, 0.07, 0.62, 0.06)
    elif kind == "pluck":
        s = 0.55 * sq + 0.45 * tri
        e = _env(length, 0.002, 0.10, 0.18, 0.08)
    elif kind == "keys":
        s = 0.52 * saw + 0.30 * tri + 0.18 * sq
        e = _env(length, 0.012, 0.15, 0.58, 0.13)
    else:
        s = 0.72 * saw + 0.28 * sq
        e = _env(length, 0.006, 0.08, 0.70, 0.08)
    return _norm(s * e, amp)


def _chip(freq, length, amp, kind="lead"):
    t = _time(length)
    ph = (freq * t) % 1.0
    duty = 0.5 if kind != "bass" else 0.25
    sq = np.where(ph < duty, 1.0, -1.0)
    if kind == "chords":
        sq = 0.70 * sq + 0.30 * np.where(((freq * 2 * t) % 1) < 0.5, 1, -1)
    e = _env(length, 0.002, 0.05, 0.76 if kind != "pluck" else 0.35, 0.04)
    return _norm(sq * e, amp)


def _bass(freq, length, amp, kind="electric"):
    t = _time(length)
    if kind == "contra":
        s = _partials(
            freq, t, ((1, 1), (2, 0.45), (3, 0.18), (4, 0.07))
        ) + 0.06 * np.sin(2 * np.pi * freq * 0.5 * t)
        e = _env(length, 0.008, 0.18, 0.50, 0.14)
    else:
        s = _partials(freq, t, ((1, 1), (2, 0.34), (3, 0.13), (4, 0.05)))
        s += 0.10 * np.sin(2 * np.pi * freq * 5 * t) * np.exp(-t * 22)
        e = _env(length, 0.004, 0.12, 0.54, 0.10)
    return _norm(s * e, amp)


def _guitar(freq, length, amp, kind="clean"):
    t = _time(length)
    if kind == "nylon":
        parts = ((1, 1), (2, 0.32), (3, 0.16), (4, 0.08), (5, 0.035))
        noise = (
            0.015
            * np.random.default_rng(0).standard_normal(len(t))
            * np.exp(-t * 28)
        )
        s = _partials(freq, t, parts) + noise
        e = _env(length, 0.002, 0.18, 0.34, 0.12)
    else:
        parts = ((1, 1), (2, 0.48), (3, 0.24), (4, 0.13), (5, 0.07))
        s = _partials(freq, t, parts)
        s += 0.06 * np.sin(2 * np.pi * freq * 8 * t) * np.exp(-t * 30)
        if kind == "rock":
            s = np.tanh(1.8 * s)
        e = _env(length, 0.002, 0.14, 0.40, 0.10)
    return _norm(s * e, amp)


def _wind(freq, length, amp, kind="flute"):
    t = _time(length)
    rng = np.random.default_rng(1)
    vib = np.sin(2 * np.pi * 5.1 * t)
    if kind == "sax":
        s = (
            np.sin(2 * np.pi * freq * t + 0.020 * vib)
            + 0.34 * np.sin(4 * np.pi * freq * t)
            + 0.13 * np.sin(6 * np.pi * freq * t)
        )
        breath = 0.020 * rng.standard_normal(len(t))
        e = _env(length, 0.035, 0.08, 0.72, 0.10)
    else:
        s = np.sin(2 * np.pi * freq * t + 0.035 * vib) + 0.12 * np.sin(
            4 * np.pi * freq * t
        )
        breath = 0.012 * rng.standard_normal(len(t))
        e = _env(length, 0.055, 0.07, 0.76, 0.12)
    return _norm((s + breath) * e, amp)


def _pad(freq, length, amp, kind="legacy"):
    t = _time(length)
    det = 2 ** (5 / 1200)
    if kind == "strings":
        s = (
            np.sin(2 * np.pi * freq * t)
            + 0.62 * np.sin(2 * np.pi * freq * det * t)
            + 0.34 * np.sin(4 * np.pi * freq * t)
        )
        e = _env(length, 0.12, 0.18, 0.78, 0.18)
    elif kind == "electronic":
        ph = (freq * t) % 1
        saw = 2 * ph - 1
        ph2 = (freq / det * t) % 1
        s = 0.58 * saw + 0.42 * (2 * ph2 - 1)
        e = _env(length, 0.10, 0.16, 0.80, 0.16)
    else:
        s = (
            np.sin(2 * np.pi * freq * t)
            + 0.48 * np.sin(2 * np.pi * freq * det * t)
            + 0.18 * np.sin(4 * np.pi * freq * t)
        )
        e = _env(length, 0.16, 0.16, 0.75, 0.20)
    return _norm(s * e, amp)


def _church_bells(freq, length, amp):
    t = _time(length)
    partials = (
        (1.00, 1.00),
        (2.01, 0.62),
        (2.76, 0.44),
        (3.91, 0.30),
        (5.04, 0.20),
        (6.80, 0.13),
        (8.21, 0.08),
    )
    s = sum(
        amount * np.sin(2 * np.pi * freq * ratio * t)
        for ratio, amount in partials
    )
    attack = 1.0 - np.exp(-t / 0.0018)
    decay = np.exp(-t / max(0.65, length * 0.48))
    slow_tail = np.exp(-t / max(1.2, length * 0.85))
    s *= attack
    s = 0.72 * s * decay + 0.28 * s * slow_tail
    s += 0.06 * np.sin(2 * np.pi * freq * 11.7 * t) * np.exp(-t / 0.22)
    return _norm(s, amp)


# --- Module 2: Additive Meow Synthesizer ---
def _smoothstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def _formant(freq, center, width):
    return np.exp(-0.5 * ((freq - center) / width) ** 2)


def _meow_additive(freq, length, amp):
    t = _time(length)
    u = t / max(length, 1e-6)

    ratio = np.where(
        u < 0.16,
        1.0 + 0.34 * u / 0.16,
        np.where(u < 0.36, 1.34, 1.34 - 0.43 * _smoothstep((u - 0.36) / 0.64)),
    )
    f_curve = (
        freq
        * (1.0 + (0.012 + 0.01 * _smoothstep(u)) * np.sin(2.0 * np.pi * 5.8 * t))
        * ratio
    )
    phase = np.cumsum(f_curve) / SAMPLE_RATE

    f1 = np.interp(u, [0.0, 0.28, 0.68, 1.0], [650, 1050, 820, 430])
    f2 = np.interp(u, [0.0, 0.28, 0.68, 1.0], [2100, 1750, 2050, 900])

    voice = np.zeros_like(t)
    for harmonic in range(1, 13):
        h_amp = harmonic**-0.92 * np.exp(-harmonic / 10.0)
        h_freq = harmonic * f_curve
        gain = (
            0.18
            + 0.92 * _formant(h_freq, f1, 170)
            + 0.70 * _formant(h_freq, f2, 300)
        )
        voice += h_amp * gain * np.sin(2.0 * np.pi * harmonic * phase)

    # Gesaeter RNG statt ungesaetem np.random.normal (Original):
    # gleiches Atemrauschen, aber deterministisch pro Render.
    noise = np.convolve(
        np.random.default_rng(20261219).standard_normal(len(t)),
        np.ones(5) / 5,
        mode="same",
    )
    breath = noise * (0.025 + 0.12 * _smoothstep((u - 0.42) / 0.58))
    env = _smoothstep(t / 0.055) * (1.0 - _smoothstep((u - 0.16) / 0.84))

    s = np.tanh((voice + breath) * env * 1.35)
    return _norm(s, amp)


# --- Final instrument additions / replacements · 03.09.2026 ---
EK001_BITLOOPS = {
    "music_box": "1100",
    "violin": "1111011101101010",
    "flute": "11110000",
    "organ": "1110101011001010",
    "guitar": "1111010010101110",
    "banjo": "11110000",
    "horn": "1111110000000000",
    "piano": "1111100000000000",
}


# --- Casio PT-20 reconstructed instrument additions -----------------------
PT20_BITLOOPS = {
    "piano": "1111100000000000",
    "organ": "1110101011001010",
    "flute": "11110000",
    "guitar": "1111010010101110",
    "violin": "1111011101101010",
    "harpsichord": "1100110011001100",
    "horn": "1111110000000000",
    "banjo": "11110000",
}
PT20_INSTRUMENTS = {
    "pt20_piano": "piano",
    "pt20_organ": "organ",
    "pt20_flute": "flute",
    "pt20_guitar": "guitar",
    "pt20_violin": "violin",
    "pt20_harpsichord": "harpsichord",
    "pt20_horn": "horn",
    "pt20_banjo": "banjo",
}


def _pt20(freq, length, velocity, name):
    n = max(1, int(length * SAMPLE_RATE))
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    x = _bitloop_wave(PT20_BITLOOPS[name], freq, n)
    vg = VELOCITY_GAIN.get(int(velocity), 0.82)
    decay = {
        "piano": 0.62,
        "organ": 0.12,
        "flute": 0.30,
        "guitar": 0.48,
        "violin": 0.38,
        "harpsichord": 0.22,
        "horn": 0.55,
        "banjo": 0.30,
    }[name]
    e = np.exp(-t / max(decay, 0.001))
    attack = min(n, max(1, int(0.003 * SAMPLE_RATE)))
    e[:attack] *= np.linspace(0, 1, attack, endpoint=False)
    release = min(n, max(1, int(0.035 * SAMPLE_RATE)))
    e[-release:] *= np.linspace(1, 0, release)
    if name in ("piano", "guitar", "violin", "harpsichord", "horn"):
        x = _onepole_lowpass(
            x,
            {
                "piano": 4200,
                "guitar": 5200,
                "violin": 5000,
                "harpsichord": 6500,
                "horn": 3600,
            }[name],
        )
    return x * e * (0.32 * vg)


def _bitloop_wave(pattern, freq, n):
    bits = np.array([1.0 if c == "1" else -1.0 for c in pattern], dtype=np.float64)
    pos = (
        np.arange(n, dtype=np.float64) * float(freq) * len(bits) / SAMPLE_RATE
    ) % len(bits)
    return bits[np.floor(pos).astype(np.int64)]


def _onepole_lowpass(x, fc):
    a = math.exp(-2.0 * math.pi * float(fc) / SAMPLE_RATE)
    y = np.empty_like(x, dtype=np.float64)
    z = 0.0
    b = 1.0 - a
    for i, v in enumerate(x):
        z = b * v + a * z
        y[i] = z
    return y


def _moving_lowpass(x, low=300.0, high=3000.0, rate=0.72):
    t = np.arange(len(x), dtype=np.float64) / SAMPLE_RATE
    lfo = (1.0 + np.sin(2 * np.pi * rate * t - np.pi / 2.0)) / 2.0
    cutoff = low * ((high / low) ** lfo)
    y = np.empty_like(x, dtype=np.float64)
    z1 = z2 = 0.0
    for i, v in enumerate(x):
        a = 1.0 - math.exp(-2.0 * math.pi * float(cutoff[i]) / SAMPLE_RATE)
        z1 += a * (v - z1)
        z2 += a * (z1 - z2)
        y[i] = z2
    return y


def _acid_final(freq, length, amp):
    t = _time(length)
    ph = (freq * t) % 1.0
    saw = 2 * ph - 1
    sq = np.where(ph < 0.5, 1.0, -1.0)
    raw = 0.62 * saw + 0.25 * sq + 0.13 * np.sin(2 * np.pi * freq * 2 * t)
    drive = 3.0
    d = np.tanh(raw * drive) / math.tanh(drive)
    f = _moving_lowpass(d, 300.0, 3000.0, 0.72)
    y = 0.88 * f + 0.12 * d
    y *= _env(length, 0.003, 0.07, 0.72, 0.06)
    return _norm(y, amp)


def _techno_final(freq, length, amp):
    t = _time(length)

    def saw(fr):
        return 2 * ((t * fr) % 1.0) - 1.0

    x = (
        1.00 * saw(freq)
        + 0.38 * saw(freq * 2 * 1.0045)
        + 0.28 * saw(freq * 3 * 0.995)
        + 0.20 * saw(freq * 4 * 1.007)
        + 0.13 * saw(freq * 5 * 0.992)
    )
    edge = x - np.r_[0.0, x[:-1]]
    x = np.tanh((0.68 * x + 1.25 * edge) * 1.65)
    x *= _env(length, 0.004, 0.025, 0.92, 0.025)
    return _norm(x, amp)


def _sax_final(freq, length, amp):
    t = _time(length)
    n = len(t)
    vib = 1.0 + 0.0025 * np.sin(2 * np.pi * 5.2 * t)
    phase = 2 * np.pi * np.cumsum(freq * vib * np.ones(n)) / SAMPLE_RATE
    x = (
        1.00 * np.sin(phase)
        + 0.48 * np.sin(2 * phase + 0.15)
        + 0.34 * np.sin(3 * phase + 0.35)
        + 0.18 * np.sin(4 * phase + 0.6)
        + 0.13 * np.sin(5 * phase + 0.9)
    )
    x += (
        0.34 * np.sin(phase - 0.25)
        + 0.18 * np.sin(0.5 * phase + 0.4)
        + 0.10 * np.sin(2 * phase + 1.1)
    )
    rng = np.random.default_rng(int(round(freq * 10)) & 0xFFFFFFFF)
    breath = rng.normal(0, 1, n)
    breath = np.r_[0.0, np.diff(breath)]
    x += 0.014 * breath
    x = np.tanh(x * 1.30) * _env(length, 0.035, 0.04, 0.94, 0.065)
    return _norm(x, amp)


def _xylophone_from_old_sax(freq, length, amp):
    t = _time(length)
    rng = np.random.default_rng(1)
    vib = np.sin(2 * np.pi * 5.1 * t)
    s = (
        np.sin(2 * np.pi * freq * t + 0.020 * vib)
        + 0.34 * np.sin(4 * np.pi * freq * t)
        + 0.13 * np.sin(6 * np.pi * freq * t)
    )
    breath = 0.020 * rng.standard_normal(len(t))
    e = _env(length, 0.035, 0.08, 0.72, 0.10)
    return _norm((s + breath) * e, amp)


def _iir_lfilter_biquad(x, b, a):
    y = np.zeros_like(x, dtype=np.float64)
    x1 = x2 = y1 = y2 = 0.0
    b0, b1, b2 = b
    _, a1, a2 = a
    for i, x0 in enumerate(x):
        y0 = b0 * x0 + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        y[i] = y0
        x2 = x1
        x1 = x0
        y2 = y1
        y1 = y0
    return y


def _aah_bandpass(x, fc, q):
    w = 2 * np.pi * fc / SAMPLE_RATE
    alpha = np.sin(w) / (2 * q)
    b = np.array([alpha, 0.0, -alpha]) / (1 + alpha)
    a = np.array([1.0, -2 * np.cos(w) / (1 + alpha), (1 - alpha) / (1 + alpha)])
    return _iir_lfilter_biquad(x, b, a)


def _voice_aah(freq, length, amp):
    freq *= 0.5
    n = max(16, int(length * SAMPLE_RATE))
    t = np.arange(n) / SAMPLE_RATE
    rng = np.random.default_rng(100)
    vib = 0.0038 * np.sin(2 * np.pi * 5.0 * t)
    f = freq * (1 + vib)
    phase = 2 * np.pi * np.cumsum(f) / SAMPLE_RATE
    src = np.zeros(n)
    for h in range(1, 14):
        src += np.sin(h * phase + 0.05 * h) / (h**1.12)
    src += 0.022 * rng.standard_normal(n)
    voice = np.zeros(n)
    for fc, gain, q in ((850, 1.00, 7), (1250, 0.82, 9), (2900, 0.62, 12), (3900, 0.22, 15)):
        voice += gain * _aah_bandpass(src, fc, q)
    voice = _onepole_lowpass(voice, 7200)
    attack = 0.055
    release = min(0.13, length * 0.30)
    env = np.minimum(1.0, t / attack)
    rs = max(0.0, length - release)
    env *= np.where(t < rs, 1.0, np.maximum(0.0, (length - t) / max(release, 1e-9)))
    voice = np.tanh(1.25 * voice) * env
    return _norm(voice, amp)


def _ek001(freq, length, velocity, name):
    gain = {
        "music_box": 0.30,
        "violin": 0.28,
        "flute": 0.30,
        "organ": 0.27,
        "guitar": 0.30,
        "banjo": 0.38,
        "horn": 0.34,
        "piano": 0.37,
    }[name]
    gain *= VELOCITY_GAIN.get(int(velocity), 0.82)
    n = max(1, int(length * SAMPLE_RATE))
    t = np.arange(n) / SAMPLE_RATE
    f = freq
    if name == "music_box":
        f *= 2.0
    elif name in ("horn", "piano"):
        f *= 0.5
    x = _bitloop_wave(EK001_BITLOOPS[name], f, n)
    if name == "music_box":
        e = np.exp(-t / 0.34)
        e *= np.minimum(1.0, t / 0.0015)
    elif name == "piano":
        e = np.exp(-t / 0.62)
        e *= np.minimum(1.0, t / 0.0035)
        x = _onepole_lowpass(x, 4200)
    elif name == "guitar":
        e = np.exp(-t / 0.55)
        e *= np.minimum(1.0, t / 0.0025)
    elif name == "flute":
        e = np.ones(n)
        a = min(n, max(1, int(0.018 * SAMPLE_RATE)))
        r = min(n, max(1, int(0.055 * SAMPLE_RATE)))
        e[:a] = np.linspace(0, 1, a, endpoint=False)
        e[-r:] *= np.linspace(1, 0, r)
    elif name == "violin":
        e = np.ones(n)
        a = min(n, max(1, int(0.025 * SAMPLE_RATE)))
        r = min(n, max(1, int(0.060 * SAMPLE_RATE)))
        e[:a] = np.linspace(0, 1, a, endpoint=False)
        e[-r:] *= np.linspace(1, 0, r)
    elif name == "organ":
        e = np.ones(n)
        a = min(n, max(1, int(0.012 * SAMPLE_RATE)))
        r = min(n, max(1, int(0.035 * SAMPLE_RATE)))
        e[:a] = np.linspace(0, 1, a, endpoint=False)
        e[-r:] *= np.linspace(1, 0, r)
    elif name == "horn":
        hold = min(0.65, length)
        e = np.ones(n)
        after = t > hold
        e[after] = np.exp(-(t[after] - hold) / 0.48)
        a = min(n, max(1, int(0.004 * SAMPLE_RATE)))
        e[:a] *= np.linspace(0, 1, a, endpoint=False)
    elif name == "banjo":
        local = np.mod(t, 1.0 / 8.0)
        pulse = np.where(local < 0.060, np.exp(-local / 0.027), 0.0)
        e = 0.18 + 0.82 * pulse
        edge = max(1, int(0.00035 * SAMPLE_RATE))
        edge = min(edge, n // 2 if n > 1 else 1)
        if edge > 0:
            e[:edge] *= np.linspace(0, 1, edge, endpoint=False)
            e[-edge:] *= np.linspace(1, 0, edge)
        dry = x * e * gain
        delay = int(0.008 * SAMPLE_RATE)
        slap = dry.copy()
        if delay < len(slap):
            slap[delay:] += 0.12 * dry[:-delay]
        peak = np.max(np.abs(dry)) + 1e-12
        p2 = np.max(np.abs(slap)) + 1e-12
        return slap * (peak / p2) * 1.06
    return x * e * gain


def _render_note_raw(instrument: str, midi: int, length: float, velocity: int = 2):
    iid = _LABEL_TO_ID.get(str(instrument), str(instrument))
    freq = midi_to_frequency(midi)
    amp = 0.24 * VELOCITY_GAIN.get(int(velocity), 0.82)
    if iid == "meow_additive":
        return _meow_additive(freq, length, amp)
    if iid == "electric_bass":
        return _bass(freq, length, amp, "electric")
    if iid == "contrabass":
        return _bass(freq, length, amp, "contra")
    if iid == "synth_bass":
        return _analog(freq, length, amp, "bass")
    if iid == "chip_bass":
        return _chip(freq, length, amp, "bass")
    if iid == "acid_synth":
        return _acid_final(freq, length, amp)
    if iid == "piano":
        return _piano(freq, length, amp, "piano")
    if iid == "electric_piano":
        return _piano(freq, length, amp, "electric")
    if iid == "rhodes":
        return _piano(freq, length, amp, "rhodes")
    if iid == "organ":
        return _organ(freq, length, amp)
    if iid == "synth_chords":
        return _analog(freq, length, amp, "keys")
    if iid == "chip_keys":
        return _chip(freq, length, amp, "lead")
    if iid == "chip_chords":
        return _chip(freq, length, amp, "chords")
    if iid == "clean_guitar":
        return _guitar(freq, length, amp, "clean")
    if iid == "rock_guitar":
        return _guitar(freq, length, amp, "rock")
    if iid == "bossa_guitar":
        return _guitar(freq, length, amp, "nylon")
    if iid == "synth_pluck":
        return _analog(freq, length, amp, "pluck")
    if iid == "saxophone":
        return _sax_final(freq, length, amp)
    if iid == "xylophone":
        return _xylophone_from_old_sax(freq, length, amp)
    if iid == "flute":
        return _wind(freq, length, amp, "flute")
    if iid in ("synth_lead", "mono_synth"):
        return _analog(freq, length, amp, "lead")
    if iid == "techno_synth":
        return _techno_final(freq, length, amp)
    if iid == "chip_synth":
        return _chip(freq, length, amp, "lead")
    if iid == "legacy_pad":
        return _pad(freq, length, amp, "legacy")
    if iid == "strings":
        return _pad(freq, length, amp, "strings")
    if iid == "electronic_strings":
        return _pad(freq, length, amp, "electronic")
    if iid == "voice_aah":
        return _voice_aah(freq, length, amp)
    if iid.startswith("ek001_"):
        return _ek001(freq, length, velocity, iid[6:])
    if iid == "church_bells":
        return _church_bells(freq, length, amp)
    if iid in PT20_INSTRUMENTS:
        return _pt20(freq, length, velocity, PT20_INSTRUMENTS[iid])
    return _piano(freq, length, amp, "piano")


def render_note(instrument: str, midi: int, length: float, velocity: int = 2):
    """Render one note and apply the shared per-instrument musical level trim."""
    iid = _LABEL_TO_ID.get(str(instrument), str(instrument))
    sig = _render_note_raw(instrument, midi, length, velocity)
    gain = INSTRUMENT_OUTPUT_GAIN.get(iid, 1.0)
    return np.asarray(sig, dtype=np.float64) * gain


def render_section(notes, instrument="Piano", bpm=125.0, swing=0.0, playstyle=""):
    bpm = max(30.0, min(300.0, float(bpm)))
    step_seconds = 60.0 / bpm / 4.0
    max_end_steps = 16
    for item in notes:
        if len(item) >= 4:
            max_end_steps = max(max_end_steps, int(item[1]) + max(1, int(item[3])))
    total_seconds = max_end_steps * step_seconds + 0.25
    out = np.zeros(max(1, int(total_seconds * SAMPLE_RATE)), dtype=np.float64)
    swing = max(0.0, min(0.49, float(swing)))
    for item in notes:
        if len(item) >= 4:
            midi, step, velocity, duration_steps = item[:4]
        else:
            midi, step, velocity = item[:3]
            duration_steps = 1
        step = int(step)
        duration_steps = max(1, int(duration_steps))
        offset = step * step_seconds + (
            step_seconds * swing if step % 2 else 0.0
        )
        iid = _LABEL_TO_ID.get(str(instrument), str(instrument))
        if duration_steps == 1:
            factor = (
                2.7
                if iid in ("legacy_pad", "strings", "electronic_strings")
                else 1.15
            )
            length = max(0.07, step_seconds * factor)
        else:
            release_margin = (
                0.20
                if iid in ("legacy_pad", "strings", "electronic_strings")
                else 0.08
            )
            length = max(0.07, step_seconds * duration_steps + release_margin)
        ps = str(playstyle or "").strip().lower()
        if ps in ("staccato", "stab"):
            length = max(0.045, min(length, step_seconds * 0.68))
        elif ps in ("legato", "sustain", "sustained chords", "swell"):
            length = max(length, step_seconds * duration_steps * 1.08)
        sig = render_note(instrument, int(midi), length, int(velocity))
        start = int(offset * SAMPLE_RATE)
        end = min(len(out), start + len(sig))
        if end > start:
            out[start:end] += sig[: end - start]
    peak = float(np.max(np.abs(out))) if len(out) else 0.0
    if peak > 0.92:
        out *= 0.92 / peak
    return out


def write_wav(samples, path, sample_rate=SAMPLE_RATE):
    pcm = np.clip(np.asarray(samples), -1, 1)
    pcm = (pcm * 32767).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(int(sample_rate))
        wf.writeframes(pcm.tobytes())
    return str(path)


def _android_play(path):
    errors = []
    abspath = os.path.abspath(path)
    try:
        from jnius import autoclass

        MediaPlayer = autoclass("android.media.MediaPlayer")
        player = MediaPlayer()
        player.setDataSource(abspath)
        player.prepare()
        player.start()
        return player
    except Exception as exc:
        errors.append("jnius: " + repr(exc))

    try:
        import androidhelper

        droid = androidhelper.Android()
        droid.mediaPlay(abspath)
        return droid
    except Exception as exc:
        errors.append("androidhelper: " + repr(exc))

    raise RuntimeError(
        "Interne Android-Wiedergabe nicht verfügbar · " + " | ".join(errors)
    )


def release_preview_player(player):
    if player is None:
        return
    try:
        if hasattr(player, "isPlaying") and player.isPlaying():
            player.stop()
    except Exception:
        pass
    try:
        if hasattr(player, "reset"):
            player.reset()
    except Exception:
        pass
    try:
        if hasattr(player, "release"):
            player.release()
            return
    except Exception:
        pass
    try:
        if hasattr(player, "mediaPlayClose"):
            player.mediaPlayClose()
    except Exception:
        pass


def preview_section(notes, instrument="Piano", bpm=125.0, swing=0.0, playstyle=""):
    samples = render_section(notes, instrument, bpm, swing, playstyle)
    path = os.path.join(
        tempfile.gettempdir(), "OHRINATOR_SEQUENCINATOR_PREVIEW.wav"
    )
    write_wav(samples, path)
    return path, _android_play(path)
