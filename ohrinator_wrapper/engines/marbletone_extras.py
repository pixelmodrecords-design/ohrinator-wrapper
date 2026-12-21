"""MarbleTone extra sounds, extracted from marbletone_sound.py.

Origin: kptnnss's MarbleTone file (marbletone_sound_0_l2mh.py,
1429 lines) contained the complete instrument_engine.py and
audio_engine.py embedded (all 31 and 26 functions respectively
identical) - these duplicates were NOT carried over; they live on
in the existing engine copies. Only the sounds that existed
nowhere else are here:

- 6 instruments: 4 MT-70 presets (from mt-70.py), Casio Honky Tonk
  (from sf_realizator.py), violin (from ml_instruments.py).
- 14 SFX: the 12 registered game sounds plus tone and bass_fart.
  Those two are game SFX too; they were called from outside the
  module (presumably objects.py) and are therefore not in the
  MarbleTone file's SFX registry (kptnnss, 2026-12-19).

Pygame finding: the synthesis was always NumPy or pure sample
mathematics; pygame only sat in the output layer
(pygame.mixer.Sound(buffer=...), get_*_sound, play). This module
is completely pygame-free and returns float64 arrays (mono,
44.1 kHz) like the other engines. The original SFX wrote mono
16-bit samples (struct '<h' per sample) through soft_clip_sample()
(tanh(val*0.4)*32000); here the same curve is computed as float
(tanh(val*0.4)*32000/32767), sound and parameters are preserved.

Velocity: MT-70 and violin had none, Casio had its own 0-127
scale. All three now run through the same curve as the instrument
engine (VELOCITY_GAIN 1:0.58, 2:0.82, 3:1.0). Output gains are
calibrated to the same target mean as the 43 engine instruments
(RMS 0.085 at velocity 2, 0.5 s, averaged over MIDI 48/60/72);
fine-tuning by listening test still open.

SFX pitch: every SFX takes pitch in semitones (-24..+24, float
allowed), relative to the in-game sound. All 14 SFX play by
default one octave lower and twice as long as the raw generator
sequence (SFX_BASE_PITCH = -12): kptnnss confirmed by ear on
2026-12-19 that they definitely played one octave lower in the
game (mono buffers, stereo mixer). So: pitch 0 = in-game sound,
pitch +12 = raw generator sequence, pitch -12 = two octaves below
the raw sequence. Implemented as resampling (playback speed); the
duration scales with it. For SFX with frequency/root, pitch also
acts multiplicatively.
"""
from __future__ import annotations

import math
import random

import numpy as np

from . import instrument_engine as _ie

SAMPLE_RATE = 44100
VELOCITY_GAIN = _ie.VELOCITY_GAIN

# id -> (label as in MarbleTone, category, kind, preset name)
INSTRUMENTS = {
    "mt70_chorus": ("MT70 Chorus", "MarbleTone (MT-70)", "mt70", "Chorus"),
    "mt70_jazz_organ_1": ("MT70 Jazz Organ 1", "MarbleTone (MT-70)",
                          "mt70", "Jazz Organ 1"),
    "mt70_wood_wind": ("MT70 Wood Wind", "MarbleTone (MT-70)",
                       "mt70", "Wood Wind"),
    "mt70_xylophone": ("MT70 Xylophone", "MarbleTone (MT-70)",
                       "mt70", "Xylophone"),
    "casio_honky_tonk": ("Casio Honky Tonk", "MarbleTone (Casio)",
                         "casio", None),
    "violin_bowed": ("Violin", "MarbleTone (Violin)", "violin", None),
}

