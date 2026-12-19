"""Playback-Backend: Render-dann-Abspielen, Kern bleibt backend-frei.

Reihenfolge der Backends:
1. Android MediaPlayer via jnius (Vorlage: _android_play in
   engines/instrument_engine.py). In kptnnsss Pydroid-Umgebung
   liefert weder das Terminal noch der Run-Button ein JNIEnv
   ("No JNIEnv available in Terminal", Geraetetest 2026-12-19),
   der Weg bleibt fuer Umgebungen mit Java-Anbindung drin.
2. androidhelper (SL4A)
3. pygame.mixer (optional): der empfohlene Weg auf dem Handy,
   Pydroid 3 unterstuetzt pygame 2. Nur die Wiedergabe nutzt
   pygame, die Synthese bleibt pygame-frei.
4. Android-Intent via `am start` (oeffnet eine Player-App)
5. Desktop-Player, falls vorhanden: ffplay, mpv, aplay, paplay,
   afplay, termux-media-player

Keine Echtzeit-Synthese: Es wird immer erst eine Stereo-WAV gerendert
und diese Datei abgespielt. Gerenderte Dateien landen standardmaessig
im Ordner generated/ neben dem Paket (Projektordner), damit sie
auffindbar und fuer andere Apps lesbar sind; sie bleiben erhalten.
Keine neuen Pflicht-Abhaengigkeiten: pygame ist optional, ohne
pygame importiert und rendert das Paket weiter, nur die Wiedergabe
faellt auf die naechsten Backends zurueck. Auf dem PC laeuft
derselbe Code ueber die Desktop-Player, ohne dass der Kern angefasst
werden muss.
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
    "Hinweis: Diese Pydroid-Umgebung hat keine Java-Umgebung "
    "(No JNIEnv, im Terminal wie per Run-Button), der MediaPlayer "
    "via jnius geht dort nicht. Weg auf dem Handy ist "
    "pygame.mixer ueber pydroid_play.py per Run-Button; falls "
    "pygame fehlt, in Pydroid installieren (pip install pygame "
    "bzw. ueber das Pip-Menue) und erneut versuchen.")
SDL_MAIN_HINT = (
    "Hinweis: pygame.mixer laesst sich im Pydroid-Terminal nicht "
    "initialisieren (SDL_main-Fehler), weil dort keine SDL-"
    "Activity laeuft. Auf dem Handy pydroid_play.py in Pydroid "
    "oeffnen und per Run-Button ausfuehren; Pydroid erkennt das "
    "pygame-Script am Import und startet die SDL-Umgebung. Im "
    "Terminal rendert die CLI nach generated/, spielt aber nicht "
    "ab.")
PYGAME_MISSING_HINT = (
    "Hinweis: pygame ist nicht installiert. Auf dem Handy ist "
    "pygame.mixer der empfohlene Wiedergabe-Weg; in Pydroid "
    "installieren (pip install pygame bzw. ueber das Pip-Menue) "
    "und erneut versuchen. Ohne pygame rendert das Paket weiter, "
    "die WAV liegt in generated/.")

# Haelt Player bei wait=False am Leben (z. B. interaktives Pydroid),
# damit sie nicht per Garbage Collection abgeraeumt werden.
_active_players: list["PlayerHandle"] = []


class PlaybackError(RuntimeError):
    """Kein Backend verfuegbar oder Wiedergabe fehlgeschlagen.

    attempts: Liste der versuchten Wege mit Fehlermeldungen.
    wav_path: gerenderte Datei, falls vorhanden (bleibt erhalten).
    hint: zusaetzlicher Hinweis fuer den Nutzer (z. B. No-JNIEnv).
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
    """Laeuft eine Wiedergabe; stop()/release()/wait() raeumen auf.

    Die gerenderte WAV (self.path, standardmaessig in generated/)
    bleibt erhalten. Nur eine Fallback-Temp-Datei (generated/ nicht
    beschreibbar) wird nach wait()/stop()/release() geloescht; bei
    wait=False ist der Aufrufer fuer das Abschliessen verantwortlich.
    """

    def __init__(self, backend_name, path, raw, cleanup_path=None):
        self.backend_name = backend_name
        self.path = str(path)
        self.duration = _wav_duration(path)
        self.report = None      # bei play_song: Render-Report
        self.warnings = []      # Validierungs-/Fallback-Warnungen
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
        if hasattr(raw, "get_busy"):        # pygame-Channel
            try:
                return bool(raw.get_busy())
            except Exception:
                return False
        if hasattr(raw, "poll"):            # Desktop-Prozess
            return raw.poll() is None
        # androidhelper: kein Status abfragbar, Dauer schaetzen.
        return time.monotonic() - self._started < self.duration

    def wait(self, timeout=None) -> None:
        """Bis zum Ende warten, dann freigeben und Temp-WAV loeschen."""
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
                            f"Wiedergabe laeuft laenger als "
                            f"{timeout:.1f} s, breche ab",
                            wav_path=self.path)
                    time.sleep(0.05)
        except subprocess.TimeoutExpired:
            self.stop()
            raise PlaybackError(
                f"Wiedergabe laeuft laenger als {timeout:.1f} s, "
                f"breche ab", wav_path=self.path)
        finally:
            self.release()

    def stop(self) -> None:
        if self._released:
            return
        raw = self._raw
        try:
            if hasattr(raw, "poll"):        # Desktop-Prozess
                if raw.poll() is None:
                    raw.terminate()
                    try:
                        raw.wait(timeout=2.0)
                    except subprocess.TimeoutExpired:
                        raw.kill()
            elif hasattr(raw, "isPlaying"):
                if raw.isPlaying():
                    raw.stop()
            elif hasattr(raw, "get_busy"):  # pygame-Channel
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
        # Wie release_preview_player in der Instrument-Engine.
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
    """Handle fuer pygame.mixer: haelt Sound + Channel am Leben.

    isPlaying()/get_busy() fragen den Channel, stop() stoppt ihn.
    Der Mixer wird nicht beendet (release ist nur Stop), damit
    weitere Wiedergaben und eine umgebende App unberuehrt bleiben.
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
    """pygame.mixer: empfohlener Wiedergabe-Weg auf dem Handy.

    Pydroid 3 unterstuetzt pygame 2; jnius lieferte dort weder im
    Terminal noch per Run-Button ein JNIEnv und `am start` scheiterte
    am Activity-Service (Geraetetest 2026-12-19). pygame ist optional:
    fehlt es, faellt die Auswahl auf die naechsten Backends zurueck.
    Nur die Wiedergabe nutzt pygame, die Synthese bleibt frei davon.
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
                "pygame.mixer: kein freier Channel verfuegbar")
        return _PygamePlayer(sound, channel)


