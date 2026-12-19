# OHRINATOR Wrapper-API – Proof-Slice

Erster lauffähiger Ausschnitt der Wrapper-API aus dem Design v0.3:
Ein Agent schreibt einen Song als **YAML**, die **JSON**-Seite liefert
Katalog, Schema, kanonische Song-Form und Render-Report, und die CLI
validiert und rendert daraus eine Stereo-WAV. Gebaut auf der einen Engine: Drums + 43 Instrumente als
Kopien (einzige Abweichung: die Katze, siehe unten), plus die
zusätzlichen MarbleTone-Sounds (6 Instrumente, 14 SFX), die aus der
MarbleTone-Datei extrahiert wurden – ohne deren eingebettete
Engine-Doppelungen. Die Synthese ist pygame-frei; nur die
Wiedergabe auf dem Handy nutzt optional `pygame.mixer`.

**Für LLM-Agenten:** [AGENTS.md](AGENTS.md) ist die
Gebrauchsanweisung für ein LLM, das dieses Paket als Ganzes liest –
Dateikarte, Schnellstart, Songformat, Arbeitsablauf-Checkliste,
Gesprächsleitfaden/Dialogbaum, Pydroid-Besonderheiten und Grenzen.
Damit kann ein Agent direkt loslegen, ohne den Code zu lesen.

## Was das ist – und was nicht

**Ist:** der Beweis der ganzen Kette (Katalog → YAML-Song → strenge
Validierung → deterministischer Render → Report) mit der einen Engine:
49 Instrumente, 8 Drums in 6 Styles, 14 SFX. Schlank gehalten, aber
echt: kein Mock, keine Platzhalter.

**MarbleTone-Befund:** Die gelieferte MarbleTone-Datei (1.429 Zeilen)
enthielt die komplette Instrument- und Drum-Engine eingebettet – alle
31 bzw. 26 Funktionen identisch zu den vorhandenen Engines, dazu
14 der 20 kuratierten Instrumente und alle 11 Drum-IDs als Duplikate.
Übernommen wurden nur die Sounds, die es sonst nirgends gab:
MT70 Chorus, MT70 Jazz Organ 1, MT70 Wood Wind, MT70 Xylophone,
Casio Honky Tonk, Violin sowie alle 14 SFX: die 12 registrierten
plus `tone` und `bass_fart`, die ebenfalls Spiel-SFX sind, aber von
außerhalb des Moduls aufgerufen wurden (vermutlich `objects.py`)
und deshalb nicht in der SFX-Registry stehen.
Pygame steckte nur in der Ausgabeschicht (`pygame.mixer.Sound`,
`get_*_sound`, `play`); die Synthese war schon NumPy. Das Extras-Modul
ist komplett pygame-frei – die Hypothese stimmt. Velocity ist
nachgerüstet: MT-70 und Violine laufen über dieselbe Kurve wie die
Engine (1: 0,58 / 2: 0,82 / 3: 1,0), Casio ist darauf vereinheitlicht.
Die Output-Gains der 6 neuen Instrumente sind auf RMS-Mittel 0,085
kalibriert (Velocity 2, 0,5 s, MIDI 48/60/72), wie bei den anderen.
Alle 14 SFX sind tonhöhenvariabel (`pitch` in Halbtönen, siehe
Songformat) und spielen standardmäßig eine Oktave tiefer und
doppelt so lang wie die rohe Generator-Sequenz: kptnnss hat am
2026-12-19 per Ohr bestätigt, dass sie im Spiel definitiv eine
Oktave tiefer gespielt haben (Mono-Buffer, Stereo-Mixer).
`pitch: 0` ist also der In-Game-Klang, `pitch: 12` die rohe
Sequenz.

