# CelLab - Design

This document records *how* CelLab works and *why* we chose each approach. It started from the
team's Deliverable 1 notes and was revised for simplicity. Anything marked **(draft)** is to be
finalised during the sprint that implements it - update this file when a decision changes.

**Hard constraint:** the final system makes no calls to online or offline agents/LLMs. Natural
language is interpreted with deterministic techniques only (rules, regular expressions, templates,
synonym tables).

## 1. Pipeline overview

```mermaid
flowchart TD
    text["English description"] --> parser["NL parser<br/>deterministic: rules, regex, templates"]
    editor["Definition editor<br/>JSON / table in the GUI"] --> def
    parser --> def["Automaton definition<br/>JSON / dataclass"]
    def --> val{"Validator"}
    val -- "errors / warnings" --> review["User review and correction"]
    review --> def
    val -- "valid" --> world["Initial world generator<br/>manual / random / patterns"]
    world --> sim["Simulation engine<br/>NumPy, synchronous updates"]
    sim --> hist["Generation history<br/>all / every k / final + hashes"]
    hist --> ana["Analysis engine<br/>5 questions"]
    hist -- "save" --> store[("Storage<br/>JSON + .npz run folders")]
    store -- "reload / resume" --> sim
```

Each stage is independent and testable. The simulator only ever sees a **validated definition** - it
never interprets text. The definition is also editable directly (JSON / table in the GUI), so the
project works end-to-end even before the parser is finished (Deliverable 4 comes last).

## 2. Technology choices

| Concern | Choice | Instead of | Why |
| --- | --- | --- | --- |
| Language | Python >= 3.11 | - | Team requirement. |
| Grid computation | **NumPy** | - | Vectorised neighbour counting; a 500x500 grid steps in milliseconds. |
| GUI | **Streamlit** | FastAPI + React | One language, no REST layer, no Node/JS build. Text areas, sliders, charts, image display and session state are built in - exactly what the spec asks for (enter text, set parameters, browse generations). Fallback if we hit its limits: NiceGUI. |
| Persistence | **JSON + compressed `.npz` files** | SQLite | Definitions are small documents (JSON is human-readable and diff-able in git); histories are arrays (`numpy.savez_compressed` stores uint8 grids very compactly). One folder per run = a self-contained, reproducible experiment. No schema/ORM to maintain. |
| NL parsing | **Hybrid rule/regex/template parser, stdlib only** (`re`, `difflib`) | NLP libraries | Deterministic, testable, no model downloads. `difflib` gives "did you mean..." suggestions. |
| NN experiment (D3) | **PyTorch** (optional `ml` extra, `experiments/` only) | - | A 3x3 convolution is the natural model of a CA neighbourhood. Kept out of the app's dependencies. |
| Quality | **pytest**, **ruff** | - | Fast, zero-config. |

## 3. Automaton model

### Scope

**Core (must have):** finite 2D grids (1D = one row), a fixed set of named discrete states, a
uniform neighbourhood, synchronous updates, rules of the form *"a cell in state A becomes B if a
condition on neighbour counts holds"*. This covers Game of Life, Brian's Brain, Cyclic CA, Forest
Fire, deterministic SIR epidemic, Voter model, Crystal growth, and - via a lookup rule - elementary
automata like **Rule 30**.

**Extensions (done):** probabilistic rules (`with probability p`, seeded RNG), used by the presets
*Forest Fire (lightning)* and *SIR epidemic (chances)*. **Stretch (only if time allows):** Langton's
Ant, Sandpile, Heat diffusion (need agents or numeric cells). **Out of scope:** agents with
memory/energy/movement (Predator-Prey, Schelling, Falling sand, Ecosystem).

### Definition format

Implemented in `cellab.model` (dataclasses in `definition.py`, checks in `validate.py`). Presets in
`src/cellab/presets/` are complete examples.

```json
{
  "name": "Game of Life",
  "description": "Optional text shown with the automaton.",
  "grid": { "width": 40, "height": 30, "boundary": "wrap" },
  "states": [
    { "name": "dead", "symbol": ".", "color": "#F3F5F8" },
    { "name": "alive", "symbol": "#", "color": "#2E2A5C" }
  ],
  "default_state": "dead",
  "neighborhood": { "type": "moore", "radius": 1 },
  "rules": [
    { "from": "alive", "to": "dead", "when": { "count": "alive", "not_in": [2, 3] } },
    { "from": "dead", "to": "alive", "when": { "count": "alive", "eq": 3 } }
  ]
}
```

- **Grid:** `width` and `height` from 1 to 1000. `boundary` is `"wrap"` (edges join up, the
  default) or `{"fixed": "<state>"}` (cells outside the grid count as that state).
- **States:** 1 to 256, each with a unique `name` (not `any`), a unique one-character `symbol`
  (visible keyboard character, used in text grids) and a `color` (`#RRGGBB`). `default_state`
  fills empty cells.
- **Neighbourhood:** `moore` (8 cells at radius 1), `von_neumann` (4), `elementary` (left and
  right cell, 1D); `radius` 1 to 5 (default 1). Neighbourhood size: Moore `(2r+1)^2 - 1`,
  von Neumann `2r(r+1)`.
- **Rules:** `from` is a state, a list of states, or `"any"` (the default when omitted); `to` is
  required; `when` is optional (default `"always"`); `probability` is optional (0 < p <= 1).
- **Conditions:** `{"count": <state or list of states>, <op>: <value>}` with one op:
  `eq / ne / lt / le / gt / ge` (whole number), `in / not_in` (list), `between` (`[low, high]`,
  inclusive); combinators `{"all": [...]}`, `{"any": [...]}`, `{"not": {...}}`; or `"always"`.
- **Elementary rules:** `{ "kind": "elementary", "code": 30 }` must be the only rule, with two
  states (0 and 1, in order), the `elementary` neighbourhood and grid height 1.
- **Templates such as Cyclic CA** ("x becomes (x+1) mod k") are expanded into one concrete rule per
  state by the parser/presets, so the engine stays simple.
- **Suggested start** (optional): `"initial_world"` holds the world the automaton should start
  from in the GUI, in the same form as a saved run's world settings:
  `{"kind": "random", "probabilities": {"tree": 0.55, "fire": 0.005}, "seed": 1}`,
  `{"kind": "centre", "state": "crystal"}` or `{"kind": "text", "text": "###"}` (rows separated
  by newlines). It is validated like a world typed in the GUI (declared states and symbols, shares
  of the non-default states at most 1, fits the grid).
- Unknown fields are reported as warnings and ignored.

### Semantics (explicit, no hidden cases)

1. Rules are checked **in order**; the **first** rule whose `from` matches the cell and whose
   condition holds decides the new state.
2. A **probabilistic** rule decides the cell only when its random draw succeeds; otherwise the next
   rules are still considered. Draws come from a seeded generator, so runs are reproducible.
3. A cell matched by **no rule keeps its state.**
4. All conditions are evaluated on the **previous generation** (synchronous update;
   order-independent).
