"""Playback backend: render-then-play, core stays backend-free.

Backend order:
1. Android MediaPlayer via jnius (template: _android_play in
   engines/instrument_engine.py). In kptnnss's Pydroid environment,
   neither the terminal nor the Run-Button provides a JNIEnv
   ("No JNIEnv available in Terminal", device test 2026-12-19);
   this path stays in for environments with a Java connection.
2. androidhelper (SL4A)
3. pygame.mixer (optional): the recommended path on the phone;
   Pydroid 3 supports pygame 2. Only playback uses pygame, the
   synthesis stays pygame-free.
4. Android intent via `am start` (opens a player app)
5. Desktop players, if present: ffplay, mpv, aplay, paplay,
   afplay, termux-media-player

No real-time synthesis: a stereo WAV is always rendered first and
that file is played. Rendered files end up by default in the
generated/ directory next to the package (project directory), so
they can be found and read by other apps; they are kept.
No new required dependencies: pygame is optional; without pygame
the package still imports and renders, only playback falls back to
the next backends. On a PC, the same code runs via the desktop
players without the core needing to be touched.
"""
from __future__ import annotations

import datetime
import importlib
import os
import re
import shutil
import subprocess
import tempfile
import time
import wave
from pathlib import Path

import numpy as np

from . import catalog, render, song as song_module
from .engines import audio_engine, marbletone_extras

SAMPLE_RATE = catalog.SAMPLE_RATE
DESKTOP_PLAYERS = ("ffplay", "mpv", "aplay", "paplay", "afplay",
                   "termux-media-player")
PROJECT_ROOT = Path(__file__).resolve().parent.parent
GENERATED_ENV_VAR = "OHRINATOR_GENERATED_DIR"
NO_JNIENV_HINT = (
    "Note: this Pydroid environment has no Java environment "
    "(No JNIEnv, in the terminal as via the Run-Button), so the "
    "MediaPlayer via jnius does not work there. The path on the "
    "phone is pygame.mixer via pydroid_play.py and the Run-Button; "
    "if pygame is missing, install it in Pydroid (pip install "
    "pygame or via the pip menu) and try again.")
SDL_MAIN_HINT = (
    "Note: pygame.mixer cannot be initialized in the Pydroid "
    "terminal (SDL_main error), because no SDL activity runs "
    "there. On the phone, open pydroid_play.py in Pydroid and run "
    "it via the Run-Button; Pydroid recognizes the pygame script "
    "by its import and starts the SDL environment. In the "
    "terminal, the CLI renders to generated/ but does not play "
    "back.")
PYGAME_MISSING_HINT = (
    "Note: pygame is not installed. On the phone, pygame.mixer is "
    "the recommended playback path; install it in Pydroid "
    "(pip install pygame or via the pip menu) and try again. "
    "Without pygame, the package still renders and the WAV is in "
    "generated/.")

# Keeps players alive with wait=False (e.g. interactive Pydroid)
# so they are not cleaned up by garbage collection.
_active_players: list["PlayerHandle"] = []


class PlaybackError(RuntimeError):
    """No backend available or playback failed.

    attempts: list of paths tried, with error messages.
    wav_path: rendered file, if present (it is kept).
    hint: additional note for the user (e.g. No JNIEnv).
    """

    def __init__(self, message, attempts=None, wav_path=None, hint=None):
        super().__init__(message)
        self.attempts = list(attempts or [])
        self.wav_path = wav_path
        self.hint = hint


def _wav_duration(path) -> float:
    try:
        with wave.open(str(path), "rb") as wav:
            return wav.getnframes() / float(wav.getframerate())
    except (OSError, wave.Error, ZeroDivisionError):
        return 0.0


