#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Launcher script for Pydroid (Run-Button).

Device test 2026-12-19: jnius provides no JNIEnv in kptnnss's Pydroid
environment, neither in the terminal nor via the Run-Button, and
`am start` failed at the activity service. The playback path on the
phone is therefore pygame.mixer (Pydroid 3 supports pygame 2; if
pygame is missing: pip install pygame). Important: pygame.mixer
cannot be initialized in the Pydroid terminal ("Application
didn't initialize properly, did you include SDL_main.h ..."),
because no SDL activity runs there. Pydroid recognizes pygame
scripts by their import and starts them via the Run-Button in the
SDL environment - that is why the pygame import is at the top of
this script and playback on the phone runs via the Run-Button.
In the terminal, the CLI still renders to generated/ but does not
play back.

Usage:
- Open in Pydroid and run via the Run-Button: plays
  examples/proof_song.yaml.
- With arguments like the CLI, e.g.:
      python pydroid_play.py preview instrument meow_additive --note E5
      python pydroid_play.py play examples/meow_and_sfx_pitch.yaml
  A single path to a YAML file also works:
      python pydroid_play.py examples/proof_song.yaml

Rendered WAVs end up in generated/ next to this script.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pygame  # noqa: F401  (Pydroid detects SDL mode from this)

try:
    SCRIPT_DIR = Path(__file__).resolve().parent
except NameError:                       # e.g. exec context in Pydroid
    SCRIPT_DIR = Path.cwd()

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from ohrinator_wrapper import cli  # noqa: E402

COMMANDS = ("catalog", "schema", "validate", "render", "play",
            "preview")


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        song = SCRIPT_DIR / "examples" / "proof_song.yaml"
        print(f"No argument: playing {song}")
        args = ["play", str(song)]
    elif args[0] not in COMMANDS and args[0].endswith((".yaml", ".yml")):
        args = ["play", *args]
    return cli.main(args)


if __name__ == "__main__":
    raise SystemExit(main())
