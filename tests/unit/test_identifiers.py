import pytest

from anonimizzatore.core.detection.identifiers import (
    IDENTIFIER_RECOGNIZERS,
    CardRecognizer,
    EmailRecognizer,
    IbanRecognizer,
    IpRecognizer,
    PhoneRecognizer,
    PostalCodeRecognizer,
    TaxCodeRecognizer,
    UrlRecognizer,
    VatRecognizer,
)
from anonimizzatore.core.language import Language
from anonimizzatore.core.models import Confidence, DetectionSource

IT, EN = Language.IT, Language.EN


def check(texts, recognizer, text, expected, language):
    assert texts(recognizer, text, language) == ([expected] if expected else [])


# --- email ---

EMAIL_POS = [
    ("Scrivere a mario.rossi@example.it per info.", "mario.rossi@example.it", IT),
    ("Contatto: l.bianchi+fatture@studio-legale.com.", "l.bianchi+fatture@studio-legale.com", IT),
    ("<giulia_verdi@posta.unimi.it>", "giulia_verdi@posta.unimi.it", IT),
    ("PEC: azienda@pec.it", "azienda@pec.it", IT),
    ("email john.smith@example.co.uk today", "john.smith@example.co.uk", EN),
    ("(jane@doe.org)", "jane@doe.org", EN),
    ("Reply to INFO@EXAMPLE.COM, thanks", "INFO@EXAMPLE.COM", EN),
    ("niccolò@università.it", "niccolò@università.it", IT),
]
EMAIL_NEG = [
    ("utente@localhost", IT),
    ("il simbolo @ da solo", IT),
    ("@mario_rossi su Twitter", IT),
    ("mario@", IT),
    ("@example.com", EN),
    ("a@b.c", EN),
    ("prezzo 5@10 euro", IT),
    ("user@domain.123", EN),
]


@pytest.mark.parametrize(("text", "expected", "lang"), EMAIL_POS)
def test_email_positive(texts, text, expected, lang):
    check(texts, EmailRecognizer(), text, expected, lang)


@pytest.mark.parametrize(("text", "lang"), EMAIL_NEG)
def test_email_negative(texts, text, lang):
    check(texts, EmailRecognizer(), text, None, lang)


# --- URL ---

URL_POS = [
    ("Vedi https://www.esempio.it/pagina.", "https://www.esempio.it/pagina", IT),
    ("sito (www.studio-rossi.it)", "www.studio-rossi.it", IT),
    ("http://example.com/a_(b)).", "http://example.com/a_(b)", EN),
    ("Link: https://example.org/path?q=1&x=2, then", "https://example.org/path?q=1&x=2", EN),
    ("HTTPS://EXAMPLE.COM", "HTTPS://EXAMPLE.COM", EN),
    ("visita www.comune.milano.it!", "www.comune.milano.it", IT),
    ("http://localhost:8080/api", "http://localhost:8080/api", EN),
    ("«https://it.wikipedia.org/wiki/Roma»", "https://it.wikipedia.org/wiki/Roma", IT),
]
URL_NEG = [
    ("il prefisso www. da solo", IT),
    ("www.esempio senza dominio", IT),
    ("https:// incompleto", EN),
    ("esempio.it senza prefisso", IT),
    ("mario@www.esempio.it", IT),
    ("ftp è un protocollo", IT),
    ("the word http alone", EN),
    ("wwwesempio.it", IT),
]


@pytest.mark.parametrize(("text", "expected", "lang"), URL_POS)
def test_url_positive(texts, text, expected, lang):
    check(texts, UrlRecognizer(), text, expected, lang)


@pytest.mark.parametrize(("text", "lang"), URL_NEG)
def test_url_negative(texts, text, lang):
    check(texts, UrlRecognizer(), text, None, lang)


# --- IP ---

