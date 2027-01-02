"""Reads conditions on neighbour counts: "exactly 3 of its neighbours are alive"."""

from __future__ import annotations

import re

from cellab.nlp.words import NUMBER, read_number

N = NUMBER
NEIGHBOURS = (
    r"(?:(?:direct |immediate |surrounding |adjacent )?neighbours?"
    r"|(?:neighbouring|surrounding|adjacent) cells?|cells? around it)"
)
# "of its 8 neighbours", "all four neighbours": the number says which neighbourhood is meant.
NEIGHBOUR_TOTAL = re.compile(
    rf"\b(?:of (?:its|the|their|all)|all(?: of)?(?: its| the)?) (?P<total>{N})"
    rf"(?P<four> orthogonal)? {NEIGHBOURS}\b"
)

_EXACTLY = r"(?:exactly|precisely|only|just)"
_LIST = rf"{N}(?:, ?{N})*,? or {N}"
_AT_LEAST = r"(?:at least|no (?:fewer|less) than)"
_AT_MOST = r"(?:at most|up to|(?:no|not) more than)"
_QUANTITIES = (
    (rf"{_AT_LEAST} (?P<v>{N})|(?P<w>{N}) or more|>= ?(?P<x>{N})", "ge"),
    (rf"{_AT_MOST} (?P<v>{N})|(?P<w>{N}) or (?:fewer|less)|<= ?(?P<x>{N})", "le"),
    (rf"(?:more|greater) than (?P<v>{N})|over (?P<w>{N})|> ?(?P<x>{N})", "gt"),
    (rf"(?:fewer|less) than (?P<v>{N})|under (?P<w>{N})|< ?(?P<x>{N})", "lt"),
    (rf"(?:not(?: exactly)?|other than) (?P<v>{N})", "ne"),
    (rf"(?:{_EXACTLY} )?(?P<v>{N})", "eq"),
)
_COMPILED = [(re.compile(p), op) for p, op in _QUANTITIES]
_BETWEEN = re.compile(rf"between (?P<low>{N}) and (?P<high>{N})|(?P<a>{N}) ?(?:to|-) ?(?P<b>{N})")
_ONE_OF = re.compile(rf"(?:{_EXACTLY} |either )?(?P<list>{_LIST})")
_NONE_OF = re.compile(rf"(?:not|other than|neither) (?P<list>{N}(?:(?:, ?| or | nor ){N})+)")
_SOME = re.compile(r"any|some|an?")
_MAJORITY = re.compile(r"(?:the |a )?majority|most|more than half")
_HALF = re.compile(
    rf"(?:(?P<op>{_AT_LEAST}|{_AT_MOST}|{_EXACTLY}|(?:fewer|less|more) than) )?half(?: the| its)?"
    r"(?P<after> or (?:more|fewer|less))?"
)
_PARITY = re.compile(r"(?:an? )?(?P<which>odd|even) number(?: of)?")
# "does not have 3 alive neighbours", "is not next to a fire cell"
_HAS_NOT = re.compile(
    r"(?:(?:it|they|the cell) )?(?:(?:does|do) not (?P<has>have|touch)|(?:is|are) not"
    r"(?= (?:next|adjacent) to| touching| surrounded by)) (?P<rest>.+)"
)

_OWN_VERB = re.compile(r"(?:(?:it|they|the cell) )?(?:has|have|is|are|does|do|touch(?:es)?)\b")

_NEGATED = {"eq": "ne", "ne": "eq", "lt": "ge", "ge": "lt", "gt": "le", "le": "gt"}
_NEGATED |= {"in": "not_in", "not_in": "in"}

Condition = dict | str  # the JSON form; "always" = no condition


def _numbers(text: str) -> list[int]:
    return [read_number(n) for n in re.findall(N, text)]


