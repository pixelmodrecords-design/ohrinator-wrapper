"""YAML song format: loading, strict validation, canonical JSON form.

Basic rule (design v0.3): no silent fallbacks. Unknown keys,
instruments, drums, styles, or notes are errors with a path, e.g.
``tracks[1].events[3].note: unknown note 'H2'``. Documented defaults
(gain, pan, velocity, style, seed), on the other hand, are part of
the format.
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

# Pattern characters -> drum velocity. '.' and '-' are rests.
PATTERN_VELOCITY = {"x": 0.9, "X": 1.2, "o": 0.45}
PATTERN_REST = {".", "-"}
ALLOWED_STEPS_PER_BEAT = (1, 2, 3, 4, 6, 8)


class SongValidationError(ValueError):
    """Validation error with a list of all problems found."""

    def __init__(self, errors: list[str]):
        self.errors = list(errors)
        super().__init__("\n".join(self.errors))


def note_to_midi(note) -> int | None:
    """'C4'/'F#3'/'Bb2' or MIDI number -> MIDI number, otherwise None."""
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
    """Load a YAML file (parsing only, no validation)."""
    text = Path(path).read_text(encoding="utf-8")
    data = yaml.safe_load(text)
    if not isinstance(data, dict):
        raise SongValidationError(
            [f"{path}: song must be a YAML mapping (title/bpm/tracks)."])
    return data


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _check_unknown_keys(obj, allowed, path, errors):
    for key in obj:
        if key not in allowed:
            errors.append(
                f"{path}.{key}: unknown key "
                f"(allowed: {', '.join(sorted(allowed))})")


def _number_field(obj, key, path, errors, default, lo, hi,
                  lo_exclusive=False):
    if key not in obj:
        return default
    value = obj[key]
    if not _is_number(value):
        errors.append(f"{path}.{key}: must be a number, got {value!r}")
        return default
    too_low = value <= lo if lo_exclusive else value < lo
    if too_low or value > hi:
        cmp_lo = ">" if lo_exclusive else ">="
        errors.append(
            f"{path}.{key}: must be {cmp_lo} {lo} and <= {hi}, got {value}")
        return default
    return float(value)


def _validate_instrument_event(event, path, errors):
    if not isinstance(event, dict):
        errors.append(f"{path}: event must be a mapping")
        return None
    _check_unknown_keys(event, INSTRUMENT_EVENT_KEYS, path, errors)
    beat = _number_field(event, "beat", path, errors, None, 0, 100000)
    if "beat" not in event:
        errors.append(f"{path}.beat: required field is missing")
    beats = _number_field(event, "beats", path, errors, 1.0, 0, 64,
                          lo_exclusive=True)
    velocity = event.get("velocity", 2)
    if isinstance(velocity, bool) or not isinstance(velocity, int) \
            or not 1 <= velocity <= 3:
        errors.append(
            f"{path}.velocity: must be an integer 1-3, got {velocity!r}")
        velocity = 2
    has_note, has_chord = "note" in event, "chord" in event
    if has_note == has_chord:
        errors.append(f"{path}: specify exactly one of 'note' or 'chord'")
        return None
    raw_notes = [event["note"]] if has_note else event["chord"]
    field = "note" if has_note else "chord"
    if has_chord and (not isinstance(raw_notes, list) or len(raw_notes) < 2):
        errors.append(f"{path}.chord: list with at least 2 notes required")
        return None
    midis = []
    for i, raw in enumerate(raw_notes):
        midi = note_to_midi(raw)
        if midi is None:
            where = f"{path}.{field}" if has_note else f"{path}.chord[{i}]"
            errors.append(
                f"{where}: unknown note {raw!r} "
                f"(name such as C4/F#3/Bb2 or MIDI 0-127)")
        else:
            midis.append(midi)
    if beat is None or len(midis) != len(raw_notes):
        return None
    return {"beat": beat, "notes": midis,
            "note_names": [midi_to_name(m) for m in midis],
            "beats": beats, "velocity": velocity}


def _validate_drum_event(event, path, errors, style, warnings):
    if not isinstance(event, dict):
        errors.append(f"{path}: event must be a mapping")
        return None
    _check_unknown_keys(event, DRUM_EVENT_KEYS, path, errors)
    beat = _number_field(event, "beat", path, errors, None, 0, 100000)
    if "beat" not in event:
        errors.append(f"{path}.beat: required field is missing")
    drum = event.get("drum")
    if drum not in catalog.DRUMS:
        errors.append(
            f"{path}.drum: unknown drum {drum!r} "
            f"(allowed: {', '.join(catalog.DRUMS)})")
        return None
    velocity = _number_field(event, "velocity", path, errors, 1.0, 0, 1.5,
                             lo_exclusive=True)
    out = {"beat": beat, "drum": drum, "velocity": velocity}
    for option, spec in catalog.DRUM_OPTIONS.items():
        if option not in event:
            continue
        if drum not in spec["drums"]:
            errors.append(
                f"{path}.{option}: only allowed for "
                f"{', '.join(spec['drums'])}, not for '{drum}'")
            continue
        value = event[option]
        if option == "pitch":
            if value not in spec["enum"]:
                errors.append(
                    f"{path}.pitch: must be high/mid/low, got {value!r}")
                continue
        elif not isinstance(value, bool):
            errors.append(f"{path}.{option}: must be true/false")
            continue
        out[option] = value
    if style == "ek001" and (drum not in catalog.EK001_AUDIBLE
                              or out.get("open")):
        warnings.append(
            f"{path}: '{drum}' is silent in style 'ek001' "
            f"(only kick/snare/closed hat/cowbell).")
    if beat is None:
        return None
    return out


def _validate_sfx_event(event, path, errors):
    if not isinstance(event, dict):
        errors.append(f"{path}: event must be a mapping")
        return None
    _check_unknown_keys(event, SFX_EVENT_KEYS, path, errors)
    beat = _number_field(event, "beat", path, errors, None, 0, 100000)
    if "beat" not in event:
        errors.append(f"{path}.beat: required field is missing")
    name = event.get("sfx")
    if name not in catalog.SFX:
        errors.append(
            f"{path}.sfx: unknown SFX {name!r} "
            f"(allowed: {', '.join(catalog.SFX)})")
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
                f"{path}.{param}: not allowed for SFX '{name}' "
                f"(allowed: {', '.join(sorted(spec)) or 'no parameters'})")
            continue
        _required, _default, lo, hi = spec[param]
        if param == "root":
            value = event[param]
            if isinstance(value, bool) or not isinstance(value, int) \
                    or not lo <= value <= hi:
                errors.append(
                    f"{path}.root: integer {lo}-{hi} required, "
                    f"got {value!r}")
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
                f"{path}.{param}: required parameter for SFX "
                f"'{name}' is missing")
        elif default is not None:
            params[param] = default
    if beat is None:
        return None
    return {"beat": beat, "sfx": name, "gain": gain, "pitch": pitch,
            "params": params}


def _expand_pattern(track, path, errors, style, warnings):
    """Pattern strings -> explicit drum events (canonical form)."""
    pattern = track["pattern"]
    if not isinstance(pattern, dict) or not pattern:
        errors.append(f"{path}.pattern: mapping of drum -> pattern string required")
        return []
    steps = track.get("steps_per_beat", 4)
    if steps not in ALLOWED_STEPS_PER_BEAT or isinstance(steps, bool):
        errors.append(
            f"{path}.steps_per_beat: must be one of "
            f"{ALLOWED_STEPS_PER_BEAT}, got {steps!r}")
        return []
    repeat = track.get("repeat", 1)
    if isinstance(repeat, bool) or not isinstance(repeat, int) \
            or not 1 <= repeat <= 256:
        errors.append(f"{path}.repeat: integer 1-256 required")
        return []
    lengths = set()
    for drum, row in pattern.items():
        if drum not in catalog.DRUMS:
            errors.append(
                f"{path}.pattern.{drum}: unknown drum "
                f"(allowed: {', '.join(catalog.DRUMS)})")
            continue
        if not isinstance(row, str) or not row:
            errors.append(f"{path}.pattern.{drum}: non-empty string required")
            continue
        lengths.add(len(row))
        for char in row:
            if char not in PATTERN_VELOCITY and char not in PATTERN_REST:
                errors.append(
                    f"{path}.pattern.{drum}: unknown character {char!r} "
                    f"(allowed: x X o . -)")
                break
    if len(lengths) > 1:
        errors.append(
            f"{path}.pattern: all rows must have the same length, "
            f"got {sorted(lengths)}")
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
                        f"{path}.pattern.{drum}: silent in style 'ek001'.")
                events.append(event)
    return events


def validate_song(data: dict) -> tuple[dict, list[str]]:
    """Check a song dict and bring it into canonical form.

    Returns: (canonical song, warnings). Errors raise
    SongValidationError with all problems at once.
    """
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(data, dict):
        raise SongValidationError(["Song must be a mapping."])
    _check_unknown_keys(data, TOP_KEYS, "song", errors)

    title = data.get("title")
    if not isinstance(title, str) or not title.strip():
        errors.append("song.title: non-empty string required")
        title = "Untitled"
    bpm = _number_field(data, "bpm", "song", errors, None, 30, 300)
    if "bpm" not in data:
        errors.append("song.bpm: required field is missing")
    seed = data.get("seed", 1)
    if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
        errors.append(f"song.seed: integer >= 0 required, got {seed!r}")
        seed = 1

    tracks_raw = data.get("tracks")
    if not isinstance(tracks_raw, list) or not tracks_raw:
        errors.append("song.tracks: non-empty list required")
        tracks_raw = []

    canonical_tracks = []
    seen_names = set()
    for ti, track in enumerate(tracks_raw):
        path = f"tracks[{ti}]"
        if not isinstance(track, dict):
            errors.append(f"{path}: track must be a mapping")
            continue
        _check_unknown_keys(track, TRACK_KEYS, path, errors)
        name = track.get("name")
        if not isinstance(name, str) or not name.strip():
            errors.append(f"{path}.name: non-empty string required")
            name = f"Track {ti + 1}"
        elif name in seen_names:
            errors.append(f"{path}.name: duplicate track name {name!r}")
        seen_names.add(name)
        track_type = track.get("type")
        if track_type not in ("instrument", "drums", "sfx"):
            errors.append(
                f"{path}.type: must be 'instrument', 'drums', or 'sfx', "
                f"got {track_type!r}")
            continue
        gain = _number_field(track, "gain", path, errors, 1.0, 0, 2)
        pan = _number_field(track, "pan", path, errors, 0.0, -1, 1)
        events_raw = track.get("events", [])
        if not isinstance(events_raw, list):
            errors.append(f"{path}.events: list required")
            events_raw = []

        canonical = {"name": name, "type": track_type,
                     "gain": gain, "pan": pan, "events": []}
        if track_type == "instrument":
            for forbidden in ("style", "pattern", "steps_per_beat", "repeat"):
                if forbidden in track:
                    errors.append(
                        f"{path}.{forbidden}: only allowed on drum tracks")
            instrument = catalog.resolve_instrument(track.get("instrument"))
            if instrument is None:
                errors.append(
                    f"{path}.instrument: unknown instrument "
                    f"{track.get('instrument')!r} "
                    f"(see catalog for IDs/labels)")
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
                    f"{path}.instrument: only allowed on instrument tracks")
            style = track.get("style", "pop")
            if style not in catalog.STYLES:
                errors.append(
                    f"{path}.style: unknown style {style!r} "
                    f"(allowed: {', '.join(catalog.STYLES)})")
                style = "pop"
            canonical["style"] = style
            if "pattern" in track:
                canonical["events"].extend(_expand_pattern(
                    track, path, errors, style, warnings))
            elif "steps_per_beat" in track or "repeat" in track:
                errors.append(
                    f"{path}: steps_per_beat/repeat only allowed "
                    f"together with 'pattern'")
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
                        f"{path}.{forbidden}: only allowed on "
                        f"instrument/drum tracks, not on SFX")
            for ei, event in enumerate(events_raw):
                parsed = _validate_sfx_event(
                    event, f"{path}.events[{ei}]", errors)
                if parsed:
                    canonical["events"].append(parsed)

        if not canonical["events"] and not errors:
            errors.append(f"{path}: track has no events")
        canonical["events"].sort(key=lambda e: e["beat"])
        canonical_tracks.append(canonical)

    if errors:
        raise SongValidationError(errors)
    canonical_song = {"title": title, "bpm": bpm, "seed": seed,
                      "sample_rate": catalog.SAMPLE_RATE,
                      "tracks": canonical_tracks}
    return canonical_song, warnings


def song_schema() -> dict:
    """JSON schema (Draft-07-style) for the YAML song format."""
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
                "description": "Note name such as C4/F#3/Bb2 or MIDI 0-127",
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
                             "description": "Open hat voice (only drum=hat)"},
                    "ghost": {"type": "boolean",
                              "description": "Ghost snare articulation (only drum=snare)"},
                    "pitch": {"enum": ["high", "mid", "low"],
                              "description": "Tom voice high/mid/low (only drum=tom)"},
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
                        "description": "Required for tone/bass_fart/"
                                       "regrow_chime"},
                    "duration": {"type": "number", "minimum": 0.01,
                                 "maximum": 10,
                                 "description": "Seconds; default per "
                                                "SFX, not for fanfare"},
                    "root": {"type": "integer", "minimum": 24,
                             "maximum": 84, "default": 53,
                             "description": "Only fanfare (MIDI)"},
                },
            },
            "track": {
                "type": "object", "additionalProperties": False,
                "required": ["name", "type"],
                "properties": {
                    "name": {"type": "string", "minLength": 1},
                    "type": {"enum": ["instrument", "drums", "sfx"]},
                    "instrument": {
                        "description": "Instrument ID or label from "
                                       "the catalog (only type=instrument)",
                        "type": "string"},
                    "style": {"enum": list(catalog.STYLES), "default": "pop",
                              "description": "Only type=drums"},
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
                        "description": "Drum ID (all 8: kick, snare, rim, cowbell, clap, hat, tom, crash) -> pattern string "
                                       "(x=0.9, X=1.2, o=0.45, ./-=rest)",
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
