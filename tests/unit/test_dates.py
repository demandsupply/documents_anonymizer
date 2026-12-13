from datetime import date

import pytest

from anonimizzatore.core.categories import Category
from anonimizzatore.core.detection.dates import DateRecognizer, ParsedDate, expand_year
from anonimizzatore.core.language import Language
from anonimizzatore.core.options import DateOrder

IT, EN = Language.IT, Language.EN
REC = DateRecognizer()

DATE_POS = [
    ("Nato il 15/03/1985 a Roma.", "15/03/1985", date(1985, 3, 15), IT),
    ("scadenza 5-7-2025", "5-7-2025", date(2025, 7, 5), IT),
    ("del 01.02.2024,", "01.02.2024", date(2024, 2, 1), IT),
    ("ISO 2025-03-15", "2025-03-15", date(2025, 3, 15), EN),
    ("il 31/12/99", "31/12/99", date(1999, 12, 31), IT),
    ("lunedì 15 marzo 2025", "lunedì 15 marzo 2025", date(2025, 3, 15), IT),
    ("dal 1° marzo 2025", "1° marzo 2025", date(2025, 3, 1), IT),
    ("entro il 15 mar. 2025.", "15 mar. 2025", date(2025, 3, 15), IT),
    ("Roma, 3 Settembre 2024", "3 Settembre 2024", date(2024, 9, 3), IT),
    ("on March 15, 2025.", "March 15, 2025", date(2025, 3, 15), EN),
    ("signed 15 March 2025", "15 March 2025", date(2025, 3, 15), EN),
    ("Mar 15 2025", "Mar 15 2025", date(2025, 3, 15), EN),
    ("the 15th March 2025", "15th March 2025", date(2025, 3, 15), EN),
    ("Monday, March 17, 2025", "Monday, March 17, 2025", date(2025, 3, 17), EN),
    ("due 03/15/2025", "03/15/2025", date(2025, 3, 15), EN),
    ("1st of May 2025", "1st of May 2025", date(2025, 5, 1), EN),
]
DATE_NEG = [
    ("31/02/2025", IT),  # giorno inesistente
    ("nel 2023 abbiamo", IT),  # anno isolato (ipotesi I7)
    ("versione 1.2.3", IT),
    ("v1.2.33", EN),
    ("10.0.0.1", EN),
    ("scad. 12/27", IT),
    ("marzo 2025", IT),
    ("13/13/2025", IT),
    ("15 marzo", IT),
    ("the 32nd March 2025", EN),
    ("2025-13-01", EN),
    ("prot. 2025/0012345", IT),
]


@pytest.mark.parametrize(("text", "expected", "value", "lang"), DATE_POS)
def test_date_positive(detect, text, expected, value, lang):
    [entity], ctx = detect(REC, text, lang)
    assert entity.text == expected
    assert entity.category is Category.DATE
    parsed = ctx.parsed[entity]
    assert isinstance(parsed, ParsedDate)
    assert parsed.date == value


@pytest.mark.parametrize(("text", "expected", "value", "lang"), DATE_POS)
def test_pattern_reproduces_original(detect, text, expected, value, lang):
    # il formato registrato riscrive la stessa data identica all'originale
    [entity], ctx = detect(REC, text, lang)
    parsed = ctx.parsed[entity]
    if parsed.pattern.weekday_style:
        pytest.skip("il giorno della settimana viene ricalcolato dalla data")
    assert parsed.pattern.render(parsed.date) == expected


@pytest.mark.parametrize(("text", "lang"), DATE_NEG)
def test_date_negative(texts, text, lang):
    assert texts(REC, text, lang) == []


def test_ambiguous_order_follows_language(detect):
    [it], ctx_it = detect(REC, "03/04/2025", IT)
    [en], ctx_en = detect(REC, "03/04/2025", EN)
    assert ctx_it.parsed[it].date == date(2025, 4, 3)
    assert ctx_en.parsed[en].date == date(2025, 3, 4)


def test_explicit_order_wins_over_language(detect):
    [e], ctx = detect(REC, "03/04/2025", IT, DateOrder.MDY)
    assert ctx.parsed[e].date == date(2025, 3, 4)


def test_field_over_12_decides_order(detect):
    [e], ctx = detect(REC, "25/04/2025", EN)
    assert ctx.parsed[e].date == date(2025, 4, 25)
    assert ctx.parsed[e].pattern.template == "{D}/{M}/{Y}"


def test_render_other_date_keeps_format(detect):
    cases = [
        ("15/03/1985", date(2001, 7, 4), "04/07/2001"),
        ("5-7-2025", date(2001, 12, 24), "24-12-2001"),
        ("31/12/99", date(2003, 1, 9), "09/01/03"),
        ("1° marzo 2025", date(2025, 6, 2), "2 giugno 2025"),
        ("1° marzo 2025", date(2025, 6, 1), "1° giugno 2025"),
        ("15 mar. 2025", date(2025, 9, 3), "3 set. 2025"),
        ("LUNEDÌ 15 MARZO 2025", date(2025, 3, 18), "MARTEDÌ 18 MARZO 2025"),
    ]
    for original, new, expected in cases:
        [e], ctx = detect(REC, original, IT)
        assert ctx.parsed[e].pattern.render(new) == expected
    [e], ctx = detect(REC, "March 1st, 2025", EN)
    assert ctx.parsed[e].pattern.render(date(2024, 11, 22)) == "November 22nd, 2024"


def test_english_month_in_italian_document(detect):
    [e], ctx = detect(REC, "15 March 2025", IT)
    assert ctx.parsed[e].pattern.language is EN


def test_shared_abbreviation_uses_document_language(detect):
    [e], ctx = detect(REC, "15 mar 2025", EN)
    assert ctx.parsed[e].pattern.language is EN
    [e], ctx = detect(REC, "15 mar 2025", IT)
    assert ctx.parsed[e].pattern.language is IT


def test_several_dates_in_order(texts):
    text = "dal 01/02/2024 al 15 marzo 2025 e poi 2025-12-31"
    assert texts(REC, text) == ["01/02/2024", "15 marzo 2025", "2025-12-31"]


def test_two_digit_year_pivot():
    assert expand_year("49") == 2049
    assert expand_year("50") == 1950
    assert expand_year("2025") == 2025
