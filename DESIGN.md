---
version: alpha
name: CelLab
description: "A light, restrained laboratory tool styled as a stained microscope slide. Slide-glass page (#F3F5F8), white cover-slip surfaces, hematoxylin ink (#2E2A5C) for all text and the main living state, and methylene blue (#1F5FA6) as the single interface accent. Atkinson Hyperlegible Next for everything, Atkinson Hyperlegible Mono for JSON and state symbols. The simulated grid is the hero: one white stage with a hairline border, drawn pixel-exact. Stain colours (eosin, orange G, light green) belong to cell states, never to controls."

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

rounded:
  control: 4px
  stage: 6px
  swatch: 2px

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
  run-toolbar:
    layout: one row above the result tabs
    content: Generations, Run (primary), Continue, Save run, Options popover at the end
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

The visual world is a **stained microscope slide**: the subject is literally cells, so the palette
comes from histology stains instead of a generic app kit. It lends the product four things only:
type, palette, density and one signature move.

**Signature move:** the grid itself. Every automaton is shown on a single white stage, drawn as an
exact pixel image in the states' own colours, with hairline cell borders when cells are large. No
other surface on the page is framed.

### Key characteristics

- One accent, methylene blue `{colors.primary}`, for the primary action, selected controls,
  focus and links. Never red: red means an error.
- All text in hematoxylin `{colors.ink}`; secondary text in `{colors.ink-muted}`.
- One family (Atkinson Hyperlegible), chosen for distinct digits: counts are read from a distance.
- Restraint: no cards, shadows, gradients, all-caps labels or emojis.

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

### Semantic

Errors, warnings and success messages use Streamlit's alert colours (`st.error`, `st.warning`,
`st.success`), each with a title or a sentence that names the problem and the fix.

## Typography

- **Atkinson Hyperlegible Next** 400 / 700 for everything; **Atkinson Hyperlegible Mono** for JSON,
  state symbols and code. Loaded from Google Fonts; without internet the system sans is used.
- Fixed rem scale (product UI): step headings `{typography.page-step}`, stage title
  `{typography.stage-title}`, body 1rem, secondary 0.875-0.95rem.
- Numbers that change (generation, counts) use tabular figures so they do not jitter.
- Sentence case everywhere ("Saved runs", "Run 50 generations"), never title case or all caps.

## Layout

### Shell

```text
[logo] Lab | Saved runs                     <- top navigation (st.navigation, position="top")
```

