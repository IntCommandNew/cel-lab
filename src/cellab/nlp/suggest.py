"""Explains a sentence the parser could not read, with something the user can do about it.

A correction is only suggested after trying it: the corrected sentence must be readable. Nothing is
corrected silently.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from difflib import SequenceMatcher, get_close_matches
from itertools import product

from cellab.nlp import chances
from cellab.nlp.normalize import Sentence, sentences
from cellab.nlp.start import PATTERN_WORDS, START_CUE
from cellab.nlp.words import NUMBER, state_words

# Sentences the parser reads, for hints; {a} and {b} are two of the user's cell types.
EXAMPLES = (
    "{a} cells become {b} if they have exactly 3 {b} neighbours",
    "{b} cells survive with 2 or 3 {b} neighbours, otherwise they become {a}",
    "{b} cells always become {a}",
    "{a} cells become {b} with probability 0.1",
    "Cells are {a} or {b}",
    "The grid is 40 by 30",
    "The edges wrap around",
    "Cells outside the grid are {a}",
    "Neighbours are the 8 surrounding cells",
    "Only the 4 orthogonal neighbours count",
    "Each cell takes the state of the majority of its neighbours",
    "Start with 20% {b} cells at random",
    "Start with one {b} cell in the centre",
    "Start with a glider at row 5, column 5",
)
# Words worth correcting a typo to, besides the state names and the words of the examples.
_MORE_WORDS = """
    a advances all an and any at automaton becomes between born by cell comes cycle cyclic dies die
    each eight every fewer four game generation has if is its least less life more most moore
    not off on or
    neighbour neighbourhood neumann next no of one other row rule same states stay stays survives
    than the three threshold tie turns two types unless von when world wraps zero five six seven
    nine ten twelve twenty
