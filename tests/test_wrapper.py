"""Tests for the proof slice (unittest, no extra frameworks).

Run from the proof-slice folder:  python3 -m unittest discover -s tests -v
"""
import contextlib
import copy
import io
import json
import math
import re
import subprocess
import sys
import tempfile
import types
import unittest
import wave
from pathlib import Path
from unittest import mock

import numpy as np
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ohrinator_wrapper import (  # noqa: E402
    PlaybackError, SongValidationError, build_catalog, playback,
    render_song, validate_song)
from ohrinator_wrapper.engines import (  # noqa: E402
    instrument_engine, marbletone_extras, turbo_extras)
from ohrinator_wrapper.song import (  # noqa: E402
    midi_to_name, note_to_midi, song_schema)

import render_all  # noqa: E402

MINI_SONG = {
    "title": "Mini",
    "bpm": 120,
    "seed": 7,
    "tracks": [
        {"name": "Piano", "type": "instrument", "instrument": "piano",
         "events": [
             {"beat": 0, "chord": ["C4", "E4", "G4"], "beats": 2,
              "velocity": 2},
             {"beat": 2, "note": "A4", "beats": 1, "velocity": 3},
         ]},
        {"name": "Drums", "type": "drums", "style": "rock",
         "steps_per_beat": 4, "repeat": 1,
         "pattern": {"kick": "x.......x.......",
                     "snare": "....x.......x...",
                     "hat": "x.x.x.x.x.x.x.x."}},
    ],
}


def errors_of(song):
    try:
        validate_song(song)
    except SongValidationError as exc:
        return exc.errors
    return []


class TestCatalog(unittest.TestCase):
    def test_counts(self):
        catalog = build_catalog()
        self.assertEqual(len(catalog["instruments"]), 54)
        self.assertEqual(len(catalog["drums"]), 8)
        self.assertEqual(len(catalog["drum_styles"]), 6)
        self.assertEqual(len(catalog["sfx"]), 14)
        self.assertEqual(catalog["sample_rate"], 44100)

    def test_instrument_ids_unique(self):
        ids = [i["id"] for i in build_catalog()["instruments"]]
        self.assertEqual(len(ids), len(set(ids)))


class TestNotes(unittest.TestCase):
    def test_note_names(self):
        self.assertEqual(note_to_midi("C4"), 60)
        self.assertEqual(note_to_midi("F#3"), 54)
        self.assertEqual(note_to_midi("Bb2"), 46)
        self.assertEqual(note_to_midi(69), 69)
        self.assertIsNone(note_to_midi("H2"))
        self.assertIsNone(note_to_midi("C"))
        self.assertIsNone(note_to_midi(128))
        self.assertEqual(midi_to_name(60), "C4")


class TestValidation(unittest.TestCase):
    def test_mini_song_valid_and_canonical(self):
        canonical, warnings = validate_song(copy.deepcopy(MINI_SONG))
        self.assertEqual(warnings, [])
        piano = canonical["tracks"][0]
        self.assertEqual(piano["events"][0]["notes"], [60, 64, 67])
        drums = canonical["tracks"][1]
        # Pattern was expanded into explicit events: 2+2+8 hits.
        self.assertEqual(len(drums["events"]), 12)
        self.assertTrue(all(e["source"] == "pattern"
                            for e in drums["events"]))

    def test_unknown_instrument(self):
        song = copy.deepcopy(MINI_SONG)
        song["tracks"][0]["instrument"] = "didgeridoo"
        errors = errors_of(song)
        self.assertTrue(any("tracks[0].instrument" in e for e in errors),
                        errors)

    def test_unknown_drum_and_style(self):
        song = copy.deepcopy(MINI_SONG)
        song["tracks"][1]["style"] = "polka"
        song["tracks"][1]["events"] = [{"beat": 0, "drum": "bongo"}]
        errors = errors_of(song)
        self.assertTrue(any("tracks[1].style" in e for e in errors), errors)
        self.assertTrue(any("tracks[1].events[0].drum" in e for e in errors),
                        errors)

    def test_unknown_note_and_key(self):
        song = copy.deepcopy(MINI_SONG)
        song["tracks"][0]["events"][1]["note"] = "H4"
        song["tracks"][0]["events"][1]["vibrato"] = 0.5
        song["swing"] = 0.1
        errors = errors_of(song)
        self.assertTrue(any("events[1].note" in e for e in errors), errors)
        self.assertTrue(any("events[1].vibrato" in e for e in errors), errors)
        self.assertTrue(any("song.swing" in e for e in errors), errors)

    def test_bad_ranges(self):
        song = copy.deepcopy(MINI_SONG)
        song["bpm"] = 500
        song["tracks"][0]["gain"] = 3
        song["tracks"][0]["events"][0]["velocity"] = 5
        errors = errors_of(song)
        self.assertTrue(any("song.bpm" in e for e in errors), errors)
        self.assertTrue(any("tracks[0].gain" in e for e in errors), errors)
        self.assertTrue(any("velocity" in e for e in errors), errors)

    def test_drum_option_on_wrong_drum(self):
        song = copy.deepcopy(MINI_SONG)
        song["tracks"][1]["events"] = [
            {"beat": 0, "drum": "kick", "open": True}]
        errors = errors_of(song)
        self.assertTrue(any("events[0].open" in e for e in errors), errors)

    def test_ek001_silent_drum_warns_but_passes(self):
        song = copy.deepcopy(MINI_SONG)
        song["tracks"][1] = {
            "name": "Drums", "type": "drums", "style": "ek001",
            "events": [{"beat": 0, "drum": "crash"},
                       {"beat": 1, "drum": "kick"}]}
        _canonical, warnings = validate_song(song)
        self.assertTrue(any("ek001" in w for w in warnings), warnings)