# Measured 2026-12-19, mean RMS before gain (velocity 2, 0.5 s,
# MIDI 48/60/72): Chorus 0.2239 / Jazz Organ 0.2438 / Wood Wind
# 0.2804 / Casio 0.3170 / violin 0.4117. Xylophone re-measured
# 2026-12-21 after retuning its preset rate 1.6 -> 1.0: 0.1650.
# Gain = 0.085 / mean; after that velocity-2 mean 0.085, velocity-3
# peaks 0.17-0.48 (below the engine's 0.72 headroom limit).
OUTPUT_GAIN = {
    "mt70_chorus": 0.380,
    "mt70_jazz_organ_1": 0.349,
    "mt70_wood_wind": 0.303,
    "mt70_xylophone": 0.515,
    "casio_honky_tonk": 0.268,
    "violin_bowed": 0.206,
}

_MT70_PRESETS = {
    "Chorus":        {"harms": [1, 2, 3, 4, 5],
                      "amps": [1.0, .55, .35, .18, .10],
                      "atk": .015, "dec": .35, "rate": 1.0},
    "Jazz Organ 1":  {"harms": [1, 2, 3, 4, 6, 8],
                      "amps": [.9, .6, .5, .3, .2, .12],
                      "atk": .01, "dec": .5, "rate": 1.0},
    "Wood Wind":     {"harms": [1, 2, 3, 5],
                      "amps": [1.0, .28, .4, .12],
                      "atk": .05, "dec": .4, "rate": 1.0},
    "Xylophone":     {"harms": [1, 2.76, 5.4, 8.9],
                      "amps": [1.0, .5, .25, .12],
                      "atk": .002, "dec": .28, "rate": 1.0},
}


def _mt70_render(freq, duration, preset_name, amp):
    """Additive MT-70 synthesis incl. 8-bit quantization (original).

    Velocity acts as amp before quantization, so the lo-fi
    character is preserved at quiet levels.
    """
    p = _MT70_PRESETS[preset_name]
    n = max(1, int(SAMPLE_RATE * duration))
    t = np.arange(n) / SAMPLE_RATE
    sig = np.zeros(n)
    for h, a in zip(p["harms"], p["amps"]):
        sig += a * np.sin(2 * np.pi * freq * h * p["rate"] * t)
    env = np.where(t < p["atk"], t / max(p["atk"], 1e-6),
                   np.exp(-(t - p["atk"]) / p["dec"]))
    sig = sig * env
    peak = np.max(np.abs(sig))
    if peak > 0:
        sig = sig / peak * 0.85 * amp
    return np.round(sig * 127) / 127


def _casio_honky_tonk(freq, duration, amp):
    """Two slightly detuned piano tones (Casio preset 5).

    Original: velocity/127 as level; now amp from the shared
    velocity curve (unified).
    """
    def _piano_tone(f):
        n = max(1, int(SAMPLE_RATE * duration))
        t = np.linspace(0, duration, n, endpoint=False)
        sig = np.zeros_like(t)
        inharmonicity = 0.0004
        for k in range(1, 13):
            fn = k * f * math.sqrt(1 + inharmonicity * (k ** 2))
            decay = np.exp(-t * (1.2 + 0.4 * k))
            sig += (1.0 / (k ** 1.1)) * decay * np.sin(2 * np.pi * fn * t)
        env = (1 - np.exp(-t * 200)) * np.exp(-t * 1.5)
        return sig * env * amp

    return 0.5 * (_piano_tone(freq) + _piano_tone(freq * 1.003))


def _violin_bowed(freq, duration, amp):
    """Bowed violin: slow onset, vibrato, body (original).

    Uses _time/_env/_norm from the instrument engine instead of its
    own copies. Velocity acts via amp (peak cap as with the others).
    """
    t = _ie._time(duration)
    vib_depth = .0045 * (1.0 - np.exp(-t / .25))
    f = freq * (1.0 + vib_depth * np.sin(2 * np.pi * 5.2 * t))
    phase = 2 * np.pi * np.cumsum(f) / SAMPLE_RATE
    s = (1.00 * np.sin(phase) + .55 * np.sin(2 * phase)
         + .32 * np.sin(3 * phase) + .20 * np.sin(4 * phase)
         + .12 * np.sin(5 * phase) + .07 * np.sin(6 * phase))
    s = np.tanh(1.15 * s)
    e = _ie._env(duration, .045, .12, .82, .18)
    return _ie._norm(s * e, amp)