IP_POS = [
    ("server 192.168.1.10.", "192.168.1.10", IT),
    ("IP: 10.0.0.1", "10.0.0.1", IT),
    ("da 255.255.255.0", "255.255.255.0", IT),
    ("host 8.8.8.8 risponde", "8.8.8.8", IT),
    ("address 2001:db8::1", "2001:db8::1", EN),
    ("loopback ::1 only", "::1", EN),
    ("fe80::1ff:fe23:4567:890a here", "fe80::1ff:fe23:4567:890a", EN),
    ("2001:0db8:0000:0000:0000:ff00:0042:8329", "2001:0db8:0000:0000:0000:ff00:0042:8329", EN),
]
IP_NEG = [
    ("versione 1.2.3.4", IT),
    ("v10.0.0.1", EN),
    ("valore 999.1.1.1", IT),
    ("ore 10:30:45", IT),
    ("1.2.3", IT),
    ("01.02.03.04", IT),
    ("1.2.3.4.5", EN),
    ("ratio 3:2", EN),
]


@pytest.mark.parametrize(("text", "expected", "lang"), IP_POS)
def test_ip_positive(texts, text, expected, lang):
    check(texts, IpRecognizer(), text, expected, lang)


@pytest.mark.parametrize(("text", "lang"), IP_NEG)
def test_ip_negative(texts, text, lang):
    check(texts, IpRecognizer(), text, None, lang)


# --- telefono ---

PHONE_POS = [
    ("Chiamami al 333 1234567.", "333 1234567", IT),
    ("cell. 3331234567", "3331234567", IT),
    ("Tel. 02 12345678", "02 12345678", IT),
    ("fax 0612345678", "0612345678", IT),
    ("ufficio 0471 123456 int. 2", "0471 123456 int. 2", IT),  # interno incluso
    ("+39 06 1234 5678", "+39 06 1234 5678", IT),
    ("Call (212) 555-0123 now", "(212) 555-0123", EN),
    ("London office +44 20 7946 0958", "+44 20 7946 0958", EN),
    ("phone: 020 7946 0958", "020 7946 0958", EN),
    ("0039 06 1234 5678", "0039 06 1234 5678", IT),
]
PHONE_NEG = [
    ("prot. n. 0234567", IT),
    ("pratica 0612345678", IT),
    ("P.IVA 01234560157", IT),
    ("codice 12345670124", IT),
    ("data 12/03/2025", IT),
    ("importo 1.234.567", IT),
    ("order 2025000123", EN),
    ("4111 1111 1111 1111", EN),
    ("anno 2025", IT),
]


@pytest.mark.parametrize(("text", "expected", "lang"), PHONE_POS)
def test_phone_positive(texts, text, expected, lang):
    check(texts, PhoneRecognizer(), text, expected, lang)


@pytest.mark.parametrize(("text", "lang"), PHONE_NEG)
def test_phone_negative(texts, text, lang):
    check(texts, PhoneRecognizer(), text, None, lang)


# --- IBAN ---

IBAN_POS = [
    ("IBAN IT60X0542811101000000123456.", "IT60X0542811101000000123456", IT),
    ("IBAN: IT60 X054 2811 1010 0000 0123 456", "IT60 X054 2811 1010 0000 0123 456", IT),
    ("IT60 X054 2811 1010 0000 0123 456 BANCA", "IT60 X054 2811 1010 0000 0123 456", IT),
    ("conto IT60\u00a0X054\u00a02811\u00a01010\u00a00000\u00a00123\u00a0456",
     "IT60\u00a0X054\u00a02811\u00a01010\u00a00000\u00a00123\u00a0456", IT),
    ("account GB82 WEST 1234 5698 7654 32", "GB82 WEST 1234 5698 7654 32", EN),
    ("GB82WEST12345698765432 sort code", "GB82WEST12345698765432", EN),
    ("DE89 3704 0044 0532 0130 00", "DE89 3704 0044 0532 0130 00", EN),
    ("(FR1420041010050500013M02606)", "FR1420041010050500013M02606", EN),
]  # fmt: skip
IBAN_NEG = [
    ("IT60X0542811101000000123457", IT),  # controllo errato
    ("IT60 X054 2811", IT),
    ("XX12 3456 7890 1234 5678", IT),
    ("codice IT6012345", IT),
    ("GB82 WEST 1234 5698 7654 33", EN),
    ("ABCD1234567890123456", EN),
    ("it60x0542811101000000123456", IT),
    ("IT60X05428111010000001234567", IT),
]