**Die Katze:** `meow_additive` (Additive Meow) ist fest im System –
im Katalog, pitchvariabel über die Note, Velocity 1–3. Zwei Fixes in
der Paket-Kopie der Engine (Originaldatei unverändert): Das
Atemrauschen lief über ungesätes `np.random.normal` und war die
einzige nicht-deterministische Stelle; jetzt gesäter RNG, gleicher
Klangcharakter, bit-identische Re-Renders. Und der Gain ist
nachkalibriert: RMS-Mittel (Velocity 2, 0,5 s, MIDI 48/60/72) war
0,071 statt Ziel 0,085, Output-Gain 1,150 → 1,374, jetzt 0,085.

**PT-20 und Church Bells:** ebenfalls nachkalibriert (2026-12-19).
Die acht PT-20-Instrumente lagen bei RMS-Mitteln von 0,089 bis
0,178 – die meisten also deutlich zu laut, PT-20 Piano mit 0,178
gut doppelt so laut wie das Ziel –, Church Bells mit 0,061 zu
leise. Jetzt liegen alle 49 Instrumente auf RMS-Mittel 0,085
(Velocity 2, 0,5 s, MIDI 48/60/72), Vel.-3-Peaks unter 0,72;
ein Test prüft das für den kompletten Katalog. Hörprobe:
`examples/pt20_and_bells.yaml` spielt dieselbe Phrase nacheinander
auf Piano (Referenz), den acht PT-20-Instrumenten, Church Bells
und nochmal Piano, alles Gain 1 ohne Drums.

**Ist nicht:** das volle Programm. Die offizielle 33er-Datei ist
gestrichen (Engine-Versionen gehen weit über deren Stand hinaus).
MCP-Server und VS-Code-Extension kommen nur, wenn sie sich lohnen.
Kein Spiel, keine Anbindung an den alten Ohrinator, kein
Drei-Wochen-Projekt – es muss tun, was es soll.

## Aufbau

```
proof-slice/
├── ohrinator_wrapper/
│   ├── catalog.py     Katalog: 49 Instrumente, 8 Drums, 6 Styles, 14 SFX
│   ├── song.py        YAML laden, strenge Validierung, kanonische Form,
│   │                  JSON-Schema
│   ├── render.py      Stereo-Mix 44,1 kHz, Seed-RNG, Note-Cache,
│   │                  Peak-Normalisierung, WAV + Render-Report
│   ├── playback.py    Wiedergabe: Android MediaPlayer (jnius) →
│   │                  androidhelper → pygame.mixer (optional) →
│   │                  Android-Intent (am) → Desktop
│   ├── cli.py         catalog / validate / render / schema / play / preview
│   ├── __main__.py    python -m ohrinator_wrapper
│   └── engines/       die eine Engine
│       ├── audio_engine.py        DRUMINATOR Drums v1.0 (unverändert)
│       ├── instrument_engine.py   43 Instrumente, Adapter v0.3
│       │                          (Meow deterministisch; Gains Meow/PT-20/Bells)
│       └── marbletone_extras.py   6 Instrumente + 14 SFX, pygame-frei
├── catalog.json       generierter Katalog (JSON)
├── schema.json        generiertes Song-Schema (JSON)
├── examples/proof_song.yaml        Beispielsong, 12 Takte, ~27 s
├── examples/marbletone_extras.yaml die 6 neuen Instrumente + SFX, ~24 s
├── examples/meow_and_sfx_pitch.yaml Katze + SFX-Pitch-Leitern, ~23 s
├── examples/pt20_and_bells.yaml   PT-20 + Bells Gain-Hörprobe, ~28 s
├── pydroid_play.py    Startscript für Pydroid (Terminal/Run-Button)
├── tests/test_wrapper.py      unittest-Tests
├── generated/         gerenderte WAVs von play/preview (wird angelegt)
├── out/               gerenderte Beispielsongs (WAV/MP3/Report/kanonisch)
└── requirements.txt   numpy, PyYAML
```

## CLI

Aus dem `proof-slice`-Ordner (oder mit dem Ordner im `PYTHONPATH`):

