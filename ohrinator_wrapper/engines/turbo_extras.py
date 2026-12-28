"""Five voices taken over from midi_mashup_II_Turbo.py.

Origin: kptnnss's MIDI mashup script (SR 44100 there as here) had
synth voices that existed nowhere in the wrapper engine. Taken over
2026-12-28, synthesis parameters unchanged from the source
(synth_kalimba, synth_glocke, synth_fagott, synth_cello),
adapted to the wrapper conventions. The source synth_revbecken was
defined there but never placed in an arrangement, so the reverse
cymbal was rebuilt by ear the same day (see below):

- render_note(instrument_id, midi, length, velocity) like the other
  engines; length is the note length in seconds (incl. release).
  Kalimba/glockenspiel decay naturally within the note length
  (source ring-out 1.2 s / 1.5 s; give them long enough notes to
  ring, a 5 ms end fade avoids clicks when cut short).
- Velocity 1-3 through the shared curve (0.58/0.82/1.0).
- Output gains calibrated to RMS mean 0.085 at velocity 2, 0.5 s,
  MIDI 48/60/72, like all other instruments -- except the reverse
  cymbal: it is a transition effect, not an RMS-equal instrument.
  Its gain is set by peak instead (velocity-3 peak about 0.71,
  like the first version), because its sharp late swell would
  otherwise either clip or be inaudible for most of its length.
- Reverse cymbal: built by ear 2026-12-28 after measuring a CC0
  Freesound sample by Lynx_5969 (no sample in this package; the
  synthesis below is original). Uneven exponential swell, peak on
  the last sample, hard cut, no decay tail. Noise/partials are
  seeded (fixed RNG, like the Meow breath noise), so renders are
  deterministic. Its pitch is irrelevant: the note length is the
  swell time and the cut lands exactly at the end of the note.
"""
from __future__ import annotations

import numpy as np

from . import instrument_engine as _ie

SAMPLE_RATE = 44100
VELOCITY_GAIN = _ie.VELOCITY_GAIN

# id -> (label, category, description, playstyle)
INSTRUMENTS = {
    "kalimba": (
        "Kalimba", "Other instruments",
        "Thumb piano: soft plucked tines, warm fundamental with a "
        "short metallic shimmer, natural ring-out about 1.2 s given a long enough note.",
        "Interlocking plucked patterns, ostinatos and gentle "
        "melodies; let notes ring into each other, sparse bass "
        "notes under a repeating figure."),
    "glockenspiel": (
        "Glockenspiel", "Other instruments",
        "Bright metal bars (inharmonic partials 1/2.76/5.4/8.9), "
        "clear bell-like attack, ring-out about 1.5 s given a long enough note. Its own "
        "voice, not the MT-70 xylophone.",
        "Sparkling accents and high doubling of a melody; few "
        "notes, placed where they shine, velocity 1-2."),
    "bassoon": (
        "Bassoon", "Wind instruments",
        "Reed voice with strong odd/even harmonics and delayed "
        "vibrato, woody and slightly nasal.",
        "Warm bass lines and dry, characterful counter-melodies; "
        "sustained notes with small steps, staccato figures for "
        "comic effect."),
    "cello": (
        "Cello", "String instruments",
        "Bowed string voice, slow attack (70 ms), delayed "
        "vibrato, rich harmonic rolloff.",
        "Singing low melodies and sustained harmony lines; long "
        "notes, stepwise movement, leave room for the bow."),
    "reverse_cymbal": (
        "Reverse Cymbal", "Other instruments",
        "Metallic noise wash that stays quiet for most of the "
        "note, then swells sharply and unevenly up to a hard "
        "cut on the last sample -- no decay tail after it. "
        "Pitch is irrelevant; the note length is the swell "
        "time. Built by ear after measuring a CC0 Freesound "
        "sample by Lynx_5969; no sample in the package. Effect "
        "voice: gain set by peak (vel. 3 peak about 0.71), not "
        "RMS-equal like the other instruments.",
        "Transition effect: place the note so beat + beats lands "
        "exactly on the target beat (bar end, section start, "
        "drop, chorus); the swell sucks into it and the hard "
        "cut marks it. Nothing rings after the cut."),
}

# Measured 2026-12-28, mean RMS before gain (velocity 2, 0.5 s,
# MIDI 48/60/72): kalimba 0.2622 / glockenspiel 0.3077 /
# bassoon 0.4324 / cello 0.3110. Gain = 0.085 / mean;
# velocity-3 peaks after gain 0.27-0.52 (below the engine's 0.72
# headroom limit). Reverse cymbal is the documented exception:
# synth peak normalized to 0.95 before gain, gain 0.747 gives a
# velocity-3 peak of about 0.71 (same order as the first version);
# its RMS is deliberately not 0.085.
OUTPUT_GAIN = {
    "kalimba": 0.324,
    "glockenspiel": 0.276,
    "bassoon": 0.197,
    "cello": 0.273,
    "reverse_cymbal": 0.747,
}


