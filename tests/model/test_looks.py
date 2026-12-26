from cellab.model import automaton_from_dict, automaton_to_dict, validate
from cellab.model.looks import looks_of, with_looks
from cellab.nlp import parse

TEXT = (
    "Cells are empty, tree or fire. Fire always becomes empty.\nStart with this pattern:\n.t.\ntft"
)


def test_a_drawn_start_follows_the_symbols():
    a = parse(TEXT).automaton
    looks = {"empty": ("-", "#000001"), "tree": ("f", "#000002"), "fire": ("t", "#000003")}
    b = with_looks(a, looks)
    assert looks_of(b) == looks
    assert b.initial_world.text == "-f-\nftf"
    assert validate(automaton_to_dict(b)).ok


def test_new_states_get_free_symbols_and_colours():
    a = parse(TEXT).automaton
    taken = {s.name: s for s in a.states}
    b = with_looks(a, {"tree": (taken["fire"].symbol, taken["fire"].color)})
    assert b.states[1].symbol == taken["fire"].symbol
    assert len({s.symbol for s in b.states}) == len({s.color for s in b.states}) == 3
    assert validate(automaton_to_dict(b)).ok


def test_no_looks_change_nothing():
    a = parse(TEXT).automaton
    assert with_looks(a, {}) == a == automaton_from_dict(automaton_to_dict(a))