@pytest.mark.parametrize(("text", "expected", "lang"), IBAN_POS)
def test_iban_positive(texts, text, expected, lang):
    check(texts, IbanRecognizer(), text, expected, lang)


@pytest.mark.parametrize(("text", "lang"), IBAN_NEG)
def test_iban_negative(texts, text, lang):
    check(texts, IbanRecognizer(), text, None, lang)


# --- codice fiscale ---

TAX_POS = [
    ("CF RSSMRA85T10A562S.", "RSSMRA85T10A562S", IT),
    ("C.F.: BNCLRA90A41F205I", "BNCLRA90A41F205I", IT),
    ("codice fiscale rssmra85t10a562s", "rssmra85t10a562s", IT),
    ("(RSSMRA85T10A562S)", "RSSMRA85T10A562S", IT),
    ("RSSMRA85T10A56NH omocodico", "RSSMRA85T10A56NH", IT),
    ("tax code RSSMRA85T10A562S", "RSSMRA85T10A562S", EN),
    ("CF:RSSMRA85T10A562S", "RSSMRA85T10A562S", IT),
    ("BNCLRA90A41F205I;", "BNCLRA90A41F205I", IT),
]
TAX_NEG = [
    ("RSSMRA85T10A562X", IT),  # controllo errato
    ("RSSMRA85T10A562", IT),
    ("RSSMRA85T10A562SS", IT),
    ("ABCDEFGHIJKLMNOP", IT),
    ("RSSMRA85Z10A562S", IT),  # mese inesistente
    ("01234560157", IT),
    ("XRSSMRA85T10A562S", EN),
    ("product code ABC123", EN),
]


@pytest.mark.parametrize(("text", "expected", "lang"), TAX_POS)
def test_tax_code_positive(texts, text, expected, lang):
    check(texts, TaxCodeRecognizer(), text, expected, lang)


@pytest.mark.parametrize(("text", "lang"), TAX_NEG)
def test_tax_code_negative(texts, text, lang):
    check(texts, TaxCodeRecognizer(), text, None, lang)


# --- partita IVA ---

VAT_POS = [
    ("P.IVA 01234560157", "01234560157", IT),
    ("P. IVA: 12345670124", "12345670124", IT),
    ("partita iva n. 02801230158", "02801230158", IT),
    ("C.F./P.IVA 01234560157", "01234560157", IT),
    ("C.F. 12345670124", "12345670124", IT),
    ("IT01234560157", "IT01234560157", IT),
    ("VAT number IT 12345670124", "IT 12345670124", EN),
    ("VAT: 02801230158", "02801230158", EN),
]
VAT_NEG = [
    ("numero 01234560157", IT),  # 11 cifre senza contesto
    ("01234560157", IT),
    ("P.IVA 01234560158", IT),  # controllo errato
    ("P.IVA 0123456015", IT),
    ("protocollo 12345670124 del 2025", IT),
    ("order 02801230158", EN),
    ("P.IVA 012345601577", IT),
    ("XIT01234560157", IT),
]


@pytest.mark.parametrize(("text", "expected", "lang"), VAT_POS)
def test_vat_positive(texts, text, expected, lang):
    check(texts, VatRecognizer(), text, expected, lang)


@pytest.mark.parametrize(("text", "lang"), VAT_NEG)
def test_vat_negative(texts, text, lang):
    check(texts, VatRecognizer(), text, None, lang)


def test_vat_context_window_is_limited(texts):
    far = "P.IVA" + " " * 40 + "01234560157"
    assert texts(VatRecognizer(), far) == []


