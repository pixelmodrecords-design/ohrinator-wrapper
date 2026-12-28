"""Renderer: canonical song -> stereo mix (44.1 kHz) + render report.

Determinism: drum/SFX RNG comes from the song seed and is consumed in
a fixed order (beat, track, name). All instruments are deterministic,
including 'meow_additive' (seeded breath RNG in the package copy of
the engine).
"""
from __future__ import annotations

import math
import random
import wave
from pathlib import Path

import numpy as np

from . import catalog
from .engines import (audio_engine, instrument_engine,
                      marbletone_extras, turbo_extras)

SAMPLE_RATE = catalog.SAMPLE_RATE
TAIL_SECONDS = 1.2          # ring-out after the last event
RELEASE_SECONDS = 0.15      # note length = beats + release
PEAK_LIMIT = 0.98


def _pan_gains(pan: float) -> tuple[float, float]:
    """Equal-power panning, pan -1 (left) to +1 (right)."""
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
    """One engine: 43 + 6 MarbleTone + 5 turbo extras, one call."""
    if instrument in marbletone_extras.INSTRUMENTS:
        return marbletone_extras.render_note(
            instrument, midi, length, velocity)
    if instrument in turbo_extras.INSTRUMENTS:
        return turbo_extras.render_note(
            instrument, midi, length, velocity)
    return instrument_engine.render_note(instrument, midi, length, velocity)


def render_song(song: dict, warnings: list[str] | None = None):
    """Render a canonical song. Returns: (stereo array, report dict)."""
    seconds_per_beat = 60.0 / song["bpm"]
    total_seconds = _song_end_beat(song, seconds_per_beat) \
        * seconds_per_beat + TAIL_SECONDS
    mix = np.zeros((int(total_seconds * SAMPLE_RATE) + 1, 2), dtype=np.float64)
    note_cache: dict[tuple, np.ndarray] = {}
    rng = np.random.default_rng(song["seed"])

    # Drum hits sorted globally so the RNG order is stable.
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

    # SFX hits sorted globally; noise SFX get an RNG derived from
    # the song seed so re-renders are identical.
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
        "sections": [
            {"name": sec["name"], "start_bar": sec["start_bar"],
             "bars": sec["bars"], "start_beat": sec["start_beat"],
             "start_seconds": round(sec["start_beat"]
                                    * seconds_per_beat, 3),
             "end_beat": sec["end_beat"],
             "end_seconds": round(sec["end_beat"]
                                  * seconds_per_beat, 3)}
            for sec in song.get("sections", [])
        ],
        "event_count": sum(len(t["events"]) for t in song["tracks"]),
        "note_count": note_count,
        "drum_hit_count": len(drum_hits),
        "sfx_count": len(sfx_hits),
        "warnings": list(dict.fromkeys(warnings or [])),
    }
    return mix, report


def write_wav(stereo: np.ndarray, path) -> str:
    """Stereo WAV, 16-bit PCM, standard library only."""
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
