"""Known automata, by name or by a shorthand for a whole family of them.

Families: life-like rules ("B36/S23": born with 3 or 6 live neighbours, surviving with 2 or 3),
elementary rules ("rule 110") and cyclic automata ("cyclic automaton with 5 states and threshold
3"). Their definitions are generated; a member that is also a preset is that preset.
"""

from __future__ import annotations

import colorsys
import json
import re
from collections.abc import Callable
from dataclasses import dataclass

from cellab.model.looks import STATE_COLORS, fill_looks
from cellab.nlp.words import NUMBER, SMALL_NUMBERS, read_number
from cellab.presets import preset_path

N = NUMBER
DEFAULT_THRESHOLD = 2  # of cyclic automata, as in the preset


@dataclass(frozen=True)
class Family:
    """One member of a family, e.g. ("life", ("36", "23")), ("elementary", 110), ("cyclic", 5)."""

    kind: str
    key: object


Known = str | Family  # a preset id, or a member that is not a preset

_PRESETS = {
    "game-of-life": Family("life", ("3", "23")),
    "highlife": Family("life", ("36", "23")),
    "seeds": Family("life", ("2", "")),
    "rule-30": Family("elementary", 30),
    "cyclic-4": Family("cyclic", 4),
}
_LIFE_NAMES = {
    ("36", "23"): "HighLife",
    ("2", ""): "Seeds",
    ("3678", "34678"): "Day and Night",
    ("3", "012345678"): "Life without death",
}


def member(kind: str, key: object) -> Known:
    family = Family(kind, key)
    return next((preset for preset, same in _PRESETS.items() if same == family), family)


def known_family(known: Known) -> Family | None:
    return known if isinstance(known, Family) else _PRESETS.get(known)


# --- Definitions ----------------------------------------------------------------------------


def _life(key: tuple[str, str], names: list[str]) -> dict:
    birth, survival = ([int(d) for d in digits] for digits in key)
    dead, alive = names
    rules = []
    if not survival:
        rules.append({"from": alive, "to": dead})
    elif len(survival) < 9:  # with all of 0 to 8 no cell dies
        rules.append({"from": alive, "to": dead, "when": {"count": alive, "not_in": survival}})
    if birth:
        rules.append({"from": dead, "to": alive, "when": {"count": alive, "in": birth}})
    rule = f"B{key[0]}/S{key[1]}"
    return {
        "name": f"{_LIFE_NAMES[key]} ({rule})" if key in _LIFE_NAMES else f"Life-like {rule}",
        "grid": {"width": 40, "height": 30, "boundary": "wrap"},
        "neighborhood": {"type": "moore", "radius": 1},
        "rules": rules,
    }


def _elementary(code: int, names: list[str]) -> dict:
    return {
        "name": f"Rule {code}",
        "grid": {"width": 81, "height": 1, "boundary": {"fixed": names[0]}},
        "neighborhood": {"type": "elementary", "radius": 1},
        "rules": [{"kind": "elementary", "code": code}],
    }


def cycle_rules(names: list[str], threshold: int) -> list[dict]:
    return [
        {"from": state, "to": after, "when": {"count": after, "ge": threshold}}
        for state, after in zip(names, [*names[1:], names[0]], strict=True)
    ]


def _cyclic(count: int, names: list[str]) -> dict:
    share = round(1 / count, 4)
    return {
        "name": f"Cyclic ({count} states)",
        "grid": {"width": 60, "height": 45, "boundary": "wrap"},
        "neighborhood": {"type": "moore", "radius": 1},
        "rules": cycle_rules(names, DEFAULT_THRESHOLD),
        "initial_world": {
            "kind": "random",
            "probabilities": dict.fromkeys(names[1:], share),
            "seed": 1,
        },
    }


def _colors(kind: str, count: int) -> list[str]:
    if kind != "cyclic":
        return STATE_COLORS[:count]
    if count < len(STATE_COLORS):
        return STATE_COLORS[1 : count + 1]
    wheel = (colorsys.hls_to_rgb(i / count, 0.35 + 0.25 * (i % 2), 0.6) for i in range(count))
    return ["#" + "".join(f"{round(255 * part):02X}" for part in rgb) for rgb in wheel]


_BUILD = {"life": _life, "elementary": _elementary, "cyclic": _cyclic}


def _own_names(family: Family) -> list[str]:
    return list(SMALL_NUMBERS[: family.key]) if family.kind == "cyclic" else ["dead", "alive"]


def known_definition(known: Known, names: list[str] | None = None) -> dict:
    """The definition of a known automaton; a family member can have other state names (as many,
    the background or first state of the cycle first)."""
    if isinstance(known, str) and names is None:
        return json.loads(preset_path(known).read_text(encoding="utf-8"))
    family = known_family(known)
    symbols = {"cyclic": "0123456789ABCDEFGHIJ", "elementary": "01", "life": ".#"}[family.kind]
    used = names or _own_names(family)
    states = [
        {"name": name, "color": color}
        for name, color in zip(used, _colors(family.kind, len(used)), strict=True)
    ]
    if names is None:
        states = [{**s, "symbol": symbols[i]} for i, s in enumerate(states)]
    return {
        **_BUILD[family.kind](family.key, used),
        "states": fill_looks(states),
        "default_state": used[0],
    }


# --- Shorthands -----------------------------------------------------------------------------

Facts = dict[str, object]  # World field -> value


