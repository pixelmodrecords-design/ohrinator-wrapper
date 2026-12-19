# AGENTS.md – Gebrauchsanweisung für LLM-Agenten

Du bist ein LLM-Agent und hast dieses Paket bekommen. Diese Datei ist
deine Einweisung: Lies sie ganz, dann kannst du direkt loslegen –
Songs schreiben, validieren, rendern und abspielen, ohne den Code
lesen zu müssen. Alles, was du über verfügbare Klänge wissen musst,
steht im Katalog; alles über das Songformat im Schema. Rate keine
Instrumenten-IDs, keine Feldnamen und keine Wertebereiche – schau nach.

## Was dieses Paket ist

Eine LLM-freundliche Wrapper-API um kptnnsss eigene Python-Synthese-
Engines (eine vereinheitlichte Engine, keine Doppelungen). Die
Arbeitsteilung:

- **Du (der Agent)** triffst die musikalischen Entscheidungen und
  schreibst den Song als **YAML**.
- **Das Paket** validiert die YAML streng, rendert daraus
  deterministisch eine Stereo-WAV (44,1 kHz) und liefert einen
  Render-Report als JSON.
- **Der Nutzer** hört das Ergebnis und gibt Feedback; du arbeitest
  es in die YAML ein.

Bestand: **49 Instrumente, 8 Drums in 6 Styles, 14 SFX**. Darunter
`meow_additive` (Additive Meow, die Katze – ein Signatur-Sound des
Nutzers, fest im System). Alle 14 SFX sind Spiel-SFX – auch `tone`
und `bass_fart`, die von außerhalb des MarbleTone-Moduls aufgerufen
wurden (vermutlich `objects.py`) und deshalb nicht in dessen
SFX-Registry stehen. Alle 14 spielen standardmäßig eine Oktave
tiefer und doppelt so lang wie die rohe Generator-Sequenz
(In-Game-Klang, vom Nutzer per Ohr bestätigt). Die Synthese ist reines NumPy und
pygame-frei; nur die Wiedergabe auf dem Handy nutzt optional
`pygame.mixer`.

Architektur in kurz: Katalog/Schema (JSON) → YAML-Song → strenge
Validierung → Renderer (Mixer, Peak-Normalisierung) → WAV + Report.
Wiedergabe ist immer Render-dann-Abspielen, keine Echtzeit-Synthese.

## Dateikarte – was liest du zuerst

1. `AGENTS.md` – diese Datei.
2. `catalog.json` – alle Instrumente, Drums, Styles und SFX mit IDs,
   Labels und Parametern. **Nur IDs von hier verwenden.**
3. `schema.json` – das Songformat als JSON-Schema (Felder,
   Wertebereiche, Defaults).
4. `examples/` – vier lauffähige Songs als Vorlage:
   `proof_song.yaml` (Band-Arrangement mit Drum-Patterns),
   `marbletone_extras.yaml` (die 6 MarbleTone-Instrumente + SFX),
   `meow_and_sfx_pitch.yaml` (Katze + SFX-Pitch-Leitern),
   `pt20_and_bells.yaml` (A/B-Hörprobe PT-20 + Church Bells).
5. `README.md` – ausführliche Paketbeschreibung für Menschen,
   inkl. Pydroid-Anleitung.
6. `ohrinator_wrapper/` – der Code. Nur lesen, wenn du etwas ändern
   sollst; fürs Musikmachen nicht nötig.
7. `tests/test_wrapper.py` – die Testsuite (47 Tests).
8. `generated/` – hier landen gerenderte WAVs von `play`/`preview`
   (wird automatisch angelegt, Dateien bleiben erhalten).
9. `pydroid_play.py` – Startscript für die Wiedergabe auf dem Handy
   (siehe Pydroid-Abschnitt).

## Schnellstart

Abhängigkeiten: nur `numpy` und `PyYAML` (siehe `requirements.txt`).
Falls sie fehlen:

```
pip install numpy PyYAML
```