def render_note(instrument_id, midi, length, velocity=2):
    """Like instrument_engine.render_note, for the 6 extra instruments."""
    if instrument_id not in INSTRUMENTS:
        raise ValueError(f"Unknown MarbleTone instrument "
                         f"{instrument_id!r}. Known: {sorted(INSTRUMENTS)}")
    if velocity not in VELOCITY_GAIN:
        raise ValueError(f"velocity must be 1-3, is {velocity!r}")
    _label, _category, kind, preset = INSTRUMENTS[instrument_id]
    freq = _ie.midi_to_frequency(midi)
    amp = VELOCITY_GAIN[velocity]
    if kind == "mt70":
        sig = _mt70_render(freq, length, preset, amp)
    elif kind == "casio":
        sig = _casio_honky_tonk(freq, length, amp)
    else:
        sig = _violin_bowed(freq, length, amp)
    return np.asarray(sig, dtype=np.float64) * OUTPUT_GAIN[instrument_id]


# ------------------------------------------------------------------ SFX
# All generators return mono float64; the originals' soft-clip curve
# (tanh(val*0.4)*32000 as int16) is computed as float.

def _soft_clip(values):
    return np.tanh(np.asarray(values, dtype=np.float64) * 0.4) \
        * (32000.0 / 32767.0)


def _t(duration):
    n = max(1, int(SAMPLE_RATE * duration))
    return np.arange(n, dtype=np.float64) / SAMPLE_RATE


def _phase(freqs):
    """Phase accumulation as in the original loops (add first)."""
    return 2 * np.pi * np.cumsum(freqs) / SAMPLE_RATE


def _noise(rng, n):
    return np.array([rng.random() * 2.0 - 1.0 for _ in range(n)])


def _sfx_tone(frequency, duration=0.25, rng=None):
    t = _t(duration)
    wave = (0.7 * np.sin(2 * np.pi * frequency * t)
            + 0.3 * np.sin(2 * np.pi * frequency * 2.0 * t)) \
        * np.exp(-6.0 * t)
    return _soft_clip(wave)


def _sfx_bass_fart(frequency, duration=0.4, rng=None):
    t = _t(duration)
    wobble = 1.0 + 0.1 * np.sin(2 * np.pi * 15 * t)
    wave = (0.6 * np.sin(2 * np.pi * frequency * wobble * t)
            + 0.4 * (2.0 * ((t * frequency) % 1.0) - 1.0)) \
        * np.exp(-4.5 * t)
    return _soft_clip(wave * 0.9)


def _sfx_magnet_whirr(duration=3.0, rng=None):
    # MarbleTone's registry default was 3.0 s (generator: 5.0 s).
    t = _t(duration)
    vibrato = 1.0 + 0.04 * np.sin(2 * np.pi * 6.0 * t)
    saw = 2.0 * ((t * 90.0 * 0.5 * vibrato) % 1.0) - 1.0
    wave = (0.7 * np.sin(2 * np.pi * 90.0 * vibrato * t)
            + 0.12 * np.sin(2 * np.pi * 180.0 * vibrato * t)
            + 0.06 * saw)
    fade = np.minimum(1.0, t / 0.2) \
        * np.minimum(1.0, np.maximum(0.0, duration - t) / 0.2)
    return _soft_clip(wave * 0.28 * fade)


def _sfx_high_tom(duration=0.22, rng=None):
    t = _t(duration)
    pitch = 260.0 * np.exp(-3.0 * t)
    return _soft_clip(np.sin(2 * np.pi * pitch * t) * np.exp(-9.0 * t))


def _sfx_collect_blip(duration=0.18, rng=None):
    t = _t(duration)
    freq = np.where(t < 0.07, 620.0, 930.0)
    phase = _phase(freq)
    env = np.minimum(1.0, t / 0.004) * np.exp(
        -11.0 * np.where(t < 0.07, t, t - 0.07))
    wave = (0.75 * np.sin(phase) + 0.25 * np.sin(2 * phase)) * env
    return _soft_clip(wave * 0.9)