class PlayerHandle:
    """A running playback; stop()/release()/wait() clean up.

    The rendered WAV (self.path, by default in generated/) is kept.
    Only a fallback temp file (generated/ not writable) is deleted
    after wait()/stop()/release(); with wait=False, the caller is
    responsible for finishing it.
    """

    def __init__(self, backend_name, path, raw, cleanup_path=None):
        self.backend_name = backend_name
        self.path = str(path)
        self.duration = _wav_duration(path)
        self.report = None      # for play_song: render report
        self.warnings = []      # validation/fallback warnings
        self._raw = raw
        self._cleanup_path = cleanup_path
        self._released = False
        self._started = time.monotonic()

    def is_playing(self) -> bool:
        if self._released:
            return False
        raw = self._raw
        if hasattr(raw, "isPlaying"):
            try:
                return bool(raw.isPlaying())
            except Exception:
                return False
        if hasattr(raw, "get_busy"):        # pygame channel
            try:
                return bool(raw.get_busy())
            except Exception:
                return False
        if hasattr(raw, "poll"):            # desktop process
            return raw.poll() is None
        # androidhelper: no status to query, estimate from duration.
        return time.monotonic() - self._started < self.duration

    def wait(self, timeout=None) -> None:
        """Wait until the end, then release and delete the temp WAV."""
        if self._released:
            return
        if timeout is None:
            timeout = self.duration + 5.0
        deadline = time.monotonic() + timeout
        raw = self._raw
        try:
            if hasattr(raw, "wait") and hasattr(raw, "poll"):
                raw.wait(timeout=max(0.0, deadline - time.monotonic()))
            else:
                while self.is_playing():
                    if time.monotonic() > deadline:
                        raise PlaybackError(
                            f"playback runs longer than "
                            f"{timeout:.1f} s, aborting",
                            wav_path=self.path)
                    time.sleep(0.05)
        except subprocess.TimeoutExpired:
            self.stop()
            raise PlaybackError(
                f"playback runs longer than {timeout:.1f} s, "
                f"aborting", wav_path=self.path)
        finally:
            self.release()

    def stop(self) -> None:
        if self._released:
            return
        raw = self._raw
        try:
            if hasattr(raw, "poll"):        # desktop process
                if raw.poll() is None:
                    raw.terminate()
                    try:
                        raw.wait(timeout=2.0)
                    except subprocess.TimeoutExpired:
                        raw.kill()
            elif hasattr(raw, "isPlaying"):
                if raw.isPlaying():
                    raw.stop()
            elif hasattr(raw, "get_busy"):  # pygame channel
                if raw.get_busy():
                    raw.stop()
            elif hasattr(raw, "mediaPlayClose"):
                raw.mediaPlayClose()
        except Exception:
            pass
        self.release()

    def release(self) -> None:
        if self._released:
            return
        self._released = True
        raw = self._raw
        # Like release_preview_player in the instrument engine.
        for method in ("reset", "release", "mediaPlayClose"):
            try:
                if hasattr(raw, method):
                    getattr(raw, method)()
                    if method == "release":
                        break
            except Exception:
                pass
        if self in _active_players:
            _active_players.remove(self)
        if self._cleanup_path:
            try:
                Path(self._cleanup_path).unlink()
            except OSError:
                pass
            self._cleanup_path = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.stop()
        return False


class _MediaPlayerBackend:
    name = "android-mediaplayer (jnius)"

    def __init__(self, media_player_class):
        self._class = media_player_class

    def start(self, path):
        player = self._class()
        player.setDataSource(str(Path(path).resolve()))
        player.prepare()
        player.start()
        return player


class _AndroidHelperBackend:
    name = "androidhelper (SL4A)"

    def __init__(self, android_class):
        self._class = android_class

    def start(self, path):
        droid = self._class()
        droid.mediaPlay(str(Path(path).resolve()))
        return droid