Alle Befehle laufen im Projektordner (dort, wo diese Datei liegt).
Jeder Befehl steht in einem eigenen Codeblock, damit der Nutzer ihn
leicht kopieren kann – halte dich auch in deinen Antworten daran:
ein Befehl pro Codeblock, kein Prompt, keine Nummerierung im Block.

Katalog ansehen (Instrumente, Drums, Styles, SFX):

```
python -m ohrinator_wrapper catalog
```

Schema des Songformats ausgeben:

```
python -m ohrinator_wrapper schema
```

Einen Song nur prüfen, ohne zu rendern:

```
python -m ohrinator_wrapper validate examples/proof_song.yaml
```

Einen Song als WAV rendern, mit Render-Report:

```
python -m ohrinator_wrapper render examples/proof_song.yaml -o out/mein_song.wav --report out/mein_song.report.json
```

Einen Einzelklang vorhören (Instrument, SFX, Drum):

```
python -m ohrinator_wrapper preview instrument meow_additive --note E5
```

```
python -m ohrinator_wrapper preview sfx collect_blip --pitch 7
```

```
python -m ohrinator_wrapper preview drum kick --style rock
```

Einen Song rendern und direkt abspielen:

```
python -m ohrinator_wrapper play examples/proof_song.yaml
```

`play` und `preview` schreiben die gerenderte WAV nach `generated/`
im Projektordner (sprechender Name mit Zeitstempel, Datei bleibt
erhalten) und nennen Backend und Pfad in der Ausgabe. Mit
`--keep-wav PFAD` bestimmst du das Ziel selbst, mit
`--generated-dir ORDNER` einen anderen Ordner. Auf dem Handy gilt
der Pydroid-Abschnitt unten – im Terminal wird nur gerendert.

## Das YAML-Songformat

Ein Song hat `title`, `bpm` (30–300), optional `seed` (Default 1)
und `tracks`. Jeder Track hat `name`, `type` (`instrument`, `drums`
oder `sfx`), optional `gain` (0–2, Default 1.0) und `pan`
(-1 links bis +1 rechts, Default 0). Zeiten sind in Beats ab
Songanfang; ein 4/4-Takt hat 4 Beats.

Minimalbeispiel mit allen drei Track-Typen (validiert und rendert):

```yaml
title: Minimalbeispiel
bpm: 100
seed: 7
tracks:
  - name: Rhodes
    type: instrument
    instrument: rhodes
    gain: 0.8
    pan: -0.2
    events:
      - {beat: 0, chord: [A3, C4, E4], beats: 3.8, velocity: 2}
      - {beat: 4, chord: [F3, A3, C4], beats: 3.8, velocity: 2}
  - name: Katze
    type: instrument
    instrument: meow_additive
    events:
      - {beat: 0, note: E5, beats: 1.4, velocity: 2}
      - {beat: 2, note: G5, beats: 1.4, velocity: 3}
  - name: Drums
    type: drums
    style: rock
    gain: 0.9
    steps_per_beat: 4
    repeat: 2
    pattern:
      kick:  "x.....x.x......."
      snare: "....x.......x..."
      hat:   "x.x.x.x.x.x.x.x."
  - name: SFX
    type: sfx
    gain: 0.9
    events:
      - {beat: 0, sfx: collect_blip, pitch: 0}
      - {beat: 4, sfx: pop, pitch: 7}
      - {beat: 6, sfx: fanfare, root: 53}
```

### Regeln, die du kennen musst

- **Strikte Validierung, keine stillen Fallbacks.** Unbekannte
  Instrumente, Noten, Felder oder Werte außerhalb der Bereiche
  geben einen Fehler mit Pfad, z. B.
  `tracks[0].instrument: unbekanntes Instrument '...'`.
  Es wird nichts geraten oder ersetzt. Nimm den Fehler ernst und
  korrigiere die YAML, statt Werte zu erfinden.
- **Instrument-Events:** `beat` (Pflicht), `note` (Name wie `C4`,
  `F#3`, `Bb2` oder MIDI 0–127) **oder** `chord` (mind. 2 Noten),
  `beats` (Dauer, Default 1), `velocity` **1–3** (Default 2;
  1 = leise, 3 = laut). Instrumenten-ID oder Label aus dem Katalog.
