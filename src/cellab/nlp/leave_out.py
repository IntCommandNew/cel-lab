"""Taking a sentence that nothing could read out of a description, when the user chooses to.

Such a sentence is often a real rule. So a part that looks like more than an introduction gets a
note that something may be lost, and one that the next sentence depends on is not offered.
"""

from __future__ import annotations

import re

from cellab.nlp.normalize import Sentence, sentences
from cellab.nlp.result import Offer
from cellab.nlp.words import NUMBER, state_words

LABEL = "Leave this sentence out"
LABEL_ANYWAY = "Leave it out anyway"
NOTE = "Leaving it out can change the automaton: it may be a rule or a setting."

# "Otherwise it dies" after another sentence would speak of other cells.
_CONTINUES = re.compile(
    r"(?:(?:and|but|then|so|also),? )*"
    r"(?:otherwise|(?:it|its|they|their|this|these|those)\b|the rest\b|the others\b|all others\b"
    r"|(?:in case of|in|on|with|for) (?:an? )?ties?\b|(?:if|when|unless) (?:it|they|not)\b)"
)
# Words of rules and settings; an introduction has none of them.
_MATTERS = re.compile(
    rf"{NUMBER}|%|\b(?:if|when|whenever|unless|until|after|before|otherwise|always|never|every|each"
    r"|all|any|only|not|no|without|becomes?|turns?|changes?|moves?|starts?|starting|initial\w*"
    r"|begins?|random\w*|cells?|neighbour\w*|neighbouring|adjacent|states?|types?|rules?|edges?"
    r"|borders?|boundar\w+|wrap\w*|torus|infinite|size|wide|high|rows?|columns?|generations?|steps?"
    r"|chance|probability|sometimes|often|half)\b"
)
# "I want to simulate a fire in a forest" is one, also when fire is a cell type.
_INTRODUCES = re.compile(
    r"(?:please )?(?:(?:i|we) (?:want|would like) to |i'd like to |let's |let us )?"
    r"(?:simulate|model|show|build|create|make) (?:(?:an?|the|my|our) )[^,:]+"
    r"|(?:this|here|it) is (?:about )?(?:an?|the|my|our) [^,:]+"
)
_MARKER = re.compile(r"[ \t]*(?:[-*\u2022]|\d+[.)]|[Rr]ule [1-9] ?[:)])?[ \t]*")
_JOINED = re.compile(
    r"[ \t]*,?(?:[ \t]+(?:and|then|that|which|but|except|where|also))*[ \t]*$", re.IGNORECASE
)


def _is_introduction(sentence: Sentence, names: list[str]) -> bool:
    if sentence.rows or _MATTERS.search(sentence.text):
        return False
    if _INTRODUCES.fullmatch(sentence.text):
        return True
    types = "|".join(re.escape(w) for w in state_words(names))
    return re.search(rf"(?<![\w-])(?:{types})(?![\w-])", sentence.text) is None


def _place(text: str, sentence: Sentence) -> tuple[int, int]:
    """What to cut: the sentence, its full stop, and its line when nothing else is on it."""
    start = sentence.start
    end = max(sentence.end, sentence.rows_at[1])
    before = text[:start].rstrip(" \t")
    if before and before[-1] not in ".!?;:\n" and not _MARKER.fullmatch(before.split("\n")[-1]):
        # The end of a longer sentence ("..., starting with ..."), which keeps its full stop.
        return _JOINED.search(text[:start]).start(), end
    while end < len(text) and text[end] in ".!?;:,":
        end += 1
    line = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", end)
    line_end = len(text) if line_end < 0 else line_end
    if text[end:line_end].strip():  # the next sentence takes its place
        while text[end] in " \t":
            end += 1
        return start, end
    if not _MARKER.fullmatch(text[line:start]):
        return len(text[:start].rstrip(" \t")), end
    if line_end < len(text):
        return line, line_end + 1
    return max(line - 1, 0), line_end


def leave_out(
    text: str, message: str, sentence: Sentence, found: list[Sentence], names: list[str]
) -> Offer | None:
    """The offer to do without `sentence`, one of those `found`; None when others need it."""
    at = found.index(sentence)
    others = found[:at] + found[at + 1 :]
    if at < len(others) and _CONTINUES.match(others[at].text):
        return None
    start, end = _place(text, sentence)
    left = sentences(text[:start] + text[end:])
    if [(s.text, s.rows) for s in left] != [(s.text, s.rows) for s in others]:
        return None  # its neighbours would become one sentence
    plain = _is_introduction(sentence, names)
    label, note = (LABEL, "") if plain else (LABEL_ANYWAY, NOTE)
    return Offer(message, label, ((start, end, ""),), leaves_out=True, note=note)