```bash
python3 -m ohrinator_wrapper catalog            # lesbare Übersicht
python3 -m ohrinator_wrapper catalog --json     # Katalog als JSON
python3 -m ohrinator_wrapper schema             # JSON-Schema des Songformats
python3 -m ohrinator_wrapper validate examples/proof_song.yaml
python3 -m ohrinator_wrapper render examples/proof_song.yaml \
    -o out/proof_song.wav \
    --report out/report.json \
    --canonical out/proof_song.canonical.json
python3 -m ohrinator_wrapper render examples/marbletone_extras.yaml \
    -o out/marbletone_extras.wav \
    --report out/marbletone_extras.report.json
python3 -m ohrinator_wrapper render examples/meow_and_sfx_pitch.yaml \
    -o out/meow_and_sfx_pitch.wav \
    --report out/meow_and_sfx_pitch.report.json
python3 -m ohrinator_wrapper play examples/proof_song.yaml
python3 -m ohrinator_wrapper preview instrument meow_additive --note E5
python3 -m ohrinator_wrapper preview instrument "MT70 Chorus" --note C4 --velocity 3
python3 -m ohrinator_wrapper preview sfx pop --pitch 7
python3 -m ohrinator_wrapper preview sfx regrow_chime --frequency 659.25
python3 -m ohrinator_wrapper preview drum kick --style rock
```

`play` und `preview` rendern erst eine Stereo-WAV und spielen sie dann
ab (keine Echtzeit-Synthese). Die WAV landet standardmäßig im Ordner
`generated/` im Projektordner (neben `README.md`/`examples/`, wird
angelegt), mit sprechendem Namen und Zeitstempel, z. B.
`generated/proof_song_20261219-100501.wav` oder
`generated/preview_meow_additive_E5_20261219-100501.wav`, und bleibt
erhalten; der Pfad steht in der Ausgabe. Optionen:
`--keep-wav pfad.wav` legt die Datei an einem festen Pfad ab,
`--generated-dir ordner` ändert den Ordner (oder Umgebungsvariable
`OHRINATOR_GENERATED_DIR`), `--no-wait` kehrt sofort zurück – ob die
Wiedergabe nach Programmende weiterläuft, hängt von der Umgebung ab
(Desktop-Player/Intent: ja, Pydroid-MediaPlayer: ggf. nicht). Ist
`generated/` nicht beschreibbar, geht die WAV ins Temp-Verzeichnis
und die Ausgabe sagt das. Backend-Reihenfolge: Android MediaPlayer
via `jnius`, dann `androidhelper`, dann Android-Intent via `am start`
(öffnet eine Player-App, der Weg fürs Pydroid-Terminal), dann
Desktop-Player (`ffplay`/`mpv`/`aplay`/`paplay`/`afplay`/
`termux-media-player`). Findet sich kein Backend, kommt eine
Fehlermeldung mit allen versuchten Wegen, und die gerenderte WAV
bleibt in `generated/` erhalten (Pfad steht in der Meldung).

Exit-Codes: `0` ok, `2` Validierungsfehler, `1` Datei-/IO-/
Playback-Fehler.
`validate` rendert nichts und meldet alle Fehler auf einmal, mit Pfad:

```
Fehler: tracks[1].events[3].note: unbekannte Note 'H2' (Name wie C4/F#3/Bb2 oder MIDI 0-127)
Fehler: tracks[0].instrument: unbekanntes Instrument 'didgeridoo' (IDs/Labels siehe catalog)
```

Es gibt **keine stillen Fallbacks**: Unbekannte Schlüssel, Instrumente,
Drums, Styles oder Noten sind Fehler. Nur die dokumentierten Defaults
(`seed`, `style`, `gain`, `pan`, `velocity`, `beats`) greifen.

## Songformat (Kurzreferenz)

