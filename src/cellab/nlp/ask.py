"""Questions about a run in English: "how many alive cells after 50 steps?".

`read_question` turns one sentence into one of the analysis questions and its inputs, or says why
it can not. As with descriptions, every word has to be accounted for: "how many alive cells in the
top row" is not answered as if the last words were not there. Patterns are not asked for in words.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from difflib import SequenceMatcher

from cellab.model import Automaton
from cellab.nlp.normalize import Sentence, normal_name, sentences
from cellab.nlp.questions import Answer
from cellab.nlp.suggest import Explainer
from cellab.nlp.words import NUMBER, SMALL_NUMBERS, read_number, state_words

MAX_LENGTH = 200  # characters


@dataclass(frozen=True)
class Asked:
    """A question as it was read: `question` and `inputs`, or the `problem` with possible answers
    (each one the whole question in other words)."""

    text: str
    question: str | None = None  # "state_after", "count", "stable" or "cycle"
    inputs: dict = field(default_factory=dict)  # n, state, limit: only what the question is about
    notes: tuple[str, ...] = ()  # what was filled in or needs saying
    problem: str | None = None
    answers: tuple[Answer, ...] = ()


# --- Vocabulary -----------------------------------------------------------------------------

_UNIT = r"(?:generations?|steps?|iterations?|ticks?|turns?|rounds?)"
_N = rf"(?:(?<![\d.,])\d{{1,3}}(?:,\d{{3}})+(?![\d,])|{NUMBER})"
_WHOLE = r"(?:world|run|simulation|automaton)"

# (how the generation is meant, pattern); the first one that matches takes the words. "at": that
# generation, "upto": a search as far as it, "in": either, depending on the question. "more" and
# "next" count from the end of the run.
_TIMES = tuple(
    (how, re.compile(pattern))
    for how, pattern in (
        ("next", rf"\b(?:with)?in the next (?P<n>{_N}) {_UNIT}\b"),
        ("more", rf"\b(?:after|in) (?P<n>{_N}) (?:more|further|additional) {_UNIT}\b"),
        ("more", rf"\bafter (?:another|the next) (?P<n>{_N}) {_UNIT}\b"),
        ("upto", rf"\b(?:within|in) the first (?P<n>{_N}) {_UNIT}\b"),
        ("upto", rf"\bwithin (?P<n>{_N}) {_UNIT}\b"),
        ("upto", rf"\bup to {_UNIT} (?P<n>{_N})(?![\w-])"),
        ("in", rf"\bin (?P<n>{_N}) {_UNIT}\b"),
        ("in", rf"\bby {_UNIT} (?P<n>{_N})(?![\w-])"),
        (
            "at",
            rf"\bafter (?:the first )?(?P<n>{_N}) {_UNIT}\b(?: from the (?:start|beginning)\b)?",
        ),
        (
            "at",
            rf"\b(?:(?:after|at|in|on|for|of) )?(?:the )?{_UNIT}(?: number)? (?P<n>{_N})(?![\w-])",
        ),
        ("at", rf"\b(?:after|at|in|on) the (?P<n>(?<!\d)\d+)(?:st|nd|rd|th) {_UNIT}\b"),
        ("at", rf"\bafter (?P<n>{_N})(?![\w%-])"),
        ("end", rf"\b(?:at|in) the end(?: of the {_WHOLE})?\b"),
        ("end", rf"\b(?:after|at|in) the (?:last|final) {_UNIT}(?: of the {_WHOLE})?\b"),
        ("start", rf"\b(?:at|in) the (?:start|beginning)(?: of the {_WHOLE})?\b"),
        ("start", r"\b(?:starts?|begins?) with$"),  # "how many ... does the world start with?"
        ("start", r"\b(?:in )?the (?:initial|starting) (?:world|state|grid)\b|\binitially\b"),
        ("end", r"\b(?:in )?the (?:last|final) (?:world|state|grid)\b"),
        ("now", r"\b(?:right now|now|currently|at the moment)\b"),
    )
)

_COUNT = re.compile(
    rf"\bhow many (?!{_UNIT})|\b(?:number|count|amount|population) of (?!{_UNIT})"
    r"|^(?:please )?count\b"
)
_ARTICLE = re.compile(r"\b(in|of|have|has|contains?) a(?= (?!cells?\b)[a-z])")
_STABLE = re.compile(
    r"\b(?:stable|stability|stabili[sz]es?|static|steady|settles?(?: down)?|freezes?|frozen"
    r"|stops? changing|no longer changes?|not change any ?more|stays? the same)\b"
)
_CYCLE = re.compile(
    r"\b(?:cycles?|cyclic|periods?|periodic|repeats?|repeating|loops?|looping|oscillates?"
    r"|oscillating)\b"
)
_STATE = re.compile(r"\b(?:looks?|show|display|describe|state|world|grid)\b")
_PATTERN = re.compile(
    r"\b(?:patterns?|configurations?|shapes?|arrangements?|gliders?|blinkers?|spaceships?)\b"
)
# A typo is not looked for here: "unstable" is as close to "stable" as one.
_OPPOSITE = re.compile(r"\b(?:not|no|never|unstable|unsteady|without)\b")
# Good questions that none of the analysis functions answer.
_BEYOND = re.compile(
    r"\b(?:die|dies|died|disappears?|vanish(?:es)?|extinct|survives?|wins?|most|least|fewest|more"
    r"|fewer|less|than|average|maximum|minimum|max|min|peak|percent|percentage|share|fraction"
    r"|which (?:state|type|kind)|when (?:are|is) there)\b"
)

# What may be left over in any question, and in a question of each kind.
_ALWAYS = """
    please can could you i we want to know tell me us what what's is the it this everything world
    grid automaton system simulation run