class TestSections(unittest.TestCase):
    """Readable structure list: metadata only, strict rules."""

    def song_with_sections(self, sections):
        song = copy.deepcopy(MINI_SONG)  # 1 bar: pattern ends beat 4
        # Stretch to 4 bars so sections have room.
        song["tracks"][0]["events"].append(
            {"beat": 12, "note": "C4", "beats": 3.8, "velocity": 2})
        song["sections"] = sections
        return song

    def test_valid_sections_canonical(self):
        canonical, warnings = validate_song(self.song_with_sections([
            {"name": "Intro", "start_bar": 1, "bars": 2},
            {"name": "Main", "start_bar": 3, "bars": 2},
        ]))
        self.assertEqual(warnings, [])
        self.assertEqual(
            [(sec["name"], sec["start_bar"], sec["bars"],
              sec["start_beat"], sec["end_beat"])
             for sec in canonical["sections"]],
            [("Intro", 1, 2, 0.0, 8.0), ("Main", 3, 2, 8.0, 16.0)])

    def test_no_sections_still_valid(self):
        canonical, warnings = validate_song(copy.deepcopy(MINI_SONG))
        self.assertEqual(canonical["sections"], [])
        self.assertEqual(warnings, [])

    def test_sections_do_not_change_sound(self):
        song = self.song_with_sections(
            [{"name": "All", "start_bar": 1, "bars": 4}])
        with_sections, _ = validate_song(song)
        del song["sections"]
        without, _ = validate_song(song)
        mix_a, _ = render_song(with_sections)
        mix_b, _ = render_song(without)
        self.assertTrue(np.array_equal(mix_a, mix_b))

    def test_overlap_is_error(self):
        errors = errors_of(self.song_with_sections([
            {"name": "Intro", "start_bar": 1, "bars": 3},
            {"name": "Main", "start_bar": 3, "bars": 2},
        ]))
        self.assertTrue(any("overlaps" in e for e in errors), errors)

    def test_unsorted_is_error(self):
        errors = errors_of(self.song_with_sections([
            {"name": "Main", "start_bar": 3, "bars": 2},
            {"name": "Intro", "start_bar": 1, "bars": 2},
        ]))
        self.assertTrue(any("sorted" in e for e in errors), errors)

    def test_beyond_song_end_is_error(self):
        errors = errors_of(self.song_with_sections([
            {"name": "Too long", "start_bar": 1, "bars": 5},
        ]))
        self.assertTrue(any("song ends at bar 4" in e for e in errors),
                        errors)

    def test_gap_warns_but_passes(self):
        _canonical, warnings = validate_song(self.song_with_sections([
            {"name": "Intro", "start_bar": 1, "bars": 1},
            {"name": "Main", "start_bar": 4, "bars": 1},
        ]))
        self.assertTrue(any("gap" in w and "bars 2-3" in w
                            for w in warnings), warnings)

    def test_bad_section_fields(self):
        errors = errors_of(self.song_with_sections([
            {"name": " ", "start_bar": 0, "bars": 1.5, "color": "red"},
        ]))
        self.assertTrue(any("sections[0].name" in e for e in errors),
                        errors)
        self.assertTrue(any("sections[0].start_bar" in e
                            for e in errors), errors)
        self.assertTrue(any("sections[0].bars" in e for e in errors),
                        errors)
        self.assertTrue(any("sections[0].color" in e for e in errors),
                        errors)
        errors = errors_of(self.song_with_sections([]))
        self.assertTrue(any("song.sections" in e for e in errors),
                        errors)

    def test_report_lists_sections_with_times(self):
        canonical, warnings = validate_song(self.song_with_sections([
            {"name": "Intro", "start_bar": 1, "bars": 2},
            {"name": "Main", "start_bar": 3, "bars": 2},
        ]))
        _mix, report = render_song(canonical, warnings)
        # 120 BPM: 0.5 s per beat, Main starts at beat 8 = 4.0 s.
        self.assertEqual(
            [(sec["name"], sec["start_beat"], sec["start_seconds"])
             for sec in report["sections"]],
            [("Intro", 0.0, 0.0), ("Main", 8.0, 4.0)])

    def test_schema_has_sections(self):
        schema = song_schema()
        self.assertIn("sections", schema["properties"])
        section = schema["definitions"]["section"]
        self.assertEqual(section["required"],
                         ["name", "start_bar", "bars"])
        self.assertFalse(section["additionalProperties"])


class TestRender(unittest.TestCase):
    def test_mini_song_renders(self):
        canonical, warnings = validate_song(copy.deepcopy(MINI_SONG))
        mix, report = render_song(canonical, warnings)
        self.assertEqual(mix.shape[1], 2)
        # Last hit at beat 3.5 (+0.25) at 120 BPM = 1.875 s
        # plus 1.2 s tail.
        self.assertAlmostEqual(report["duration_seconds"], 3.075, delta=0.05)
        self.assertGreater(report["peak"], 0.1)
        self.assertLessEqual(report["peak"], 0.98)
        self.assertGreater(report["rms"], 0.001)
        self.assertEqual(report["drum_hit_count"], 12)

    def test_deterministic_with_same_seed(self):
        canonical, _ = validate_song(copy.deepcopy(MINI_SONG))
        mix_a, _ = render_song(canonical)
        mix_b, _ = render_song(canonical)
        self.assertTrue(np.array_equal(mix_a, mix_b))

    def test_different_seed_changes_drums(self):
        canonical, _ = validate_song(copy.deepcopy(MINI_SONG))
        other = copy.deepcopy(canonical)
        other["seed"] = 99
        mix_a, _ = render_song(canonical)
        mix_b, _ = render_song(other)
        self.assertFalse(np.array_equal(mix_a, mix_b))