```yaml
title: Mein Song
bpm: 112          # 30–300
seed: 42          # Drum-RNG, gleicher Seed = gleicher Klang
tracks:
  - name: Rhodes
    type: instrument
    instrument: rhodes        # ID oder Label aus dem Katalog
    gain: 0.8                 # 0–2, Default 1
    pan: -0.25                # -1 links … +1 rechts, Default 0
    events:
      - {beat: 0, chord: [A3, C4, E4], beats: 3.8, velocity: 2}
      - {beat: 4, note: E5, beats: 1.5, velocity: 3}   # velocity 1–3
  - name: Drums
    type: drums
    style: rock               # pop/rock/jazz/bossanova/techno/ek001
    gain: 0.9
    steps_per_beat: 4         # 1/2/3/4/6/8, Default 4
    repeat: 12                # Pattern-Wiederholungen, Default 1
    pattern:                  # x=0.9, X=1.2, o=0.45, ./- = Pause
      kick:  "x.....x.x......."
      snare: "....x.......x..."
      hat:   "x.x.x.x.x.x.x.xX"
    events:                   # Einzel-Hits zusätzlich zum Pattern
      - {beat: 0, drum: crash, velocity: 0.9}
      - {beat: 31.5, drum: hat, velocity: 1.0, open: true}
      - {beat: 46, drum: tom, velocity: 1.0, pitch: high}
      - {beat: 47.5, drum: snare, velocity: 0.5, ghost: true}
  - name: SFX
    type: sfx
    gain: 0.9
    events:
      - {beat: 0, sfx: collect_blip}
      - {beat: 4, sfx: pop, pitch: 7}     # +7 Halbtoene, kuerzer
      - {beat: 8, sfx: pop, pitch: -12}   # Oktave tiefer, doppelt so lang
      - {beat: 12, sfx: regrow_chime, frequency: 659.25, pitch: 0.5}
      - {beat: 32, sfx: fanfare}          # root (MIDI) optional, Default 53
```

- Noten: Name (`C4`, `F#3`, `Bb2`) oder MIDI-Zahl 0–127; `chord` ist
  eine Liste mit mindestens 2 Noten. Genau eines von `note`/`chord`.
- Drum-Velocity ist eine Zahl >0 bis 1,5. `open` geht nur bei `hat`,
  `ghost` nur bei `snare`, `pitch` (`high`/`mid`/`low`) nur bei `tom` –
  genau so, wie die Engine es hergibt.
- Pattern-Zeilen müssen gleich lang sein; in der kanonischen JSON-Form
  werden sie zu expliziten Events expandiert (`"source": "pattern"`).
- Style `ek001` hat nur kick, snare, geschlossene hat und cowbell;
  alles andere ist dort stumm und erzeugt eine Warnung (kein Fehler).
- `meow_additive` (Additive Meow) ist ein normales Instrument:
  Note = Tonhöhe, Velocity 1–3, deterministisch, gain-kalibriert.
- SFX-Tracks (`type: sfx`): Events mit `beat`, `sfx` (ID aus dem
  Katalog), optional `gain` und `pitch` pro Event und Parametern je
  nach SFX – `frequency` ist Pflicht bei
  `tone`/`bass_fart`/`regrow_chime`, `duration` (Sekunden) geht bei
  allen außer `fanfare`, `root` nur bei `fanfare`.
  Falsche/fehlende Parameter sind Validierungsfehler mit Pfad.
  Rausch-SFX (pop, explosion_puff, super_launch, fanfare) sind über
  den Song-Seed deterministisch.
- SFX-`pitch`: Halbtonschritte als Zahl (auch float, z. B. `7`,
  `-5`, `0.5`), Bereich −24 bis +24, Default 0, geht bei allen
  14 SFX, relativ zum In-Game-Klang (`pitch: 0` = In-Game-Klang,
  eine Oktave unter der rohen Generator-Sequenz; `pitch: 12` =
  rohe Sequenz). Umsetzung als Resampling
  (Abspielgeschwindigkeit): `pitch: 12` = eine Oktave höher **und
  halb so lang**, `pitch: -12` = eine Oktave tiefer **und doppelt
  so lang** – die Dauer skaliert also immer mit. Wo ein SFX schon
  `frequency`/`root` hat, wirkt `pitch` zusätzlich multiplikativ
  darauf.

