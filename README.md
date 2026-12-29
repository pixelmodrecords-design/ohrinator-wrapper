# OHRINATOR Wrapper API – Proof Slice

First runnable slice of the wrapper API from design v0.3:
an agent writes a song as **YAML**, the **JSON** side provides
the catalog, schema, canonical song form and render report, and the CLI
validates it and renders a stereo WAV from it. Built on the one engine: drums + 43 instruments as
copies (the only deviation: the cat, see below), plus the
additional MarbleTone sounds (6 instruments, 14 SFX) extracted from the
MarbleTone file – without its embedded
engine duplications. Synthesis is pygame-free; only
playback on the phone optionally uses `pygame.mixer`.

**For LLM agents:** [AGENTS.md](AGENTS.md) is the
instruction manual for an LLM reading this package as a whole –
file map, quick start, song format, workflow checklist,
conversation guide/dialogue tree, Pydroid specifics and limits.
With it, an agent can get started right away without reading the code.

**For humans:** use the prompt builder online at
[https://pixelmodrecords-design.github.io/ohrinator-wrapper/prompt_builder.html](https://pixelmodrecords-design.github.io/ohrinator-wrapper/prompt_builder.html)
or open [prompt_builder.html](prompt_builder.html) in a
browser – a standalone prompt builder (offline, no server, no
dependencies) where you pick genre, mood, tempo, length in bars and
instruments from the full catalog and copy a ready-made prompt for
your LLM. Agents are instructed to offer it first, so you see all
the options instead of having to know them upfront. And to render
a finished song without any command line, put its YAML file into
`inbox/` and run `render_all.py` – see "Render without the CLI"
below.

**Complete manual:** [MANUAL.md](MANUAL.md) is the full English
reference for every usage path – repository cloned in an LLM, text
bundle only in a chat LLM, smartphone (Pydroid), PC with or without
CLI – plus prompt builder, YAML format, CLI reference,
rendering/playback, Suno demo brief, examples, catalog appendix,
limits and troubleshooting.

## What this is – and what it is not

**Is:** proof of the whole chain (catalog → YAML song → strict
validation → deterministic render → report) with the one engine:
54 instruments, 11 drum voices (8 drum IDs) in 6 styles, 14 SFX.
Kept lean, but
real: no mock, no placeholders.

**MarbleTone finding:** The supplied MarbleTone file (1,429 lines)
contained the complete instrument and drum engine embedded – all
31 and 26 functions respectively identical to the existing engines, plus
14 of the 20 curated instruments and all 11 drum IDs as duplicates.
Only the sounds that existed nowhere else were taken over:
MT70 Chorus, MT70 Jazz Organ 1, MT70 Wood Wind, MT70 Xylophone,
Casio Honky Tonk, Violin, and all 14 SFX: the 12 registered ones
plus `tone` and `bass_fart`, which are also game SFX but were called
from outside the module (probably `objects.py`)
and therefore are not in the SFX registry.
Pygame was only in the output layer (`pygame.mixer.Sound`,
`get_*_sound`, `play`); synthesis was already NumPy. The extras module
is completely pygame-free – the hypothesis holds. Velocity is
retrofitted: MT-70 and Violin run on the same curve as the
engine (1: 0.58 / 2: 0.82 / 3: 1.0), Casio is unified onto it.
The output gains of the 6 new instruments are calibrated to an RMS mean of 0.085
(velocity 2, 0.5 s, MIDI 48/60/72), as with the others.
All 14 SFX are pitch-variable (`pitch` in semitones, see
song format) and by default play one octave lower and
twice as long as the raw generator sequence: kptnnss confirmed
by ear on 2026-12-19 that in the game they definitely played one
octave lower (mono buffer, stereo mixer).
`pitch: 0` is therefore the in-game sound, `pitch: 12` the raw
sequence.

**The cat:** `meow_additive` (Additive Meow) is firmly in the system –
in the catalog, pitch-variable via the note, velocity 1–3. Two fixes in
the package copy of the engine (original file unchanged): the
breath noise ran on unseeded `np.random.normal` and was the
only non-deterministic spot; now a seeded RNG, same
sound character, bit-identical re-renders. And the gain is
recalibrated: RMS mean (velocity 2, 0.5 s, MIDI 48/60/72) was
0.071 instead of the 0.085 target, output gain 1.150 → 1.374, now 0.085.

**PT-20 and Church Bells:** likewise recalibrated (2026-12-19).
The eight PT-20 instruments sat at RMS means from 0.089 to
0.178 – most of them clearly too loud, PT-20 Piano at 0.178
a good twice as loud as the target –, Church Bells at 0.061 too
quiet. Now 53 of 54 instruments sit at an RMS mean of 0.085
(velocity 2, 0.5 s, MIDI 48/60/72), velocity-3 peaks below 0.72;
a test checks this for the complete catalog. The exception is
`reverse_cymbal` (rebuilt by ear 2026-12-28 after measuring a
CC0 Freesound sample by Lynx_5969; no sample in the package):
a transition effect with a sharp uneven swell and hard cut,
gain set by peak (velocity-3 peak about 0.71), not RMS-equal. Listening sample:
`examples/pt20_and_bells.yaml` plays the same phrase in sequence
on Piano (reference), the eight PT-20 instruments, Church Bells
and Piano again, all gain 1 without drums.

**Is not:** the full program. The official 33 file is
dropped (engine versions go far beyond its state).
An MCP server and VS Code extension will only come if they are worth it.
No game, no connection to the old Ohrinator, no
three-week project – it just has to do what it should.

## Layout

```
proof-slice/
├── ohrinator_wrapper/
│   ├── catalog.py     Catalog: 54 instruments, 11 drum voices (8 IDs),
│   │                  6 styles, 14 SFX
│   ├── song.py        Load YAML, strict validation, canonical form,
│   │                  JSON schema
│   ├── render.py      Stereo mix 44.1 kHz, seed RNG, note cache,
│   │                  peak normalization, WAV + render report
│   ├── playback.py    Playback: Android MediaPlayer (jnius) →
│   │                  androidhelper → pygame.mixer (optional) →
│   │                  Android intent (am) → desktop
│   ├── cli.py         catalog / validate / render / schema / play / preview
│   ├── __main__.py    python -m ohrinator_wrapper
│   └── engines/       the one engine
│       ├── audio_engine.py        DRUMINATOR Drums v1.0 (unchanged)
│       ├── instrument_engine.py   43 instruments, adapter v0.3
│       │                          (Meow deterministic; gains Meow/PT-20/Bells)
│       ├── marbletone_extras.py   6 instruments + 14 SFX, pygame-free
│       └── turbo_extras.py        5 voices from midi_mashup_II_Turbo.py
├── catalog.json       generated catalog (JSON)
├── schema.json        generated song schema (JSON)
├── prompt_builder.html standalone prompt builder for humans (offline)
├── MANUAL.md          complete English manual (all usage paths)
├── examples/proof_song.yaml        example song, 12 bars, ~27 s
├── examples/marbletone_extras.yaml the 6 new instruments + SFX, ~24 s
├── examples/meow_and_sfx_pitch.yaml cat + SFX pitch ladders, ~23 s
├── examples/pt20_and_bells.yaml   PT-20 + Bells gain listening sample, ~28 s
├── examples/turbo_extras.yaml     kalimba/glockenspiel/bassoon/cello/
│                                  reverse cymbal listening sample, ~25 s
├── examples/songs/            nine full songs composed with this package
│   ├── christmas_pop.yaml       "Candlelight and Cocoa" (Muse, 2026-12-19)
│   ├── leipzig_groove_104.yaml  Leipzig Groove 104 (Gemini, 2026-12-19)
│   ├── connewitz_night_funk.yaml Connewitz Night Funk (Gemini, 2026-12-19)
│   ├── katzenlicht.yaml         Katzenlicht (Claude Haiku, 2026-12-19)
│   ├── keller_funk.yaml         Keller-Funk (Claude Haiku, 2026-12-19)
│   ├── paris_nuit_2001.yaml     Paris Nuit 2001 (Claude Sonnet, 2026-12-19)
│   ├── groovy_funk_groove.yaml  Groovy Funk Groove (Grok, 2026-12-19)
│   ├── midnight_cowbell_funk.yaml Midnight Cowbell Funk (Antigravity, 2026-12-20)
│   └── abendlicht_groove.yaml   Abendlicht Groove (Claude Sonnet, 2026-12-29)
├── pydroid_play.py    launcher script for Pydroid (terminal/Run button)
├── render_all.py      automatic rendering without the CLI (inbox/ -> rendered/)
├── inbox/             put song YAML files here for render_all.py
├── rendered/          WAV + report output of render_all.py
├── tests/test_wrapper.py      unittest tests
├── generated/         rendered WAVs from play/preview (created as needed)
├── out/               rendered example songs (WAV/MP3/report/canonical)
└── requirements.txt   numpy, PyYAML
```

## Prompt builder (for humans)

`prompt_builder.html` is a single self-contained page. Use it online
at [https://pixelmodrecords-design.github.io/ohrinator-wrapper/prompt_builder.html](https://pixelmodrecords-design.github.io/ohrinator-wrapper/prompt_builder.html),
or double-click the local file – it runs offline via `file://`, no
server and no dependencies.
Pick one of 10 genres (sets tempo, drum style and a suggested core
line-up), any number of moods (matching extra instruments get a ★),
tempo (60–160 BPM), length in bars in 4/8/16-bar steps with duration
estimate, a song-structure template (Pop/Rock Standard/Extended,
Theme and Variations, AAA (Strophic), 12-Bar Blues, Jazz/Bossa
Head & Solos, Funk Vamp, Electronic Build & Drop, Chiptune Loop,
Ambient Flow – suggested by the genre, every element individually
uncheckable, bars allocated in musical 2/4/8/12-bar blocks instead
of proportionally), and any of the 54 catalog
instruments (grouped, searchable, freely added/removed). Add drum
style, SFX level and your own idea, choose whether the prompt goes
to an LLM with the package (validates and renders) or a chat LLM
without code access (YAML only), then copy the generated prompt into
your conversation.

The builder is part of the package and evolves with it: its embedded
catalog data is guarded by a sync test against `catalog.json`, the
[MANUAL.md](MANUAL.md) catalog appendix is guarded by another sync
test, and `AGENTS.md` instructs agents to update builder, catalog,
schema, `AGENTS.md`, this README and `MANUAL.md` in the same change
whenever functionality changes – and to offer the builder to users
first. The same sync rule covers the
owner's personal Muse Space "Ohrinator Wrapper-API" (a dashboard
with a German prompt builder in their Muse app): Muse updates it
alongside the package, other agents flag changes that affect it.

## Ohrinator MIDI Fusion

The prompt builder has a second mode: **Ohrinator MIDI Fusion**.
Instead of an LLM composing, a seed casts a band from the CC0 MIDI
archive in `midi-archive/` (581 files, catalog with author, license
and source URL per file in `midi-archive/katalog.json`, credits in
`midi-archive/CREDITS.md`). Pick genre and mood, roll a seed – the
strongest melody leads, the strongest bass and drums form the rhythm
section, every drawn file contributes its best part. The result is a
ready YAML song with the sources in a comment header; save it into
`inbox/` and render as usual. Genre definitions, structure forms,
instruments and the renderer are shared with the prompt builder;
the Fusion logic lives in `midi_fusion.js`.

## Render without the CLI

No command line needed: put your song YAML files into the
`inbox/` folder and run `render_all.py` – in Pydroid via the Run
button, on a PC by double-clicking it. No arguments.

The script validates and renders every YAML file in `inbox/`
automatically. WAV and report land in `rendered/` with the same
name (`my_song.yaml` becomes `rendered/my_song.wav` plus
`rendered/my_song.report.json`). Songs that have not changed
since the last run are skipped; a broken YAML does not stop the
others. At the end you get a summary: rendered, skipped, failed
(with the exact error message). Set `PLAY_AFTER_RENDER = True`
at the top of the script if the newest song should play right
after rendering (off by default; on the phone this needs the
Pydroid Run button).

## CLI

From the `proof-slice` folder (or with the folder on `PYTHONPATH`):

```bash
python3 -m ohrinator_wrapper catalog            # readable overview
```

```bash
python3 -m ohrinator_wrapper catalog --json     # catalog as JSON
```

```bash
python3 -m ohrinator_wrapper schema             # JSON schema of the song format
```

```bash
python3 -m ohrinator_wrapper validate examples/proof_song.yaml
```

```bash
python3 -m ohrinator_wrapper render examples/proof_song.yaml \
    -o out/proof_song.wav \
    --report out/report.json \
    --canonical out/proof_song.canonical.json
```

```bash
python3 -m ohrinator_wrapper render examples/marbletone_extras.yaml \
    -o out/marbletone_extras.wav \
    --report out/marbletone_extras.report.json
```

```bash
python3 -m ohrinator_wrapper render examples/meow_and_sfx_pitch.yaml \
    -o out/meow_and_sfx_pitch.wav \
    --report out/meow_and_sfx_pitch.report.json
```

```bash
python3 -m ohrinator_wrapper play examples/proof_song.yaml
```

```bash
python3 -m ohrinator_wrapper preview instrument meow_additive --note E5
```

```bash
python3 -m ohrinator_wrapper preview instrument "MT70 Chorus" --note C4 --velocity 3
```

```bash
python3 -m ohrinator_wrapper preview sfx pop --pitch 7
```

```bash
python3 -m ohrinator_wrapper preview sfx regrow_chime --frequency 659.25
```

```bash
python3 -m ohrinator_wrapper preview drum kick --style rock
```

`play` and `preview` first render a stereo WAV and then play it
(no real-time synthesis). By default the WAV lands in the
`generated/` folder in the project folder (next to `README.md`/`examples/`, created
as needed), with a descriptive name and timestamp, e.g.
`generated/proof_song_20261219-100501.wav` or
`generated/preview_meow_additive_E5_20261219-100501.wav`, and is
kept; the path is in the output. Options:
`--keep-wav path.wav` puts the file at a fixed path,
`--generated-dir folder` changes the folder (or environment variable
`OHRINATOR_GENERATED_DIR`), `--no-wait` returns immediately – whether
playback continues after the program ends depends on the environment
(desktop player/intent: yes, Pydroid MediaPlayer: possibly not). If
`generated/` is not writable, the WAV goes to the temp directory
and the output says so. Backend order: Android MediaPlayer
via `jnius`, then `androidhelper`, then Android intent via `am start`
(opens a player app, the route for the Pydroid terminal), then
desktop players (`ffplay`/`mpv`/`aplay`/`paplay`/`afplay`/
`termux-media-player`). If no backend is found, an
error message lists all routes tried, and the rendered WAV
stays in `generated/` (path is in the message).

Exit codes: `0` ok, `2` validation error, `1` file/IO/
playback error.
`validate` renders nothing and reports all errors at once, with paths:

```
Error: tracks[1].events[3].note: unknown note 'H2' (name like C4/F#3/Bb2 or MIDI 0-127)
Error: tracks[0].instrument: unknown instrument 'didgeridoo' (IDs/labels see catalog)
```

There are **no silent fallbacks**: unknown keys, instruments,
drums, styles or notes are errors. Only the documented defaults
(`seed`, `style`, `gain`, `pan`, `velocity`, `beats`) apply.

## Song format (quick reference)

```yaml
title: My Song
bpm: 112          # 30–300
seed: 42          # drum RNG, same seed = same sound
sections:         # optional readable structure (metadata only)
  - {name: Intro, start_bar: 1, bars: 4}
  - {name: Main, start_bar: 5, bars: 8}
tracks:
  - name: Rhodes
    type: instrument
    instrument: rhodes        # ID or label from the catalog
    gain: 0.8                 # 0–2, default 1
    pan: -0.25                # -1 left … +1 right, default 0
    events:
      - {beat: 0, chord: [A3, C4, E4], beats: 3.8, velocity: 2}
      - {beat: 4, note: E5, beats: 1.5, velocity: 3}   # velocity 1–3
  - name: Drums
    type: drums
    style: rock               # pop/rock/jazz/bossanova/techno/ek001
    gain: 0.9
    steps_per_beat: 4         # 1/2/3/4/6/8, default 4
    repeat: 12                # pattern repetitions, default 1
    pattern:                  # x=0.9, X=1.2, o=0.45, ./- = rest
      kick:  "x.....x.x......."
      snare: "....x.......x..."
      hat:   "x.x.x.x.x.x.x.xX"
    events:                   # single hits in addition to the pattern
      - {beat: 0, drum: crash, velocity: 0.9}
      - {beat: 31.5, drum: hat, velocity: 1.0, open: true}
      - {beat: 46, drum: tom, velocity: 1.0, pitch: high}
      - {beat: 47.5, drum: snare, velocity: 0.5, ghost: true}
  - name: SFX
    type: sfx
    gain: 0.9
    events:
      - {beat: 0, sfx: collect_blip}
      - {beat: 4, sfx: pop, pitch: 7}     # +7 semitones, shorter
      - {beat: 8, sfx: pop, pitch: -12}   # one octave lower, twice as long
      - {beat: 12, sfx: regrow_chime, frequency: 659.25, pitch: 0.5}
      - {beat: 32, sfx: fanfare}          # root (MIDI) optional, default 53
```

- `sections` (optional): readable structure list with `name`,
  `start_bar` (1-based) and `bars`, fixed 4 beats per bar.
  Metadata only – no sound change, old songs without it stay
  valid. Sorted by `start_bar`, no overlaps, not beyond the
  song's last bar (final partial bar counts as a full bar);
  gaps between sections are warnings, not errors. The render
  report lists sections with start beat and start time.
- Notes: name (`C4`, `F#3`, `Bb2`) or MIDI number 0–127; `chord` is
  a list of at least 2 notes. Exactly one of `note`/`chord`.
- Drum velocity is a number >0 up to 1.5. `open` only works on `hat`,
  `ghost` only on `snare`, `pitch` (`high`/`mid`/`low`) only on `tom` –
  exactly as the engine provides it. That makes **11 percussive voices
  per style** (kick, snare, rim, cowbell, clap, closed hat, open hat,
  tom high/mid/low, crash, plus ghost snare as articulation) behind
  8 drum IDs; pattern rows exist for all 8 IDs, variant voices are
  individual events. Use the full kit, not just kick/snare/hat.
- Pattern lines must be the same length; in the canonical JSON form
  they are expanded into explicit events (`"source": "pattern"`).
- Style `ek001` only has kick, snare, closed hat and cowbell;
  everything else is silent there and produces a warning (not an error).
- `meow_additive` (Additive Meow) is a normal instrument:
  note = pitch, velocity 1–3, deterministic, gain-calibrated.
- SFX tracks (`type: sfx`): events with `beat`, `sfx` (ID from the
  catalog), optional `gain` and `pitch` per event and parameters depending
  on the SFX – `frequency` is required for
  `tone`/`bass_fart`/`regrow_chime`, `duration` (seconds) works for
  all except `fanfare`, `root` only for `fanfare`.
  Wrong/missing parameters are validation errors with paths.
  Noise SFX (pop, explosion_puff, super_launch, fanfare) are
  deterministic via the song seed.
- SFX `pitch`: semitone steps as a number (floats too, e.g. `7`,
  `-5`, `0.5`), range −24 to +24, default 0, works for all
  14 SFX, relative to the in-game sound (`pitch: 0` = in-game sound,
  one octave below the raw generator sequence; `pitch: 12` =
  raw sequence). Implemented as resampling
  (playback speed): `pitch: 12` = one octave higher **and
  half as long**, `pitch: -12` = one octave lower **and twice
  as long** – so duration always scales with it. Where an SFX already
  has `frequency`/`root`, `pitch` additionally applies multiplicatively
  on top.

The renderer mixes stereo with gain/pan per track, caches notes,
normalizes to peak ≤ 0.98 when needed (factor is in the report) and
writes 16-bit WAV without scipy. The report contains duration, peak before/after
normalization, RMS, track/event counts, sections with start
beats/times and warnings.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

81 tests. Checks catalog counts (54/8/6/14), that the prompt-builder
structure templates and MANUAL.md catalog IDs stay in sync with `catalog.json`, that validation catches unknown
instruments/drums/SFX/notes/keys and wrong ranges, the `sections`
rules (sorted, no overlap, not beyond the song end, gaps warn,
no sound change, report start times),
a mini-song render (duration/peak), determinism with the same seed,
that every YAML under `examples/` (templates and the eight
full songs in `examples/songs/`) validates, that `render_all.py`
renders valid inbox YAMLs, reports broken ones without stopping,
skips unchanged songs and re-renders changed ones,
that all 6 new instruments and 14 SFX render audibly, that all four MT-70 instruments are in tune
(fundamental within ±50 cents), the
velocity curve takes effect on MT-70/Violin/Casio, SFX `pitch` scales
duration (+12 half, −12 double) and at 0 delivers the in-game sound
(one octave below the raw sequence, all 14 SFX),
`pitch: 99` is rejected, the cat renders bit-identically and
is gain-calibrated (RMS mean 0.085), that 53 of 54 instruments
sit at an RMS mean of 0.085 (reverse cymbal peak-set instead;
velocity-3 peak ≤ 0.72 for all), the package imports and renders even with
pygame blocked, and the playback backend
with fake players (backend selection jnius before pygame before intent before
desktop, pygame sound load/play/wait/stop, missing
pygame falls back to intent/desktop, intent command and
error evaluation, clear message without a backend including the No-JNIEnv and
pip-install-pygame hints, WAV stays in `generated/` with a descriptive
name, temp fallback when `generated/` is not writable,
`--keep-wav`, preview of instrument/SFX/drum not silent,
invalid IDs/parameters).

## Pydroid / Android

The target platform is Pydroid/Android first, PC later (same code,
desktop players as fallback). Required dependencies are only `numpy`
and `PyYAML` plus the standard library; the engines are included as
copies, there are no paths to original files. For
playback on the phone, `pygame` is added (optional, see below) –
without pygame the package still imports and renders, only
playback falls back to the next backends. Playback is
render-then-play: first the stereo WAV is rendered to `generated/`
in the project folder (that can take a few
seconds for long songs), then it is played. No
real-time synthesis, so no keyboard-latency questions – the
delay is the render time.

**Device test 2026-12-19:** Rendering works on the phone (numpy 2.4.4,
YAML ok, WAVs land in `generated/`). Playback via the
first routes did not work: `jnius` provides no JNIEnv either in the Pydroid terminal or
via the Run button (`No JNIEnv available in Terminal`),
`androidhelper` is missing, and `am start` failed at the activity service
(`Failure calling service activity: Failed transaction`). The
route on the phone is therefore **`pygame.mixer`** – Pydroid 3
supports pygame 2, and synthesis remains untouched by it,
pygame-free. But: `pygame.mixer.init()` fails in the Pydroid
terminal with the SDL_main error (`Application didn't initialize
properly ...`), because no SDL activity runs there. Pydroid
recognizes pygame scripts by the import and starts them via the Run button
in the SDL environment; `pydroid_play.py` therefore imports pygame
at the top of the script. So playback on the phone is via the Run button; in the
terminal it only renders to `generated/`. Backend order: jnius/MediaPlayer →
androidhelper → pygame.mixer → Android intent (`am`) →
desktop players.

### Phone test (kptnnss)

1. Copy `ohrinator-proof-slice.zip` to the phone and unpack it,
   e.g. to `Download/proof-slice/` (replace the old folder).
2. In Pydroid, open the terminal and change into the folder
   (adjust the path if needed):

   ```
   cd /storage/emulated/0/Download/proof-slice
   ```

3. Check the dependencies:

   ```
   python -c "import numpy, yaml; print(numpy.__version__)"
   ```

   If an import is missing:

   ```
   pip install numpy PyYAML
   ```

   (in Pydroid possibly via the Pip menu).
4. Check pygame:

   ```
   python -c "import pygame; print(pygame.version.ver)"
   ```

   If pygame is missing, install it:

   ```
   pip install pygame
   ```

   (in Pydroid possibly via the Pip menu).
5. Playback on the phone: open `pydroid_play.py` in Pydroid
   and run it via the **Run button** (plays
   `examples/proof_song.yaml` via pygame.mixer). For other
   songs/sounds, adjust the arguments at the top of the script or use the
   CLI commands below – they render in the terminal to
   `generated/` but do not play there (the SDL_main error is
   normal in the terminal):

   ```
   python -m ohrinator_wrapper preview instrument meow_additive --note E5
   ```

   ```
   python -m ohrinator_wrapper preview sfx pop --pitch 7
   ```

   ```
   python -m ohrinator_wrapper play examples/proof_song.yaml
   ```

   The output names the backend and WAV path; afterwards the files are
   in `generated/` in the project folder and are kept.
7. If there are errors, please report the **exact message** back, including
   the `tried:` lines (which backends failed why) and
   whether the WAV from `generated/` can be played manually. Also
   helpful: Is there sound, how long does it take until the first sound,
   does playback cut out?

## Open points

- Listening sample: the gain of the first listening sample sounded good. SFX listening comparison
  done: all 14 SFX played one octave lower in the game
  (kptnnss, 2026-12-19); the correction is built in
  (`pitch: 0` = in-game sound).
- Gain philosophy open: despite equal RMS (mean 0.085), Meow, PT-20
  and others still sound too loud to kptnnss (listening verdict
  2026-12-19). He is against aligning all instruments exactly to
  one level, especially since songs will still be mixed and
  mastered. How gains should be set instead is not decided yet;
  the current RMS calibration is a measured starting point, not
  the final word.
- Pydroid playback: device tests without a backend (jnius without JNIEnv in the
  terminal and via the Run button, `am start` failed at the activity service);
  the `generated/` folder works on the device.
  pygame.mixer backend built (optional, synthesis stays
  pygame-free); mixer init in the terminal fails with the SDL_main
  error, so playback is via `pydroid_play.py` and the
  Run button; confirmed working on kptnnss's phone 2026-12-19,
  first tone after about 8-10 seconds of rendering.
- Clarify the origin modules.
- MCP server and VS Code extension only if they are worth it.