class _IntentPlayer:
    """Handle fuer das Intent-Backend: Player-App laeuft extern.

    Kein echtes Stop moeglich (die App gehoert uns nicht); isPlaying
    schaetzt ueber die Dateidauer, stop() ist ein No-Op.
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
    """Android-Intent: oeffnet die WAV in einer Player-App.

    Fallback, wenn pygame fehlt; auf kptnnsss Geraet scheiterte
    `am start` am Activity-Service (Failed transaction). Die Datei
    muss fuer andere Apps lesbar sein - generated/ unter
    /storage/emulated/0 ist dafuer der richtige Ort.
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
                f"am start fehlgeschlagen (Exit {result.returncode}): "
                f"{snippet or 'keine Ausgabe'}")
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
    """(Backends in Reihenfolge, Fehlermeldungen der nicht verfuegbaren)."""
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
            raise ImportError("pygame ohne mixer-Modul")
        backends.append(_PygameBackend(pygame))
    except Exception as exc:
        attempts.append(f"pygame.mixer: {exc!r}")
    am = _find_am()
    if am:
        backends.append(_IntentBackend(am))
    else:
        attempts.append("android-intent (am): am nicht gefunden")
    for program in DESKTOP_PLAYERS:
        executable = shutil.which(program)
        if executable:
            backends.append(_DesktopBackend(program, executable))
        else:
            attempts.append(f"{program}: nicht im PATH")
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
        # Der No-JNIEnv-Hinweis nennt die Installation bereits.
        if NO_JNIENV_HINT not in hints:
            hints.append(PYGAME_MISSING_HINT)
    return "\n".join(hints) or None


