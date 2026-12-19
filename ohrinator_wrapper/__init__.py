"""OHRINATOR Wrapper API – proof slice.

YAML is the song authoring format; JSON provides the catalog, schema,
canonical form, and render report. See README.md.
"""
from .catalog import build_catalog
from .playback import (
    PlaybackError, play_samples, play_song, play_wav,
    preview_drum, preview_instrument, preview_sfx)
from .render import render_song, write_wav
from .song import SongValidationError, load_song, song_schema, validate_song

__version__ = "0.1.0-proof"
__all__ = [
    "build_catalog", "render_song", "write_wav",
    "SongValidationError", "load_song", "song_schema", "validate_song",
    "PlaybackError", "play_samples", "play_song", "play_wav",
    "preview_drum", "preview_instrument", "preview_sfx",
]