- The logo (`static/logo.svg`) is the glider mark (the five cells of Life's best-known pattern)
  and the wordmark drawn as outlines, so it looks the same without the web font.
- Pages are scripts in `src/cellab/ui/app_pages/`; `app.py` is only the entry point.
- **Where new features go** (decided now so the layout does not have to change again):
  - Natural-language input (Deliverable 4): a fourth source, **Describe**, first in the
    Automaton step's source control.
  - Analysis questions: the **Analysis** tab after World in the result tabs, working on the run
    that is shown (done in Sprint 3).
  - Neural-network results (Deliverable 3): an **Experiment** page in the top navigation.

### Lab page

```text
1 Automaton                           Generations [50]  [Run 50 generations] [Continue] [Save run]  [Options]
  [Known automata | Build | JSON]     World | Analysis | Definition | JSON
  picker / form / JSON editor         +-------------------------------------------+
2 Initial world                       | Game of Life             Generation 12 of 50|
  [Random|Centre cell|Text|Draw]      |               THE GRID                    |
  shares, seed / state / text         | [Previous] ----o---------------- [Next]   |
                                      | [Play] [Skip to the end]      Delay [...] |
                                      | Cells: [] dead 823  [] alive 377          |
                                      +-------------------------------------------+
                                      population chart
```

- Left column (2/5, or 3/5 while building, because the tables need room): the definition steps,
  numbered because they are a real sequence.
- Right column: the **run toolbar** first, so the main action sits next to its result and above
  the fold; then the result tabs; the stage is the World tab.
- The grid is limited to the window height (`calc(100vh - 27rem)`), so the playback controls
  stay in view at 1440 x 900.
- Rarely changed run settings (which generations to keep, the seed for random rules) live in the
  **Options** popover at the end of the toolbar.
- On a phone the columns stack in reading order: automaton, initial world, toolbar, result.

### Spacing

4px base. Tight inside a group (label to field), 16px between groups, a hairline plus 20px
between steps. More space above a heading than below it.

## Elevation and depth

Flat. The stage is the only framed surface (hairline border, no shadow). Popovers and menus use
Streamlit's own elevation.

## Shapes

Small radii: controls 4px (theme `baseRadius = "small"`), the stage 6px, swatches 2px. No pills
except Streamlit's own.

## Components

- **Primary button**: one per area. On the Lab page it is *Run N generations*; on Saved runs it
  is *Open run*. Everything else is secondary, including *Ask* in the Analysis tab, because the
  toolbar's *Run* stays in view above it.
- **Segmented control** for 2-5 visible choices (source, world kind, edges, neighbours, delay);
  select boxes for longer lists.
- **Stage**: the World tab's content on white, headed by the automaton name and the generation
  status; it holds the grid, the playback controls and the counts line.
- **Drawing surface** (*Draw* initial world): replaces the grid on the stage. Above it one
  swatch button per state (swatch, name, number key); the brush in use is pressed (accent
  border, bold). The grid has the viewer's exact colours and hairlines; the keyboard cursor is a
  2px accent outline with a white halo, and a line under the grid names the cursor's cell for
  screen readers. *Clear* and *Start from* (a menu button) sit under it, then the counts line.
- **Counts line**: legend and counts in one: swatch in the real cell colour, state name, number.
- **Population chart**: Altair, page font, no own legend (the counts line is the legend), state
  colours.
- **Answer list** (Analysis tab): the latest answer starts at a hairline (`{colors.hairline}`)
  with the question in bold, a status badge on the same line and the answer as body text; earlier
  answers follow, newest first, each under a fainter hairline (`{colors.hairline-faint}`) with
  the answer as secondary text. *Show generation g in the World tab* is a tertiary (text) button.
  A grid shown in an answer is limited to 20rem high, so the list stays in view.
- **Status badges**: Streamlit badges in semantic colours, never the accent: green *Answered*,
  orange *Not found within N generations*, grey *Not applicable* and *This seed only*. The words
  carry the meaning; the colour only helps scanning.
- **Messages**: errors name the field (`rules[0].to`) and the fix; warnings never block; empty
  states say what to do next ("Run an automaton on the Lab page and press Save run").

## Do's and don'ts

### Do

- Keep methylene blue for actions, selection and focus only.
- Give each screen one primary action, placed where the eye already is.
- Show every state: empty, invalid, preview (not run yet), running, playing, paused, error.
- Name buttons by their action and put the number in it when it matters ("Run 50 generations").
- Check new screens in a real browser at 1440 x 900 and at phone width (390px) before merging.

### Don't

- Don't use red or any stain colour for interface controls.
- Don't add cards, shadows, gradients, glass, emojis or decorative icons.
- Don't put a kicker or eyebrow label above a heading.
- Don't hide the grid below the fold behind settings.
- Don't build custom HTML for something Streamlit has as a widget.

## Responsive behavior

| Width | Changes |
| --- | --- |
| >= 1280px | Two columns, toolbar in one row |
| 640-1280px | Two columns; the toolbar wraps, Options moves to the next line |
| < 640px | One column in reading order; the top navigation collapses into a menu |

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

- Dark mode is not designed; the theme is light only (the projector setting).
- The run toolbar wraps on medium widths; acceptable, but not designed in detail.
- Alert colours are Streamlit's defaults, not tuned to the palette.