def _read_life(match: re.Match) -> Facts | str:
    birth, survival = ("".join(sorted(set(match[g]))) for g in ("b", "s"))
    if "9" in birth + survival:
        return "a cell has at most 8 neighbours, so the digits go from 0 to 8"
    return {"known": member("life", (birth, survival)), "shorthand": True}


def _read_elementary(match: re.Match) -> Facts | str:
    code = read_number(next(v for v in match.groups() if v))
    if code > 255:
        return "Elementary rules go from 0 to 255"
    return {"known": member("elementary", code), "shorthand": True}


def _read_cyclic(match: re.Match) -> Facts | str:
    count = read_number(next(v for v in match.groups() if v))
    if not 2 <= count <= len(SMALL_NUMBERS):
        return f"a cyclic automaton has 2 to {len(SMALL_NUMBERS)} states"
    return {"known": member("cyclic", count), "shorthand": True}


_AUTOMATON = r"(?:cellular )?automat(?:on|a)"
_RULE = (
    rf"(?:\blife(?:[- ]like)? )?(?:\b{_AUTOMATON} )?(?:\b(?:with|using|following) )?(?:\bthe )?"
    r"(?:\brule(?: ?string)?(?: is|:)? )?"
)
_B, _S = r"b(?P<b>\d*)", r"s(?P<s>\d*)"
_HAS_DIGIT = r"(?<![\w/])(?=[bs/ ]*\d)"  # "a/b/s" may be a list of states
_SILVERMAN = r"(?:(?:brian )?silverman's )?"
_SEEDS_ASKED = (
    r"(?:(?:please |let's |(?:i|we) (?:want|would like) to |i'd like to )?"
    r"(?:simulate|run|use|model) |show me |(?:this|here) is )?(?:the rules? of )?"
)
# "seeds on a 60 x 60 grid", not "seeds on a 60 x 60 grid grow into plants"; "|" was read already
_ON_A_GRID = (
    r"(?:,? (?:on|with|in)|,) (?=.*[\d|])(?!.*\b(?:becomes|grow|dies?|if|when|neighbours?)\b)"
)
_CYCLIC = rf"\bcyclic {_AUTOMATON}"

# Names of known automata -> preset id; shorthands for families of them are below.
KNOWN = {
    r"(?:conway's )?game of life": "game-of-life",
    r"brian's brain": "brians-brain",
    r"crystal growth": "crystal-growth",
    # The versions with chances first: their names contain the names of the others.
    r"forest fire (?:model )?(?:with|\()\s?(?:regrowth and lightning|lightning and regrowth"
    r"|regrowth, lightning|lightning|regrowth|chances)\b": "forest-fire-lightning",
    r"(?:stochastic|probabilistic) forest fire(?: model)?\b": "forest-fire-lightning",
    r"sir (?:epidemic|model) (?:with |\()(?:chances|probabilities)\b": "sir-epidemic-chances",
    r"(?:stochastic|probabilistic) sir (?:epidemic|model)\b": "sir-epidemic-chances",
    r"forest fire": "forest-fire",
    r"sir (?:epidemic|model)": "sir-epidemic",
    r"voter model": "voter",
    r"wire[- ]?world\b": "wireworld",
}

# In order: the first one that matches a place in the text is used there.
SHORTHANDS: tuple[tuple[str, Callable[[re.Match], Facts | str]], ...] = (
    (rf"{_RULE}{_HAS_DIGIT}{_B}(?: ?/ ?|(?<=\d)){_S}(?![\w/-])", _read_life),
    (rf"{_RULE}{_HAS_DIGIT}{_S} ?/ ?{_B}(?![\w/-])", _read_life),
    (r"\bhigh[- ]?life\b", lambda m: {"known": member("life", ("36", "23")), "shorthand": True}),
    (
        # Only as a name: "start with 5 seeds" and "seeds become plants" are about cells.
        rf"^(?:\|+ )?(?:to )?{_SEEDS_ASKED}{_SILVERMAN}seeds"
        rf"(?= by (?:brian )?silverman$|{_ON_A_GRID}|$)"
        rf"|\b{_SILVERMAN}seeds (?:{_AUTOMATON}|model|simulation|rules?|world)\b",
        lambda m: {"known": member("life", ("2", "")), "shorthand": True},
    ),
    (
        r"\blife without death\b",
        lambda m: {"known": member("life", ("3", "012345678")), "shorthand": True},
    ),
    (
        rf"(?:\b(?:wolfram's |wolfram |elementary )?(?:{_AUTOMATON} )?)?\brule (?:number )?(\d+)\b"
        rf"(?!(?<=rule \d) ?:)"  # "rule 1: ..." is a numbered sentence
        rf"|\belementary {_AUTOMATON} (?:number )?(\d+)\b(?! ?(?:cells|x|by|wide|long)\b)",
        _read_elementary,
    ),
    (
        # "with 3 states: rock, paper, scissors" is left for the list of states
        rf"{_CYCLIC}(?= (?:with|of) ({N}) states: )"
        rf"|{_CYCLIC} (?:with|of|having) ({N}) (?:states|colours)\b"
        rf"|({N})[- ]state cyclic {_AUTOMATON}|\bcyclic \(({N}) states\)",
        _read_cyclic,
    ),
    (_CYCLIC, lambda m: {"cyclic": True}),  # as many states as are declared
)


def names_known(text: str) -> bool:
    """Whether a normalised text has the name or shorthand of a known automaton in it."""
    patterns = [rf"\b{pattern}" for pattern in KNOWN] + [pattern for pattern, _ in SHORTHANDS]
    return any(re.search(pattern, text) for pattern in patterns)
