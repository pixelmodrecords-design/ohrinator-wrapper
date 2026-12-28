"""Catalog of the one engine: 54 instruments, 11 drum voices
(8 drum IDs), 6 styles, 14 SFX.

The catalog is the machine-readable truth for agents: anything not
listed here is rejected by validation (no silent engine fallbacks).
"""
from __future__ import annotations

from .engines import (audio_engine, instrument_engine,
                      marbletone_extras, turbo_extras)

SAMPLE_RATE = 44100

# Categories taken from the comment groups of INSTRUMENT_CATALOG.
_CATEGORIES = {
    "Keyboard instruments": ["piano"],
    "Electric/electronic keyboard instruments": [
        "electric_piano", "organ", "rhodes",
    ],
    "Synthesizer": [
        "acid_synth", "electronic_strings", "legacy_pad", "synth_bass",
        "synth_chords", "synth_lead", "synth_pluck", "techno_synth",
        "meow_additive",
    ],
    "Digital/Chiptune": [
        "chip_bass", "chip_keys", "chip_synth", "church_bells",
        "ek001_banjo", "ek001_flute", "ek001_guitar", "ek001_horn",
        "ek001_music_box", "ek001_organ", "ek001_piano", "ek001_violin",
    ],
    "String instruments": [
        "clean_guitar", "electric_bass", "contrabass", "bossa_guitar",
        "rock_guitar", "strings",
    ],
    "Wind instruments": ["flute", "saxophone"],
    "Other instruments": ["voice_aah", "xylophone"],
    "Casio PT-20 (reconstruction)": [
        "pt20_piano", "pt20_organ", "pt20_flute", "pt20_guitar",
        "pt20_violin", "pt20_harpsichord", "pt20_horn", "pt20_banjo",
    ],
}
_ID_TO_CATEGORY = {
    iid: cat for cat, ids in _CATEGORIES.items() for iid in ids
}

DRUMS = ("kick", "snare", "rim", "cowbell", "clap", "hat", "tom", "crash")
STYLES = tuple(audio_engine.STYLES)

# 11 percussive voices per style behind the 8 drum IDs: hat and tom
# carry variants (open hat, three tom tunings); the ghost snare is an
# articulation on top. Pattern rows exist for all 8 IDs, variant
# voices are individual events.
DRUM_VOICES = {
    "kick": ["kick"],
    "snare": ["snare", "snare (ghost: true)"],
    "rim": ["rim"],
    "cowbell": ["cowbell"],
    "clap": ["clap"],
    "hat": ["hat closed", "hat open (open: true)"],
    "tom": ["tom high (pitch: high)", "tom mid (pitch: mid)",
            "tom low (pitch: low)"],
    "crash": ["crash"],
}

# Optional drum parameters and for which drum the engine evaluates them.
DRUM_OPTIONS = {
    "open": {"drums": ["hat"], "type": "boolean",
             "description": "Open hi-hat (hat only)."},
    "ghost": {"drums": ["snare"], "type": "boolean",
              "description": "Ghost note (snare only)."},
    "pitch": {"drums": ["tom"], "type": "string",
              "enum": ["high", "mid", "low"],
              "description": "Tom tuning (tom only)."},
}

# EK-001 has only four reconstructed voices; the rest is silent there.
EK001_AUDIBLE = ("kick", "snare", "hat", "cowbell")


def instruments() -> list[dict]:
    """All 54 instruments (43 engine + 6 MarbleTone extras
    + 5 turbo extras)."""
    result = [
        {"id": iid, "label": label,
         "category": _ID_TO_CATEGORY.get(iid, "Other"),
         "source": "instrument_engine"}
        for iid, label in instrument_engine.INSTRUMENT_CATALOG
    ]
    result += [
        {"id": iid, "label": label, "category": category,
         "source": "marbletone_extras"}
        for iid, (label, category, _kind, _preset)
        in marbletone_extras.INSTRUMENTS.items()
    ]
    result += [
        {"id": iid, "label": label, "category": category,
         "description": description, "playstyle": playstyle,
         "source": "turbo_extras"}
        for iid, (label, category, description, playstyle)
        in turbo_extras.INSTRUMENTS.items()
    ]
    return result


def instrument_ids() -> set[str]:
    return ({iid for iid, _ in instrument_engine.INSTRUMENT_CATALOG}
            | set(marbletone_extras.INSTRUMENTS)
            | set(turbo_extras.INSTRUMENTS))