class _PygamePlayer:
    """Handle for pygame.mixer: keeps sound + channel alive.

    isPlaying()/get_busy() query the channel, stop() stops it.
    The mixer is not shut down (release is only a stop), so further
    playbacks and a surrounding app remain untouched.
    """

    def __init__(self, sound, channel):
        self._sound = sound
        self._channel = channel
        self._stopped = False

    def get_busy(self):
        return not self._stopped and bool(self._channel.get_busy())

    def isPlaying(self):
        return self.get_busy()

    def stop(self):
        if not self._stopped:
            self._stopped = True
            self._channel.stop()

    def release(self):
        self.stop()


class _PygameBackend:
    """pygame.mixer: recommended playback path on the phone.

    Pydroid 3 supports pygame 2; jnius provided no JNIEnv there,
    neither in the terminal nor via the Run-Button, and `am start`
    failed at the activity service (device test 2026-12-19). pygame
    is optional: if it is missing, selection falls back to the next
    backends. Only playback uses pygame; synthesis stays free of it.
    """

    name = "pygame.mixer"

    def __init__(self, pygame_module):
        self._pygame = pygame_module

    def start(self, path):
        mixer = self._pygame.mixer
        if not mixer.get_init():
            mixer.init(frequency=SAMPLE_RATE, size=-16, channels=2,
                       buffer=1024)
        sound = mixer.Sound(str(Path(path).resolve()))
        channel = sound.play()
        if channel is None:
            raise RuntimeError(
                "pygame.mixer: no free channel available")
        return _PygamePlayer(sound, channel)


class _IntentPlayer:
    """Handle for the intent backend: player app runs externally.

    No real stop is possible (the app is not ours); isPlaying
    estimates from the file duration, stop() is a no-op.
    """

    def __init__(self, duration):
        self._duration = duration
        self._started = time.monotonic()
        self._stopped = False

    def isPlaying(self):
        return (not self._stopped
                and time.monotonic() - self._started < self._duration)

    def stop(self):
        self._stopped = True


class _IntentBackend:
    """Android intent: opens the WAV in a player app.

    Fallback when pygame is missing; on kptnnss's device,
    `am start` failed at the activity service (failed transaction).
    The file must be readable by other apps - generated/ under
    /storage/emulated/0 is the right place for that.
    """

    name = "android-intent (am)"

    def __init__(self, executable):
        self._executable = executable

    def start(self, path):
        absolute = str(Path(path).resolve())
        cmd = [self._executable, "start",
               "-a", "android.intent.action.VIEW",
               "-d", f"file://{absolute}",
               "-t", "audio/x-wav"]
        result = subprocess.run(cmd, capture_output=True, text=True,
                                timeout=15)
        output = (result.stdout or "") + (result.stderr or "")
        markers = ("error", "exception", "permission denial")
        if result.returncode != 0 or any(
                marker in output.lower() for marker in markers):
            snippet = " ".join(output.split())[:300]
            raise RuntimeError(
                f"am start failed (exit {result.returncode}): "
                f"{snippet or 'no output'}")
        return _IntentPlayer(_wav_duration(path))


def _find_am():
    executable = shutil.which("am")
    if executable:
        return executable
    system_am = Path("/system/bin/am")
    if system_am.is_file() and os.access(system_am, os.X_OK):
        return str(system_am)
    return None


