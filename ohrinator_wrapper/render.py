"""Renderer: kanonischer Song -> Stereo-Mix (44,1 kHz) + Render-Report.

Determinismus: Drum-/SFX-RNG kommt aus dem Song-Seed und wird in fester
Reihenfolge (Beat, Track, Name) verbraucht. Alle Instrumente sind
deterministisch, auch 'meow_additive' (gesaeter Atem-RNG in der
Paket-Kopie der Engine).
"""
from __future__ import annotations

import math
import random
import wave
from pathlib import Path

import numpy as np

from . import catalog
from .engines import audio_engine, instrument_engine, marbletone_extras

SAMPLE_RATE = catalog.SAMPLE_RATE
TAIL_SECONDS = 1.2          # Ausklang nach dem letzten Event
RELEASE_SECONDS = 0.15      # Notenlaenge = beats + Release
PEAK_LIMIT = 0.98


def _pan_gains(pan: float) -> tuple[float, float]:
    """Equal-Power-Panning, pan -1 (links) bis +1 (rechts)."""
    angle = (pan + 1.0) * math.pi / 4.0
    return math.cos(angle), math.sin(angle)


def _add(mix: np.ndarray, signal: np.ndarray, start: int,
         gain: float, pan: float) -> None:
    if start >= len(mix) or len(signal) == 0:
        return
    end = min(len(mix), start + len(signal))
    left, right = _pan_gains(pan)
    mix[start:end, 0] += signal[:end - start] * gain * left
    mix[start:end, 1] += signal[:end - start] * gain * right


def _song_end_beat(song: dict, seconds_per_beat: float) -> float:
    end = 0.0
    for track in song["tracks"]:
        for event in track["events"]:
            if track["type"] == "instrument":
                end = max(end, event["beat"] + event["beats"])
            elif track["type"] == "sfx":
                seconds = marbletone_extras.sfx_duration(
                    event["sfx"], event["params"],
                    pitch=event.get("pitch", 0.0))
                end = max(end, event["beat"] + seconds / seconds_per_beat)
            else:
                end = max(end, event["beat"] + 0.25)
    return end


def _render_note(instrument, midi, length, velocity):
    """Eine Engine: 43 Instrumente + 6 MarbleTone-Extras, ein Aufruf."""
    if instrument in marbletone_extras.INSTRUMENTS:
        return marbletone_extras.render_note(
            instrument, midi, length, velocity)
    return instrument_engine.render_note(instrument, midi, length, velocity)


def render_song(song: dict, warnings: list[str] | None = None):
    """Kanonischen Song rendern. Rueckgabe: (Stereo-Array, Report-Dict)."""
    seconds_per_beat = 60.0 / song["bpm"]
    total_seconds = _song_end_beat(song, seconds_per_beat) \
        * seconds_per_beat + TAIL_SECONDS
    mix = np.zeros((int(total_seconds * SAMPLE_RATE) + 1, 2), dtype=np.float64)
    note_cache: dict[tuple, np.ndarray] = {}
    rng = np.random.default_rng(song["seed"])

    # Drum-Hits global sortiert, damit die RNG-Reihenfolge stabil ist.
    drum_hits = []
    for ti, track in enumerate(song["tracks"]):
        if track["type"] == "drums":
            for event in track["events"]:
                drum_hits.append((event["beat"], ti, event["drum"],
                                  track, event))
    drum_hits.sort(key=lambda hit: (hit[0], hit[1], hit[2]))
    for beat, _ti, _drum, track, event in drum_hits:
        kwargs = {"rng": rng}
        for option in ("open", "ghost", "pitch"):
            if option in event:
                kwargs[option] = event[option]
        signal = np.asarray(
            audio_engine.sound(event["drum"], style=track["style"],
                               velocity=event["velocity"], **kwargs),
            dtype=np.float64)
        start = int(beat * seconds_per_beat * SAMPLE_RATE)
        _add(mix, signal, start, track["gain"], track["pan"])

    note_count = 0
    for track in song["tracks"]:
        if track["type"] != "instrument":
            continue
        for event in track["events"]:
            length = event["beats"] * seconds_per_beat + RELEASE_SECONDS
            start = int(event["beat"] * seconds_per_beat * SAMPLE_RATE)
            for midi in event["notes"]:
                key = (track["instrument"], midi, round(length, 4),
                       event["velocity"])
                if key not in note_cache:
                    note_cache[key] = np.asarray(
                        _render_note(track["instrument"], midi, length,
                                     event["velocity"]),
                        dtype=np.float64)
                _add(mix, note_cache[key], start,
                     track["gain"], track["pan"])
                note_count += 1

    # SFX-Hits global sortiert; Rausch-SFX bekommen einen aus dem
    # Song-Seed abgeleiteten RNG, damit Re-Renders identisch sind.
    sfx_hits = []
    for ti, track in enumerate(song["tracks"]):
        if track["type"] == "sfx":
            for event in track["events"]:
                sfx_hits.append((event["beat"], ti, event["sfx"],
                                 track, event))
    sfx_hits.sort(key=lambda hit: (hit[0], hit[1], hit[2]))
    for beat, _ti, _name, track, event in sfx_hits:
        sfx_rng = random.Random(int(rng.integers(0, 2 ** 31)))
        signal = marbletone_extras.render_sfx(
            event["sfx"], rng=sfx_rng, pitch=event.get("pitch", 0.0),
            **event["params"])
        start = int(beat * seconds_per_beat * SAMPLE_RATE)
        _add(mix, signal, start,
             track["gain"] * event["gain"], track["pan"])

    peak_before = float(np.max(np.abs(mix))) if len(mix) else 0.0
    normalization = 1.0
    if peak_before > PEAK_LIMIT:
        normalization = PEAK_LIMIT / peak_before
        mix *= normalization
    peak_after = float(np.max(np.abs(mix))) if len(mix) else 0.0
    rms = float(np.sqrt(np.mean(mix ** 2))) if len(mix) else 0.0

    report = {
        "title": song["title"],
        "bpm": song["bpm"],
        "seed": song["seed"],
        "sample_rate": SAMPLE_RATE,
        "channels": 2,
        "duration_seconds": round(len(mix) / SAMPLE_RATE, 3),
        "peak_before_normalization": round(peak_before, 4),
        "peak": round(peak_after, 4),
        "normalization_gain": round(normalization, 4),
        "rms": round(rms, 4),
        "tracks": [
            {"name": t["name"], "type": t["type"],
             "events": len(t["events"]),
             **({"instrument": t["instrument"]}
                if t["type"] == "instrument"
                else {"style": t["style"]} if t["type"] == "drums"
                else {})}
            for t in song["tracks"]
        ],
        "event_count": sum(len(t["events"]) for t in song["tracks"]),
        "note_count": note_count,
        "drum_hit_count": len(drum_hits),
        "sfx_count": len(sfx_hits),
        "warnings": list(dict.fromkeys(warnings or [])),
    }
    return mix, report


def write_wav(stereo: np.ndarray, path) -> str:
    """Stereo-WAV, 16-bit PCM, nur Standardbibliothek."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = np.clip(stereo, -1.0, 1.0)
    pcm = (pcm * 32767).astype("<i2")
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(pcm.tobytes())
    return str(path)