def resolve_instrument(name) -> str | None:
    """Instrument ID or label -> canonical ID, otherwise None."""
    if not isinstance(name, str):
        return None
    if name in instrument_ids():
        return name
    for inst in instruments():
        if name == inst["label"]:
            return inst["id"]
    return None


SFX = tuple(marbletone_extras.SFX)


def sfx_catalog() -> list[dict]:
    """All SFX with parameters (required/default/range) as dicts.

    pitch (semitones, resampling) works for every SFX and is
    therefore listed in the parameters of all of them.
    """
    result = []
    for sid, (_gen, spec, description, legacy) \
            in marbletone_extras.SFX.items():
        params = {"pitch": {
            "required": False, "default": 0,
            "min": marbletone_extras.PITCH_MIN,
            "max": marbletone_extras.PITCH_MAX,
            "description": marbletone_extras.PITCH_DESCRIPTION}}
        for param, (required, default, lo, hi) in spec.items():
            entry = {"required": required, "min": lo, "max": hi}
            if default is not None:
                entry["default"] = default
            params[param] = entry
        result.append({"id": sid, "description": description,
                       "legacy": legacy, "params": params,
                       "source": "marbletone_extras"})
    return result


def build_catalog() -> dict:
    """Complete catalog as a JSON-ready dict."""
    return {
        "catalog_version": "proof-slice-5",
        "sample_rate": SAMPLE_RATE,
        "channels": 2,
        "instruments": instruments(),
        "instrument_velocity": {
            "type": "integer", "min": 1, "max": 3, "default": 2,
            "description": "Velocity levels 1-3, shared curve "
                           "(0.58/0.82/1.0) incl. MT-70/violin/Casio.",
        },
        "drums": [
            {"id": drum,
             "voices": DRUM_VOICES[drum],
             "options": [opt for opt, spec in DRUM_OPTIONS.items()
                         if drum in spec["drums"]]}
            for drum in DRUMS
        ],
        # The 11 voices; ghost snare is an articulation, not counted.
        "drum_voices": [voice for drum in DRUMS
                        for voice in DRUM_VOICES[drum]
                        if not voice.startswith("snare (ghost")],
        "drum_styles": list(STYLES),
        "drum_velocity": {
            "type": "number", "min_exclusive": 0, "max": 1.5, "default": 1.0,
        },
        "drum_options": DRUM_OPTIONS,
        "sfx": sfx_catalog(),
        "notes": [
            "11 percussive voices per style behind 8 drum IDs: kick, "
            "snare, rim, cowbell, clap, hat closed, hat open "
            "(open: true), tom high/mid/low (pitch), crash, plus "
            "ghost snare (ghost: true) as articulation. Pattern rows "
            "exist for all 8 IDs; variant voices are individual "
            "events. Use the full kit, not just kick/snare/hat.",
            "Style 'ek001' has only kick, snare, closed hat, and cowbell; "
            "rim/clap/tom/crash and open hat are silent there (warning).",
            "'meow_additive' (Additive Meow) is deterministic "
            "(seeded breath RNG) and gain-calibrated to RMS 0.085 "
            "like the other instruments.",
            "All 14 SFX play one octave lower by default "
            "and twice as long as the raw generator sequence "
            "(in-game sound, confirmed by ear by kptnnss "
            "2026-12-19); tone/bass_fart are game SFX that were "
            "called from outside. SFX pitch (semitones "
            "-24..+24) is relative to that: pitch 0 = in-game sound, "
            "pitch +12 = raw sequence; resampling, duration scales.",
            "53 of 54 instruments are gain-calibrated to "
            "RMS mean 0.085 (vel. 2, 0.5 s, MIDI 48/60/72), "
            "most recently the turbo extras on 2026-12-28 "
            "(kalimba, glockenspiel, bassoon, cello). "
            "reverse_cymbal is the documented exception: a "
            "transition effect, gain set by peak (vel. 3 peak "
            "about 0.71), not RMS-equal.",
            "MarbleTone extras (6 instruments, 14 SFX) were extracted "
            "pygame-free; duplicates from the MarbleTone file were not "
            "taken over.",
            "Turbo extras kalimba, glockenspiel, bassoon and "
            "cello come from midi_mashup_II_Turbo.py. "
            "reverse_cymbal was rebuilt by ear 2026-12-28 after "
            "measuring a CC0 Freesound sample by Lynx_5969 (no "
            "sample in the package): quiet for most of the note, "
            "then a sharp uneven swell to a hard cut on the last "
            "sample, no decay tail. Place beat + beats exactly "
            "on the target beat. Its noise is seeded, renders "
            "stay deterministic.",
        ],
    }
