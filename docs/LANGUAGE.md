# Describing an automaton in English

This guide is for people who use CelLab. In the *Lab*, choose *Describe* in step 1 and write what
your automaton is like in plain English sentences. CelLab reads them with fixed rules, not with an
AI model, so it knows certain ways of saying things. This page lists them.

Every example here is tested: the program reads each one exactly as this page says.

## Quick start

Copy this into the *Describe* field:

```text
Cells are empty, tree or fire.
The grid is 60 by 45. Cells outside the grid are empty.
Only the 4 orthogonal neighbours count.
A tree catches fire if at least one neighbour is burning.
Fire always becomes empty.
An empty cell becomes a tree with probability 0.01.
Start with 55% trees and 0.5% fire at random.
Call it My forest.
```

Line by line: the kinds of cells, the size of the world and what lies outside it, which cells are
neighbours, three rules, the starting world and a name. Only the cell types are always needed, and
rules if anything is to happen. The order of the sentences is up to you, except that rules are
tried from top to bottom.

## How your text is read

- **Short, plain sentences** like the ones in the tables work best, with one fact in each. End a
  sentence with a full stop, or start a new line with a capital letter. Lists with "-" or "1." work
  too, and so do phrases such as "I want" or "Create" at the start.
- **Nothing is guessed.** If one sentence is not understood, the automaton is not run. The message
  says which sentence it is and, where possible, how to write it.
- **Questions have buttons.** Where your words have a few possible meanings, or CelLab knows the
  correction, the message comes with buttons under it: "adjacent cells", for example, can be the 8
  surrounding cells or the 4 orthogonal ones. A click changes your text, and *Undo the last answer*
  changes it back.
- **You can leave a sentence out.** Under a sentence that is not understood, *Leave this sentence out*
  takes it out of your text, and *Undo the last answer* brings it back. The button says *Leave it out
  anyway* when the sentence may be a rule or a setting, because that can change the automaton.
- **Check the reading.** *Your text* marks what every phrase was read as. *How it was read* says the
  result in CelLab's own words, the same words as in the tables below.
- **Capitals do not matter**, and neither do British or American spellings.

What you leave out is filled in, and listed under *Filled in for you*:

| Not said | Filled in |
| --- | --- |
| Grid size | 40 x 30 |
| Edges | they wrap around: the left edge touches the right one, the top the bottom |
| Neighbours | the 8 surrounding cells |
| Default cell type | *dead*, *empty* or *off* if you have one of them, otherwise the first one you name |
| Starting world | chosen in step 2 of the Lab |

## Cell types

<!-- examples: states -->

| You write | Cell types |
| --- | --- |
| `Cells are dead or alive.` | dead, alive |
| `Each cell can be empty, tree or fire.` | empty, tree, fire |
| `States: rock, paper, scissors.` | rock, paper, scissors |
| `There are 3 cell types: bare soil, young tree and old tree.` | bare soil, young tree, old tree |
| `Create a 20x20 grid with dead and alive cells.` | dead, alive |
| `People are healthy, sick or immune.` | healthy, sick, immune |

After "People are ..." you can write "a sick person" for a sick cell; the same goes for individuals,
agents, squares, tiles, sites and patches.

The first cell type is the default one: cells you say nothing about have it. A type called *dead*,
*empty* or *off* is the default wherever it is in the list.

In rules you can use the plural ("trees") and these other words for a type:

| Cell type | Also understood |
| --- | --- |
| alive | live, living |
| dead | lifeless |
| empty | blank, vacant |
| fire | burning, on fire |
| susceptible | healthy |
| infected | sick, ill |
| recovered | immune |
| wire | conductor |

With the types *tree* and *fire*, "a burning tree" is a fire cell.

To name the automaton, write `Call it Night Sky.` Settings can follow after a comma
(`Call it Night Sky, on a 50 x 50 grid.`); a name with such words in it goes in quotes.

## The world

<!-- examples: grid; Cells are dead or alive. -->

| You write | World |
| --- | --- |
| `The grid is 60 by 45.` | 60 x 45, edges wrap around |
| `A 60 x 45 grid.` | 60 x 45, edges wrap around |
| `The grid is 60 wide and 45 high.` | 60 x 45, edges wrap around |
| `I want a 60 by 45 board.` | 60 x 45, edges wrap around |
| `A row of 81 cells.` | 81 x 1, edges wrap around |
| `The world is a torus.` | 40 x 30, edges wrap around |
| `A 20 by 30 grid whose edges do not wrap.` | 20 x 30, cells outside the grid count as dead |
| `The edges do not wrap.` | 40 x 30, cells outside the grid count as dead |
| `Non-periodic edges.` | 40 x 30, cells outside the grid count as dead |
| `Cells outside the grid are alive.` | 40 x 30, cells outside the grid count as alive |

