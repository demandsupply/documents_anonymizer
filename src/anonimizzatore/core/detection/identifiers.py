"""Riconoscitori di identificativi: email, URL, IP, telefono, IBAN, CF, P.IVA, CAP, carta."""

from __future__ import annotations

import ipaddress
import re
from typing import TYPE_CHECKING

import phonenumbers
from phonenumbers import Leniency, PhoneNumberType
from stdnum import iban, luhn
from stdnum.it import codicefiscale, iva

from anonimizzatore.core.categories import Category
from anonimizzatore.core.detection.engine import VERSION_BEFORE, make_entity, text_before
from anonimizzatore.core.language import Language
from anonimizzatore.core.models import Confidence, DetectionSource
from anonimizzatore.core.textutils import is_capitalized, tokenize

if TYPE_CHECKING:
    from anonimizzatore.core.detection.engine import DetectionContext
    from anonimizzatore.core.models import Entity, TextBlock

CHECKSUM = DetectionSource.CHECKSUM

# --- email e URL ---

_EMAIL = re.compile(r"(?<![\w.%+-])[\w.%+-]+@[\w-]+(?:\.[\w-]+)*\.[^\W\d_]{2,}(?![\w-]|\.[\w-])")
_URL = re.compile(r"(?<![\w@./])(?:https?://|www\.)[^\s<>\"'«»“”]+", re.IGNORECASE)
_SCHEME = re.compile(r"^https?://", re.IGNORECASE)
_CLOSERS = {")": "(", "]": "[", "}": "{"}


class EmailRecognizer:
    """Indirizzi email."""

    name = "email"
    categories = frozenset({Category.EMAIL})

    def find(self, block: TextBlock, ctx: DetectionContext) -> list[Entity]:
        """Trova gli indirizzi email nel blocco."""
        return [
            make_entity(block, m.start(), m.end(), Category.EMAIL)
            for m in _EMAIL.finditer(block.text)
        ]


def url_length(url: str) -> int:
    """Lunghezza dell'URL senza punteggiatura finale né parentesi chiuse rimaste aperte."""
    end = len(url)
    while end > 0:
        c = url[end - 1]
        if c in ".,;:!?" or (
            c in _CLOSERS and url.count(_CLOSERS[c], 0, end) < url.count(c, 0, end)
        ):
            end -= 1
        else:
            break
    return end


class UrlRecognizer:
    """Indirizzi web che iniziano con http://, https:// o www."""

    name = "url"
    categories = frozenset({Category.URL})

    def find(self, block: TextBlock, ctx: DetectionContext) -> list[Entity]:
        """Trova gli URL nel blocco, esclusa la punteggiatura che li segue."""
        found = []
        for m in _URL.finditer(block.text):
            end = m.start() + url_length(m.group())
            host = _SCHEME.sub("", block.text[m.start() : end]).split("/")[0]
            # "www." da solo o "www.esempio" senza dominio non bastano
            if host and (not host.lower().startswith("www.") or "." in host[4:].strip(".")):
                found.append(make_entity(block, m.start(), end, Category.URL))
        return found


# --- indirizzi IP ---

_IPV4 = re.compile(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?!\w|\.\d)")
_IPV6 = re.compile(r"(?<![\w:])(?:[0-9A-Fa-f]{0,4}:){2,7}[0-9A-Fa-f]{0,4}(?![\w:])")


def is_ipv6(candidate: str) -> bool:
    """Dice se il testo è un IPv6 valido scritto in modo riconoscibile (non un orario 10:30:00)."""
    if len(candidate) < 3 or ("::" not in candidate and candidate.count(":") != 7):
        return False
    try:
        ipaddress.IPv6Address(candidate)
    except ValueError:
        return False
    return True


class IpRecognizer:
    """Indirizzi IPv4 (ottetti 0-255) e IPv6."""

    name = "ip"
    categories = frozenset({Category.IP})

    def find(self, block: TextBlock, ctx: DetectionContext) -> list[Entity]:
        """Trova gli indirizzi IP, escluse le versioni software."""
        text, found = block.text, []
        for m in _IPV4.finditer(text):
            if VERSION_BEFORE.search(text_before(text, m.start())):
                continue
            try:
                ipaddress.IPv4Address(m.group())  # rifiuta ottetti > 255 e zeri iniziali
            except ValueError:
                continue
            found.append(make_entity(block, m.start(), m.end(), Category.IP))
        for m in _IPV6.finditer(text):
            if is_ipv6(m.group()):
                found.append(make_entity(block, m.start(), m.end(), Category.IP))
        return found


# --- partita IVA (prima del telefono, che la usa per non confondersi) ---

_VAT = re.compile(r"(?<!\w)(?:IT[ \u00a0]?)?\d{11}(?!\w)")
_VAT_CONTEXT = re.compile(
    r"p\.?\s*iva|partita\s+iva|\bvat\b|\bc\.\s*f\.|codice\s+fiscale", re.IGNORECASE
)


