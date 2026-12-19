"""YAML-Songformat: Laden, strenge Validierung, kanonische JSON-Form.

Grundregel (Design v0.3): Keine stillen Fallbacks. Unbekannte Schluessel,
Instrumente, Drums, Styles oder Noten sind Fehler mit Pfadangabe, z. B.
``tracks[1].events[3].note: unbekannte Note 'H2'``. Dokumentierte Defaults
(gain, pan, velocity, style, seed) sind dagegen Teil des Formats.
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml

from . import catalog

TOP_KEYS = {"title", "bpm", "seed", "tracks"}
TRACK_KEYS = {"name", "type", "instrument", "style", "gain", "pan",
              "events", "pattern", "steps_per_beat", "repeat"}
INSTRUMENT_EVENT_KEYS = {"beat", "note", "chord", "beats", "velocity"}
DRUM_EVENT_KEYS = {"beat", "drum", "velocity", "open", "ghost", "pitch"}
SFX_EVENT_KEYS = {"beat", "sfx", "gain", "pitch", "frequency",
                  "duration", "root"}

_NOTE_RE = re.compile(r"^([A-G])(#|b)?(-?\d)$")
_SEMITONES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
_NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

# Pattern-Zeichen -> Drum-Velocity. '.' und '-' sind Pausen.
PATTERN_VELOCITY = {"x": 0.9, "X": 1.2, "o": 0.45}
PATTERN_REST = {".", "-"}
ALLOWED_STEPS_PER_BEAT = (1, 2, 3, 4, 6, 8)


class SongValidationError(ValueError):
    """Validierungsfehler mit Liste aller gefundenen Probleme."""

    def __init__(self, errors: list[str]):
        self.errors = list(errors)
        super().__init__("\n".join(self.errors))


def note_to_midi(note) -> int | None:
    """'C4'/'F#3'/'Bb2' oder MIDI-Zahl -> MIDI-Nummer, sonst None."""
    if isinstance(note, bool):
        return None
    if isinstance(note, int):
        return note if 0 <= note <= 127 else None
    if not isinstance(note, str):
        return None
    match = _NOTE_RE.match(note.strip())
    if not match:
        return None
    letter, accidental, octave = match.groups()
    midi = (int(octave) + 1) * 12 + _SEMITONES[letter]
    if accidental == "#":
        midi += 1
    elif accidental == "b":
        midi -= 1
    return midi if 0 <= midi <= 127 else None


def midi_to_name(midi: int) -> str:
    return f"{_NOTE_NAMES[midi % 12]}{midi // 12 - 1}"


def load_song(path) -> dict:
    """YAML-Datei laden (nur Parsen, keine Validierung)."""
    text = Path(path).read_text(encoding="utf-8")
    data = yaml.safe_load(text)
    if not isinstance(data, dict):
        raise SongValidationError(
            [f"{path}: Song muss ein YAML-Mapping sein (title/bpm/tracks)."])
    return data


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _check_unknown_keys(obj, allowed, path, errors):
    for key in obj:
        if key not in allowed:
            errors.append(
                f"{path}.{key}: unbekannter Schluessel "
                f"(erlaubt: {', '.join(sorted(allowed))})")


def _number_field(obj, key, path, errors, default, lo, hi,
                  lo_exclusive=False):
    if key not in obj:
        return default
    value = obj[key]
    if not _is_number(value):
        errors.append(f"{path}.{key}: muss eine Zahl sein, ist {value!r}")
        return default
    too_low = value <= lo if lo_exclusive else value < lo
    if too_low or value > hi:
        cmp_lo = ">" if lo_exclusive else ">="
        errors.append(
            f"{path}.{key}: muss {cmp_lo} {lo} und <= {hi} sein, ist {value}")
        return default
    return float(value)


def _validate_instrument_event(event, path, errors):
    if not isinstance(event, dict):
        errors.append(f"{path}: Event muss ein Mapping sein")
        return None
    _check_unknown_keys(event, INSTRUMENT_EVENT_KEYS, path, errors)
    beat = _number_field(event, "beat", path, errors, None, 0, 100000)
    if "beat" not in event:
        errors.append(f"{path}.beat: Pflichtfeld fehlt")
    beats = _number_field(event, "beats", path, errors, 1.0, 0, 64,
                          lo_exclusive=True)
    velocity = event.get("velocity", 2)
    if isinstance(velocity, bool) or not isinstance(velocity, int) \
            or not 1 <= velocity <= 3:
        errors.append(
            f"{path}.velocity: muss ganze Zahl 1-3 sein, ist {velocity!r}")
        velocity = 2
    has_note, has_chord = "note" in event, "chord" in event
    if has_note == has_chord:
        errors.append(f"{path}: genau eines von 'note' oder 'chord' angeben")
        return None
    raw_notes = [event["note"]] if has_note else event["chord"]
    field = "note" if has_note else "chord"
    if has_chord and (not isinstance(raw_notes, list) or len(raw_notes) < 2):
        errors.append(f"{path}.chord: Liste mit mindestens 2 Noten noetig")
        return None
    midis = []
    for i, raw in enumerate(raw_notes):
        midi = note_to_midi(raw)
        if midi is None:
            where = f"{path}.{field}" if has_note else f"{path}.chord[{i}]"
            errors.append(
                f"{where}: unbekannte Note {raw!r} "
                f"(Name wie C4/F#3/Bb2 oder MIDI 0-127)")
        else:
            midis.append(midi)
    if beat is None or len(midis) != len(raw_notes):
        return None
    return {"beat": beat, "notes": midis,
            "note_names": [midi_to_name(m) for m in midis],
            "beats": beats, "velocity": velocity}


def _validate_drum_event(event, path, errors, style, warnings):
    if not isinstance(event, dict):
        errors.append(f"{path}: Event muss ein Mapping sein")
        return None
    _check_unknown_keys(event, DRUM_EVENT_KEYS, path, errors)
    beat = _number_field(event, "beat", path, errors, None, 0, 100000)
    if "beat" not in event:
        errors.append(f"{path}.beat: Pflichtfeld fehlt")
    drum = event.get("drum")
    if drum not in catalog.DRUMS:
        errors.append(
            f"{path}.drum: unbekannte Drum {drum!r} "
            f"(erlaubt: {', '.join(catalog.DRUMS)})")
        return None
    velocity = _number_field(event, "velocity", path, errors, 1.0, 0, 1.5,
                             lo_exclusive=True)
    out = {"beat": beat, "drum": drum, "velocity": velocity}
    for option, spec in catalog.DRUM_OPTIONS.items():
        if option not in event:
            continue
        if drum not in spec["drums"]:
            errors.append(
                f"{path}.{option}: nur fuer {', '.join(spec['drums'])} "
                f"erlaubt, nicht fuer '{drum}'")
            continue
        value = event[option]
        if option == "pitch":
            if value not in spec["enum"]:
                errors.append(
                    f"{path}.pitch: muss high/mid/low sein, ist {value!r}")
                continue
        elif not isinstance(value, bool):
            errors.append(f"{path}.{option}: muss true/false sein")
            continue
        out[option] = value
    if style == "ek001" and (drum not in catalog.EK001_AUDIBLE
                              or out.get("open")):
        warnings.append(
            f"{path}: '{drum}' ist im Style 'ek001' stumm "
            f"(nur kick/snare/geschlossene hat/cowbell).")
    if beat is None:
        return None
    return out


def _validate_sfx_event(event, path, errors):
    if not isinstance(event, dict):
        errors.append(f"{path}: Event muss ein Mapping sein")
        return None
    _check_unknown_keys(event, SFX_EVENT_KEYS, path, errors)
    beat = _number_field(event, "beat", path, errors, None, 0, 100000)
    if "beat" not in event:
        errors.append(f"{path}.beat: Pflichtfeld fehlt")
    name = event.get("sfx")
    if name not in catalog.SFX:
        errors.append(
            f"{path}.sfx: unbekanntes SFX {name!r} "
            f"(erlaubt: {', '.join(catalog.SFX)})")
        return None
    gain = _number_field(event, "gain", path, errors, 1.0, 0, 2)
    pitch = _number_field(
        event, "pitch", path, errors, 0.0,
        catalog.marbletone_extras.PITCH_MIN,
        catalog.marbletone_extras.PITCH_MAX)
    spec = catalog.marbletone_extras.SFX[name][1]
    params = {}
    for param in ("frequency", "duration", "root"):
        if param not in event:
            continue
        if param not in spec:
            errors.append(
                f"{path}.{param}: fuer SFX '{name}' nicht erlaubt "
                f"(erlaubt: {', '.join(sorted(spec)) or 'keine Parameter'})")
            continue
        _required, _default, lo, hi = spec[param]
        if param == "root":
            value = event[param]
            if isinstance(value, bool) or not isinstance(value, int) \
                    or not lo <= value <= hi:
                errors.append(
                    f"{path}.root: ganze Zahl {lo}-{hi} noetig, "
                    f"ist {value!r}")
                continue
            params[param] = value
        else:
            params[param] = _number_field(
                event, param, path, errors, None, lo, hi)
    for param, (required, default, _lo, _hi) in spec.items():
        if param in params:
            continue
        if required:
            errors.append(
                f"{path}.{param}: Pflichtparameter fuer SFX '{name}' fehlt")
        elif default is not None:
            params[param] = default
    if beat is None:
        return None
    return {"beat": beat, "sfx": name, "gain": gain, "pitch": pitch,
            "params": params}


def _expand_pattern(track, path, errors, style, warnings):
    """Pattern-Strings -> explizite Drum-Events (kanonische Form)."""
    pattern = track["pattern"]
    if not isinstance(pattern, dict) or not pattern:
        errors.append(f"{path}.pattern: Mapping Drum -> Pattern-String noetig")
        return []
    steps = track.get("steps_per_beat", 4)
    if steps not in ALLOWED_STEPS_PER_BEAT or isinstance(steps, bool):
        errors.append(
            f"{path}.steps_per_beat: muss eines von "
            f"{ALLOWED_STEPS_PER_BEAT} sein, ist {steps!r}")
        return []
    repeat = track.get("repeat", 1)
    if isinstance(repeat, bool) or not isinstance(repeat, int) \
            or not 1 <= repeat <= 256:
        errors.append(f"{path}.repeat: ganze Zahl 1-256 noetig")
        return []
    lengths = set()
    for drum, row in pattern.items():
        if drum not in catalog.DRUMS:
            errors.append(
                f"{path}.pattern.{drum}: unbekannte Drum "
                f"(erlaubt: {', '.join(catalog.DRUMS)})")
            continue
        if not isinstance(row, str) or not row:
            errors.append(f"{path}.pattern.{drum}: nicht-leerer String noetig")
            continue
        lengths.add(len(row))
        for char in row:
            if char not in PATTERN_VELOCITY and char not in PATTERN_REST:
                errors.append(
                    f"{path}.pattern.{drum}: unbekanntes Zeichen {char!r} "
                    f"(erlaubt: x X o . -)")
                break
    if len(lengths) > 1:
        errors.append(
            f"{path}.pattern: alle Zeilen muessen gleich lang sein, "
            f"sind {sorted(lengths)}")
        return []
    if errors:
        return []
    row_len = lengths.pop()
    events = []
    for rep in range(repeat):
        base_beat = rep * row_len / steps
        for drum, row in pattern.items():
            for i, char in enumerate(row):
                if char in PATTERN_REST:
                    continue
                event = {"beat": base_beat + i / steps, "drum": drum,
                         "velocity": PATTERN_VELOCITY[char],
                         "source": "pattern"}
                if style == "ek001" and drum not in catalog.EK001_AUDIBLE:
                    warnings.append(
                        f"{path}.pattern.{drum}: im Style 'ek001' stumm.")
                events.append(event)
    return events


def validate_song(data: dict) -> tuple[dict, list[str]]:
    """Song-Dict pruefen und in kanonische Form bringen.

    Rueckgabe: (kanonischer Song, Warnungen). Fehler werfen
    SongValidationError mit allen Problemen auf einmal.
    """
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(data, dict):
        raise SongValidationError(["Song muss ein Mapping sein."])
    _check_unknown_keys(data, TOP_KEYS, "song", errors)

    title = data.get("title")
    if not isinstance(title, str) or not title.strip():
        errors.append("song.title: nicht-leerer String noetig")
        title = "Untitled"
    bpm = _number_field(data, "bpm", "song", errors, None, 30, 300)
    if "bpm" not in data:
        errors.append("song.bpm: Pflichtfeld fehlt")
    seed = data.get("seed", 1)
    if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
        errors.append(f"song.seed: ganze Zahl >= 0 noetig, ist {seed!r}")
        seed = 1

    tracks_raw = data.get("tracks")
    if not isinstance(tracks_raw, list) or not tracks_raw:
        errors.append("song.tracks: nicht-leere Liste noetig")
        tracks_raw = []

    canonical_tracks = []
    seen_names = set()
    for ti, track in enumerate(tracks_raw):
        path = f"tracks[{ti}]"
        if not isinstance(track, dict):
            errors.append(f"{path}: Track muss ein Mapping sein")
            continue
        _check_unknown_keys(track, TRACK_KEYS, path, errors)
        name = track.get("name")
        if not isinstance(name, str) or not name.strip():
            errors.append(f"{path}.name: nicht-leerer String noetig")
            name = f"Track {ti + 1}"
        elif name in seen_names:
            errors.append(f"{path}.name: doppelter Trackname {name!r}")
        seen_names.add(name)
        track_type = track.get("type")
        if track_type not in ("instrument", "drums", "sfx"):
            errors.append(
                f"{path}.type: muss 'instrument', 'drums' oder 'sfx' "
                f"sein, ist {track_type!r}")
            continue
        gain = _number_field(track, "gain", path, errors, 1.0, 0, 2)
        pan = _number_field(track, "pan", path, errors, 0.0, -1, 1)
        events_raw = track.get("events", [])
        if not isinstance(events_raw, list):
            errors.append(f"{path}.events: Liste noetig")
            events_raw = []

        canonical = {"name": name, "type": track_type,
                     "gain": gain, "pan": pan, "events": []}
        if track_type == "instrument":
            for forbidden in ("style", "pattern", "steps_per_beat", "repeat"):
                if forbidden in track:
                    errors.append(
                        f"{path}.{forbidden}: nur bei Drum-Tracks erlaubt")
            instrument = catalog.resolve_instrument(track.get("instrument"))
            if instrument is None:
                errors.append(
                    f"{path}.instrument: unbekanntes Instrument "
                    f"{track.get('instrument')!r} (IDs/Labels siehe catalog)")
            else:
                canonical["instrument"] = instrument
            for ei, event in enumerate(events_raw):
                parsed = _validate_instrument_event(
                    event, f"{path}.events[{ei}]", errors)
                if parsed:
                    canonical["events"].append(parsed)
        elif track_type == "drums":
            if "instrument" in track:
                errors.append(
                    f"{path}.instrument: nur bei Instrument-Tracks erlaubt")
            style = track.get("style", "pop")
            if style not in catalog.STYLES:
                errors.append(
                    f"{path}.style: unbekannter Style {style!r} "
                    f"(erlaubt: {', '.join(catalog.STYLES)})")
                style = "pop"
            canonical["style"] = style
            if "pattern" in track:
                canonical["events"].extend(_expand_pattern(
                    track, path, errors, style, warnings))
            elif "steps_per_beat" in track or "repeat" in track:
                errors.append(
                    f"{path}: steps_per_beat/repeat nur zusammen mit "
                    f"'pattern' erlaubt")
            for ei, event in enumerate(events_raw):
                parsed = _validate_drum_event(
                    event, f"{path}.events[{ei}]", errors, style, warnings)
                if parsed:
                    canonical["events"].append(parsed)
        else:  # sfx
            for forbidden in ("instrument", "style", "pattern",
                              "steps_per_beat", "repeat"):
                if forbidden in track:
                    errors.append(
                        f"{path}.{forbidden}: nur bei Instrument-/Drum-"
                        f"Tracks erlaubt, nicht bei SFX")
            for ei, event in enumerate(events_raw):
                parsed = _validate_sfx_event(
                    event, f"{path}.events[{ei}]", errors)
                if parsed:
                    canonical["events"].append(parsed)

        if not canonical["events"] and not errors:
            errors.append(f"{path}: Track hat keine Events")
        canonical["events"].sort(key=lambda e: e["beat"])
        canonical_tracks.append(canonical)

    if errors:
        raise SongValidationError(errors)
    canonical_song = {"title": title, "bpm": bpm, "seed": seed,
                      "sample_rate": catalog.SAMPLE_RATE,
                      "tracks": canonical_tracks}
    return canonical_song, warnings


def song_schema() -> dict:
    """JSON-Schema (Draft-07-artig) fuer das YAML-Songformat."""
    return {
        "$schema": "http://json-schema.org/draft-07/schema#",
        "title": "OHRINATOR Wrapper Song (Proof-Slice)",
        "type": "object",
        "additionalProperties": False,
        "required": ["title", "bpm", "tracks"],
        "properties": {
            "title": {"type": "string", "minLength": 1},
            "bpm": {"type": "number", "minimum": 30, "maximum": 300},
            "seed": {"type": "integer", "minimum": 0, "default": 1},
            "tracks": {"type": "array", "minItems": 1,
                       "items": {"$ref": "#/definitions/track"}},
        },
        "definitions": {
            "note": {
                "description": "Notenname wie C4/F#3/Bb2 oder MIDI 0-127",
                "anyOf": [
                    {"type": "string",
                     "pattern": "^[A-G](#|b)?-?[0-9]$"},
                    {"type": "integer", "minimum": 0, "maximum": 127},
                ],
            },
            "instrument_event": {
                "type": "object", "additionalProperties": False,
                "required": ["beat"],
                "properties": {
                    "beat": {"type": "number", "minimum": 0},
                    "note": {"$ref": "#/definitions/note"},
                    "chord": {"type": "array", "minItems": 2,
                              "items": {"$ref": "#/definitions/note"}},
                    "beats": {"type": "number", "exclusiveMinimum": 0,
                              "maximum": 64, "default": 1},
                    "velocity": {"type": "integer", "minimum": 1,
                                 "maximum": 3, "default": 2},
                },
            },
            "drum_event": {
                "type": "object", "additionalProperties": False,
                "required": ["beat", "drum"],
                "properties": {
                    "beat": {"type": "number", "minimum": 0},
                    "drum": {"enum": list(catalog.DRUMS)},
                    "velocity": {"type": "number", "exclusiveMinimum": 0,
                                 "maximum": 1.5, "default": 1.0},
                    "open": {"type": "boolean",
                             "description": "Nur drum=hat"},
                    "ghost": {"type": "boolean",
                              "description": "Nur drum=snare"},
                    "pitch": {"enum": ["high", "mid", "low"],
                              "description": "Nur drum=tom"},
                },
            },
            "sfx_event": {
                "type": "object", "additionalProperties": False,
                "required": ["beat", "sfx"],
                "properties": {
                    "beat": {"type": "number", "minimum": 0},
                    "sfx": {"enum": list(catalog.SFX)},
                    "gain": {"type": "number", "minimum": 0,
                             "maximum": 2, "default": 1.0},
                    "pitch": {
                        "type": "number",
                        "minimum": catalog.marbletone_extras.PITCH_MIN,
                        "maximum": catalog.marbletone_extras.PITCH_MAX,
                        "default": 0,
                        "description":
                            catalog.marbletone_extras.PITCH_DESCRIPTION},
                    "frequency": {
                        "type": "number", "minimum": 20,
                        "maximum": 12000,
                        "description": "Pflicht bei tone/bass_fart/"
                                       "regrow_chime"},
                    "duration": {"type": "number", "minimum": 0.01,
                                 "maximum": 10,
                                 "description": "Sekunden; Default je "
                                                "SFX, nicht bei fanfare"},
                    "root": {"type": "integer", "minimum": 24,
                             "maximum": 84, "default": 53,
                             "description": "Nur fanfare (MIDI)"},
                },
            },
            "track": {
                "type": "object", "additionalProperties": False,
                "required": ["name", "type"],
                "properties": {
                    "name": {"type": "string", "minLength": 1},
                    "type": {"enum": ["instrument", "drums", "sfx"]},
                    "instrument": {
                        "description": "Instrumenten-ID oder Label aus "
                                       "dem Katalog (nur type=instrument)",
                        "type": "string"},
                    "style": {"enum": list(catalog.STYLES), "default": "pop",
                              "description": "Nur type=drums"},
                    "gain": {"type": "number", "minimum": 0, "maximum": 2,
                             "default": 1.0},
                    "pan": {"type": "number", "minimum": -1, "maximum": 1,
                            "default": 0.0},
                    "events": {
                        "type": "array",
                        "items": {"anyOf": [
                            {"$ref": "#/definitions/instrument_event"},
                            {"$ref": "#/definitions/drum_event"},
                            {"$ref": "#/definitions/sfx_event"},
                        ]}},
                    "pattern": {
                        "type": "object",
                        "description": "Drum -> Pattern-String "
                                       "(x=0.9, X=1.2, o=0.45, ./-=Pause)",
                        "additionalProperties": {
                            "type": "string", "pattern": "^[xXo.\\-]+$"}},
                    "steps_per_beat": {"enum": list(ALLOWED_STEPS_PER_BEAT),
                                       "default": 4},
                    "repeat": {"type": "integer", "minimum": 1,
                               "maximum": 256, "default": 1},
                },
            },
        },
    }
