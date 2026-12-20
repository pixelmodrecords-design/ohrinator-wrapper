#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Render every song in inbox/ - no command line needed.

How to use:
1. Put your song YAML files into the ``inbox`` folder next to
   this script.
2. Run this script: in Pydroid via the Run button, on a PC by
   double-clicking it or starting it in a terminal. No arguments.
3. Each song is validated and rendered. The WAV file and its
   report land in the ``rendered`` folder with the same name.

Songs that have not changed since the last run are skipped.
A broken YAML file does not stop the others; the summary at the
end lists what worked, what was skipped and what failed (with
the exact error message).
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

# Set to True if the newest song should play right after
# rendering. Off by default so nothing starts playing
# unexpectedly. On the phone this needs the Pydroid Run button
# (pygame.mixer); if playback is not possible, the rendered
# WAV files are still there and only a note is printed.
PLAY_AFTER_RENDER = False

try:
    import pygame  # noqa: F401  (Pydroid detects SDL mode from this)
except ImportError:  # pygame is optional; rendering works without it
    pygame = None

try:
    SCRIPT_DIR = Path(__file__).resolve().parent
except NameError:  # e.g. exec context in Pydroid
    SCRIPT_DIR = Path.cwd()

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from ohrinator_wrapper import render as render_module  # noqa: E402
from ohrinator_wrapper import song as song_module  # noqa: E402

INBOX_DIRNAME = "inbox"
RENDERED_DIRNAME = "rendered"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _already_rendered(yaml_path: Path, wav_path: Path,
                      report_path: Path) -> bool:
    """True if WAV + report exist and match the current YAML."""
    if not wav_path.is_file() or not report_path.is_file():
        return False
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return report.get("source_sha256") == _sha256(yaml_path)


def render_inbox(base_dir=None) -> dict:
    """Validate + render all YAML files in <base_dir>/inbox.

    Returns a summary dict with ``rendered``, ``skipped`` and
    ``failed`` lists. Never raises for a single broken song.
    """
    base = Path(base_dir) if base_dir is not None else SCRIPT_DIR
    inbox = base / INBOX_DIRNAME
    rendered_dir = base / RENDERED_DIRNAME
    inbox.mkdir(parents=True, exist_ok=True)
    rendered_dir.mkdir(parents=True, exist_ok=True)

    summary = {"rendered": [], "skipped": [], "failed": []}
    yaml_files = sorted(
        p for p in inbox.iterdir()
        if p.is_file() and p.suffix.lower() in (".yaml", ".yml"))

    if not yaml_files:
        print(f"No songs found in {inbox}")
        print("Put your song YAML files into that folder and "
              "run this script again.")
        return summary

    print(f"Found {len(yaml_files)} song file(s) in {inbox}")
    for yaml_path in yaml_files:
        wav_path = rendered_dir / (yaml_path.stem + ".wav")
        report_path = rendered_dir / (yaml_path.stem + ".report.json")
        if _already_rendered(yaml_path, wav_path, report_path):
            print(f"  skipped (unchanged): {yaml_path.name}")
            summary["skipped"].append(
                {"name": yaml_path.name, "wav": str(wav_path),
                 "report": str(report_path)})
            continue
        try:
            canonical, warnings = song_module.validate_song(
                song_module.load_song(yaml_path))
            mix, report = render_module.render_song(canonical, warnings)
            render_module.write_wav(mix, wav_path)
            report["source_file"] = yaml_path.name
            report["source_sha256"] = _sha256(yaml_path)
            report_path.write_text(
                json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8")
        except Exception as exc:  # one broken song must not stop the rest
            print(f"  FAILED: {yaml_path.name}: {exc}")
            summary["failed"].append(
                {"name": yaml_path.name, "error": str(exc)})
            continue
        print(f"  rendered: {yaml_path.name} -> {wav_path} "
              f"({report['duration_seconds']} s)")
        for warning in report["warnings"]:
            print(f"    warning: {warning}")
        summary["rendered"].append(
            {"name": yaml_path.name, "wav": str(wav_path),
             "report": str(report_path)})

    print()
    print("Summary:")
    print(f"  rendered: {len(summary['rendered'])}")
    for item in summary["rendered"]:
        print(f"    {item['wav']}")
    print(f"  skipped (unchanged): {len(summary['skipped'])}")
    for item in summary["skipped"]:
        print(f"    {item['wav']}")
    print(f"  failed: {len(summary['failed'])}")
    for item in summary["failed"]:
        print(f"    {item['name']}: {item['error']}")
    return summary


def _play_newest(summary: dict, base_dir=None) -> None:
    """Play the newest available song; never raise."""
    base = Path(base_dir) if base_dir is not None else SCRIPT_DIR
    candidates = summary["rendered"] + summary["skipped"]
    if not candidates:
        print("Nothing to play: no song was rendered.")
        return

    def yaml_mtime(item):
        yaml_path = base / INBOX_DIRNAME / item["name"]
        return yaml_path.stat().st_mtime if yaml_path.exists() else 0

    newest = max(candidates, key=yaml_mtime)
    print(f"Playing newest song: {newest['wav']}")
    try:
        from ohrinator_wrapper import playback
        handle = playback.play_wav(newest["wav"], wait=True)
        print(f"Played via {handle.backend_name}.")
    except Exception as exc:
        print(f"Playback not possible here ({exc}). "
              f"The WAV file is ready: {newest['wav']}")


def main(base_dir=None) -> int:
    summary = render_inbox(base_dir)
    if PLAY_AFTER_RENDER:
        _play_newest(summary, base_dir)
    return 1 if summary["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
