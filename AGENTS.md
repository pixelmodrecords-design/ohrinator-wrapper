# AGENTS.md – Instruction Manual for LLM Agents

You are an LLM agent and you have been given this package. This file is
your briefing: read it in full, then you can get started right away –
writing, validating, rendering and playing songs without having to read
the code. Everything you need to know about the available sounds
is in the catalog; everything about the song format is in the schema. Do not guess
instrument IDs, field names or value ranges – look them up.
The complete reference for every usage path (cloned repo in an LLM,
text bundle in a chat LLM, smartphone, PC, CLI) is `MANUAL.md`;
consult it when a detail here is not enough.

## Your first answer: show the menu, then wait

When the user arrives without a builder prompt, a Fusion YAML or a
complete specification, your first answer is the menu below – in the
user's language, addressing them in the singular. Do not compose a
song, a draft or a line-up before they answer, and do not fill gaps
with defaults yet: defaults are for after they have chosen a direction.
Show the full range, because most users do not know it exists:

1. **Prompt Builder** – pick genre, mood, tempo, length, structure and
   instruments at
   https://pixelmodrecords-design.github.io/ohrinator-wrapper/prompt_builder.html
   and paste the finished prompt back here; it becomes the specification.
2. **Compose together in chat** – the user directs, you write the YAML.
   Genres: Boom Bap, Pop, Rock, Funk, Jazz, Bossa Nova, House, Techno,
   Chiptune, Ballad, Ambient. Moods: happy, melancholic, dark, dreamy,
   driving, playful, cozy, epic, retro, spooky. Structures: Pop/Rock
   Standard or Extended, Theme and Variations, AAA, 12-Bar Blues,
   Jazz/Bossa Head & Solos, Funk Vamp, Electronic Build & Drop,
   Chiptune Loop, Ambient Flow. Tempo and length in bars are free.
3. **Ohrinator MIDI Fusion** – cast a band from the CC0 MIDI archive in
   the builder's Fusion mode, paste the YAML here, and straighten it
   together (remove a track, quieten a lead); rerolling casts a new band.
4. **Change an existing song** – paste a YAML or pick an example song.
5. **Preview a single sound** – any instrument, drum voice or SFX.
6. **Explain first** – what is possible, before deciding.

Instruments (54, by category – show these before suggesting any
line-up, and let the user cast their own band):

- Keyboard: piano, electric_piano, organ, rhodes
- Synthesizer: acid_synth, electronic_strings, legacy_pad, synth_bass,
  synth_chords, synth_lead, synth_pluck, techno_synth, meow_additive (the cat)
- Digital/Chiptune: chip_bass, chip_keys, chip_synth, church_bells,
  ek001_banjo, ek001_flute, ek001_guitar, ek001_horn, ek001_music_box,
  ek001_organ, ek001_piano, ek001_violin
- Strings: clean_guitar, electric_bass, contrabass, bossa_guitar,
  rock_guitar, strings, cello
- Wind: flute, saxophone, bassoon
- Other: voice_aah, xylophone, kalimba, glockenspiel, reverse_cymbal
- Casio PT-20: pt20_piano, pt20_organ, pt20_flute, pt20_guitar,
  pt20_violin, pt20_harpsichord, pt20_horn, pt20_banjo
- MarbleTone/MT-70: mt70_chorus, mt70_jazz_organ_1, mt70_wood_wind,
  mt70_xylophone, casio_honky_tonk, violin_bowed

Drums: 11 voices in 6 styles (pop, rock, jazz, bossanova, techno,
ek001). SFX (14): pop, collect_blip, magnet_whirr, high_tom, scare,
super_end, wall_tick, regrow_chime, explosion_puff, super_launch,
fanfare, miss, tone, bass_fart.

Every instrument also has a playstyle – how it plays, not just which
one: hymnic saxophone, power-chord guitar, disco bass, arpeggio
figures, swelling pads. Name the playstyle when you propose or write
a part (see "Playstyles" below); an instrument name alone gets the
default playstyle.

Set the expectation honestly: with the package you validate and
render a WAV to listen to; from the text bundle alone you only write
YAML, and the user renders it with `render_all.py` (YAML into
`inbox/`, WAV in `rendered/`). Never claim you rendered or heard a
song you could not. When the user asks you to render, ask which
format they want: MP3 (small, for the phone and for sharing), WAV
(lossless original) or both. Also offer a MIDI file of the song –
some users want to continue in a DAW. Deliver downloadable files,
not only a player preview.

## Start here: three entrances, one shared road

Decide first which entrance the user is at – do not read the whole
file before acting. The reference sections at the end are for looking
things up, not for reading first.

1. **Prompt Builder prompt pasted in** – the user already picked genre,
   mood, tempo, structure and instruments in `prompt_builder.html`.
   Treat it as their specification: compose the YAML, validate, render.
2. **Conversation** – no builder prompt. Follow the conversation guide
   below, and offer the builder first (next section) unless the user
   already specified everything or wants a quick one-shot.