Der Renderer mischt Stereo mit Gain/Pan pro Track, cached Noten,
normalisiert bei Bedarf auf Peak ≤ 0,98 (Faktor steht im Report) und
schreibt 16-bit-WAV ohne scipy. Der Report enthält Dauer, Peak vor/nach
Normalisierung, RMS, Track-/Event-Zahlen und Warnungen.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

Prüft Katalog-Zahlen (49/8/6/14), dass die Validierung unbekannte
Instrumente/Drums/SFX/Noten/Schlüssel und falsche Bereiche fängt,
einen Mini-Song-Render (Dauer/Peak), Determinismus bei gleichem Seed,
dass alle 6 neuen Instrumente und 14 SFX hörbar rendern, die
Velocity-Kurve bei MT-70/Violine/Casio wirkt, SFX-`pitch` die Dauer
skaliert (+12 halb, −12 doppelt) und bei 0 den In-Game-Klang
liefert (Oktave unter der rohen Sequenz, alle 14 SFX),
`pitch: 99` abgelehnt wird, die Katze bit-identisch rendert und
gain-kalibriert ist (RMS-Mittel 0,085), dass alle 49 Instrumente
auf RMS-Mittel 0,085 liegen (Vel.-3-Peak ≤ 0,72), das Paket auch mit
blockiertem Pygame importiert und rendert und das Playback-Backend
mit Fake-Playern (Backend-Auswahl jnius vor pygame vor Intent vor
Desktop, pygame-Sound laden/abspielen/warten/stoppen, fehlendes
pygame fällt auf Intent/Desktop zurück, Intent-Kommando und
Fehlerauswertung, klare Meldung ohne Backend inkl. No-JNIEnv- und
pip-install-pygame-Hinweis, WAV bleibt in `generated/` mit sprechendem
Namen, Temp-Fallback bei nicht beschreibbarem `generated/`,
`--keep-wav`, Preview von Instrument/SFX/Drum nicht stumm,
ungültige IDs/Parameter).

## Pydroid / Android

Zielplattform ist zuerst Pydroid/Android, PC später (derselbe Code,
Desktop-Player als Fallback). Pflicht-Abhängigkeiten sind nur `numpy`
und `PyYAML` plus die Standardbibliothek; die Engines liegen als
Kopien bei, es gibt keine Pfade zu Originaldateien. Für die
Wiedergabe auf dem Handy kommt `pygame` dazu (optional, siehe unten) –
ohne pygame importiert und rendert das Paket weiter, nur das
Abspielen fällt auf die nächsten Backends zurück. Wiedergabe ist
Render-dann-Abspielen: erst wird die Stereo-WAV nach `generated/`
im Projektordner gerendert (das kann bei langen Songs ein paar
Sekunden dauern), dann wird sie abgespielt. Keine
Echtzeit-Synthese, also keine Tastatur-Latenz-Fragen – die
Verzögerung ist die Renderzeit.

**Gerätetest 2026-12-19:** Rendern läuft auf dem Handy (numpy 2.4.4,
YAML ok, WAVs landen in `generated/`). Abspielen ging über die
ersten Wege nicht: `jnius` liefert weder im Pydroid-Terminal noch
per Run-Button ein JNIEnv (`No JNIEnv available in Terminal`),
`androidhelper` fehlt, und `am start` scheiterte am Activity-Service
(`Failure calling service activity: Failed transaction`). Der
Weg auf dem Handy ist deshalb **`pygame.mixer`** – Pydroid 3
unterstützt pygame 2, und die Synthese bleibt davon unberührt
pygame-frei. Aber: `pygame.mixer.init()` scheitert im Pydroid-
Terminal mit dem SDL_main-Fehler (`Application didn't initialize
properly ...`), weil dort keine SDL-Activity läuft. Pydroid
erkennt pygame-Scripts am Import und startet sie per Run-Button
in der SDL-Umgebung; `pydroid_play.py` importiert pygame deshalb
oben im Script. Wiedergabe auf dem Handy also per Run-Button, im
Terminal wird nur nach `generated/` gerendert. Backend-Reihenfolge: jnius/MediaPlayer →
androidhelper → pygame.mixer → Android-Intent (`am`) →
Desktop-Player.