def read_quantity(text: str) -> dict | None:
    """The comparison a quantity stands for, e.g. {"ge": 2} for "2 or more"."""
    if text in ("no", "none"):
        return {"eq": 0}
    if _SOME.fullmatch(text):
        return {"ge": 1}
    for pattern, op in _COMPILED:
        if match := pattern.fullmatch(text):
            value = next(v for v in match.groups() if v is not None)
            return {op: read_number(value)}
    if match := _BETWEEN.fullmatch(text):
        low, high = (v for v in match.groups() if v is not None)
        return {"between": [read_number(low), read_number(high)]}
    if match := _ONE_OF.fullmatch(text):
        return {"in": _numbers(match["list"])}
    if match := _NONE_OF.fullmatch(text):
        return {"not_in": _numbers(match["list"])}
    return None


def negate(condition: Condition) -> dict:
    """The opposite of a condition (not of "always")."""
    if "count" in condition:
        op, value = next((k, v) for k, v in condition.items() if k != "count")
        if op in _NEGATED:
            return {"count": condition["count"], _NEGATED[op]: value}
    return condition.get("not", {"not": condition})


def counts_allowed(condition: Condition, size: int) -> tuple[object, set[int]] | None:
    """(what is counted, the counts that satisfy it), when only one thing is counted."""
    if condition == "always":
        return None
    if "not" in condition:
        inner = counts_allowed(condition["not"], size)
        return inner and (inner[0], set(range(size + 1)) - inner[1])
    for key, join in (("any", set.union), ("all", set.intersection)):
        if key in condition:
            parts = [counts_allowed(c, size) for c in condition[key]]
            if None in parts or any(p[0] != parts[0][0] for p in parts):
                return None
            return parts[0][0], join(*(p[1] for p in parts))
    op, v = next((k, v) for k, v in condition.items() if k != "count")
    test = {
        "eq": lambda n: n == v,
        "ne": lambda n: n != v,
        "lt": lambda n: n < v,
        "le": lambda n: n <= v,
        "gt": lambda n: n > v,
        "ge": lambda n: n >= v,
        "in": lambda n: n in v,
        "not_in": lambda n: n not in v,
        "between": lambda n: v[0] <= n <= v[1],
    }[op]
    return condition["count"], {n for n in range(size + 1) if test(n)}


