"""MarbleTone-Zusatzsounds, extrahiert aus marbletone_sound.py.

Herkunft: kptnnsss MarbleTone-Datei (marbletone_sound_0_l2mh.py,
1429 Zeilen) enthielt die komplette instrument_engine.py und
audio_engine.py eingebettet (alle 31 bzw. 26 Funktionen identisch) -
diese Doppelungen wurden NICHT uebernommen, sie leben weiter in den
vorhandenen Engine-Kopien. Hier stehen nur die Sounds, die es sonst
nirgends gab:

- 6 Instrumente: 4 MT-70-Presets (aus mt-70.py), Casio Honky Tonk
  (aus sf_realizator.py), Violine (aus ml_instruments.py).
- 14 SFX: die 12 registrierten Gamesounds plus tone und bass_fart.
  Auch die zwei sind Spiel-SFX; sie wurden von ausserhalb des Moduls
  aufgerufen (vermutlich objects.py) und stehen deshalb nicht in der
  SFX-Registry der MarbleTone-Datei (kptnnss, 2026-12-19).

Pygame-Befund: Die Synthese war schon immer NumPy bzw. reine
Sample-Mathematik; pygame steckte nur in der Ausgabeschicht
(pygame.mixer.Sound(buffer=...), get_*_sound, play). Dieses Modul
ist komplett pygame-frei und liefert float64-Arrays (mono, 44,1 kHz)
wie die anderen Engines. Die Original-SFX schrieben Mono-16-Bit-
Samples (struct '<h' pro Sample) durch soft_clip_sample()
(tanh(val*0.4)*32000); hier wird dieselbe Kurve als Float gerechnet
(tanh(val*0.4)*32000/32767), Klang und Parameter bleiben erhalten.

Velocity: MT-70 und Violine hatten keine, Casio eine eigene
0-127-Skala. Alle drei laufen jetzt ueber dieselbe Kurve wie die
Instrument-Engine (VELOCITY_GAIN 1:0.58, 2:0.82, 3:1.0).
Output-Gains sind auf denselben Zielmittelwert kalibriert wie die
43 Engine-Instrumente (RMS 0,085 bei Velocity 2, 0,5 s,
MIDI 48/60/72 gemittelt); Feintuning per Hoerprobe offen.

SFX-Pitch: Jedes SFX nimmt pitch in Halbtoenen (-24..+24, auch
float), relativ zum In-Game-Klang. Alle 14 SFX spielen
standardmaessig eine Oktave tiefer und doppelt so lang wie die rohe
Generator-Sequenz (SFX_BASE_PITCH = -12): kptnnss hat am
2026-12-19 per Ohr bestaetigt, dass sie im Spiel definitiv eine
Oktave tiefer gespielt haben (Mono-Buffer, Stereo-Mixer). Also:
pitch 0 = In-Game-Klang, pitch +12 = rohe Generator-Sequenz,
pitch -12 = zwei Oktaven unter der rohen Sequenz. Umsetzung als
Resampling (Abspielgeschwindigkeit), die Dauer skaliert mit. Bei
SFX mit frequency/root wirkt pitch zusaetzlich multiplikativ.
"""
from __future__ import annotations

import math
import random

import numpy as np

from . import instrument_engine as _ie

SAMPLE_RATE = 44100
VELOCITY_GAIN = _ie.VELOCITY_GAIN

# id -> (Label wie in MarbleTone, Kategorie, Art, Preset-Name)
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
    "violin_bowed": ("Violin", "MarbleTone (Violine)", "violin", None),
}

# Gemessen 2026-12-19, RMS-Mittel vor Gain (Vel. 2, 0,5 s,
# MIDI 48/60/72): Chorus 0,2239 / Jazz Organ 0,2438 / Wood Wind
# 0,2804 / Xylophone 0,1635 / Casio 0,3170 / Violine 0,4117.
# Gain = 0,085 / Mittel; danach Vel.-2-Mittel 0,085, Vel.-3-Peaks
# 0,17-0,48 (unter der 0,72-Headroom-Grenze der Engine).
OUTPUT_GAIN = {
    "mt70_chorus": 0.380,
    "mt70_jazz_organ_1": 0.349,
    "mt70_wood_wind": 0.303,
    "mt70_xylophone": 0.520,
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
                      "atk": .002, "dec": .28, "rate": 1.6},
}


