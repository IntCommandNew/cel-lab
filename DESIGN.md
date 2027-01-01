---
version: alpha
name: CelLab
description: "A light, restrained laboratory tool styled as a stained microscope slide, with three instruments that carry the theme: the World stage is a microscope eyepiece (dark body, round lit field, the grid inside it as a slide), the known automata and saved runs are petri dishes with their own cultures grown on agar, the analysis answers are written in a bound lab notebook, and the definition is a specimen slide with its catalogue card. Slide-glass page (#F3F5F8), white cover-slip surfaces, hematoxylin ink (#2E2A5C) for all text and the main living state, and methylene blue (#1F5FA6) as the single interface accent. Atkinson Hyperlegible Next for everything printed, Atkinson Hyperlegible Mono for JSON and state symbols, Patrick Hand for what is written by hand (the notebook, the slide label). Stain colours (eosin, orange G, light green) belong to cell states, never to controls."

colors:
  primary: "#1F5FA6"
  on-primary: "#FFFFFF"
  ink: "#2E2A5C"
  ink-muted: "#5C6178"
  ink-subtle: "#7A8094"
  canvas: "#F3F5F8"
  surface: "#FFFFFF"
  hairline: "#D5DAE3"
  hairline-faint: "#E1E5EC"
  chart-grid: "#E6E9F0"
  state-eosin: "#D9467A"
  state-orange-g: "#E8A33A"
  state-light-green: "#4F9D69"
  scope-body: "#17162B"
  scope-text: "#EEEBF8"
  scope-text-muted: "#B4B0CF"
  lamp: "#FFFEF8"
  lamp-edge: "#DDD3BA"
  agar: "#F0DFB4"
  dish-glass: "#C4CBD8"
  paper: "#FDFCF8"
  paper-ruling: "#E4EBF4"
  margin-rule: "#D98080"
  spine: "#2E2A5C"
  tape: "#F6EFCF"
  signal-error: "#B3263A"
  signal-error-bg: "#FBEDEF"
  signal-warning: "#A87410"
  signal-warning-bg: "#FBF3E0"
  signal-success: "#2E7A48"
  signal-success-bg: "#EAF4ED"
  signal-info: "#1F5FA6"
  signal-info-bg: "#EAF1FA"

typography:
  page-step:
    fontFamily: Atkinson Hyperlegible Next
    fontSize: 1.35rem
    fontWeight: 700
    lineHeight: 1.2
  stage-title:
    fontFamily: Atkinson Hyperlegible Next
    fontSize: 1.15rem
    fontWeight: 700
  body:
    fontFamily: Atkinson Hyperlegible Next
    fontSize: 1rem
    fontWeight: 400
    lineHeight: 1.5
  secondary:
    fontFamily: Atkinson Hyperlegible Next
    fontSize: 0.9rem
    fontWeight: 400
    textColor: "{colors.ink-muted}"
  data:
    fontFamily: Atkinson Hyperlegible Next
    fontSize: 0.9rem
    fontFeature: tabular-nums
  code:
    fontFamily: Atkinson Hyperlegible Mono
    fontSize: 0.85rem
  hand-lead:
    fontFamily: Patrick Hand
    fontSize: 1.6rem
    fontWeight: 400
    lineHeight: 1.25
  hand-body:
    fontFamily: Patrick Hand
    fontSize: 1.15rem
    fontWeight: 400

rounded:
  control: 4px
  stage: 6px
  swatch: 2px
  field: 50%

spacing:
  base: 4px
  group: 16px
  section: 20px
  page-top: 68px

components:
  top-nav:
    position: Streamlit header (st.navigation position="top")
    logo: src/cellab/ui/static/logo.svg
    typography: "{typography.body}"
    header: "{colors.canvas}", 1px "{colors.hairline}" edge and a soft lip of shade under it
    link: "{colors.ink-muted}"; current page "{colors.ink}", bold, 3px "{colors.primary}" bar
  step-number:
    size: 1.9rem circle, 1.5px "{colors.ink}" border, bold tabular numeral
    ready: filled "{colors.ink}", numeral white
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
    rounded: "{rounded.control}"
  button-secondary:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    border: 1px solid "{colors.hairline}"
    rounded: "{rounded.control}"
  stage:
    backgroundColor: "{colors.surface}"
    border: 1px solid "{colors.hairline}"
    rounded: "{rounded.stage}"
    padding: 1.1rem 1.25rem 1rem
  eyepiece:
    backgroundColor: "{colors.scope-body}"
    textColor: "{colors.scope-text}"
    height: clamp(18rem, 100vh - 34.25rem, 46rem)
    field: round, "{colors.lamp}" to "{colors.lamp-edge}", graticule ticks outside it
    content: name and generation in the top corners (a strip above the field when narrow), scale
      bar and grid size in the bottom ones
  petri-dish:
    size: 5.5rem
    rim: "{colors.dish-glass}"
    agar: "{colors.agar}"
    selected: 2px "{colors.primary}" ring outside the rim, name in bold
  control-panel:
    backgroundColor: "#FFFFFF to #EDF0F5, an enamel plate with four screws"
    border: 1px solid "#C9CFDA"
    rounded: "{rounded.stage}"
    status-line: lamp (unlit, lamp amber, green, warning ring) + sentence, Options at the end
    keys: Generations printed on the plate, counter window "{colors.scope-body}" with digits
      "#FFF3CF" in Atkinson Hyperlegible Mono, Run (primary), Continue, Save run
  swatch:
    size: 0.95em
    border: 1px solid "{colors.ink-subtle}"
    rounded: "{rounded.swatch}"