"""
_VOCABULARY = frozenset(
    re.findall(r"[a-z]+", _MORE_WORDS + PATTERN_WORDS + " ".join(EXAMPLES).lower())
)

# Well-known automata that need more than cells that count their neighbours: name -> (why, known
# automata that come close).
_MOVES = "its cells would have to move"
_NOT_HERE = (
    (
        r"langton(?:'s)? (?:ant|loops?)|turmites?",
        "Langton's Ant and its relatives need directions: cells here can only count their "
        "neighbours",
        ("Wireworld", "Rule 30"),
    ),
    (
        r"(?:abelian |bak-tang-wiesenfeld )?sand ?piles?(?: model)?|falling sand",
        "Sand can not fall or topple here: cells only count their neighbours and pass nothing on",
        ("Forest fire with lightning", "Crystal growth"),
    ),
    (
        r"lattice gas|billiard[- ]ball(?: model)?|margolus|critters|hpp model",
        f"Automata of moving particles are not supported: {_MOVES}",
        ("Wireworld", "Brian's Brain"),
    ),
    (
        r"lenia|smooth ?life",
        "Its cells have values in between; here a cell has one type out of a list",
        ("Conway's Game of Life", "HighLife"),
    ),
    (
        r"wa-?tor|predator[- ](?:and[- ])?prey|lotka[- ]volterra|schelling(?:'s)?(?: model| "
        r"segregation(?: model)?)?|boids",
        f"Animals or people can not walk here: {_MOVES}",
        ("SIR epidemic", "Cyclic automaton with 3 states"),
    ),
)

# What a model of cells that only count neighbours can not do: words -> why.
_OUT_OF_SCOPE = (
    (r"(?<![\w.])-\d+", "A number can not be negative"),
    (
        r"infinite|infinitely|unbounded|endless",
        'The grid needs a size, for example "The grid is 100 by 100". Edges that wrap around come '
        "closest to a world without end",
    ),
    (
        rf"(?:run|simulate|show|play|display)\b.*\b{NUMBER} (?:generations?|steps?|iterations?)",
        "How long to run is not part of the automaton: choose the number of generations next to "
        "the Run button",
    ),
    (
        r"(?:orthogonal|diagonal) neighbours?",
        "Every rule counts the same neighbours. For the 4 orthogonal ones write a sentence of its "
        'own, "Only the 4 orthogonal neighbours count", and just "neighbours" in the rules',
    ),
    (
        r"moves?|moving|walks?|falls?|falling|jumps?|swaps?|forward|backwards?"
        r"|turns? (?:left|right)|below|above|downwards?|upwards?",
        "Cells can not move or tell directions apart: rules can only count the neighbours in "
        "each state",
    ),
    (
        rf"(?:older|younger) than|for (?:more than |at least |exactly )?{NUMBER} "
        rf"(?:generations?|steps?|turns?)|{NUMBER} (?:generations?|steps?|turns?) (?:old|ago)",
        "A cell does not know how long it has been in its state. Use one cell type for each age, "
        "such as young and old",
    ),
    (
        r"energy|age|ages|hungry|hunger|eats?|reproduces?|remembers?|memory",
        "A cell has nothing but its state: rules can only count the neighbours in each state",
    ),
    (
        r"most (?:common|frequent|popular)|plurality"
        r"|more (?!than\b)(?:[\w-]+ ){1,3}than [\w-]+(?: (?:neighbours?|cells?|ones?))?$"
        r"|as many (?:[\w-]+ ){1,3}as",
        "Counts of different states can not be compared. The majority, more than half of the "
        "neighbours, can be used",
    ),
    (
        r"b\d*/s\d*[/\w-]*|\d+/\d+(?:/\d+)?",
        "Rule strings are for two states and count all 8 neighbours alike: write them like B3/S23",
    ),
)


MAX_CASES = 6  # sentences one condition is split into
_IF = re.compile(r"\b(?:if|when|whenever|unless|with|has|have) ")
# Words a pattern in the start can not have -> what to write.
_PLACING = (
    (
        r"(?:rotated|turned|flipped|mirrored|reversed|upside)",
        "A named pattern can not be turned or mirrored: draw it as rows under "
        '"Start with this pattern:"',
    ),
    (r"(?:in|at) (?:the|a|one) corner", 'Say which corner, for example "in the top left corner"'),
)
_NO_STATE = frozenset(
    ["a", "an", "and", "at", "in", "it", "of", "on", "or", "the", "they", "with"]
)  # never a wrong cell type
# Right as they are, though close to a word that is known and says something else: "without" is
# no "with".
_NO_TYPO = frozenset(
    ["without", "after", "before", "until", "except", "never", "neither", "nor", "nothing", "none"]
    + ["cannot", "non", "unlike", "within", "inside", "beside", "besides"]
)
_NOT = re.compile(r"\b(?:never|(?:does|do|will|can) not)\b")
_BARE = re.compile(r"(?<=\s)neighbours?\b")
_BACKGROUND = ("dead", "empty", "off")
_VAGUE = re.compile(r"\b(?:lots|many|few|some|several|most|mostly)\b")


def not_here(sentence: Sentence) -> tuple[str, tuple[str, ...]] | None:
    """Why a well-known automaton can not be described, and which ones to use instead."""
    for pattern, why, instead in _NOT_HERE:
        if re.search(rf"\b(?:{pattern})\b", sentence.text):
            return why, instead
    return None


def out_of_scope(sentence: Sentence) -> str | None:
    """Why the sentence asks for something that is not supported, if it does."""
    if chances.MENTIONED.search(sentence.text) and re.search(r"\d ?/ ?\d", sentence.text):
        return 'Write a chance like "with probability 0.02" or "with a chance of 1 in 50"'
    for pattern, reason in _OUT_OF_SCOPE:
        if re.search(rf"(?<![a-z])(?:{pattern})(?![a-z])", sentence.text):
            return reason
    if START_CUE.search(sentence.text):
        return None
    if chances.VAGUE.search(sentence.text):
        return 'Say how likely it is, for example "with probability 0.1"'
    if chances.MENTIONED.search(sentence.text):
        return 'Write a chance like "with probability 0.1" or "with a 10% chance"'
    return None


def _examples(names: list[str]) -> list[str]:
    a, b = (*names, "dead", "alive")[:2] if len(names) != 1 else (names[0], names[0])
    filled = (e.format(a=a, b=b) for e in EXAMPLES)
    return [e[0].upper() + e[1:] for e in filled]


def closest_example(text: str, names: list[str]) -> str:
    """The example sentence that shares the most words, in order, with a normalised sentence."""
    words = text.split()

    def likeness(example: str) -> float:
        return SequenceMatcher(None, words, sentences(example)[0].text.split()).ratio()

    return max(_examples(names), key=likeness)


class Explainer:
    """`readable(text)` tells whether a sentence would be understood in this description."""

    def __init__(
        self,
        text: str,
        names: list[str],
        readable: Callable[[str], bool],
        vocabulary: frozenset[str] = _VOCABULARY,
    ) -> None:
        self.text, self.names, self.readable = text, names, readable
        self.states = state_words(names)
        self.vocabulary = sorted({*self.states, *vocabulary})

    def _replaced(self, sentence: Sentence, changes: list[tuple[int, int, str]]) -> str:
        """The user's sentence with some words (positions in the normalised text) replaced."""
        result, at = "", sentence.start
        for start, end, new in changes:
            a, b = sentence.source(start, end)
            result += self.text[at:a] + (new.capitalize() if self.text[a].isupper() else new)
            at = b
        return " ".join((result + self.text[at : sentence.end]).split())

    def correction(self, sentence: Sentence) -> str | None:
        """The sentence without its typos, if that makes it readable."""
        changes = self._typos(sentence)
        return self._replaced(sentence, changes) if changes else None

    def _typos(self, sentence: Sentence) -> list[tuple[int, int, str]]:
        """What to replace (as for `_replaced`) so that the sentence is readable."""
        changes, others = [], []
        for match in re.finditer(r"[a-z]{3,}", sentence.text):
            if match[0] in self.vocabulary or match[0] in _NO_TYPO:
                continue
            if close := get_close_matches(match[0], self.vocabulary, n=3, cutoff=0.7):
                changes.append((*match.span(), close[0]))
                others += [(*match.span(), word) for word in close[1:]]
        attempts = [changes] if len(changes) < 2 else [changes, *([c] for c in changes)]
        if len(changes) == 1:  # "strat" is as close to "state" as to "start"
            attempts += [[other] for other in others]
        for attempt in attempts:
            if attempt and self.readable(self._replaced(sentence, attempt)):
                return attempt
        return []

    def unknown_state(self, sentence: Sentence) -> str | None:
        """A word used as a cell type that is not one: with a real one, the sentence is readable."""
        if not self.names:
            return None
        for match in re.finditer(r"[a-z][a-z0-9_-]*", sentence.text):
            if match[0] in self.states or match[0] in _NO_STATE or re.fullmatch(NUMBER, match[0]):
                continue
            if self.readable(self._replaced(sentence, [(*match.span(), self.names[0])])):
                start, end = sentence.source(*match.span())
                return self.text[start:end]
        return None

    def mixes_and_with_or(self, sentence: Sentence) -> bool:
        """Whether the condition is only unreadable because it needs both "and" and "or": each
        side of one of them is readable, and the first side has the other one."""
        condition = _IF.search(sentence.text)
        if condition is None:
            return False
        lead = self.text[sentence.start : sentence.source(0, condition.end())[1]]
        for joint in re.finditer(r",? (and|or) ", sentence.text):
            before = sentence.text[condition.end() : max(joint.start(), condition.end())]
            other = "or" if joint[1] == "and" else "and"
            if not re.search(rf" {other} ", before) or joint.end() >= len(sentence.text):
                continue
            head_end = sentence.source(0, joint.start())[1]
            tail = self.text[sentence.source(joint.end(), len(sentence.text))[0] : sentence.end]
            if self.readable(self.text[sentence.start : head_end]) and self.readable(lead + tail):
                return True
        return False

    def _cases(self, sentence: Sentence) -> list[tuple[str, list[str]]]:
        """Both readings of a condition with "and" and "or": (label, a sentence per case)."""
        condition = _IF.search(sentence.text)
        if (
            condition is None
            or condition[0].startswith("unless")
            or re.search(r"\botherwise\b", sentence.text)
            or chances.MENTIONED.search(sentence.text)
        ):  # a case of its own would change what the rest of the sentence is about
            return []
        begin = condition.end()
        lead = self.text[sentence.start : sentence.source(0, begin)[1]]
        joints = list(re.finditer(r",? (and|or) ", sentence.text[begin:]))
        # The shortest pieces that are conditions: "2 or 3 alive neighbours" is one, not two.
        parts, joined, at, has = [], [], 0, ""
        for joint in [*joints, None]:
            stop = joint.start() if joint else len(sentence.text) - begin
            if stop <= at:
                return []
            a, b = sentence.source(begin + at, begin + stop)
            piece = " ".join(self.text[a:b].split())
            for part in dict.fromkeys((piece, has + piece)):
                if self.readable(lead + part):
                    said = re.match(r"(?:it|they) (?:has|have) ", part, re.IGNORECASE)
                    has = has or (said[0] if said else "")
                    if has and not said and self.readable(lead + has + part):
                        part = has + part
                    parts.append(part)
                    if joint:
                        joined.append(joint[1])
                        at = joint.end()
                    else:
                        at = -1  # everything is read
                    break
        if at != -1 or len(set(joined)) != 2:
            return []

        def grouped(inner: str) -> list[list[str]]:
            """Parts joined by `inner` belong together."""
            groups = [[parts[0]]]
            for word, part in zip(joined, parts[1:], strict=True):
                if word == inner:
                    groups[-1].append(part)
                else:
                    groups.append([part])
            return groups

        def label(inner: str, outer: str) -> str:
            texts = [f" {inner} ".join(p.removeprefix(has) for p in g) for g in grouped(inner)]
            marked = [
                f"({t})" if len(g) > 1 else t for t, g in zip(texts, grouped(inner), strict=True)
            ]
            return f" {outer} ".join(marked)

        together, apart = grouped("and"), list(product(*grouped("or")))
        if len(apart) > MAX_CASES:
            return []
        return [
            (label("and", "or"), [lead + " and ".join(case) for case in together]),
            (label("or", "and"), [lead + " and ".join(case) for case in apart]),
        ]

    def which_counted(self, sentence: Sentence) -> list[tuple[str, int]]:
        """ "Dies with 4 or more neighbours": the cell types that can be meant, with the place
        where the word is missing; empty when that is not what is wrong."""
        for bare in _BARE.finditer(sentence.text):
            at = bare.start()
            names = sorted(self.names, key=lambda name: name in _BACKGROUND)
            if all(
                self.readable(self._replaced(sentence, [(at, at + 1, f"{name} n")]))
                for name in names[:MAX_CASES]
            ):
                return [(name, sentence.source(at, at + 1)[0]) for name in names[:MAX_CASES]]
        return []

    def offers(self, sentence: Sentence) -> list:
        """Answers for `World.problem`: (label, edits)."""
        if counted := self.which_counted(sentence):
            return [(f"Count {name} neighbours", [(at, at, f"{name} ")]) for name, at in counted]
        if self.mixes_and_with_or(sentence):
            place = sentence.start, sentence.end
            return [(label, [(*place, ". ".join(cases))]) for label, cases in self._cases(sentence)]
        if typos := self._typos(sentence):
            changes = []
            for start, end, new in typos:  # one word can become two ("onfire": "on fire")
                a, b = sentence.source(start, end)
                changes.append(f'"{" ".join(self.text[a:b].split())}" to "{new}"')
            edit = sentence.start, sentence.end, self._replaced(sentence, typos)
            return [(f"Change {', '.join(changes)}", [edit])]
        return []

    def explain(self, sentence: Sentence) -> str:
        words = " ".join(self.text[sentence.start : sentence.end].split())
        if self.mixes_and_with_or(sentence):
            return (
                f'Not understood: "{words}". With both "and" and "or" a condition can be read in '
                "two ways. Write a sentence of its own for each case."
            )
        if self.which_counted(sentence):
            return f'"{words}": neighbours of which cell type are counted?'
        if fixed := self.correction(sentence):
            return f'Not understood: "{words}". Did you mean "{fixed}"?'
        if START_CUE.search(sentence.text) and _VAGUE.search(sentence.text):
            return f'Not understood: "{words}". Say how many cells, for example "20%".'
        if START_CUE.search(sentence.text):
            for pattern, reason in _PLACING:
                if re.search(rf"\b{pattern}\b", sentence.text):
                    return f'Not understood: "{words}". {reason}.'
        if word := self.unknown_state(sentence):
            return f'"{word}" in "{words}" is not one of the cell types: {", ".join(self.names)}.'
        if reason := out_of_scope(sentence):
            return f'Not understood: "{words}". {reason}.'
        if _NOT.search(sentence.text) and self.names:
            said = (self.states.get(word) for word in re.findall(r"[\w-]+", sentence.text))
            name = next((state for state in said if state), self.names[-1])
            return (
                f'Not understood: "{words}". Say what the cells do instead, for example '
                f'"{name.capitalize()} cells stay {name}". Cells no rule '
                "speaks of stay as they are."
            )
        example = closest_example(sentence.text, self.names)
        return f'Not understood: "{words}". Try a sentence like "{example}".'