5. Grid cells store state **indices** (`uint8`); names/symbols/colours are presentation only.

## 4. Validation

Parsing and validation are separate: a sentence that matches a template can still yield an invalid
automaton. The validator returns a list of **errors** (block simulation) and **warnings** (shown to
user). The parser adds a third level, **info**: nothing is wrong, but the user should know (an
applied default).

1. **Structural** - required fields present, types correct, grid size within limits.
2. **Reference** - rules only use declared states; the neighbourhood type is supported.
3. **Semantic** - impossible counts (e.g. "exactly 9 neighbours" with Moore r=1) -> error;
   overlapping rules for the same state (first wins) -> warning; rules fully shadowed by earlier
   ones -> warning; probabilities outside [0, 1] -> error; states that are never reachable -> info.
4. **User confirmation** - the GUI shows the interpreted definition as a table *and* as canonical
   English re-generated from the definition (section 9), so the user can see exactly what will be
   simulated.

## 5. Initial world

- **Manual:** a text grid using the state symbols (e.g. `. . F . .`, spaces optional), editable in
  the GUI. It may be smaller than the grid: it is placed at a given row/column, or centred on cell
  `(height // 2, width // 2)`, with the default state everywhere else.
- **Random:** each cell gets a state with given probabilities (the rest goes to the default
  state), from an explicit `seed`.
- **Centre cell:** the default world with one cell of a chosen state at `(height // 2,
  width // 2)`, e.g. Rule 30's starting row.
- **Drawn:** states painted on the grid in the GUI. A drawing is stored like a manual world, as
  rows of state symbols - always the whole grid, without spaces - so a saved run's `world_source`
  (`{"kind": "draw", "text": ...}`) stays readable and loads with the same text parser. The GUI's
  *Text* and *Draw* options share this text: each shows (and edits) what the other made.
- **Patterns:** named patterns (`model/patterns.py`: glider, blinker, Gosper glider gun, ...) and
  single cells placed at coordinates by a description; the rest is in the default state. They are
  stored like a drawing, as the rows of the whole grid.
