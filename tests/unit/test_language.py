import pytest

from anonimizzatore.core.language import (
    EN_FUNCTION_WORDS,
    IT_FUNCTION_WORDS,
    Language,
    detect_language,
)

IT_TEXTS = [
    "Il presente contratto è stipulato tra la società e il cliente, che dichiara di aver letto "
    "tutte le condizioni.",
    "Gentile dottoressa, le scrivo per confermare che la riunione si terrà nella sala del "
    "secondo piano.",
    "Nel trimestre i ricavi sono cresciuti del 12% rispetto allo stesso periodo dell'anno "
    "precedente.",
]
EN_TEXTS = [
    "This agreement is made between the company and the customer, who has read all of the terms.",
    "Dear Doctor, I am writing to confirm that the meeting will be held on the second floor.",
    "In the quarter revenues grew by 12% compared with the same period of the previous year.",
]


def test_word_lists_disjoint():
    assert not IT_FUNCTION_WORDS & EN_FUNCTION_WORDS


@pytest.mark.parametrize("text", IT_TEXTS)
def test_italian(text):
    assert detect_language([text]) is Language.IT


@pytest.mark.parametrize("text", EN_TEXTS)
def test_english(text):
    assert detect_language([text]) is Language.EN


def test_mixed_mostly_italian():
    text = "Il contratto di software license è stato firmato dal cliente per il nuovo deployment."
    assert detect_language([text]) is Language.IT


def test_multiple_texts():
    assert detect_language(EN_TEXTS + IT_TEXTS[:1]) is Language.EN


def test_empty_and_tie_default_to_italian():
    assert detect_language([]) is Language.IT
    assert detect_language([""]) is Language.IT
    assert detect_language(["the il"]) is Language.IT


def test_stops_after_max_words(monkeypatch):
    monkeypatch.setattr("anonimizzatore.core.language.MAX_WORDS", 3)
    assert detect_language(["the and of il la di gli le"]) is Language.EN