class _DesktopBackend:
    def __init__(self, program, executable):
        self.name = f"desktop ({program})"
        self._program = program
        self._executable = executable

    def start(self, path):
        if self._program == "ffplay":
            cmd = [self._executable, "-nodisp", "-autoexit",
                   "-loglevel", "error", str(path)]
        elif self._program == "mpv":
            cmd = [self._executable, "--no-video", "--really-quiet",
                   str(path)]
        elif self._program == "aplay":
            cmd = [self._executable, "-q", str(path)]
        elif self._program == "termux-media-player":
            cmd = [self._executable, "play", str(path)]
        else:                               # paplay, afplay
            cmd = [self._executable, str(path)]
        return subprocess.Popen(
            cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _candidate_backends():
    """(backends in order, error messages for the unavailable ones)."""
    backends = []
    attempts = []
    try:
        jnius = importlib.import_module("jnius")
        media_player = jnius.autoclass("android.media.MediaPlayer")
        backends.append(_MediaPlayerBackend(media_player))
    except Exception as exc:
        attempts.append(f"jnius/MediaPlayer: {exc!r}")
    try:
        androidhelper = importlib.import_module("androidhelper")
        backends.append(_AndroidHelperBackend(androidhelper.Android))
    except Exception as exc:
        attempts.append(f"androidhelper: {exc!r}")
    try:
        pygame = importlib.import_module("pygame")
        if not hasattr(pygame, "mixer"):
            raise ImportError("pygame without mixer module")
        backends.append(_PygameBackend(pygame))
    except Exception as exc:
        attempts.append(f"pygame.mixer: {exc!r}")
    am = _find_am()
    if am:
        backends.append(_IntentBackend(am))
    else:
        attempts.append("android-intent (am): am not found")
    for program in DESKTOP_PLAYERS:
        executable = shutil.which(program)
        if executable:
            backends.append(_DesktopBackend(program, executable))
        else:
            attempts.append(f"{program}: not in PATH")
    return backends, attempts


def _hint_for_attempts(attempts):
    hints = []
    if any("No JNIEnv" in attempt for attempt in attempts):
        hints.append(NO_JNIENV_HINT)
    if any("SDL_main" in attempt
           or "didn't initialize properly" in attempt
           for attempt in attempts):
        hints.append(SDL_MAIN_HINT)
    if any(attempt.startswith("pygame.mixer:")
           and ("ModuleNotFoundError" in attempt
                or "ImportError" in attempt)
           for attempt in attempts):
        # The No-JNIEnv note already mentions the installation.
        if NO_JNIENV_HINT not in hints:
            hints.append(PYGAME_MISSING_HINT)
    return "\n".join(hints) or None


def detect_backend():
    """First available backend, or PlaybackError with all paths tried."""
    backends, attempts = _candidate_backends()
    if not backends:
        raise PlaybackError(
            "No playback backend available", attempts=attempts,
            hint=_hint_for_attempts(attempts))
    return backends[0]


def play_wav(path, wait=True, backend=None, cleanup_path=None):
    """Play a WAV file. Returns: PlayerHandle.

    Without an explicit backend, all candidates are tried in order;
    if one fails to start, the next one is tried.
    cleanup_path: file deleted after wait()/stop()/release()
    (temp WAV). On an error, it is kept.
    """
    path = Path(path)
    if not path.is_file():
        raise PlaybackError(f"WAV file not found: {path}",
                            wav_path=str(path))
    if backend is not None:
        candidates, attempts = [backend], []
    else:
        candidates, attempts = _candidate_backends()
    for candidate in candidates:
        try:
            raw = candidate.start(path)
        except Exception as exc:
            attempts.append(f"{candidate.name}: {exc!r}")
            continue
        handle = PlayerHandle(candidate.name, path, raw,
                              cleanup_path=cleanup_path)
        _active_players.append(handle)
        if wait:
            handle.wait()
        return handle
    raise PlaybackError(
        "No playback backend available; the rendered WAV "
        f"is kept: {path}",
        attempts=attempts, wav_path=str(path),
        hint=_hint_for_attempts(attempts))


def _write_wav(stereo, path, sample_rate) -> str:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = np.clip(stereo, -1.0, 1.0)
    pcm = (pcm * 32767).astype("<i2")
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(int(sample_rate))
        wav.writeframes(pcm.tobytes())
    return str(path)


def _temp_wav_path() -> Path:
    """Temporary WAV in a writable directory."""
    for directory in (None, Path.cwd()):
        try:
            handle = tempfile.NamedTemporaryFile(
                prefix="ohrinator_", suffix=".wav", delete=False,
                dir=str(directory) if directory else None)
            handle.close()
            return Path(handle.name)
        except OSError:
            continue
    raise PlaybackError("No writable temp directory found")


def default_generated_dir() -> Path:
    """generated/ in the project directory (next to the package),
    overridable via the OHRINATOR_GENERATED_DIR environment variable."""
    override = os.environ.get(GENERATED_ENV_VAR)
    if override:
        return Path(override)
    return PROJECT_ROOT / "generated"


def _sanitize_stem(stem) -> str:
    stem = str(stem).replace("#", "sharp")
    stem = re.sub(r"[^A-Za-z0-9_.-]+", "_", stem).strip("._-")
    return stem or "render"


def _generated_path(stem, generated_dir=None) -> Path:
    """Descriptive, collision-free path in generated/."""
    directory = (Path(generated_dir) if generated_dir
                 else default_generated_dir())
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    base = f"{_sanitize_stem(stem)}_{stamp}"
    candidate = directory / f"{base}.wav"
    counter = 2
    while candidate.exists():
        candidate = directory / f"{base}_{counter}.wav"
        counter += 1
    return candidate


def _write_render_wav(stereo, sample_rate, keep_wav=None,
                      stem="render", generated_dir=None):
    """Write a WAV; returns (path, cleanup path or None, note).

    The default target is generated/ in the project directory, and
    the file is kept. Only if generated/ is not writable does it go
    to the temp directory (deleted after playback), and the note
    says so.
    """
    if keep_wav:
        path = Path(keep_wav)
        _write_wav(stereo, path, sample_rate)
        return path, None, None
    try:
        path = _generated_path(stem, generated_dir)
        _write_wav(stereo, path, sample_rate)
        return path, None, None
    except OSError as exc:
        path = _temp_wav_path()
        _write_wav(stereo, path, sample_rate)
        note = (f"generated/ not writable ({exc}); WAV is in the "
                f"temp directory and will be deleted after "
                f"playback: {path}")
        return path, str(path), note


def _to_stereo(samples) -> np.ndarray:
    signal = np.asarray(samples, dtype=np.float64)
    if signal.ndim == 1:
        signal = np.column_stack([signal, signal])
    elif signal.ndim != 2 or signal.shape[1] != 2:
        raise ValueError(
            f"samples must be mono or stereo, shape {signal.shape}")
    peak = float(np.max(np.abs(signal))) if len(signal) else 0.0
    if peak > render.PEAK_LIMIT:
        signal = signal * (render.PEAK_LIMIT / peak)
    # Short silence at the end so players do not cut off the ring-out.
    pad = np.zeros((int(0.1 * SAMPLE_RATE), 2), dtype=np.float64)
    return np.vstack([signal, pad])


def play_samples(samples, sample_rate=SAMPLE_RATE, wait=True,
                 keep_wav=None, backend=None, stem="render",
                 generated_dir=None):
    """Write samples (mono or stereo) as a WAV and play them.

    The WAV ends up by default in generated/ in the project
    directory (file name from stem + timestamp) and is kept;
    keep_wav overrides the target, generated_dir the directory.
    Only if generated/ is not writable is there a temp file (note
    in handle.warnings or PlaybackError.hint). On a backend error,
    the file is kept and is in PlaybackError.wav_path.
    """
    stereo = _to_stereo(samples)
    path, cleanup, note = _write_render_wav(
        stereo, sample_rate, keep_wav=keep_wav, stem=stem,
        generated_dir=generated_dir)
    try:
        handle = play_wav(path, wait=wait, backend=backend,
                          cleanup_path=cleanup)
    except PlaybackError as exc:
        if note:
            exc.hint = f"{note}\n{exc.hint}" if exc.hint else note
        raise
    if note:
        handle.warnings = [note, *handle.warnings]
    return handle


def play_song(song_path, wait=True, keep_wav=None, backend=None,
              generated_dir=None):
    """Validate, render, and play a YAML song.

    Returns: PlayerHandle with .report and .warnings.
    Validation errors come through as SongValidationError.
    """
    canonical, warnings = song_module.validate_song(
        song_module.load_song(song_path))
    mix, report = render.render_song(canonical, warnings)
    handle = play_samples(mix, wait=wait, keep_wav=keep_wav,
                          backend=backend,
                          stem=Path(song_path).stem,
                          generated_dir=generated_dir)
    handle.report = report
    handle.warnings = [*handle.warnings, *report["warnings"]]
    return handle


def _check_number(value, name, lo, hi) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not lo <= value <= hi:
        raise ValueError(f"{name} must be a number {lo:g}..{hi:g}, "
                         f"got {value!r}")
    return float(value)


def preview_instrument(instrument, note="C4", velocity=2, duration=1.5,
                       wait=True, keep_wav=None, backend=None,
                       generated_dir=None):
    """Play a single note of an instrument (ID or label)."""
    instrument_id = catalog.resolve_instrument(instrument)
    if instrument_id is None:
        raise ValueError(
            f"unknown instrument {instrument!r} "
            f"(see catalog for IDs/labels)")
    if isinstance(note, str) and note.strip().lstrip("-").isdigit():
        note = int(note)
    midi = song_module.note_to_midi(note)
    if midi is None:
        raise ValueError(
            f"unknown note {note!r} (name such as C4/F#3/Bb2 "
            f"or MIDI 0-127)")
    if isinstance(velocity, bool) or velocity not in (1, 2, 3):
        raise ValueError(f"velocity must be 1, 2, or 3, "
                         f"got {velocity!r}")
    duration = _check_number(duration, "duration", 0.05, 10.0)
    signal = render._render_note(instrument_id, midi, duration, velocity)
    return play_samples(signal, wait=wait, keep_wav=keep_wav,
                        backend=backend,
                        stem=f"preview_{instrument_id}_{note}",
                        generated_dir=generated_dir)


def preview_sfx(name, pitch=0.0, frequency=None, duration=None,
                root=None, wait=True, keep_wav=None, backend=None,
                generated_dir=None):
    """Play a single SFX; pitch relative to the in-game sound."""
    if name not in catalog.SFX:
        raise ValueError(
            f"unknown SFX {name!r} (allowed: {', '.join(catalog.SFX)})")
    spec = marbletone_extras.SFX[name][1]
    params = {}
    for param, value in (("frequency", frequency),
                         ("duration", duration), ("root", root)):
        if value is None:
            continue
        if param not in spec:
            raise ValueError(
                f"{param} is not allowed for SFX {name!r} "
                f"(allowed: {', '.join(sorted(spec)) or 'no parameters'})")
        params[param] = value
    # render_sfx validates required parameters, ranges, and pitch.
    signal = marbletone_extras.render_sfx(name, pitch=pitch, **params)
    return play_samples(signal, wait=wait, keep_wav=keep_wav,
                        backend=backend, stem=f"preview_sfx_{name}",
                        generated_dir=generated_dir)


def preview_drum(drum, style="rock", velocity=1.0, wait=True,
                 keep_wav=None, backend=None, generated_dir=None):
    """Play a single drum in a style."""
    if drum not in catalog.DRUMS:
        raise ValueError(
            f"unknown drum {drum!r} (allowed: {', '.join(catalog.DRUMS)})")
    if style not in catalog.STYLES:
        raise ValueError(
            f"unknown style {style!r} "
            f"(allowed: {', '.join(catalog.STYLES)})")
    velocity = _check_number(velocity, "velocity", 0.01, 1.5)
    signal = audio_engine.sound(
        drum, style=style, velocity=velocity,
        rng=np.random.default_rng(12345))
    handle = play_samples(signal, wait=wait, keep_wav=keep_wav,
                          backend=backend,
                          stem=f"preview_drum_{drum}_{style}",
                          generated_dir=generated_dir)
    if not np.any(signal):
        handle.warnings = [
            *handle.warnings,
            f"drum '{drum}' is silent in style '{style}' "
            f"(EK-001 has only kick/snare/hat/cowbell)"]
    return handle