"""
_COUNT_FILLER = """
    cell cells of type types state states kind are there will be exist exists do does have has in a
    an left remain remains remaining still contain contains
"""
_STATE_FILLER = """
    does do will would how look looks like show display describe state of be in see at
"""
_SEARCH_FILLER = """
    does do will when ever a an any there become becomes be been get gets reach reaches enter enters
    into in at which after how long many much often until till before take takes for from start
    starts begin begins have has state states eventually itself generation generations step steps
    iteration iterations go goes end up same sequence of every if whether and or
"""
_FILLER = {
    kind: frozenset((_ALWAYS + words).split())
    for kind, words in (
        ("count", _COUNT_FILLER),
        ("state_after", _STATE_FILLER),
        ("search", _SEARCH_FILLER),
    )
}
_CUE_WORDS = """
    how many number count amount population stable stability stabilise stabilize static steady
    settle settles down freeze stop stops changing change longer anymore cycle cyclic period
    periodic repeat repeats repeating loop loops oscillate oscillates after within first next
    more final last initial initially beginning generation generations step steps iteration
    iterations
"""
_VOCABULARY = frozenset(_CUE_WORDS.split()).union(*_FILLER.values())


# --- Reading --------------------------------------------------------------------------------


def _number(text: str) -> int:
    return read_number(text.replace(",", ""))


class _Reader:
    def __init__(self, automaton: Automaton, last: int) -> None:
        self.last = last
        self.names = automaton.state_names
        normal = [normal_name(n) for n in self.names]
        # names that only differ in capitals can not be told apart: neither is understood
        self.name_of = {
            n: name for n, name in zip(normal, self.names, strict=True) if normal.count(n) == 1
        }
        self.states = state_words(list(self.name_of))
        for i, word in enumerate(SMALL_NUMBERS):  # "state 2" of a cell type called "two"
            if word in self.name_of:
                self.states.setdefault(str(i), word)
        words = sorted(self.states, key=len, reverse=True)
        self.state = re.compile(
            rf"(?<![\w-])(?:{'|'.join(map(re.escape, words))})(?![\w-])" if words else r"(?!)"
        )
        others = [n for n in self.names if n != automaton.default_state]
        self.example_state = (others or list(self.names))[-1]

    # Questions in the words this module certainly reads, for buttons and examples.

    def count(self, state: str, n: int) -> str:
        return f"How many {state} cells are there after {_generations(n)}?"

    def world(self, n: int) -> str:
        return f"What does the world look like after {_generations(n)}?"

    @staticmethod
    def search(kind: str, limit: int | None = None) -> str:
        within = "" if limit is None else f" within {_generations(limit)}"
        verb = "become stable" if kind == "stable" else "repeat"
        return f"Does the world {verb}{within}?"

    def examples(self) -> list[str]:
        n = self.last or 100
        questions = [
            self.count(self.example_state, n),
            self.world(n),
            "When does the world become stable?",
            "Does the world repeat?",
        ]
        return [q for q in questions if self.readable(q)]  # a state's name may not be

    def checked(self, asked: Asked) -> Asked:
        """Without the answers that lead nowhere, as when a state's name is not readable in one."""
        return replace(asked, answers=tuple(a for a in asked.answers if self.readable(a.text)))

    def readable(self, text: str) -> bool:
        asked, _ = self.read(text)
        return asked is not None and asked.problem is None

    def read(self, text: str) -> tuple[Asked | None, list[tuple[int, int]]]:
        """The question, its answers not checked yet, or None and where the words are that were
        not understood."""
        found = sentences(text)
        if not found:
            return None, []
        if len(found) != 1:
            return Asked(text, problem="Ask one question at a time, in one sentence."), []
        sentence = found[0]
        left = sentence.text
        times: list[tuple[str, int]] = []
        for how, pattern in _TIMES:
            for match in pattern.finditer(left):
                n = _number(match["n"]) if "n" in match.groupdict() else 0
                times.append((how, n))
                left = _masked(left, match)

        if match := _COUNT.search(left):
            left = _masked(left, match)
            return self._count(text, sentence, left, times)
        kinds = [k for k, cue in (("stable", _STABLE), ("cycle", _CYCLE)) if cue.search(left)]
        if kinds:
            left = _CYCLE.sub(_bars, _STABLE.sub(_bars, left))
            if unread := _unread(sentence, left, "search"):
                return None, unread
            if len(kinds) == 2:
                problem = "These are two questions: whether the world stops changing, and whether "
                problem += "it repeats. Ask one at a time."
                choices = [(q, q) for q in map(self.search, kinds)]
                return Asked(text, problem=problem, answers=_answers(choices)), []
            return self._search(text, kinds[0], times), []
        if _STATE.search(left) or (times and re.match(r"(?:show|what|how)\b", left)):
            if unread := _unread(sentence, left, "state_after"):
                return None, unread
            return self._at(text, "state_after", {}, times, self.world), []
        return None, []

    def _count(
        self, text: str, sentence: Sentence, left: str, times: list[tuple[str, int]]
    ) -> tuple[Asked | None, list[tuple[int, int]]]:
        left = _ARTICLE.sub(lambda m: f"{m[1]} |", left)  # not the Voter model's state "a"
        said = [self.name_of[self.states[m[0]]] for m in self.state.finditer(left)]
        left = self.state.sub(_bars, left)
        if unread := _unread(sentence, left.replace(" and ", " | "), "count"):
            return None, unread
        named = list(dict.fromkeys(said))
        if len(named) == 1:
            state = named[0]
            return self._at(
                text, "count", {"state": state}, times, lambda n: self.count(state, n)
            ), []
        when = self._at(text, "count", {}, times, self.world)
        if when.problem:
            return when, []
        n = when.inputs["n"]
        choices = [(s, self.count(s, n)) for s in named or self.names]
        choices.append(("All cell types", self.world(n)))
        problem = "Which cell type should be counted?"
        if named:
            problem = "One cell type is counted at a time. " + problem
        return Asked(text, problem=problem, answers=_answers(choices)), []

    def _generation(self, how: str, n: int) -> int:
        if how in ("end", "now"):
            return self.last
        return self.last + n if how in ("more", "next") else n  # "start" comes with n = 0

    def _from_the_end(self, times: list[tuple[str, int]]) -> tuple[str, ...]:
        if any(how == "now" for how, _ in times):
            return (f"Read as the end of the run, generation {self.last:,}.",)
        return tuple(
            f"Counted from the end of the run: {n:,} more than {self.last:,} is generation "
            f"{self.last + n:,}."
            for how, n in times
            if how in ("more", "next")
        )

    def _at(
        self,
        text: str,
        question: str,
        inputs: dict,
        times: list[tuple[str, int]],
        again: Callable[[int], str],
    ) -> Asked:
        """A question about one generation; `again(n)` asks it for generation n."""
        ns = list(dict.fromkeys(self._generation(how, n) for how, n in times))
        if len(ns) > 1:
            choices = [(f"After {_generations(n)}", again(n)) for n in ns]
            return Asked(
                text,
                problem="This names more than one generation. Which one is it about?",
                answers=_answers(choices),
            )
        if any(how in ("upto", "next") for how, _ in times):
            return Asked(
                text,
                problem="This question is about one generation, not all generations up to it.",
                answers=_answers([(f"After {_generations(ns[0])}", again(ns[0]))]),
            )
        if ns:
            return Asked(text, question, {"n": ns[0], **inputs}, self._from_the_end(times))
        note = f"No generation was named, so this is about the run's last one, {self.last:,}."
        return Asked(text, question, {"n": self.last, **inputs}, (note,))

    def _search(self, text: str, kind: str, times: list[tuple[str, int]]) -> Asked:
        """A question about the whole run, perhaps with how far to look."""
        at = [self._generation(how, n) for how, n in times if how not in ("upto", "next", "in")]
        if at or len(times) > 1:
            what = "becomes stable" if kind == "stable" else "starts to repeat"
            n = max(self._generation(how, n) for how, n in times)
            choices = [(q, q) for q in (self.search(kind), self.search(kind, n))]
            return Asked(
                text,
                problem=f"CelLab finds the generation from which the world {what}. It does not "
                "check this for one generation.",
                answers=_answers(choices),
            )
        if not times:
            return Asked(text, kind)
        limit = self._generation(*times[0])
        notes = self._from_the_end(times)
        if limit < self.last:
            notes += (
                f"The run already has {_generations(self.last)}, so all of them are searched.",
            )
        return Asked(text, kind, {"limit": limit}, notes)


