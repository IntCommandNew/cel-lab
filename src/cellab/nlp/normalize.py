"""Splits a description into sentences and unifies their wording.

The normalised text is what the templates match; every character of it remembers which part of the
original text it came from, so results can point at the user's own words.

Number words are left as words, because they can also be state names ("a two cell becomes three if
at least two neighbours are three"): templates read them with `cellab.nlp.words.NUMBER`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from functools import lru_cache

from cellab.nlp.families import names_known

# Typed or pasted characters with a keyboard equivalent of the same length.
_CHARACTERS = str.maketrans(
    {
        "\u2018": "'",  # curly quotes
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2010": "-",  # hyphens and dashes
        "\u2011": "-",
        "\u2012": "-",
        "\u2013": "-",
        "\u2014": "-",
        "\u2212": "-",
        "\u2022": "-",  # bullet
        "\u00d7": "x",  # multiplication sign
        "\u00a0": " ",  # no-break space
    }
)

# (pattern, replacement) on lower-case text, a space meaning any whitespace. The first one that
# matches at a position wins.
_WORDINGS = (
    (r"\s*(?:[-=]+>|\u2192|\u21d2)\s*", " becomes "),
    # "without water neighbours", not "without neighbours" or "life without death"
    (r"\bwithout(?: any| an?)?(?= (?!any\b|an?\b|the\b|its\b)[\w-]+ neighbou?rs?\b)", "with no"),
    (
        r"\b(?:will )?(?:becomes?|(?:turn|transform|evolve)s? into|turns? to"
        r"|(?:change|convert)s? (?:in)?to|switch(?:es)? to"
        r"|(?:melt|decay|develop|grow|condense|evaporate|harden)s? into|cools?(?: down)? (?:in)?to"
        r"|(?:go(?:es)?(?: back)?|returns?|reverts?|turns? back) (?:in)?to"
        r"(?= (?!the next\b|its next\b)))\b",
        "becomes",
    ),
    (r"\b(?:is|are|gets?) (?:turned|changed|converted|transformed) (?:in)?to\b", "becomes"),
    (r"\bno (?:(?:live|living|alive) )?cells? (?:ever )?survives?\b", "every live cell dies"),
    (r"\bnever survives?\b", "dies"),
    (r"\bdies? or (?:stays?|remains?) dead\b", "dies"),
    (r"\belectron[- ]head(?=s?\b)", "head"),  # Wireworld's cells
    (r"\belectron[- ]tail(?=s?\b)", "tail"),
    (r"\bneighbor", "neighbour"),
    (r"\bcenter(?=s?\b|ed\b)", "centre"),
    (r"\bcolor", "colour"),
    (r"\bgray\b", "grey"),
    (r"\bcan(?:'t|not)\b", "can not"),
    (r"\bwon't\b", "will not"),
    (r"(?<=[a-z])n't\b", " not"),
    (r"(?:(?<=\bit)|(?<=\bthat))'s\b", " is"),
    ("\u2265", ">="),
    ("\u2264", "<="),
    (r"\s+", " "),
)
_REWRITE = re.compile(
    "|".join(f"(?P<w{i}>{p})" for i, (p, _) in enumerate(_WORDINGS)).replace(" ", r"\s+")
)

_BULLET = re.compile(r"[ \t]*[-*][ \t]+")
_NUMBERED = re.compile(r"[ \t]*(?:\d+[.)]|rule [1-9] ?[:)])[ \t]+")
_SENTENCE_END = re.compile(r"[.!?;]+(?=\s|$)")
# "Start with this pattern:" and the rows under it; a row is one word or single characters.
_DRAWN = re.compile(
    r"^(?=[^\n]*\b(?:start|starts|starting|initial|initially|begin|pattern)\b)[^\n]*:[ \t]*\r?"
    r"(?:\n(?P<rows>(?:[ \t]*(?:\S+|\S(?:[ \t]\S)+)[ \t]*\r?(?:\n|\Z))+)"
    r"|(?P<row>[.#01]+)[ \t]*\r?(?:\n|\Z))",
    re.MULTILINE,
)
# "rule 30 on a row of 81 cells, starting with one alive cell": the start is its own sentence.
_START_JOINT = re.compile(
    r",? (?:(?:and|then|that|which|but) )*(?=(?:starts?|starting|begins?|beginning) (?:with|from) )"
)
# Giving the automaton a name; what it is called keeps the user's capitals.
NAMING = re.compile(
    r"(?:(?:please )?(?:call|name) (?:(?:the|this) automaton|it|this)"
    r"|(?:(?:the|this) automaton|it|this) is (?:called|named)"
    r"|(?:(?:the|its) )?name(?: is|:)) (?P<name>.+)"
)
# "Call it Night sky, on a 50 x 50 grid": what follows the name is its own sentence. Words that
# only a description has; a name with a comma and one of them can be written in quotes.
_AFTER_NAME = re.compile(
    r"(?:, (?:and |but |with )?|,? (?=on an? [^,]*\d)| and (?=(?:make|use|set|let|give|put)\b))"
    r"(?=.*(?:\b(?:cells?|grid|edges?|neighbours?|rows?|columns?|states?|start(?:s|ing)?|wrap\w*"
    r"|becomes?|born|dies?|survives?|turns?|neighbourhood|torus|toroidal|radius \d+|rule \d+"
    r"|threshold)\b|\d ?(?:x|by) ?\d|\bb\d*/s\d*))"
)
# "Game of Life, but a dead cell with 6 live neighbours is born": what follows is its own
# sentence. Not when the first part is a rule itself, whose "but" joins two clauses.
_CHANGED = re.compile(
    r",? (?:but|except|with (?:the|one) (?:difference|exception|change))(?: that)?,? (?:also )?"
    r"|,? where (?=.*\b(?:becomes?|born|dies?|survives?|turns?|stays?|comes?)\b)"
)
_NO_CHANGE = re.compile(r"\b(?:if|when|whenever|unless|becomes?|born|dies?|survives?|stays?)\b")
_SETTING = re.compile(r"(?:with|on|in|without|using)\b")  # "but with a 50 by 50 grid"
# "People are healthy, sick or immune": then "person" and "people" mean cells in every sentence.
_NOUNS = (
    ("person", "people"),
    ("person", "persons"),
    ("individual", "individuals"),
    ("agent", "agents"),
    ("square", "squares"),
    ("tile", "tiles"),
    ("site", "sites"),
    ("patch", "patches"),
)
_CALLED = re.compile(
    rf"(?:(?:an?|each|every|the|all) )?(?P<noun>{'|'.join(w for pair in _NOUNS for w in pair)})"
    r" (?:can be|may be|must be|is|are)(?: always)?(?: either)? [^,]+(?:,| or ).+"
)
_EDGES = " \t\r\n.!?;:,"


@dataclass(frozen=True)
class Sentence:
    text: str  # normalised, without the final punctuation
    starts: tuple[int, ...]  # per character of `text`: where its source starts and ends
    ends: tuple[int, ...]
    rows: tuple[str, ...] = ()  # a pattern drawn under the sentence, as typed
    rows_at: tuple[int, int] = (0, 0)  # where it is in the original text

    @property
    def start(self) -> int:
        return self.starts[0]

    @property
    def end(self) -> int:
        return self.ends[-1]

    def source(self, start: int, end: int) -> tuple[int, int]:
        """The range of the original text behind `text[start:end]` (a regex match's span)."""
        if not 0 <= start < end <= len(self.text):
            raise ValueError(f"No text at {start}:{end}.")
        return self.starts[start], self.ends[end - 1]

    def spliced(self, start: int, end: int, new: str) -> Sentence:
        """The sentence with `start:end` replaced; the new characters point at the old ones."""
        a, b = self.source(start, end)
        return replace(
            self,
            text=self.text[:start] + new + self.text[end:],
            starts=self.starts[:start] + (a,) * len(new) + self.starts[end:],
            ends=self.ends[:start] + (b,) * len(new) + self.ends[end:],
        )


def _clean(text: str) -> str:
    """Lower case and keyboard characters; the length never changes."""
    text = text.translate(_CHARACTERS)
    return "".join(c.lower() if len(c.lower()) == 1 else c for c in text)


def _rewrite(clean: str, start: int, end: int) -> Sentence:
    text: list[str] = []
    starts: list[int] = []
    ends: list[int] = []
    at = start
    while at < end:
        match = _REWRITE.match(clean, at, end)
        if match:
            new = _WORDINGS[int(match.lastgroup[1:])][1]
            stop = match.end()
            source = [(at, stop)] * len(new)
        else:
            new, stop = clean[at], at + 1
            source = [(at, stop)]
        text.append(new)
        starts += [s for s, _ in source]
        ends += [e for _, e in source]
        at = stop
    return Sentence("".join(text), tuple(starts), tuple(ends))


def _line_starts_sentence(line: str, before: str) -> bool:
    """Whether a new line is a new sentence, not the wrapped rest of the one before."""
    before = before.rstrip()
    if not before or not line.strip() or before.endswith(":"):
        return True
    return line.lstrip()[0].isupper() and not before.endswith(",")


def _pieces(text: str, clean: str) -> list[tuple[int, int]]:
    """Ranges of the sentences and list items; their edges still hold spaces and punctuation."""
    cuts: list[tuple[int, int]] = []  # (end of a piece, start of the next one)
    at, before, in_list = 0, "", False
    for line in text.splitlines(keepends=True):
        lead = clean[at : at + len(line)]
        ended = not before.strip() or before.rstrip()[-1] in ".!?;:"
        marker = _BULLET.match(lead)
        if marker is None and (ended or in_list):
            marker = _NUMBERED.match(lead)
        in_list = marker is not None or (in_list and bool(line.strip()))
        if marker:
            cuts.append((at, at + marker.end()))
        elif _line_starts_sentence(line, before):
            cuts.append((at, at))
        body = marker.end() if marker else 0
        for end in _SENTENCE_END.finditer(lead, body):
            cuts.append((at + end.start(), at + end.end()))
        at += len(line)
        before = line
    begins = [0] + [start for _, start in cuts]
    return list(zip(begins, [end for end, _ in cuts] + [len(text)], strict=True))


def _split_start(sentence: Sentence) -> list[Sentence]:
    match = _START_JOINT.search(sentence.text)
    if match is None or re.fullmatch(r"(?:the |a )?\w+", sentence.text[: match.start()]):
        return [sentence]  # "the world starts with ..."
    a, b = match.span()
    return [
        Sentence(sentence.text[:a], sentence.starts[:a], sentence.ends[:a]),
        Sentence(sentence.text[b:], sentence.starts[b:], sentence.ends[b:]),
    ]


def _split_name(sentence: Sentence) -> list[Sentence]:
    naming = NAMING.fullmatch(sentence.text)
    if naming is None or naming["name"][0] in "\"'\u201c\u2018":
        return [sentence]
    match = _AFTER_NAME.search(sentence.text, naming.start("name") + 1)
    if match is None or "(" in re.sub(r"\([^()]*\)", "", sentence.text[: match.start()]):
        return [sentence]
    a, b = match.span()
    return [
        Sentence(sentence.text[:a], sentence.starts[:a], sentence.ends[:a]),
        Sentence(sentence.text[b:], sentence.starts[b:], sentence.ends[b:]),
    ]


def _split_changes(sentence: Sentence) -> list[Sentence]:
    """A known automaton and what is different from it."""
    match = _CHANGED.search(sentence.text)
    if match is None or NAMING.fullmatch(sentence.text):
        return [sentence]
    a, b = match.span()
    head = sentence.text[:a]
    if b == len(sentence.text) or _NO_CHANGE.search(head) or not names_known(head):
        return [sentence]
    if _SETTING.match(sentence.text, b):
        return [sentence.spliced(a, b, " ")]
    return [
        Sentence(head, sentence.starts[:a], sentence.ends[:a]),
        Sentence(sentence.text[b:], sentence.starts[b:], sentence.ends[b:]),
    ]


def _as_cells(found: list[Sentence]) -> list[Sentence]:
    """The sentences with "cell" for the word the user has for a cell, if one is introduced."""
    called = next((m["noun"] for s in found if (m := _CALLED.fullmatch(s.text))), None)
    if called is None:
        return found
    words = {}
    for one, many in _NOUNS:
        if called in (one, many):
            words |= {one: "cell", many: "cells"}
    noun = re.compile(rf"\b(?:{'|'.join(words)})\b")
    result = []
    for sentence in found:
        for match in reversed(list(noun.finditer(sentence.text))):
            sentence = sentence.spliced(*match.span(), words[match[0]])
        result.append(sentence)
    return result


def _drawn_patterns(clean: str) -> list[tuple[int, int]]:
    places = []
    for match in _DRAWN.finditer(clean):
        start, end = match.span("rows" if match["rows"] else "row")
        while clean[end - 1].isspace():
            end -= 1
        places.append((start, end))
    return places


def _blanked(text: str, places: list[tuple[int, int]]) -> str:
    """The text without the drawn patterns, whose "." would end a sentence."""
    for start, end in places:
        blank = "".join(c if c == "\n" else " " for c in text[start:end])
        text = text[:start] + blank + text[end:]
    return text


def sentences(text: str) -> list[Sentence]:
    """The sentences of a description, normalised, in order. Clauses after ";" are sentences."""
    clean = _clean(text)
    drawn = _drawn_patterns(clean)
    clean = _blanked(clean, drawn)
    result = []
    for start, end in _pieces(_blanked(text, drawn), clean):
        while start < end and clean[start] in _EDGES:
            start += 1
        while end > start and clean[end - 1] in _EDGES:
            end -= 1
        if start < end:
            for part in _split_name(_rewrite(clean, start, end)):
                for piece in _split_start(part):
                    result += _split_changes(piece)
    for start, end in drawn:
        at = max(i for i, s in enumerate(result) if s.end <= start)
        rows = tuple(text[start:end].splitlines())
        result[at] = replace(result[at], rows=rows, rows_at=(start, end))
    return _as_cells(result)


@lru_cache(maxsize=1000)
def normal_name(name: str) -> str:
    """A state's name as it is in normalised text ("Gray" -> "grey")."""
    found = sentences(name)
    return found[0].text if len(found) == 1 else name.lower()
