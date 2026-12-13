import pytest

from anonimizzatore.core.detection.trie import Automaton, fold

KEYS = [
    "Reggio nell'Emilia",
    "San Giovanni",
    "San Giovanni in Persiceto",
    "Bra",
    "Milano",
    "Straße",
]


@pytest.fixture(params=[False, True], ids=["ahocorasick", "pure_python"])
def automaton(request):
    return Automaton(KEYS, pure_python=request.param)


def found(automaton, text):
    return [text[s:e] for s, e, _ in automaton.iter_matches(text)]


def test_fold_keeps_length():
    text = "STRAẞE İstanbul l’Aquila\tx"
    assert len(fold(text)) == len(text)
    assert fold("L’Aquila\nMilano") == "l'aquila milano"


def test_compound_names(automaton):
    assert found(automaton, "nato a Reggio nell'Emilia il") == ["Reggio nell'Emilia"]
    assert found(automaton, "a Reggio nell’Emilia") == ["Reggio nell’Emilia"]
    assert found(automaton, "San Giovanni\nin Persiceto") == ["San Giovanni\nin Persiceto"]


def test_whole_words_only(automaton):
    assert found(automaton, "Brasile e Bra.") == ["Bra"]
    assert found(automaton, "Milanoborgo") == []


def test_longest_wins(automaton):
    text = "via di San Giovanni in Persiceto"
    assert found(automaton, text) == ["San Giovanni in Persiceto"]
    all_matches = automaton.iter_matches(text, longest_only=False)
    assert [text[s:e] for s, e, _ in all_matches] == ["San Giovanni in Persiceto", "San Giovanni"]


def test_case_insensitive_and_offsets(automaton):
    text = "MILANO, milano e Straße"
    matches = automaton.iter_matches(text)
    assert [(s, e) for s, e, _ in matches] == [(0, 6), (8, 14), (17, 23)]
    assert {k for _, _, k in matches} == {"milano", "straße"}


def test_contains_and_len(automaton):
    assert "MILANO" in automaton
    assert "San  Giovanni" in automaton
    assert "Roma" not in automaton
    assert 1 not in automaton
    assert len(automaton) == len(KEYS)


@pytest.mark.parametrize("pure", [False, True])
def test_empty_automaton(pure):
    assert Automaton([], pure_python=pure).iter_matches("Milano") == []