---

# CelLab - design system

## Overview

CelLab is an **Operate** surface: students, the team and the course evaluators come to define a
cellular automaton, run it and question the result, often on a projector. The tool should
disappear into that task. Legibility from the back of a room beats density, and familiar
Streamlit controls beat invented ones.

The visual world is a **microbiology lab**: the subject is literally cells, so the palette comes
from histology stains instead of a generic app kit, and the two places where the work happens are
drawn as the instruments everyone recognises from a biology lab: one to look (the eyepiece), one
to choose (the dishes), one to record (the notebook).

**Signature move: the eyepiece.** The World stage is the view down a microscope: a dark body, a
round lit field with a ring of graticule ticks, and the grid inside it like a slide, drawn as an
exact pixel image in the states' own colours. A first-time visitor should read "microscope" before
reading a word. When a new automaton is placed on the stage, the field lights up and the slide
comes into focus (once; never during playback).

**Second move: petri dishes.** The known automata are a row of petri dishes seen from above, each
with its own culture grown on amber agar (the automaton run from its default world). The picture
says what the automaton does before its name is read. Saved runs sit on a shelf of the same
dishes, each showing what grew in that run (its last generation).

**Third move: the lab notebook.** Answers to the analysis questions are written on a page of a
bound lab notebook: squared paper, a cloth spine with stitching, a ruled margin with the entry
numbers in it, a header filled in like a form (experiment, run, date), and prints of the slides
taped in. What the experimenter wrote (the header's values, entry numbers, questions, answers)
is in Patrick Hand, a print handwriting that is upright and unjoined, so it reads as written
without losing legibility; the printed form (labels, badges, buttons, captions, figure labels)
stays Atkinson Hyperlegible.

Everything around the three instruments stays quiet: plain controls on slide glass.

### Key characteristics

- One accent, methylene blue `{colors.primary}`, for the primary action, selected controls,
  focus and links. Never red: red means an error.
- All text in hematoxylin `{colors.ink}`; secondary text in `{colors.ink-muted}`.
- One print family (Atkinson Hyperlegible), chosen for distinct digits: counts are read from a
  distance. The notebook adds one handwriting face (Patrick Hand) for what is written in it.
- Restraint: no cards, all-caps labels or emojis. Gradients and shadows are allowed only where
  they describe light, glass or paper in the three instruments (the eyepiece's field, the
  dishes, the notebook's ruling and taped prints).

This file is the design system (tokens, components, rules). The behaviour of each screen is in
`docs/DESIGN.md`, section 11. Theme values live in `.streamlit/config.toml`; the few CSS rules the
theme cannot express live in `src/cellab/ui/components.py`. Keep all three in step.

## Colors

### Interface

- **Methylene blue** (`{colors.primary}`): primary buttons, selected segmented controls, focus,
  links. White text on it is about 6.5:1.
- **Hematoxylin** (`{colors.ink}`): all text and headings.
- **Ink muted** (`{colors.ink-muted}`): captions, stage status ("Generation 12 of 50"), counts
  labels. 5.6:1 on the canvas, 6.1:1 on white.
- **Graticule** (`{colors.ink-subtle}`): swatch borders and other non-text marks only (3.6:1,
  below the 4.5:1 needed for text).

### Surfaces

- **Slide glass** (`{colors.canvas}`): the page background, and the default "dead" cell colour.
- **Cover slip** (`{colors.surface}`): input fields, code blocks and the stage.
- **Hairline** (`{colors.hairline}`): borders, step separators, chart axes.
- **Hairline faint** (`{colors.hairline-faint}`): cell lines inside the grid.

### Cell states (data, not interface)

`{colors.ink}` (living), `{colors.state-eosin}` (firing), `{colors.state-orange-g}` (fire),
`{colors.state-light-green}` (tree). Definitions may use any colour; these are the presets'
defaults. A state colour never styles a control.

### Instruments

- **Microscope body** (`{colors.scope-body}`, a hematoxylin black): the eyepiece around the
  field. Text on it in `{colors.scope-text}`; secondary text in `{colors.scope-text-muted}`
  (about 8:1).
- **Lamp** (`{colors.lamp}` to `{colors.lamp-edge}`): the lit field, warm like a halogen lamp,
  so the cool slide-glass cells stand out as a slide placed on it.
- **Agar** (`{colors.agar}`) and **dish glass** (`{colors.dish-glass}`): the petri dishes. In a
  dish the default state is transparent, so only the grown cells show on the agar.

### Semantic

Errors, warnings, success notes and other notes (`st.error`, `st.warning`, `st.success`,
`st.info`) are **specimen tags**: the message on a tinted tag, a coloured tab on its left with a
punched hole (with a reinforcement ring) and the kind's icon in white (*report*, *warning*,
*check_circle*, *info*), the left corners clipped like a tag. Colours (`{colors.signal-*}`) are set
in the theme (`redColor`, `yellowColor`, `greenColor`, `blueColor` and their background and text
variants, plus orange, violet and gray for badges), deep and slightly cool so they sit with the
stains; each text colour is at least 7:1 on its background. Each message has a title or a
sentence that names the problem and the fix. Spinners say what is happening in lab words
(*Growing 50 generations...*, *Looking through the generations...*) and are drawn as a petri dish
whose ink arc sweeps round (it stands still with reduced motion).

## Typography

- **Atkinson Hyperlegible Next** 400 / 700 for everything printed; **Atkinson Hyperlegible Mono**
  for JSON, state symbols and code. Loaded from Google Fonts; without internet the system sans is
  used.
- **Patrick Hand** 400 only for handwriting: the notebook and the specimen slide's label
  (`{typography.hand-lead}` for the
  answer's first sentence and the entry numbers, about 1.2-1.3rem for header values and
  questions, `{typography.hand-body}` for the rest of an answer). Never on controls. Loaded with
  `@import` in the page CSS; falls back to Atkinson Hyperlegible. A handwriting face is set
  larger than the print face to look the same size, and never in bold (it has no bold).
- Fixed rem scale (product UI): step headings `{typography.page-step}`, stage title
  `{typography.stage-title}`, body 1rem, secondary 0.875-0.95rem.
- Numbers that change (generation, counts) use tabular figures so they do not jitter.
- Sentence case everywhere ("Saved runs", "Run 50 generations"), never title case or all caps.

## Layout

### Shell

```text
[logo] Lab | Saved runs                     <- top navigation (st.navigation, position="top")
```

- The header is the front edge of the bench: slide glass with a hairline and a soft lip of shade
  under it, so the page reads as lying on the bench below it. The page links are muted ink with
  their icons; the current page is ink, bold, and underlined by a 3px accent bar (the result
  tabs' language: the open tab has a 3px accent edge). Hover: a grey bar. Focus: 2px accent
  outline.
- The logo (`static/logo.svg`) is a petri dish seen from above (rim and inner wall) with a glider,
  the best-known pattern of the Game of Life, growing in it, and the wordmark drawn as outlines,
  so it looks the same without the web font. The favicon (`static/mark.svg`) is the dish alone.
- Pages are scripts in `src/cellab/ui/app_pages/`; `app.py` is only the entry point.
- **Where new features go** (decided now so the layout does not have to change again):
  - Natural-language input (Deliverable 4): a fourth source, **Describe**, first in the
    Automaton step's source control (done in Sprint 4; Known automata stays the default).
  - Analysis questions: the **Analysis** tab after World in the result tabs, working on the run
    that is shown (done in Sprint 3).
  - Neural-network results (Deliverable 3): an **Experiment** page in the top navigation.

### Lab page

```text
1 Automaton                           o Grown to generation 50, not saved      [Options]
                                      Generations [#50#] [Run 50 generations] [Continue] [Save run]
  [Describe|Known automata|Build|JSON]  World | Analysis | Definition | JSON
  (o)  (o)  ((O))  (o)                +-------------------------------------------+
  Brian's  Forest  Life  Rule 30      | Game of Life  .-----.  Generation 12 of 50|
  ^ petri dishes, Life selected       |               /  +----+ \                 |
  [Edit in the form] [Edit as JSON]   |  eyepiece    |   |GRID| |   (dark body,   |
2 Initial world                       |               \  +----+ /   round field)  |
  [Random|Centre cell|Text|Draw]      | |---| 5 cells   '-----'      40 x 30 cells|
  shares, seed / state / text         |-------------------------------------------|
                                      | (<) ((>)) (>) (>|) --o-------- [0.3 s v]  |
                                      | Cells: [] dead 823  [] alive 377          |
                                      | 600 |##grid##~~~ink~~~|pen ..faded..      |
                                      |   0 +--+--+--+--+--+--+--+--+--+--+       |
                                      +-------------------------------------------+
```

- Left column (2/5, or 3/5 while building, because the tables need room): the definition steps,
  numbered because they are a real sequence. Each number sits in a circle like the protocol's
  letters; the circle fills with ink once the step is ready (a valid automaton, a valid world),
  so a glance shows how far the setup is. The fill is the cue, not colour (outline vs. solid),
  and a screen reader hears ", ready" after the title.
- The Saved runs page opens with its name as a heading in the same style, unnumbered (the shelf
  is not a step).
- Every page has one main heading (`h1`); the steps are `h2`. The Lab's is for screen readers only
  (`.cl-sr`), because the steps already say what the page is.
- Right column: the **control panel** (the run toolbar) first, so the main action sits next to
  its result and above the fold; then the result tabs; the stage is the World tab.
- The eyepiece is limited to the window height (`calc(100vh - 34.25rem)`), so the playback controls,
  the counts line and the population chart stay in view at 1440 x 900. The grid's corners touch the
  edge of the round field, so a grid is smaller than it would be on a flat stage (about 290 x 215 px
  for Life at 1440 x 900): the price of the instrument.
- Rarely changed run settings (which generations to keep, the seed for random rules) live in the
  **Options** popover at the end of the panel's status line.
- On a phone the columns stack in reading order: automaton, initial world, toolbar, result.

### Spacing

4px base. Tight inside a group (label to field), 16px between groups, a hairline plus 20px
between steps. More space above a heading than below it.

## Elevation and depth

Flat, except the three instruments. The stage is the only framed surface (hairline border, no
shadow); inside it the eyepiece runs to the stage's edges, its field glows softly on the dark
body and the slide casts a faint shadow on the lamp. The petri dishes sit on the page with a
small shadow, as glass on a bench, and so does the notebook page and each print taped into it.
Popovers and menus use Streamlit's own elevation.

## Shapes

Small radii: controls 4px (theme `baseRadius = "small"`), the stage 6px, swatches 2px. Circles
only for the instruments (the eyepiece's field, the petri dishes, the logo). No pills except
Streamlit's own.

## Components

- **Primary button**: one per area. On the Lab page it is *Run N generations*; on Saved runs it
  is *Open run*. Everything else is secondary, including *Ask* in the Analysis tab, because the
  toolbar's *Run* stays in view above it.
- **Segmented control** for 2-5 visible choices (source, world kind, edges, neighbours; the delay,
  inside its popover); segmented controls and chips wrap onto a second line instead of
  scrolling sideways, which hid options on a phone; four choices that do not fit one line (source,
  world kind) stand 2 x 2, never three and one. Beside a field they are as tall as it (2.5rem);
  select boxes for longer lists.
- **Control panel** (the run toolbar, `run_panel.run_toolbar`): the incubator's control panel,
  an enamel plate (white to `#EDF0F5`, a `#C9CFDA` edge, a screw in each corner, a small shadow)
  above the result tabs. Two lines. The status line: a lamp and one sentence on what the stage
  holds (`run_status`): unlit grey *Not grown yet*; lit in lamp amber *Grown to generation N,
  not saved*; lit green *..., saved*; a hollow `{colors.signal-warning}` ring *Settings changed
  since the last run*. The words carry the meaning; the lamp helps scanning. *Options* (small)
  sits at the end of the line, so the keys below never leave it alone on a line. Then the keys:
  *Generations* printed on the plate (the field keeps it as its accessible name) beside a
  counter window, dark like the eyepiece (`{colors.scope-body}`, inset shadow) with bold mono
  digits `#FFF3CF` that glow faintly, wide enough for 10000; *Run N generations* as the lit key
  (primary, a slight bevel); *Continue*, *Save run* and *GIF* (a popover: speed, what it will show,
  *Download GIF*) as plain keys that press down 2px (not with reduced motion).
  Keyboard focus on the keys: a 2px accent outline. Tab order: *Options*, counter, Run, Continue,
  Save run, GIF (the last three only once there is a run).
  After *Open run* the panel itself has the focus. The keys have 0.5rem of room at the sides, so all
  four stay on one row at 1440 px up to 10,000 generations. The counter with Run, and Continue with
  Save and GIF, are groups: a narrow column wraps between them.
  On a phone the status sentence wraps beside *Options*.
- **Stage**: the World tab's content on white; it holds the eyepiece, the playback controls and
  the counts line.
- **Eyepiece** (`run_panel.show_scope`): the dark microscope body, full width at the top of the
  stage. In it a round lit field (`--d`, the largest circle that fits) with fine graticule ticks
  just outside it, a longer one every 30 degrees; the grid sits in the field as a slide whose
  corners touch the edge. The automaton name (bold) and the generation status are in the top
  corners; a scale bar (a round number of cells, about a fifth of the width or less, like the
  bar on a micrograph) and the grid size are in the bottom ones. A long name takes two lines at
  most beside the field, then ends in "..."; the whole name is its tooltip. When the eyepiece is
  narrower than 40rem the name and the generation move to a strip of their own above the field
  (one line, a hairline under it; the name is cut first), so text never lies on the bright field;
  the body is taller there (at least 20.4rem, 22.5rem on a phone) to keep the field's size. When
  it is nearly square the field also leaves room for the scale and size under it. A 1D automaton's
  space-time picture keeps the slide's final size and fills downwards while it plays.
- **Microscope base** (`run_panel._stage_controls`): playback in one row on a dark band joined
  to the bottom of the eyepiece, full width. Round knobs, icon only: previous, play/pause (larger,
  lit like the field: lamp gradient, dark icon, soft glow), next, skip to the end. Their text
  label stays the accessible name (hidden by CSS); the tooltip gives it with the keyboard key:
  `j` previous, `k` play/pause, `l` next, `End` skip (Streamlit only allows letters, digits and
  named keys). The generation slider is the focus track: a pale track, a lamp-coloured thumb, a
  graduation of fine ticks under it, no number on the thumb (the eyepiece's corner shows it).
  While playing it becomes a progress bar in the same colours. The delay is a small pill
  (timer icon, *0.3 s*) that opens a popover with the segmented control. In a stage
  under 32rem (a phone, a tablet) the track takes its own line above the knobs. Focus ring on the
  dark band, also around the slider's thumb: `#9CC3F0`.
- **Focus moment**: when a new automaton is placed on the stage, the field lights up (0.7 s) and
  the slide comes into focus from a blur (1.2 s). Only then: not on every run, not during
  playback, and not at all with reduced motion.
- **Petri-dish picker** (known automata): a `st.radio` drawn as a row of dishes (it wraps), each
  level with its row whatever the length of its name, with its culture: the automaton grown from
  its default world, a square patch of the generation (from the 4th to the 24th) showing the most
  states, so a fire is caught while it burns; 1D automata show their space-time triangle. The
  radio's circle is hidden; the selected dish has an accent ring and a bold name; keyboard focus
  is a 2px accent outline. Being a real radio group, it keeps arrow-key navigation, screen-reader
  names and `AppTest` support.
- **Order slip** (*Describe*, `ui/order_slip.py`): a lab order form with a tear-off copy, on paper
  `#FFFEFB` with 2px corners. The user writes on the ruled top half: the text area's lines
  (`#D5DFEC`) are exactly one line of text apart (1.8rem) and scroll with it; its outline is
  `#7A8094` (3.9:1). The character counter has its own room under the sheet, never on the last
  line. The typed text stays in Atkinson Hyperlegible, because it is a control. Under a
  dashed perforation (`#9AA6BC`) with a notch at each edge is the lab's copy, tinted like carbon
  paper (`#EDF2F9`): *Your text* with the lab's marks, *How it was read* (cell types with their
  stain swatches, world, neighbours, rules as a numbered list) and, below a hairline, *Filled in for
  you*. Muted text on the tint is 5.4:1. Errors and warnings are the usual message tags, on the
  copy. Last on the copy is the expander *As a complete description*: a muted line and the text in a
  code block (mono, wrapped, with its copy button); closed at first, because the reading above
  already says the same. *Bring back my text* (undo icon, plain key) stands right under the field,
  only while there is a text to bring back. While nothing is written there is no copy, only the
  examples to start from.
- **Questions** (on the slip's copy): the usual message tag, one per question, and right under it
  the answers as plain keys in a row that wraps; a long answer wraps inside its key, never cut off.
  No answer is highlighted: the slip does not suggest which one is meant. Leaving a sentence out is
  always the last key and looks like the others; what may be lost is said in the message, not by a
  colour. *Undo the last answer* looks and stands like *Bring back my text*.
- **Marks on the text** (*Your text* on the slip): each kind has a pale tint and its own underline,
  so colour is never the only cue: automaton and name white with a double ink line, cell types pink
  `#F8DEE8` solid, world green `#D9EBDD` dotted, rule violet `#DAD8EF` thin, condition amber
  `#F9E5BE` dashed, chance clay `#F6D8C8` with a double orange-brown line (`#A1481A`), start teal
  `#CDE9EC` thick, to fix `#FBDDE1` with a wavy error-red line. The legend under the text shows only
  the marks in use. A long text scrolls inside 15rem and can be focused by keyboard.
- **Shelf of dishes** (Saved runs page): the same dish radio, one dish per saved run (newest
  first), showing the run's last generation as a centred square (1D runs: the generations leading
  up to it, time downwards). Under each dish three lines: the automaton's name (body size, bold
  when selected), then generations and date (small). Labels must be unique, because the browser
  matches a radio option by its text: a repeated label gets " (2)". A name over 40 characters is
  shortened with "...", and a long word breaks inside its label. *Open run* under the shelf.
- **Result tabs** (World, Analysis, Definition, JSON): index dividers, each in the material of
  what it holds and with its icon (Material Symbols): World the microscope body (`#24223D`,
  light text, *biotech*), Analysis notebook paper with a sliver of the margin rule
  (*edit_note*), Definition slide glass (*label*), JSON green-bar paper (*receipt_long*). Rounded
  top corners, no bottom edge, standing on a hairline. Closed tabs are faded (0.72); the open one
  is opaque, taller, bold, with a 3px accent top edge, so the choice never depends on colour
  alone. Streamlit's sliding underline is hidden. In a narrow column the icons drop so all four fit,
  and the margin rule moves to the edge, clear of the label.
  Icons drawn with CSS `content` get an empty alternative text (`/ ""`), or a screen reader would
  read their names (*biotech*); the message tags' icons too.
- **Empty states** (`ui/bench.py`, `components.empty_bench`): an empty bench. A dashed outline
  on a faint white wash holds a line drawing (muted ink, decorative, no alt text) of the empty
  object that will hold the result, standing on a bench line: a blank slide (World, Definition),
  a closed notebook (Analysis), a blank printout (JSON), an empty petri dish (Saved runs). Under
  it the one sentence that says what to do, centred.
- **Printout** (JSON tab): the checked definition printed on continuous computer paper. Paper
  `#FFFEFB` with a small shadow; sprocket holes every 1.5rem down both margins behind dashed
  perforations; a printed header (*CelLab definition printout*, the file name and line count)
  over a dashed rule; then the JSON in one ink (`{colors.ink}`, keys bold, no syntax colours)
  on green-bar paper, a `#E3EEE2` bar every three lines (the code block's lines are 1.4rem, so
  the bars stay in step), long lines wrapped. It is Streamlit's code block, so the copy button
  stays; *Download JSON* sits above the paper.
- **Shelf tools** (Saved runs page): above the shelf a search field (*Find a run*, search icon,
  example in the placeholder) and the automaton chips drawn as typed paper shelf labels (square
  corners, paper `#FFFEFB`, Atkinson Hyperlegible Mono, a hairline shadow; picked: accent border
  and tint). The chips wrap rather than scroll sideways. *Discard run* sits beside *Open run* as
  a secondary button with a delete icon; its popover names the run and says the folder is
  removed for good, and only its confirm button is red (`{colors.signal-error}`): the one place
  a button uses the error colour, because it destroys data.
- **Protocol sheet** (*Build*): the form is a protocol held on a clipboard. The board is hardboard
  (`#A3825C`, a faint grain, rounded corners, a shadow) showing a narrow edge around the paper; a
  steel clip riveted to the board (a plate with two rivets and a lever on top) overlaps the paper's
  top edge, so it visibly holds the sheet. Two nested containers: the board (`clipboard`) and the
  paper (`protocol`). The paper: off-white `#FFFEFB`, a header (*Protocol*, and how to use it)
  closed by a 2px ink rule, then lettered sections A to E (*Specimen*, *Grid*, *States*, *Edges and
  neighbours*, *Rules*) behind dashed rules, each letter in a circle, with a hint line where useful.
  Letters, not numbers, because the sheet sits inside step 1 of the page. Text, number and select
  fields are written on lines (a 1.5px muted underline, no box, transparent on the paper; focus:
  accent underline 2px and a faint accent wash); tables and segmented controls keep their own look.
  The rules table has no fixed column widths: the grid sizes each column to its header
  (Streamlit's edit icon included), so no header is clipped. Its short labels read as a sentence
  across a row (*Cell in state* / *Becomes* / *When it has* / *Number* / *Neighbours in* /
  *Chance*; `builder.RULE_LABELS`, which messages quote) and fit all six columns at 1440px; the
  details are in each column's help.
- **Inoculation** (the *Initial world* step, `run_panel.world_section`): inoculating the slide.
  The source control shows a pictogram before each word (Material Symbols *grain* Random,
  *filter_center_focus* Centre cell, *keyboard* Text, *brush* Draw; hidden from screen readers).
  Below 480px the four kinds are set 2 x 2 (a 3 + 1 wrap left *Draw* alone on a line).
  *Random*: each *Share of ...* label starts with its state's swatch; *Seed* has a *New seed*
  key (*casino* icon) beside it; under the fields the mix as a strip of stain (one band per
  state, in proportion, the default state's share last, a `{colors.ink-subtle}` edge) and the
  same mix in words (swatch, name, bold percentage). *Centre cell*: one sentence with swatches
  (*One fire cell in the centre; the rest are empty.*). *Text*: the field is squared paper
  (`{colors.paper}`, `{colors.paper-ruling}` lines every 1.2rem, scrolling with the text) in
  Atkinson Hyperlegible Mono with one character per square (letter spacing fills the square);
  the example is a glider in the automaton's own symbols; under it the symbol key as stain
  chips (the catalogue card's), the default state marked. A blank field gets a muted hint
  (how to write the world, what fills the rest), not an error tag: nothing typed is not a
  mistake.
- **Drawing surface** (*Draw* initial world): preparing a slide. It replaces the grid on the
  stage. Above it one stain bottle per state (a small glass bottle filled with the state colour,
  a dark dropper bulb, the name and its number key); the bottle in use is lifted out of the rack
  and its button pressed (accent border, bold). The grid lies on a glass slide (the specimen's
  glass, drawn as a layer behind the canvas so the keyboard cursor keeps its place). The grid
  has the viewer's exact colours and hairlines; the keyboard cursor is a
  2px accent outline with a white halo, and a line under the grid names the cursor's cell for
  screen readers. *Clear* and *Start from* (a menu button) sit under it, then the counts line.
- **Counts line**: legend and counts in one: swatch in the real cell colour, state name, number.
- **Specimen** (Definition tab, `ui/specimen.py`, sized by a container query so a narrow
  column gets a less extreme slide and a smaller name): a microscope slide and its catalogue card.
  The slide is glass (3:1 like a 75 x 25 mm slide, cool gradient, a soft reflection that passes
  under the cover slip) with a frosted end (fine stippled texture) carrying the automaton's name
  and size handwritten, and the automaton's culture (grown from its default world, default state
  transparent) under a square cover slip. Below it the catalogue card: off-white `#FFFEFB`, typed
  in Atkinson Hyperlegible Mono, the name over a `{colors.margin-rule}` header rule, the
  description, then *World*, *Neighbours* (a small diagram: the cell in ink, the cells it counts
  in a tint of the accent `#8FB0D8`, beside the sentence) and *States* as stain chips (a square
  in the state colour with its text symbol on it, white or ink for contrast, then the name), and
  the rules as a numbered list on faint blue ruling. Below 640px the slide stacks (label above
  the cover slip) and the card's facts stack.
- **Chart recorder** (`ui/recorder.py`, the population chart): inside the stage, under the counts
  line (which is its legend), a strip of recorder paper `#FDFCF8` with perforated edges, a major
  grid `#C3CEDF` on round numbers (1, 2 or 5 x 10^k; about 10 divisions in time, 4 in cells) and a
  minor grid `#E8EDF4` (5 per division). The traces of the non-default states are inked in their
  state colours up to the pen and faded (28 %) after it; the pen is a muted arm across the paper
  at the generation on the stage, with a nib (state colour, white ring) on each trace. It follows
  the slider, the knobs and playback, so the ink grows while a run plays. The paper may run past
  the end of the run to the next grid line. Ink is an SVG image stretched over the plot (lines
  keep their width); pen, nibs and labels are HTML, so they keep their size on a phone, where
  every other time label is hidden. No hover values: the slider and the counts line give them.
- **Notebook** (Analysis tab): a page under the question bench. The bench has the text field *Ask in
  English* with its secondary key *Ask this* on one line, then the same question as a form (*Or
  choose a question*). Buttons that settle an unclear question sit under a message tag, as on the
  order slip. A typed question is quoted in its entry in `{typography.hand-body}`, muted, under the
  title it was read as. Paper `{colors.paper}` ruled in
  1.25rem squares (`{colors.paper-ruling}`), a 1.1rem cloth spine (`{colors.spine}`) with dashed
  stitching on the left, a double margin rule (`{colors.margin-rule}`) 2.5rem in; small shadow.
  Nothing is written on or left of the margin rule. Header: *Experiment* and *Date*, then *Run* and
  the number of answers, each value handwritten on an underline like a filled-in form, closed by a
  double rule. Entries, newest first, separated by faint rules; each entry's number (handwritten,
  muted) hangs between the margin rule and the text, on the question's baseline. Each entry: the
  question, handwritten, with its status badge on the same line, the answer's first sentence in
  `{typography.hand-lead}` (the answer is the headline, its numbers stay in the sentence), the rest
  in `{typography.hand-body}`, then *Show generation g in the World tab* as a tertiary button.
  Beside the text, a print of the slide taped in: white mount, tilted under 1 degree (alternating),
  a strip of `{colors.tape}` tape on the mount's wider top edge, never over the cells; drawn
  without cell hairlines (they shimmer when scaled), counted cells or the pattern's first match at
  full colour and the rest faded, the match outlined in the accent. Stability and cycles get a
  timeline drawn on the page instead (ink up to the repeat, accent ticks one per period, labels as
  HTML text so they keep their size on a phone). Below 640px the spine and margin narrow and the
  header stacks. Empty notebook: one sentence saying how to fill it.
- **Status badges**: Streamlit badges in semantic colours, never the accent: green *Answered*,
  orange *Not found within N generations*, grey *Not applicable* and *This seed only*. The words
  carry the meaning; the colour only helps scanning.
- **Messages**: errors name the field (`rules[0].to`) and the fix; warnings never block; empty
  states say what to do next ("Run an automaton on the Lab page and press Save run").
- **Prediction comparison** (Experiment page, `ui/experiment_page.py`): four plain slides in a
  row (two per row below 900px), white, a `{colors.hairline}` edge, cells sharp
  (`image-rendering: pixelated`), each with a caption saying what it is: the start, the simulated
  answer, the network's prediction, the mistakes. The mistakes slide is a map, not states: wrong
  cells in `{colors.signal-error}` (a wrong prediction is an error), cells that changed and were
  predicted right in a pale accent `#B9CBE3`, the rest `{colors.chart-grid}`; its caption counts
  both with swatches. Under the slides, four bordered metrics, then one muted sentence with the
  model's whole-test-split scores. No primary button: *New world* is secondary.

## Do's and don'ts

### Do

- Measure every new colour pair: text at least 4.5:1 and the edges of controls at least 3:1
  (the final pass raised the catalogue card's labels to `{colors.ink-muted}`, the protocol's
  field underlines to `#7A8094` and the slider track on the microscope base to 42 % white).
  Round 2's pieces, measured (worst background of a gradient): control panel status text
  `#5C6178` on `#EDF0F5` 5.4:1, plate label 11.5:1, counter digits `#FFF3CF` on `#17162B`
  16:1 and its steppers 15:1, inactive nav `#5C6178` on `#F3F5F8` 5.6:1, the current page's
  accent bar 5.9:1, lamp rings 3.4-4.6:1, mix strip edge `#7A8094` 3.6:1 against the palest
  stain, typed text on squared paper 10.9:1 even on a ruling line, step circles 12:1. The
  ruling itself stays faint (1.2:1) on purpose: it is decoration and must not compete with the
  text. The plain keys' edge (`#C3C9D5`, 1.5:1) is decoration too: their labels identify them.
- Captions are `{colors.ink-muted}` at full opacity: Streamlit's own 60 % ink is only 3.7:1.
- Keep a visible focus ring on everything that takes focus. Streamlit draws its ring as a
  `box-shadow`, so a rule that sets a button's `box-shadow` (the control panel's keys) must add
  a `:focus-visible` outline (2px `{colors.primary}`, offset 2px).
- Keep methylene blue for actions, selection and focus only. The chosen segment's text is the deeper
  `#18487F`: on its tint the accent falls under 4.5:1 while hovered.
- Size what sits in a column by the column (a container query), not by the window: the result side
  is narrow on a tablet and while building. The result tabs drop their icons there, so all four
  show.
- Give each screen one primary action, placed where the eye already is.
- Show every state: empty, invalid, preview (not run yet), running, playing, paused, error.
- Name buttons by their action and put the number in it when it matters ("Run 50 generations").
- Check new screens in a real browser at 1440 x 900 and at phone width (390px) before merging.

### Don't

- Don't use red or any stain colour for interface controls.
- Don't add generic cards, emojis or decorative icons. Shadows, gradients and glass belong to the
  lab objects (eyepiece, dishes, notebook, specimen slide and catalogue card, recorder paper,
  control panel, the text world's squared paper, tags); each one is a real thing from a lab,
  used for what it is used for there.
- Use the margin rule colour (`{colors.margin-rule}`) only as paper ruling (the notebook's margin,
  the catalogue card's header rule), never as a signal: red stays reserved for errors.
- Don't let the eyepiece hide any part of the grid: the slide always fits inside the field.
- Don't put a kicker or eyebrow label above a heading.
- Don't hide the grid below the fold behind settings.
- Don't build custom HTML for something Streamlit has as a widget.

## Responsive behavior

| Width | Changes |
| --- | --- |
| >= 1280px | Two columns, the control panel's keys in one row |
| 640-1280px | Two columns; the control panel's keys wrap as pairs (counter and Run, then Continue and Save) |
| < 640px | One column in reading order; the top navigation collapses into a menu |
| < 480px | The initial world's four kinds set 2 x 2 |

Targets stay at least 24 x 24 px (WCAG 2.5.8); Streamlit's controls are 40px high.

## Iteration guide

1. Read this file and `docs/DESIGN.md` section 11 before changing the GUI.
2. Use the `frontend-design` and `ux-designer` skills (in `.claude/skills/`) and Streamlit's
   `developing-with-streamlit` skill.
3. Prefer the theme, then Streamlit layout primitives, then a CSS rule in `components.py`.
4. Change a token here first, then in `config.toml` / `components.py`.
5. Regenerate the logo with `python tools/make_logo.py` (needs `fonttools`) if the wordmark
   changes.

## Known gaps

- Dark mode is not designed; the theme is light only (the projector setting). The eyepiece is
  dark by nature and stays so.
- The *Draw* initial world keeps the plain white stage (preparing the slide on the bench); it is
  not drawn in the eyepiece.
- The petri-dish picker styles Streamlit's radio markup with CSS (`stRadioOption`,
  `data-selected`); check it after upgrading Streamlit.
