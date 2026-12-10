# CelLab dataset: cellular automata trajectories (Deliverable 3)

This dataset is the input of the CelLab neural-network experiment (Deliverable 3 of the Artificial
Intelligence course, FII Ia&#x219;i, team 3B4). It holds thousands of simulated runs of six
cellular automata, generated with the CelLab simulation engine.

**The experiment in one sentence:** given the world at generation *t*, predict the world at
generation *t + n* directly, *without* computing the generations in between, and find out for which
automata and which *n* this is possible.

Contents:

1. [Get the dataset](#1-get-the-dataset)
2. [The automata](#2-the-automata)
3. [Files and arrays](#3-files-and-arrays)
4. [Load it](#4-load-it)
5. [The experiment to run](#5-the-experiment-to-run)
6. [Baselines to beat](#6-baselines-to-beat)
7. [Extra task: questions and answers](#7-extra-task-questions-and-answers)
8. [What to give back](#8-what-to-give-back)

## 1. Get the dataset

The dataset is generated, not hand-made: one command rebuilds exactly the same files from a base
seed. From the repository root, in the activated virtual environment:

```bash
python experiments/make_dataset.py           # about 6 minutes -> data/datasets/cellab-d3 (78 MB)
python experiments/baselines.py              # scores the baselines -> baselines.json
```

Options: `--runs` (per automaton, default 3000), `--steps` (stored generations after the start,
default 64), `--qa-limit` (generations searched for cycles, default 512), `--seed` (default 2026),
`--automata` (a subset), `--out`, `--jobs`. A small sample built with
`--runs 20 --steps 16 --qa-limit 128` is committed in `experiments/sample/` for quick tests.

The dataset files are not in the repository (`data/` is git-ignored): whoever trains the model
builds them with the command above. Because the build is seeded, everyone gets identical files;
`manifest.json` lists the SHA-256 of each `.npz` to confirm it.

**On Kaggle**, either:

- build the dataset on your own computer and upload the folder as a private Kaggle dataset; it then
  appears in a notebook under `/kaggle/input/<dataset-name>/`; or
- build it inside the notebook (needs internet access, enabled in the notebook settings):

  ```bash
  !git clone https://github.com/IntCommandNew/cel-lab.git
  !pip install -q -e cel-lab
  !python cel-lab/experiments/make_dataset.py --out /kaggle/working/cellab-d3 --jobs 4
  ```

Then add `experiments/cellab_dataset.py` to the notebook (as a utility script, paste it into the
first cell, or `import sys; sys.path.append("cel-lab/experiments")` after cloning): it needs only
NumPy, not CelLab.

## 2. The automata

All automata are **deterministic** (the world at *t + n* is fully decided by the world at *t*) and
all grids **wrap around**: the left edge touches the right edge and the top touches the bottom
(a torus). Each run starts from a random world; the share of non-default cells is drawn per run
from the range below.

| Id | States (index: name) | Neighbourhood | Grid | Start | Behaviour |
| --- | --- | --- | --- | --- | --- |
| `game-of-life` | 0 dead, 1 alive | Moore (8) | 32 x 32 | 5-60% alive | Chaotic at first, settles into still lifes, blinkers and gliders |
| `brians-brain` | 0 off, 1 firing, 2 dying | Moore (8) | 32 x 32 | 5-50% firing + dying, random mix | Fast-moving structures; dies out or keeps gliders running |
| `cyclic-4` | 0 zero, 1 one, 2 two, 3 three | Moore (8) | 32 x 32 | each state about 25% | State x becomes x + 1 (mod 4) when >= 2 neighbours have it: waves and spirals |
| `voter` | 0 a, 1 b | Moore (8) | 32 x 32 | 30-70% b | Majority vote of the neighbours; regions form and freeze quickly |
| `crystal-growth` | 0 empty, 1 crystal | von Neumann (4) | 32 x 32 | 0.5-5% crystal | Empty cell with exactly 1 crystal neighbour crystallises; grows, then freezes |
| `rule-30` | 0 dead, 1 alive | left, self, right (1D) | 1 x 128 | 10-90% alive | Elementary rule 30: famously chaotic, used as a random number generator |

The exact rules are in each automaton's `<id>.json`. That file is a CelLab definition: open it in
the app (*Automaton* -> *JSON* -> upload) to see the automaton run. All six are also known automata
in the app (on their own, larger grids), and the *Experiment* page runs the trained models.

Roughly from easy to hard: crystal growth and voter (change little, freeze), cyclic (regular
waves), Brian's Brain and Game of Life (local chaos), Rule 30 (chaos; there is no known shortcut
for computing its *n*-th generation, see <https://rule30prize.org>).

## 3. Files and arrays

| File | Content |
| --- | --- |
| `<id>.npz` | All runs of one automaton (compressed NumPy arrays, below) |
| `<id>.json` | The automaton's CelLab definition (states, colours, rules) |
| `manifest.json` | Generation settings (seed, runs, steps, exact command) and, per automaton: states, colours, shapes, split sizes, summary statistics, SHA-256 of the `.npz` |
| `runs.csv` | One row per run: split, seed, start shares, cycle labels, populations (readable without NumPy) |
| `baselines.json` | Scores of the trivial predictors (section 6), in the results format of section 8 |
| `README.md` | This document |

Arrays in `<id>.npz` (`runs` = 3000, `steps` = 64, `S` = number of states):

| Array | Shape | Type | Meaning |
| --- | --- | --- | --- |
| `trajectories` | (runs, steps + 1, height, width) | uint8 | `trajectories[r, t]` is the grid of run `r` at generation `t`; values are state indices `0 .. S-1`. Generation 0 is the random start. |
| `populations` | (runs, steps + 1, S) | uint16 | Number of cells in each state at each generation |
| `split` | (runs,) | uint8 | 0 = train (80%), 1 = validation (10%), 2 = test (10%) |
| `seed` | (runs,) | uint32 | Seed of the random start (rebuilds it in CelLab) |
| `start_probabilities` | (runs, S) | float32 | Share of each state asked for at generation 0 |
| `cycle_start` | (runs,) | int32 | First generation of the repeating part, or -1 if nothing repeats within 512 generations |
| `cycle_period` | (runs,) | int32 | 1 = the world became stable; k = it repeats every k generations; -1 = no repetition found |

Conventions:

- **Splits are per run**, never per pair: all generations of one run are in the same split, so the
  test set only has worlds the model has never seen. Every starting world is unique. Do not mix
  splits when building training pairs; choose models on `val` and report on `test`.
- **State indices are categories, not quantities.** In `cyclic-4`, state 3 is not "three times"
  state 1. Give a network one-hot channels (or an embedding), not the raw indices.
- **Rule 30 grids are 1 x 128:** the same code works, with height 1.
- **Flattening** (a grid as a 1D vector) goes row by row: cell (row, col) is element
  `row * width + col`, which is what `grid.reshape(-1)` does. It is undone with
  `reshape(height, width)`.

## 4. Load it

With the loader, `experiments/cellab_dataset.py` (NumPy only):

```python
import cellab_dataset as cd

folder = "/kaggle/input/cellab-d3"  # or "data/datasets/cellab-d3" locally
print(cd.list_automata(folder))
data = cd.load(folder, "game-of-life")  # data.trajectories, data.split, data.states, ...

# pairs (world at t, world at t + n) for one split
X, Y = cd.pairs(data, n=4, split="train")  # (pairs, 32, 32) uint8 each
X, Y = cd.pairs(data, n=4, split="train", max_pairs=50_000)  # random sample, seeded
X0, Y0 = cd.pairs(data, n=64, split="test", t=0)  # one pair per run, from the start

# 1. flat vectors, e.g. for an MLP or scikit-learn: (pairs, 1024)
Xf, Yf = cd.flatten(X), cd.flatten(Y)

# 2. one-hot grids for a CNN: (pairs, states, 32, 32); channels_last=True for Keras
Xo = cd.one_hot(X, data.n_states)

# 3. one example per cell: the window around it (wrapping), flattened, and its target state
size = cd.cone_size(4)  # 2 * n + 1 = 9: the cells that can matter
P, y = cd.patches(X[:1000], Y[:1000], size)  # (1000 * 1024, 81) and (1000 * 1024,)
```

Without the loader, it is plain NumPy:

```python
import numpy as np

z = np.load("game-of-life.npz")
traj, split = z["trajectories"], z["split"]
train = traj[split == 0]  # (2400, 65, 32, 32)
X, Y = train[:, :-4].reshape(-1, 32, 32), train[:, 4:].reshape(-1, 32, 32)  # n = 4, all t
```

Memory: one automaton's `trajectories` is about 200 MB in memory (25 MB for Rule 30); all pairs
for one *n* from the training split are about 150 MB per array. Use `max_pairs` if a notebook runs
out of memory. Patches grow with `size` squared: sample before calling `patches`.

## 5. The experiment to run

**Task:** for each automaton and each horizon *n* in {1, 2, 4, 8, 16, 32, 64}, train a model that
maps the world at *t* to the world at *t + n* in one go, and measure how well it does on the test
split.

**Why it is interesting:** a cell's value after *n* steps can depend on every cell up to *n* cells
away (its "light cone", a window of `2n + 1` cells per side). For *n* = 1 the rule is tiny and a
network learns it almost perfectly. For larger *n* the model must find a shortcut through *n*
steps of computation; whether one exists depends on the automaton. Expect calm automata (voter,
crystal growth) to stay predictable and chaotic ones (Life, Rule 30) to collapse to baseline level.

**Suggested models** (the simplest first; one of each is plenty):

1. **MLP on flat vectors** - the input is the flattened one-hot grid (32 x 32 x states values), the
   output is one class per cell (1024 x states logits). Easy to build; it does not know which cells
   are neighbours and must learn that separately at every position.
2. **CNN on one-hot grids** - a few 3 x 3 convolutions with **circular padding**
   (`padding_mode="circular"` in PyTorch, because the grids wrap around), ReLU, and a final 1 x 1
   convolution to `states` channels; loss = cross-entropy per cell. The receptive field must reach
   the light cone: with *k* layers of 3 x 3 it is `2k + 1`, so use at least *n* layers (or dilated
   convolutions) for horizon *n*.
3. *Optional:* **per-cell classifier on patches** (`cd.patches`) - one example per cell, a small
   MLP or a decision tree; it shows directly how big the window must be.

Comparing MLP and CNN answers "does knowing the grid structure help?". A further optional
comparison: a 1-step model applied *n* times ("rollout") versus a direct *n*-step model.

**Metrics** (on the test split, per automaton and *n*):

- `cell_accuracy` - share of cells predicted correctly;
- `grid_exact` - share of worlds predicted entirely correctly;
- recommended: `changed_cell_accuracy` - accuracy on the cells whose state differs between *t*
  and *t + n*. In Life about 90% of cells are dead, so "all dead" already scores 0.9; this metric
  shows whether the model predicts the changes or only the background.

Fix the random seeds (data sampling, weight initialisation) and record them.

## 6. Baselines to beat

From `baselines.json` (test split, all generations *t* with *t + n* <= 64). *copy* predicts that
nothing changes; *majority* predicts the most common state everywhere. Cells = `cell_accuracy`,
grids = `grid_exact`.

| Automaton | n | copy: cells | copy: grids | majority: cells | majority: grids |
| --- | ---: | ---: | ---: | ---: | ---: |
| game-of-life | 1 | 0.887 | 0.035 | 0.871 | 0.016 |
| game-of-life | 8 | 0.818 | 0.083 | 0.880 | 0.017 |
| game-of-life | 64 | 0.638 | 0.000 | 0.905 | 0.017 |
| brians-brain | 1 | 0.871 | 0.066 | 0.916 | 0.067 |
| brians-brain | 8 | 0.854 | 0.063 | 0.928 | 0.071 |
| brians-brain | 64 | 0.691 | 0.000 | 0.957 | 0.090 |
| cyclic-4 | 1 | 0.670 | 0.000 | 0.249 | 0.000 |
| cyclic-4 | 8 | 0.373 | 0.000 | 0.251 | 0.000 |
| cyclic-4 | 64 | 0.251 | 0.000 | 0.251 | 0.000 |
| voter | 1 | 0.991 | 0.790 | 0.505 | 0.101 |
| voter | 8 | 0.985 | 0.766 | 0.504 | 0.111 |
| voter | 64 | 0.641 | 0.000 | 0.504 | 0.113 |
| crystal-growth | 1 | 0.990 | 0.810 | 0.608 | 0.000 |
| crystal-growth | 8 | 0.956 | 0.786 | 0.636 | 0.000 |
| crystal-growth | 64 | 0.387 | 0.000 | 0.640 | 0.000 |
| rule-30 | 1 | 0.501 | 0.000 | 0.505 | 0.000 |
| rule-30 | 8 | 0.502 | 0.000 | 0.500 | 0.000 |
| rule-30 | 64 | 0.497 | 0.000 | 0.498 | 0.000 |

(*n* = 64 has only one pair per run, from generation 0, which is why "copy" drops there.) A model
is useful where it clearly beats the better of the two baselines, especially on `grid_exact`.

## 7. Extra task: questions and answers

The dataset also labels each run with the answers to two of CelLab's analysis questions, found by
simulating up to 512 generations: *"Does the world become stable?"* (`cycle_period == 1`) and
*"Does it enter a cycle, and with which period?"* (`cycle_start`, `cycle_period`). They are in each
`.npz` and in `runs.csv`.

Optional experiment: predict from generation 0 alone whether a run becomes stable, or whether
it cycles within 512 generations (binary classification). Game of Life (18% stable, 71% cycling)
and Brian's Brain (19% stable) are the useful ones; voter and crystal growth are always stable and
Rule 30 never repeats within the limit (summary per automaton in `manifest.json`). This optional
task was not done in CelLab's own experiment; the labels stay in the dataset.

## 8. What to give back

The app will show the experiment's results (charts of accuracy against *n*, and true-versus-
predicted worlds) **without running the model**: the CelLab application must not depend on PyTorch
or any trained model (team rule, `AGENTS.md`). So we need files, not code to call. Please put
them in `experiments/nn/` in the repository (on a branch, through a pull request):

1. **The notebook**, downloaded from Kaggle *with its outputs* (`File -> Download`), e.g.
   `experiments/nn/train_cnn.ipynb`. It must run top to bottom on the dataset as published.
2. **`results.json`** - the scores, in the same format as `baselines.json`:

   ```json
   {
     "dataset": {"format_version": 1, "base_seed": 2026, "created": "...", "steps": 64},
     "split": "test",
     "models": {
       "cnn": {
         "description": "6 conv layers 3x3, circular padding, 32 channels",
         "input": "one-hot grid",
         "framework": "PyTorch 2.x",
         "parameters": 56000,
         "epochs": 20,
         "seed": 0,
         "training_seconds": 340,
         "hardware": "Kaggle GPU P100"
       }
     },
     "results": [
       {"automaton": "game-of-life", "model": "cnn", "n": 1, "pairs": 19200,
        "cell_accuracy": 0.999, "grid_exact": 0.97, "changed_cell_accuracy": 0.99}
     ]
   }
   ```

   One `models` entry per model (e.g. `mlp`, `cnn`, `cnn-rollout`) and one `results` row per
   automaton, model and *n*. `changed_cell_accuracy` is optional; any extra field is fine.
3. **`predictions.npz`** - a few example predictions for the app to display, for each automaton
   and *n* you report: 8 test runs from generation 0, stored as arrays named
   `<automaton>__n<n>__input`, `__target`, `__predicted` (uint8, shape (8, height, width), the
   same state indices) and `__run` (the run indices, int32). For example
   `game-of-life__n4__predicted`.
4. **A short summary** (a few sentences or bullet points per automaton) of what worked, what did
   not and why, for the report `docs/EXPERIMENTS.md`.
5. **Your AI prompts** in `PROMPTS.md`: every interaction with an AI assistant (Kaggle's built-in
   assistant, ChatGPT, Copilot...) must be logged, by hand with the template at the top of the
   file if no hook does it. This is a course requirement.

Trained weights (`.pt`) are optional and are not committed (`*.pt` is git-ignored); keep them as a
Kaggle notebook output if you want to reuse them.