def _sfx_pop(duration=0.16, rng=None):
    t = _t(duration)
    noise = _noise(rng, len(t))
    filtered = np.empty(len(t))
    last = 0.0
    for i, value in enumerate(noise):
        last += 0.45 * (value - last)
        filtered[i] = last
    body = np.sin(2 * np.pi * (520.0 * np.exp(-22.0 * t)) * t)
    env = np.minimum(1.0, t / 0.002) * np.exp(-26.0 * t)
    return _soft_clip((0.55 * filtered + 0.75 * body) * env * 0.9)


def _sfx_scare(duration=0.2, rng=None):
    t = _t(duration)
    x = t / duration
    freq = 1250.0 + 900.0 * np.sin(np.pi * x) \
        + 60.0 * np.sin(2 * np.pi * 28.0 * t)
    phase = _phase(freq)
    env = np.sin(np.pi * x) ** 0.6
    wave = (0.8 * np.sin(phase) + 0.2 * np.sin(2 * phase)) * env
    return _soft_clip(wave * 0.55)


def _sfx_super_end(duration=0.4, rng=None):
    t = _t(duration)
    phase = _phase(900.0 * np.exp(-3.2 * t) + 120.0)
    env = np.minimum(1.0, t / 0.01) * np.exp(-6.0 * t)
    wave = (0.8 * np.sin(phase) + 0.2 * np.sin(3 * phase)) * env
    return _soft_clip(wave * 0.6)


def _sfx_wall_tick(duration=0.06, rng=None):
    t = _t(duration)
    env = np.minimum(1.0, t / 0.001) * np.exp(-70.0 * t)
    wave = (0.8 * np.sin(2 * np.pi * 1050.0 * t)
            + 0.2 * np.sin(2 * np.pi * 2600.0 * t)) * env
    return _soft_clip(wave * 0.5)


def _sfx_regrow_chime(frequency, duration=0.55, rng=None):
    t = _t(duration)
    env = np.minimum(1.0, t / 0.006) * np.exp(-5.5 * t)
    wave = (0.65 * np.sin(2 * np.pi * frequency * t)
            + 0.22 * np.sin(2 * np.pi * frequency * 2.0 * t)
            + 0.13 * np.sin(2 * np.pi * frequency * 3.01 * t)) * env
    return _soft_clip(wave * 0.75)


def _sfx_explosion_puff(duration=0.38, rng=None):
    t = _t(duration)
    noise = _noise(rng, len(t))
    filtered = np.empty(len(t))
    last = 0.0
    for i, value in enumerate(noise):
        alpha = 0.55 * math.exp(-9.0 * t[i]) + 0.06
        last += alpha * (value - last)
        filtered[i] = last
    env = np.minimum(1.0, t / 0.008) * np.exp(-8.0 * t)
    thump = np.sin(2 * np.pi * (110.0 * np.exp(-7.0 * t)) * t)
    return _soft_clip((filtered * 1.2 + thump * 0.6) * env * 0.5)


def _sfx_super_launch(duration=0.55, rng=None):
    t = _t(duration)
    phase = _phase(180.0 + 1400.0 * (t / duration) ** 2)
    env = np.minimum(1.0, t / 0.01) * np.exp(-3.0 * t)
    noise = _noise(rng, len(t)) * 0.25 * np.exp(-9.0 * t)
    wave = (0.7 * np.sin(phase) + 0.2 * np.sin(2 * phase) + noise) * env
    return _soft_clip(wave * 0.9)


def _sfx_miss(duration=0.2, rng=None):
    t = _t(duration)
    phase = _phase(170.0 * np.exp(-4.0 * t) + 60.0)
    env = np.minimum(1.0, t / 0.005) * np.exp(-13.0 * t)
    return _soft_clip(0.9 * np.sin(phase) * env)