def detect_backend():
    """Erstes verfuegbares Backend oder PlaybackError mit allen Wegen."""
    backends, attempts = _candidate_backends()
    if not backends:
        raise PlaybackError(
            "Kein Wiedergabe-Backend verfuegbar", attempts=attempts,
            hint=_hint_for_attempts(attempts))
    return backends[0]


def play_wav(path, wait=True, backend=None, cleanup_path=None):
    """WAV-Datei abspielen. Rueckgabe: PlayerHandle.

    Ohne explizites Backend werden alle Kandidaten der Reihe nach
    versucht; schlaegt einer beim Start fehl, kommt der naechste.
    cleanup_path: Datei, die nach wait()/stop()/release() geloescht
    wird (Temp-WAV). Bei einem Fehler bleibt sie erhalten.
    """
    path = Path(path)
    if not path.is_file():
        raise PlaybackError(f"WAV-Datei nicht gefunden: {path}",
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
        "Kein Wiedergabe-Backend verfuegbar; die gerenderte WAV "
        f"bleibt erhalten: {path}",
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
    """Temporaere WAV in einem beschreibbaren Verzeichnis."""
    for directory in (None, Path.cwd()):
        try:
            handle = tempfile.NamedTemporaryFile(
                prefix="ohrinator_", suffix=".wav", delete=False,
                dir=str(directory) if directory else None)
            handle.close()
            return Path(handle.name)
        except OSError:
            continue
    raise PlaybackError("Kein beschreibbares Temp-Verzeichnis gefunden")


def default_generated_dir() -> Path:
    """generated/ im Projektordner (neben dem Paket), per
    Umgebungsvariable OHRINATOR_GENERATED_DIR ueberschreibbar."""
    override = os.environ.get(GENERATED_ENV_VAR)
    if override:
        return Path(override)
    return PROJECT_ROOT / "generated"


def _sanitize_stem(stem) -> str:
    stem = str(stem).replace("#", "sharp")
    stem = re.sub(r"[^A-Za-z0-9_.-]+", "_", stem).strip("._-")
    return stem or "render"


def _generated_path(stem, generated_dir=None) -> Path:
    """Sprechender, kollisionsfreier Pfad in generated/."""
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
    """WAV schreiben; Rueckgabe (Pfad, Cleanup-Pfad oder None, Notiz).

    Standardziel ist generated/ im Projektordner, die Datei bleibt
    erhalten. Nur wenn generated/ nicht beschreibbar ist, geht es
    ins Temp-Verzeichnis (wird nach der Wiedergabe geloescht) und
    die Notiz sagt das.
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
        note = (f"generated/ nicht beschreibbar ({exc}); WAV liegt "
                f"im Temp-Verzeichnis und wird nach der Wiedergabe "
                f"geloescht: {path}")
        return path, str(path), note


def _to_stereo(samples) -> np.ndarray:
    signal = np.asarray(samples, dtype=np.float64)
    if signal.ndim == 1:
        signal = np.column_stack([signal, signal])
    elif signal.ndim != 2 or signal.shape[1] != 2:
        raise ValueError(
            f"Samples muessen mono oder stereo sein, Form {signal.shape}")
    peak = float(np.max(np.abs(signal))) if len(signal) else 0.0
    if peak > render.PEAK_LIMIT:
        signal = signal * (render.PEAK_LIMIT / peak)
    # Kurze Stille am Ende, damit Player das Ausklingen nicht abschneiden.
    pad = np.zeros((int(0.1 * SAMPLE_RATE), 2), dtype=np.float64)
    return np.vstack([signal, pad])


def play_samples(samples, sample_rate=SAMPLE_RATE, wait=True,
                 keep_wav=None, backend=None, stem="render",
                 generated_dir=None):
    """Samples (mono oder stereo) als WAV schreiben und abspielen.

    Die WAV landet standardmaessig in generated/ im Projektordner
    (Dateiname aus stem + Zeitstempel) und bleibt erhalten;
    keep_wav ueberschreibt das Ziel, generated_dir den Ordner.
    Nur bei nicht beschreibbarem generated/ gibt es eine
    Temp-Datei (Notiz in handle.warnings bzw. PlaybackError.hint).
    Bei einem Backend-Fehler bleibt die Datei erhalten und steht
    in PlaybackError.wav_path.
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
    """YAML-Song validieren, rendern und abspielen.

    Rueckgabe: PlayerHandle mit .report und .warnings.
    Validierungsfehler kommen als SongValidationError durch.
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
        raise ValueError(f"{name} muss Zahl {lo:g}..{hi:g} sein, "
                         f"ist {value!r}")
    return float(value)


def preview_instrument(instrument, note="C4", velocity=2, duration=1.5,
                       wait=True, keep_wav=None, backend=None,
                       generated_dir=None):
    """Einzelne Note eines Instruments abspielen (ID oder Label)."""
    instrument_id = catalog.resolve_instrument(instrument)
    if instrument_id is None:
        raise ValueError(
            f"unbekanntes Instrument {instrument!r} "
            f"(IDs/Labels siehe catalog)")
    if isinstance(note, str) and note.strip().lstrip("-").isdigit():
        note = int(note)
    midi = song_module.note_to_midi(note)
    if midi is None:
        raise ValueError(
            f"unbekannte Note {note!r} (Name wie C4/F#3/Bb2 "
            f"oder MIDI 0-127)")
    if isinstance(velocity, bool) or velocity not in (1, 2, 3):
        raise ValueError(f"velocity muss 1, 2 oder 3 sein, "
                         f"ist {velocity!r}")
    duration = _check_number(duration, "duration", 0.05, 10.0)
    signal = render._render_note(instrument_id, midi, duration, velocity)
    return play_samples(signal, wait=wait, keep_wav=keep_wav,
                        backend=backend,
                        stem=f"preview_{instrument_id}_{note}",
                        generated_dir=generated_dir)


def preview_sfx(name, pitch=0.0, frequency=None, duration=None,
                root=None, wait=True, keep_wav=None, backend=None,
                generated_dir=None):
    """Einzelnes SFX abspielen; pitch relativ zum In-Game-Klang."""
    if name not in catalog.SFX:
        raise ValueError(
            f"unbekanntes SFX {name!r} (erlaubt: {', '.join(catalog.SFX)})")
    spec = marbletone_extras.SFX[name][1]
    params = {}
    for param, value in (("frequency", frequency),
                         ("duration", duration), ("root", root)):
        if value is None:
            continue
        if param not in spec:
            raise ValueError(
                f"{param} ist fuer SFX {name!r} nicht erlaubt "
                f"(erlaubt: {', '.join(sorted(spec)) or 'keine Parameter'})")
        params[param] = value
    # render_sfx validiert Pflichtparameter, Bereiche und pitch.
    signal = marbletone_extras.render_sfx(name, pitch=pitch, **params)
    return play_samples(signal, wait=wait, keep_wav=keep_wav,
                        backend=backend, stem=f"preview_sfx_{name}",
                        generated_dir=generated_dir)


def preview_drum(drum, style="rock", velocity=1.0, wait=True,
                 keep_wav=None, backend=None, generated_dir=None):
    """Einzelne Drum in einem Style abspielen."""
    if drum not in catalog.DRUMS:
        raise ValueError(
            f"unbekannte Drum {drum!r} (erlaubt: {', '.join(catalog.DRUMS)})")
    if style not in catalog.STYLES:
        raise ValueError(
            f"unbekannter Style {style!r} "
            f"(erlaubt: {', '.join(catalog.STYLES)})")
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
            f"Drum '{drum}' ist im Style '{style}' stumm "
            f"(EK-001 hat nur kick/snare/hat/cowbell)"]
    return handle
