"""CLI: catalog / validate / render / schema / play / preview.

Exit-Codes: 0 = ok, 2 = Validierungsfehler, 1 = Datei-/IO-/
Playback-Fehler.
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
        print(f"geschrieben: {path}")
    else:
        print(text)


def _load_and_validate(path):
    """(kanonischer Song, Warnungen) oder wirft SongValidationError/OSError."""
    return song_module.validate_song(song_module.load_song(path))


def cmd_catalog(args) -> int:
    data = catalog.build_catalog()
    if args.json or args.out:
        _dump(data, args.out)
    else:
        print(f"Katalog (Proof-Slice), Sample-Rate {data['sample_rate']} Hz")
        print(f"\nInstrumente ({len(data['instruments'])}):")
        for inst in data["instruments"]:
            print(f"  {inst['id']:<22} {inst['label']:<22} {inst['category']}")
        print(f"\nDrums ({len(data['drums'])}): "
              + ", ".join(d["id"] for d in data["drums"]))
        print("Styles: " + ", ".join(data["drum_styles"]))
        print(f"\nSFX ({len(data['sfx'])}):")
        for sfx in data["sfx"]:
            params = ", ".join(
                name + ("*" if spec["required"] else "")
                for name, spec in sfx["params"].items())
            legacy = " [Legacy]" if sfx["legacy"] else ""
            print(f"  {sfx['id']:<18} ({params}){legacy}  "
                  f"{sfx['description']}")
        print("\nInstrument-Velocity: 1-3, Drum-Velocity: >0 bis 1.5")
        print("SFX-pitch: Halbtoene -24..+24 relativ zum "
              "In-Game-Klang (pitch 0 = Oktave unter der rohen "
              "Sequenz, pitch +12 = rohe Sequenz; Resampling)")
    return 0


def cmd_schema(args) -> int:
    _dump(song_module.song_schema(), args.out)
    return 0


def cmd_validate(args) -> int:
    canonical, warnings = _load_and_validate(args.song)
    for warning in warnings:
        print(f"Warnung: {warning}", file=sys.stderr)
    events = sum(len(t["events"]) for t in canonical["tracks"])
    print(f"OK: '{canonical['title']}' – {len(canonical['tracks'])} Tracks, "
          f"{events} Events, {canonical['bpm']:g} BPM, "
          f"Seed {canonical['seed']}")
    if args.canonical:
        _dump(canonical, args.canonical)
    return 0


def cmd_render(args) -> int:
    canonical, warnings = _load_and_validate(args.song)
    mix, report = render.render_song(canonical, warnings)
    render.write_wav(mix, args.output)
    print(f"gerendert: {args.output} "
          f"({report['duration_seconds']} s, Peak {report['peak']}, "
          f"RMS {report['rms']}, Normalisierung x"
          f"{report['normalization_gain']})")
    for warning in report["warnings"]:
        print(f"Warnung: {warning}", file=sys.stderr)
    if args.report:
        _dump(report, args.report)
    if args.canonical:
        _dump(canonical, args.canonical)
    return 0


def _played(handle, what, wait) -> int:
    for warning in handle.warnings:
        print(f"Warnung: {warning}", file=sys.stderr)
    if wait:
        print(f"abgespielt: {what} ({handle.duration:.1f} s, "
              f"Backend: {handle.backend_name})")
    else:
        print(f"Wiedergabe gestartet: {what} ({handle.duration:.1f} s, "
              f"Backend: {handle.backend_name})")
        print("Hinweis: --no-wait kehrt sofort zurueck; ob die "
              "Wiedergabe nach Programmende weiterlaeuft, haengt von "
              "der Umgebung ab (Desktop-Player/Intent: ja, "
              "Pydroid-MediaPlayer: ggf. nicht).")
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
        help="nicht bis zum Ende warten (siehe Hinweis in der Ausgabe)")
    parser.add_argument(
        "--keep-wav", metavar="PFAD",
        help="gerenderte WAV an diesem Pfad ablegen statt in generated/")
    parser.add_argument(
        "--generated-dir", metavar="ORDNER",
        help="Ordner fuer gerenderte WAVs (Default: generated/ im "
             "Projektordner, oder Umgebungsvariable "
             "OHRINATOR_GENERATED_DIR)")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="ohrinator_wrapper",
        description="OHRINATOR Wrapper-API (Proof-Slice): "
                    "YAML-Song -> Katalog/Validierung/Render.")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("catalog", help="Instrumente/Drums/Styles zeigen")
    p.add_argument("--json", action="store_true", help="als JSON ausgeben")
    p.add_argument("--out", help="JSON in Datei schreiben")
    p.set_defaults(func=cmd_catalog)

    p = sub.add_parser("schema", help="JSON-Schema des Songformats ausgeben")
    p.add_argument("--out", help="in Datei schreiben statt stdout")
    p.set_defaults(func=cmd_schema)

    p = sub.add_parser("validate", help="Song pruefen (ohne Rendern)")
    p.add_argument("song", help="Pfad zur YAML-Datei")
    p.add_argument("--canonical", help="kanonische JSON-Form schreiben")
    p.set_defaults(func=cmd_validate)

    p = sub.add_parser("render", help="Song als Stereo-WAV rendern")
    p.add_argument("song", help="Pfad zur YAML-Datei")
    p.add_argument("-o", "--output", required=True, help="Ziel-WAV")
    p.add_argument("--report", help="Render-Report als JSON schreiben")
    p.add_argument("--canonical", help="kanonische Song-JSON schreiben")
    p.set_defaults(func=cmd_render)

    p = sub.add_parser(
        "play", help="Song rendern und abspielen (Pydroid/Desktop)")
    p.add_argument("song", help="Pfad zur YAML-Datei")
    _add_playback_options(p)
    p.set_defaults(func=cmd_play)

    p = sub.add_parser("preview", help="Einzelklang abspielen")
    preview_sub = p.add_subparsers(dest="preview_kind", required=True)

    pp = preview_sub.add_parser(
        "instrument", help="eine Note eines Instruments")
    pp.add_argument("instrument", help="Instrumenten-ID oder Label")
    pp.add_argument("--note", default="C4",
                    help="Note wie C4/F#3/Bb2 oder MIDI (Default C4)")
    pp.add_argument("--velocity", type=int, default=2,
                    help="Velocity 1-3 (Default 2)")
    pp.add_argument("--duration", type=float, default=1.5,
                    help="Dauer in Sekunden (Default 1.5)")
    _add_playback_options(pp)
    pp.set_defaults(func=cmd_preview_instrument)

    pp = preview_sub.add_parser("sfx", help="ein SFX")
    pp.add_argument("sfx", help="SFX-ID aus dem Katalog")
    pp.add_argument("--pitch", type=float, default=0.0,
                    help="Halbtoene -24..+24 (Resampling)")
    pp.add_argument("--frequency", type=float,
                    help="Frequenz in Hz (nur SFX mit frequency)")
    pp.add_argument("--duration", type=float,
                    help="Dauer in Sekunden (nur SFX mit duration)")
    pp.add_argument("--root", type=int,
                    help="Grundton als MIDI (nur fanfare)")
    _add_playback_options(pp)
    pp.set_defaults(func=cmd_preview_sfx)

    pp = preview_sub.add_parser("drum", help="eine Drum")
    pp.add_argument("drum", help="Drum-ID aus dem Katalog")
    pp.add_argument("--style", default="rock",
                    help="pop/rock/jazz/bossanova/techno/ek001")
    pp.add_argument("--velocity", type=float, default=1.0,
                    help="Velocity >0 bis 1.5 (Default 1.0)")
    _add_playback_options(pp)
    pp.set_defaults(func=cmd_preview_drum)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except song_module.SongValidationError as exc:
        for error in exc.errors:
            print(f"Fehler: {error}", file=sys.stderr)
        return 2
    except playback.PlaybackError as exc:
        print(f"Fehler: {exc}", file=sys.stderr)
        for attempt in exc.attempts:
            print(f"  versucht: {attempt}", file=sys.stderr)
        if exc.hint:
            print(exc.hint, file=sys.stderr)
        if exc.wav_path:
            print(f"Gerenderte WAV bleibt erhalten: {exc.wav_path}",
                  file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        print(f"Fehler: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
