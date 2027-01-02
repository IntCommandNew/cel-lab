# CelLab - Sprint Planning

Each laboratory deliverable is treated as the end of a sprint. Laboratories are held on **Fridays**
(L6 = Friday 6 November 2026, earlier/later labs one week apart).

## Calendar

| Lab | Date | Event |
| --- | --- | --- |
| L1 | Fri 2 Oct 2026 | Introduction |
| L2 | Fri 9 Oct 2026 | Project presentation |
| L3 | Fri 16 Oct 2026 | **Deliverable 1** - team & technical solutions (done) |
| L4 | Fri 23 Oct 2026 | Written test 1 |
| L5 | Fri 30 Oct 2026 | Discussion of Deliverable 2 |
| L6 | Fri 6 Nov 2026 | **Deliverable 2** - automaton model, storage & recovery |
| L7 | Fri 13 Nov 2026 | Written test 2 |
| L8 | Fri 20 Nov 2026 | Project progress check |
| L9 | Fri 27 Nov 2026 | Discussion of Deliverable 3 |
| L10 | Fri 4 Dec 2026 | Written test 3 |
| L11 | Fri 11 Dec 2026 | **Deliverable 3** - dataset + NN/RL experiment |
| L12 | Fri 18 Dec 2026 | Discussion of Deliverable 4 |
| - | 21 Dec - 3 Jan | Winter break |
| L13 | Fri 8 Jan 2027 | **Deliverable 4** - natural-language parsing |
| L14 | Fri 15 Jan 2027 | **Final presentation & evaluation** |

## Sprints at a glance

| Sprint | Dates | Length | Goal / deliverable |
| --- | --- | --- | --- |
| 1 | -> 16 Oct 2026 | - | D1: team & technical solutions - **done** (presented separately) |
| 2 | 17 Oct -> **6 Nov 2026** | 3 weeks | D2: automaton model, engine, storage & recovery, tested on 2-3 automata |
| 3 | 7 Nov -> **11 Dec 2026** | 5 weeks | D3: dataset + NN experiment; also all 5 analysis questions and GUI v1 (shown at L8) |
| 4 | 12 Dec 2026 -> **8 Jan 2027** | 4 weeks (incl. break) | D4: deterministic NL parser integrated in the GUI |
| Release | 9 Jan -> **15 Jan 2027** | 1 week | Hardening, documentation, presentation |

The GUI and the analysis questions are not separate deliverables but are needed for the final grade,
so they are scheduled in Sprint 3 where there is the most time.

---

## Sprint 2 - Automaton model, simulation core & GUI preview (due L6, 6 Nov 2026)

**Deliverable:** world state and rules, experiment parameters, state storage and recovery; tested on
2-3 automata (read the current generation, apply the rules, produce the new state).

**Also in this sprint:** a first GUI that already has the main ideas and components of the final
one, so we can see how it looks, feels and works. Three ways to get an automaton definition (the
JSON that the natural-language parser will produce in Sprint 4): pick a preset, build it with a
form, or paste/upload a JSON. Every definition is validated, then it can be run.

Built in chunks; each chunk ends with passing tests and is checked before the next one starts.

- [x] Repository setup: structure, `pyproject.toml`, VS Code + Claude Code config, README, prompt
      log