def has_vat_context(text: str, pos: int) -> bool:
    """Dice se nei caratteri prima di pos compare una parola come "P.IVA" o "VAT"."""
    return _VAT_CONTEXT.search(text_before(text, pos)) is not None


class VatRecognizer:
    """Partite IVA italiane con prefisso IT o parola di contesto vicina."""

    name = "partita_iva"
    categories = frozenset({Category.VAT})

    def find(self, block: TextBlock, ctx: DetectionContext) -> list[Entity]:
        """Trova le partite IVA con cifra di controllo valida e contesto."""
        text, found = block.text, []
        for m in _VAT.finditer(text):
            value = m.group()
            if not iva.is_valid(value[-11:]):
                continue
            if value[:2].isalpha() or has_vat_context(text, m.start()):
                found.append(make_entity(block, m.start(), m.end(), Category.VAT, CHECKSUM))
        return found


# --- telefono ---

_PHONE_REGIONS = {Language.IT: ("IT", "GB", "US"), Language.EN: ("GB", "US", "IT")}
_PHONE_CONTEXT = re.compile(
    r"\b(?:tel|telefono|telefonare|cell|cellulare|fax|mobile|phone|telephone|whatsapp|recapito)\b"
    r"|☎|📞",
    re.IGNORECASE,
)
_GROUPED = re.compile(r"\d[\s./-]+\d|\(\d")
MIN_GROUPED_DIGITS = 9


class PhoneRecognizer:
    """Numeri di telefono italiani, britannici e statunitensi."""

    name = "telefono"
    categories = frozenset({Category.PHONE})

    def find(self, block: TextBlock, ctx: DetectionContext) -> list[Entity]:
        """Trova i numeri di telefono validi che hanno anche un indizio di essere telefoni."""
        text = block.text
        taken: list[tuple[int, int]] = []
        for region in _PHONE_REGIONS[ctx.language]:
            for m in phonenumbers.PhoneNumberMatcher(text, region, leniency=Leniency.VALID):
                if any(m.start < e and s < m.end for s, e in taken):
                    continue
                if self._accept(text, m):
                    taken.append((m.start, m.end))
        return [make_entity(block, s, e, Category.PHONE) for s, e in sorted(taken)]

    @staticmethod
    def _accept(text: str, m: phonenumbers.PhoneNumberMatch) -> bool:
        """Scarta numeri validi solo per caso (protocolli, P.IVA) senza indizi di telefono."""
        raw = m.raw_string
        digits = sum(c.isdigit() for c in raw)
        if digits == 11 and raw.isdigit() and iva.is_valid(raw) and has_vat_context(text, m.start):
            return False
        if raw.lstrip("( ").startswith(("+", "00")):  # prefisso internazionale
            return True
        if _PHONE_CONTEXT.search(text_before(text, m.start)):
            return True
        num = m.number
        if (
            phonenumbers.region_code_for_number(num) == "IT"
            and phonenumbers.number_type(num) == PhoneNumberType.MOBILE
        ):
            return True  # cellulare italiano 3xx: forma inconfondibile
        return digits >= MIN_GROUPED_DIGITS and _GROUPED.search(raw) is not None


# --- IBAN ---

_IBAN = re.compile(r"(?<![A-Za-z0-9])[A-Z]{2}\d{2}(?:[ \u00a0]?[A-Z0-9]){11,30}(?![A-Za-z0-9])")


def iban_end(text: str, start: int, end: int) -> int | None:
    """Restituisce la fine dell'IBAN valido più lungo da start, togliendo gruppi finali estranei."""
    cuts = [end] + [i for i in range(end - 1, start, -1) if text[i] in " \u00a0"]
    for cut in cuts:
        if iban.is_valid(text[start:cut].replace("\u00a0", " ")):
            return cut
    return None


class IbanRecognizer:
    """IBAN di qualsiasi paese, compatti o a gruppi di quattro caratteri."""

    name = "iban"
    categories = frozenset({Category.IBAN})

    def find(self, block: TextBlock, ctx: DetectionContext) -> list[Entity]:
        """Trova gli IBAN con codice di controllo valido."""
        found = []
        for m in _IBAN.finditer(block.text):
            if (end := iban_end(block.text, m.start(), m.end())) is not None:
                found.append(make_entity(block, m.start(), end, Category.IBAN, CHECKSUM))
        return found


# --- codice fiscale ---

_OMOCODE = "0-9LMNPQRSTUV"  # cifre e lettere che le sostituiscono nei casi di omocodia
_TAX_CODE = re.compile(
    rf"(?<![A-Za-z0-9])[A-Z]{{6}}[{_OMOCODE}]{{2}}[ABCDEHLMPRST][{_OMOCODE}]{{2}}"
    rf"[A-Z][{_OMOCODE}]{{3}}[A-Z](?![A-Za-z0-9])",
    re.IGNORECASE,
)


