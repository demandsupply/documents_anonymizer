import pytest

from anonimizzatore.core.detection.persons import PersonRecognizer
from anonimizzatore.core.language import Language
from anonimizzatore.core.models import Confidence

IT, EN = Language.IT, Language.EN
REC = PersonRecognizer()

PERSON_POS = [
    # titolo + nomi (il titolo resta fuori)
    ("Il sig. Rossi ha firmato.", ["Rossi"], IT),
    ("La Dott.ssa Maria Grazia De Luca è assente.", ["Maria Grazia De Luca"], IT),
    ("Avv. Bianchi, Ing. Neri", ["Bianchi", "Neri"], IT),
    ("Prof. M. Conti", ["M. Conti"], IT),
    ("Mr. O'Brien arrived", ["O'Brien"], EN),
    ("Mrs Anderson and Dr Lee", ["Anderson", "Lee"], EN),
    # nome + cognome, anche invertiti o maiuscoli
    ("Ho incontrato Mario Rossi ieri.", ["Mario Rossi"], IT),
    ("Rosa Bianchi è una persona.", ["Rosa Bianchi"], IT),
    ("ROSSI MARIO, nato a Roma", ["ROSSI MARIO"], IT),
    ("Rossi Mario e Verdi Anna", ["Rossi Mario", "Verdi Anna"], IT),
    ("Luca Dell'Acqua e Giovanni Di Stefano", ["Luca Dell'Acqua", "Giovanni Di Stefano"], IT),
    ("Jane van der Berg wrote", ["Jane van der Berg"], EN),
    ("Will Smith will attend", ["Will Smith"], EN),
    # contesto
    ("Il sottoscritto Zxqwer Plokij dichiara", ["Zxqwer Plokij"], IT),
    ("Gentile Luca Dell'Acqua, buongiorno", ["Luca Dell'Acqua"], IT),
    ("Cordiali saluti,\nPaolo Verdi", ["Paolo Verdi"], IT),
    ("Best regards,\nZorblat Quenby", ["Zorblat Quenby"], EN),
    ("Signed by Robert Brown", ["Robert Brown"], EN),
    # nome isolato
    ("Ieri ho visto Giulia al bar.", ["Giulia"], IT),
    ("Then Kevin left.", ["Kevin"], EN),
]
PERSON_NEG = [
    ("La rosa è un fiore.", IT),
    ("Rosa è il colore preferito.", IT),  # nome ambiguo isolato
    ("Gentile cliente, la informiamo", IT),
    ("Roma Milano andata e ritorno", IT),  # due luoghi
    ("Bill paid the bill.", EN),
    ("I miss you, sir", EN),  # titoli minuscoli senza punto
    ("Cordiali saluti,\nL'ufficio acquisti della sede centrale", IT),
    ("CONTRATTO DI LOCAZIONE", IT),
    ("Egregio Direttore,", IT),
    ("Mark the date.", EN),
]


@pytest.mark.parametrize(("text", "expected", "lang"), PERSON_POS)
def test_person_positive(texts, text, expected, lang):
    assert texts(REC, text, lang) == expected


@pytest.mark.parametrize(("text", "lang"), PERSON_NEG)
def test_person_negative(texts, text, lang):
    assert texts(REC, text, lang) == []


def test_confidence_by_rule(detect):
    entities, _ = detect(REC, "Il sig. Neri parla con Mario Rossi e poi con Giulia.")
    confidence = {e.text: e.confidence for e in entities}
    assert confidence == {"Neri": Confidence.HIGH, "Mario Rossi": Confidence.MEDIUM,
                          "Giulia": Confidence.LOW}  # fmt: skip


def test_name_does_not_cross_lines_or_commas(texts):
    assert texts(REC, "Mario,\nRossi") == ["Mario"]