- Combinable: generate, then edit by hand. The result must match the grid size and declared states.
- **Default world in the GUI:** the definition's `initial_world` if it has one; otherwise one centre
  cell for 1D automata and 30% non-default cells, shared equally, for the others. No single
  generic rule suits every automaton: with 70% of one state the cyclic automaton freezes into a
  single colour within about 15 generations, while equal shares give spirals and period-8 cycles;
  Forest Fire needs a dense forest with a few sparks (55% trees, 0.5% fire). So the presets and
  examples whose behaviour depends on the start carry their own (Forest Fire, Cyclic, Voter,
  Crystal growth, HighLife's replicator, a patch for Seeds, a circuit for Wireworld). The
  natural-language parser (section 9) fills the same field from sentences
  like "start with 20% alive cells at random".

## 6. Simulation & history

Implemented in `cellab.engine` (`neighbors.py`, `step.py`, `simulate.py`).

- The grid is padded once for the boundary (`wrap` copies the opposite edge, `fixed` adds cells of
  the fixed state); each neighbour offset is a slice of the padded array, and per-state counts are
  computed only for the states the rules use. Rule masks are applied in order. A new generation
  never reads cells already updated in the same step.
- **Generations computed != generations stored.** History modes: `all`, `every` k-th
  (checkpoints), `final`. Generation 0 (the initial world) and the latest generation are always
  stored. Storing more than about 512 MB of grids is refused with advice to keep fewer, before
  anything is computed; continuing a run counts the grids it already has.
- For **every** generation, whatever the history mode, the run records a hash (`blake2b` of the
  grid bytes) and the number of cells in each state, so stability / cycle detection and population
  charts work even when intermediate grids are not kept.
- A generation that was not stored is **recomputed** from the nearest earlier stored one for
  deterministic automata; for automata with random rules it cannot be recovered (the GUI says so).
- A run can be **continued** (`Run.advance`): the latest grid and the random generator state are
  part of the run, so continuing gives exactly the same result as an uninterrupted run.

## 7. Analysis questions - we support all five

| Question | Method | Notes |
| --- | --- | --- |
| State after *N* | Simulate to *N*. If a cycle (start &mu;, period &lambda;) was found earlier, jump: state(N) = state(&mu; + (N - &mu;) mod &lambda;). | Large *N* becomes cheap once a cycle is known. |
| When is it stable? | First generation *t* with state(t+1) = state(t) (a cycle of period 1). | "Not found within limit" != "never". |
| Does configuration *P* occur? | Whole-world match, or sub-pattern search with `sliding_window_view` (wrap-aware), `?` wildcard; optional rotations/reflections. | Report the first generation and position. |
| How many cells of type *X* after *N*? | `count_nonzero(state == X)` on state(N); also a population chart over time. | |
| Does it enter a cycle? | Hash map `hash -> first generation`; on a hit, confirm by comparing actual states (re-simulate if not stored). Report &mu; (transient length) and &lambda; (period). | Finite + deterministic => always eventually cycles; the limit bounds the search. |

Every answer has a status: **confirmed**, **not found within limit** (with the limit), or **not
applicable** (e.g. stability/cycles on a stochastic automaton - reported only as "observed in this
seeded run").

**Implementation** (`cellab.analysis`). Each question is one function that takes the run and
returns an `Answer`: question, status, one or two plain-English sentences, a JSON-friendly value,
the generation it points to, the limit searched, the inputs, and whether it holds only for this
seed (`observed`).

| Question | Function | Inputs |
| --- | --- | --- |
| State after *N* | `state_after(run, n, limit)` | *N* (the answer has the counts per state and the grid) |
| When is it stable? | `stable_answer(run, limit)` | - |
| Does *P* occur? | `find_pattern(run, text, limit, transforms)` | pattern as symbols, `?` = any state |
| Cells of type *X* after *N* | `count_cells(run, n, state, limit)` | *N*, state name |
| Does it enter a cycle? | `cycle_answer(run, limit)` | - |

- **A question never changes the run.** Generations after its last one come from a private
  continuation (`walk.py`): the run's latest grid and a copy of its random generator, so it gives
  exactly what *Continue* would, but the run stays as it is.
- **Search limit**: default 10,000 generations, at most 100,000. The generations the run already
  has are always searched, even past the limit.
- **Patterns** smaller than the world are searched at every position (wrapping round on a wrap
  grid), optionally also rotated and reflected; a pattern as big as the world is compared with the
  whole world, by hash first when it has no `?` and is not rotated or reflected. A pattern that is
  too tall or too wide is accepted when a quarter turn makes it fit and turns are asked for. The
  hash also finds a whole world in a generation that a random run did not store. Once a
  deterministic world repeats, a pattern not seen so far is reported as never occurring
  (confirmed), not as "not found".
- **Random rules**: answers about generations are labelled as this seed's outcome; stability and
  cycles are *not applicable* (a repeated world does not make the next step repeat), with the
  first repeat seen in this run reported as an observation. A generation a random run did not
  store cannot be recomputed, so its state is not applicable either (its cell counts are still
  known: populations are recorded for every generation).
- Answers are saved with the run (section 8).

## 8. Storage & recovery

Implemented in `cellab.storage` (`runs.py`). One folder per run:

```text
data/runs/2026-11-06_093012_game-of-life/
|-- definition.json     validated automaton definition
|-- experiment.json     history settings, seed, initial-world source, last generation, timings,
|                       random generator state, format version, answers to analysis questions
`-- history.npz         stored generations (uint8) + their indices, latest grid, hashes and
                        per-state populations of every generation (compressed)
```

A run can be reloaded to browse it, recompute missing generations, re-run analyses, or **resume**
the simulation exactly where it stopped. Damaged or incomplete folders give a clear error; a folder
whose JSON files cannot be read is skipped in run listings, one whose other data is damaged is
listed as *Damaged* with an empty dish. A save writes the new files next to the old ones and gives
them their names only when all are complete; if one can not be replaced (on Windows, when another
program has it open) the others are put back. So a save that fails leaves the saved run as it was.
The automaton's name is cut to 60 characters in the folder's name. As an indication, 1001
generations of a 40 x 30 Game of Life take about 35 KB. Answers to analysis questions are kept in
`experiment.json` (`"analyses"`, oldest first; their grids are recomputed, not saved); folders saved
before that load with no answers. `delete_run` removes a run's folder, but only one that holds a run
and nothing else (its three files): any other content makes it refuse, so a wrong path never deletes
other data.

## 9. Natural-language parser (Deliverable 4)

Users write ordinary English sentences from a documented, growing set of supported patterns. The
guide for them is [`LANGUAGE.md`](LANGUAGE.md); `tests/nlp/test_language_guide.py` parses every
example in it and compares the result with what the guide says.

1. **Split** into sentences, clauses after ";" and list items (`nlp/normalize.py`). A new line that
   starts with a capital is a new sentence; otherwise it is the wrapped rest of the previous one.
2. **Normalise** each one - lowercase, unify punctuation, British/American spellings, verb synonyms
   ("turns into", "changes to" -> *becomes*). Every character remembers its place in the original
   text. The vocabulary is in `nlp/words.py`: number words ("three" = 3) are read by the templates,
   not replaced, because they can be state names; state synonyms ("live", "living" = *alive*) are
   derived from the declared states, and a word that could mean two of them means neither.
3. **Match templates** - an ordered list of regexes with named groups, grouped by family. States and
   known automata are read first, because the other phrases use the state names. Everything but the
   rules is read by `nlp/world.py`: it finds known phrases in a sentence and accepts the sentence
   only when nothing but filler words ("the", "grid", "with") is left over, so an unknown word is
   never skipped silently. Saying something twice is fine, contradicting it is an error. Families:
   - *world:* "the grid is 40 by 30", "edges wrap around", "cells outside the grid are dead"
   - *states:* "cells can be dead or alive", "there are three cell types: off, firing and dying"
   - *neighbourhood:* "the eight surrounding cells", "only the four orthogonal neighbours"
   - *rules:* "a dead cell becomes alive if it has exactly 3 alive neighbours", "firing cells become
     dying", "an alive cell survives with 2 or 3 alive neighbours", "otherwise it dies", "... with
     probability 0.01"
   - *conditions:* exactly / at least / at most / more than / fewer than / between N and M / N or M
     / no / any
   - *presets:* "Conway's Game of Life", "Brian's Brain" -> known definitions
   - *shorthands* (`nlp/families.py`): "B36/S23", "rule 110", "cyclic automaton with 5 states and
     threshold 3" -> generated definitions; a member that is also a preset is that preset
   - *rules for every state* (`nlp/every_state.py`): "each cell takes the state of the majority of
     its neighbours", "each cell advances to the next state when at least 2 neighbours have it"
   - *name:* "Call it Night Sky" (otherwise the known automaton's name or "Described automaton")
   - *initial world* (`nlp/start.py`): "start with 20% alive cells at random, seed 7", "start with
     one alive cell in the centre", "a glider at row 5, column 5", "start with this pattern:" and
     rows of symbols. Such rows are taken out before the text is split into sentences, because "."
     is also a cell
4. **Assemble** a definition (`nlp/assemble.py`). A known automaton supplies whatever was not said.
   Rules given with it are added to its own (`nlp/combine.py`, below). Its starting pattern is left
   out, with a notice, when the grid asked for is too small for it. Only documented settings get
   defaults (grid size, boundary, neighbourhood), and every applied default is reported at level
   `info`, never as a warning. **Rules are never invented.** A state called *dead*, *empty* or *off*
   is the default state; otherwise the first one named is.
5. **Report** unmatched sentences instead of guessing (`nlp/suggest.py`). An unmatched sentence is
   an **error**: nothing runs on a half-understood description. A "did you mean" correction
   (`difflib`) is shown only after trying it: the corrected sentence must be readable. The same
   trial finds words used as a cell type that are not one. Otherwise the message says why the idea
   is out of scope (movement, directions, memory, age, chances, "and" with "or") or gives the
   closest example sentence. Validator messages quote the user's sentence instead of "Rule 1".
6. **Validate** (section 4) and show the canonical re-generated English for confirmation.

**Result** (`cellab.nlp.parse(text)` returns a `ParseResult`): a `ValidationResult` (automaton,
issues) plus the text and its **spans** - which characters of the original text were read as what
(and which were not read, or make no sense: "50 by 50" after "40 by 30"), for highlighting. With any
error there is no automaton.

**Questions** (`nlp/questions.py`): a problem can carry *offers*, possible answers made of a label
and edits of the original text. `questions(result)` parses the text with each one applied and gives
out only those that leave fewer problems and no new unread sentence, so an answer never leads
nowhere. Two different kinds of start are never swapped for each other. Nothing is remembered
outside the text, and `parse` still reports an error until one is chosen. Several meanings: which
neighbours; "and" with "or" (a sentence for each case, in both readings); "otherwise" after a
condition with a chance; two values for the same thing. One known correction: a typo, an exact
number of cells as a share, "otherwise it dies" after survival alone. What only the user knows (how
likely, how many, an undeclared cell type) gets no offer.

**Leaving a sentence out** (`nlp/leave_out.py`): an unread sentence can also be taken out of the text,
by the user and never by the parser. This offer is kept apart from the answers (`Question.leave_out`),
because it does not settle what the sentence means. Many unread sentences are real rules, so one with
a number, a cell type, a condition or another word of rules and settings gets a note that the
automaton can be different; only a plain introduction does not. There is no offer when the next
sentence depends on it ("otherwise it dies" would be about other cells) or when the cell types are
missing. The cut takes the full stop, the list mark, the line and drawn rows along; the rest stays
as typed.

**Questions about a run** (`nlp/ask.py`): `read_question(text, automaton, last_generation)` reads
one sentence as *state after N*, *cell count*, *stability* or *cycle* with its inputs, or returns
the problem and possible answers, each one a whole question that was read before it is offered. The
generation is found first, then a cue for the kind of question ("how many", "stable", "repeat"),
then the cell type; any other word that is not filler makes the question unread, so "alive cells in
the top row" is not answered as if it were all of them. Decided readings: generations count from the
start of the run, "more" and "next" from its end; no generation, or "now", is the run's last one,
with a note; "within N" is a limit for a search and refused for a count; "is it stable after 50
steps" is refused, because the search finds a generation and does not test one. Without a limit the
default is used, not the last one entered, so the same words always mean the same. Patterns are not
asked for in words (too vague: the form takes the exact cells). The product has no function for
comparing counts or for when a cell type dies out, so those are refused too.

**Rules** (`nlp/rules.py`, `nlp/conditions.py`): every clause says that cells of some states change
or stay, under some condition. "Otherwise" and "all other live cells" are worked out last, as the
opposite of what was said to stay, so "2 or 3 survive, otherwise it dies" becomes one rule (`not_in
[2, 3]`). Survival alone creates no death rule, only a warning. When two clauses disagree about a
count, the first one counts and a warning names the count. "And" and "or" are not mixed in one
condition, because that has two meanings. A rule sentence has at most 500 characters.

**Decided readings:** a bare number is exact ("3 live neighbours" = exactly 3); "a cell is born" is
about dead cells, whatever is said about living ones; a known automaton's name can be combined with
changes ("Game of Life on a 100 by 100 grid" keeps the rules, changes the size). "Game of Life, but
..." ("except that", "where" before a rule) is split into two sentences
(`normalize._split_changes`), only after a known name and not when the first part is a rule. With a
rule notation the user can name the states: "Cells are white or black. Rule 90" (the background, or
else the first one, counts as 0 or dead), and the reading is reported. A majority is more than half
of the neighbours; otherwise, as on a tie, a cell keeps its state. "The most common state" is only
accepted with two states, because rules can not compare counts. "Rule 1: ..." (one digit and a
colon) numbers a sentence; it is not elementary rule 1. A cyclic automaton without a threshold gets
2, reported as a default. After a change, "then it", "and later" and a bare "and becomes c" speak of
what the cells have become ("a becomes b and then c": b becomes c; decided on 1 January), "otherwise
it" and "and becomes c if ..." of what they were. When "it" can not change into the named type,
because it is that type already ("a dead cell becomes alive ... It dies with 4"), it is also what the
cells have become, and a notice says so. "5 by 5 neighbourhood" counts the cell itself:
radius 2. A number of cells is the neighbourhood only when the sentence speaks of neighbours,
looking or counting; a grid needs its width and height. The minus sign of a number is never skipped.

**Rules added to a known automaton** (`nlp/combine.py`): the user's rules go first, so they win
where both apply, and the known rules decide the rest. The known rules are cut down where the order
is not enough: where cells are said to stay ("live cells stay alive"), where a chance is given for
the same change (else the known rule would change the cells the draw did not pick), after "only if",
and for states with an "otherwise". "Survives with 3 or 4" replaces the survival list of a Life-like
automaton (two states, certain death), but not for the counts that get a chance of dying, while
"becomes alive with 6" adds to the births: decided on 31 December. Known rules with nothing left are
dropped. A sentence about every state (majority, cycle) replaces all known rules; so do rules given
with a rule number, with a warning, because the number covers every case, and a sentence that only
keeps cells is an error there. Messages say what was added, changed and left out.

**Counts and names:** a number alone takes the neighbours of the count before it in the sentence ("is
born with 3 live neighbours and survives with 2 or 3"); the first one must say what it counts. In a
sentence about "it" the count can be in the sentence before ("It dies too if it has more than 3"),
which a notice says. A count without a cell type ("4 or more neighbours") is a question with a button
for each type (`Explainer.which_counted`). A name
ends at a comma, or at "on a ... grid", when what follows has words only a description has; a name in
quotes is taken whole.

**Negations and shares:** "never dies" and "does not become b" are read as staying, but only with two
cell types: with more, the cells could still become a third one, so it is an error that asks for
"stays" (`RuleReader._stays`). "Does not have 3" is every number but 3, and "does not have any" is 0.
"Half" is half of the neighbourhood's size: of an odd number "at least half" is rounded up, and no
count is exactly half. An even number can be 0. A fraction is a chance or a share ("1/4"), except
"50/50".

**Automata that do not fit** (`suggest.not_here`): well-known names such as Langton's Ant, sandpile,
Wa-Tor or Lenia get the reason, and two known automata that come close as answers, instead of "the
cell types are missing".

**Freer wording:** a sentence can begin with a request ("create", "I want", "let's simulate"), which
is skipped only when the rest of the sentence says something. "With dead and alive cells" lists
cell types only in a sentence about the grid that has no condition. A noun introduced with the
cell types ("people are healthy, sick or immune") means a cell from then on, in the whole text; the
nouns are a fixed list. "->" is *becomes*. "A burning tree" is a cell of the *fire* type if there is
one. In an elementary automaton "with 200 cells" is the width, and 0, 1, white and black name its two
states. Reasons ("as if by underpopulation") come from a fixed list and are skipped. "Otherwise
dead" in a sentence of its own is about all cells no rule speaks of, after a comma about the cells
of that sentence; a type said to stay as it is, is never one of "the others". What is still refused
is wording outside these patterns, never read in part.

**Chances** (`nlp/chances.py`): the chance is taken out of the clause, so the rule templates read
the rest as usual. Every cell draws separately in every generation; where a draw fails the later
rules still get their turn. "B with probability 0.3, otherwise C" is 30% B and 70% C; "stays with
probability 0.8, otherwise recovers" is stored as recovering with 0.2. Two outcomes under the same
condition ("B with 30% and C with 30%") get the chances that were written: the engine tries rules
in order, so the second is stored as 0.3 / 0.7, which is reported. A condition, a chance and
"otherwise" together are an error, because "otherwise" could mean either; so are chances of 0%, over
100% in sum, and words like "sometimes".

**Starting world:** cells that are not mentioned start in the default state, and the reading says
so; "start with 70% dead cells" leaves the rest to the only other state, but with several other
states it is an error. "Start randomly" gives the GUI's usual 30% of non-default cells
(`engine.usual_shares`), reported as filled in. With no sentence about the start `initial_world` is
left out and the GUI chooses. An exact number of cells is an error that gives the matching share,
because the model stores shares only, and so is a state without a share next to one that has it
("20% trees and fire").

A named pattern (`model/patterns.py`), a single cell or drawn rows can have a place: a row and a
column, counted from 1, of its top-left cell, a corner, or the centre. One thing without a place
goes in the centre, which is reported; with several, each needs a place. The result is stored as the
rows of the whole grid, so the engine, the JSON form and saved runs know nothing about names.
Errors, never guesses: a pattern that does not fit or overlaps another one, "two gliders" without
places, "live cells" in a place without a number, a row without a column, a turned pattern, a shape
with a size ("a 10 x 10 block", which is not the size of the grid), a pattern on a random world.
Buttons settle "at (5, 7)" (which one is the row?) and the cell type when there are more than two.
If the rules do not do what B3/S23 does, however they are written, a notice says that the pattern
may behave differently. The way back (`patterns.pieces_in`) finds the named patterns in a drawing of
the whole grid: up to 6 pieces, at most 2 of them single cells; anything else is told as the rows of
the part that is not empty, and its place. In a drawn pattern "." is the default state, "#" or "1"
the other of two states, and the first letter of a state's name works too when no other state starts
with it.

**Canonical English** (`model.to_english`, checked by `nlp.in_english`, `nlp/readback.py`): the way
back, one sentence per fact: name, cell types, grid, neighbours, rules, start. `in_english` parses
its own text and compares the result with the original by what it does (the next state for every
count of neighbours), so a text is only given out when it means the same; otherwise it returns the
reason. Not part of the text: colours, symbols, the free description and capitals in names. A name
that a sentence can not hold is left out, and so are rules no cell can reach. What can not be said:

- conditions that need both "and" and "or" (two meanings, see *Rules* above);
- an automaton with one cell type;
- a default state that the parser would not choose (there is a *dead*, *empty* or *off* besides it);
- a chance of staying as it is that keeps later rules from being tried;
- cell type names of more than three words, or with words such as "the" and "with".

Testing: a corpus of description -> expected-definition pairs, plus a round-trip property
(definition -> canonical English -> parse -> same definition) for the presets, the shorthands,
every kind of condition and start, and 300 seeded random definitions (same, or a reason).
`tests/nlp/test_wording.py` holds descriptions in freer wording: they were written before the parser
could read them, and `readings.json` has what each one means, checked by hand.

## 10. Neural-network experiment (Deliverable 3)

The full user-facing description is the dataset card, `experiments/DATASET.md`.

- **Task** (suggested by the course teacher): predict the world at generation *t + n* directly from
  the world at *t*, without computing the generations in between, for *n* = 1 ... 64; compare how
  far this works across automata. Supervised learning (NN), not RL: there is no agent or reward.
- **Dataset** (`experiments/make_dataset.py`): six deterministic automata (Game of Life, Brian's
  Brain, Cyclic 4, Voter, Crystal growth on 32 x 32; Rule 30 on 1 x 128), all on wrap-around
  grids. 3000 random starts each (non-default share drawn per run), 64 generations stored per run.
  We store **whole trajectories** rather than fixed pairs, so any `(t, t + n)` can be taken
  without regenerating. Seeds derive from one base seed and the automaton id; starting worlds are
  unique; train/val/test (80/10/10) is assigned **per run** so no world appears in two splits.
  Each run is followed up to 512 generations to label stability and cycles (the Q/A labels).
- **Format:** one compressed `.npz` per automaton (`trajectories` uint8, populations, split,
  seeds, cycle labels), its CelLab definition, `manifest.json`, `runs.csv`. Grids are stored in
  2D; the loader `experiments/cellab_dataset.py` (NumPy only, so it runs on Kaggle without CelLab)
  gives flat vectors, one-hot grids or per-cell windows.
- **Experiment** (notebooks `experiments/nn/train_<automaton>.ipynb`, developed on Kaggle, trained
  on a local GPU): one CNN with circular padding per automaton and horizon, its receptive field
  grown with dilations; metrics per-cell accuracy, whole-grid exact match and (computed by
  `experiments/evaluate_cnn.py`) accuracy on changed cells; baselines "copy" and "majority"
  (`experiments/baselines.py`). An MLP was tried early and dropped. The light cone (`2n + 1`
  cells) bounds what a model must see for horizon *n*. Report: `docs/EXPERIMENTS.md`.
- **Integration:** results come back as files (`results.json`, `predictions.npz`, notebook,
  `weights/*.pt`). The app never imports PyTorch, but its *Experiment* page runs the committed
  weights: `cellab.neural` reads a `.pt` file as a zip with a pickle inside, through an unpickler
  that only rebuilds tensors as NumPy arrays and refuses any other global (so a checkpoint cannot
  run code), and computes the CNN's forward pass in NumPy. A test checks that it reproduces the
  saved `predictions.npz` (the PyTorch model's own outputs). The report is `docs/EXPERIMENTS.md`.
- Training lives in `experiments/`; the app reads only its result files and weights.

## 11. Graphical interface

Implemented in `cellab.ui` with Streamlit: `app.py` is the entry point (page setup, logo, top
navigation) and the pages are scripts in `app_pages/` (*Lab*, *Saved runs*); theme in
`.streamlit/config.toml`. The visual design system (tokens, components, do's and don'ts) is
[`DESIGN.md`](../DESIGN.md) at the repository root; this section describes behaviour. Designed
with the `frontend-design` and `ux-designer` skills (see `AGENTS.md`).

**Audience and job.** The team and the evaluators, often on a projector: turn a description into a
running world and ask questions about it. Legibility from a distance matters more than density.

**Direction: a microbiology lab.** The subject is literally cells, so the palette comes from
histology stains rather than from a generic app kit (full token list in `DESIGN.md`), and the two
places where the work happens are drawn as the instruments of a biology lab: the World stage is a
**microscope eyepiece**, the known automata and saved runs are **petri dishes** and the analysis
answers are written in a **lab notebook** (redesign, Sprint 3, after the first version looked like
a plain form page that suggested nothing of the theme):

| Token | Hex | Role |
| --- | --- | --- |
| Slide glass | `#F3F5F8` | page background, empty / dead cells |
| Cover slip | `#FFFFFF` | input fields, code blocks and the world stage (white on the glass page) |
| Hairline | `#D5DAE3` | borders, step separators; cell lines in the grid are fainter (`#E1E5EC`) |
| Hematoxylin | `#2E2A5C` | all text, the main living state |
| Methylene blue | `#1F5FA6` | the only accent: primary actions, selected controls, focus (white text about 6.5:1). Replaced eosin (`#C2306A`) because a red accent made selections look like errors |
| Eosin | `#D9467A` | a state colour only (e.g. firing cells), never for interface controls |
| Orange G / Light Green SF | `#E8A33A` / `#4F9D69` | further state colours (fire, tree) |
| Graticule | `#7A8094` | swatch borders; too light for text (secondary text and step numbers use `#5C6178`) |
| Microscope body | `#17162B` | the eyepiece around the lit field; text on it `#EEEBF8`, secondary `#B4B0CF` |
| Lamp | `#FFFEF8` to `#DDD3BA` | the round lit field, warm, so the cool slide-glass cells stand out on it |
| Agar / dish glass | `#F0DFB4` / `#C4CBD8` | the petri dishes of the known-automata picker |
| Paper / ruling / margin rule | `#FDFCF8` / `#E4EBF4` / `#D98080` | the lab notebook (Analysis tab); the margin rule is paper ruling, never a signal |

**Type.** Atkinson Hyperlegible Next (body and headings) and Atkinson Hyperlegible Mono (JSON,
state symbols), from Google Fonts with system fallbacks. Designed for legibility, with clearly
distinct digits, which matters for counts read from the back of a room.

**Messages.** Errors, warnings and notes are drawn as specimen tags (a coloured tab with a punched
hole and an icon, the message on a tinted tag) in signal colours tuned to the palette in the theme;
a run that takes longer than 0.7 seconds also shows a progress bar and *Stop* under the spinner
(section on the run toolbar); spinners are a petri dish being scanned and speak lab words (*Growing
50 generations...*). GUI distinction track, step 3.

**Definition tab.** The checked definition is shown as a specimen (GUI distinction track, step
4): a microscope slide with the name handwritten on its frosted end and the automaton's culture
under the cover slip, and the catalogue card filed with it, typed: world, the neighbourhood
drawn, the states as stain chips (colour and text symbol), the rules in order. The JSON tab
prints the definition on continuous paper (sprocket holes, green bars every three lines, one
ink), still a code block with its copy button (step 7). The result tabs are index dividers in
the material of what each holds (microscope body, notebook paper, slide glass, green-bar paper),
and empty tabs and pages show an empty bench: a drawing of the empty object and what to do
(step 8). In the lab notebook,
what is written by hand (header values, entry numbers, questions, answers) is in Patrick Hand,
an upright, unjoined print handwriting, so it stays easy to read.

**Layout.**

```text
[CelLab]  Lab | Saved runs                          (top navigation)

1 Automaton                        o Grown to generation 50, not saved              [Options]
                                   Generations [#50#] [Run 50 generations] [Continue] [Save run]
  [Describe|Known|Build|JSON]      [ World | Analysis | Definition | JSON ]
  slip / dishes / form / JSON      +--------------------------------------+
2 Initial world                    | Game of Life    Generation 12 of 50  |
  [Random|Centre cell|Text|Draw]   |   EYEPIECE: dark body, round lit     |
  shares and seed / state / text   |   field, THE GRID inside as a slide  |
                                   | |--| 5 cells          40 x 30 cells  |
                                   +--------------------------------------+
                                   | (<) ((>)) (>) (>|) --o------ [0.3 s] | (microscope base)
                                   Cells: [] dead 823  [] alive 377
                                   (chart recorder strip, the pen at the shown generation)
```

- **Shell** (UI restructure, Sprint 3): a top navigation with the logo (a petri dish with a
  glider in it, and the wordmark, `static/logo.svg`, made by `tools/make_logo.py`) and one page
  per area. *Lab* is the default page; *Saved runs* lists stored runs. Later areas get their
  place without another restructure: natural-language input is the *Describe* source in
  step 1 (Sprint 4). The analysis questions are the *Analysis* tab after *World* (Sprint 3).
- **Experiment page** (D3): the trained network against the simulation. Choose one of the six
  dataset automata and *n* (one model per *n* = 1, 2, 4 ... 64); a random world drawn like the
  training data (or the same world *t* generations later) is shown in four pictures in a row:
  generation *t* (what the network sees), generation *t + n* simulated, generation *t + n*
  predicted in one step, and the mistakes (wrong cells in the error colour, changed-and-right
  cells in a pale accent, the rest quiet). Under them four metrics (cells right, changed cells
  right, the copy baseline on this world, exact or not) and the model's scores on the whole test
  split from its `results.json`. Rule 30 shows the four rows as stacked strips. *New world* draws
  another start.
- **Moving between pages** keeps the Lab as it was: Streamlit forgets the widgets of a page that
  is not shown, so the choices live in plain session keys and are put back when the Lab opens
  again (the form is reloaded from its saved values).
- **A field's value is sent twice**: through session state and as the field's own default
  (`showing` in `ui/components.py`, used by `keep`). Streamlit sends a session state value to the
  browser once, so a click before the browser had loaded the code of that kind of field reset it
  (on a first visit: 1 generation, seed 0). Every new field with a starting value needs it too; the
  `.streamlit/config.toml` option that silences Streamlit's warning about this is on purpose.
- The left column holds the definition steps in order; they are a real sequence, so they are
  numbered, each number in a circle that fills once the step is valid (polish round 2). When the
  World tab has nothing to show, its empty bench says which step to finish: choose or fix the
  automaton (step 1), type the initial world (blank *Text*), or fix it as its message says. The
  top navigation marks the current page with an accent bar; Saved runs has its own heading. The
  right column starts with the **run toolbar**, so the main action
  sits next to its result and above the fold, then shows the result; the grid is its hero and is
  limited to the window height so the playback controls, counts and chart stay in view at
  1440 x 900.
- **Describe** (`ui/order_slip.py`) reads an automaton from English text (section 9;
  `cellab.nlp.parse`). The text is read when the user leaves the field, presses Ctrl+Enter or *Read
  the description*; while it is blank, three examples can be put in it with one click. Under it,
  *Your text* repeats the text with every phrase marked by what it was read as (automaton, cell
  types, world, rule, condition, chance, start, or *to fix*), with a legend of the marks in use;
  unmarked words change nothing. *How it was read* says what was understood in the program's own
  words (the same sentences as the Definition tab, not the user's), so a misreading is visible
  before anything runs, and *Filled in for you* lists every value the text did not give. A sentence
  that was not understood is an error, shown there with a suggestion, and the description is not
  used until it is fixed. The user's words in messages are shown as typed, never as Markdown. A
  valid description runs like any other automaton. *As a complete description* (closed at first)
  holds its canonical English, with every filled-in value said, ready to copy, or the reason there
  is none (a text longer than the field's 5,000 characters is one); *Edit in the form* and *Edit as
  JSON* copy what was read (the text itself is kept and does not follow those edits). The text
  survives switching the source or the page.
- **Questions on the slip**: a message with answers (section 9, *Questions*) gets a tag of its own,
  titled *Which do you mean?* or, with one answer, *Quick fix*, and its answers as buttons under
  it; the other messages stay together in one tag. A click changes the text in the field. *Undo the
  last answer* goes back one answer at a time, until the text is edited by hand. The key that leaves
  an unread sentence out comes last; alone, its tag is titled *Can't read this sentence*.
- **Edit in English** (*Known automata*, *Build* and *JSON*) writes the definition as sentences
  (canonical English, section 9) into *Describe* and switches there. Like the other *Edit* buttons
  it copies: later edits do not change where it came from. When the automaton can not be said in
  sentences the button is disabled and its tooltip gives the reason. The symbols and colours, which
  sentences do not say, are remembered (`describe_looks`) and given to every cell type that still
  has its name, until the field is emptied. If the user's own text was in the field, *Bring back my
  text* puts it back; changes made to the new text can be brought back the same way.
- **Known automata** are picked from a row of **petri dishes** (a `st.radio` styled with CSS, so
  arrow keys, screen readers and `AppTest` work as for any radio group). Each dish shows the
  automaton's own culture: it is run from its default world and a square patch of the generation
  (4th to 24th) with the most states is drawn on amber agar, the default state left transparent
  (`run_logic.culture`, `culture_png`). The picture tells what each automaton does before its
  name is read.
- **The eyepiece** (`run_panel.show_scope`): the World stage shows the grid as seen down a
  microscope: dark body, round lit field with graticule ticks, the grid inside the field as a
  slide (always whole: its corners touch the field's edge), name and generation in the top
  corners, a scale bar and the grid size in the bottom ones. When a new automaton is placed on
  the stage the field lights up and the slide comes into focus (once, never during playback, not
  with reduced motion). A 1D space-time picture keeps the slide's final size and fills downwards
  during playback. *Draw* keeps a plain white stage (preparing the slide on the bench).
- **A typed or drawn world** is kept while its automaton is edited in the Build form (renamed, a
  new cell type); a cell type's new symbol is also changed in it. If a symbol is no longer known,
  step 2 says which, and nothing typed is lost. Another automaton starts with its own world.
- **Initial world**: *Random* (a share per non-default state, seed), *Centre cell* (default for 1D
  automata), *Text* (typed symbols, centred) or *Draw* (painted on the grid). Each automaton gets
  its own default world (section 5). The World tab previews generation 0 before anything runs.
  The step reads as inoculating the slide (polish round 2): the four ways carry pictograms;
  *Random* labels each share with its stain swatch, offers *New seed* (a different random seed,
  so another world with the same shares, kept like a typed seed) and shows the mix as a strip
  of stain plus the same shares in words (no strip over 100%: the error explains it);
  *Centre cell* says the result in a sentence with swatches; *Text* is typed in the mono face
  on squared paper, one character per square, its example a glider in the automaton's own
  symbols, and the symbols are listed as stain chips like on the catalogue card. A blank field
  is not an error: until something is typed a muted hint says how to write the world (and that
  a smaller pattern is centred), and *Run* stays disabled; real mistakes still get the error tag.
- **Draw**: the World tab's stage becomes the drawing surface (`ui/draw_widget.py`, a custom
  component with inline HTML/JS, `st.components.v2`, no build step; Streamlit has no
  paint-on-a-grid widget). One swatch button per state picks the brush; dragging paints every cell
  the pointer crosses; the keyboard works too (arrow keys move a cursor, Space paints, Shift with
  an arrow paints while moving, 1-9 choose the state). *Clear* sets every cell to the default
  state; *Start from* copies the Random or Centre cell world (with their current settings) into
  the drawing. A stroke reaches Python when the pointer is released; what it does is
  `run_logic.apply_strokes`, plain Python with tests (AppTest cannot run the component's
  JavaScript). Each message carries every stroke not yet acknowledged, because Streamlit keeps
  only the latest trigger value and quick key strokes (one per Shift + arrow) would be lost.
  Cells are whole pixels sized to fit the column, so hairlines stay crisp. A very long, thin world
  (1000 x 1) gets cells of up to 16 pixels in a frame that scrolls along its long side. After *Run*
  the stage shows the run; *Edit the drawing* under it brings the drawing back.
- **Progress and Stop**: *Run* and *Continue* report every generation (`watch` in `Run.advance`), so
  a longer run has a bar ("477 of 10,000 generations") and *Stop*, which ends it after the
  generation being computed. What was computed is a complete run: it can be played, analysed, saved
  and continued, and a message says where it stopped. A click elsewhere does not end a run.
- **Run toolbar** (the incubator's control panel, polish round 2): generations (up to 10,000 in
  the GUI; a larger number, or 0, is explained and blocks *Run* instead of being silently replaced);
  *Run N generations* (the page's one primary button), *Continue* (extends the same run by the
  same number) and *Save run* (to `data/runs/`, or `CELLAB_RUNS_DIR`). The rarely changed
  settings sit in an *Options* popover on the panel's status line: which generations to keep
  and, for automata with random rules, their seed. The status line (`run_panel.run_status`) says
  what the stage holds: *Not grown yet*, *Grown to generation N, not saved*, *Grown to
  generation N, saved* (saved or opened, and unchanged since: *Continue* or a new answer makes it
  unsaved again), or *Settings changed since the last run* (the stage previews the new world).
  It is a `role="status"` region, so screen readers hear the change. The messages *Saved to* and
  *Opened* go away as soon as they no longer describe the run on the stage. A click elsewhere
  while a run grows does not lose it: the page waits for it and shows it (`run_panel.Growth`).
- **GIF export** (`ui/run_gif.py`, the *GIF* popover beside *Save run*): the grid alone in its exact
  colours, repeating, with a pause on the last generation; made only when *Download GIF* is pressed.
  At most 300 frames, fewer in large worlds: longer runs show every 2nd, 5th, 10th ... generation and
  the last one, and the popover says so. Random rules: only stored generations. 1D automata: the
  diagram grows downwards and scrolls after 300 rows.
- **Saved runs page**: a shelf of petri dishes, one per stored run (newest first), each showing
  what grew in the run: its last generation (1D runs: the generations up to it), drawn like the
  known-automata dishes (`run_logic.run_dish`, `dish_png`). Under each dish: automaton, number
  of generations, date. *Open run* loads the selected run and returns to the Lab, where it is
  shown with the current settings until they change. *Continue* and *Save run* work on it whatever
  automaton step 1 holds, even none; when that is another one, the status line names the run's
  automaton (*Rule 30: grown to generation 10, saved*). With no runs, the page says how to make one
  and links back to the Lab. Above the shelf (GUI distinction track, step 6): *Find a run*
  (every word must appear in the automaton's name or the date, e.g. "life 6 dec"; a number matches
  a whole number, so 6 does not find 2026) and one chip
  per automaton on the shelf (several can be picked); the caption counts the runs shown. *Discard
  run* (beside *Open run*) asks in a popover, naming the run, before it deletes the folder; a
  run open in the Lab that came from it stays in memory, no longer counts as saved and is saved to a
  new folder next time. The popover closes after it, so a second click never reaches the next run.
  Run folders with impossible values are left out or marked *Damaged*, never an error page.
  The filter logic is `run_logic.match_runs` (tested).
- **Viewer**: the grid drawn as an image with exact state colours (pixel-perfect scaling, no
  blur), embedded in the page as an inline PNG so a fast playback never shows a missing image.
  1D automata are shown as a space-time picture (one row per generation, time downwards), which
  is where Rule 30's triangle appears. A generation slider sits under the grid like a
  scrubber; for random automata only stored generations can be shown, and the GUI says so. A
  **chart recorder** strip (GUI distinction track, step 2; `ui/recorder.py`) shows the
  non-default states over time: ink in the state colours up to the pen at the generation on the
  stage, faded after it, so the trace is written while the run plays; the counts line above it
  is its legend.
- **Playback** (GUI distinction track, step 1): one row under the eyepiece, drawn as the
  microscope's base: round knobs for *Previous*, *Play* / *Pause* / *Resume*, *Next* and *Skip to
  the end* (icons on screen; the text labels stay their accessible names, so screen readers and
  `AppTest` can name them), keyboard keys `j`, `k`, `l` and `End` shown in the tooltips, then the
  generation slider, then the delay between generations (0.2 to 2 s, default 0.3 s) in a small
  popover. The delay can be changed before playing or while paused, not while playing. Only the
  viewer reruns on each tick (`st.fragment` with `run_every`). While playing, the arrows are
  disabled and the slider is replaced by a progress bar: a slider changed by the server on every
  tick would send its older position back with the next click (e.g. *Skip*). In a large world the
  old slider can still answer after *Play* was pressed, so its messages are ignored while playing.
- **Run vs preview**: a run is shown only for the automaton and world settings it was made with.
  Changing either shows the new initial world instead (so the effect of a setting is visible
  immediately), and *Continue* / *Save run* are hidden; returning to the run's settings shows the
  run again.
- **Tabs follow the action**: *Run*, *Continue*, *Open run* and *Show generation g* switch the
  right column to the *World* tab, so the result is always in view.
- **Analysis tab** (`ui/analysis_panel.py`): questions about the run shown in the *World* tab.
  *Ask in English* takes a typed question (section 9, *Questions about a run*); what was read sets
  the inputs under it, so it can be checked and changed, and the typed words are kept with the
  answer. A note says what was assumed. An unclear question adds no answer: a message tag asks, with
  buttons that send the question in other words. Four example questions are offered while nothing
  has been typed. Under the field, a segmented control picks the question (*State after N*,
  *Stability*, *Pattern*, *Cell count*, *Cycle*), with one line saying what it asks; then only that
  question's inputs (generation *N*, state, pattern with `?` and "rotated or reflected", and *Search
  up to generation*) and *Ask*. *Ask* is a secondary button: *Run N generations* stays the page's
  one primary action. Answers are written into a **lab notebook** page under the inputs (squared
  paper, spine, margin, a header with experiment, run and date), newest first, one numbered entry
  each: the question with its status as a badge (*Answered*, green; *Not found within N
  generations*, orange; *Not applicable*, grey; plus *This seed only* for random rules), the
  answer's first sentence set large, the rest of the answer, and a figure (`ui/answer_view.py`).
  *State after N* shows a print of that generation's slide, taped in; *Cell count* the same with
  every other state faded; *Pattern* with the first match outlined in the accent colour and the rest
  faded. *Stability*, *Cycle* and searches that found nothing get a timeline instead: a diagram, not
  to scale, of the generations before the repeat and then one tick per period, with the real numbers
  as text. *Show generation g in the World tab* jumps the viewer to the generation an entry points
  to; a state or match found past the end of the run is shown in its entry instead. Answers belong
  to the run: they are saved with *Save run* and come back with *Open run*. Before a run, or when
  the settings no longer match the run, the tab says what to do instead of showing old answers.
  Errors (an empty pattern, an unknown symbol, a limit too high) appear next to the inputs and add
  nothing.
- Every source of a definition (English text, known automaton, form, JSON) produces the same JSON
  and goes through the same validator. Errors and warnings name the field and say how to fix it;
  warnings never block. Errors in the form or the JSON are listed in step 1, where they are fixed,
  and in the *Definition* tab. An uploaded file may be UTF-8, with or without a byte order mark, or
  UTF-16. Names are shown as typed, never as Markdown.
- **Form builder** (*Build*): name, grid size, a states table (name, one-character symbol, colour),
  default state, edges, neighbourhood and a rules table that reads like a sentence: *cell in
  state* / *becomes* / *when it has* (always, exactly, at least, one of, between, ...) /
  *number* / *neighbours in* / *chance* (the probability). One count condition per rule; combined
  conditions stay in the JSON editor ("Edit in the form" is disabled there, with the reason).
  A new rule row counts at once; a missing *becomes* is explained by the form, and values that
  *always* ignores are pointed out (warning). Renaming a state renames it in the rules, default
  and edge state. A name that is empty or used twice for a moment is not followed, so passing
  through another state's name never merges the two in the rules. Rules that use a deleted state
  keep its name and the error says it is not declared: an emptied *cell in state* would mean any
  state. A suggested starting pattern that no longer fits the grid or the symbols is left out, with
  a warning under the form, and comes back when it fits again. Fields that are not shown (rule
  number, radius, state outside) keep their values. In *number*, *one of* and *none of* take ranges
  (2-4 is 2, 3, 4). Automata with left and right neighbours but ordinary rules stay in the JSON
  editor too. *Clear the form* (with a confirmation) resets only the form; known automata and the
  JSON draft keep their own state. Elementary automata ask for a rule number instead of a rules
  table. The form logic (`ui/builder.py`) is pure Python and unit-tested; any definition the form
  can show survives definition -> form -> definition unchanged. The left column widens while
  building. The form is drawn as a protocol sheet on a clipboard with lettered sections (A
  *Specimen*, B *Grid*, C *States*, D *Edges and neighbours*, E *Rules*) and fields written on
  lines; the drawing widget's brushes are stain bottles and its grid lies on a glass slide (GUI
  distinction track, step 5).
- **Visual refinement** (after the Sprint 2 preview): the glider mark (the five cells of Life's
  best-known pattern) beside the wordmark, now the logo in the top navigation; steps separated by
  hairlines;
  white fields; the World tab's content on a single white **stage** with a hairline border (the
  only framed surface), headed by the automaton name and *Generation g of n*; playback
  controls in one row (now the microscope base, see *Playback*); one line that is both legend and
  counts (swatch in the real cell colour, state, number); the population chart (now the
  chart recorder) without its own legend.
- Restraint: no cards, shadows, gradients, all-caps labels or emojis; one accent colour, never
  red (red is reserved for errors).
- Review rule: check new screens in a real browser (desktop and phone width) before merging.

## 12. Main decisions (summary)

| Decision | Choice |
| --- | --- |
| Natural language | Hybrid deterministic parser (rules + regex + templates + synonyms) |
| Rule expressiveness | Neighbour-count rules over named states + elementary lookup rules (+ probability) |
| Initial state | Manual, random and patterns - combinable |
| History | Configurable: all / every k / final, hashes always kept |
| Analysis | All five questions, each answer with a status (confirmed / not found within limit / not applicable); never changes the run |
| Scope | Finite, synchronous grids with explicit boundaries; agents/numeric cells only as stretch goals |
| Stack | Python, NumPy, Streamlit, JSON + npz files, pytest, ruff; PyTorch only for D3 |
| GUI | Streamlit, "stained slide" theme (`DESIGN.md`), top navigation (Lab, Saved runs), definition steps on the left, run toolbar and result on the right |
