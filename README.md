# CelLab

**CelLab** is a cellular automata laboratory: describe a two-dimensional world in plain English -
its size, cell types and evolution rules - and CelLab validates it, simulates it, lets you browse
every generation and answers questions about its behaviour.

> Project for the **Artificial Intelligence** course (Faculty of Computer Science, Ia&#x219;i),
> group 3B4. "AI" here refers to the course: **CelLab itself contains no AI agents or language
> models.** Natural language is interpreted with deterministic rules, regular expressions and
> templates only.

**Status:** all planned parts work: descriptions in English, simulation, analysis, saved runs and the
neural-network experiment. What is left before the final presentation is in
[planning](docs/PLANNING.md).

## What it looks like

The GUI is a small laboratory: each part of it is a lab object used for what it is used for in a
lab. The world is seen through a **microscope eyepiece** (playback knobs on its base, a **chart
recorder** under it), known automata and saved runs are **petri dishes** with their own cultures,
analysis answers are written in a **lab notebook**, a definition is a **specimen slide** with its
**catalogue card**, new automata are described in English on an **order slip** or filled in on a
**protocol** on a clipboard, and the JSON is a **printout**. The *Experiment* page sets the
Deliverable 3 network's one-step prediction next to the simulation, with its mistakes marked. The
design system is [DESIGN.md](DESIGN.md).

![The Lab: Game of Life in the eyepiece, the playback knobs and the chart recorder](docs/screenshots/lab-world.png)

| | |
| --- | --- |
| ![Analysis answers in the lab notebook](docs/screenshots/analysis-notebook.png) | ![Brian's Brain as a specimen slide and its catalogue card](docs/screenshots/definition-specimen.png) |
| *Analysis*: answers in the lab notebook | *Definition*: the specimen slide and catalogue card |
| ![The Build form as a protocol on a clipboard](docs/screenshots/build-protocol.png) | ![Saved runs on a shelf of petri dishes](docs/screenshots/saved-runs-shelf.png) |
| *Build*: the protocol on its clipboard | *Saved runs*: the shelf of dishes |

![The Experiment page: Game of Life, 4 generations ahead; the network predicts an empty world and
its mistakes are marked in red](docs/screenshots/experiment-prediction.png)

## An example

Type this in the *Describe* field of the Lab page:

```text
Cells are dead or alive. The grid is 60 x 40. Cells outside the grid are dead.
A dead cell becomes alive if it has exactly 3 alive neighbours.
An alive cell with fewer than 2 or more than 3 alive neighbours dies.
Start with a Gosper glider gun at row 3, column 3.
```

CelLab marks what it read each phrase as and shows the result in its own words: two cell types, the
grid, the rules and the starting world. It also lists what it filled in, here the neighbours: the 8
surrounding cells. Run it and the gun fires a glider every 30 generations.

![The Describe page: the text with every phrase marked, how it was read, and the glider gun after 120
generations](docs/screenshots/describe-slip.png)

Everything you can write, with examples, is in the **[language guide](docs/LANGUAGE.md)**.

## Team

| Member | Group |
| --- | --- |
| Georgic&abreve; D&abreve;nu&#x21B;-Liviu | 3B4 |
| Ghica Alexandra-Mihaela | 3B4 |
| Iacob David-Gabriel | 3B4 |
| Zavincu Sergiu-Constantin | 3B4 |

## Features

- **Natural-language descriptions** - e.g. *"A dead cell becomes alive if it has exactly 3 alive
  neighbours. An alive cell with fewer than 2 or more than 3 alive neighbours dies."* - parsed
  deterministically into a formal definition you can review and edit before simulating. Nothing is
  guessed: a sentence that is not understood is reported, and what was filled in is listed.
  - **Corrections and questions with buttons:** "Did you mean ..." for typing mistakes, and a choice
    where words have several meanings ("adjacent cells": 8 or 4 neighbours?), with undo.
  - **Known rules by name:** "Conway's Game of Life", `B3/S23`, "rule 110", "cyclic automaton with 5
    states and threshold 2", "the majority of its neighbours".
  - **Named patterns:** "Start with a glider at row 5, column 5"; also block, blinker, toad, beacon,
    lightweight spaceship, R-pentomino and Gosper glider gun.
  - **Back to English:** a known, built or JSON automaton can be turned into a description and
    edited as text.
- **Other ways in:** ready-made automata, a form (*Build*) and JSON.
- **Validation** with clear errors and warnings (unknown states, impossible conditions, overlapping
  rules).
- **Initial worlds** typed as text or drawn on the grid, generated randomly (seeded, with
  probabilities per state) or built from patterns. A generated world can be edited by drawing.
- **Simulation** on grids of up to 1000 x 1000 cells, with playback and configurable
  history: keep all, every *k*-th, or only the final generation. Long runs show their progress and
  can be stopped and continued.
- **Analysis - all five questions:**
  1. What is the state after *N* iterations?
  2. When does the system become stable?
  3. Does a particular configuration ever occur?
  4. How many cells of type *X* exist after *N* iterations?
  5. Does the simulation enter a cycle (and with what period)?

  Available in the GUI's *Analysis* tab, as a form or (all but patterns) typed in English. Each
  answer says whether it is confirmed, not found within a search limit, or not applicable (e.g.
  cycles under random rules), and is saved with the run.
- **Save & resume** experiments; every run is reproducible from its definition, seed and parameters.
- **GIF export:** any run as an animation, for slides and documents.
- **Built-in examples:** Game of Life, Brian's Brain, Rule 30, Cyclic CA, Forest Fire, Voter model,
  Crystal growth, SIR epidemic, HighLife, Seeds, Wireworld; Forest Fire and SIR also in versions
  with chances.
- **NN experiment:** a dataset of generations and a neural network that learns automaton rules, with
  its predictions next to the simulation on the *Experiment* page
  ([report](docs/EXPERIMENTS.md)).

## Tech stack

| Component | Technology |
| --- | --- |
| Language | Python >= 3.11 |
| Simulation | NumPy |
| Graphical interface | Streamlit |
| Persistence | JSON definitions + compressed NumPy (`.npz`) generation histories |
| Natural-language parsing | Custom deterministic parser (Python `re`, `difflib`, templates, synonym tables) |
| NN experiment | PyTorch (optional, isolated in `experiments/`) |
| Testing / linting | pytest, ruff |

We deliberately replaced the initially proposed FastAPI + React + SQLite stack with a pure-Python
one: a single language, no web API layer and no JavaScript build make the product faster to build
and easier for every team member to work on. The reasoning is in
[docs/DESIGN.md](docs/DESIGN.md#2-technology-choices).

## Architecture

```mermaid
flowchart TD
    user(["User"]) <--> ui["Streamlit GUI"]
    ui <--> core
    subgraph core ["CelLab core - plain Python + NumPy"]
        direction LR
        parser["NL parser"] --> def["Definition"] --> val["Validator"]
        val --> world["Initial world"] --> sim["Simulation engine"] --> ana["Analysis"]
    end
    sim <--> store[("Storage<br/>JSON + .npz")]
```

Parsing, validation, simulation and analysis are separate stages. The simulator executes only
validated definitions and never interprets text itself. Details: [docs/DESIGN.md](docs/DESIGN.md).

## Project structure

```text
cel-lab/
|-- src/cellab/
|   |-- model/         # formal automaton definition + validator
|   |-- engine/        # simulation engine + initial-world generation
|   |-- analysis/      # the five analysis questions
|   |-- storage/       # saving / loading definitions, experiments and histories
|   |-- nlp/           # deterministic natural-language parser
|   |-- neural/        # runs the Deliverable 3 network with NumPy (Experiment page)
|   |-- ui/            # Streamlit application
|   `-- presets/       # ready-made definitions of known automata
|-- experiments/       # Deliverable 3: dataset generation + neural-network experiment
|-- examples/automata/ # natural-language descriptions of the presets
|-- tests/             # pytest suite
|-- data/              # generated runs and datasets (git-ignored)
|-- docs/              # user guide, specification summary, design, planning, experiment report
|-- tools/             # developer tooling: prompt-logging hook, character checker
|-- .streamlit/        # GUI theme (colours, fonts)
|-- .claude/           # shared Claude Code settings (permissions, hooks)
|-- .github/           # GitHub Copilot instructions + hooks
|-- .vscode/           # shared VS Code settings and recommended extensions
|-- AGENTS.md          # shared context for all AI coding assistants
|-- CLAUDE.md          # Claude Code entry point (imports AGENTS.md)
`-- PROMPTS.md         # log of every AI interaction (course requirement)
```

## Getting started

Requirements: **Python 3.11+** and **Git**.

Run every command below from the repository folder (`cel-lab`). Once the virtual environment is
activated, `python` and `pip` refer to it. Without activating it, call it by path: in PowerShell
`.\.venv\Scripts\python -m pytest` (note the leading `.\`).

If PowerShell says *running scripts is disabled on this system* when activating, allow local
scripts for your user once with `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, or use the
Command Prompt activation below.

```bash
git clone https://github.com/IntCommandNew/cel-lab.git
cd cel-lab
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Windows Command Prompt:
.venv\Scripts\activate.bat
# Linux / macOS:
source .venv/bin/activate

pip install -e ".[dev]"        # application + test tools
pip install -e ".[dev,ml]"     # ... plus PyTorch for the NN experiment
```

### Usage

Start the application; it opens in your browser (otherwise go to <http://localhost:8501>):

```bash
streamlit run src/cellab/ui/app.py
```

1. **Automaton:** describe it in English, or choose a known one, fill in the form or paste JSON.
2. **Initial world:** random, one cell in the centre, text or drawn. A start in the description is
   already filled in.
3. **Run** a number of generations and play them back. *Continue* adds more.
4. **Analysis:** ask a question, for example "How many alive cells after 50 steps?".
5. **Save run** keeps the automaton, the settings, the generations and the answers. *Saved runs*
   opens it again, to look at or to continue. **GIF** downloads the run as an animation.

CelLab needs no configuration. Two optional environment variables change where it looks for files:

| Variable | Meaning | Default |
| --- | --- | --- |
| `CELLAB_RUNS_DIR` | folder of the saved runs | `data/runs` |
| `CELLAB_NN_DIR` | folder of the trained networks | `experiments/nn/runs` |

Other commands:

```bash
python experiments/make_dataset.py   # build the Deliverable 3 dataset (experiments/DATASET.md)
python experiments/baselines.py      # score the trivial baselines on it
python experiments/evaluate_cnn.py   # accuracy of the trained models on the cells that change
python experiments/report.py         # chart and tables of docs/EXPERIMENTS.md
python -m pytest                     # run the test suite
ruff check . && ruff format .        # lint and format
python tools/check_chars.py          # character rules (keyboard characters only in code/Markdown)
npx markdownlint-cli2 "**/*.md" "#.venv"   # Markdown lint (needs Node.js; same rules as VS Code)
```

Team conventions, including the rule on special characters and emojis, are in
[AGENTS.md](AGENTS.md).

### Working in VS Code

Open the folder in VS Code and install the recommended extensions when prompted (Python, Pylance,
Ruff, Claude Code, GitHub Copilot). Select the `.venv` interpreter. Formatting on save and the
pytest test explorer are preconfigured in `.vscode/settings.json`.

### AI assistant setup (team)

The repository ships the same context and prompt logging for both assistants we use:

| | Claude Code | GitHub Copilot (VS Code) |
| --- | --- | --- |
| Project context | `CLAUDE.md` -> imports `AGENTS.md` | `AGENTS.md` + `.github/copilot-instructions.md` |
| Settings | `.claude/settings.json` | `.vscode/settings.json` (Copilot section) |
| Prompt-logging hooks | `.claude/settings.json` | `.github/hooks/prompt-log.json` |
| Skills (e.g. `frontend-design`) | `.claude/skills/` | `.claude/skills/` (read by VS Code) |

Both hook configurations run the same script, `tools/prompt_log.py`, which appends every prompt to
`PROMPTS.md` and reminds the assistant to fill in the result. `AGENTS.md` is the single source of
project-wide rules; edit it rather than the assistant-specific files.

**Once per clone**, set the name your log entries are attributed to (stored in the repo's local git
config, so it works for both assistants):

```bash
git config cellab.author "Your Full Name"
```

Without it, your `git config user.name` is used. Restart Claude Code / reload VS Code after pulling
hook changes.

Optionally, run `streamlit skills` once (in the activated virtual environment) to install
Streamlit's official assistant skill for your user; it gives the assistants documentation that
matches the installed Streamlit version.

**Copilot notes:**

- Automatic logging works in Copilot Chat **agent mode** (hooks need a recent VS Code + Copilot
  Chat). In ask/edit mode, inline chat, or if the hook didn't run, add the entry to `PROMPTS.md` by
  hand using the template at the top of the file.
- Inline code *completions* (grey ghost text) are not prompts and are not logged one by one; their
  use is covered by the general statement in [Use of AI tools](#use-of-ai-tools).

## Contributing workflow

`main` is protected: every change goes through a pull request, force pushes and deleting `main`
are blocked, and open review conversations must be resolved before merging.

```bash
git checkout main && git pull                # start from the latest main
git checkout -b feature/<short-name>         # or fix/... , docs/...
# ... work, commit (including the PROMPTS.md entries for your prompts) ...
git push -u origin feature/<short-name>      # then open a pull request into main on GitHub
```

GitHub runs the tests and the style checks on every pull request
(`.github/workflows/checks.yml`); look at their result before merging.

After merging, GitHub deletes the branch automatically; locally run `git checkout main`,
`git pull` and `git branch -d feature/<short-name>`.

## Documentation

- [docs/LANGUAGE.md](docs/LANGUAGE.md) - **user guide**: how to describe an automaton in English
- [docs/SPECIFICATION.md](docs/SPECIFICATION.md) - summary of the course requirements
- [docs/DESIGN.md](docs/DESIGN.md) - formal model, validation, analysis, parser and experiment
  design
- [docs/PLANNING.md](docs/PLANNING.md) - sprints, dates and task checklists
- [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md) - Deliverable 3 report: the neural-network experiment

## Use of AI tools

The course allows - and expects - the use of conversational AI assistants **to develop** the
project, and requires that **every interaction with them is saved**. We use AI assistants (mainly
Claude Code and GitHub Copilot, possibly others) for:

- planning, design discussions and documentation drafts;
- generating and refactoring code, which team members review, test and adapt;
- code completion while typing (GitHub Copilot inline suggestions);
- writing tests and debugging.

All prompts, with their date, author, assistant and a short summary of the result, are recorded in
**[PROMPTS.md](PROMPTS.md)**. For Claude Code and Copilot agent mode this happens automatically
through project hooks; prompts given to other assistants (or in Copilot modes without hooks) are
added manually using the same template.

This assistance is limited to the **development process**. The delivered system **does not call any
online or offline AI agent or language model** - its natural-language parser is entirely rule-based
and deterministic. The only neural network in the repository is the Deliverable 3 experiment,
trained by us in `experiments/`; the application's *Experiment* page runs its saved weights with
NumPy to compare its predictions with the simulation. It is not used by the parser.

## License

[MIT](LICENSE)