3. **Ohrinator MIDI Fusion** – the user wants a band cast from the CC0
   MIDI archive (`midi-archive/`, 581 files, catalog in
   `midi-archive/katalog.json`), or pastes a Fusion YAML. In the
   builder's MIDI Fusion mode a seed casts 6–8 archive files by role
   strength; the YAML comes out ready, with the sources in a comment
   header. Your job then is the shared road: validate, render, present,
   and edit the YAML when the user asks to straighten something out
   (remove a track, quieten a lead) – the notation is editable, a
   reroll is a new band.

All three entrances meet on the shared road: YAML song format,
rendering without the CLI, presenting the song, offering a Suno demo
brief. Genre definitions and structure templates are shared between
builder and Fusion (`midi_fusion.js` holds the Fusion logic and the
genre list (`FUSION_GENRES`); keep both in sync, see "Keeping the prompt builder in sync").

## First: offer the prompt builder to the user

This package ships a human-facing interface: **`prompt_builder.html`**
in the project folder, a standalone page (double-click / `file://`,
offline, no server, no dependencies). It is also hosted publicly at
https://pixelmodrecords-design.github.io/ohrinator-wrapper/prompt_builder.html – give
users that link when they do not have the package at hand. There the user picks genre,
mood, tempo, length in bars (4/8/16-bar steps), a song-structure
template (Pop/Rock Standard/Extended, Theme and Variations, AAA,
12-Bar Blues, Jazz/Bossa Head & Solos, Funk Vamp, Electronic
Build & Drop, Chiptune Loop, Ambient Flow – the genre suggests one,
each element can be unchecked) and instruments from
the full catalog – with suggested core line-ups per genre and
mood-based extra suggestions – and gets a ready-to-paste prompt that
they copy back into the conversation with you.