### Handy-Test (kptnnss)

1. `ohrinator-proof-slice.zip` aufs Handy kopieren und entpacken,
   z. B. nach `Download/proof-slice/` (alten Ordner ersetzen).
2. In Pydroid das Terminal öffnen und in den Ordner wechseln
   (Pfad ggf. anpassen):

   ```
   cd /storage/emulated/0/Download/proof-slice
   ```

3. Abhängigkeiten prüfen:

   ```
   python -c "import numpy, yaml; print(numpy.__version__)"
   ```

   Falls ein Import fehlt:

   ```
   pip install numpy PyYAML
   ```

   (in Pydroid ggf. über das Pip-Menü).
4. pygame prüfen:

   ```
   python -c "import pygame; print(pygame.version.ver)"
   ```

   Falls pygame fehlt, installieren:

   ```
   pip install pygame
   ```

   (in Pydroid ggf. über das Pip-Menü).
5. Abspielen auf dem Handy: `pydroid_play.py` in Pydroid öffnen
   und per **Run-Button** ausführen (spielt
   `examples/proof_song.yaml` über pygame.mixer). Für andere
   Songs/Klänge die Argumente oben im Script anpassen bzw. die
   CLI-Befehle unten nutzen – die rendern im Terminal nach
   `generated/`, spielen dort aber nicht ab (SDL_main-Fehler ist
   im Terminal normal):

   ```
   python -m ohrinator_wrapper preview instrument meow_additive --note E5
   ```

   ```
   python -m ohrinator_wrapper preview sfx pop --pitch 7
   ```

   ```
   python -m ohrinator_wrapper play examples/proof_song.yaml
   ```

   Die Ausgabe nennt Backend und WAV-Pfad; die Dateien liegen danach
   in `generated/` im Projektordner und bleiben erhalten.
7. Bei Fehlern bitte die **genaue Meldung** zurückmelden, inklusive
   der `versucht:`-Zeilen (welche Backends warum fehlschlugen) und
   ob die WAV aus `generated/` sich manuell abspielen lässt. Auch
   hilfreich: Kommt Ton, wie lange dauert es bis zum ersten Ton,
   bricht die Wiedergabe ab?

## Offene Punkte

- Hörprobe: Gain der ersten Hörprobe klang gut. SFX-Hörvergleich
  erledigt: Alle 14 SFX spielten im Spiel eine Oktave tiefer
  (kptnnss, 2026-12-19); die Korrektur ist eingebaut
  (`pitch: 0` = In-Game-Klang).
- Hörprobe zur PT-20-/Church-Bells-Kalibrierung anhören
  (`out/pt20_and_bells.mp3`); alle 49 Instrumente sind jetzt
  gain-kalibriert.
- Pydroid-Playback: Gerätetests ohne Backend (jnius ohne JNIEnv im
  Terminal und per Run-Button, `am start` am Activity-Service
  gescheitert); `generated/`-Ordner funktioniert auf dem Gerät.
  pygame.mixer-Backend gebaut (optional, Synthese bleibt
  pygame-frei); Mixer-Init im Terminal scheitert am SDL_main-
  Fehler, Wiedergabe deshalb per `pydroid_play.py` und
  Run-Button, Gerätetest durch kptnnss steht aus.
- Ursprungsmodule klären.
- MCP-Server und VS-Code-Extension nur, wenn sie sich lohnen.
