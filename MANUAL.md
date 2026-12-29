# Ohrinator Wrapper – Manual

This is the complete user and operator manual for the Ohrinator
Wrapper package. It describes every supported way to use the package:
with a cloned repository in an LLM that can run code, with only the
text bundle in a chat LLM, locally on a smartphone, and locally on a
PC with or without the command line.

Two shorter documents sit next to this manual:

- [README.md](README.md) is the project overview.
- [AGENTS.md](AGENTS.md) is the briefing an LLM agent should read
  first when it is given the package.

This manual is the long-form reference. If this manual and
`catalog.json` or `schema.json` ever disagree about an ID, field, or
value range, the JSON files and the validator are the truth, and the
manual is the file that needs fixing. A sync test guards the catalog
appendix in chapter 9 against `catalog.json`.

The package is published under the MIT license; see
[LICENSE](LICENSE).

## Contents

1. [Overview](#1-overview)
2. [The four ways to use it](#2-the-four-ways-to-use-it)
3. [The prompt builder](#3-the-prompt-builder)
4. [The YAML song format](#4-the-yaml-song-format)
5. [CLI reference](#5-cli-reference)
6. [Rendering and playback](#6-rendering-and-playback)
7. [Suno demo brief](#7-suno-demo-brief)
8. [Examples](#8-examples)
9. [Appendix: catalog](#9-appendix-catalog)
10. [Tests, sync rule, limits, and open points](#10-tests-sync-rule-limits-and-open-points)
11. [Troubleshooting](#11-troubleshooting)

---

## 1. Overview

### 1.1 What the wrapper is

The Ohrinator Wrapper is an LLM-friendly wrapper API around kptnnss's
own Python instrument and drum synthesis engines. The engines were
unified into one engine inside this package; there are no paths back
to the original engine files.

The division of labor is the whole point of the design:

- **The human** chooses the musical direction, listens to the result,
  and gives feedback. The human does not need to write YAML or use a
  command line.
- **The LLM** makes the musical decisions and writes the song as a
  YAML file, using only instrument, drum, and SFX IDs from the
  catalog.
- **The package** strictly validates the YAML, deterministically
  renders a stereo WAV file, and produces a JSON render report.

A song is therefore not an opaque audio blob. It is a readable,
editable text file: every note, chord, drum hit, and sound effect is
an event with a position in beats. Changing one bar, swapping an
instrument, or lowering one track is a small text change followed by
a re-render.

### 1.2 Inventory

The current catalog (`catalog_version: proof-slice-5`) contains:

| Area | Count |
| --- | ---: |
| Instruments | 54 |
| Drum IDs | 8 |
| Percussive drum voices | 11, plus ghost snare articulation |
| Drum styles | 6 |
| SFX | 14 |
| Sample rate | 44,100 Hz |
| Channels | 2 (stereo) |

The full catalog is reproduced in
[chapter 9](#9-appendix-catalog). The machine-readable original is
`catalog.json`; the song-format schema is `schema.json`.

One instrument deserves a name check: `meow_additive` (Additive
Meow) is a signature sound that is firmly part of the system. It is
played like any other instrument, with note pitch and velocity 1–3.
It is deterministic and gain-calibrated like the other instruments,
but it can read loud in a mix, so its track gain is usually kept
modest.

### 1.3 Architecture

```text
prompt_builder.html ──prompt──> LLM ──YAML song──> strict validation
catalog.json ────────IDs──────>  │                       │
schema.json ────────format────>  │                       v
                                 │              deterministic renderer
                                 │                       │
                                 └──── feedback <── WAV + JSON report
```

The important components are:

| Path | Role |
| --- | --- |
| `AGENTS.md` | Briefing and workflow rules for LLM agents |
| `MANUAL.md` | This complete manual |
| `README.md` | Project overview |
| `prompt_builder.html` | Standalone human-facing prompt builder, offline |
| `render_all.py` | No-CLI batch rendering: `inbox/` → `rendered/` |
| `pydroid_play.py` | Pydroid Run-button launcher for playback |
| `catalog.json` | Machine-readable instrument/drum/SFX catalog |
| `schema.json` | Machine-readable YAML song schema |
| `examples/` | Five format templates and eight full example songs |
| `inbox/` | Drop song YAML files here for `render_all.py` |
| `rendered/` | WAV and report output from `render_all.py` |
| `generated/` | WAV output from `play` and `preview`, created as needed |
| `ohrinator_wrapper/` | Python package: catalog, validation, rendering, playback, CLI |
| `tests/test_wrapper.py` | The test suite |

Synthesis is pure NumPy and pygame-free. The only required Python
dependencies are `numpy` and `PyYAML`. `pygame` is optional and is
used only by one playback backend; it is never needed to validate or
render a song.

### 1.4 Key concepts

**YAML is the score.** A song file contains title, tempo, an optional
seed, an optional readable `sections` structure list, and tracks.
Times are in beats from the start of the song. The format is fixed
4/4, so one bar is four beats.

**Validation is strict.** Unknown keys, instruments, drums, styles,
notes, and out-of-range values are errors with a path such as
`tracks[1].events[3].note`. Nothing is guessed or silently replaced.
Documented defaults are the only defaults.

**Rendering is deterministic.** The same YAML with the same `seed`
renders a bit-identical WAV. The seed controls the random parts of
drum and noise-SFX synthesis. Change the seed only when a different
variant of those random parts is wanted.

**Playback is render-then-play.** There is no real-time synthesis and
no keyboard-latency question. A stereo WAV is rendered first, then
that file is played. On a phone, the wait before the first tone is
render time.

**Sections are metadata.** The optional `sections` list names song
parts such as Intro, Verse, and Chorus with 1-based start bars. It
does not change the sound. It makes the structure readable, appears
with start times in the render report, and feeds the Suno demo brief.

**The catalog is the truth for IDs.** Instrument, drum, style, and
SFX IDs must come from `catalog.json`. Invented IDs fail validation.

### 1.5 What the wrapper is not

- It is not a DAW and has no graphical note editor. The YAML file is
  the editable score; the prompt builder is the human-facing choice
  interface.
- It does not render MP3. The renderer writes 16-bit stereo WAV.
  Convert afterwards if MP3 is needed.
- It has no tempo-change, time-signature, or key-signature fields.
  Tempo is one global BPM value and bars are fixed at four beats.
- Drum patterns always start at beat 0; there is no pattern start
  offset field. Variations are written as individual drum events,
  longer patterns, or additional drum tracks.
- There is no MCP server or VS Code extension yet. They are parked
  until they prove worth building.
- The prompt builder is also hosted via GitHub Pages at
  https://pixelmodrecords-design.github.io/ohrinator-wrapper/prompt_builder.html
  and can be used online without downloading the package; the local
  file from the cloned or unzipped package works offline.

---

## 2. The four ways to use it

Choose the path that matches what the LLM or the local device can
actually do. Do not pretend a chat-only LLM rendered audio, and do
not make a human use CLI commands when the inbox workflow fits.

### 2.1 Repository cloned in an LLM with code access

Use this path when the LLM can read files and run Python in a clone
of the repository, for example a coding agent or an LLM environment
with a workspace.

The public repository is
`pixelmodrecords-design/ohrinator-wrapper` on GitHub. Clone it or
open the existing local copy, then work in the package folder (the
folder containing `AGENTS.md`, `catalog.json`, and
`ohrinator_wrapper/`).

Recommended flow:

1. **Install dependencies if needed.** Only `numpy` and `PyYAML` are
   required for validation and rendering:

   ```bash
   pip install numpy PyYAML
   ```

2. **Read `AGENTS.md` first.** It contains the agent workflow, the
   conversation guide, the sync rule, and the limits. Read
   `catalog.json` for IDs and `schema.json` for fields. Read this
   manual when a detail is unclear.
3. **Offer the prompt builder first** when the user wants a new song
   and has not already specified everything. Point them to
   `prompt_builder.html`; they pick genre, mood, tempo, length, and
   instruments and paste the generated prompt back. Skip the offer
   only for a complete specification, a quick one-shot, or when the
   user explicitly wants to stay in the chat.
4. **Write the YAML song.** Use a descriptive `title`, set a `seed`,
   write the intended `sections` list while composing, and use only
   catalog IDs.
5. **Validate.** Fix errors at the exact path named in the message;
   do not guess around the validator.
6. **Render with a report.** Check duration, peak, normalization
   gain, RMS, sections, and warnings.
7. **Present the result.** Give the user the WAV plus a short
   description: instrumentation, tempo, length, and what they will
   hear. Offer the no-CLI inbox path for their own re-renders unless
   they ask for commands.
8. **Work in feedback with small YAML changes.** Change the affected
   track or events, validate again, and re-render. Do not rewrite the
   whole song for a small change.
9. **Offer a Suno demo brief** after presenting a finished song, as
   described in [chapter 7](#7-suno-demo-brief).
10. **If the package itself was changed**, follow the sync rule in
    [chapter 10](#10-tests-sync-rule-limits-and-open-points) and run
    the tests before calling the change done.

### 2.2 Only the text bundle in a chat LLM without Python

Use this path when the LLM can only chat: no file access, no Python,
no rendering. The text bundle is a single Markdown file containing a
header, `AGENTS.md`, `schema.json`, `catalog.json`, and
`examples/proof_song.yaml`. `MANUAL.md` and `prompt_builder.html`
are not embedded in the bundle; the bundle header and `AGENTS.md`
point to them in the package or repository.

Flow:

1. Paste or upload the bundle into the chat, then paste the song
   request. A prompt generated by the prompt builder with the
   “Chat LLM without code access” target is ideal because it already
   contains the format rules.
2. The LLM composes and returns **only the finished YAML** in one
   code block, with `title`, `bpm`, `seed`, `sections`, and `tracks`.
3. The LLM must not claim it validated, rendered, or heard the song.
   It cannot. Its job ends at a careful YAML file.
4. Save the returned YAML as a `.yaml` file.
5. Render it where Python is available:
   - easiest: put it into `inbox/` and run `render_all.py`, or
   - ask an LLM with code access to validate and render it, or
   - use the CLI from [chapter 5](#5-cli-reference).
6. If validation fails, send the exact error message back to the chat
   LLM or fix the named path directly. The path identifies the track
   and event, for example `tracks[2].events[5]`.

Limits of this path:

- Long songs produce long YAML. A full arrangement can exceed a chat
  message limit, especially with many individual events. Shorter
  songs, pattern-based drums, and compact flow-style events such as
  `- {beat: 0, note: C4, beats: 1, velocity: 2}` help.
- The chat LLM cannot hear balance problems. Expect a gain or
  arrangement correction round after the first render.
- If the bundle is older than the prompt, the LLM may meet a field
  its schema does not know. The correct behavior is to say so and
  preserve the information as a comment rather than inventing a
  field. Example: an old bundle without `sections` support should
  park the structure list as a YAML comment header.
- Keep the bundle current. After package changes, rebuild it from
  the current `AGENTS.md`, `schema.json`, `catalog.json`, and proof
  song instead of reusing an old copy.

### 2.3 Locally on a smartphone (Pydroid / Android)

The phone is a first-class target. Rendering works on the device;
the normal human workflow needs no command line.

#### Setup

1. Copy `ohrinator-proof-slice.zip` to the phone and unpack it, for
   example to `Download/proof-slice/`. Replace the old package folder
   when updating, but keep your own song YAML files somewhere safe
   first if you stored them inside it.
2. Open the folder in Pydroid 3.
3. Required dependencies are `numpy` and `PyYAML`. If an import is
   missing, install them through Pydroid's Pip menu or terminal:

   ```bash
   pip install numpy PyYAML
   ```

4. `pygame` is optional and only needed for direct playback from
   Pydroid. Rendering does not need it. If wanted:

   ```bash
   pip install pygame
   ```

#### Render without commands (recommended)

1. Put one or more song YAML files into the `inbox/` folder.
2. Open `render_all.py` in Pydroid and start it with the **Run
   button**. No arguments.
3. Wait for the summary. Each valid song becomes a WAV plus report
   in `rendered/` with the same base name.
4. Play the WAV from `rendered/` with any player app, or share it
   from the file manager.
5. If a song failed, read the exact error in the summary, fix that
   YAML, and run the script again. Unchanged songs are skipped
   automatically, so re-running is cheap.

Long songs take seconds to render on a phone. In the device test,
the first tone of the proof song arrived after about 8–10 seconds;
that wait is render time, not a hang.

#### Play directly from Pydroid

Open `pydroid_play.py` and run it with the **Run button**. Without
changes it plays `examples/proof_song.yaml`. For another song, adjust
the default song path or arguments in the script, or use the
`rendered/` WAV from `render_all.py` and play that file.

Playback on the phone goes through `pygame.mixer`. Pydroid recognizes
pygame scripts by their import and starts the SDL environment for the
Run button; that is why `pydroid_play.py` and `render_all.py` import
pygame at the top when it is available.

Do not expect playback from the Pydroid terminal. Known device-test
results:

- `jnius` provides no JNIEnv in the terminal or via the Run button
  (`No JNIEnv available in Terminal`).
- `androidhelper` is missing.
- `am start` failed at the activity service
  (`Failure calling service activity: Failed transaction`).
- `pygame.mixer.init()` fails in the terminal with the SDL_main
  error because no SDL activity runs there.

Those messages are environment limits, not YAML errors. In the
terminal, rendering to `generated/` or `rendered/` still works; the
WAV file is the proof.

#### Prompt builder on the phone

Open `prompt_builder.html` in the phone browser from the unpacked
package. It works offline. Copy the generated prompt into the LLM
chat of your choice. Choose the chat target if that LLM has no code
access, or the package target if it can validate and render.

### 2.4 Locally on a PC

The same package runs on a PC. Python with `numpy` and `PyYAML` is
enough for validation and rendering; `pygame` remains optional for
playback.

#### No-CLI path

1. Unzip the package or clone the repository.
2. Put song YAML files into `inbox/`.
3. Run `render_all.py` by double-clicking it if your system opens
   `.py` files with Python, or start it from a terminal without
   arguments.
4. Collect WAV and report files from `rendered/`.
5. Open `prompt_builder.html` in a browser to build prompts.

#### CLI path

Work in the package folder, or put that folder on `PYTHONPATH`, and
use the commands in [chapter 5](#5-cli-reference). Depending on the
system, the interpreter command is `python` or `python3`.

Playback on a PC uses the first available backend in the order
described in [chapter 6](#6-rendering-and-playback), usually a
desktop player such as `ffplay`, `mpv`, `aplay`, `paplay`, or
`afplay` when present. If no playback backend is found, rendering
still succeeds and the WAV path is reported.

---

## 3. The prompt builder

### 3.1 Where it lives

There are two prompt-builder surfaces with the same job:

- **`prompt_builder.html`** in the package: a single self-contained
  English page. Double-click it or open it via `file://`. It works
  offline, needs no server, sends nothing anywhere, and embeds the
  catalog data so it can run without reading `catalog.json`.
- **The hosted prompt builder** at
  https://pixelmodrecords-design.github.io/ohrinator-wrapper/prompt_builder.html:
  the same page served via GitHub Pages from the public repository,
  for users who do not have the package downloaded.
- **The owner's Muse Space “Ohrinator Wrapper-API”**: a personal
  dashboard in the owner's Muse app with a German prompt builder
  that mirrors the package. It is not part of the repository and is
  not available to other users; the sync rule in chapter 10 covers
  keeping it current.

Agents should offer the builder first for a new song unless the user
already specified everything, wants a quick one-shot, or explicitly
wants to stay in the chat. Most users are not aware of all options
until they see them.

### 3.2 Fields, step by step

#### 1. Genre

Ten genres are available: Pop, Rock, Funk, Jazz, Bossa Nova, House,
Techno, Chiptune, Ballad, and Ambient.

Choosing a genre suggests:

- a tempo,
- a drum style (or no drums for Ambient),
- an SFX level,
- a song-structure template (see step 3), and
- a core instrument line-up.

These are suggestions, not locks. If you manually changed tempo,
drums, SFX level, structure, or instruments, switching genre keeps your manual
choices. The **Reset to genre suggestion** button clears those manual
choices and reapplies the current genre suggestion.

Default genre suggestions:

| Genre | BPM | Drums | SFX | Core line-up IDs |
| --- | ---: | --- | --- | --- |
| Pop | 104 | `pop` | sparing | `piano`, `electric_bass`, `clean_guitar`, `strings` |
| Rock | 124 | `rock` | none | `rock_guitar`, `electric_bass`, `organ`, `clean_guitar` |
| Funk | 104 | `pop` | sparing | `rhodes`, `electric_bass`, `clean_guitar`, `synth_lead`, `saxophone` |
| Jazz | 96 | `jazz` | none | `rhodes`, `contrabass`, `piano`, `saxophone` |
| Bossa Nova | 84 | `bossanova` | none | `bossa_guitar`, `contrabass`, `rhodes`, `flute` |
| House | 123 | `pop` | sparing | `synth_chords`, `synth_bass`, `synth_pluck`, `electric_piano` |
| Techno | 132 | `techno` | sparing | `techno_synth`, `acid_synth`, `synth_bass`, `legacy_pad` |
| Chiptune | 140 | `ek001` | playful | `chip_synth`, `chip_bass`, `chip_keys`, `ek001_music_box` |
| Ballad | 72 | `pop` | none | `piano`, `strings`, `contrabass`, `violin_bowed` |
| Ambient | 70 | none | sparing | `legacy_pad`, `electronic_strings`, `electric_piano`, `mt70_chorus` |

#### 2. Mood

Any number of moods can be selected: happy, melancholic, dark,
dreamy, driving, playful, cozy, epic, retro, and spooky.

Moods do not force instruments into the song. Matching extra
instruments get a ★ marker in the instrument list so they are easy to
spot and add deliberately.

#### 3. Tempo, length and song structure

- **Tempo:** slider from 60 to 160 BPM. This is a builder range, not
  a format limit; YAML itself allows 30–300 BPM.
- **Length steps:** choose 4-, 8-, or 16-bar steps, then use the
  minus/plus stepper. Length is snapped to the chosen step and
  clamped between one step and 64 bars (default 32).
- **Song structure:** a dropdown of arrangement templates. The genre
  suggests one (Pop/Rock → Pop/Rock Standard, Funk → Funk Vamp,
  Jazz/Bossa Nova → Jazz/Bossa Head & Solos, House/Techno →
  Electronic Build & Drop, Chiptune → Chiptune Loop, Ballad → AAA
  (Strophic), Ambient → Ambient Flow); a manually chosen template
  or element selection survives genre switches, like tempo and
  drum style. The templates are:

  | Template | Elements |
  | --- | --- |
  | Pop/Rock Standard | Intro · Verse · Chorus · Instrumental Break · Verse · Chorus · Outro |
  | Pop/Rock Extended | Intro · Verse · Chorus · Verse · Chorus · Solo · Bridge · Chorus · Outro |
  | Theme and Variations | Theme · Variation 1 · Variation 2 · Variation 3 · Outro |
  | AAA (Strophic) | Verse 1 · Verse 2 · Verse 3 · Outro (instrumental breaks optional, off by default) |
  | 12-Bar Blues | whole 12-bar choruses, count follows the length |
  | Jazz/Bossa Head & Solos | Intro · Theme · Solo · Theme · Solo · Theme · Outro |
  | Funk Vamp | Intro · Groove · Break · Groove · Solo · Groove · Outro |
  | Electronic Build & Drop | Intro · Build · Drop · Breakdown · Build · Drop · Outro |
  | Chiptune Loop | Intro · Loop A · Loop B · Loop A · Outro |
  | Ambient Flow | Intro · Theme · Variation · Outro |

- **Element checkboxes:** every element occurrence can be unchecked
  individually (for example the second Verse off, the Bridge on);
  at least one element must stay active. The number next to each
  element is its allocated bar count.
- The page shows an approximate duration and the live structure,
  e.g. “Structure: Intro 4 · Verse 12 · Chorus 12 · Instrumental
  Break 4 · Verse 12 · Chorus 16 · Outro 4 (64 bars)”. Duration is
  bars × 4 beats at the chosen tempo, before render ring-out.

Bar allocation is musical, not proportional: Intro/Outro/Break get
2–4 bars, Build/Breakdown 4–8, main parts (Verse, Chorus, Theme,
Solo, Groove, Drop, Loop, Variation, Bridge) start at 4 and grow in
4-bar chunks weighted towards hooks (Chorus/Theme/Drop/Groove), so
section lengths stay in 2/4/8/12/16-bar blocks and sum exactly to
the chosen length. Two exceptions are shown as a warning instead of
producing crooked numbers:

- **12-Bar Blues** rounds the length to whole 12-bar choruses
  (64 bars → 60), and the prompt adds the I–IV–V progression hint
  (I-I-I-I / IV-IV-I-I / V-IV-I-I or a variation).
- If the length is shorter than the active elements' minimum, the
  minimum distribution is used and the page warns to increase the
  length or uncheck elements.

The generated prompt names the template, lists the structure, and
contains it as an exact `sections` list with cumulative 1-based
`start_bar` values. The LLM is told to write that list into the
YAML as-is.

#### 4. Instruments

All 54 catalog instruments are listed by category with label and ID.
Use the search field to filter by label, ID, or category. Check or
uncheck freely; the counter shows how many are selected. Genre core
instruments start selected, mood extras carry a ★, and manual
selection survives genre switches until reset.

Only selected instruments go into the prompt, and the prompt tells
the LLM to use exactly those catalog IDs and no others. If no
instrument is selected, the prompt's instrument list is empty; select
at least one for a normal song.

#### 5. Drums, SFX, and your idea

- **Drum style:** No drums, or one of `pop`, `rock`, `jazz`,
  `bossanova`, `techno`, `ek001`.
  - For normal styles, the prompt asks for the full 11-voice kit,
    not only kick/snare/hat.
  - For `ek001`, the prompt states that only kick, snare, closed
    hat, and cowbell are active.
  - For no drums, the prompt says so explicitly.
- **SFX level:** None, Sparing (1–3 uses), or Playful/game-like.
  When SFX are enabled, the prompt lists all 14 SFX IDs.
- **Your own idea:** optional free text for a scene, title, melody
  feel, or other direction. It is copied into the prompt unchanged.

Conditional notes are added when relevant instruments are selected:
`meow_additive` should get a memorable melody with modest track
gain, PT-20 instruments should use lower velocity/track gain, and
`church_bells` should be used sparingly because it is slightly out
of tune.

#### 6. Who gets the prompt?

Choose the target honestly:

- **LLM with the package (validates & renders):** the prompt tells
  the LLM to read `AGENTS.md`, write YAML, validate, render, present
  the result, and use only catalog IDs.
- **Chat LLM without code access (YAML only):** the prompt tells the
  LLM to output only the finished YAML in one code block and embeds
  the format rules: top-level fields, sections, instrument tracks,
  drum patterns and variant voices, SFX pitch, beats, and no invented
  IDs.

### 3.3 Copying and using the prompt

The prompt updates live at the bottom of the page. Press **Copy
prompt** and paste it into the LLM conversation. If clipboard access
is unavailable, the page selects the prompt text so it can be copied
manually.

A generated prompt contains, in order: genre, moods if any, tempo,
length and approximate duration, the structure template and its
section list (plus the blues progression hint for 12-Bar Blues), the exact
`sections` list, selected instruments with labels, drum instruction,
SFX instruction, your idea if given, conditional instrument notes,
and the target-specific workflow or format rules.


---

## 3a. Ohrinator MIDI Fusion

The prompt builder's second mode casts a band from the CC0 MIDI
archive instead of asking an LLM to compose. The archive lives in
`midi-archive/`: 581 MIDI files under `midis/` (by source), the
catalog `katalog.json` (author, license, source URL, tempo, key and
measured role strengths per file) and `CREDITS.md`. Every file is
CC0 and was checked individually.

Pick a genre and a mood and roll a seed. An anchor file sets key and
tempo direction; 6–8 files are drawn by role strength and key/tempo
compatibility, then cast: strongest melody leads, strongest bass and
drums form the rhythm section, every drawn file contributes its best
part. Genre sets the tempo window, drum style, core line-up, song
form and lead weight – the same genre definitions the prompt builder
uses. The output is a ready YAML song with the sources in a comment
header; save it into `inbox/` and render with `render_all.py` as
usual. Rerolling the seed casts a new band; editing the YAML
(removing a track, quietening a lead) straightens a song that almost
works. The logic lives in `midi_fusion.js` and also runs in Node.

## 4. The YAML song format

### 4.1 Complete example

This example uses all three track types and validates as written:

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
    events:
      - {beat: 0, drum: crash, velocity: 0.9}
      - {beat: 7.5, drum: hat, velocity: 1.0, open: true}
  - name: SFX
    type: sfx
    gain: 0.9
    events:
      - {beat: 0, sfx: collect_blip, pitch: 0}
      - {beat: 4, sfx: pop, pitch: 7}
      - {beat: 6, sfx: fanfare, root: 53}
```

YAML comments starting with `#` are allowed and are a good place for
provenance, key, chord progression, and structure notes. Comments do
not affect validation or sound.

### 4.2 Top-level fields

Only these top-level keys are allowed:

| Field | Required | Type / range | Default | Meaning |
| --- | --- | --- | --- | --- |
| `title` | yes | non-empty string | – | Song title used in output and reports |
| `bpm` | yes | number, 30–300 | – | Global tempo in beats per minute |
| `seed` | no | integer ≥ 0 | `1` | Seed for drum/SFX randomness |
| `sections` | no | non-empty list if present | none | Readable structure list, metadata only |
| `tracks` | yes | non-empty list | – | Instrument, drum, and SFX tracks |

Unknown top-level keys are validation errors. There is no key,
time-signature, tempo-change, or master-gain field.

Time conversion at fixed 4/4:

- 1 bar = 4 beats.
- Bar `n` starts at beat `(n - 1) * 4`.
- Seconds per beat = `60 / bpm`.
- A 64-bar song at 84 BPM lasts `64 * 4 * 60 / 84 = 182.857`
  seconds before ring-out.

### 4.3 Sections

Each section is a mapping with exactly these fields:

| Field | Required | Type / range | Meaning |
| --- | --- | --- | --- |
| `name` | yes | non-empty string | Part name, for example Intro, Verse, Chorus, Solo, Outro |
| `start_bar` | yes | integer ≥ 1 | First bar, 1-based |
| `bars` | yes | integer ≥ 1 | Length in bars |

Rules:

- Sections must be sorted by `start_bar`.
- Sections must not overlap.
- A section must not end beyond the song's last bar. The final
  partial bar counts as a full bar. Song end is calculated from
  instrument event ends, drum hits plus a short tail, pitch-scaled
  SFX durations, and full drum-pattern lengths including trailing
  rests.
- Gaps before the first section or between sections are allowed but
  produce warnings.
- Duplicate names are allowed, for example two sections both named
  Verse.
- An empty `sections: []` list is an error; omit the field instead.
- Sections do not trigger instruments, mute tracks, or change the
  sound. Arrangement changes still have to be written as events.

Write sections while composing. They are much harder to reconstruct
reliably from hundreds of events afterwards.

### 4.4 Tracks

Every track is a mapping. Common fields:

| Field | Required | Type / range | Default | Meaning |
| --- | --- | --- | --- | --- |
| `name` | yes | non-empty string, unique in the song | – | Track name |
| `type` | yes | `instrument`, `drums`, or `sfx` | – | Track kind |
| `gain` | no | number 0–2 | `1.0` | Track gain in the mix |
| `pan` | no | number −1 to +1 | `0.0` | Stereo position, left to right |
| `events` | depends | list | `[]` | Events for this track |

Type-specific fields:

| Field | Allowed on | Required | Meaning |
| --- | --- | --- | --- |
| `instrument` | instrument tracks | yes for instrument tracks | Instrument ID or exact catalog label |
| `style` | drum tracks | no, default `pop` | One of `pop`, `rock`, `jazz`, `bossanova`, `techno`, `ek001` |
| `pattern` | drum tracks | no | Mapping of drum ID to pattern string |
| `steps_per_beat` | drum tracks with `pattern` | no, default `4` | One of 1, 2, 3, 4, 6, 8 |
| `repeat` | drum tracks with `pattern` | no, default `1` | Integer 1–256 |

Field misuse is an error. Examples: `style` on an instrument track,
`instrument` on a drum track, `pattern` on an SFX track, or
`steps_per_beat`/`repeat` without `pattern`.

Every track must end up with at least one event. A drum track can
combine a `pattern` with additional individual `events`; both are
played. Multiple tracks may use the same instrument, style, or SFX
type, but track names must be unique.

Panning uses equal-power gains: `pan: -1` is left, `pan: 0` is
center, and `pan: 1` is right.

### 4.5 Instrument events

Instrument event fields:

| Field | Required | Type / range | Default | Meaning |
| --- | --- | --- | --- | --- |
| `beat` | yes | number 0–100000 | – | Start position in beats |
| `note` | exactly one of `note`/`chord` | note name or MIDI 0–127 | – | Single note |
| `chord` | exactly one of `note`/`chord` | list of at least 2 notes | – | Notes starting together |
| `beats` | no | number >0 and ≤64 | `1` | Note length in beats |
| `velocity` | no | integer 1–3 | `2` | Playing strength |

Note names use English pitch letters `A`–`G`, optional `#` or `b`,
and a one-digit octave, for example `C4`, `F#3`, or `Bb2`. MIDI
numbers 0–127 are also accepted. The validator converts both forms
to MIDI numbers. German note naming is not used; in particular, `H`
is not a valid note name in this format.

Velocity levels share one curve: 1 = 0.58, 2 = 0.82, 3 = 1.0,
including MT-70, violin, and Casio instruments. Use velocity for
phrasing and track `gain` for mix balance. Do not edit engine gains
to fix a song mix.

The renderer adds a short release of 0.15 seconds to instrument note
lengths and a 1.2-second ring-out after the last event. A note with
`beats: 3.8` in a 4-beat bar therefore leaves a small breathing gap
before the next bar while still sounding connected.

### 4.6 Drum events and patterns

The kit has 8 drum IDs and 11 percussive voices, plus ghost snare
articulation:

| Drum ID | Voices | Event option |
| --- | --- | --- |
| `kick` | kick | – |
| `snare` | snare, ghost snare | `ghost: true` |
| `rim` | rim | – |
| `cowbell` | cowbell | – |
| `clap` | clap | – |
| `hat` | closed hat, open hat | `open: true` |
| `tom` | tom high, tom mid, tom low | `pitch: high`, `pitch: mid`, or `pitch: low` |
| `crash` | crash | – |

Individual drum event fields:

| Field | Required | Type / range | Default | Meaning |
| --- | --- | --- | --- | --- |
| `beat` | yes | number 0–100000 | – | Start position in beats |
| `drum` | yes | one of the 8 drum IDs | – | Drum to play |
| `velocity` | no | number >0 and ≤1.5 | `1.0` | Hit strength |
| `open` | no | boolean, hat only | absent | Open hi-hat |
| `ghost` | no | boolean, snare only | absent | Ghost snare |
| `pitch` | no | `high`, `mid`, or `low`, tom only | absent | Tom tuning |

Options on the wrong drum are errors, for example `open: true` on a
kick or `ghost: true` on a hat.

Pattern rows exist for all 8 drum IDs. Variant voices – open hat,
tom tunings, and ghost snare – are written as individual events,
which can be combined with a pattern in the same track.

Pattern characters:

| Character | Meaning | Velocity |
| --- | --- | ---: |
| `x` | normal hit | 0.9 |
| `X` | accented hit | 1.2 |
| `o` | ghost/quiet hit | 0.45 |
| `.` | rest | – |
| `-` | rest | – |

Pattern rules:

- `pattern` is a non-empty mapping of drum ID to non-empty string.
- All rows must have the same length.
- One character is one step. Step duration is
  `1 / steps_per_beat` beats.
- `steps_per_beat` must be 1, 2, 3, 4, 6, or 8. The default 4 means
  sixteenth-note steps in 4/4.
- `repeat` repeats the whole pattern from beat 0. There is no start
  offset. To enter later, use individual events, a longer pattern
  with rests at the beginning, or another drum track.
- Pattern length counts in full for song end and section checks,
  including trailing rests.
- In canonical JSON, pattern hits are expanded into explicit events
  with `"source": "pattern"`.

Style `ek001` is the exception: only kick, snare, closed hat, and
cowbell are audible. Rim, clap, tom, crash, and open hat events or
pattern rows in that style produce warnings and silence for those
hits, not validation errors.

For other styles, use the full kit where the genre allows it. Rim,
cowbell, clap, open hat, toms, crash, and ghost snare are part of
the groove vocabulary, not decoration to forget.

### 4.7 SFX events

SFX event fields:

| Field | Required | Type / range | Default | Meaning |
| --- | --- | --- | --- | --- |
| `beat` | yes | number 0–100000 | – | Start position in beats |
| `sfx` | yes | one of the 14 SFX IDs | – | Effect to play |
| `gain` | no | number 0–2 | `1.0` | Event gain, multiplied by track gain |
| `pitch` | no | number −24 to +24 | `0` | Semitone shift by resampling |
| `frequency` | sometimes | number 20–12000 Hz | SFX-specific | Required for `tone`, `bass_fart`, `regrow_chime` |
| `duration` | no | number 0.01–10 seconds | SFX-specific | Allowed for all except `fanfare` |
| `root` | no | integer MIDI 24–84 | `53` | Only for `fanfare` |

Parameter misuse is an error. For example, `root` on `pop`,
`duration` on `fanfare`, or a missing `frequency` on `regrow_chime`
fails validation. Defaults for allowed parameters are filled into
the canonical form.

Pitch semantics are important:

- All 14 SFX play by default one octave lower and twice as long as
  the raw generator sequence. That is the confirmed in-game sound.
- `pitch: 0` is that in-game sound.
- `pitch: 12` is the raw generator sequence: one octave higher and
  half as long as `pitch: 0`.
- `pitch: -12` is one octave lower and twice as long as
  `pitch: 0`.
- Fractional semitones such as `0.5` are allowed.
- Pitch is resampling, so duration always scales with pitch.
- Where an SFX also has `frequency` or `root`, pitch applies
  multiplicatively on top of that base value.

Noise-based SFX (`pop`, `explosion_puff`, `super_launch`, and
`fanfare`) are deterministic through the song seed.

### 4.8 Validation, warnings, and canonical form

Validation collects problems and reports them together with paths.
Typical messages:

```text
Error: tracks[1].events[3].note: unknown note 'H2' (name such as C4/F#3/Bb2 or MIDI 0-127)
Error: tracks[0].instrument: unknown instrument 'didgeridoo' (see catalog for IDs/labels)
```

Read the path literally: `tracks[2].events[5]` is the third track,
sixth event. Fix exactly there, then validate again.

Warnings do not stop validation or rendering. Current warning cases
include section gaps and silent drum voices in style `ek001`.
Warnings are printed by the CLI and stored in the render report.

The canonical form is the normalized JSON version of a valid song:

- defaults are filled in (`seed`, track `gain`/`pan`, drum `style`,
  event defaults, SFX parameter defaults),
- instrument labels are resolved to catalog IDs,
- notes become MIDI numbers in `notes`, with `note_names` alongside,
- drum patterns are expanded into explicit events,
- events are sorted by beat within each track,
- sections gain `start_beat` and `end_beat`,
- `sample_rate` is included.

Canonical JSON is useful for tools, diffs, and debugging. The YAML
file remains the human- and LLM-editable score.

---

## 5. CLI reference

Run CLI commands in the package folder, or with that folder on
`PYTHONPATH`. The module form is:

```bash
python -m ohrinator_wrapper --help
```

Use `python3` instead of `python` where that is the system
interpreter name. Every command also accepts `-h` / `--help`.

Exit codes:

| Code | Meaning |
| ---: | --- |
| 0 | Success |
| 2 | Song validation error |
| 1 | File, IO, value, or playback error |

Validation errors and warnings are written to stderr. Normal results
are written to stdout.

### 5.1 `catalog`

Shows instruments, drums, styles, and SFX.

```bash
python -m ohrinator_wrapper catalog
```

Options:

| Option | Meaning |
| --- | --- |
| `--json` | Print the catalog as JSON instead of readable text |
| `--out OUT` | Write catalog JSON to `OUT`; parent folders are created |

Using `--out` implies JSON output. The readable form lists instrument
IDs, labels, and categories; drum IDs and voices; styles; SFX IDs,
parameter names, legacy markers, and descriptions; and the velocity
and SFX-pitch rules. Required SFX parameters are marked with `*` in
the readable parameter list.

### 5.2 `schema`

Prints the JSON schema of the YAML song format.

```bash
python -m ohrinator_wrapper schema
```

Options:

| Option | Meaning |
| --- | --- |
| `--out OUT` | Write schema JSON to `OUT`; parent folders are created |

The shipped `schema.json` is the same schema in file form. The
validator is stricter than a plain JSON-schema check in places where
rules cross fields, such as section overlaps and SFX parameter
combinations.

### 5.3 `validate`

Checks a song without rendering.

```bash
python -m ohrinator_wrapper validate examples/proof_song.yaml
```

Arguments and options:

| Argument / option | Meaning |
| --- | --- |
| `song` | Path to the YAML file |
| `--canonical CANONICAL` | Also write canonical JSON to that path |

On success it prints one OK line with title, track count, event
count, section names if present, BPM, and seed. Warnings are printed
to stderr and do not change the exit code. Validation failure exits
with code 2 and prints every error found.

### 5.4 `render`

Validates and renders a song to a stereo WAV file.

```bash
python -m ohrinator_wrapper render examples/proof_song.yaml -o out/proof_song.wav --report out/proof_song.report.json
```

Arguments and options:

| Argument / option | Meaning |
| --- | --- |
| `song` | Path to the YAML file |
| `-o OUTPUT`, `--output OUTPUT` | Required target WAV path; parent folders are created |
| `--report REPORT` | Write the render report JSON to that path |
| `--canonical CANONICAL` | Write canonical song JSON to that path |

On success it prints the output path, duration, peak, RMS, and
normalization factor. Warnings are printed to stderr. The WAV is
16-bit PCM stereo at 44.1 kHz.

### 5.5 `play`

Validates, renders, and plays a whole song.

```bash
python -m ohrinator_wrapper play examples/proof_song.yaml
```

Arguments and options:

| Argument / option | Meaning |
| --- | --- |
| `song` | Path to the YAML file |
| `--no-wait` | Return immediately after starting playback |
| `--keep-wav PATH` | Store the rendered WAV at `PATH` instead of `generated/` |
| `--generated-dir DIRECTORY` | Folder for generated WAV files |

Without `--keep-wav`, the WAV is kept in `generated/` in the project
folder with a descriptive timestamped name, unless
`--generated-dir` or the `OHRINATOR_GENERATED_DIR` environment
variable says otherwise. The output names duration, playback backend,
and WAV path.

With `--no-wait`, whether playback continues after the program ends
depends on the environment: desktop player and Android intent
generally continue; Pydroid MediaPlayer possibly does not. The CLI
prints that note.

On the phone, use the Run-button path from chapter 2.3 instead of
expecting terminal playback.

### 5.6 `preview`

Plays one sound. Preview renders a WAV first, then plays it through
the same playback backends and generated-file rules as `play`.

#### Preview an instrument

```bash
python -m ohrinator_wrapper preview instrument meow_additive --note E5
```

| Argument / option | Default | Meaning |
| --- | --- | --- |
| `instrument` | required | Instrument ID or exact catalog label |
| `--note NOTE` | `C4` | Note name or MIDI number |
| `--velocity VELOCITY` | `2` | Integer 1–3 |
| `--duration DURATION` | `1.5` | Seconds, accepted range 0.05–10 |
| `--no-wait` | off | Return immediately after starting playback |
| `--keep-wav PATH` | generated folder | Fixed WAV destination |
| `--generated-dir DIRECTORY` | project `generated/` | Generated WAV folder |

Labels with spaces need shell quoting:

```bash
python -m ohrinator_wrapper preview instrument "MT70 Chorus" --note C4 --velocity 3
```

#### Preview an SFX

```bash
python -m ohrinator_wrapper preview sfx pop --pitch 7
```

| Argument / option | Default | Meaning |
| --- | --- | --- |
| `sfx` | required | SFX ID |
| `--pitch PITCH` | `0` | Semitones −24 to +24, resampling |
| `--frequency FREQUENCY` | none | Hz; only for SFX with a frequency parameter |
| `--duration DURATION` | SFX default | Seconds; only for SFX with a duration parameter |
| `--root ROOT` | `53` for fanfare | MIDI root; fanfare only |
| `--no-wait` | off | Return immediately after starting playback |
| `--keep-wav PATH` | generated folder | Fixed WAV destination |
| `--generated-dir DIRECTORY` | project `generated/` | Generated WAV folder |

Examples:

```bash
python -m ohrinator_wrapper preview sfx regrow_chime --frequency 659.25
```

```bash
python -m ohrinator_wrapper preview sfx fanfare --root 53
```

Missing required parameters and parameters that do not belong to the
chosen SFX are errors.

#### Preview a drum

```bash
python -m ohrinator_wrapper preview drum kick --style rock
```

| Argument / option | Default | Meaning |
| --- | --- | --- |
| `drum` | required | One of the 8 drum IDs |
| `--style STYLE` | `rock` | `pop`, `rock`, `jazz`, `bossanova`, `techno`, or `ek001` |
| `--velocity VELOCITY` | `1.0` | Number from 0.01 to 1.5 in preview |
| `--no-wait` | off | Return immediately after starting playback |
| `--keep-wav PATH` | generated folder | Fixed WAV destination |
| `--generated-dir DIRECTORY` | project `generated/` | Generated WAV folder |

Note the different style defaults: a drum track in YAML defaults to
`pop`; drum preview defaults to `rock`. Previewing a silent `ek001`
voice prints a warning.

---

## 6. Rendering and playback

### 6.1 What the renderer does

The renderer takes a canonical song and mixes it to stereo float
audio at 44.1 kHz:

- Instrument notes are synthesized per instrument, MIDI note, length,
  and velocity, with a cache for repeated identical notes.
- Drum hits and SFX are placed at their beat positions.
- Track gain and equal-power pan are applied per track. SFX event
  gain multiplies track gain.
- Random drum and noise-SFX parts come from the song seed in a fixed
  order, so re-renders are bit-identical.
- A 1.2-second ring-out tail is added after the last event.
- If the mix peak exceeds 0.98, the whole mix is scaled down so the
  peak becomes 0.98. Quieter mixes are not boosted.
- WAV output is 16-bit PCM stereo, written with the Python standard
  library. No scipy is needed.

### 6.2 Render report

The report is JSON. Fields:

| Field | Meaning |
| --- | --- |
| `title` | Song title |
| `bpm` | Global tempo |
| `seed` | Song seed |
| `sample_rate` | 44100 |
| `channels` | 2 |
| `duration_seconds` | Rendered WAV duration including ring-out |
| `peak_before_normalization` | Highest absolute sample before peak scaling |
| `peak` | Highest absolute sample after peak scaling |
| `normalization_gain` | Factor applied to the mix; `1.0` means no scaling |
| `rms` | RMS level of the final mix |
| `tracks` | Per-track name, type, event count, and instrument or style where applicable |
| `sections` | Section name, start bar, bars, start/end beat, start/end seconds |
| `event_count` | Total canonical events across tracks |
| `note_count` | Individual instrument notes, counting chord notes separately |
| `drum_hit_count` | Individual drum hits, including expanded pattern hits |
| `sfx_count` | Individual SFX events |
| `warnings` | Deduplicated validation warnings |

Reports written by `render_all.py` additionally contain
`source_file` and `source_sha256`. The hash is how unchanged inbox
songs are recognized on the next run.

How to read the numbers:

- **Duration** should match bars and BPM plus ring-out. A 64-bar
  song at 84 BPM is about 182.9 seconds of music and about 184.1
  seconds rendered, depending on the last event end.
- **`normalization_gain` near 1.0** means the mix level was already
  sensible. A factor clearly below 1 means the mix ran hot; lower
  track gains or velocities instead of relying on normalization.
- **Peak** after rendering is at most 0.98 by construction. A peak
  of exactly 0.98 with a low normalization factor is not a clean
  mix; it is a hot mix scaled down.
- **RMS** is a level summary, not a loudness verdict. Instruments
  are RMS-calibrated, but perceived loudness still differs; see the
  gain open point in chapter 10.
- **Sections** give start times for targeted listening and for the
  Suno demo brief.

### 6.3 `render_all.py` behavior

`render_all.py` is the no-CLI batch renderer:

- It looks at `inbox/` next to the script and creates `inbox/` and
  `rendered/` if they do not exist.
- It processes files ending in `.yaml` or `.yml`, sorted by name.
  Subfolders of `inbox/` are not scanned.
- Each file is validated and rendered independently.
  `my_song.yaml` becomes `rendered/my_song.wav` and
  `rendered/my_song.report.json`.
- A song is skipped when both WAV and report exist and the report's
  `source_sha256` matches the current YAML file. Changing the YAML,
  deleting the WAV, or deleting/corrupting the report causes a new
  render.
- A broken YAML does not stop the others. The summary lists
  rendered, skipped, and failed files; failures include the exact
  error message.
- Exit code is 0 when nothing failed, including an empty inbox, and
  1 when at least one file failed.
- `PLAY_AFTER_RENDER = False` at the top of the script is the
  default. Setting it to `True` plays the newest rendered or skipped
  song after the batch, chosen by YAML modification time. Playback
  failure only prints a note; rendered WAV files remain valid. On
  the phone, playback needs the Pydroid Run button.
- `pygame` is imported opportunistically so Pydroid detects the SDL
  environment. Rendering works without pygame.

### 6.4 Playback backends

Playback always renders a WAV first. Backends are tried in this
order, and if one fails to start, the next is tried:

1. Android MediaPlayer via `jnius`
2. `androidhelper` (SL4A)
3. `pygame.mixer` (optional; recommended phone path via Run button)
4. Android intent via `am start` (opens a player app)
5. Desktop players if present: `ffplay`, `mpv`, `aplay`, `paplay`,
   `afplay`, `termux-media-player`

The successful backend name is printed. If every backend fails, the
error lists each route tried under `tried:`, adds a hint for known
Pydroid cases, and names the rendered WAV path. The WAV is kept.

Generated WAV naming and storage:

- Default folder: `generated/` in the project folder.
- Override per command with `--generated-dir`, or for the
  environment with `OHRINATOR_GENERATED_DIR`.
- File names are descriptive and timestamped, for example
  `proof_song_20261219-100501.wav` or
  `preview_meow_additive_E5_20261219-100501.wav`. Collisions get a
  numeric suffix.
- `--keep-wav PATH` writes to a fixed path instead.
- If the generated folder is not writable, a temp WAV is used and
  deleted after playback; the output says so. Kept WAV files are not
  deleted automatically.

### 6.5 `pydroid_play.py`

`pydroid_play.py` is the phone playback launcher:

- Open it in Pydroid and run it with the Run button.
- With no arguments, it plays `examples/proof_song.yaml`.
- A single YAML path argument is treated as a play command.
- CLI-style arguments are passed through, for example a `preview`
  or `play` command.
- Rendered WAV files land in `generated/` next to the script unless
  playback options say otherwise.
- `pygame` is imported at the top so Pydroid starts the SDL
  environment. Unlike `render_all.py`, this launcher expects pygame
  to be installed.

For normal song rendering on the phone, prefer `render_all.py`. Use
`pydroid_play.py` when direct playback from Pydroid is the goal.

---

## 7. Suno demo brief

A wrapper song doubles as a demo for a Suno song because its
structure is readable: title, tempo, sections, instruments, and
chords are all in the YAML. After presenting a finished song, an LLM
agent should ask whether the user also wants a Suno demo brief,
unless the user already asked for one. This needs no code; it is
documentation of how to use existing output.

A Suno demo brief contains:

- **Title**
- **Genre**
- **Key**
- **BPM**
- **Chord progression**
- **Sections with bar counts**, read from the YAML `sections` list
  when present, with bracket tags on their own lines ready for
  Suno's lyrics field
- **Instruments and their roles per section**
- **A copy-ready Suno style prompt** describing the instrumentation
  and feel
- A note that Suno treats bracket tags as guidance, not exact timing,
  so section lengths are approximate in the Suno result

Shape of the section part:

```text
[Intro]
4 bars – Rhodes chords and soft drums

[Verse]
8 bars – Rhodes, electric bass, clean guitar, full kit

[Chorus]
8 bars – add strings and synth lead
```

Keep the key and chord progression from the composition notes. If
the YAML has no `sections` list, say the structure is estimated from
the events; do not present a reconstruction as exact.

---

## 8. Examples

Everything under `examples/` is validated by the test suite, so no
broken example can slip into the package.

### 8.1 Templates

| File | What it shows |
| --- | --- |
| `examples/proof_song.yaml` | “Proof-Slice Demo”, 12 bars, Am–F–C–G, Rhodes, electric bass, rock guitar, strings, synth lead, rock drum patterns; also the default song of `pydroid_play.py` |
| `examples/marbletone_extras.yaml` | The six MarbleTone instruments plus SFX |
| `examples/meow_and_sfx_pitch.yaml` | Additive Meow melody and SFX pitch ladders showing the resampling semantics |
| `examples/pt20_and_bells.yaml` | Gain listening sample: piano reference, eight PT-20 instruments, Church Bells, piano again |
| `examples/turbo_extras.yaml` | Listening sample for the five turbo voices: kalimba ostinato, glockenspiel accents, bassoon counter-line, cello line, reverse cymbal swells into Main/Outro |

### 8.2 Full example songs

Nine complete songs composed by different LLMs are collected in
`examples/songs/`, each with a provenance header in the YAML:

| File | Title | Composed by | Date | Notes |
| --- | --- | --- | --- | --- |
| `christmas_pop.yaml` | Candlelight and Cocoa | Muse (Käpt'n Käse) | 2026-12-19 | Christmas pop; has `sections` |
| `leipzig_groove_104.yaml` | Leipzig Groove 104 | Gemini | 2026-12-19 | Funk; validated first try |
| `connewitz_night_funk.yaml` | Connewitz Night Funk | Gemini | 2026-12-19 | Funk; validated first try |
| `katzenlicht.yaml` | Katzenlicht | Claude Haiku | 2026-12-19 | Validated first try |
| `keller_funk.yaml` | Keller-Funk | Claude Haiku | 2026-12-19 | Validated first try |
| `paris_nuit_2001.yaml` | Paris Nuit 2001 | Claude Sonnet | 2026-12-19 | French house, G major, 123 BPM, G–C–Am–D, 32 bars |
| `groovy_funk_groove.yaml` | Groovy Funk Groove | Grok | 2026-12-19 | Final corrected version; Grok rendered, found, and fixed its own syntax error and hot mix |
| `midnight_cowbell_funk.yaml` | Midnight Cowbell Funk | Antigravity | 2026-12-20 | 106 BPM, valid first try, has `sections`, uses 9 of 11 drum voices plus ghost snare |
| `abendlicht_groove.yaml` | Abendlicht Groove | Claude Sonnet | 2026-12-29 | From the text-bundle test; 108 BPM, Am–F–C–G, loopable |

Render any of them by copying the YAML into `inbox/` and running
`render_all.py`, or with the CLI `render` command.

---

## 9. Appendix: catalog

These tables are generated from `catalog.json`. A sync test compares
the instrument, drum, style, and SFX IDs in this appendix with
`catalog.json`, so the manual cannot silently drift from the catalog.
Use exact IDs in YAML and prompts. Instrument labels are accepted by
the validator and preview, but IDs are unambiguous and preferred.

### 9.1 Instruments

<!-- catalog-appendix:instruments:start -->
| Instrument ID | Label | Category |
| --- | --- | --- |
| `piano` | Piano | Keyboard instruments |
| `electric_piano` | E-Piano | Electric/electronic keyboard instruments |
| `organ` | Organ | Electric/electronic keyboard instruments |
| `rhodes` | Rhodes | Electric/electronic keyboard instruments |
| `acid_synth` | Acid Synth | Synthesizer |
| `electronic_strings` | Electronic Strings | Synthesizer |
| `legacy_pad` | Legacy Pad | Synthesizer |
| `synth_bass` | Synth Bass | Synthesizer |
| `synth_chords` | Synth Keys | Synthesizer |
| `synth_lead` | Synth Lead | Synthesizer |
| `synth_pluck` | Synth Pluck | Synthesizer |
| `techno_synth` | Techno Synth | Synthesizer |
| `meow_additive` | Additive Meow | Synthesizer |
| `chip_bass` | Chip Bass | Digital/Chiptune |
| `chip_keys` | Chip Keys | Digital/Chiptune |
| `chip_synth` | Chip Synth | Digital/Chiptune |
| `church_bells` | Church Bells | Digital/Chiptune |
| `ek001_banjo` | EK-001 Banjo | Digital/Chiptune |
| `ek001_flute` | EK-001 Flute | Digital/Chiptune |
| `ek001_guitar` | EK-001 Guitar | Digital/Chiptune |
| `ek001_horn` | EK-001 Horn | Digital/Chiptune |
| `ek001_music_box` | EK-001 Music Box | Digital/Chiptune |
| `ek001_organ` | EK-001 Organ | Digital/Chiptune |
| `ek001_piano` | EK-001 Piano | Digital/Chiptune |
| `ek001_violin` | EK-001 Violin | Digital/Chiptune |
| `clean_guitar` | Clean Guitar | String instruments |
| `electric_bass` | E-Bass | String instruments |
| `contrabass` | Kontrabass | String instruments |
| `bossa_guitar` | Nylon Guitar | String instruments |
| `rock_guitar` | Rock Guitar | String instruments |
| `strings` | Strings | String instruments |
| `flute` | Flöte | Wind instruments |
| `saxophone` | Saxophon | Wind instruments |
| `voice_aah` | Voice AAH | Other instruments |
| `xylophone` | Xylophon | Other instruments |
| `pt20_piano` | PT-20 Piano | Casio PT-20 (reconstruction) |
| `pt20_organ` | PT-20 Organ | Casio PT-20 (reconstruction) |
| `pt20_flute` | PT-20 Flute | Casio PT-20 (reconstruction) |
| `pt20_guitar` | PT-20 Guitar | Casio PT-20 (reconstruction) |
| `pt20_violin` | PT-20 Violin | Casio PT-20 (reconstruction) |
| `pt20_harpsichord` | PT-20 Harpsichord | Casio PT-20 (reconstruction) |
| `pt20_horn` | PT-20 Horn | Casio PT-20 (reconstruction) |
| `pt20_banjo` | PT-20 Banjo | Casio PT-20 (reconstruction) |
| `mt70_chorus` | MT70 Chorus | MarbleTone (MT-70) |
| `mt70_jazz_organ_1` | MT70 Jazz Organ 1 | MarbleTone (MT-70) |
| `mt70_wood_wind` | MT70 Wood Wind | MarbleTone (MT-70) |
| `mt70_xylophone` | MT70 Xylophone | MarbleTone (MT-70) |
| `casio_honky_tonk` | Casio Honky Tonk | MarbleTone (Casio) |
| `violin_bowed` | Violin | MarbleTone (Violin) |
| `kalimba` | Kalimba | Other instruments |
| `glockenspiel` | Glockenspiel | Other instruments |
| `bassoon` | Bassoon | Wind instruments |
| `cello` | Cello | String instruments |
| `reverse_cymbal` | Reverse Cymbal | Other instruments |
<!-- catalog-appendix:instruments:end -->

### 9.2 Drums

Pattern rows and events use the drum ID. Variant voices are
individual events with the option shown.

<!-- catalog-appendix:drums:start -->
| Drum ID | Voices | Event option |
| --- | --- | --- |
| `kick` | kick | – |
| `snare` | snare, ghost snare | `ghost: true` for ghost snare |
| `rim` | rim | – |
| `cowbell` | cowbell | – |
| `clap` | clap | – |
| `hat` | hat closed, hat open | `open: true` for open hat |
| `tom` | tom high, tom mid, tom low | `pitch: high`, `pitch: mid`, or `pitch: low` |
| `crash` | crash | – |
<!-- catalog-appendix:drums:end -->

Drum styles:

<!-- catalog-appendix:styles:start -->
| Style ID |
| --- |
| `pop` |
| `rock` |
| `jazz` |
| `bossanova` |
| `techno` |
| `ek001` |
<!-- catalog-appendix:styles:end -->

Style `ek001` activates only kick, snare, closed hat, and cowbell.
The other styles can use all 11 voices plus ghost snare.

### 9.3 SFX

Every SFX accepts `pitch` (−24 to +24 semitones, default 0, in-game
sound). Additional parameters below are the only ones accepted for
that SFX; `frequency` is required where marked.

<!-- catalog-appendix:sfx:start -->
| SFX ID | Description | Extra parameters |
| --- | --- | --- |
| `pop` | Burst: noise pop with falling sine | `duration` (default 0.16, 0.01–10.0) |
| `collect_blip` | Rising double blip (620/930 Hz) | `duration` (default 0.18, 0.01–10.0) |
| `magnet_whirr` | Magnet whirr, 90 Hz with vibrato | `duration` (default 3.0, 0.01–10.0) |
| `high_tom` | High tom, pitch falls from 260 Hz | `duration` (default 0.22, 0.01–10.0) |
| `scare` | High squeak with vibrato | `duration` (default 0.2, 0.01–10.0) |
| `super_end` | Falling glide (superpower fizzles out) | `duration` (default 0.4, 0.01–10.0) |
| `wall_tick` | Short wall tick (1050/2600 Hz) | `duration` (default 0.06, 0.01–10.0) |
| `regrow_chime` | Soft bell at the given frequency | `frequency` (required, 20.0–12000.0); `duration` (default 0.55, 0.01–10.0) |
| `explosion_puff` | Filtered noise puff with bass thump | `duration` (default 0.38, 0.01–10.0) |
| `super_launch` | Rising launch sweep with noise | `duration` (default 0.55, 0.01–10.0) |
| `fanfare` | Victory fanfare (major scale from root, default F3) | `root` (default 53, 24–84) |
| `miss` | Falling miss tone | `duration` (default 0.2, 0.01–10.0) |
| `tone` | Game SFX (called from outside): sine + octave, decay Legacy game SFX. | `frequency` (required, 20.0–12000.0); `duration` (default 0.25, 0.01–10.0) |
| `bass_fart` | Game SFX (called from outside): wobbling bass Legacy game SFX. | `frequency` (required, 20.0–12000.0); `duration` (default 0.4, 0.01–10.0) |
<!-- catalog-appendix:sfx:end -->

---

## 10. Tests, sync rule, limits, and open points

### 10.1 Tests

Run the suite from the package folder:

```bash
python -m unittest discover -s tests -v
```

The suite currently contains **81 tests** and needs no extra test
framework. It covers:

- catalog counts and unique instrument IDs,
- note parsing and round-trips,
- YAML validation rules and error paths,
- sections validation and render-report times,
- deterministic rendering, normalization, gain calibration, drum
  styles, and all drum voices,
- MarbleTone extras (including MT-70 tuning within ±50 cents),
  turbo extras (kalimba, glockenspiel, bassoon, cello, reverse
  cymbal: catalog, velocity curve, determinism, sharp swell
  with hard cut and no tail),
  SFX pitch semantics, and Additive Meow,
- playback backends, generated files, preview validation, and
  `pydroid_play.py`,
- prompt-builder catalog sync, structure templates and
  self-containment,
- validation of every example YAML,
- `render_all.py` inbox behavior,
- CLI exit codes,
- this manual's catalog appendix against `catalog.json`.

Run all tests before calling any package change done. If a test
fails, fix the change or the documented behavior; do not weaken a
test to hide drift.

### 10.2 Sync rule

The prompt builder, the human workflow, the agent briefing, and this
manual must evolve with the package. When functionality changes, the
same change updates:

- `prompt_builder.html`
- `render_all.py` when paths, output, or messages change
- `catalog.json`
- `schema.json`
- `AGENTS.md`
- `README.md`
- `MANUAL.md`, including the catalog appendix and test count
- the owner's Muse Space “Ohrinator Wrapper-API”, if reachable

Sync tests guard the prompt builder and this manual's appendix
against `catalog.json`. An external LLM that cannot edit the Muse
Space must document the change clearly and flag in its report when
the change affects what the Space shows, so the owner can update it.
Silent drift is a bug.

### 10.3 Limits and open points, honestly

- **Gain philosophy is open.** 53 of 54 instruments are
  RMS-calibrated to the same reference (the reverse cymbal is a
  peak-set transition effect), but perceived loudness still
  differs:
  Additive Meow and PT-20 instruments can sound too loud at equal
  RMS. The direction is not “align everything exactly”; songs are
  still mixed and mastered. For now, balance with track gain and
  velocity, keep Meow and PT-20 gains modest, and treat coarse
  outliers as a listening decision, not an automatic rewrite.
- **Church Bells tuning.** `church_bells` is slightly out of tune
  and always was a bit. Leave it as is unless the owner decides
  otherwise; use it sparingly and not against clean tuned chords.
- **Fixed 4/4 and one tempo.** Sections assume four beats per bar.
  There are no tempo changes, ritardandi, or time-signature fields.
  A song ending is only as musical as its last written events plus
  ring-out; write a final chord or hit if the ending needs one.
- **Drum patterns start at beat 0.** No `start_beat` exists for
  patterns yet. Use rests, longer patterns, overlay events, or extra
  drum tracks.
- **Chat length limits.** A chat LLM without code access can write
  YAML only, and long arrangements may exceed message limits.
- **Playback is environment-dependent.** Rendering is portable;
  playing the WAV depends on the device. On Android, the Run-button
  path is the proven one; terminal playback may fail for SDL/JNI
  reasons that have nothing to do with the song.
- **GitHub Pages hosts the prompt builder** at
  https://pixelmodrecords-design.github.io/ohrinator-wrapper/prompt_builder.html.
  It is a static page from the public repository; rendering still
  happens locally or in an LLM with the package.
- **MCP and VS Code are parked.** No coding-agent interface beyond
  `AGENTS.md`, the CLI, and the files themselves is provided.
- **No package version stamp workflow.** `catalog_version` in
  `catalog.json` identifies the catalog, but a chat LLM cannot
  verify it has the newest package. If a prompt names fields the
  bundle schema does not know, the bundle is probably outdated.

---

## 11. Troubleshooting

### Pydroid: `No JNIEnv available in Terminal`

The `jnius` route needs an Android Java environment that Pydroid's
terminal does not provide. This affects playback only. Render with
`render_all.py`, or play through `pydroid_play.py` with the Run
button. The rendered WAV in `rendered/` or `generated/` is valid.

### Pydroid: SDL_main error from pygame

`pygame.mixer.init()` in the terminal fails because no SDL activity
runs there. Start the script with the Run button so Pydroid starts
the SDL environment. `pydroid_play.py` exists for exactly this.
`render_all.py` renders in the terminal too, but its optional
playback switch also needs the Run button on the phone.

### Pydroid: `am start` activity failure

The Android intent route can fail at the activity service on the
tested device. Use the Run-button pygame path or play the rendered
WAV with a player app. Do not debug the YAML for this message.

### Missing `numpy` or `yaml`

Validation and rendering need `numpy` and `PyYAML`:

```bash
pip install numpy PyYAML
```

In Pydroid, use the Pip menu if the terminal command is awkward.
`ModuleNotFoundError: No module named 'yaml'` means PyYAML is the
missing package; the import name is `yaml`.

### Missing `pygame`

Only playback and `pydroid_play.py` need pygame. Validation,
rendering, `render_all.py`, catalog, schema, and the prompt builder
work without it. Install it only if direct playback is wanted:

```bash
pip install pygame
```

### Validation error with a path

Read the path and fix that exact track/event. Common cases:

- Unknown instrument, drum, style, or SFX: use an ID from
  `catalog.json` or chapter 9. Do not invent names.
- Unknown note: use names like `C4`, `F#3`, `Bb2`, or MIDI 0–127.
  `H` is not valid.
- Unknown key: remove it. Only documented fields exist.
- `note` and `chord` both present, or neither: choose exactly one.
- Missing `frequency`: `tone`, `bass_fart`, and `regrow_chime`
  require it.
- Parameter on the wrong SFX or drum: remove it or move it to the
  right event type.
- Section overlap or section beyond song end: check 1-based
  `start_bar`, `bars`, and the actual last event.
- Empty track: every track needs at least one event; a drum track
  may get its events from a pattern.

The CLI exits with code 2 for validation errors. Fix all listed
errors, then validate again; the validator reports several problems
in one run.

### Warning about silent `ek001` voices

Style `ek001` only sounds kick, snare, closed hat, and cowbell.
Other voices are warnings, not errors, and those hits are silent.
Either accept the reduced kit or switch style.

### Mix sounds hot, clipped, or squashed

Check `normalization_gain` in the report. If it is clearly below
1.0, the mix was too hot before peak scaling. Lower track gains,
reduce velocities, and give Meow and PT-20 tracks extra headroom.
Normalization only prevents peak overflow; it does not repair
balance.

### Song ends abruptly

The renderer adds ring-out, not a musical ending. Write a final
chord, hit, or SFX event, lengthen the last notes, or add an outro
section with real events. There is no ritardando field.

### Long YAML does not fit in a chat message

Shorten the song, use drum patterns instead of hundreds of hits,
write compact flow-style events, or split composition across
messages and assemble the file locally. A chat LLM that truncates
YAML mid-track has hit a transport limit, not a format limit; do not
render the truncated text as if it were complete.

### Prompt names a field the bundle does not know

The bundle is older than the prompt or package. Rebuild or re-fetch
the bundle from the current package, or tell the LLM to preserve the
unknown structure as a comment and compose with the fields its
schema knows. Never invent a field to make the prompt fit.

### Playback fails but rendering worked

Read the `tried:` list in the error. It names every backend that was
attempted and why it failed. The WAV path is printed and the file is
kept; play it with any player. On a PC, installing one of the
desktop players or pygame adds a backend. On the phone, use the Run
button.

### `render_all.py` says a song was skipped

The YAML hash matches the report and the WAV exists, so nothing
changed. Edit the YAML, or delete the WAV/report pair in `rendered/`
to force a re-render.