class TaxCodeRecognizer:
    """Codici fiscali italiani delle persone, anche omocodici o in minuscolo."""

    name = "codice_fiscale"
    categories = frozenset({Category.TAX_CODE})

    def find(self, block: TextBlock, ctx: DetectionContext) -> list[Entity]:
        """Trova i codici fiscali con carattere di controllo valido."""
        return [
            make_entity(block, m.start(), m.end(), Category.TAX_CODE, CHECKSUM)
            for m in _TAX_CODE.finditer(block.text)
            if codicefiscale.is_valid(m.group().upper())
        ]


# --- CAP ---

_CAP = re.compile(r"(?<![\w.,])\d{5}(?!\w|[.,]\d)")
_CAP_BEFORE = re.compile(
    r"(?:\bc\.?a\.?p\.?|\bzip(?:\s+code)?|\bpostcode|\bpostal\s+code)\s*[:.]?\s*$", re.IGNORECASE
)
_CAP_TAIL = 80  # caratteri esaminati dopo il CAP per cercare il comune


def followed_by_comune(text: str, end: int, ctx: DetectionContext) -> bool:
    """Dice se entro le due parole che seguono end inizia il nome di un comune."""
    tail = text[end : end + _CAP_TAIL]
    starts = {t.start for t in tokenize(tail)[:2]}
    return any(
        s in starts and is_capitalized(tail[s:e])
        for s, e, _ in ctx.resources.comuni.iter_matches(tail)
    )


class PostalCodeRecognizer:
    """CAP di cinque cifre, solo con la parola CAP prima o un comune subito dopo."""

    name = "cap"
    categories = frozenset({Category.POSTAL_CODE})

    def find(self, block: TextBlock, ctx: DetectionContext) -> list[Entity]:
        """Trova i CAP che hanno un contesto; senza contesto 5 cifre sono troppo ambigue."""
        text, found = block.text, []
        for m in _CAP.finditer(text):
            before = text_before(text, m.start(), 15)
            if _CAP_BEFORE.search(before) or followed_by_comune(text, m.end(), ctx):
                found.append(
                    make_entity(
                        block,
                        m.start(),
                        m.end(),
                        Category.POSTAL_CODE,
                        DetectionSource.CONTEXT,
                        Confidence.MEDIUM,
                    )
                )
        return found


# --- carte di pagamento ---

_DIGIT_RUN = re.compile(r"(?<![\w.,])\d+(?:[ -]\d+)*(?!\w|[.,]\d)")
_DIGIT_GROUP = re.compile(r"\d+")


def known_card_prefix(digits: str) -> bool:
    """Dice se le prime cifre sono di un circuito noto (Visa, Mastercard, Amex, Discover)."""
    two, four = int(digits[:2]), int(digits[:4])
    return (
        digits[0] == "4"
        or 51 <= two <= 55
        or 2221 <= four <= 2720
        or two in (34, 37, 65)
        or digits.startswith("6011")
    )


def is_card_number(digits: str) -> bool:
    """Dice se le cifre formano un numero di carta: 13-19 cifre, prefisso noto, Luhn valido."""
    return 13 <= len(digits) <= 19 and known_card_prefix(digits) and luhn.is_valid(digits)


class CardRecognizer:
    """Numeri di carte di pagamento, compatti o a gruppi separati da spazi o trattini."""

    name = "carta"
    categories = frozenset({Category.CARD})

    def find(self, block: TextBlock, ctx: DetectionContext) -> list[Entity]:
        """Trova le sequenze di gruppi di cifre che formano un numero di carta valido."""
        found = []
        for run in _DIGIT_RUN.finditer(block.text):
            groups = [(g.start(), g.end()) for g in _DIGIT_GROUP.finditer(block.text, *run.span())]
            i = 0
            while i < len(groups):
                j = self._longest_card(block.text, groups, i)
                if j is None:
                    i += 1
                    continue
                start, end = groups[i][0], groups[j][1]
                found.append(make_entity(block, start, end, Category.CARD, CHECKSUM))
                i = j + 1
        return found

    @staticmethod
    def _longest_card(text: str, groups: list[tuple[int, int]], i: int) -> int | None:
        """Indice dell'ultimo gruppo della carta più lunga che inizia al gruppo i, o None."""
        for j in range(len(groups) - 1, i - 1, -1):
            digits = "".join(text[s:e] for s, e in groups[i : j + 1])
            if is_card_number(digits):
                return j
        return None


IDENTIFIER_RECOGNIZERS = (
    EmailRecognizer(),
    UrlRecognizer(),
    IpRecognizer(),
    PhoneRecognizer(),
    IbanRecognizer(),
    TaxCodeRecognizer(),
    VatRecognizer(),
    PostalCodeRecognizer(),
    CardRecognizer(),
)
