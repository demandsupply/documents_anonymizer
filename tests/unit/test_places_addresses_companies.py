import pytest

from anonimizzatore.core.categories import Category
from anonimizzatore.core.detection.addresses import AddressRecognizer
from anonimizzatore.core.detection.companies import CompanyRecognizer, legal_form_start
from anonimizzatore.core.detection.places import PlaceRecognizer
from anonimizzatore.core.language import Language

IT, EN = Language.IT, Language.EN

# --- luoghi ---

PLACE_POS = [
    ("Vivo a Torino da anni.", ["Torino"], IT),
    ("20121 Milano (MI)", ["Milano (MI)"], IT),
    ("nato a Bra il 3 maggio", ["Bra"], IT),
    ("con sede in San Giovanni in Persiceto", ["San Giovanni in Persiceto"], IT),
    ("Roma è la capitale.", ["Roma"], IT),
    ("Paola Rossi vive a Paola.", ["Paola"], IT),
    ("moved from Chicago to Seattle", ["Chicago", "Seattle"], EN),
    ("a day in Nice", ["Nice"], EN),
    ("MILANO, 3 marzo", ["MILANO"], IT),
]
PLACE_NEG = [
    ("Bra in inglese significa reggiseno.", IT),
    ("it was a nice day", EN),
    ("Nice work!", EN),
    ("la sala è grande", IT),
    ("Marco ha telefonato.", IT),  # città del mondo che è soprattutto un nome
    ("La Lombardia e il Piemonte", IT),  # regioni (ipotesi I7)
    ("l'Italia e la Francia", IT),  # nazioni
    ("torino minuscolo", IT),
]


@pytest.mark.parametrize(("text", "expected", "lang"), PLACE_POS)
def test_place_positive(texts, text, expected, lang):
    assert texts(PlaceRecognizer(), text, lang) == expected


@pytest.mark.parametrize(("text", "lang"), PLACE_NEG)
def test_place_negative(texts, text, lang):
    assert texts(PlaceRecognizer(), text, lang) == []


# --- indirizzi ---

ADDRESS_POS = [
    ("Via Roma 10, 20121 Milano", ["Via Roma 10", "20121"], IT),
    ("residente in via Garibaldi, 12/A", ["via Garibaldi, 12/A"], IT),
    ("P.zza della Repubblica n. 3", ["P.zza della Repubblica n. 3"], IT),
    ("Corso Vittorio Emanuele II 45", ["Corso Vittorio Emanuele II 45"], IT),
    ("Via XX Settembre 5", ["Via XX Settembre 5"], IT),
    ("Via 4 Novembre 12", ["Via 4 Novembre 12"], IT),
    ("Località Pian del Lago snc", ["Località Pian del Lago snc"], IT),
    ("V.le Monza 120 - 20125", ["V.le Monza 120", "20125"], IT),
    ("221B Baker Street, London NW1 6XE", ["221B Baker Street", "NW1 6XE"], EN),
    ("10 Downing Street.", ["10 Downing Street"], EN),
    ("12 Oak Rd. Springfield, IL 62704", ["12 Oak Rd.", "62704"], EN),
]
ADDRESS_NEG = [
    ("Via Roma è chiusa", IT),  # senza numero civico
    ("il corso di formazione 2025", IT),
    ("la strada principale 3", IT),
    ("per via di 3 motivi", IT),
    ("3 big problems", EN),
    ("on Baker Street today", EN),
    ("Dr Smith", EN),
    ("viale", IT),
]


@pytest.mark.parametrize(("text", "expected", "lang"), ADDRESS_POS)
def test_address_positive(texts, text, expected, lang):
    assert texts(AddressRecognizer(), text, lang) == expected


@pytest.mark.parametrize(("text", "lang"), ADDRESS_NEG)
def test_address_negative(texts, text, lang):
    assert texts(AddressRecognizer(), text, lang) == []


def test_address_postcode_category(detect):
    entities, _ = detect(AddressRecognizer(), "Via Roma 10, 20121 Milano")
    assert [e.category for e in entities] == [Category.ADDRESS, Category.POSTAL_CODE]


# --- aziende ---

COMPANY_POS = [
    ("Rossi Impianti S.r.l. ha sede", ["Rossi Impianti S.r.l."], IT),
    (
        "Rossi & Co. S.r.l. e F.lli Bianchi S.n.c.",
        ["Rossi & Co. S.r.l.", "F.lli Bianchi S.n.c."],
        IT,
    ),
    ("contratto con La Nuova Edilizia SpA", ["Nuova Edilizia SpA"], IT),
    ("ACME SRL, Beta srl e Gamma S.p.A.", ["ACME SRL", "Beta srl", "Gamma S.p.A."], IT),
    ("Delta Soc. Coop. ha scritto", ["Delta Soc. Coop."], IT),
    ("Spett.le Ditta Edil Costruzioni, vi scriviamo", ["Edil Costruzioni"], IT),
    ("la società Alfa Beta ha pagato", ["Alfa Beta"], IT),
    ("London NW1 6XE. Acme Widgets Ltd. pays", ["Acme Widgets Ltd."], EN),
    ("Initech LLC and Hooli Inc.", ["Initech LLC", "Hooli Inc."], EN),
    ("Müller GmbH", ["Müller GmbH"], EN),
    ("fattura n. 45 della Termoidraulica Pellegrini Snc", ["Termoidraulica Pellegrini Snc"], IT),
]
COMPANY_NEG = [
    ("una S.r.l. qualsiasi", IT),
    ("la società ha chiuso", IT),
    ("srl", IT),
    ("the limited edition", EN),
    ("inc. alone", EN),
    ("una ditta locale", IT),
    ("costituire una nuova spa", IT),
    ("Ltd", EN),
]


@pytest.mark.parametrize(("text", "expected", "lang"), COMPANY_POS)
def test_company_positive(texts, text, expected, lang):
    assert texts(CompanyRecognizer(), text, lang) == expected


@pytest.mark.parametrize(("text", "lang"), COMPANY_NEG)
def test_company_negative(texts, text, lang):
    assert texts(CompanyRecognizer(), text, lang) == []


def test_legal_form_start():
    assert legal_form_start("Rossi Impianti S.r.l.") == len("Rossi Impianti")
    assert legal_form_start("Rossi Impianti, Srl") == len("Rossi Impianti")
    assert legal_form_start("Rossi Impianti") is None