- **Drum-Tracks:** entweder `pattern` (Drum → String, ein Zeichen
  pro Step: `x` = normal, `X` = betont, `o` = Ghost/leise,
  `.` oder `-` = Pause) mit `steps_per_beat` (1, 2, 3, 4, 6 oder 8;
  Default 4) und `repeat` (wie oft das Pattern läuft), **oder**
  einzelne `events` mit `beat`, `drum` und `velocity` (>0 bis 1.5,
  Default 1.0). `style` ist einer von `pop`, `rock`, `jazz`,
  `bossanova`, `techno`, `ek001` (Default `pop`). Sonderfelder:
  `open` nur bei `hat`, `ghost` nur bei `snare`, `pitch`
  (`high`/`mid`/`low`) nur bei `tom`.
- **SFX-Events:** `beat`, `sfx` (ID aus dem Katalog), optional
  `gain` (0–2) und **`pitch` in Halbtönen, -24 bis +24** (auch
  Kommawerte), relativ zum In-Game-Klang: `pitch: 0` ist der
  In-Game-Klang (eine Oktave unter der rohen Generator-Sequenz,
  doppelt so lang), `pitch: 12` ist die rohe Sequenz. Pitch ist
  Resampling: +12 klingt eine Oktave höher und ist halb so lang,
  -12 eine Oktave tiefer und doppelt so lang.
  Manche SFX brauchen/vertragen Zusatzfelder (steht im Katalog):
  `frequency` ist Pflicht bei `tone`, `bass_fart`, `regrow_chime`;
  `duration` (Sekunden) geht bei allen außer `fanfare`; `root`
  (MIDI 24–84, Default 53) nur bei `fanfare`. Pitch wirkt bei
  `frequency`/`root` zusätzlich multiplikativ.
- **Gains sind kalibriert – nicht ändern.** Alle 49 Instrumente
  sitzen auf demselben RMS-Niveau (Mittel 0,085). Mische über
  Track-`gain` und Velocity, nicht über Eingriffe in die Engine.
  Der Renderer normalisiert den Peak auf 0,98, wenn der Mix heißer
  ist; der Report nennt `peak_before_normalization` und
  `normalization_gain`. Läuft der Mix stark in die Normalisierung
  (Gain deutlich unter 1), senke lieber Track-Gains.
- **Determinismus:** Gleicher Song + gleicher `seed` = bitidentische
  WAV. Ändere den Seed nur, wenn der Nutzer eine andere Variante
  der Zufallsanteile will.
- **generated/-Ordner:** `play`/`preview` legen ihre WAVs dort ab
  und löschen sie nicht. `render` schreibt genau an den `-o`-Pfad.

## Arbeitsablauf – Checkliste für jeden Auftrag

1. **Anweisung verstehen.** Fehlt Wesentliches, frag nach (siehe
   Gesprächsleitfaden) – aber nur das, was du nicht sinnvoll mit
   Defaults füllen kannst.
2. **Katalog prüfen.** Instrumente/Drums/SFX nur mit IDs aus
   `catalog.json` bzw. der `catalog`-Ausgabe. Im Zweifel nachsehen,
   nicht raten.
3. **YAML schreiben.** Als Datei ablegen (z. B. neben den Beispielen
   oder im Projektordner), sprechender `title`, `seed` setzen.
4. **Validieren:**

   ```
   python -m ohrinator_wrapper validate mein_song.yaml
   ```

   Bei Fehler: Pfad in der Meldung lesen (`tracks[2].events[5]`
   heißt dritter Track, sechstes Event), genau dort korrigieren,
   erneut validieren. Nicht so lange raten, bis es durchläuft –
   die Meldung sagt, was falsch ist.
5. **Rendern** mit Report:

   ```
   python -m ohrinator_wrapper render mein_song.yaml -o out/mein_song.wav --report out/mein_song.report.json
   ```

6. **Report lesen:** Dauer, Peak, Normalisierungs-Gain, RMS,
   Track-Übersicht. Plausibel? (Dauer zur Taktzahl/BPM, Mix nicht
   übersteuert.)
