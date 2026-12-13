from decimal import Decimal

import pytest

from anonimizzatore.core.detection.numbers import (
    AmountRecognizer,
    ParsedNumber,
    PercentRecognizer,
    QuantityRecognizer,
    parse_number,
)
from anonimizzatore.core.language import Language

IT, EN = Language.IT, Language.EN
D = Decimal

AMOUNT_POS = [
    ("Totale € 1.234,56.", "€ 1.234,56", D("1234.56"), IT),
    ("costo 1.200 euro", "1.200 euro", D("1200"), IT),
    ("pari a EUR 15.000", "EUR 15.000", D("15000"), IT),
    ("3 milioni di euro", "3 milioni di euro", D("3000000"), IT),
    ("budget 50k €", "50k €", D("50000"), IT),
    ("10 mila €", "10 mila €", D("10000"), IT),
    ("1 234,56 €", "1 234,56 €", D("1234.56"), IT),
    ("1\u00a0234,56\u00a0€", "1\u00a0234,56\u00a0€", D("1234.56"), IT),
    ("Paid $1,250.00 today", "$1,250.00", D("1250.00"), EN),
    ("USD 1,200.50", "USD 1,200.50", D("1200.50"), EN),
    ("GBP 3.5 million", "GBP 3.5 million", D("3500000"), EN),
    ("£20 only", "£20", D("20"), EN),
    ("1,234 euro", "1,234 euro", D("1234"), EN),
    ("1,5 miliardi di euro", "1,5 miliardi di euro", D("1500000000"), IT),
]
AMOUNT_NEG = [
    ("totale 1.234,56", IT),  # senza valuta
    ("1.200 pezzi", IT),
    ("nel 2025", IT),
    ("eurozona 15", IT),
    ("EUR", EN),
    ("12345", EN),
    ("versione 1.2.3", IT),
    ("$ alone", EN),
    ("100 europei", IT),
]


@pytest.mark.parametrize(("text", "expected", "value", "lang"), AMOUNT_POS)
def test_amount_positive(detect, text, expected, value, lang):
    [entity], ctx = detect(AmountRecognizer(), text, lang)
    assert entity.text == expected
    parsed = ctx.parsed[entity]
    assert isinstance(parsed, ParsedNumber)
    assert parsed.value == value
    assert parsed.pattern.render(parsed.value) == expected


@pytest.mark.parametrize(("text", "lang"), AMOUNT_NEG)
def test_amount_negative(texts, text, lang):
    assert texts(AmountRecognizer(), text, lang) == []


QUANTITY_POS = [
    ("peso 25 kg", "25 kg", D("25"), IT),
    ("12,5 km di strada", "12,5 km", D("12.5"), IT),
    ("120 m²", "120 m²", D("120"), IT),
    ("appartamento di 85 mq", "85 mq", D("85"), IT),
    ("3 dipendenti", "3 dipendenti", D("3"), IT),
    ("Mario, 45 anni", "45 anni", D("45"), IT),
    ("8 ore al giorno", "8 ore", D("8"), IT),
    ("12 hours", "12 hours", D("12"), EN),
    ("1,500 employees", "1,500 employees", D("1500"), EN),
    ("500ml", "500ml", D("500"), EN),
]
QUANTITY_NEG = [
    ("3 l'ha detto", IT),
    ("12 mesiversi", IT),
    ("art. 5 del contratto", IT),
    ("1.2.3 kg", IT),
    ("nel 2025", IT),
    ("kg 25", IT),
    ("page 12 of 30", EN),
    ("item 3", EN),
]


@pytest.mark.parametrize(("text", "expected", "value", "lang"), QUANTITY_POS)
def test_quantity_positive(detect, text, expected, value, lang):
    [entity], ctx = detect(QuantityRecognizer(), text, lang)
    assert entity.text == expected
    assert ctx.parsed[entity].value == value


@pytest.mark.parametrize(("text", "lang"), QUANTITY_NEG)
def test_quantity_negative(texts, text, lang):
    assert texts(QuantityRecognizer(), text, lang) == []


def test_quantity_units_are_configurable(texts):
    rec = QuantityRecognizer(units=("barili",))
    assert texts(rec, "40 barili e 3 kg") == ["40 barili"]


PERCENT_POS = [
    ("sconto del 12%", "12%", D("12"), IT),
    ("12,5 %", "12,5 %", D("12.5"), IT),
    ("il 40 per cento", "40 per cento", D("40"), IT),
    ("30 percento", "30 percento", D("30"), IT),
    ("up 30 percent", "30 percent", D("30"), EN),
    ("7.25% rate", "7.25%", D("7.25"), EN),
    ("15 per cent", "15 per cent", D("15"), EN),
    ("100%", "100%", D("100"), EN),
]
PERCENT_NEG = [
    ("percentuale alta", IT),
    ("% da sola", IT),
    ("per cento volte", IT),
    ("v1.2%x", EN),
    ("12 percentile", EN),
    ("cento per cento", IT),
    ("50percentx", EN),
    ("twelve percent", EN),
]


@pytest.mark.parametrize(("text", "expected", "value", "lang"), PERCENT_POS)
def test_percent_positive(detect, text, expected, value, lang):
    [entity], ctx = detect(PercentRecognizer(), text, lang)
    assert entity.text == expected
    assert ctx.parsed[entity].value == value


@pytest.mark.parametrize(("text", "lang"), PERCENT_NEG)
def test_percent_negative(texts, text, lang):
    assert texts(PercentRecognizer(), text, lang) == []


@pytest.mark.parametrize(
    ("raw", "lang", "value", "thousands", "decimal"),
    [
        ("1.234,56", IT, D("1234.56"), ".", ","),
        ("1,234.56", EN, D("1234.56"), ",", "."),
        ("1.234", IT, D("1234"), ".", ","),
        ("1.234", EN, D("1.234"), "", "."),
        ("1,234", IT, D("1.234"), "", ","),
        ("1,234", EN, D("1234"), ",", "."),
        ("1.234.567", EN, D("1234567"), ".", ","),
        ("12,5", EN, D("12.5"), "", ","),
        ("1234.567", IT, D("1234.567"), "", "."),
        ("1 234", IT, D("1234"), " ", ","),
    ],
)
def test_parse_number_separators(raw, lang, value, thousands, decimal):
    v, t, d, _ = parse_number(raw, lang)
    assert (v, t, d) == (value, thousands, decimal)


def test_render_keeps_format_for_other_values(detect):
    [e], ctx = detect(AmountRecognizer(), "€ 1.234,56", IT)
    assert ctx.parsed[e].pattern.render(D("98765.4")) == "€ 98.765,40"
    [e], ctx = detect(AmountRecognizer(), "3 milioni di euro", IT)
    assert ctx.parsed[e].pattern.render(D("7000000")) == "7 milioni di euro"
    [e], ctx = detect(AmountRecognizer(), "$1,250.00", EN)
    assert ctx.parsed[e].pattern.render(D("1234567")) == "$1,234,567.00"


def test_amount_not_detected_twice(texts):
    assert texts(AmountRecognizer(), "€ 100 euro") == ["€ 100"]