_SCALE_INTERVALS = [0, 2, 4, 5, 7, 9, 11]   # major, as in the original
ROOT_NOTE = 53                              # F3, original default


def _sfx_fanfare(root=ROOT_NOTE, rng=None):
    """Victory fanfare: 4 scale notes + final chord (original)."""
    scale = [root + octv * 12 + interval
             for octv in range(3) for interval in _SCALE_INTERVALS]
    notes = scale[:8]
    picks = [notes[i] for i in (0, min(2, len(notes) - 1),
                                min(4, len(notes) - 1),
                                min(7, len(notes) - 1))]
    parts = []
    for note in picks:
        parts.append(_sfx_tone(_ie.midi_to_frequency(note), 0.16))
        parts.append(np.zeros(int(SAMPLE_RATE * 0.02)))
    lead_freq = _ie.midi_to_frequency(picks[-1] + 12)
    bass_scale = [n - 24 for n in scale if 29 <= n - 24 <= 43]
    bass_freq = _ie.midi_to_frequency(rng.choice(bass_scale)) \
        if bass_scale else lead_freq / 4
    t = _t(0.55)
    chord = (0.5 * np.sin(2 * np.pi * lead_freq * t)
             + 0.5 * np.sin(2 * np.pi * bass_freq * t)) * np.exp(-2.6 * t)
    parts.append(_soft_clip(chord))
    return np.concatenate(parts)


# id -> (generator, parameter specification, description, legacy?)
# Parameters: name -> (required?, default, min, max)
_FREQ = (True, None, 20.0, 12000.0)
SFX = {
    "pop": (_sfx_pop, {"duration": (False, 0.16, 0.01, 10.0)},
            "Burst: noise pop with falling sine", False),
    "collect_blip": (_sfx_collect_blip,
                     {"duration": (False, 0.18, 0.01, 10.0)},
                     "Rising double blip (620/930 Hz)", False),
    "magnet_whirr": (_sfx_magnet_whirr,
                     {"duration": (False, 3.0, 0.01, 10.0)},
                     "Magnet whirr, 90 Hz with vibrato", False),
    "high_tom": (_sfx_high_tom, {"duration": (False, 0.22, 0.01, 10.0)},
                 "High tom, pitch falls from 260 Hz", False),
    "scare": (_sfx_scare, {"duration": (False, 0.2, 0.01, 10.0)},
              "High squeak with vibrato", False),
    "super_end": (_sfx_super_end, {"duration": (False, 0.4, 0.01, 10.0)},
                  "Falling glide (superpower fizzles out)", False),
    "wall_tick": (_sfx_wall_tick, {"duration": (False, 0.06, 0.01, 10.0)},
                  "Short wall tick (1050/2600 Hz)", False),
    "regrow_chime": (_sfx_regrow_chime,
                     {"frequency": _FREQ,
                      "duration": (False, 0.55, 0.01, 10.0)},
                     "Soft bell at the given frequency", False),
    "explosion_puff": (_sfx_explosion_puff,
                       {"duration": (False, 0.38, 0.01, 10.0)},
                       "Filtered noise puff with bass thump", False),
    "super_launch": (_sfx_super_launch,
                     {"duration": (False, 0.55, 0.01, 10.0)},
                     "Rising launch sweep with noise", False),
    "fanfare": (_sfx_fanfare, {"root": (False, ROOT_NOTE, 24, 84)},
                "Victory fanfare (major scale from root, default F3)", False),
    "miss": (_sfx_miss, {"duration": (False, 0.2, 0.01, 10.0)},
             "Falling miss tone", False),
    "tone": (_sfx_tone, {"frequency": _FREQ,
                         "duration": (False, 0.25, 0.01, 10.0)},
             "Game SFX (called from outside): sine + octave, decay", True),
    "bass_fart": (_sfx_bass_fart, {"frequency": _FREQ,
                                   "duration": (False, 0.4, 0.01, 10.0)},
                  "Game SFX (called from outside): wobbling bass", True),
}