7. **Ergebnis präsentieren:** WAV (bzw. MP3, falls du eine erzeugst)
   plus kurze Beschreibung: Besetzung, Tempo, Länge, was der Nutzer
   hören wird. Befehle zum Selber-Abspielen in eigenen Codeblöcken.
8. **Feedback einarbeiten:** Änderung an der YAML, zurück zu
   Schritt 4. Kleine Änderung = kleine YAML-Änderung, nicht den
   ganzen Song neu schreiben.

## Gesprächsleitfaden und Dialogbaum

Grundregel: **Nicht unnötig fragen.** Was der Nutzer nicht sagt,
füllst du mit den Defaults unten und benennst deine Wahl kurz,
damit er korrigieren kann. Frag nur, wenn die Anweisung ohne die
Angabe wirklich nicht ausführbar ist oder zwei sehr verschiedene
Ergebnisse gleich wahrscheinlich sind. Höchstens eine Rückfrage
pro Runde, dann liefern.

### Neuer Song

Fehlende Angaben und Defaults:

- **Stimmung/Genre:** Default freundlich-neutral in Dur oder
  Moll-Pop (z. B. Am–F–C–G). Nur fragen, wenn gar keine Richtung
  erkennbar ist.
- **Tempo:** Default 100–112 BPM. Ruhig 80–90, treibend 120–140.
- **Länge:** Default 8–12 Takte (Loop-fähig). Nur bei „Song“ mit
  Struktur länger.
- **Instrumente:** Default kleine Band: Rhodes oder Piano (Akkorde),
  E-Bass, ein Melodie-Instrument, Drums. Die Katze (`meow_additive`)
  nur einsetzen, wenn sie passt oder gewünscht ist – dann gern als
  Melodie.
- **Drums:** Default ja, Style passend zum Genre (`rock`, `pop`,
  `jazz`, `bossanova`, `techno`, `ek001`). „Ruhig/ambient“ heißt
  eher keine oder sehr leise Drums.
- **SFX:** Default keine. Nur auf Wunsch oder wenn der Auftrag nach
  Spiel/Retro klingt; dann sparsam (1–3 Einsätze).

Verzweigung: Gibt der Nutzer eine konkrete Vorlage (Melodie,
Akkordfolge, „wie X“), übernimm sie und fülle nur die Lücken.
Gibt er nur ein Stichwort („mach was Düsteres“), entscheide selbst
(Moll, tiefes Tempo, Strings/Pad, wenig Drums) und liefere.

### Bestehenden Song ändern

1. YAML lesen, betroffene Tracks/Events finden.
2. Nur die gewünschte Stelle ändern; Rest unverändert lassen
   (Determinismus: Unverändertes klingt gleich).
3. Validieren, rendern, Unterschied kurz benennen.
Bei „lauter/leiser“: erst Track-`gain`, dann Velocity. Bei
„anders klingen“: Instrument tauschen (Katalog-ID), nicht Gains
der Engine anfassen.

### Einzelklang vorhören

`preview instrument|sfx|drum` (Befehle oben). Note/Pitch/Style aus
der Anweisung; Defaults: Note C4, Velocity 2, SFX-Pitch 0,
Drum-Style `pop`. Auf dem Handy gilt der Pydroid-Abschnitt.

### Fehler beheben

- Validierungsfehler: Pfad + Meldung lesen, YAML korrigieren.
- Unbekanntes Instrument/SFX: ID im Katalog nachschlagen, ähnliche
  ID vorschlagen statt erfinden.
- Kein Wiedergabe-Backend: Meldung inkl. `versucht:`-Zeilen an den
  Nutzer weitergeben und den Pydroid-Abschnitt prüfen – die WAV
  liegt in `generated/` und ist manuell abspielbar.

### Wiedergabe: Handy oder PC?

- **PC:** `play`/`preview` direkt; Backend-Reihenfolge ist
  jnius/MediaPlayer → androidhelper → pygame.mixer → Android-Intent
  (`am`) → Desktop-Player (ffplay, mpv, aplay, paplay, afplay,
  termux-media-player). Was gefunden wird, spielt.