Width and height go from 1 to 1000. A number of cells ("the grid has 100 cells") is not enough: say
both.

<!-- examples: neighbours; Cells are dead or alive. -->

| You write | Neighbours |
| --- | --- |
| `Neighbours are the 8 surrounding cells.` | the 8 surrounding cells |
| `Use the Moore neighbourhood with radius 2.` | the 24 surrounding cells within distance 2 |
| `Each cell looks at a 5 by 5 neighbourhood.` | the 24 surrounding cells within distance 2 |
| `Only the 4 orthogonal neighbours count.` | the 4 cells above, below, left and right |
| `Use the von Neumann neighbourhood.` | the 4 cells above, below, left and right |
| `Each cell looks at its left and right neighbours.` | the left and right cell |

## Rules

A rule says which cells change, into what, and when. A cell that no rule speaks of stays as it is.

<!-- examples: rules; Cells are dead or alive. -->

| You write | Rules |
| --- | --- |
| `A dead cell becomes alive if it has exactly 3 alive neighbours.` | A dead cell becomes alive if it has exactly 3 alive neighbours. |
| `Dead cells with 3 live neighbours come to life.` | A dead cell becomes alive if it has exactly 3 alive neighbours. |
| `If a dead cell has 3 live neighbours, it becomes alive.` | A dead cell becomes alive if it has exactly 3 alive neighbours. |
| `If a cell is dead and has 3 live neighbours, it becomes alive.` | A dead cell becomes alive if it has exactly 3 alive neighbours. |
| `dead -> alive if exactly 3 alive neighbours` | A dead cell becomes alive if it has exactly 3 alive neighbours. |
| `Live cells always become dead.` | An alive cell always becomes dead. |
| `A live cell does not die if it has 2 or 3 live neighbours, otherwise it dies.` | An alive cell becomes dead if it has fewer than 2 or more than 3 alive neighbours. |
| `A live cell with fewer than 2 live neighbours dies. It dies too if it has more than 3.` | An alive cell becomes dead if it has fewer than 2 alive neighbours. An alive cell becomes dead if it has more than 3 alive neighbours. |
| `A live cell dies unless it has 2 or 3 live neighbours.` | An alive cell becomes dead if it has fewer than 2 or more than 3 alive neighbours. |
| `A live cell survives with 2 or 3 live neighbours, otherwise it dies.` | An alive cell becomes dead if it has fewer than 2 or more than 3 alive neighbours. |
| `A cell is born with 3 live neighbours and survives with 2 or 3. All other cells die.` | A dead cell becomes alive if it has exactly 3 alive neighbours. An alive cell becomes dead if it has fewer than 2 or more than 3 alive neighbours. |

Some verbs name the new type themselves: *dies* (dead), *is born* and *comes to life* (alive),
*catches fire*, *ignites* and *burns* (fire), *recovers* (recovered), *crystallises* (crystal),
*fires* (firing), *freezes* (frozen), *wakes up* (awake), *falls asleep* (asleep).

<!-- examples: rules; Cells are empty, tree or fire. -->

| You write | Rules |
| --- | --- |
| `A tree catches fire if at least one neighbour is burning.` | A tree cell becomes fire if it has at least 1 fire neighbour. |
| `Trees next to fire become fire.` | A tree cell becomes fire if it has at least 1 fire neighbour. |
| `A tree without tree neighbours becomes empty.` | A tree cell becomes empty if it has exactly 0 tree neighbours. |
| `Trees grow on empty cells with probability 0.01.` | An empty cell becomes tree with probability 0.01. |
| `A tree next to fire becomes fire and then becomes empty.` | A tree cell becomes fire if it has at least 1 fire neighbour. A fire cell always becomes empty. |
| `A tree next to fire becomes fire, otherwise it becomes empty.` | A tree cell becomes fire if it has at least 1 fire neighbour. A tree cell always becomes empty. |
| `Tree or fire cells become empty if they have more than 5 fire neighbours.` | A tree or fire cell becomes empty if it has more than 5 fire neighbours. |

