"""CLI: catalog / validate / render / schema / play / preview.

Exit codes: 0 = ok, 2 = validation error, 1 = file/IO/playback
error.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import catalog, playback, render, song as song_module


def _dump(data, out_path=None) -> None:
    text = json.dumps(data, ensure_ascii=False, indent=2)
    if out_path:
        path = Path(out_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text + "\n", encoding="utf-8")
        print(f"written: {path}")
    else:
        print(text)


def _load_and_validate(path):
    """(canonical song, warnings), or raises SongValidationError/OSError."""
    return song_module.validate_song(song_module.load_song(path))


def cmd_catalog(args) -> int:
    data = catalog.build_catalog()
    if args.json or args.out:
        _dump(data, args.out)
    else:
        print(f"Catalog (proof slice), sample rate {data['sample_rate']} Hz")
        print(f"\nInstruments ({len(data['instruments'])}):")
        for inst in data["instruments"]:
            print(f"  {inst['id']:<22} {inst['label']:<22} {inst['category']}")
        print(f"\nDrums ({len(data['drums'])} IDs, "
              f"{len(data['drum_voices'])} voices): "
              + ", ".join(d["id"] for d in data["drums"]))
        print("Voices: " + ", ".join(data["drum_voices"])
              + ", plus ghost snare (ghost: true)")
        print("Styles: " + ", ".join(data["drum_styles"])
              + " (ek001: only kick, snare, closed hat, cowbell)")
        print(f"\nSFX ({len(data['sfx'])}):")
        for sfx in data["sfx"]:
            params = ", ".join(
                name + ("*" if spec["required"] else "")
                for name, spec in sfx["params"].items())
            legacy = " [Legacy]" if sfx["legacy"] else ""
            print(f"  {sfx['id']:<18} ({params}){legacy}  "
                  f"{sfx['description']}")
        print("\nInstrument velocity: 1-3, drum velocity: >0 to 1.5")
        print("SFX pitch: semitones -24..+24 relative to the "
              "in-game sound (pitch 0 = one octave below the raw "
              "sequence, pitch +12 = raw sequence; resampling)")
    return 0


def cmd_schema(args) -> int:
    _dump(song_module.song_schema(), args.out)
    return 0


def cmd_validate(args) -> int:
    canonical, warnings = _load_and_validate(args.song)
    for warning in warnings:
        print(f"Warning: {warning}", file=sys.stderr)
    events = sum(len(t["events"]) for t in canonical["tracks"])
    sections = canonical.get("sections", [])
    section_note = (f", {len(sections)} sections "
                    f"({', '.join(sec['name'] for sec in sections)})"
                    if sections else "")
    print(f"OK: '{canonical['title']}' – {len(canonical['tracks'])} tracks, "
          f"{events} events{section_note}, {canonical['bpm']:g} BPM, "
          f"seed {canonical['seed']}")
    if args.canonical:
        _dump(canonical, args.canonical)
    return 0


def cmd_render(args) -> int:
    canonical, warnings = _load_and_validate(args.song)
    mix, report = render.render_song(canonical, warnings)
    render.write_wav(mix, args.output)
    print(f"rendered: {args.output} "
          f"({report['duration_seconds']} s, peak {report['peak']}, "
          f"RMS {report['rms']}, normalization x"
          f"{report['normalization_gain']})")
    for warning in report["warnings"]:
        print(f"Warning: {warning}", file=sys.stderr)
    if args.report:
        _dump(report, args.report)
    if args.canonical:
        _dump(canonical, args.canonical)
    return 0


def _played(handle, what, wait) -> int:
    for warning in handle.warnings:
        print(f"Warning: {warning}", file=sys.stderr)
    if wait:
        print(f"played: {what} ({handle.duration:.1f} s, "
              f"backend: {handle.backend_name})")
    else:
        print(f"playback started: {what} ({handle.duration:.1f} s, "
              f"backend: {handle.backend_name})")
        print("Note: --no-wait returns immediately; whether "
              "playback continues after the program ends depends on "
              "the environment (desktop player/intent: yes, "
              "Pydroid MediaPlayer: possibly not).")
    print(f"WAV: {handle.path}")
    return 0


def cmd_play(args) -> int:
    handle = playback.play_song(
        args.song, wait=not args.no_wait, keep_wav=args.keep_wav,
        generated_dir=args.generated_dir)
    title = handle.report["title"] if handle.report else args.song
    return _played(handle, f"'{title}'", wait=not args.no_wait)


def cmd_preview_instrument(args) -> int:
    handle = playback.preview_instrument(
        args.instrument, note=args.note, velocity=args.velocity,
        duration=args.duration, wait=not args.no_wait,
        keep_wav=args.keep_wav, generated_dir=args.generated_dir)
    return _played(handle, f"{args.instrument} {args.note}",
                   wait=not args.no_wait)


def cmd_preview_sfx(args) -> int:
    handle = playback.preview_sfx(
        args.sfx, pitch=args.pitch, frequency=args.frequency,
        duration=args.duration, root=args.root,
        wait=not args.no_wait, keep_wav=args.keep_wav,
        generated_dir=args.generated_dir)
    return _played(handle, f"SFX {args.sfx}", wait=not args.no_wait)


def cmd_preview_drum(args) -> int:
    handle = playback.preview_drum(
        args.drum, style=args.style, velocity=args.velocity,
        wait=not args.no_wait, keep_wav=args.keep_wav,
        generated_dir=args.generated_dir)
    return _played(handle, f"{args.drum} ({args.style})",
                   wait=not args.no_wait)


def _add_playback_options(parser) -> None:
    parser.add_argument(
        "--no-wait", action="store_true",
        help="do not wait until the end (see note in the output)")
    parser.add_argument(
        "--keep-wav", metavar="PATH",
        help="store the rendered WAV at this path instead of in generated/")
    parser.add_argument(
        "--generated-dir", metavar="DIRECTORY",
        help="directory for rendered WAVs (default: generated/ in the "
             "project directory, or environment variable "
             "OHRINATOR_GENERATED_DIR)")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="ohrinator_wrapper",
        description="OHRINATOR Wrapper API (proof slice): "
                    "YAML song -> catalog/validation/render.")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("catalog", help="show instruments/drums/styles")
    p.add_argument("--json", action="store_true", help="output as JSON")
    p.add_argument("--out", help="write JSON to a file")
    p.set_defaults(func=cmd_catalog)

    p = sub.add_parser("schema", help="output the JSON schema of the song format")
    p.add_argument("--out", help="write to a file instead of stdout")
    p.set_defaults(func=cmd_schema)

    p = sub.add_parser("validate", help="check a song (without rendering)")
    p.add_argument("song", help="path to the YAML file")
    p.add_argument("--canonical", help="write the canonical JSON form")
    p.set_defaults(func=cmd_validate)

    p = sub.add_parser("render", help="render a song as a stereo WAV")
    p.add_argument("song", help="path to the YAML file")
    p.add_argument("-o", "--output", required=True, help="target WAV")
    p.add_argument("--report", help="write the render report as JSON")
    p.add_argument("--canonical", help="write the canonical song JSON")
    p.set_defaults(func=cmd_render)

    p = sub.add_parser(
        "play", help="render and play a song (Pydroid/desktop)")
    p.add_argument("song", help="path to the YAML file")
    _add_playback_options(p)
    p.set_defaults(func=cmd_play)

    p = sub.add_parser("preview", help="play a single sound")
    preview_sub = p.add_subparsers(dest="preview_kind", required=True)

    pp = preview_sub.add_parser(
        "instrument", help="one note of an instrument")
    pp.add_argument("instrument", help="instrument ID or label")
    pp.add_argument("--note", default="C4",
                    help="note such as C4/F#3/Bb2 or MIDI (default C4)")
    pp.add_argument("--velocity", type=int, default=2,
                    help="velocity 1-3 (default 2)")
    pp.add_argument("--duration", type=float, default=1.5,
                    help="duration in seconds (default 1.5)")
    _add_playback_options(pp)
    pp.set_defaults(func=cmd_preview_instrument)

    pp = preview_sub.add_parser("sfx", help="one SFX")
    pp.add_argument("sfx", help="SFX ID from the catalog")
    pp.add_argument("--pitch", type=float, default=0.0,
                    help="semitones -24..+24 (resampling)")
    pp.add_argument("--frequency", type=float,
                    help="frequency in Hz (only SFX with frequency)")
    pp.add_argument("--duration", type=float,
                    help="duration in seconds (only SFX with duration)")
    pp.add_argument("--root", type=int,
                    help="root note as MIDI (fanfare only)")
    _add_playback_options(pp)
    pp.set_defaults(func=cmd_preview_sfx)

    pp = preview_sub.add_parser("drum", help="one drum")
    pp.add_argument("drum", help="drum ID from the catalog")
    pp.add_argument("--style", default="rock",
                    help="pop/rock/jazz/bossanova/techno/ek001")
    pp.add_argument("--velocity", type=float, default=1.0,
                    help="velocity >0 to 1.5 (default 1.0)")
    _add_playback_options(pp)
    pp.set_defaults(func=cmd_preview_drum)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except song_module.SongValidationError as exc:
        for error in exc.errors:
            print(f"Error: {error}", file=sys.stderr)
        return 2
    except playback.PlaybackError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        for attempt in exc.attempts:
            print(f"  tried: {attempt}", file=sys.stderr)
        if exc.hint:
            print(exc.hint, file=sys.stderr)
        if exc.wav_path:
            print(f"Rendered WAV is kept: {exc.wav_path}",
                  file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