# --- CAP ---

CAP_POS = [
    ("20121 Milano (MI)", "20121", IT),
    ("Via Roma 1, 00184 Roma", "00184", IT),
    ("CAP 40100", "40100", IT),
    ("C.A.P.: 80100", "80100", IT),
    ("cap. 10121 Torino", "10121", IT),
    ("50122 - Firenze", "50122", IT),
    ("31100 TREVISO", "31100", IT),
    ("ZIP 10001", "10001", EN),
    ("39100 Bolzano", "39100", IT),
]
CAP_NEG = [
    ("totale 20121 pezzi", IT),
    ("codice 00184", IT),
    ("20121", IT),
    ("12345 euro", IT),
    ("anno 20121 roma", IT),  # comune in minuscolo
    ("201210 Milano", IT),
    ("2.012 Milano", IT),
    ("order 10001 shipped", EN),
]


@pytest.mark.parametrize(("text", "expected", "lang"), CAP_POS)
def test_cap_positive(texts, text, expected, lang):
    check(texts, PostalCodeRecognizer(), text, expected, lang)


@pytest.mark.parametrize(("text", "lang"), CAP_NEG)
def test_cap_negative(texts, text, lang):
    check(texts, PostalCodeRecognizer(), text, None, lang)


def test_cap_has_medium_confidence(detect):
    [entity], _ = detect(PostalCodeRecognizer(), "CAP 40100")
    assert entity.confidence is Confidence.MEDIUM
    assert entity.source is DetectionSource.CONTEXT


# --- carte ---

CARD_POS = [
    ("Carta 4111 1111 1111 1111 scad. 12/27", "4111 1111 1111 1111", IT),
    ("4111111111111111", "4111111111111111", IT),
    ("MC 5555-5555-5555-4444", "5555-5555-5555-4444", EN),
    ("Amex 3782 822463 10005.", "3782 822463 10005", EN),
    ("Discover 6011 1111 1111 1117", "6011 1111 1111 1117", EN),
    ("carta n. 2223000048400011", "2223000048400011", IT),
    ("visa 4012888888881881, cvv", "4012888888881881", EN),
    ("2 4111 1111 1111 1111", "4111 1111 1111 1111", IT),
]
CARD_NEG = [
    ("4111 1111 1111 1112", IT),  # Luhn errato
    ("1234 5678 9012 3452", IT),  # prefisso sconosciuto
    ("4111 1111 1111", IT),  # troppo corta
    ("IBAN IT60X0542811101000000123456", IT),
    ("1.234.567.890.123", IT),
    ("order 9999999999999995", EN),
    ("phone +44 20 7946 0958", EN),
    ("41111111111111111111", EN),  # 20 cifre
]


@pytest.mark.parametrize(("text", "expected", "lang"), CARD_POS)
def test_card_positive(texts, text, expected, lang):
    check(texts, CardRecognizer(), text, expected, lang)


@pytest.mark.parametrize(("text", "lang"), CARD_NEG)
def test_card_negative(texts, text, lang):
    check(texts, CardRecognizer(), text, None, lang)


# --- proprietà comuni ---


def test_recognizers_declare_their_categories(detect):
    text = (
        "mario@example.it https://example.it 10.0.0.1 Tel. 02 12345678 "
        "IT60X0542811101000000123456 RSSMRA85T10A562S P.IVA 01234560157 CAP 40100 "
        "4111 1111 1111 1111"
    )
    for recognizer in IDENTIFIER_RECOGNIZERS:
        entities, _ = detect(recognizer, text)
        assert entities, recognizer.name
        assert {e.category for e in entities} <= recognizer.categories


def test_offsets_in_multiline_text(detect):
    text = "riga uno\nmail: a.b@example.com\nfine"
    [entity], _ = detect(EmailRecognizer(), text)
    assert (entity.start, entity.end) == (15, 30)
    assert entity.block_id == "b1"
