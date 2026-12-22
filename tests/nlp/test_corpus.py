"""The natural-language corpus in examples/automata (format: examples/automata/README.md).

The structure tests run now. The parsing tests switch on by themselves once `cellab.nlp` has
`parse(text) -> ParseResult` (with `.automaton: Automaton | None` and `.issues`, like
`ValidationResult`); blocks marked `# needs: <feature>` wait until `cellab.nlp.FEATURES` lists it.
"""

from __future__ import annotations

import copy
import itertools
import math
from dataclasses import dataclass
from pathlib import Path

import pytest

import cellab.nlp as nlp
from cellab.model import (
    AllOf,
    Always,
    Automaton,
    Condition,
    Count,
    Not,
    Rule,
    validate,
)
from cellab.presets import load_preset, preset_ids

CORPUS_DIR = Path(__file__).resolve().parents[2] / "examples" / "automata"
UNSUPPORTED = "unsupported"
KNOWN_FEATURES = {"shorthand", "initial-world", "rule-table"}
MAX_COMBINATIONS = 200_000  # beyond this, behaviour is compared rule by rule


@dataclass(frozen=True)
class Block:
    file: str  # file name without .txt
    line: int  # first line of the block, for test ids and messages
    text: str
    needs: frozenset[str]


def load_corpus(path: Path) -> list[Block]:
    blocks: list[Block] = []
    lines: list[str] = []
    needs: set[str] = set()
    start = 1

    def flush() -> None:
        text = "\n".join(lines).strip()
        if text:
            blocks.append(Block(path.stem, start, text, frozenset(needs)))

    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip() == "---":
            flush()
            lines, needs, start = [], set(), number + 1
        elif line.startswith("#"):
            comment = line[1:].strip()
            if comment.startswith("needs:"):
                needs.update(f.strip() for f in comment[len("needs:") :].split(","))
        else:
            lines.append(line)
    flush()
    return blocks


def corpus_files() -> list[Path]:
    return sorted(CORPUS_DIR.glob("*.txt"))


def all_blocks(unsupported: bool) -> list[Block]:
    return [
        block
        for path in corpus_files()
        if (path.stem == UNSUPPORTED) == unsupported
        for block in load_corpus(path)
    ]


# --- Comparing automata by what they do -----------------------------------------------------


def _holds(cond: Condition, counts: dict[str, int]) -> bool:
    if isinstance(cond, Always):
        return True
    if isinstance(cond, Count):
        total = sum(counts[s] for s in cond.states)
        v = cond.value
        return {
            "eq": lambda: total == v,
            "ne": lambda: total != v,
            "lt": lambda: total < v,
            "le": lambda: total <= v,
            "gt": lambda: total > v,
            "ge": lambda: total >= v,
            "in": lambda: total in v,
            "not_in": lambda: total not in v,
            "between": lambda: v[0] <= total <= v[1],
        }[cond.op]()
    if isinstance(cond, Not):
        return not _holds(cond.item, counts)
    results = (_holds(c, counts) for c in cond.items)
    return all(results) if isinstance(cond, AllOf) else any(results)


def _compositions(total: int, parts: int):
    """Every way to split `total` neighbours over `parts` states."""
    for bars in itertools.combinations(range(total + parts - 1), parts - 1):
        edges = (-1, *bars, total + parts - 1)
        yield tuple(edges[i + 1] - edges[i] - 1 for i in range(parts))


def behaviour(a: Automaton) -> object:
    """A value that is equal for two automata exactly when they update cells the same way."""
    if a.is_elementary:
        return ("elementary", a.state_names, a.rules[0].code)
    names = sorted(a.state_names)
    size = a.neighborhood.size
    stochastic = any(r.probability is not None for r in a.rules)
    if stochastic or math.comb(size + len(names) - 1, len(names) - 1) > MAX_COMBINATIONS:
        return ("rules", a.rules)
    table = {}
    for split in _compositions(size, len(names)):
        counts = dict(zip(names, split, strict=True))
        for state in names:
            new = state
            for rule in a.rules:
                assert isinstance(rule, Rule)
                if (rule.from_states is None or state in rule.from_states) and _holds(
                    rule.when, counts
                ):
                    new = rule.to
                    break
            table[(state, split)] = new
    return ("table", tuple(sorted(table.items())))


def _world(a: Automaton) -> object:
    w = a.initial_world
    if w is None:
        return None
    shares = tuple(sorted((s, round(p, 9)) for s, p in w.probabilities if p))
    return (w.kind, w.state, shares, w.text.strip())


