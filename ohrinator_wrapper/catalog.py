"""Katalog der einen Engine: 49 Instrumente, 8 Drums, 6 Styles, 14 SFX.

Der Katalog ist die maschinenlesbare Wahrheit fuer Agenten: Was hier nicht
steht, lehnt die Validierung ab (keine stillen Fallbacks der Engines).
"""
from __future__ import annotations

from .engines import audio_engine, instrument_engine, marbletone_extras

SAMPLE_RATE = 44100

# Kategorien aus den Kommentargruppen von INSTRUMENT_CATALOG uebernommen.
_CATEGORIES = {
    "Tasteninstrumente": ["piano"],
    "Elektrische/elektronische Tasteninstrumente": [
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
    "Saiteninstrumente": [
        "clean_guitar", "electric_bass", "contrabass", "bossa_guitar",
        "rock_guitar", "strings",
    ],
    "Blasinstrumente": ["flute", "saxophone"],
    "Weitere Instrumente": ["voice_aah", "xylophone"],
    "Casio PT-20 (Rekonstruktion)": [
        "pt20_piano", "pt20_organ", "pt20_flute", "pt20_guitar",
        "pt20_violin", "pt20_harpsichord", "pt20_horn", "pt20_banjo",
    ],
}
_ID_TO_CATEGORY = {
    iid: cat for cat, ids in _CATEGORIES.items() for iid in ids
}

DRUMS = ("kick", "snare", "rim", "cowbell", "clap", "hat", "tom", "crash")
STYLES = tuple(audio_engine.STYLES)

# Optionale Drum-Parameter und fuer welche Drum die Engine sie auswertet.
DRUM_OPTIONS = {
    "open": {"drums": ["hat"], "type": "boolean",
             "description": "Offene Hi-Hat (nur hat)."},
    "ghost": {"drums": ["snare"], "type": "boolean",
              "description": "Ghost-Note (nur snare)."},
    "pitch": {"drums": ["tom"], "type": "string",
              "enum": ["high", "mid", "low"],
              "description": "Tom-Stimmung (nur tom)."},
}

# EK-001 hat nur vier rekonstruierte Stimmen; der Rest ist dort stumm.
EK001_AUDIBLE = ("kick", "snare", "hat", "cowbell")


def instruments() -> list[dict]:
    """Alle 49 Instrumente (43 Engine + 6 MarbleTone-Extras)."""
    result = [
        {"id": iid, "label": label,
         "category": _ID_TO_CATEGORY.get(iid, "Sonstige"),
         "source": "instrument_engine"}
        for iid, label in instrument_engine.INSTRUMENT_CATALOG
    ]
    result += [
        {"id": iid, "label": label, "category": category,
         "source": "marbletone_extras"}
        for iid, (label, category, _kind, _preset)
        in marbletone_extras.INSTRUMENTS.items()
    ]
    return result


def instrument_ids() -> set[str]:
    return ({iid for iid, _ in instrument_engine.INSTRUMENT_CATALOG}
            | set(marbletone_extras.INSTRUMENTS))


def resolve_instrument(name) -> str | None:
    """Instrumenten-ID oder Label -> kanonische ID, sonst None."""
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
    """Alle SFX mit Parametern (Pflicht/Default/Bereich) als Dicts.

    pitch (Halbtoene, Resampling) geht bei jedem SFX und steht
    deshalb bei allen in den Parametern.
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
    """Vollstaendiger Katalog als JSON-faehiges Dict."""
    return {
        "catalog_version": "proof-slice-3",
        "sample_rate": SAMPLE_RATE,
        "channels": 2,
        "instruments": instruments(),
        "instrument_velocity": {
            "type": "integer", "min": 1, "max": 3, "default": 2,
            "description": "Velocity-Stufen 1-3, gemeinsame Kurve "
                           "(0.58/0.82/1.0) inkl. MT-70/Violine/Casio.",
        },
        "drums": [
            {"id": drum,
             "options": [opt for opt, spec in DRUM_OPTIONS.items()
                         if drum in spec["drums"]]}
            for drum in DRUMS
        ],
        "drum_styles": list(STYLES),
        "drum_velocity": {
            "type": "number", "min_exclusive": 0, "max": 1.5, "default": 1.0,
        },
        "drum_options": DRUM_OPTIONS,
        "sfx": sfx_catalog(),
        "notes": [
            "Style 'ek001' hat nur kick, snare, geschlossene hat und cowbell; "
            "rim/clap/tom/crash und offene hat sind dort stumm (Warnung).",
            "'meow_additive' (Additive Meow) ist deterministisch "
            "(gesaeter Atem-RNG) und gain-kalibriert auf RMS 0,085 "
            "wie die anderen Instrumente.",
            "Alle 14 SFX spielen standardmaessig eine Oktave tiefer "
            "und doppelt so lang wie die rohe Generator-Sequenz "
            "(In-Game-Klang, von kptnnss per Ohr bestaetigt "
            "2026-12-19); tone/bass_fart sind Spiel-SFX, die von "
            "ausserhalb aufgerufen wurden. SFX-pitch (Halbtoene "
            "-24..+24) ist relativ dazu: pitch 0 = In-Game-Klang, "
            "pitch +12 = rohe Sequenz; Resampling, Dauer skaliert.",
            "Alle 49 Instrumente sind gain-kalibriert auf "
            "RMS-Mittel 0,085 (Vel. 2, 0,5 s, MIDI 48/60/72), "
            "zuletzt PT-20 und Church Bells am 2026-12-19.",
            "MarbleTone-Extras (6 Instrumente, 14 SFX) sind pygame-frei "
            "extrahiert; Doppelungen der MarbleTone-Datei wurden nicht "
            "uebernommen.",
        ],
    }