- **Survival alone kills nothing.** "A live cell survives with 2 or 3 live neighbours" only says who
  stays. Add "otherwise it dies" to say what happens to the others. (Added to a known automaton it
  is different: see [Known automata](#known-automata-and-shorthands).)
- **"And then it ..."** is about what the cell has become: in "a tree becomes fire and then becomes
  empty" the fire becomes empty, one generation later. "Later", "after that" and a bare "and becomes
  empty" mean the same; "otherwise it ..." is still about the tree.
- **A number alone** ("... and survives with 2 or 3") counts the same neighbours as the number before
  it in the sentence. In a new sentence this works after "it": "It dies too if it has more than 3".
- **"Never die" means they stay.** With two cell types "live cells never die" says that they stay
  alive. With more types say what they stay: "trees never burn" could still become empty.
- **Reasons are skipped**: "dies, as if by underpopulation" is the same as "dies".
- **"Everything else" and "all other cells"** are the cells no other rule speaks of. A type that you
  said "stays" as it is, is not one of them.
- **The first rule that fits decides.** When two rules disagree about a cell, the one written first
  counts, and a warning tells you.
- **All cells change at the same time**, looking at the previous generation.

### Rules for every cell type at once

<!-- examples: rules; Cells are a or b. -->

| You write | Rules |
| --- | --- |
| `Each cell takes the state of the majority of its neighbours.` | A b cell becomes a if it has at least 5 a neighbours. An a cell becomes b if it has at least 5 b neighbours. |

<!-- examples: rules; Cells are rock, paper or scissors. -->

| You write | Rules |
| --- | --- |
| `Each cell advances to the next state when at least 3 neighbours have it.` | A rock cell becomes paper if it has at least 3 paper neighbours. A paper cell becomes scissors if it has at least 3 scissors neighbours. A scissors cell becomes rock if it has at least 3 rock neighbours. |

A majority is more than half of the neighbours. Without one, as in a tie, a cell stays as it is.
The next state is the one after it in your list; after the last one comes the first.

## Conditions

Put any of these before "alive neighbours", for example `A dead cell becomes alive if it has 2 or
more alive neighbours.`

<!-- examples: conditions -->

| You write | Meaning |
| --- | --- |
| `3` | exactly 3 |
| `exactly 3` | exactly 3 |
| `three` | exactly 3 |
| `at least 2` | at least 2 |
| `2 or more` | at least 2 |
| `any` | at least 1 |
| `at most 4` | at most 4 |
| `more than 2` | more than 2 |
| `fewer than 3` | fewer than 3 |
| `no` | exactly 0 |
| `between 2 and 4` | between 2 and 4 |
| `2 to 4` | between 2 and 4 |
| `2 or 3` | exactly 2 or 3 |
| `2, 3 or 6` | exactly 2, 3 or 6 |

A bare number is exact: "3 alive neighbours" is not "3 or more".

<!-- examples: rules; Cells are empty, tree or fire. -->

| You write | Rules |
| --- | --- |
| `A tree becomes fire if 2 of its neighbours are burning.` | A tree cell becomes fire if it has exactly 2 fire neighbours. |
| `A tree becomes fire if all its neighbours are burning.` | A tree cell becomes fire if it has exactly 8 fire neighbours. |
| `A tree becomes fire if most of its neighbours are burning.` | A tree cell becomes fire if it has at least 5 fire neighbours. |
| `A tree becomes fire if at least half of its neighbours are burning.` | A tree cell becomes fire if it has at least 4 fire neighbours. |
| `A tree becomes fire if an even number of its neighbours are burning.` | A tree cell becomes fire if it has exactly 0, 2, 4, 6 or 8 fire neighbours. |
| `A tree becomes empty if it does not have any tree neighbours.` | A tree cell becomes empty if it has exactly 0 tree neighbours. |
| `A tree becomes empty if it does not have 3 tree neighbours.` | A tree cell becomes empty if it has a number of tree neighbours other than 3. |
| `A tree becomes fire if it has a number of fire neighbours other than 3.` | A tree cell becomes fire if it has a number of fire neighbours other than 3. |
| `A tree becomes fire if it has at least 2 fire or empty neighbours.` | A tree cell becomes fire if it has at least 2 fire or empty neighbours. |
| `A tree becomes fire if it has at least 1 fire neighbour and no empty neighbours.` | A tree cell becomes fire if it has at least 1 fire neighbour and it has exactly 0 empty neighbours. |

Join conditions with "and" or with "or", but not with both in one sentence.

## Chances

<!-- examples: rules; Cells are empty, tree or fire. -->

| You write | Rules |
| --- | --- |
| `An empty cell becomes a tree with probability 0.05.` | An empty cell becomes tree with probability 0.05. |
| `A tree has a 1% chance of catching fire.` | A tree cell becomes fire with probability 0.01. |
| `An empty cell becomes a tree with probability 1/4.` | An empty cell becomes tree with probability 0.25. |
| `5% of the empty cells become trees.` | An empty cell becomes tree with probability 0.05. |
| `A tree becomes fire with probability 0.3 if it has a fire neighbour.` | A tree cell becomes fire if it has at least 1 fire neighbour, with probability 0.3. |
| `Trees stay trees with probability 0.9, otherwise they become empty.` | A tree cell becomes empty with probability 0.1. |
| `A tree becomes fire with 50% and empty with 25%.` | A tree cell becomes fire with probability 0.5. A tree cell becomes empty with probability 0.5. |

Every cell draws for itself in every generation. In the last example the second rule says 0.5
because it is only tried on the half of the trees that did not catch fire: that is 25% of all.

## Known automata and shorthands

Name a known automaton and you need nothing else:

<!-- examples: known -->

| You write | Automaton |
| --- | --- |
| `Conway's Game of Life.` | Game of Life |
| `Brian's Brain.` | Brian's Brain |
| `Forest fire.` | Forest Fire |
| `Forest fire with lightning.` | Forest Fire (lightning) |
| `Voter model.` | Voter model |
| `Crystal growth.` | Crystal growth |
| `SIR epidemic.` | SIR epidemic |
| `Stochastic SIR model.` | SIR epidemic (chances) |
| `B36/S23` | HighLife (B36/S23) |
| `The Seeds automaton.` | Seeds (B2/S) |
| `Wireworld.` | Wireworld |
| `Life without death.` | Life without death (B3/S012345678) |
| `Rule 110 on a row of 101 cells.` | Rule 110 |
| `Cyclic automaton with 5 states and threshold 3.` | Cyclic (5 states, threshold 3) |

`B36/S23` means: a cell is born with 3 or 6 live neighbours and survives with 2 or 3. Rules 0 to 255
are the elementary automata on a single row. In a cyclic automaton (2 to 20 states) a cell moves on
when enough neighbours, the threshold, have the next state.

HighLife, Seeds and Wireworld bring their own starting pattern: the replicator that copies itself, a
small patch, and a circuit with two diodes. A start you describe replaces it, and on a grid too small
for it the pattern is left out. In Wireworld's rules an "electron head" is a `head`, an "electron
tail" is a `tail`.

You can change a known automaton. What you say wins, the rest stays:

```text
Game of Life on a 100 by 100 grid. The edges do not wrap.
```

**Extra rules** are added to its own. Where the two disagree, yours count:

<!-- examples: rules; Game of Life. -->

| You add | The rules are then |
| --- | --- |
| `A dead cell with 6 live neighbours becomes alive.` | A dead cell becomes alive if it has exactly 6 alive neighbours. An alive cell becomes dead if it has fewer than 2 or more than 3 alive neighbours. A dead cell becomes alive if it has exactly 3 alive neighbours. |
| `A live cell survives with 3 or 4 live neighbours.` | An alive cell becomes dead if it has fewer than 3 or more than 4 alive neighbours. A dead cell becomes alive if it has exactly 3 alive neighbours. |
| `Live cells stay alive.` | A dead cell becomes alive if it has exactly 3 alive neighbours. |
| `A live cell with more than 3 live neighbours dies with probability 0.25.` | An alive cell becomes dead if it has more than 3 alive neighbours, with probability 0.25. An alive cell becomes dead if it has at most 1 alive neighbour. A dead cell becomes alive if it has exactly 3 alive neighbours. |
| `A dead cell becomes alive only if it has 6 live neighbours.` | A dead cell becomes alive if it has exactly 6 alive neighbours. An alive cell becomes dead if it has fewer than 2 or more than 3 alive neighbours. |

One sentence works too: "Game of Life, but a dead cell with 6 live neighbours is born", with "but",
"except that" or "where". Settings can follow as well: "Game of Life, but the grid is 50 by 50".

- "Survives with" is the whole list: the numbers you leave out no longer keep a cell alive. "Becomes
  alive with" adds to the numbers there are; write "only if" to replace them.
- With "otherwise ..." you have said everything about those cells, so the known rules for them go.
- A rule about every cell at once ("each cell takes the state of the majority of its neighbours")
  replaces all known rules. So does any rule added to a numbered one such as Rule 30, with a warning:
  its number already covers every case.

The messages under your text say what was added and what was left out.

With a shorthand you can also name the cell types yourself:

```text
Cells are white or black. Rule 90. Start with one black cell in the centre.
```

## The starting world

If you say nothing, choose it in step 2 of the Lab.

<!-- examples: start; Cells are empty, tree or fire. -->

| You write | Start |
| --- | --- |
| `Start with 55% trees and 0.5% fire at random.` | random, 55% tree and 0.5% fire (seed 1), the rest empty |
| `Start with 20% trees at random, seed 7.` | random, 20% tree (seed 7), the rest empty |
| `Half of the cells start as trees.` | random, 50% tree (seed 1), the rest empty |
| `Start randomly.` | random, 15% tree and 15% fire (seed 1), the rest empty |
| `Start with one tree in the centre.` | one tree cell in the centre |
| `Start with one fire cell at row 5, column 8.` | one fire cell at row 5, column 8, the rest empty |
| `Start with a glider of fire cells at row 5, column 5.` | a glider of fire cells at row 5, column 5, the rest empty |
| `Start with a fire block in the top left corner and a tree block in the bottom right corner.` | a block of fire cells at row 1, column 1 and a block of tree cells at row 29, column 39, the rest empty |

The same seed always gives the same world.

**Known patterns.** These patterns of the Game of Life have a name: *block*, *blinker*, *toad*,
*beacon*, *glider*, *lightweight spaceship* (or *LWSS*), *R-pentomino* and *Gosper glider gun*.

- Rows and columns are counted from 1, from the top left corner. The place is where the top left
  cell of the pattern goes, as in the answers of *Analysis*.
- One pattern without a place goes in the centre. With several, say where each one goes.
- A pattern that does not fit, or that overlaps another one, is not moved: you get a message.
- With more than two cell types say which one the pattern is made of.
- The shapes also work with other rules, but may behave differently.

<!-- examples: start; Cells are dead or alive. B3/S23. The grid is 40 x 30. -->

| You write | Start |
| --- | --- |
| `Start with a glider at row 5, column 5.` | a glider at row 5, column 5, the rest dead |
| `Start with a Gosper glider gun.` | a Gosper glider gun at row 12, column 3, the rest dead |
| `Start with a glider at row 5, column 5 and a blinker at row 20, column 10.` | a glider at row 5, column 5 and a blinker at row 20, column 10, the rest dead |

**Your own pattern.** Draw it in rows. It goes in the centre, or where you say: "Start with this
pattern at row 2, column 3:". With two cell types use `.` for the default one and `#` for the other:

```text
Cells are dead or alive. B3/S23.
Start with this pattern:
.#.
..#
###
```

With more cell types use the first letter of each type:

```text
Cells are empty, tree or fire. Fire always becomes empty.
A tree catches fire if at least one neighbour is burning.
Start with this pattern:
ttt
tft
ttt
```

## What it can not do

CelLab's cells only have a type and only count their neighbours. Some things can not be said, and
some have to be said differently:

<!-- examples: refused; Cells are dead or alive. -->

| Not understood | Why, and what to write |
| --- | --- |
| `A dead cell moves left.` | Cells can not move. |
| `A dead cell becomes alive if the cell above it is alive.` | Directions can not be told apart, only counted: `A dead cell becomes alive if it has exactly 1 alive neighbour.` |
| `An alive cell older than 3 generations dies.` | Cells do not know their age. Use one cell type for each age. |
| `A dead cell becomes alive if it has 3 alive neighbours and 1 dead neighbour or 5 alive neighbours.` | "And" with "or" has two meanings. Write two sentences: `A dead cell becomes alive if it has 3 alive neighbours and 1 dead neighbour.` `A dead cell becomes alive if it has 5 alive neighbours.` |
| `A dead cell sometimes becomes alive.` | Say how likely it is: `A dead cell becomes alive with probability 0.1.` |
| `Neighbours are the adjacent cells.` | Say which ones: `Neighbours are the 8 surrounding cells.` or `Only the 4 orthogonal neighbours count.` |
| `The grid has 100 cells.` | Say how wide and how high: `The grid is 10 by 10.` |
| `The grid is -20 by 30.` | Numbers can not be negative. |
| `Each cell looks at a 4 by 4 neighbourhood.` | The cell is in the centre, so the sides are odd: `Each cell looks at a 3 by 3 neighbourhood.` |
| `The grid is infinite.` | A grid has a size: `The grid is 100 by 100.` |
| `Run it for 100 generations.` | That is not part of the automaton: choose it next to the Run button. |
| `Start with 10 alive cells.` | Only shares work, not exact numbers: `Start with 1% alive cells at random.` |
| `Start with one alive cell at row 5.` | A place needs a row and a column: `Start with one alive cell at row 5, column 8.` |
| `Start with live cells in the top left corner.` | Say how many: `Start with one alive cell in the top left corner.` |
| `Start with a 10 x 10 block of live cells.` | Shapes have no size to choose. Draw it in rows, or paint it with *Draw* in step 2. |
| `Start with two gliders.` | Say where each one goes: `Start with a glider at row 2, column 2 and a glider at row 12, column 12.` |
| `Start with a rotated glider.` | Named patterns can not be turned or mirrored: draw it in rows, or paint it with *Draw* in step 2. |
| `Start with a glider and 20% alive cells at random.` | A pattern can not be put on a random world: `Start with a glider.` or `Start with 20% alive cells at random.` |
| `A dead cell becomes alive if it has exactly 9 alive neighbours.` | A cell has 8 neighbours, unless you choose a larger neighbourhood. |

Some well-known automata do not fit either: Langton's Ant, sandpiles, moving particles (lattice gases),
Lenia, and models where animals or people walk (Wa-Tor, Schelling). Name one and CelLab says why, with
buttons for known automata that come close.

If you leave out which neighbours are counted ("dies with 4 or more neighbours"), buttons ask for the
cell type.

"The most common state" is only understood with two cell types, because CelLab can not compare two
counts. With more types use "the majority", which is more than half.

## Asking about a run

After a run, the *Analysis* tab takes questions in English too. One sentence is one question, and
the inputs under the field change to what was read. These examples are about a Game of Life run of
50 generations:

<!-- examples: questions -->

| You ask | Read as |
| --- | --- |
| `How many alive cells after 50 steps?` | count of alive in generation 50 |
| `After 1,000 generations, how many living cells are there?` | count of alive in generation 1000 |
| `How many cells are dead at the end?` | count of dead in generation 50 |
| `How many alive cells after 50 more steps?` | count of alive in generation 100 |
| `What does the world look like after 100 generations?` | world in generation 100 |
| `Show me generation 7.` | world in generation 7 |
| `When does it stop changing?` | stability |
| `Does it become stable within 5000 steps?` | stability, searched up to generation 5000 |
| `Does the simulation enter a cycle?` | cycle |
| `What is the period?` | cycle |

- **Generations are counted from the start of the run**, unless you write "more" or "next". Steps,
  iterations, ticks, turns and rounds are the same as generations.
- **Without a generation** the question is about the run's last one, and a note says so.
- **Without a limit** ("within 5000 steps") a search looks at the first 10,000 generations.
- **The words for cell types** are the same as in descriptions: *living* for alive, *burning* for
  fire.
- **Unclear questions get buttons**: "how many cells after 50 steps?" asks which type to count.

Patterns are asked about with the *Pattern* form, because words describe a shape too vaguely. Some
questions have no answer in CelLab yet, and are never answered as if they were another one:

<!-- examples: unanswered -->

| Not answered | Why |
| --- | --- |
| `Does a glider ever appear?` | Use the *Pattern* form. |
| `How many alive cells are in the top row?` | Cells are counted in the whole world. |
| `When do the alive cells die out?` | Only one generation is counted at a time. |
| `Are there more alive cells than dead cells?` | Counts are not compared; ask for each type. |

## Starting from an existing automaton

*Edit in English*, under a known automaton, the form or a JSON definition, writes that automaton as
sentences for you to change. Cell types keep their colours as long as you keep their names. If you
had a text of your own in the field, *Bring back my text* returns it.

## Copying a description

Under a description that was read, *As a complete description* holds the same automaton with every
detail said. Copy it to keep the automaton as text or to send it to someone.