def _tvec(n):
    return np.arange(n, dtype=np.float64) / SAMPLE_RATE


def _sus_env(t, dur, a, r, dec=0.0):
    env = np.minimum(1.0, t / a) * np.exp(-dec * t)
    env *= np.clip(1.0 - (t - dur) / r, 0.0, 1.0)
    return env


def _partials(f, ratios, amps, decs, laenge):
    t = _tvec(int(laenge * SAMPLE_RATE))
    y = np.zeros_like(t)
    for r, a, dk in zip(ratios, amps, decs):
        if f * r < SAMPLE_RATE * 0.45:
            y += a * np.sin(2 * np.pi * f * r * t) * np.exp(-dk * t)
    att = min(len(y), int(0.002 * SAMPLE_RATE))
    y[:att] *= np.linspace(0, 1, att)
    return y


def _end_fade(y):
    n = min(len(y), int(0.005 * SAMPLE_RATE))
    y[-n:] *= np.linspace(1, 0, n)
    return y


def _kalimba(f, dur):
    return _end_fade(_partials(f, [1, 2.0, 5.4], [1, .20, .25],
                               [5.0, 9.0, 14.0], dur))


def _glockenspiel(f, dur):
    return _end_fade(_partials(f, [1, 2.76, 5.4, 8.9],
                               [1, .50, .30, .15],
                               [4.0, 8.0, 12.0, 18.0], dur))


def _bassoon(f, dur):
    r = 0.08
    t = _tvec(int((dur + r) * SAMPLE_RATE))
    vib = 1.0 + 0.006 * np.sin(2 * np.pi * 5.0 * t) \
        * np.clip(t / 0.25, 0, 1)
    ph = 2 * np.pi * np.cumsum(f * vib) / SAMPLE_RATE
    amps = [1, .6, .8, .35, .5, .25, .3, .15, .15, .1]
    y = np.zeros_like(t)
    for h, a in enumerate(amps, start=1):
        if f * h < 12000:
            y += a * np.sin(h * ph)
    return y * 0.5 * _sus_env(t, dur, 0.04, r)


def _cello(f, dur):
    r = 0.15
    t = _tvec(int((dur + r) * SAMPLE_RATE))
    vib = 1.0 + 0.005 * np.sin(2 * np.pi * 5.2 * t) \
        * np.clip((t - 0.1) / 0.25, 0, 1)
    ph = 2 * np.pi * np.cumsum(f * vib) / SAMPLE_RATE
    y = np.zeros_like(t)
    for h in range(1, 15):
        if f * h < 10000:
            y += (1.0 / h ** 0.85) * np.sin(h * ph)
    return y * 0.45 * _sus_env(t, dur, 0.07, r)


def _reverse_cymbal(f, dur):
    # Pitch irrelevant; dur is the swell time, hard cut at dur.
    # Approved by ear 2026-12-28 ("Nachbau 5"): uneven exponential
    # swell, peak on the last sample, no decay tail.
    dur = max(dur, 0.4)
    n = int(dur * SAMPLE_RATE)
    t = _tvec(n)
    env = np.exp(4.5 * (t / dur - 1))
    rng = np.random.default_rng(20261228)
    noise = rng.standard_normal(n)
    spec = np.fft.rfft(noise)
    fr = np.fft.rfftfreq(n, 1 / SAMPLE_RATE)
    mask = np.exp(-0.5 * ((np.log2(np.maximum(fr, 1) / 5500)) / 1.0) ** 2)
    wash = np.fft.irfft(spec * mask, n)
    parts = np.zeros(n)
    for freq, amp in [(2760, .3), (3680, .5), (4225, .4),
                      (5235, .6), (6175, .8), (6730, .5),
                      (7115, .7), (7445, .5), (9310, .4)]:
        parts += amp * np.sin(2 * np.pi * freq * t
                              + rng.uniform(0, 6.28)) \
            * (0.7 + 0.3 * np.sin(2 * np.pi * rng.uniform(20, 60) * t))
    y = np.tanh((wash * 1.6 + parts * 0.12) * 1.3) * env
    return y / np.max(np.abs(y)) * 0.95


_SYNTHS = {
    "kalimba": _kalimba,
    "glockenspiel": _glockenspiel,
    "bassoon": _bassoon,
    "cello": _cello,
    "reverse_cymbal": _reverse_cymbal,
}


def render_note(instrument_id, midi, length, velocity=2):
    """Render one note, mono float64 at 44.1 kHz."""
    if instrument_id not in INSTRUMENTS:
        raise ValueError(
            f"unknown turbo instrument {instrument_id!r}. "
            f"Known: {sorted(INSTRUMENTS)}")
    if velocity not in VELOCITY_GAIN:
        raise ValueError(f"velocity must be 1-3, got {velocity!r}")
    freq = 440.0 * 2 ** ((midi - 69) / 12.0)
    sig = _SYNTHS[instrument_id](freq, float(length))
    return (np.asarray(sig, dtype=np.float64)
            * VELOCITY_GAIN[velocity] * OUTPUT_GAIN[instrument_id])
