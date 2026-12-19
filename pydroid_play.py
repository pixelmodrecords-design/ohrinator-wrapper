#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Startscript fuer Pydroid (Run-Button).

Geraetetest 2026-12-19: jnius liefert in kptnnsss Pydroid-Umgebung
weder im Terminal noch per Run-Button ein JNIEnv, und `am start`
scheiterte am Activity-Service. Der Wiedergabe-Weg auf dem Handy
ist deshalb pygame.mixer (Pydroid 3 unterstuetzt pygame 2; falls
pygame fehlt: pip install pygame). Wichtig: pygame.mixer laesst
sich im Pydroid-Terminal nicht initialisieren ("Application
didn't initialize properly, did you include SDL_main.h ..."),
weil dort keine SDL-Activity laeuft. Pydroid erkennt pygame-
Scripts am Import und startet sie per Run-Button in der SDL-
Umgebung - deshalb steht der pygame-Import hier oben im Script
und die Wiedergabe auf dem Handy laeuft ueber den Run-Button.
Im Terminal rendert die CLI weiterhin nach generated/, spielt
aber nicht ab.

Nutzung:
- In Pydroid oeffnen und per Run-Button ausfuehren: spielt
  examples/proof_song.yaml.
- Mit Argumenten wie die CLI, z. B.:
      python pydroid_play.py preview instrument meow_additive --note E5
      python pydroid_play.py play examples/meow_and_sfx_pitch.yaml
  Ein einzelner Pfad zu einer YAML-Datei geht auch:
      python pydroid_play.py examples/proof_song.yaml

Gerenderte WAVs landen in generated/ neben diesem Script.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pygame  # noqa: F401  (Pydroid erkennt daran den SDL-Modus)

try:
    SCRIPT_DIR = Path(__file__).resolve().parent
except NameError:                       # z. B. exec-Kontext in Pydroid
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
        print(f"Kein Argument: spiele {song}")
        args = ["play", str(song)]
    elif args[0] not in COMMANDS and args[0].endswith((".yaml", ".yml")):
        args = ["play", *args]
    return cli.main(args)


if __name__ == "__main__":
    raise SystemExit(main())
