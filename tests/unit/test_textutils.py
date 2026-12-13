import pytest

from anonimizzatore.core.textutils import (
    CasePattern,
    apply_case,
    case_pattern,
    has_word_boundaries,
    is_capitalized,
    is_sentence_start,
    normalize_key,
    tokenize,
)


def test_normalize_key():
    assert normalize_key("  Mario   ROSSI ") == "mario rossi"
    assert normalize_key("D’Angelo") == "d'angelo"
    assert normalize_key("Niccolò") == "niccolò"
    assert normalize_key("Niccolò", strip_accents=True) == "niccolo"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("ROSSI", CasePattern.UPPER),
        ("MARIO ROSSI", CasePattern.UPPER),
        ("rossi", CasePattern.LOWER),
        ("Rossi", CasePattern.TITLE),
        ("Mario Rossi", CasePattern.TITLE),
        ("O'Brien", CasePattern.TITLE),
        ("M.", CasePattern.TITLE),
        ("McDonald", CasePattern.MIXED),
        ("dell'Acqua", CasePattern.MIXED),
        ("123", CasePattern.MIXED),
    ],
)
def test_case_pattern(text, expected):
    assert case_pattern(text) is expected


@pytest.mark.parametrize(
    ("text", "pattern", "expected"),
    [
        ("ferrandi", CasePattern.UPPER, "FERRANDI"),
        ("Gualtiero Ferrandi", CasePattern.LOWER, "gualtiero ferrandi"),
        ("gian-luca d'amico", CasePattern.TITLE, "Gian-Luca D'Amico"),
        ("FERRANDI", CasePattern.TITLE, "Ferrandi"),
        ("van der Berg", CasePattern.MIXED, "van der Berg"),
    ],
)
def test_apply_case(text, pattern, expected):
    assert apply_case(text, pattern) == expected


def test_is_capitalized():
    assert is_capitalized("Rossi")
    assert is_capitalized("'Rossi")
    assert not is_capitalized("rossi")
    assert not is_capitalized("123")


def texts(text):
    return [t.text for t in tokenize(text)]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("dell'Acqua", ["dell'", "Acqua"]),
        ("l’avvocato", ["l’", "avvocato"]),
        ("un'azienda", ["un'", "azienda"]),
        ("D'Angelo", ["D'", "Angelo"]),
        ("O'Brien", ["O'Brien"]),
        ("don't", ["don't"]),
        ("John's car", ["John", "'s", "car"]),
        ("Rossi-Bianchi", ["Rossi-Bianchi"]),
        ("Via Roma 10/B", ["Via", "Roma", "10", "B"]),
        ("Niccolò Àlvarez, ok.", ["Niccolò", "Àlvarez", "ok"]),
    ],
)
def test_tokenize(text, expected):
    assert texts(text) == expected


def test_tokenize_offsets():
    text = "Sig. dell'Acqua, John's"
    for token in tokenize(text):
        assert text[token.start : token.end] == token.text


def test_has_word_boundaries():
    text = "Mariolino e Mario"
    assert not has_word_boundaries(text, 0, 5)
    assert has_word_boundaries(text, 12, 17)


@pytest.mark.parametrize(
    ("text", "word", "expected"),
    [
        ("Mario è qui", "Mario", True),
        ("Fine. Mario arriva", "Mario", True),
        ("riga\nMario", "Mario", True),
        ("Cliente: Mario", "Mario", True),
        ("1. Mario", "Mario", True),
        ('"Mario', "Mario", True),
        ("Il Sig. Rossi", "Rossi", False),
        ("firmato M. Rossi", "Rossi", False),
        ("Acme S.p.A. Rossi", "Rossi", False),
        ("ho visto Mario", "Mario", False),
    ],
)
def test_is_sentence_start(text, word, expected):
    assert is_sentence_start(text, text.index(word)) is expected
