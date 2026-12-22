# Natural-language corpus

English descriptions the parser (`cellab.nlp`, Sprint 4) must understand. They are the parser's
target and its test set: `tests/nlp/test_corpus.py` parses every description and compares the
result with the preset of the same name.

## Files

- `<preset id>.txt` - descriptions of the preset `src/cellab/presets/<preset id>.json`, at least
  three that need no optional feature.
- `unsupported.txt` - descriptions the parser must *not* accept silently: each one has to produce
  at least one issue (error, warning or question), never a clean automaton. Notices about applied
  defaults do not count: give them another level, such as `info`.

## Format

- Descriptions are separated by a line holding only `---`.
- Lines starting with `#` are comments; the rest of a block is the description, as a user would
  type it.
- `# needs: <feature>` inside a block marks a description that uses an optional feature. The test
  skips it until `cellab.nlp.FEATURES` lists that feature. Features:
  - `shorthand` - rule strings (`B3/S23`), "rule N", families such as "cyclic automaton with k
    states and threshold t", "majority of its neighbours".
  - `initial-world` - sentences about the starting world.
  - `rule-table` - an elementary rule spelled out as its table of left, centre and right cells.
- `# expect: ...` in `unsupported.txt` says, for people, which issue we want; the test only checks
  that there is one.

## What has to match

A description and its preset are the same automaton when these match:

- grid width, height and boundary (including the state outside a fixed boundary);
- the set of state names (their order only for elementary automata, where it means 0 and 1), and
  the default state;
- neighbourhood type and radius;
- **behaviour**: for every state and every possible count of neighbours in each state, both
  definitions give the same next state (with chances: the same chance of each). So "fewer than 2 or
  more than 3" and "not 2 or 3" are equal, and the order of rules only matters where it changes the
  result;
- the initial world (kind, state, shares, text; not the seed) - only in blocks that need
  `initial-world`.

Name, description, colours and symbols are not compared.

## Writing descriptions

- Use the preset's state names; synonyms in rules are fine ("live" for *alive*, "burning" for
  *fire*), the parser maps them.
- Anything that differs from the documented defaults has to be said. Defaults: 40 x 30 grid, edges
  wrap around, the 8 surrounding cells (Moore, radius 1), the first state named is the default
  state.
- A description may also just name a known automaton ("Conway's Game of Life.").
- Vary the wording: full sentences, lists, the way a textbook or Wikipedia would say it. Hard but
  fair phrasings are welcome; that is what the corpus is for.

Known hard cases on purpose: state names that are number words (*zero* ... *three* in the cyclic
automaton, which the normaliser must not turn into digits once they are declared) and the voter
states *a* and *b* (the same as the article "a").