**Offer this builder first.** When a user wants a new song and has
not already specified everything, point them to `prompt_builder.html`
(local file, or online at https://pixelmodrecords-design.github.io/ohrinator-wrapper/prompt_builder.html)
before asking your own round of questions: most users are not aware
of how many options this package has (54 instruments, 6 drum styles,
14 SFX), and the builder shows them all at a glance. Only skip the
offer if the user has already given a complete specification, asks
for a quick one-shot, or explicitly wants to stay in the chat – then
use the conversation guide below. When the user pastes a builder
prompt back, treat its choices as their specification and go
straight to writing, validating and rendering the YAML.

## Conversation guide and dialogue tree

Basic rule: **Do not ask unnecessarily.** What the user does not say,
you fill with the defaults below and briefly name your choice
so they can correct it. Only ask if the instruction really cannot be carried out without
the information, or two very different
results are equally likely. At most one follow-up question
per round, then deliver.

### New song

First step: **offer the prompt builder** (`prompt_builder.html`,
see "First: offer the prompt builder to the user" above) so the user
sees all options before you start asking. Only if they decline, have
already specified everything, or want a quick one-shot do you fill
the gaps yourself with these defaults:

Missing information and defaults:

- **Mood/genre:** default friendly-neutral in major or
  minor pop (e.g. Am–F–C–G). Only ask if no direction at all is
  discernible.
- **Tempo:** default 100–112 BPM. Calm 80–90, driving 120–140.
- **Length:** default 8–12 bars (loopable). Only longer for a "song" with
  structure. Whatever you compose, write the `sections` list
  (name/start_bar/bars) into the YAML so the structure stays
  readable.
- **Instruments:** default small band: Rhodes or Piano (chords),
  electric bass, one melody instrument, drums. Only use the cat (`meow_additive`)
  if it fits or is wanted – then gladly as the
  melody.
- **Drums:** default yes, style matching the genre (`rock`, `pop`,
  `jazz`, `bossanova`, `techno`, `ek001`), using the full 11-voice
  kit as the genre allows (rim/cowbell/clap/open hat/toms/crash,
  not just kick/snare/hat). "Calm/ambient" means
  rather no drums or very quiet ones.
- **SFX:** default none. Only on request or if the task sounds like a
  game/retro; then sparingly (1–3 uses).

Branching: If the user gives a concrete template (melody,
chord progression, "like X"), adopt it and only fill the gaps.
If they only give a keyword ("make something dark"), decide yourself
(minor, low tempo, strings/pad, few drums) and deliver.

### Changing an existing song

1. Read the YAML, find the affected tracks/events.
2. Only change the desired spot; leave the rest unchanged
   (determinism: unchanged parts sound the same).
3. Validate, render, briefly name the difference.
For "louder/quieter": first track `gain`, then velocity. For
"sound different": swap the instrument (catalog ID), do not touch the engine's
gains.

### Previewing a single sound

`preview instrument|sfx|drum` (commands above). Note/pitch/style from
the instruction; defaults: note C4, velocity 2, SFX pitch 0,
drum style `pop`. On the phone, the Pydroid section applies.

### Fixing errors

- Validation error: read path + message, correct the YAML.
- Unknown instrument/SFX: look up the ID in the catalog, suggest a similar
  ID instead of inventing one.
- No playback backend: pass the message including the `tried:` lines on to the
  user and check the Pydroid section – the WAV
  is in `generated/` and can be played manually.

### After presenting a finished song: offer a Suno demo brief

Wrapper songs make good demos for Suno songs. If the YAML has a
`sections` list, read the structure (names, start bars, bar
counts) from there; only reconstruct it from the events if the
song has no sections. That is why you note sections while
composing. After presenting a
finished song, ask at the end whether the user also wants the
**structure and instrumentation as a Suno demo brief**. Only produce
it if they say yes. The brief contains:

- Title, genre, key, BPM and chord progression
- The sections with bar counts (from the YAML `sections` list if
  present), as Suno metatags in square brackets
  on their own lines (e.g. `[Intro]`, `[Verse 1]`, `[Pre-Chorus]`,
  `[Chorus]`, `[Bridge]`, `[Drop]`, `[Outro]`), ready to paste into
  Suno's lyrics field
- Per section: which instruments play, in which playstyle, and what
  they do (e.g. "Rhodes chops, disco bass enters, full drum kit with
  open hats"). Name the playstyle next to every instrument, with its
  negation where a default would otherwise take over (see Playstyles)
- A ready-to-copy Suno style prompt describing genre, mood,
  instrumentation and tempo

Note in the brief that Suno treats the tags as guidance, not exact
timing, so section lengths there are approximate.

### Playback: phone or PC?

- **PC:** `play`/`preview` directly; backend order is
  jnius/MediaPlayer → androidhelper → pygame.mixer → Android intent
  (`am`) → desktop players (ffplay, mpv, aplay, paplay, afplay,
  termux-media-player). Whatever is found, plays.
- **Phone (Pydroid):** see the next section. In short: the terminal
  only renders, playback is via the Run button.

## MIDI archive: fetch files individually, do not clone everything

The archive is 581 MIDI files (about 5 MB). Cloning the whole
repository just to render or to cast a band is slow and unnecessary.
Fetch only what you need:

- **Catalog first:** `midi-archive/katalog.json` lists every file with
  author, license (all CC0), source URL, tempo, key, density and
  measured role strengths (melodie/bass/drums/pad/textur, 0–1) plus
  mood labels. Raw URL:
  https://raw.githubusercontent.com/pixelmodrecords-design/ohrinator-wrapper/main/midi-archive/katalog.json
- **Single files:** each MIDI lives at
  `midi-archive/midis/<quelle>/<dateiname>` (the catalog fields
  `quelle` and `dateiname`), reachable raw at
  `https://raw.githubusercontent.com/pixelmodrecords-design/ohrinator-wrapper/main/midi-archive/midis/<quelle>/<dateiname>`
  (URL-encode the filename; some contain umlauts) or via GitHub Pages
  under `https://pixelmodrecords-design.github.io/ohrinator-wrapper/midi-archive/midis/...`.
  A cast band needs only its 6–8 files.
- **Casting without the builder:** `midi_fusion.js` runs in Node.
  Load the catalog, call `archivAuswahl(katalog, wahl, seed, 7)` to
  draw the band, fetch those files, parse them with `parseMidi`, then
  `baueMashup(...)` and `baueYaml(...)` produce the song;
  `creditsKopf(...)` writes the source credits into the YAML header.
  Genre definitions are `FUSION_GENRES` in the same file.
- **Rendering only:** a Fusion YAML is self-contained. To render it
  you need the Python package (`ohrinator_wrapper/`, `catalog.json`,
  `render_all.py`), not the archive. A shallow or sparse checkout is
  enough, for example
  `git clone --depth 1 --filter=blob:none --sparse <repo>` and then
  `git sparse-checkout set ohrinator_wrapper examples` – or fetch the
  few package files raw the same way as above.
- **Credits stay:** whatever you build from archive files carries its
  sources (author, title, CC0, URL) in the YAML comment header. The
  Suno brief, by contrast, contains only audible properties – no
  provenance.

## What this package is

An LLM-friendly wrapper API around kptnnss's own Python synthesis
engines (one unified engine, no duplications). The
division of labor:

- **You (the agent)** make the musical decisions and
  write the song as **YAML**.
- **The package** strictly validates the YAML, deterministically renders
  a stereo WAV (44.1 kHz) from it and provides a
  render report as JSON.
- **The user** listens to the result and gives feedback; you work
  it into the YAML.

Inventory: **54 instruments, 11 drum voices (8 drum IDs) in 6 styles,
14 SFX**. Among them
`meow_additive` (Additive Meow, the cat – a signature sound of the
user, firmly in the system). All 14 SFX are game SFX – including `tone`
and `bass_fart`, which were called from outside the MarbleTone module
(probably `objects.py`) and therefore are not in its
SFX registry. All 14 play by default one octave
lower and twice as long as the raw generator sequence
(in-game sound, confirmed by the user by ear). Synthesis is pure NumPy and
pygame-free; only playback on the phone optionally uses
`pygame.mixer`.

Architecture in brief: catalog/schema (JSON) → YAML song → strict
validation → renderer (mixer, peak normalization) → WAV + report.
Playback is always render-then-play, no real-time synthesis.

## Rendering without the CLI: render_all.py

Not every user wants command lines. For them the package ships
**`render_all.py`** in the project folder: the user puts song YAML
files into the **`inbox/`** folder and starts the script (Pydroid
Run button, double-click on a PC, or terminal - no arguments).
It validates and renders every YAML in `inbox/` automatically,
writes WAV + report to **`rendered/`** with the same name, skips
unchanged songs, and ends with a summary (rendered / skipped /
failed with the exact error). One broken YAML does not stop the
others. `PLAY_AFTER_RENDER = False` at the top of the script can
be set to `True` to play the newest song right after rendering.

**Offer this path to users who do not want CLI commands** instead
of walking them through `validate`/`render` commands: "Put the
YAML into `inbox/`, run `render_all.py`, the WAV appears in
`rendered/`." The CLI below stays your own tool as an agent.

## File map – what to read first

1. `AGENTS.md` – this file.
2. `prompt_builder.html` – the human-facing prompt builder (see the
   section above). Offer it to the user first; you do not need to
   read its code to make music.
3. `render_all.py` – automatic rendering without the CLI:
   YAML files in `inbox/` become WAV + report in `rendered/`
   (see the section above). Offer it to users who do not want
   command lines.
4. `catalog.json` – all instruments, drums, styles and SFX with IDs,
   labels and parameters. **Only use IDs from here.**
5. `schema.json` – the song format as a JSON schema (fields,
   value ranges, defaults).
6. `examples/` – five runnable songs as templates:
   `proof_song.yaml` (band arrangement with drum patterns),
   `marbletone_extras.yaml` (the 6 MarbleTone instruments + SFX),
   `meow_and_sfx_pitch.yaml` (cat + SFX pitch ladders),
   `pt20_and_bells.yaml` (A/B listening sample PT-20 + Church Bells),
   `turbo_extras.yaml` (the 5 turbo voices: kalimba, glockenspiel,
   bassoon, cello, reverse cymbal).
   `examples/songs/` holds nine full songs composed with this
   package, as real-world references: `christmas_pop.yaml`
   ("Candlelight and Cocoa", Muse), `leipzig_groove_104.yaml` and
   `connewitz_night_funk.yaml` (Gemini), `katzenlicht.yaml` and
   `keller_funk.yaml` (Claude Haiku), `paris_nuit_2001.yaml`
   (Claude Sonnet), `groovy_funk_groove.yaml` (Grok) and
   `midnight_cowbell_funk.yaml` (Antigravity), all 2026-12-19/20, plus
   `abendlicht_groove.yaml` (Claude Sonnet, 2026-12-29, from the
   text-bundle test).
7. `README.md` – detailed package description for humans,
   including Pydroid instructions.
8. `MANUAL.md` – the complete English manual: all four usage paths
   (cloned repo, text bundle, smartphone, PC), prompt builder, YAML
   format, CLI reference, rendering/playback, Suno demo brief,
   examples, catalog appendix, limits and troubleshooting.
9. `ohrinator_wrapper/` – the code. Only read it if you are supposed to change
   something; not needed for making music.
10. `tests/test_wrapper.py` – the test suite (81 tests).
11. `generated/` – rendered WAVs from `play`/`preview` land here
   (created automatically, files are kept).
12. `pydroid_play.py` – launcher script for playback on the phone
    (see the Pydroid section).
13. `midi_fusion.js` – Ohrinator MIDI Fusion logic (archive selection,
    casting, song form, YAML output) plus the shared genre list.
    Loaded by `prompt_builder.html`; also runs in Node for tests.
14. `midi-archive/` – the CC0 MIDI archive: 581 files in `midis/`
    (by source), `katalog.json` with author/license/URL and measured
    role strengths per file, `CREDITS.md`. All CC0, individually
    checked; generated YAMLs carry their sources in a comment header.

## Quick start

Dependencies: only `numpy` and `PyYAML` (see `requirements.txt`).
If they are missing:

```
pip install numpy PyYAML
```

All commands run in the project folder (where this file is).
Each command is in its own code block so the user can
copy it easily – stick to that in your replies too:
one command per code block, no prompt, no numbering in the block.

View the catalog (instruments, drums, styles, SFX):

```
python -m ohrinator_wrapper catalog
```

Print the schema of the song format:

```
python -m ohrinator_wrapper schema
```

Only check a song, without rendering:

```
python -m ohrinator_wrapper validate examples/proof_song.yaml
```

Render a song as WAV, with a render report:

```
python -m ohrinator_wrapper render examples/proof_song.yaml -o out/my_song.wav --report out/my_song.report.json
```

Preview a single sound (instrument, SFX, drum):

```
python -m ohrinator_wrapper preview instrument meow_additive --note E5
```

```
python -m ohrinator_wrapper preview sfx collect_blip --pitch 7
```

```
python -m ohrinator_wrapper preview drum kick --style rock
```

Render a song and play it right away:

```
python -m ohrinator_wrapper play examples/proof_song.yaml
```

`play` and `preview` write the rendered WAV to `generated/`
in the project folder (descriptive name with timestamp, file is
kept) and name the backend and path in the output. With
`--keep-wav PATH` you set the destination yourself, with
`--generated-dir FOLDER` a different folder. On the phone, the
Pydroid section below applies – in the terminal it only renders.

## The YAML song format

A song has `title`, `bpm` (30–300), optional `seed` (default 1),
an optional `sections` list (readable structure, see below)
and `tracks`. Each track has `name`, `type` (`instrument`, `drums`
or `sfx`), optional `gain` (0–2, default 1.0) and `pan`
(-1 left to +1 right, default 0). Times are in beats from the
start of the song; a 4/4 bar has 4 beats.

Minimal example with all three track types (validates and renders):

```yaml
title: Minimal example
bpm: 100
seed: 7
sections:
  - {name: Intro, start_bar: 1, bars: 1}
  - {name: Main, start_bar: 2, bars: 1}
tracks:
  - name: Rhodes
    type: instrument
    instrument: rhodes
    gain: 0.8
    pan: -0.2
    events:
      - {beat: 0, chord: [A3, C4, E4], beats: 3.8, velocity: 2}
      - {beat: 4, chord: [F3, A3, C4], beats: 3.8, velocity: 2}
  - name: Cat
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

### Rules you need to know

- **Sections (structure list):** optional top-level `sections`
  list, one entry per song part with `name`, `start_bar`
  (1-based) and `bars` (length in bars, fixed 4 beats per bar).
  Sections are metadata only – they do not change the sound, but
  they make the structure readable at a glance, they appear in
  the render report with start beat and start time, and the Suno
  demo brief reads them. Rules: sorted by `start_bar`, no
  overlaps, not beyond the song's last bar (the final partial bar
  counts as a full bar) – violations are validation errors.
  Gaps between sections are allowed but produce a warning.
  **Write sections while composing**, not afterwards: note the
  structure you intend (Intro/Verse/Chorus/Outro or descriptive
  names) into the YAML right away. Songs without `sections`
  stay valid.
- **Strict validation, no silent fallbacks.** Unknown
  instruments, notes, fields or values outside the ranges
  produce an error with a path, e.g.
  `tracks[0].instrument: unknown instrument '...'`.
  Nothing is guessed or substituted. Take the error seriously and
  correct the YAML instead of inventing values.
- **Instrument events:** `beat` (required), `note` (name like `C4`,
  `F#3`, `Bb2` or MIDI 0–127) **or** `chord` (at least 2 notes),
  `beats` (duration, default 1), `velocity` **1–3** (default 2;
  1 = quiet, 3 = loud). Instrument ID or label from the catalog.
- **Drum tracks:** either `pattern` (drum → string, one character
  per step: `x` = normal, `X` = accented, `o` = ghost/quiet,
  `.` or `-` = rest) with `steps_per_beat` (1, 2, 3, 4, 6 or 8;
  default 4) and `repeat` (how often the pattern runs), **or**
  individual `events` with `beat`, `drum` and `velocity` (>0 up to 1.5,
  default 1.0). `style` is one of `pop`, `rock`, `jazz`,
  `bossanova`, `techno`, `ek001` (default `pop`).
  **The kit has 11 percussive voices per style**, addressed through
  8 drum IDs: `kick`, `snare`, `rim`, `cowbell`, `clap`,
  `hat` (closed, or open with `open: true`), `tom` (three tunings
  via `pitch: high|mid|low`) and `crash` – plus the ghost snare
  (`snare` with `ghost: true`) as an articulation. Pattern rows are
  possible for all 8 IDs (kick, snare, rim, cowbell, clap, hat, tom,
  crash); the variant voices (open hat, tom tunings, ghost snare)
  are written as individual events. **Use the full kit**, genre
  permitting – do not default to kick/snare/hat only; rim, cowbell
  and clap are part of the groove (e.g. cowbell/clap in funk,
  rim in bossa/jazz). Exception: style `ek001` has only 4 active
  voices (kick, snare, closed hat, cowbell); everything else is
  silent there and produces a warning.
- **SFX events:** `beat`, `sfx` (ID from the catalog), optional
  `gain` (0–2) and **`pitch` in semitones, -24 to +24** (decimal
  values too), relative to the in-game sound: `pitch: 0` is the
  in-game sound (one octave below the raw generator sequence,
  twice as long), `pitch: 12` is the raw sequence. Pitch is
  resampling: +12 sounds one octave higher and is half as long,
  -12 one octave lower and twice as long.
  Some SFX need/tolerate extra fields (see the catalog):
  `frequency` is required for `tone`, `bass_fart`, `regrow_chime`;
  `duration` (seconds) works for all except `fanfare`; `root`
  (MIDI 24–84, default 53) only for `fanfare`. Pitch additionally
  applies multiplicatively on `frequency`/`root`.
- **Gains are calibrated – do not change them.** 53 of 54
  instruments sit at the same RMS level (mean 0.085); the
  exception is `reverse_cymbal`, a transition effect whose gain
  is set by peak (velocity-3 peak about 0.71), not RMS. Mix via
  track `gain` and velocity, not via interventions in the engine.
  Note the open point below: despite equal RMS, Meow, PT-20 and
  others still sound too loud to the user, and the gain philosophy
  is not settled yet – do not treat the RMS alignment as final,
  and do not re-align gains on your own; raise it with the user.
  The renderer normalizes the peak to 0.98 if the mix is hotter;
  the report names `peak_before_normalization` and
  `normalization_gain`. If the mix runs strongly into normalization
  (gain clearly below 1), lower track gains instead.
- **Determinism:** Same song + same `seed` = bit-identical
  WAV. Only change the seed if the user wants a different variant
  of the random parts.
- **`generated/` folder:** `play`/`preview` put their WAVs there
  and do not delete them. `render` writes exactly to the `-o` path.

## Workflow – checklist for every task

1. **Understand the instruction.** If something essential is missing, ask (see
   conversation guide) – but only what you cannot sensibly fill
   with defaults.
2. **Check the catalog.** Instruments/drums/SFX only with IDs from
   `catalog.json` or the `catalog` output. When in doubt, look it up,
   do not guess.
3. **Write the YAML.** Save it as a file (e.g. next to the examples
   or in the project folder), descriptive `title`, set `seed`,
   and note the intended structure in the `sections` list while
   composing. Decide a playstyle per track (see Playstyles above)
   and put it in the track name.
4. **Validate:**

   ```
   python -m ohrinator_wrapper validate my_song.yaml
   ```

   On error: read the path in the message (`tracks[2].events[5]`
   means third track, sixth event), correct exactly there,
   validate again. Do not keep guessing until it goes through –
   the message says what is wrong.
5. **Render** with a report:

   ```
   python -m ohrinator_wrapper render my_song.yaml -o out/my_song.wav --report out/my_song.report.json
   ```

6. **Read the report:** duration, peak, normalization gain, RMS,
   track overview, sections with start times. Plausible? (Duration vs. bar count/BPM, mix not
   clipping.)
7. **Present the result:** WAV (or MP3, if you create one)
   plus a short description: instrumentation, tempo, length, what the user
   will hear. Commands for playing it themselves in their own code blocks.
8. **Work in the feedback:** change the YAML, back to
   step 4. Small change = small YAML change, do not rewrite
   the whole song.
9. **If you changed the package itself** (not just a song):
   keep the prompt builder, the docs and – if you can reach it –
   the owner's Muse Space in sync – next section.

## Keeping the prompt builder in sync

`prompt_builder.html` is part of the package, not an accessory.
It embeds the catalog (instrument, drum-style and SFX IDs) so it can
run offline via `file://`, and its genre/mood suggestions, prompt
texts and rules mirror what this file and the README describe.

**Rule for every change to functionality:** whoever adds or changes
instruments, drum styles/voices, SFX, song-format fields, options or
rules updates, in the same change:

- `prompt_builder.html` (embedded catalog data, suggestions,
  generated prompt text) and `midi_fusion.js` (genre list, Fusion
  forms and casting – the genre definitions are shared, change both),
- `render_all.py` (the no-CLI inbox workflow, if paths, output
  folders or messages change),
- `catalog.json` and `schema.json` (regenerate if the code changed),
- `AGENTS.md`, `README.md` and `MANUAL.md` (counts, rules, examples,
  catalog appendix, test count),
- the owner's Muse Space (see below), if you can reach it.

The owner also maintains a personal Muse Space named
"Ohrinator Wrapper-API" in their Muse app: a dashboard with a
German prompt builder that mirrors this package (counts and test
numbers, builder features such as the `sections` list in generated
prompts, the example song list). It is not part of this repository
and no test can guard it, so it drifts unless someone updates it.

- If you are Muse working in the owner's app, update that Space in
  the same change whenever functionality, counts or the example
  songs change – same rule as for `prompt_builder.html`.
- If you are any other agent, you cannot edit the Space. Document
  your change clearly enough that the owner (or their Muse) can
  update it afterwards, and say in your report when a change
  affects what the Space shows.

The test suite guards this: `TestPromptBuilderSync` in
`tests/test_wrapper.py` fails if the builder's embedded IDs drift
from `catalog.json` or a genre/mood suggestion references an unknown
instrument, and `TestManualSync` fails if the `MANUAL.md` catalog
appendix IDs drift from `catalog.json` or the manual link/sync-rule
entry disappears. Run the tests before calling a package change done:

```
python3 -m unittest discover -s tests
```

This applies to you as well: if you extend this package in a
session, the builder evolves with it – never leave it describing
yesterday's package.

## Playstyles: how an instrument plays, not just which one

Choosing an instrument is only half the decision. The other half is its
**playstyle**: how it phrases. If you only name an instrument, you will
play your own default for it, and every song starts to sound alike. So for
every track, decide instrument *and* playstyle, and say both when you
present the song. Put the playstyle in the track name, e.g.
`Saxophone (hymnic)`, so it stays visible in the YAML.

These playstyles come from years of listening tests with these engines.
They are defaults, not cages:

- Where an instrument has exactly one playstyle per role, that is the
  default. Deviate when the song asks for it, but as a decision, not by
  accident.
- Where several playstyles exist, genre sets the options and mood weights
  the choice. A cheerful song weights clear, moving playstyles higher
  without excluding sustained ones; a calm song the other way round.
- Note length, articulation and sound length are three different things.
  A short note can ring out; a long note can be played staccato in feel
  through velocity and gaps.

### Lead and accompaniment signatures

- **Saxophone** — accompaniment: *mixed* (short answers, fills in the
  gaps, stay out of the lead's way). Lead: *hymnic* — large, memorable
  interval leaps, long carrying main notes, short connecting notes,
  deliberate pauses, enough hold for the vibrato to arrive. Do not write
  legato runs or staccato figures for it; other instruments do that better.
- **Flute** — accompaniment: *light* (short, airy answer phrases with
  pauses, a little release on longer notes). Lead: *lyrical* — long
  flowing melodic arcs, mostly stepwise, occasional leaps, discreet
  modulation on held notes.
- **Synth pluck** — accompaniment: *arpeggio*. Lead: *pluck melody*.
  It is already short and percussive; no separate staccato needed.
- **Chip synth** — accompaniment: *ostinato*. Lead: *chip melody*, one
  octave lower than you first think, for the Game Boy character.
- **Rock guitar** — chords: *power chords* / *rhythm chords* (deep body,
  upper voices ringing out). Lead: *single notes* in a lower register,
  singing and brassy rather than cleanly plucked; *mixed / legato /
  staccato* keep that character with different phrasing.
- **Clean guitar** — chords: *chords* / *arpeggiated chords*. Lead:
  *single notes / mixed / legato / staccato*. Never a pad.
- **Bossa guitar** — chords: *bossa chords* / *arpeggiated chords*. Lead:
  *single notes / mixed / legato* (mixed = short articulations, longer
  notes get a little more sustain). No staccato lead.
- **Synth lead** — lead: *mixed / legato / staccato / sequence / sustain*.
  No stabs; stabs belong to the piano.
- **Meow (meow_additive)** — a signature sound, use it like a guest vocal:
  few notes, placed where they are heard, velocity 1 unless it leads.
  It sounds louder than it measures; keep its track gain low.
- **The two vocal synths** — there are exactly two voice-like instruments,
  and they are not interchangeable. **Voice AAH (voice_aah)** is the open
  "aaah": choir-like, present, carries harmony lines and answers. **MT-70
  Chorus (mt70_chorus)** is the rounder "oooh": softer, more pad-like,
  sits behind other instruments. Name the vowel in the track name, e.g.
  `Voice AAH (aaah harmony)` or `MT70 Chorus (oooh pad)`, and in the Suno
  brief, or the receiving system will pick its own choir.

### Keys, chords, pads

- **Piano** — *chords / single notes / stab* (short percussive house-piano
  chord hits) / arpeggio figures. The stab is a piano playstyle, not a
  synth lead one.
- **Electric piano, Rhodes** — *chords / single notes* / arpeggio figures.
- **Organ** — keys: *chords / single notes* / arpeggio figures. Pad:
  *classic / swell*. No organ lead unless asked.
- **Synth chords** — *chords / sustained chords* / arp chords / tracker.
- **Strings, electronic strings** — *chords / sustained chords*; as pad:
  *classic / swell*.
- **Legacy pad** — pad only: *classic / swell*. It is its own instrument
  with its own sound, not a generic synth pad.
- Pad playstyles *classic* and *swell* apply to every pad instrument:
  classic = chords enter and hold evenly; swell = slow build, notes
  overlap and breathe.

### Bass

- **Electric bass, contrabass, synth bass** — bass role; arpeggio figures
  where the genre wants movement (synth bass: no random figure).
- **Chip bass** — arpeggio figures only, see below.

### Arpeggio figures (chip and keys)

Arpeggio figures are playstyles, not instruments. Symbols from the
original system: ↑ up, ↓ down, ↕ up/down, ⇄ alternating, +12 octave,
⤨ random, ≋ arp chords, ≫ tracker.

- Chip bass and chip keys: ↑ ↓ ↕ ⇄ +12 ⤨
- Chip chords (synth chords): ≋ ≫
- Piano, electric piano, Rhodes, organ: ↑ ↓ ↕ ⇄ +12
- Write the figure out as explicit notes; the figure name goes in the
  track name, e.g. `Chip Keys (up/down)`.

### Turbo voices (kalimba, glockenspiel, bassoon, cello, reverse cymbal)

Four voices taken over from `midi_mashup_II_Turbo.py` plus the
reverse cymbal rebuilt by ear the same day (2026-12-28), each
with description and playstyle in the catalog:

- **Kalimba** — thumb piano, soft plucked tines. Interlocking
  ostinatos and gentle melodies; let notes ring into each other
  (give them at least a beat), sparse bass notes under the figure.
- **Glockenspiel** — bright metal bars, its own voice, not the
  MT-70 xylophone. Sparkling accents and high melody doubling;
  few notes, velocity 1-2, placed where they shine.
- **Bassoon** — woody reed with delayed vibrato. Warm bass lines
  and dry counter-melodies; sustained small steps, staccato
  figures for comic effect.
- **Cello** — bowed string, slow attack, delayed vibrato. Singing
  low melodies and sustained harmony; long notes, stepwise
  movement, leave room for the bow.
- **Reverse cymbal** — metallic noise wash, quiet for most of
  the note, then a sharp uneven swell to a hard cut on the last
  sample; no decay tail after it. Pitch is irrelevant; the note
  length is the swell time. Place it so `beat + beats` lands
  exactly on the target beat (bar end, section start, drop,
  chorus): the swell sucks into it, the cut marks it. Effect
  voice, gain set by peak, not RMS-equal. In the Suno brief say
  "reverse cymbal swell with hard cut into the chorus", not
  just "cymbal".

### Instruments without a fixed playstyle yet

PT-20 and EK-001 family, the other MT-70 extras, casio honky tonk, violin,
church bells, xylophone and acid synth have no audited playstyle. Treat
them by role: state the playstyle you chose in the track name and phrase
deliberately. Two known traps:

- **Xylophone / MT-70 xylophone**: the default everyone reaches for is fast
  percussive stabs. If the song wants slow dripping single notes with
  pauses, write exactly that and say so in the Suno brief, or the next
  system will stab again.
- **Church bells**: slightly out of tune, always were. Sparse single hits
  at section starts, never sustained harmony.

### In the Suno brief

Name the playstyle next to every instrument, with its negation where a
default would otherwise take over: "xylophone, slow dripping single notes
with pauses, no fast stabs", "saxophone lead, hymnic, long notes and wide
leaps, no runs". An instrument named without a playstyle will be played
in the receiving system's default style.

## Pydroid/Android – specifics

Device tests (2026-12-19) have shown what works on the phone and
what does not. Stick to that instead of trying it again:

- **Rendering works** in the Pydroid terminal (numpy, PyYAML present).
  WAVs land in `generated/` in the project folder.
- **Playback in the terminal does not work:** `jnius`/MediaPlayer provides
  `No JNIEnv available in Terminal` (no JNIEnv via the Run button
  either), `androidhelper` is missing, `am start` fails at the
  activity service (`Failure calling service activity: Failed
  transaction`), and `pygame.mixer.init()` fails in the terminal
  with the SDL_main error (`Application didn't initialize properly,
  did you include SDL_main.h ...`), because no SDL activity
  runs there.
- **Rendering on the phone without commands:** put YAML files
  into `inbox/` and run `render_all.py` via the Run button;
  WAVs land in `rendered/`. Rendering needs no pygame.
- **Playback route on the phone:** open `pydroid_play.py` in Pydroid
  and run it via the **Run button**. Pydroid recognizes
  pygame scripts by the import (at the top of the script) and starts the
  SDL environment; playback is via `pygame.mixer`. Without arguments
  the script plays `examples/proof_song.yaml`; for a different
  song, adjust the arguments in the script.
- **pygame is optional** and only there for playback. If it is missing,
  install it in Pydroid:

  ```
  pip install pygame
  ```

  Without pygame the package still imports and renders.
- If the user sends terminal messages: read the `tried:` lines,
  classify the error (No JNIEnv / SDL_main / am error are
  known and not a YAML problem); the WAV in `generated/` is the
  proof that rendering works.

## Limits and prohibitions

- **Do not change the original engines.** The user's engine files
  outside this package are taboo; inside the package, only change
  if the task explicitly requires it.
- **Do not change gains on your own authority.** The instrument gains are
  RMS-calibrated, but not finally approved by ear: Meow, PT-20 and
  others still sound too loud despite equal RMS, and the gain
  philosophy is open (see open points). Mix via track `gain` and velocity.
- **No new required dependencies.** The package only needs
  numpy + PyYAML; pygame stays optional for playback.
- **Synthesis stays pygame-free.** pygame only in the
  playback layer, never in the engine/renderer.
- **Do not invent IDs, fields or values.** Catalog and schema
  are the truth; validation is strict and that is intentional.
- **After code changes, run the tests:**

  ```
  python -m unittest discover -s tests
  ```

  All 81 tests must be green, and the example songs must
  still render (deterministically, same seed = same WAV).

## Open points (name them honestly, do not paper over them)

- **Gain philosophy open (loudness question):** 53 of 54 instruments
  are measured-calibrated to the same RMS mean (0.085 at velocity 2,
  0.5 s notes, MIDI 48/60/72), guarded by a catalog-wide test;
  `reverse_cymbal` is the ear-approved effect exception (peak-set). The
  user's listening verdict (2026-12-19) is that Meow (`meow_additive`),
  the PT-20 instruments and others still sound too loud despite equal
  RMS – perceived loudness is not RMS. He is against aligning all
  instruments exactly to one level, especially since songs will still
  be mixed and mastered. Do not present the current calibration as
  final or ear-approved, and do not change any gain on your own.
  If the user raises loudness again, this is the agreed direction to
  propose (explain first, implement only after his okay):
  1. Only catch coarse level outliers in the engine; reduce Meow/PT-20
     by ear in small steps, using an A/B listening sample (same phrase,
     piano reference first/last, like `examples/pt20_and_bells.yaml`).
  2. Do the real balance through track `gain`, velocity, mix and
     mastering, not through exact per-instrument alignment.
  3. Loosen or replace the catalog-wide RMS 0.085 test (e.g. a wide
     outlier range) so it stops enforcing exact alignment, and update
     the gain notes in `catalog.py`/`catalog.json` and this file.
  4. Re-render the example songs, run all tests, and get the user's
     listening verdict before calling it done.
- **Church Bells tuning:** `church_bells` is slightly out of tune
  (user's verdict 2026-12-19: it always was a bit). Leave it as is
  for now; do not retune the engine on your own. Use the bells
  sparingly and do not build sustained harmony on them.
- **Run-button playback confirmed** (device test 2026-12-19):
  `pydroid_play.py` via the Run button plays the proof song through
  pygame.mixer; first tone after about 8-10 seconds (render time on
  the phone). Tell the user to expect that wait instead of assuming
  it hung.
- There is no MCP server or VS Code extension yet; they will only come
  if they are worth it. Until then you are the agent layer
  and the CLI is your tool.