- [x] **Chunk 1 - Model:** definition dataclasses + JSON load/save, validator (structural,
      reference, semantic checks with field paths), plain-English summary, presets (Game of Life,
      Brian's Brain, Rule 30, Forest Fire); unit tests
- [x] **Chunk 2 - Engine:** neighbour counting (Moore / von Neumann, wrap / fixed boundary),
      ordered rules, elementary (1D) rules, initial worlds (text grid, random with seed, centre
      cell); unit tests with known patterns (blinker, glider, Brian's Brain step, Rule 30 rows)
- [x] **Chunk 3 - Simulation & storage:** experiment parameters, history modes (all / every k /
      final), generation hashes, save run folder, reload, resume; integration tests (save -> load
      -> resume equals an uninterrupted run)
- [x] **Chunk 4 - GUI shell & definitions:** theme, layout, preset picker, JSON paste/upload with
      validation messages, readable summary of the definition; Streamlit `AppTest` tests
- [x] **Chunk 5 - GUI definition builder:** form for grid, states, neighbourhood and rules that
      produces the JSON (preview + download); `AppTest` tests
- [x] **Chunk 6 - GUI run & inspect:** initial world, run parameters, run, grid viewer with
      generation slider, population chart, save / load runs; `AppTest` tests + manual check

## Sprint 3 - Analysis, GUI v1, dataset & NN (due L11, 11 Dec 2026)

**Deliverable:** a dataset of generations and a NN (or RL) experiment run on it.

*By L8 (20 Nov) - progress check:*

- [x] Analysis engine: state after N (with cycle jump-ahead), stability, pattern occurrence,
      cell count, cycle detection - with confirmed / not-found / not-applicable statuses
- [x] GUI playback (play / pause / resume / skip, editable delay) and saved runs browser
- [x] Streamlit GUI v1: refine the Sprint 2 preview (analysis form, design polish)
  - [x] Shell and design system: top navigation (Lab, Saved runs), run toolbar above the result,
        grid fits the window, places reserved for Describe / Analysis / Experiment; `DESIGN.md`
  - [x] Analysis form (*Analysis* tab): question picker, inputs, answers with status badges,
        "Show generation g", earlier answers saved with the run; `AppTest` tests
  - [x] *Draw* initial world: paint states on the grid (drag or keyboard), stored as text
        symbols shared with *Text*; custom component `ui/draw_widget.py`
- [x] More automata: Cyclic CA, Forest Fire, Voter, Crystal growth, SIR (deterministic) - all
      known automata (presets) now, SIR with the statement's rule (>= 2 infected neighbours)

*By L11 (11 Dec):*

- [x] Probabilistic rules with seeded RNG (stochastic Forest Fire / SIR) - engine done, presets
      moved to Sprint 4
- [x] Dataset generator script (`experiments/`), seeded and documented; sample committed
      (`make_dataset.py`, loader `cellab_dataset.py`, `baselines.py`, card `DATASET.md`;
      6 automata x 3000 runs x 64 steps, including Voter)
- [x] NN experiment: CNN learns transition rule; baselines; per-cell / per-grid / changed-cell
      metrics (rollout not done: the 1-step models are exact, see the report)
- [x] ~~Optional Q/A dataset from the analysis engine (stabilises? period?) + classifier~~
      Dropped: the labels are in the dataset (`cycle_start` / `cycle_period` per run), the
      optional classifier was not trained (decided 10 Dec 2026)
- [x] Experiment report `docs/EXPERIMENTS.md` (setup, results, conclusions, the training
      author's notes in section 8)
- [x] *Experiment* page: the committed weights run with NumPy (`cellab.neural`, no torch), the
      prediction next to the simulation; changed-cell accuracy of all 42 models
      (`experiments/evaluate_cnn.py`)

## GUI distinction track (Dec 2026 - Jan 2027, alongside Sprints 3 and 4)

**Goal:** the app is compared with the other teams' apps, so it must stand out. Every part of the
GUI gets the lab look that the eyepiece, the dishes and the notebook already have. One branch
and PR per step; each step updates `DESIGN.md` and `docs/DESIGN.md` sec. 11 and is checked in
screenshots at 1440x900, 1280x720 (projector) and 390 px.

Order: first the World tab, the screen people see first; then the shared pieces (messages) that
the later pages reuse; then the pages; the frame around them last, so it matches them.

- [x] **1. Stage controls:** playback in one row under the eyepiece, as the microscope's base:
      round knobs (previous, play/pause, next, skip to end), the generation slider as the focus
      track, the delay in a small popover; keyboard keys `j` `k` `l` `End`. Counts and chart come
      back above the fold at 1440x900.
- [x] **2. Chart recorder:** the population chart drawn as a recorder strip on graph paper, the
      current generation marked by the pen; the counts line as the recorder's legend.
- [x] **3. Lab messages:** errors, warnings, success notes, spinners and progress in the palette and
      in lab wording (alert colours were a known gap in `DESIGN.md`).
- [x] **4. Specimen label:** the Definition tab as the label of the slide: name, world, states as
      stain swatches, neighbourhood drawn, rules typed like a label.
- [x] **5. Build page:** the form as a protocol sheet (numbered steps, fields on lines); the drawing
      widget as preparing a slide (brushes as stain bottles).
- [x] **6. Shelf tools:** search and filter the saved runs (shelf labels), and discard a dish
      (delete a saved run, with confirmation; a storage function with tests).
- [x] **7. JSON printout:** the JSON tab as a printout from the lab's instrument.
- [x] **8. Frame:** navigation and tabs as notebook dividers or folder tabs; empty states (no run,
      no saved runs, no answers) as an empty bench with one sentence on what to do.
- [x] **9. Final pass:** consistency, contrast, keyboard use and reduced motion across all pages
      (known: the Build form's *Neighbours* choice overflows on a phone);
      screenshots for the README and the presentation.

## GUI polish round 2 (Dec 2026)

**Goal:** the parts still in plain Streamlit style get the lab look too: the run toolbar, the
*Initial world* step and the top navigation. Same workflow as the distinction track: one branch
and PR per step, `DESIGN.md` and `docs/DESIGN.md` sec. 11 updated, screenshots at 1440x900,
1280x720, 1000x800 (where the toolbar wraps) and 390 px.

Order: the toolbar first (it sits above the eyepiece, the first thing people look at); then the
step that feeds it; the frame around everything last, so it matches.

- [x] **1. Control panel:** the run toolbar as the incubator's control panel, a light enamel
      plate joined to the top of the result. The generation count is a counter window (dark,
      like the eyepiece, lamp-coloured tabular digits) with its steppers; *Run N generations*
      is the lit start key; *Continue* and *Save run* are plain keys; *Options* a small key at
      the end. A status lamp with one line says what the stage holds: *Not grown yet*,
      *Grown to generation 50, not saved* / *saved*, *Settings changed since the last run*.
      Designed wrapping at 640-1280 px: counter and Run on one line, the rest on the next;
      Options sits on the status line, never alone.
- [x] **2. Inoculation:** the *Initial world* step as inoculating the slide. The kind control
      with pictograms (*Random* scattered cells, *Centre cell* one cell, *Text* typed rows,
      *Draw* a brush); random shares labelled with their stain swatch and a *New seed* key
      (dice) beside the seed; *Text* written in the mono face on squared paper with the symbol
      key as stain chips (as on the catalogue card), and a hint instead of an error while
      it is blank; *Centre cell* with the state's swatch.
- [x] **3. Frame:** the top navigation and the step headings. The header as the edge of the
      bench: links with icons, the current page with an accent bar (the tabs' language), the
      step numbers of the left column drawn like the protocol's letters (in a circle), and the
      Saved runs page given the same heading style. Also reword the World tab's empty bench
      while the initial world is blank or invalid (now: "...once the automaton and initial
      world are valid"), so it says what to do next.
- [x] **4. Final pass:** the Build rules table's clipped column headers (known gap), contrast and
      keyboard check of the new pieces, reduced motion, README screenshots refreshed. Done: the
      rules table sizes its columns to their (shorter) headers; all new pairs measured (in
      `DESIGN.md`, "Do"); the control panel's keys got back a focus ring; on a phone the world
      kinds are set 2 x 2.

## Sprint 4 - Natural-language parsing (due L13, 8 Jan 2027)

**Deliverable:** parsing the natural-language description of an automaton.

**What the course requires** (`docs/SPECIFICATION.md`): the description is given in English, parsed
and validated; the GUI lets the user enter it (checked at L14, shown at L13); no AI/LLM calls in
the product; every prompt logged. Everything beyond that is ours, and the grade compares teams, so
the quality of the parser is what counts.

*Must have by L13 (8 Jan):*

- [x] Normaliser: case, punctuation, number words, spelling variants, verb & state synonyms
- [x] Templates: world size, boundary, states, neighbourhood, transition rules, conditions, presets
- [x] Error reporting with "did you mean" suggestions; reported defaults; no invented rules
- [x] Test corpus: >= 3 phrasings for each supported automaton + ambiguous/unsupported cases
      (`examples/automata/*.txt`)
- [x] GUI: *Describe* source in step 1 - text -> interpretation -> errors/warnings -> confirm/edit
      -> simulate

*Should have by L13 (may slip to the release week):*

- [x] Initial-world sentences (random density, centre cell, text pattern)
- [x] Canonical English (definition -> text, from `cellab.model.describe`) for confirmation &
      round-trip tests
- [x] Supported-language guide `docs/LANGUAGE.md` for users
- [x] Probabilistic rules in the parser ("with probability p") + stochastic Forest Fire / SIR
      presets (carried over from Sprint 3; the engine already supports them)

*Upgrades, planned for L13:*

- [x] **Rule shorthands:** Life-like rule strings (`B3/S23`, `B36/S23`), any elementary rule
      ("rule 110"), parameterised families ("cyclic automaton with 5 states and threshold 2")
- [x] **Live match highlighting:** in the *Describe* source, each recognised phrase marked with
      what it was read as (state, number, condition...), unread sentences underlined

*Upgrades for the release week, if time allows:*

- [x] **Two-way sync:** a definition built or loaded elsewhere shows up as editable English text
- [x] **Clarifying questions** instead of errors for known ambiguities ("neighbours: the 8
      surrounding cells or the 4 orthogonal ones?"), answered with buttons
- [x] Analysis questions asked in natural language ("how many alive cells after 50 steps?"); not
      for patterns, which are asked about with the form
- [x] Named patterns in the initial world ("a glider at row 5, column 5")
- [x] Freer wording: requests, more ways to list cell types, `->` rules, "people" for cells, Wikipedia's
      Life rules, clearer messages; tested with descriptions written beforehand
- [x] Leaving out a sentence that is not understood, with a button and a warning when it may be a rule
- [x] Everyday wording: "never die", "at least half", "does not have", fractions, a count that goes
      on from the sentence before, a question for a missing cell type, reasons for Langton's Ant &
      co.
- [ ] Typo tolerance: fuzzy matching of keywords and state names ("neighbors", "alvie")

## Release - Final presentation (L14, 15 Jan 2027)

- [x] End-to-end check of every example automaton through the GUI (2 January)
- [x] Performance limits (max grid size / generations) and clear messages when hit
- [x] Progress and *Stop* for long runs
- [x] Tests and style checks on GitHub for every pull request
- [x] More known automata: HighLife, Seeds and Wireworld, each with a starting pattern of its own
- [x] GIF export of a run, for the slides and the README
- [ ] *Stretch:* Langton's Ant or Sandpile
- [x] README: complete installation, configuration and usage; features of Sprint 4
- [x] README screenshots: retaken, with the *Describe* page (retake what still changes)
- [ ] PROMPTS.md complete for every member; AI usage section final
- [ ] Presentation slides + live demo script