# Fixed duration of the fanfare (4x0.16 + 4x0.02 + 0.55), for song end.
FANFARE_SECONDS = 4 * 0.16 + 4 * 0.02 + 0.55

# Pitch transposition of all SFX in semitones (resampling).
# Base: -12 = in-game sound (one octave below the raw generator
# sequence, twice as long; confirmed by kptnnss by ear,
# 2026-12-19). The pitch field is relative to that.
SFX_BASE_PITCH = -12.0
PITCH_MIN = -24.0
PITCH_MAX = 24.0
PITCH_DESCRIPTION = (
    "Semitones -24..+24 (float allowed), relative to the in-game "
    "sound: pitch 0 = in-game sound (one octave lower and twice as "
    "long as the raw generator sequence), pitch +12 = raw "
    "sequence. Resampling, duration scales with it; also acts "
    "multiplicatively on frequency/root.")


def _check_pitch(pitch) -> float:
    if isinstance(pitch, bool) or not isinstance(pitch, (int, float)) \
            or not math.isfinite(pitch) \
            or not PITCH_MIN <= pitch <= PITCH_MAX:
        raise ValueError(f"pitch must be a number {PITCH_MIN:g}..{PITCH_MAX:g} "
                         f"(semitones), is {pitch!r}")
    return float(pitch)


def pitch_factor(pitch) -> float:
    """Playback speed incl. base transposition.

    pitch is relative to the in-game sound: pitch_factor(0) = 0.5
    (one octave lower, twice as long as the raw sequence),
    pitch_factor(12) = 1.0 (raw generator sequence).
    """
    return 2.0 ** ((SFX_BASE_PITCH + _check_pitch(pitch)) / 12.0)


def _apply_pitch(signal, pitch):
    """Transpose the signal by resampling; pitch 0 = in-game sound."""
    factor = pitch_factor(pitch)
    if factor == 1.0:
        return signal
    new_len = max(1, int(round(len(signal) / factor)))
    positions = np.arange(new_len, dtype=np.float64) * factor
    return np.interp(positions, np.arange(len(signal)), signal)


def sfx_duration(name, params, pitch=0.0) -> float:
    """Duration of an SFX in seconds, incl. pitch scaling."""
    if name == "fanfare":
        seconds = FANFARE_SECONDS
    else:
        spec = SFX[name][1]["duration"]
        seconds = float(params.get("duration", spec[1]))
    return seconds / pitch_factor(pitch)


def render_sfx(name, rng=None, pitch=0.0, **params):
    """SFX as a mono float64 array. rng: random.Random for noise SFX.

    pitch: semitones -24..+24 relative to the in-game sound
    (pitch 0 = one octave below the raw generator sequence,
    pitch +12 = raw sequence; resampling, duration scales with it,
    see module header). Without rng it is deterministic (fixed
    seed); the renderer passes an RNG derived from the song seed.
    """
    pitch = _check_pitch(pitch)
    if name not in SFX:
        raise ValueError(f"Unknown SFX {name!r}. Known: {sorted(SFX)}")
    generator, spec, _desc, _legacy = SFX[name]
    unknown = set(params) - set(spec)
    if unknown:
        raise ValueError(f"SFX {name!r}: unknown parameters "
                         f"{sorted(unknown)} (allowed: {sorted(spec)})")
    kwargs = {}
    for param, (required, default, lo, hi) in spec.items():
        if param in params:
            value = params[param]
            if not lo <= value <= hi:
                raise ValueError(f"SFX {name!r}: {param} must be {lo}..{hi}, "
                                 f"is {value!r}")
            kwargs[param] = value
        elif required:
            raise ValueError(f"SFX {name!r}: parameter {param!r} is missing")
        else:
            kwargs[param] = default
    signal = np.asarray(
        generator(rng=rng if rng is not None else random.Random(12345),
                  **kwargs),
        dtype=np.float64)
    return _apply_pitch(signal, pitch)
