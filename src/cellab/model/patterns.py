"""Known patterns of the Game of Life by name, and finding them in a starting world."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

from cellab.model.definition import Automaton

CELL = "cell"  # a piece of a start that is one cell
_DRAWN = {
    "block": "## ##",
    "blinker": "###",
    "toad": ".### ###.",
    "beacon": "##.. ##.. ..## ..##",
    "glider": ".#. ..# ###",
    "lightweight spaceship": ".#..# #.... #...# ####.",
    "R-pentomino": ".## ##. .#.",
    "Gosper glider gun": (
        "........................#........... "
        "......................#.#........... "
        "............##......##............## "
        "...........#...#....##............## "
        "##........#.....#...##.............. "
        "##........#...#.##....#.#........... "
        "..........#.....#.......#........... "
        "...........#...#.................... "
        "............##......................"
    ),
}
Cells = tuple[tuple[int, int], ...]  # (row, column) of the living cells, from 0, row by row


@dataclass(frozen=True)
class Shape:
    width: int
    height: int
    cells: Cells


def _shape(drawn: str) -> Shape:
    rows = drawn.split()
    cells = tuple((r, c) for r, row in enumerate(rows) for c, ch in enumerate(row) if ch == "#")
    return Shape(len(rows[0]), len(rows), cells)


PATTERNS = {name: _shape(drawn) for name, drawn in _DRAWN.items()}
SHAPES = PATTERNS | {CELL: Shape(1, 1, ((0, 0),))}
_LARGEST_FIRST = sorted(SHAPES, key=lambda name: -len(SHAPES[name].cells))
MAX_PIECES = 6  # a start of more is told as a drawing
MAX_CELLS = 2  # single cells among them


@dataclass(frozen=True)
class Piece:
    """A pattern in the world: its state and where its top-left cell is, from 0."""

    name: str  # of `SHAPES`
    state: str
    top: int
    left: int

    def cells(self) -> Iterator[tuple[int, int]]:
        return ((self.top + r, self.left + c) for r, c in SHAPES[self.name].cells)


def centred(size: int, length: int) -> int:
    """Where something `length` cells long starts in the middle of `size` cells, as the engine
    places a world smaller than the grid."""
    return size // 2 - length // 2


def drawn_rows(a: Automaton) -> list[str]:
    """The starting world drawn as text, without the spaces and empty lines between the cells."""
    rows = ["".join(line.split()) for line in a.initial_world.text.splitlines()]
    return [row for row in rows if row]


def start_cells(a: Automaton) -> dict[tuple[int, int], str]:
    """Where the starting world drawn as text is not in the default state, row by row."""
    name = {s.symbol: s.name for s in a.states}
    rows = drawn_rows(a)
    top, left = centred(a.grid.height, len(rows)), centred(a.grid.width, len(rows[0]))
    rest = next(s.symbol for s in a.states if s.name == a.default_state)
    return {
        (top + r, left + c): name[symbol]
        for r, row in enumerate(rows)
        if row.count(rest) < len(row)  # a large drawing is mostly empty
        for c, symbol in enumerate(row)
        if symbol != rest
    }


def pieces_in(cells: dict[tuple[int, int], str]) -> list[Piece] | None:
    """The known patterns these cells are made of, or None if they are something else."""
    left = dict(cells)
    found: list[Piece] = []
    while left:
        # the first cell that is left, row by row, has to be the first cell of its pattern
        (row, column), state = next(iter(left.items()))
        for name in _LARGEST_FIRST:
            r, c = SHAPES[name].cells[0]
            piece = Piece(name, state, row - r, column - c)
            if all(left.get(cell) == state for cell in piece.cells()):
                break
        for cell in piece.cells():
            del left[cell]
        found.append(piece)
        if len(found) > MAX_PIECES or sum(p.name == CELL for p in found) > MAX_CELLS:
            return None
    return found