def _mt70_render(freq, duration, preset_name, amp):
    """Additive MT-70-Synthese inkl. 8-Bit-Quantisierung (Original).

    Velocity wirkt als amp vor der Quantisierung, damit der
    Lo-Fi-Charakter bei leisen Stufen erhalten bleibt.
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
    """Zwei leicht verstimmte Klaviertoene (Casio-Preset 5).

    Original: velocity/127 als Pegel; jetzt amp aus der gemeinsamen
    Velocity-Kurve (vereinheitlicht).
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
    """Bogen-Violine: langsamer Einsatz, Vibrato, Korpus (Original).

    Nutzt _time/_env/_norm der Instrument-Engine statt eigener Kopien.
    Velocity wirkt ueber amp (Peak-Deckel wie bei den anderen).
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
    """Wie instrument_engine.render_note, fuer die 6 Zusatz-Instrumente."""
    if instrument_id not in INSTRUMENTS:
        raise ValueError(f"Unbekanntes MarbleTone-Instrument "
                         f"{instrument_id!r}. Bekannt: {sorted(INSTRUMENTS)}")
    if velocity not in VELOCITY_GAIN:
        raise ValueError(f"velocity muss 1-3 sein, ist {velocity!r}")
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
# Alle Generatoren liefern mono float64; die Soft-Clip-Kurve der
# Originale (tanh(val*0.4)*32000 als int16) wird als Float gerechnet.

def _soft_clip(values):
    return np.tanh(np.asarray(values, dtype=np.float64) * 0.4) \
        * (32000.0 / 32767.0)


def _t(duration):
    n = max(1, int(SAMPLE_RATE * duration))
    return np.arange(n, dtype=np.float64) / SAMPLE_RATE


def _phase(freqs):
    """Phasenakkumulation wie in den Original-Loops (erst addieren)."""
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
    # Registry-Default der MarbleTone war 3,0 s (Generator: 5,0 s).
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


_SCALE_INTERVALS = [0, 2, 4, 5, 7, 9, 11]   # Dur, wie im Original
ROOT_NOTE = 53                              # F3, Original-Default


def _sfx_fanfare(root=ROOT_NOTE, rng=None):
    """Victory-Fanfare: 4 Skalen-Toene + Schlussakkord (Original)."""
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


# id -> (Generator, Parameter-Spezifikation, Beschreibung, Legacy?)
# Parameter: name -> (Pflicht?, Default, Min, Max)
_FREQ = (True, None, 20.0, 12000.0)
SFX = {
    "pop": (_sfx_pop, {"duration": (False, 0.16, 0.01, 10.0)},
            "Platzen: Rausch-Pop mit fallendem Sinus", False),
    "collect_blip": (_sfx_collect_blip,
                     {"duration": (False, 0.18, 0.01, 10.0)},
                     "Aufsteigender Doppel-Blip (620/930 Hz)", False),
    "magnet_whirr": (_sfx_magnet_whirr,
                     {"duration": (False, 3.0, 0.01, 10.0)},
                     "Magnet-Surren, 90 Hz mit Vibrato", False),
    "high_tom": (_sfx_high_tom, {"duration": (False, 0.22, 0.01, 10.0)},
                 "Hohe Tom, Pitch faellt von 260 Hz", False),
    "scare": (_sfx_scare, {"duration": (False, 0.2, 0.01, 10.0)},
              "Hohes Quieken mit Vibrato", False),
    "super_end": (_sfx_super_end, {"duration": (False, 0.4, 0.01, 10.0)},
                  "Abfallender Glide (Superkraft verpufft)", False),
    "wall_tick": (_sfx_wall_tick, {"duration": (False, 0.06, 0.01, 10.0)},
                  "Kurzer Wand-Tick (1050/2600 Hz)", False),
    "regrow_chime": (_sfx_regrow_chime,
                     {"frequency": _FREQ,
                      "duration": (False, 0.55, 0.01, 10.0)},
                     "Weiche Glocke auf gegebener Frequenz", False),
    "explosion_puff": (_sfx_explosion_puff,
                       {"duration": (False, 0.38, 0.01, 10.0)},
                       "Gefiltertes Rausch-Puff mit Bass-Thump", False),
    "super_launch": (_sfx_super_launch,
                     {"duration": (False, 0.55, 0.01, 10.0)},
                     "Aufsteigender Launch-Sweep mit Rauschen", False),
    "fanfare": (_sfx_fanfare, {"root": (False, ROOT_NOTE, 24, 84)},
                "Victory-Fanfare (Dur-Skala ab root, Default F3)", False),
    "miss": (_sfx_miss, {"duration": (False, 0.2, 0.01, 10.0)},
             "Fallender Fehl-Ton", False),
    "tone": (_sfx_tone, {"frequency": _FREQ,
                         "duration": (False, 0.25, 0.01, 10.0)},
             "Spiel-SFX (von aussen aufgerufen): Sinus + Oktave, Decay", True),
    "bass_fart": (_sfx_bass_fart, {"frequency": _FREQ,
                                   "duration": (False, 0.4, 0.01, 10.0)},
                  "Spiel-SFX (von aussen aufgerufen): wobbelnder Bass", True),
}

# Feste Dauer der Fanfare (4x0,16 + 4x0,02 + 0,55), fuer Song-Ende.
FANFARE_SECONDS = 4 * 0.16 + 4 * 0.02 + 0.55

# Tonhoehen-Transposition aller SFX in Halbtoenen (Resampling).
# Basis: -12 = In-Game-Klang (eine Oktave unter der rohen
# Generator-Sequenz, doppelt so lang; von kptnnss per Ohr
# bestaetigt, 2026-12-19). Das pitch-Feld ist relativ dazu.
SFX_BASE_PITCH = -12.0
PITCH_MIN = -24.0
PITCH_MAX = 24.0
PITCH_DESCRIPTION = (
    "Halbtoene -24..+24 (auch float), relativ zum In-Game-Klang: "
    "pitch 0 = In-Game-Klang (eine Oktave tiefer und doppelt so "
    "lang wie die rohe Generator-Sequenz), pitch +12 = rohe "
    "Sequenz. Resampling, Dauer skaliert mit; wirkt bei "
    "frequency/root zusaetzlich multiplikativ.")


def _check_pitch(pitch) -> float:
    if isinstance(pitch, bool) or not isinstance(pitch, (int, float)) \
            or not math.isfinite(pitch) \
            or not PITCH_MIN <= pitch <= PITCH_MAX:
        raise ValueError(f"pitch muss Zahl {PITCH_MIN:g}..{PITCH_MAX:g} "
                         f"(Halbtoene) sein, ist {pitch!r}")
    return float(pitch)


def pitch_factor(pitch) -> float:
    """Abspielgeschwindigkeit inkl. Basis-Transposition.

    pitch ist relativ zum In-Game-Klang: pitch_factor(0) = 0.5
    (Oktave tiefer, doppelt so lang wie die rohe Sequenz),
    pitch_factor(12) = 1.0 (rohe Generator-Sequenz).
    """
    return 2.0 ** ((SFX_BASE_PITCH + _check_pitch(pitch)) / 12.0)


def _apply_pitch(signal, pitch):
    """Signal per Resampling transponieren; pitch 0 = In-Game-Klang."""
    factor = pitch_factor(pitch)
    if factor == 1.0:
        return signal
    new_len = max(1, int(round(len(signal) / factor)))
    positions = np.arange(new_len, dtype=np.float64) * factor
    return np.interp(positions, np.arange(len(signal)), signal)


def sfx_duration(name, params, pitch=0.0) -> float:
    """Dauer eines SFX in Sekunden, inkl. Pitch-Skalierung."""
    if name == "fanfare":
        seconds = FANFARE_SECONDS
    else:
        spec = SFX[name][1]["duration"]
        seconds = float(params.get("duration", spec[1]))
    return seconds / pitch_factor(pitch)


def render_sfx(name, rng=None, pitch=0.0, **params):
    """SFX als mono float64-Array. rng: random.Random fuer Rausch-SFX.

    pitch: Halbtoene -24..+24 relativ zum In-Game-Klang (pitch 0
    = eine Oktave unter der rohen Generator-Sequenz, pitch +12 =
    rohe Sequenz; Resampling, Dauer skaliert mit, siehe
    Modulkopf). Ohne rng deterministisch (fester Seed); der
    Renderer uebergibt einen aus dem Song-Seed abgeleiteten RNG.
    """
    pitch = _check_pitch(pitch)
    if name not in SFX:
        raise ValueError(f"Unbekanntes SFX {name!r}. Bekannt: {sorted(SFX)}")
    generator, spec, _desc, _legacy = SFX[name]
    unknown = set(params) - set(spec)
    if unknown:
        raise ValueError(f"SFX {name!r}: unbekannte Parameter "
                         f"{sorted(unknown)} (erlaubt: {sorted(spec)})")
    kwargs = {}
    for param, (required, default, lo, hi) in spec.items():
        if param in params:
            value = params[param]
            if not lo <= value <= hi:
                raise ValueError(f"SFX {name!r}: {param} muss {lo}..{hi} "
                                 f"sein, ist {value!r}")
            kwargs[param] = value
        elif required:
            raise ValueError(f"SFX {name!r}: Parameter {param!r} fehlt")
        else:
            kwargs[param] = default
    signal = np.asarray(
        generator(rng=rng if rng is not None else random.Random(12345),
                  **kwargs),
        dtype=np.float64)
    return _apply_pitch(signal, pitch)