class TestMarbleToneExtras(unittest.TestCase):
    def test_new_instruments_render_audible(self):
        for iid in marbletone_extras.INSTRUMENTS:
            sig = marbletone_extras.render_note(iid, 60, 0.5, 2)
            self.assertEqual(sig.dtype, np.float64, iid)
            self.assertTrue(np.all(np.isfinite(sig)), iid)
            rms = float(np.sqrt(np.mean(sig ** 2)))
            self.assertGreater(rms, 0.01, iid)
            # Gain-calibrated: velocity-2 RMS mean around 0.085
            # (MIDI 60 close to it)
            self.assertLess(rms, 0.2, iid)

    def test_mt70_instruments_in_tune(self):
        # Regression guard: the MT70 Xylophone preset once used
        # rate=1.6 and sounded +813 cents sharp. All four MT-70
        # instruments must put their fundamental at the written
        # pitch (A4 = 440 Hz here, tolerance +/-50 cents).
        for iid in ("mt70_chorus", "mt70_jazz_organ_1",
                    "mt70_wood_wind", "mt70_xylophone"):
            sig = marbletone_extras.render_note(iid, 69, 1.0, 2)
            window = sig[5000:30000]
            spectrum = np.abs(np.fft.rfft(
                window * np.hanning(len(window))))
            peak_bin = int(np.argmax(spectrum))
            left, center, right = spectrum[peak_bin - 1:peak_bin + 2]
            offset = 0.5 * (left - right) / (left - 2 * center + right)
            peak_hz = (peak_bin + offset) * 44100 / len(window)
            cents = 1200 * math.log2(peak_hz / 440.0)
            self.assertLessEqual(abs(cents), 50, (iid, peak_hz, cents))

    def test_velocity_curve_mt70_violin_casio(self):
        for iid in marbletone_extras.INSTRUMENTS:
            rms = [float(np.sqrt(np.mean(
                marbletone_extras.render_note(iid, 60, 0.5, vel) ** 2)))
                for vel in (1, 2, 3)]
            self.assertLess(rms[0], rms[1], (iid, rms))
            self.assertLess(rms[1], rms[2], (iid, rms))

    def test_all_sfx_render_without_pygame(self):
        self.assertNotIn("pygame", sys.modules)
        for name, (_gen, spec, _desc, _legacy) \
                in marbletone_extras.SFX.items():
            kwargs = {"frequency": 440.0} if "frequency" in spec else {}
            sig = marbletone_extras.render_sfx(name, **kwargs)
            self.assertTrue(np.all(np.isfinite(sig)), name)
            self.assertGreater(float(np.max(np.abs(sig))), 0.01, name)
            self.assertAlmostEqual(
                len(sig) / 44100,
                marbletone_extras.sfx_duration(name, kwargs),
                delta=0.01, msg=name)

    def test_package_imports_with_pygame_blocked(self):
        root = Path(__file__).resolve().parent.parent
        code = (
            "import sys; sys.modules['pygame'] = None; "
            "import ohrinator_wrapper; "
            "from ohrinator_wrapper.engines import marbletone_extras; "
            "marbletone_extras.render_sfx('pop'); "
            "marbletone_extras.render_note('violin_bowed', 69, 0.2, 2); "
            "print('ok')")
        result = subprocess.run(
            [sys.executable, "-c", code], cwd=root,
            capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("ok", result.stdout)

    def test_unknown_sfx_and_params_rejected(self):
        song = copy.deepcopy(MINI_SONG)
        song["tracks"].append(
            {"name": "FX", "type": "sfx",
             "events": [{"beat": 0, "sfx": "laser"},
                        {"beat": 1, "sfx": "regrow_chime"},
                        {"beat": 2, "sfx": "pop", "frequency": 440},
                        {"beat": 3, "sfx": "fanfare", "duration": 2}]})
        errors = errors_of(song)
        self.assertTrue(any("events[0].sfx" in e for e in errors), errors)
        self.assertTrue(any("events[1].frequency" in e for e in errors),
                        errors)
        self.assertTrue(any("events[2].frequency" in e for e in errors),
                        errors)
        self.assertTrue(any("events[3].duration" in e for e in errors),
                        errors)

    def test_sfx_track_renders_deterministically(self):
        song = copy.deepcopy(MINI_SONG)
        song["tracks"].append(
            {"name": "FX", "type": "sfx", "gain": 0.8, "pan": 0.3,
             "events": [{"beat": 0, "sfx": "pop"},
                        {"beat": 1, "sfx": "regrow_chime",
                         "frequency": 880},
                        {"beat": 2, "sfx": "explosion_puff",
                         "gain": 0.5}]})
        canonical, warnings = validate_song(song)
        self.assertEqual(warnings, [])
        mix_a, report = render_song(canonical, warnings)
        mix_b, _ = render_song(canonical)
        self.assertTrue(np.array_equal(mix_a, mix_b))
        self.assertEqual(report["sfx_count"], 3)
        self.assertGreater(report["peak"], 0.1)


class TestSfxPitch(unittest.TestCase):
    def test_pitch_resampling_scales_duration(self):
        base = marbletone_extras.render_sfx("collect_blip")
        up = marbletone_extras.render_sfx("collect_blip", pitch=12)
        down = marbletone_extras.render_sfx("collect_blip", pitch=-12)
        self.assertAlmostEqual(len(up) / len(base), 0.5, delta=0.01)
        self.assertAlmostEqual(len(down) / len(base), 2.0, delta=0.01)
        self.assertAlmostEqual(
            marbletone_extras.sfx_duration("collect_blip", {}, pitch=12),
            marbletone_extras.sfx_duration("collect_blip", {}) / 2,
            delta=1e-9)
        # Fanfare (fixed duration) and frequency SFX transpose too.
        fanfare = marbletone_extras.render_sfx("fanfare", pitch=12)
        self.assertAlmostEqual(
            len(fanfare) / 44100,
            marbletone_extras.sfx_duration("fanfare", {}, pitch=12),
            delta=0.01)
        chime = marbletone_extras.render_sfx(
            "regrow_chime", frequency=880, pitch=7)
        chime_base = marbletone_extras.render_sfx(
            "regrow_chime", frequency=880)
        self.assertTrue(np.all(np.isfinite(chime)))
        self.assertAlmostEqual(len(chime) / len(chime_base),
                               2 ** (-7 / 12), delta=0.01)

    def test_pitch_zero_is_ingame_octave_below_raw(self):
        # Octave correction (kptnnss, confirmed by ear 2026-12-19):
        # pitch 0 = in-game sound = old pitch -12, pitch +12 =
        # previous sound (raw generator sequence). All 14 SFX.
        self.assertEqual(marbletone_extras.SFX_BASE_PITCH, -12.0)
        self.assertEqual(len(marbletone_extras.SFX), 14)
        for name, (_gen, spec, _desc, _legacy) \
                in marbletone_extras.SFX.items():
            kwargs = {"frequency": 440.0} if "frequency" in spec else {}
            ingame = marbletone_extras.render_sfx(name, **kwargs)
            zero = marbletone_extras.render_sfx(
                name, pitch=0, **kwargs)
            raw = marbletone_extras.render_sfx(
                name, pitch=12, **kwargs)
            self.assertTrue(np.array_equal(ingame, zero), name)
            # Twice as long as the raw sequence ...
            self.assertAlmostEqual(len(ingame) / len(raw), 2.0,
                                   delta=0.01, msg=name)
            self.assertAlmostEqual(
                marbletone_extras.sfx_duration(name, kwargs),
                2 * marbletone_extras.sfx_duration(
                    name, kwargs, pitch=12),
                delta=1e-9, msg=name)
            # ... and exactly the resampling of the raw sequence at
            # half speed (old pitch -12).
            positions = np.arange(len(ingame)) * 0.5
            expected = np.interp(positions, np.arange(len(raw)), raw)
            self.assertTrue(np.allclose(ingame, expected), name)

    def test_pitch_validation(self):
        song = copy.deepcopy(MINI_SONG)
        song["tracks"].append(
            {"name": "FX", "type": "sfx",
             "events": [{"beat": 0, "sfx": "pop", "pitch": 99},
                        {"beat": 1, "sfx": "pop", "pitch": "high"},
                        {"beat": 2, "sfx": "pop", "pitch": -24.5}]})
        errors = errors_of(song)
        self.assertTrue(any("events[0].pitch" in e for e in errors),
                        errors)
        self.assertTrue(any("events[1].pitch" in e for e in errors),
                        errors)
        self.assertTrue(any("events[2].pitch" in e for e in errors),
                        errors)
        with self.assertRaises(ValueError):
            marbletone_extras.render_sfx("pop", pitch=99)

    def test_pitch_in_catalog_and_schema(self):
        for sfx in build_catalog()["sfx"]:
            self.assertIn("pitch", sfx["params"], sfx["id"])
            self.assertEqual(sfx["params"]["pitch"]["min"], -24.0)
            self.assertEqual(sfx["params"]["pitch"]["max"], 24.0)
            self.assertEqual(sfx["params"]["pitch"]["default"], 0)
        pitch_schema = song_schema()["definitions"]["sfx_event"][
            "properties"]["pitch"]
        self.assertEqual(pitch_schema["minimum"], -24.0)
        self.assertEqual(pitch_schema["maximum"], 24.0)

    def test_sfx_pitch_track_renders_deterministically(self):
        song = copy.deepcopy(MINI_SONG)
        song["tracks"].append(
            {"name": "FX", "type": "sfx",
             "events": [{"beat": 0, "sfx": "collect_blip", "pitch": -12},
                        {"beat": 1, "sfx": "collect_blip", "pitch": 0.5},
                        {"beat": 2, "sfx": "pop", "pitch": 12}]})
        canonical, warnings = validate_song(song)
        self.assertEqual(warnings, [])
        self.assertEqual(
            [e["pitch"] for e in canonical["tracks"][-1]["events"]],
            [-12.0, 0.5, 12.0])
        mix_a, report = render_song(canonical, warnings)
        mix_b, _ = render_song(canonical)
        self.assertTrue(np.array_equal(mix_a, mix_b))
        self.assertEqual(report["sfx_count"], 3)


class TestMeow(unittest.TestCase):
    def test_meow_in_catalog(self):
        ids = [i["id"] for i in build_catalog()["instruments"]]
        self.assertIn("meow_additive", ids)

    def test_meow_deterministic(self):
        for midi, velocity in ((48, 1), (60, 2), (72, 3)):
            a = instrument_engine.render_note(
                "meow_additive", midi, 0.5, velocity)
            b = instrument_engine.render_note(
                "meow_additive", midi, 0.5, velocity)
            self.assertTrue(np.array_equal(a, b), (midi, velocity))

    def test_meow_gain_calibrated_and_velocity_curve(self):
        means = []
        for velocity in (1, 2, 3):
            rms = [float(np.sqrt(np.mean(
                instrument_engine.render_note(
                    "meow_additive", midi, 0.5, velocity) ** 2)))
                for midi in (48, 60, 72)]
            means.append(float(np.mean(rms)))
        # Target like all instruments: velocity-2 mean 0.085.
        self.assertAlmostEqual(means[1], 0.085, delta=0.002)
        self.assertLess(means[0], means[1])
        self.assertLess(means[1], means[2])

    def test_all_instruments_gain_calibrated(self):
        # 53 of 54 instruments (engine + MarbleTone + turbo
        # extras) at an RMS mean of 0.085 (velocity 2, 0.5 s,
        # MIDI 48/60/72) and velocity-3 peak <= 0.72. Turbo
        # extras added 2026-12-28. Documented exception:
        # reverse_cymbal is a transition effect whose sharp late
        # swell is gain-set by peak (vel. 3 peak about 0.71),
        # not RMS-equal -- RMS equality would clip or bury it.
        renderers = [(iid, instrument_engine.render_note)
                     for iid, _ in instrument_engine.INSTRUMENT_CATALOG]
        renderers += [(iid, marbletone_extras.render_note)
                      for iid in marbletone_extras.INSTRUMENTS]
        renderers += [(iid, turbo_extras.render_note)
                      for iid in turbo_extras.INSTRUMENTS]
        self.assertEqual(len(renderers), 54)
        for iid, render in renderers:
            rms = [float(np.sqrt(np.mean(render(iid, midi, 0.5, 2) ** 2)))
                   for midi in (48, 60, 72)]
            if iid != "reverse_cymbal":
                self.assertAlmostEqual(float(np.mean(rms)), 0.085,
                                       delta=0.002, msg=iid)
            peak = max(float(np.max(np.abs(render(iid, midi, 0.5, 3))))
                       for midi in (48, 60, 72))
            self.assertLessEqual(peak, 0.72, iid)
            if iid == "reverse_cymbal":
                self.assertAlmostEqual(peak, 0.71, delta=0.02)

    def test_meow_track_no_warning_and_deterministic(self):
        song = copy.deepcopy(MINI_SONG)
        song["tracks"][0] = {
            "name": "Cat", "type": "instrument",
            "instrument": "meow_additive",
            "events": [{"beat": 0, "note": "E5", "beats": 1,
                        "velocity": 2},
                       {"beat": 1, "note": "C5", "beats": 1,
                        "velocity": 3}]}
        canonical, warnings = validate_song(song)
        self.assertEqual(warnings, [])
        mix_a, _ = render_song(canonical, warnings)
        mix_b, _ = render_song(canonical)
        self.assertTrue(np.array_equal(mix_a, mix_b))


class FakeRawPlayer:
    def __init__(self):
        self.released = False

    def isPlaying(self):
        return False

    def stop(self):
        pass

    def reset(self):
        pass

    def release(self):
        self.released = True


class FakeBackend:
    """Records every start and checks the WAV at the moment of starting."""

    name = "fake"

    def __init__(self):
        self.calls = []

    def start(self, path):
        path = Path(path)
        with wave.open(str(path), "rb") as wav:
            channels = wav.getnchannels()
            frames = wav.getnframes()
            raw = wav.readframes(frames)
        peak = float(np.max(np.abs(
            np.frombuffer(raw, dtype="<i2").astype(np.float64))))
        self.calls.append({"path": str(path), "exists": path.is_file(),
                           "channels": channels, "frames": frames,
                           "peak": peak})
        return FakeRawPlayer()


class FakeMediaPlayer(FakeRawPlayer):
    def setDataSource(self, path):
        self.path = path

    def prepare(self):
        pass

    def start(self):
        pass


class FakePygameChannel:
    """pygame channel: busy until stop() or the poll budget is used up."""

    def __init__(self, busy_polls=None):
        self.busy_polls = busy_polls
        self.stopped = False
        self.stop_calls = 0

    def get_busy(self):
        if self.stopped:
            return False
        if self.busy_polls is None:
            return True
        if self.busy_polls <= 0:
            return False
        self.busy_polls -= 1
        return True

    def stop(self):
        self.stop_calls += 1
        self.stopped = True


class FakePygameSound:
    def __init__(self, mixer, path):
        self.mixer = mixer
        self.path = path
        self.play_calls = 0

    def play(self):
        self.play_calls += 1
        self.mixer.channel.stopped = False
        return self.mixer.channel


class FakePygameMixer:
    def __init__(self, busy_polls=None):
        self.initialized = None
        self.init_kwargs = None
        self.sounds = []
        self.channel = FakePygameChannel(busy_polls=busy_polls)

    def get_init(self):
        return self.initialized

    def init(self, **kwargs):
        self.init_kwargs = kwargs
        self.initialized = (kwargs.get("frequency"), kwargs.get("size"),
                            kwargs.get("channels"))

    def Sound(self, path):  # noqa: N802 - pygame API
        sound = FakePygameSound(self, path)
        self.sounds.append(sound)
        return sound


def make_fake_pygame(busy_polls=None):
    module = types.ModuleType("pygame")
    module.mixer = FakePygameMixer(busy_polls=busy_polls)
    return module


class TestTurboExtras(unittest.TestCase):
    """Five voices from midi_mashup_II_Turbo.py (2026-12-28)."""

    IDS = ("kalimba", "glockenspiel", "bassoon", "cello",
           "reverse_cymbal")

    def test_in_catalog_with_description_and_playstyle(self):
        by_id = {i["id"]: i for i in build_catalog()["instruments"]}
        for iid in self.IDS:
            self.assertIn(iid, by_id)
            self.assertEqual(by_id[iid]["source"], "turbo_extras")
            self.assertTrue(by_id[iid]["description"])
            self.assertTrue(by_id[iid]["playstyle"])
        # Glockenspiel is its own voice, not the MT-70 xylophone.
        self.assertIn("mt70_xylophone", by_id)
        self.assertNotEqual(by_id["glockenspiel"]["label"],
                            by_id["mt70_xylophone"]["label"])

    def test_render_and_velocity_curve(self):
        for iid in self.IDS:
            means = []
            for velocity in (1, 2, 3):
                rms = [float(np.sqrt(np.mean(
                    turbo_extras.render_note(iid, midi, 0.5,
                                             velocity) ** 2)))
                    for midi in (48, 60, 72)]
                means.append(float(np.mean(rms)))
            if iid != "reverse_cymbal":  # effect, peak-set gain
                self.assertAlmostEqual(means[1], 0.085, delta=0.002,
                                       msg=iid)
            self.assertLess(means[0], means[1], iid)
            self.assertLess(means[1], means[2], iid)

    def test_deterministic_including_reverse_cymbal_noise(self):
        for iid in self.IDS:
            a = turbo_extras.render_note(iid, 60, 1.0, 2)
            b = turbo_extras.render_note(iid, 60, 1.0, 2)
            self.assertTrue(np.array_equal(a, b), iid)
        # Reverse cymbal pitch is irrelevant, length is swell time.
        self.assertTrue(np.array_equal(
            turbo_extras.render_note("reverse_cymbal", 48, 1.0, 2),
            turbo_extras.render_note("reverse_cymbal", 72, 1.0, 2)))

    def test_reverse_cymbal_swells_and_cuts_at_end(self):
        # Approved by ear 2026-12-28: uneven sharp swell, peak at
        # the very end, hard cut, no decay tail after the note.
        sig = turbo_extras.render_note("reverse_cymbal", 60, 1.0, 2)
        sr = turbo_extras.SAMPLE_RATE
        self.assertEqual(len(sig), sr)  # nothing after the cut
        tenth = len(sig) // 10
        first = float(np.sqrt(np.mean(sig[:tenth] ** 2)))
        last = float(np.sqrt(np.mean(sig[-tenth:] ** 2)))
        self.assertGreater(last, 10 * first)
        peak_at = int(np.argmax(np.abs(sig))) / len(sig)
        self.assertGreaterEqual(peak_at, 0.95)

    def test_song_with_all_five_validates_and_renders(self):
        song = copy.deepcopy(MINI_SONG)
        song["tracks"] = [
            {"name": iid, "type": "instrument", "instrument": iid,
             "events": [{"beat": 0, "note": "C4", "beats": 2,
                         "velocity": 2}]}
            for iid in self.IDS]
        canonical, warnings = validate_song(song)
        self.assertEqual(warnings, [])
        mix_a, _ = render_song(canonical, warnings)
        mix_b, _ = render_song(canonical)
        self.assertTrue(np.array_equal(mix_a, mix_b))
        self.assertGreater(float(np.max(np.abs(mix_a))), 0.0)


class TestPlayback(unittest.TestCase):
    def test_detect_prefers_jnius_mediaplayer(self):
        jnius = types.ModuleType("jnius")
        jnius.autoclass = lambda name: FakeMediaPlayer
        with mock.patch.dict(sys.modules, {"jnius": jnius}), \
                mock.patch.object(playback.shutil, "which",
                                  return_value="/usr/bin/ffplay"):
            backend = playback.detect_backend()
        self.assertIn("mediaplayer", backend.name)

    def test_detect_desktop_fallback(self):
        with mock.patch.dict(sys.modules,
                             {"jnius": None, "androidhelper": None, "pygame": None}), \
                mock.patch.object(
                    playback.shutil, "which",
                    side_effect=lambda prog: "/usr/bin/paplay"
                    if prog == "paplay" else None):
            backend = playback.detect_backend()
        self.assertEqual(backend.name, "desktop (paplay)")

    def test_desktop_backend_command(self):
        backend = playback._DesktopBackend("ffplay", "/usr/bin/ffplay")
        with mock.patch.object(playback.subprocess, "Popen") as popen:
            backend.start("/tmp/x.wav")
        cmd = popen.call_args[0][0]
        self.assertEqual(cmd[:3], ["/usr/bin/ffplay", "-nodisp",
                                   "-autoexit"])
        self.assertEqual(cmd[-1], "/tmp/x.wav")

    def test_detect_intent_before_desktop(self):
        with mock.patch.dict(sys.modules,
                             {"jnius": None, "androidhelper": None, "pygame": None}), \
                mock.patch.object(
                    playback.shutil, "which",
                    side_effect=lambda prog: f"/usr/bin/{prog}"
                    if prog in ("am", "ffplay") else None):
            backend = playback.detect_backend()
        self.assertEqual(backend.name, "android-intent (am)")

    def test_detect_pygame_before_intent_and_desktop(self):
        with mock.patch.dict(sys.modules,
                             {"jnius": None, "androidhelper": None,
                              "pygame": make_fake_pygame()}), \
                mock.patch.object(
                    playback.shutil, "which",
                    side_effect=lambda prog: f"/usr/bin/{prog}"
                    if prog in ("am", "ffplay") else None):
            backend = playback.detect_backend()
        self.assertEqual(backend.name, "pygame.mixer")

    def test_pygame_backend_plays_and_waits(self):
        fake_pygame = make_fake_pygame(busy_polls=2)
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.dict(sys.modules,
                                {"jnius": None, "androidhelper": None,
                                 "pygame": fake_pygame}), \
                mock.patch.object(playback.shutil, "which",
                                  return_value=None):
            handle = playback.play_samples(
                np.sin(np.arange(4410) / 10.0), stem="mini",
                generated_dir=Path(tmp) / "generated")
            self.assertEqual(handle.backend_name, "pygame.mixer")
            mixer = fake_pygame.mixer
            self.assertEqual(mixer.init_kwargs["frequency"], 44100)
            self.assertEqual(mixer.init_kwargs["size"], -16)
            self.assertEqual(mixer.init_kwargs["channels"], 2)
            self.assertEqual(len(mixer.sounds), 1)
            self.assertEqual(mixer.sounds[0].play_calls, 1)
            self.assertTrue(Path(mixer.sounds[0].path).is_file())
            self.assertEqual(Path(mixer.sounds[0].path).parent.name,
                             "generated")
            # wait=True waited until the channel ended and released it.
            self.assertFalse(handle.is_playing())
            self.assertGreaterEqual(mixer.channel.stop_calls, 1)

    def test_pygame_backend_stop(self):
        fake_pygame = make_fake_pygame()    # busy until stop()
        backend = playback._PygameBackend(fake_pygame)
        with tempfile.TemporaryDirectory() as tmp:
            handle = playback.play_samples(
                np.zeros(4410), stem="mini", wait=False,
                backend=backend,
                generated_dir=Path(tmp) / "generated")
            self.assertTrue(handle.is_playing())
            handle.stop()
            self.assertFalse(handle.is_playing())
            self.assertEqual(fake_pygame.mixer.channel.stop_calls, 1)
            # Mixer stays initialized, a second playback works.
            handle2 = playback.play_samples(
                np.zeros(4410), stem="mini", wait=False,
                backend=backend,
                generated_dir=Path(tmp) / "generated")
            self.assertTrue(handle2.is_playing())
            handle2.stop()
            self.assertEqual(len(fake_pygame.mixer.sounds), 2)

    def test_missing_pygame_falls_back_to_intent(self):
        with mock.patch.dict(sys.modules,
                             {"jnius": None, "androidhelper": None,
                              "pygame": None}), \
                mock.patch.object(
                    playback.shutil, "which",
                    side_effect=lambda prog: "/system/bin/am"
                    if prog == "am" else None):
            backend = playback.detect_backend()
        self.assertEqual(backend.name, "android-intent (am)")

    def test_intent_backend_command_and_error_output(self):
        backend = playback._IntentBackend("/system/bin/am")
        ok = subprocess.CompletedProcess(
            args=[], returncode=0,
            stdout="Starting: Intent { act=android.intent.action.VIEW }",
            stderr="")
        with mock.patch.object(playback.subprocess, "run",
                               return_value=ok) as run:
            player = backend.start("/storage/emulated/0/x.wav")
        cmd = run.call_args[0][0]
        self.assertEqual(cmd[:4], ["/system/bin/am", "start", "-a",
                                   "android.intent.action.VIEW"])
        self.assertIn("file:///storage/emulated/0/x.wav", cmd)
        self.assertIn("audio/x-wav", cmd)
        player.stop()               # no-op, must not raise
        self.assertFalse(player.isPlaying())
        denied = subprocess.CompletedProcess(
            args=[], returncode=0, stdout="",
            stderr="java.lang.SecurityException: Permission Denial")
        with mock.patch.object(playback.subprocess, "run",
                               return_value=denied):
            with self.assertRaises(RuntimeError):
                backend.start("/storage/emulated/0/x.wav")

    def test_desktop_mpv_and_termux_commands(self):
        for program, expected in (
                ("mpv", ["/usr/bin/mpv", "--no-video"]),
                ("termux-media-player",
                 ["/usr/bin/termux-media-player", "play"])):
            backend = playback._DesktopBackend(program,
                                               f"/usr/bin/{program}")
            with mock.patch.object(playback.subprocess, "Popen") as popen:
                backend.start("/tmp/x.wav")
            cmd = popen.call_args[0][0]
            self.assertEqual(cmd[:2], expected)
            self.assertEqual(cmd[-1], "/tmp/x.wav")

    def test_generated_fallback_to_temp_with_note(self):
        with tempfile.TemporaryDirectory() as tmp:
            blocker = Path(tmp) / "blocker"
            blocker.write_text("not a folder", encoding="utf-8")
            fake = FakeBackend()
            handle = playback.play_samples(
                np.zeros(4410), stem="mini", backend=fake,
                generated_dir=blocker / "generated")
            self.assertTrue(any("not writable" in warning
                                for warning in handle.warnings))
            # Temp fallback is cleaned up after wait=True.
            self.assertFalse(Path(fake.calls[0]["path"]).exists())

    def test_no_jnienv_hint(self):
        jnius = types.ModuleType("jnius")

        def no_jnienv(name):
            raise RuntimeError("No JNIEnv available in Terminal")

        jnius.autoclass = no_jnienv
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.dict(sys.modules,
                                {"jnius": jnius,
                                 "androidhelper": None, "pygame": None}), \
                mock.patch.object(playback.shutil, "which",
                                  return_value=None):
            with self.assertRaises(PlaybackError) as ctx:
                playback.play_samples(
                    np.zeros(4410),
                    generated_dir=Path(tmp) / "generated")
        self.assertIn("No JNIEnv", " ".join(ctx.exception.attempts))
        self.assertIn("Run-Button", ctx.exception.hint)
        self.assertIn("pygame.mixer", ctx.exception.hint)
        self.assertIn("pip install pygame", ctx.exception.hint)

    def test_no_backend_clear_error_and_wav_kept(self):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.dict(sys.modules,
                                {"jnius": None, "androidhelper": None, "pygame": None}), \
                mock.patch.object(playback.shutil, "which",
                                  return_value=None):
            with self.assertRaises(PlaybackError) as ctx:
                playback.play_samples(
                    np.zeros(4410), stem="mini",
                    generated_dir=Path(tmp) / "generated")
            attempts = " ".join(ctx.exception.attempts)
            self.assertIn("jnius", attempts)
            self.assertIn("pygame.mixer", attempts)
            self.assertIn("android-intent", attempts)
            self.assertIn("ffplay", attempts)
            self.assertIn("pip install pygame", ctx.exception.hint)
            wav_path = Path(ctx.exception.wav_path)
            self.assertTrue(wav_path.is_file())
            self.assertEqual(wav_path.parent.name, "generated")
            self.assertTrue(wav_path.name.startswith("mini_"))

    def test_play_song_fake_backend_generated_and_keep(self):
        yaml_text = (
            "title: Mini\nbpm: 120\nseed: 7\ntracks:\n"
            "  - name: Piano\n    type: instrument\n"
            "    instrument: piano\n"
            "    events: [{beat: 0, note: C4, beats: 1}]\n")
        with tempfile.TemporaryDirectory() as tmp:
            song_path = Path(tmp) / "mini.yaml"
            song_path.write_text(yaml_text, encoding="utf-8")
            generated = Path(tmp) / "generated"
            fake = FakeBackend()
            handle = playback.play_song(song_path, backend=fake,
                                        generated_dir=generated)
            self.assertEqual(handle.report["title"], "Mini")
            self.assertEqual(len(fake.calls), 1)
            call = fake.calls[0]
            self.assertTrue(call["exists"])
            self.assertEqual(call["channels"], 2)
            self.assertGreater(call["peak"], 0)
            # WAV is kept in generated/, descriptive name.
            wav_path = Path(call["path"])
            self.assertTrue(wav_path.is_file())
            self.assertEqual(wav_path.parent, generated)
            self.assertTrue(wav_path.name.startswith("mini_"))
            self.assertEqual(handle.path, str(wav_path))
            keep = Path(tmp) / "keep.wav"
            playback.play_song(song_path, backend=FakeBackend(),
                               keep_wav=keep)
            self.assertTrue(keep.is_file())

    def test_preview_instrument_sfx_drum_not_silent(self):
        with tempfile.TemporaryDirectory() as tmp:
            generated = Path(tmp) / "generated"
            for preview in (
                    lambda fake: playback.preview_instrument(
                        "meow_additive", note="E5", backend=fake,
                        generated_dir=generated),
                    lambda fake: playback.preview_instrument(
                        "MT70 Chorus", note="C4", backend=fake,
                        generated_dir=generated),
                    lambda fake: playback.preview_sfx(
                        "pop", pitch=7, backend=fake,
                        generated_dir=generated),
                    lambda fake: playback.preview_sfx(
                        "regrow_chime", frequency=659.25, backend=fake,
                        generated_dir=generated),
                    lambda fake: playback.preview_drum(
                        "kick", style="rock", backend=fake,
                        generated_dir=generated)):
                fake = FakeBackend()
                handle = preview(fake)
                self.assertEqual(len(fake.calls), 1)
                self.assertGreater(fake.calls[0]["peak"], 0)
                self.assertGreater(handle.duration, 0)
                self.assertTrue(Path(handle.path).is_file())
                self.assertEqual(Path(handle.path).parent, generated)
            # Preview uses the same octave correction: pop at
            # pitch 0 lasts twice as long as at pitch +12.
            fake0, fake12 = FakeBackend(), FakeBackend()
            h0 = playback.preview_sfx(
                "pop", pitch=0, backend=fake0, generated_dir=generated)
            h12 = playback.preview_sfx(
                "pop", pitch=12, backend=fake12,
                generated_dir=generated)
            # (Preview appends a tail, hence difference
            # instead of ratio: pop raw 0.16 s, in-game 0.32 s.)
            self.assertAlmostEqual(h0.duration - h12.duration, 0.16,
                                   delta=0.02)
            names = [p.name for p in generated.glob("*.wav")]
            self.assertTrue(any(
                name.startswith("preview_meow_additive_E5_")
                for name in names), names)

    def test_preview_invalid_ids_and_params(self):
        fake = FakeBackend()
        for preview in (
                lambda: playback.preview_instrument(
                    "didgeridoo", backend=fake),
                lambda: playback.preview_instrument(
                    "piano", note="H4", backend=fake),
                lambda: playback.preview_instrument(
                    "piano", velocity=5, backend=fake),
                lambda: playback.preview_sfx("bongo", backend=fake),
                lambda: playback.preview_sfx("regrow_chime",
                                             backend=fake),
                lambda: playback.preview_sfx("pop", frequency=440,
                                             backend=fake),
                lambda: playback.preview_sfx("pop", pitch=99,
                                             backend=fake),
                lambda: playback.preview_drum("bongo", backend=fake),
                lambda: playback.preview_drum("kick", style="polka",
                                              backend=fake)):
            with self.assertRaises(ValueError):
                preview()
        self.assertEqual(fake.calls, [])


class TestPromptBuilderSync(unittest.TestCase):
    """prompt_builder.html embeds the catalog so it works via file://.

    This test is the drift guard: if instruments, drum styles or SFX
    change in the catalog, the builder page must be updated in the
    same change (see AGENTS.md, "Keeping the prompt builder in sync").
    """

    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parent.parent
        cls.html = (root / "prompt_builder.html").read_text(
            encoding="utf-8")
        cls.catalog = json.loads(
            (root / "catalog.json").read_text(encoding="utf-8"))

    def embedded(self, const_name):
        match = re.search(
            r"const %s = (\[.*?\]);" % const_name, self.html, re.S)
        self.assertIsNotNone(match, const_name + " not found in builder")
        return json.loads(match.group(1))

    def test_instrument_ids_match_catalog(self):
        embedded = [i["id"] for i in self.embedded("INSTRUMENTS")]
        catalog = [i["id"] for i in self.catalog["instruments"]]
        self.assertEqual(len(embedded), len(set(embedded)),
                         "duplicate instrument IDs in prompt_builder.html")
        self.assertEqual(sorted(embedded), sorted(catalog))

    def test_drum_styles_match_catalog(self):
        self.assertEqual(sorted(self.embedded("DRUM_STYLES")),
                         sorted(self.catalog["drum_styles"]))

    def test_sfx_ids_match_catalog(self):
        embedded = [s["id"] for s in self.embedded("SFX")]
        catalog = [s["id"] for s in self.catalog["sfx"]]
        self.assertEqual(len(embedded), len(set(embedded)),
                         "duplicate SFX IDs in prompt_builder.html")
        self.assertEqual(sorted(embedded), sorted(catalog))

    def test_genre_and_mood_suggestions_exist(self):
        known = {i["id"] for i in self.catalog["instruments"]}
        referenced = set()
        for match in re.finditer(r"(?:core|extra):\[([^\]]+)\]",
                                 self.html):
            referenced |= set(re.findall(r'"([a-z0-9_]+)"',
                                         match.group(1)))
        self.assertTrue(referenced, "no genre/mood suggestions found")
        self.assertEqual(referenced - known, set())

    def test_builder_writes_sections_list(self):
        # The generated prompt must carry the exact sections list
        # (both targets share buildPrompt; the chat target also
        # explains the format).
        self.assertIn('"sections:"', self.html)
        self.assertIn("start_bar: ", self.html)
        self.assertIn("title, bpm, seed, sections, tracks", self.html)

    def test_structure_templates_present(self):
        for template_id in ("pop_standard", "pop_extended",
                            "theme_variations", "aaa", "blues12",
                            "head_solos", "funk_vamp", "build_drop",
                            "chiptune_loop", "ambient_flow"):
            self.assertIn('id:"%s"' % template_id, self.html)
        for name in ("Pop/Rock Standard", "Pop/Rock Extended",
                     "Theme and Variations", "AAA (Strophic)",
                     "12-Bar Blues", "Jazz/Bossa Head & Solos",
                     "Funk Vamp", "Electronic Build & Drop",
                     "Chiptune Loop", "Ambient Flow"):
            self.assertIn(name, self.html)
        # Dropdown + per-element checkboxes + warning line.
        self.assertIn('id="structureTemplate"', self.html)
        self.assertIn('id="structureElements"', self.html)
        self.assertIn('id="structureWarning"', self.html)
        self.assertIn("At least one structure element", self.html)

    def test_structure_genre_suggestions_and_dirty_flag(self):
        for mapping in ('"Pop",        structure:"pop_standard"',
                        '"Rock",       structure:"pop_standard"',
                        '"Funk",       structure:"funk_vamp"',
                        '"Jazz",       structure:"head_solos"',
                        '"Bossa Nova", structure:"head_solos"',
                        '"House",      structure:"build_drop"',
                        '"Techno",     structure:"build_drop"',
                        '"Chiptune",   structure:"chiptune_loop"',
                        '"Ballad",     structure:"aaa"',
                        '"Ambient",    structure:"ambient_flow"'):
            self.assertIn(mapping, self.html)
        # A manually chosen structure survives genre switches.
        self.assertIn("if (!state.dirty.structure)", self.html)
        self.assertIn("state.dirty.structure = true", self.html)

    def test_structure_allocation_is_musical_not_proportional(self):
        # The old proportional split (Intro 3 / Verse 9 / Chorus 9) is gone.
        self.assertNotIn("function structureFor", self.html)
        self.assertNotIn("Math.round(bars / 8)", self.html)
        self.assertNotIn("Suggested structure", self.html)
        # Musical allocation: element kinds, 4-bar chunks, 2-bar steps,
        # 12-bar blues blocks with the I-IV-V hint in the prompt.
        self.assertIn("const STRUCTURE_TEMPLATES", self.html)
        self.assertIn("function allocateStructure", self.html)
        self.assertIn("12-bar blues progression", self.html)
        self.assertIn('"- Song structure (" + tpl.name + "): "', self.html)

    def test_builder_is_self_contained(self):
        # No external resources: the prompt builder must work offline
        # via file://. The only script allowed is the local
        # midi_fusion.js next to it (MIDI Fusion additionally reads
        # midi-archive/, which needs a server or GitHub Pages).
        self.assertNotRegex(self.html, r"https?://")
        self.assertNotRegex(self.html, r"<link\b")
        srcs = re.findall(r'<script[^>]+\bsrc="([^"]+)"', self.html)
        self.assertEqual(srcs, ["midi_fusion.js"])



class TestManualSync(unittest.TestCase):
    """MANUAL.md appendix is the long-form catalog reference.

    The appendix tables are generated from catalog.json; this test is
    the drift guard. If instruments, drums, styles or SFX change in
    the catalog, MANUAL.md must be updated in the same change (see
    AGENTS.md, "Keeping the prompt builder in sync").
    """

    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parent.parent
        cls.manual = (root / "MANUAL.md").read_text(encoding="utf-8")
        cls.catalog = json.loads(
            (root / "catalog.json").read_text(encoding="utf-8"))
        cls.agents = (root / "AGENTS.md").read_text(encoding="utf-8")
        cls.readme = (root / "README.md").read_text(encoding="utf-8")

    def appendix_ids(self, name):
        match = re.search(
            r"<!-- catalog-appendix:%s:start -->(.*?)"
            r"<!-- catalog-appendix:%s:end -->" % (name, name),
            self.manual, re.S)
        self.assertIsNotNone(match, name + " appendix not found")
        # First table column holds the ID in backticks.
        return re.findall(r"^\| `([a-z0-9_]+)` \|", match.group(1),
                          re.M)

    def test_instrument_ids_match_catalog(self):
        manual = self.appendix_ids("instruments")
        catalog = [i["id"] for i in self.catalog["instruments"]]
        self.assertEqual(len(manual), len(set(manual)),
                         "duplicate instrument IDs in MANUAL.md")
        self.assertEqual(sorted(manual), sorted(catalog))

    def test_drum_ids_and_styles_match_catalog(self):
        manual_drums = self.appendix_ids("drums")
        catalog_drums = [d["id"] for d in self.catalog["drums"]]
        self.assertEqual(len(manual_drums), len(set(manual_drums)),
                         "duplicate drum IDs in MANUAL.md")
        self.assertEqual(sorted(manual_drums), sorted(catalog_drums))
        manual_styles = self.appendix_ids("styles")
        self.assertEqual(len(manual_styles), len(set(manual_styles)),
                         "duplicate drum styles in MANUAL.md")
        self.assertEqual(sorted(manual_styles),
                         sorted(self.catalog["drum_styles"]))

    def test_sfx_ids_match_catalog(self):
        manual = self.appendix_ids("sfx")
        catalog = [s["id"] for s in self.catalog["sfx"]]
        self.assertEqual(len(manual), len(set(manual)),
                         "duplicate SFX IDs in MANUAL.md")
        self.assertEqual(sorted(manual), sorted(catalog))

    def test_manual_linked_and_in_sync_rule(self):
        self.assertIn("MANUAL.md", self.agents)
        self.assertIn("[MANUAL.md](MANUAL.md)", self.readme)
        # Sync rule list in AGENTS.md must name the manual.
        self.assertRegex(self.agents,
                         r"(?s)AGENTS\.md.*README\.md.*MANUAL\.md")


class TestExampleSongs(unittest.TestCase):
    def test_all_example_yamls_validate(self):
        # Every YAML under examples/ (templates and full songs in
        # examples/songs/) must stay valid, so no broken example
        # can slip into the package.
        root = Path(__file__).resolve().parent.parent
        files = sorted((root / "examples").rglob("*.yaml"))
        self.assertGreaterEqual(len(files), 12)
        for path in files:
            with self.subTest(example=path.name):
                data = yaml.safe_load(path.read_text(encoding="utf-8"))
                validate_song(data)


class TestRenderAll(unittest.TestCase):
    """render_all.py: inbox YAMLs validate + render automatically."""

    def run_inbox(self, base):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            summary = render_all.render_inbox(base)
        return summary, out.getvalue()

    def write_song(self, inbox, name="good.yaml", title="Mini"):
        song = copy.deepcopy(MINI_SONG)
        song["title"] = title
        (inbox / name).write_text(yaml.safe_dump(song),
                                  encoding="utf-8")

    def test_valid_renders_and_invalid_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            inbox = base / "inbox"
            inbox.mkdir()
            self.write_song(inbox)
            (inbox / "bad.yaml").write_text(
                "title: Bad\nbpm: 120\ntracks:\n"
                "  - name: P\n    type: instrument\n"
                "    instrument: nope\n"
                "    events: [{beat: 0, note: C4}]\n",
                encoding="utf-8")
            summary, output = self.run_inbox(base)
            self.assertEqual([i["name"] for i in summary["rendered"]],
                             ["good.yaml"])
            self.assertEqual([i["name"] for i in summary["failed"]],
                             ["bad.yaml"])
            self.assertIn("tracks[0].instrument",
                          summary["failed"][0]["error"])
            self.assertTrue((base / "rendered" / "good.wav").is_file())
            report = json.loads(
                (base / "rendered" / "good.report.json")
                .read_text(encoding="utf-8"))
            self.assertEqual(report["title"], "Mini")
            self.assertIn("source_sha256", report)
            self.assertIn("Summary:", output)

    def test_second_run_skips_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            inbox = base / "inbox"
            inbox.mkdir()
            self.write_song(inbox)
            first, _ = self.run_inbox(base)
            self.assertEqual(len(first["rendered"]), 1)
            second, _ = self.run_inbox(base)
            self.assertEqual(second["rendered"], [])
            self.assertEqual([i["name"] for i in second["skipped"]],
                             ["good.yaml"])

    def test_changed_yaml_renders_again(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            inbox = base / "inbox"
            inbox.mkdir()
            self.write_song(inbox)
            self.run_inbox(base)
            self.write_song(inbox, title="Mini 2")
            summary, _ = self.run_inbox(base)
            self.assertEqual([i["name"] for i in summary["rendered"]],
                             ["good.yaml"])
            report = json.loads(
                (base / "rendered" / "good.report.json")
                .read_text(encoding="utf-8"))
            self.assertEqual(report["title"], "Mini 2")

    def test_empty_inbox_is_friendly_and_ok(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = render_all.main(base)
            self.assertEqual(code, 0)
            self.assertTrue((base / "inbox").is_dir())
            self.assertIn("No songs found", out.getvalue())


class TestCli(unittest.TestCase):
    def run_cli(self, *args, cwd):
        return subprocess.run(
            [sys.executable, "-m", "ohrinator_wrapper", *args],
            cwd=cwd, capture_output=True, text=True, timeout=120)

    def test_validate_exit_codes(self):
        root = Path(__file__).resolve().parent.parent
        with tempfile.TemporaryDirectory() as tmp:
            good = Path(tmp) / "good.yaml"
            good.write_text(
                "title: T\nbpm: 120\ntracks:\n"
                "  - name: P\n    type: instrument\n"
                "    instrument: piano\n"
                "    events: [{beat: 0, note: C4}]\n")
            bad = Path(tmp) / "bad.yaml"
            bad.write_text(good.read_text().replace("piano", "nope"))
            env_cwd = root  # package lives in the proof-slice folder
            ok = self.run_cli("validate", str(good), cwd=env_cwd)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            fail = self.run_cli("validate", str(bad), cwd=env_cwd)
            self.assertEqual(fail.returncode, 2, fail.stderr)
            self.assertIn("tracks[0].instrument", fail.stderr)

    def test_preview_invalid_exit_code(self):
        root = Path(__file__).resolve().parent.parent
        fail = self.run_cli("preview", "instrument", "didgeridoo",
                            cwd=root)
        self.assertEqual(fail.returncode, 1, fail.stderr)
        self.assertIn("unknown instrument", fail.stderr)
        fail = self.run_cli("preview", "sfx", "regrow_chime", cwd=root)
        self.assertEqual(fail.returncode, 1, fail.stderr)
        self.assertIn("frequency", fail.stderr)


if __name__ == "__main__":
    unittest.main()