def _answers(choices: list[tuple[str, str]]) -> tuple[Answer, ...]:
    return tuple(Answer(label, text) for label, text in choices)


def _generations(n: int) -> str:
    return f"{n:,} generation" + ("" if n == 1 else "s")


def _bars(match: re.Match) -> str:
    return "|" * len(match[0])


def _masked(text: str, match: re.Match) -> str:
    return text[: match.start()] + _bars(match) + text[match.end() :]


def _unread(sentence: Sentence, left: str, kind: str) -> list[tuple[int, int]]:
    """Where the words are, in the original text, that a question of this kind does not explain.
    Neighbouring ones are one piece."""
    found: list[tuple[int, int]] = []
    for word in re.finditer(r"[^\s|,:()\"]+", left):
        if word[0].strip("'") in _FILLER[kind]:
            continue
        start, end = word.span()
        if found and left[found[-1][1] : start].isspace():
            start = found.pop()[0]
        found.append((start, end))
    return [sentence.source(*place) for place in found]


# --- Explaining -----------------------------------------------------------------------------


def example_questions(automaton: Automaton, last_generation: int) -> list[str]:
    """One question of each kind about this run."""
    return _Reader(automaton, last_generation).examples()


def read_question(text: str, automaton: Automaton, last_generation: int) -> Asked:
    """Read a question about a run of `automaton` that ends at `last_generation`."""
    reader = _Reader(automaton, last_generation)
    return reader.checked(_read(reader, " ".join(text.split())))