class ConditionReader:
    """Reads conditions about the given states; `size` is the number of neighbours of a cell."""

    def __init__(self, words: dict[str, str], names: list[str], size: int) -> None:
        self.words, self.names, self.size = words, names, size
        state = "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))
        states = rf"(?P<states>(?:not )?(?:{state})(?:(?:, ?|,? or )(?:{state}))*)"
        of_its = rf"(?: of (?:its|the|their|all)(?: {N}(?: orthogonal)?)?)?"
        has = r"(?:(?:(?:it|they|the cell|there) )?(?:has|have|is|are|sees?|counts?) )?"
        near = r"(?:(?:it|they) )?(?:(?:(?:is|are) )?(?:surrounded by|next to)|touch(?:es)?)"
        be = (
            r"(?: (?:that |which )?(?:(?:is|are)(?: an?| in(?: the)? state| equal to)?"
            r"|holds?|have|has|equal to|(?:in|with)(?: the)? (?:state|value|colour)))?"
        )
        beside = r"(?:(?:it|they) )?(?:(?:is|are) )?(?:next to|adjacent to|touch(?:es|ing)?)"
        by_it = r"(?:around|next to|near|touching|adjacent to) (?:it|them)"
        self.atoms = [
            re.compile(p)
            for p in (
                rf"{has}(?P<all>all)(?: of)?(?: its| the)?(?: {N})? {NEIGHBOURS} are {states}",
                rf"{has}a number of {states} {NEIGHBOURS} (?P<q>other than .+)",
                rf"{has}(?P<q>.+?) {states} {NEIGHBOURS}",
                rf"{has}(?P<q>.+?){of_its} {NEIGHBOURS}{be} {states}(?: cells?)?",
                rf"(?:the )?number of (?:its )?{states} {NEIGHBOURS} is (?P<q>.+)",
                rf"{near} (?P<q>.+?) {states}(?: cells?| {NEIGHBOURS})?",
                rf"{has}(?P<q>.+?) {states}(?: cells?)? {by_it}",
                # At least one:
                rf"{beside} {states}(?: cells?| {NEIGHBOURS})?",
                rf"there (?:is|are) {states}(?: cells?)? {by_it}",
            )
        ]

    def _states(self, text: str) -> str | list[str]:
        negated = text.startswith("not ")
        found = [self.words[w] for w in re.split(r",? or |, ?", text.removeprefix("not "))]
        found = list(dict.fromkeys(found))
        if negated:
            found = [name for name in self.names if name not in found]
        return found[0] if len(found) == 1 else found

    def _quantities(self, text: str, states: str | list[str]) -> dict | None:
        """One quantity, or several joined by one kind of connector ("... or more than 3")."""
        if _MAJORITY.fullmatch(text):
            return {"count": states, "ge": self.size // 2 + 1}
        if match := _HALF.fullmatch(text):
            return self._half(match, states)
        if match := _PARITY.fullmatch(text):
            return {"count": states, "in": list(range(match["which"] == "odd", self.size + 1, 2))}
        if single := read_quantity(text):
            return {"count": states, **single}
        for word, key in (("or", "any"), ("and", "all")):
            for joint in re.finditer(rf",? {word} ", text):
                left = read_quantity(text[: joint.start()])
                right = read_quantity(text[joint.end() :])
                if left and right:
                    return {key: [{"count": states, **left}, {"count": states, **right}]}
        return None

    def _half(self, match: re.Match, states: str | list[str]) -> dict | None:
        """ "At least half": of 9 neighbours that is 5 or more, and no count is exactly half."""
        op, after = match["op"] or "", match["after"] or ""
        if op and after:
            return None
        up, down = (self.size + 1) // 2, self.size // 2
        if re.fullmatch(_AT_LEAST, op) or after == " or more":
            return {"count": states, "ge": up}
        if re.fullmatch(_AT_MOST, op) or after:
            return {"count": states, "le": down}
        if op in ("fewer than", "less than"):
            return {"count": states, "lt": up}
        if op == "more than":
            return {"count": states, "gt": down}
        return {"count": states, "eq": down} if up == down else None

    def _atom(self, text: str) -> dict | None:
        if match := _HAS_NOT.fullmatch(text):
            verb = {"have": "has ", "touch": "touches "}.get(match["has"], "")
            opposite = self._atom(verb + match["rest"])
            if opposite is None or "count" not in opposite:
                return None
            if opposite.get("ge") == 1:  # "does not have any"
                return {"count": opposite["count"], "eq": 0}
            return negate(opposite)
        for pattern in self.atoms:
            if match := pattern.fullmatch(text):
                states = self._states(match["states"])
                if match.groupdict().get("all"):
                    return {"count": states, "eq": self.size} if states else None
                condition = self._quantities(match.groupdict().get("q") or "any", states)
                if condition and states:
                    return condition
        return None

    def read(self, text: str) -> dict | None:
        """The condition, or None when it is not understood.

        "and" and "or" are not mixed: "a and b or c" has two meanings.
        """
        if condition := self._atom(text):
            return condition
        for word, key in (("and", "all"), ("or", "any")):
            if items := self._joined(text, rf",? {word} "):
                return {key: items}
        return None

    def _joined(self, text: str, joint: str) -> list[dict] | None:
        for match in re.finditer(joint, text):
            left = self._atom(text[: match.start()])
            if left is None:
                continue
            rest = text[match.end() :]
            if _HAS_NOT.match(text) and not _OWN_VERB.match(rest):
                continue  # "does not have 2 a neighbours and 3 b neighbours": without both?
            if last := self._atom(rest):
                return [left, last]
            if others := self._joined(rest, joint):
                return [left, *others]
        return None