def summary(a: Automaton, with_world: bool = False) -> dict:
    """What the corpus compares (see examples/automata/README.md)."""
    result = {
        "grid": (a.grid.width, a.grid.height, a.grid.boundary, a.grid.fixed_state),
        "states": sorted(a.state_names),
        "default_state": a.default_state,
        "neighbourhood": (a.neighborhood.type, a.neighborhood.radius),
        "behaviour": behaviour(a),
    }
    if with_world:
        result["initial_world"] = _world(a)
    return result


def preset(preset_id: str) -> Automaton:
    result = load_preset(preset_id)
    assert result.ok, result.issues
    return result.automaton


# --- The comparison itself ------------------------------------------------------------------


def test_behaviour_ignores_how_rules_are_split():
    life = preset("game-of-life")
    data = {
        "name": "Life, Wikipedia style",
        "grid": {"width": 40, "height": 30},
        "states": [
            {"name": "dead", "symbol": "-", "color": "#000000"},
            {"name": "alive", "symbol": "o", "color": "#FFFFFF"},
        ],
        "default_state": "dead",
        "neighborhood": {"type": "moore"},
        "rules": [
            {"from": "dead", "to": "alive", "when": {"count": "alive", "eq": 3}},
            {"from": "alive", "to": "dead", "when": {"count": "alive", "lt": 2}},
            {"from": "alive", "to": "dead", "when": {"count": "alive", "gt": 3}},
        ],
    }
    result = validate(data)
    assert result.ok, result.issues
    assert summary(result.automaton) == summary(life)

    changed = copy.deepcopy(data)
    changed["rules"][0]["when"]["eq"] = 2
    assert summary(validate(changed).automaton) != summary(life)


def test_behaviour_sees_rule_order_when_it_matters():
    data = {
        "name": "Order",
        "grid": {"width": 5, "height": 5},
        "states": [
            {"name": "off", "symbol": ".", "color": "#000000"},
            {"name": "on", "symbol": "o", "color": "#FFFFFF"},
            {"name": "hot", "symbol": "h", "color": "#FF0000"},
        ],
        "default_state": "off",
        "rules": [
            {"from": "off", "to": "on", "when": {"count": "on", "ge": 1}},
            {"from": "off", "to": "hot", "when": {"count": "on", "ge": 2}},
        ],
    }
    swapped = copy.deepcopy(data)
    swapped["rules"].reverse()
    assert behaviour(validate(data).automaton) != behaviour(validate(swapped).automaton)


@pytest.mark.parametrize("preset_id", preset_ids())
def test_every_preset_is_comparable(preset_id):
    assert summary(preset(preset_id), with_world=True)["behaviour"][0] in {"table", "elementary"}


# --- Corpus structure -----------------------------------------------------------------------


def test_every_file_names_a_preset():
    names = {p.stem for p in corpus_files()}
    assert names - {UNSUPPORTED} <= set(preset_ids())
    assert UNSUPPORTED in names


@pytest.mark.parametrize("preset_id", preset_ids())
def test_every_preset_has_three_plain_descriptions(preset_id):
    path = CORPUS_DIR / f"{preset_id}.txt"
    assert path.is_file(), f"no corpus file for {preset_id}"
    plain = [b for b in load_corpus(path) if not b.needs]
    assert len(plain) >= 3


def test_only_known_features_are_used():
    for block in all_blocks(False) + all_blocks(True):
        assert block.needs <= KNOWN_FEATURES, f"{block.file}.txt:{block.line}"


def test_unsupported_cases_exist():
    assert len(all_blocks(True)) >= 10


# --- Parsing (switches on when the parser exists) -------------------------------------------


def _parse_or_skip(block: Block):
    parse = getattr(nlp, "parse", None)
    if parse is None:
        pytest.skip("cellab.nlp.parse does not exist yet")
    missing = block.needs - set(getattr(nlp, "FEATURES", ()))
    if missing:
        pytest.skip(f"needs {', '.join(sorted(missing))}")
    return parse(block.text)


def _block_id(block: Block) -> str:
    return f"{block.file}:{block.line}"


@pytest.mark.parametrize("block", all_blocks(False), ids=_block_id)
def test_description_parses_to_its_preset(block):
    result = _parse_or_skip(block)
    assert result.automaton is not None, [str(i) for i in result.issues]
    with_world = "initial-world" in block.needs
    assert summary(result.automaton, with_world) == summary(preset(block.file), with_world)


@pytest.mark.parametrize("block", all_blocks(True), ids=_block_id)
def test_unsupported_description_reports_an_issue(block):
    result = _parse_or_skip(block)
    # Notices about applied defaults (another level, such as "info") must not count as a problem.
    problems = [i for i in result.issues if i.level in {"error", "warning"}]
    assert problems or getattr(result, "questions", None)