def _read(reader: _Reader, text: str) -> Asked:
    if len(text) > MAX_LENGTH:
        return Asked(text, problem=f"A question can have at most {MAX_LENGTH} characters.")
    asked, unread = reader.read(text)
    if asked is not None:
        return asked
    sentence = next(iter(sentences(text)), None)
    if sentence is None:
        return Asked(text, problem="Write a question.")
    if _PATTERN.search(sentence.text):
        return Asked(
            text,
            problem="Patterns can not be asked about in words. Choose Pattern below and type the "
            "rows of the pattern.",
        )
    explainer = Explainer(text, list(reader.name_of), reader.readable, _VOCABULARY)
    if not _OPPOSITE.search(sentence.text) and (fixed := explainer.correction(sentence)):
        return Asked(text, problem="Did you mean this?", answers=_answers([(fixed, fixed)]))
    if _BEYOND.search(sentence.text):
        problem = "CelLab can not answer this. It counts one cell type in one generation, but does "
        problem += "not compare counts or say when they change."
    elif _COUNT.search(sentence.text) and (word := explainer.unknown_state(sentence)):
        choices = [(n, _replaced(text, word, n)) for n in reader.names]
        return Asked(
            text,
            problem=f'"{word}" is not one of the cell types: {", ".join(reader.names)}.',
            answers=_answers(choices),
        )
    elif unread:
        words = ", ".join(f'"{text[start:end]}"' for start, end in unread)
        problem = f"Not understood in this question: {words}."
    else:
        problem = "This question was not understood."
    words = sentence.text.split()
    closest = max(
        reader.examples(),
        key=lambda e: SequenceMatcher(None, words, sentences(e)[0].text.split()).ratio(),
    )
    problem += " You can ask, for example:"
    return Asked(text, problem=problem, answers=_answers([(closest, closest)]))


def _replaced(text: str, word: str, new: str) -> str:
    return re.sub(rf"(?<![\w-]){re.escape(word)}(?![\w-])", lambda _: new, text, count=1)