- **Handy (Pydroid):** siehe nächster Abschnitt. Kurz: Terminal
  rendert nur, abgespielt wird per Run-Button.

## Pydroid/Android – Besonderheiten

Gerätetests (2026-12-19) haben gezeigt, was auf dem Handy geht und
was nicht. Halte dich daran, statt es erneut zu probieren:

- **Rendern läuft** im Pydroid-Terminal (numpy, PyYAML vorhanden).
  WAVs landen in `generated/` im Projektordner.
- **Abspielen im Terminal geht nicht:** `jnius`/MediaPlayer liefert
  `No JNIEnv available in Terminal` (auch per Run-Button kein
  JNIEnv), `androidhelper` fehlt, `am start` scheitert am
  Activity-Service (`Failure calling service activity: Failed
  transaction`), und `pygame.mixer.init()` scheitert im Terminal
  mit dem SDL_main-Fehler (`Application didn't initialize properly,
  did you include SDL_main.h ...`), weil dort keine SDL-Activity
  läuft.
- **Wiedergabe-Weg auf dem Handy:** `pydroid_play.py` in Pydroid
  öffnen und per **Run-Button** ausführen. Pydroid erkennt
  pygame-Scripts am Import (steht oben im Script) und startet die
  SDL-Umgebung; abgespielt wird über `pygame.mixer`. Ohne Argument
  spielt das Script `examples/proof_song.yaml`; für einen anderen
  Song die Argumente im Script anpassen.
- **pygame ist optional** und nur für die Wiedergabe da. Fehlt es,
  in Pydroid installieren:

  ```
  pip install pygame
  ```

  Ohne pygame importiert und rendert das Paket weiter.
- Wenn der Nutzer Terminal-Meldungen schickt: `versucht:`-Zeilen
  lesen, Fehler einordnen (No JNIEnv / SDL_main / am-Fehler sind
  bekannt und kein YAML-Problem), WAV aus `generated/` ist der
  Beleg, dass Rendern funktioniert.

## Grenzen und Verbote

- **Original-Engines nicht verändern.** Die Engine-Dateien des
  Nutzers außerhalb dieses Pakets sind tabu; im Paket nur ändern,
  wenn der Auftrag es ausdrücklich verlangt.
- **Keine Gains eigenmächtig ändern.** Die Instrumenten-Gains sind
  RMS-kalibriert und vom Nutzer per Hörprobe abgenommen. Mischen
  über Track-`gain` und Velocity.
- **Keine neuen Pflicht-Abhängigkeiten.** Das Paket braucht nur
  numpy + PyYAML; pygame bleibt optional für die Wiedergabe.
- **Synthese bleibt pygame-frei.** pygame nur in der
  Wiedergabe-Schicht, nie in Engine/Renderer.
- **Keine IDs, Felder oder Werte erfinden.** Katalog und Schema
  sind die Wahrheit; die Validierung ist streng und das ist Absicht.
- **Nach Code-Änderungen Tests laufen lassen:**

  ```
  python -m unittest discover -s tests
  ```

  Alle 47 Tests müssen grün sein, und die Beispielsongs müssen
  weiter rendern (deterministisch, gleicher Seed = gleiche WAV).

## Offene Punkte (ehrlich benennen, nicht kaschieren)

- **PT-20-/Church-Bells-Hörprobe:** Die Gains sind gemessen
  kalibriert, das Ohr-Urteil des Nutzers zur A/B-Probe
  (`examples/pt20_and_bells.yaml`) steht noch aus.
- **Run-Button-Gerätetest:** Ob die Wiedergabe per
  `pydroid_play.py` + Run-Button auf dem Handy wirklich Ton
  ausgibt, ist noch nicht bestätigt. Bis dahin gilt: Rendern ist
  bewiesen, Abspielen auf dem Handy ist der offene Punkt.
- MCP-Server und VS-Code-Extension gibt es noch nicht; sie kommen
  nur, wenn sie sich lohnen. Bis dahin bist du die Agenten-Schicht
  und die CLI dein Werkzeug.
