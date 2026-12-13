"""Riconoscimento di importi, quantità con unità di misura e percentuali."""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING

from anonimizzatore.core.categories import Category
from anonimizzatore.core.detection.engine import drop_overlaps, make_entity
from anonimizzatore.core.language import Language

if TYPE_CHECKING:
    from collections.abc import Iterable

    from anonimizzatore.core.detection.engine import DetectionContext
    from anonimizzatore.core.models import Entity, TextBlock

SPACES = " \u00a0\u202f"  # spazio, spazio non separabile, spazio fine non separabile
# Numero con separatori delle migliaia (1.234.567,89 - 1,234.56 - 1 234,56) o senza (1234,56).
NUMBER = rf"\d{{1,3}}(?:[.,{SPACES}]\d{{3}})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?"
_BEFORE = r"(?<![\w.,])"  # non a metà di un altro numero o di una parola
_AFTER = r"(?!\w|[.,]\d)"

CURRENCY_BEFORE = (r"€", r"EUR", r"USD", r"GBP", r"US\$", r"\$", r"£")
CURRENCY_AFTER = (r"€", r"EUR", r"USD", r"GBP", r"euro", r"dollari", r"dollars?", r"sterline",
                  r"pounds?", r"\$", r"£")  # fmt: skip
MULTIPLIERS: dict[str, Decimal] = {
    "k": Decimal(1_000), "mila": Decimal(1_000), "thousand": Decimal(1_000),
    "milione": Decimal(10**6), "milioni": Decimal(10**6), "mln": Decimal(10**6),
    "million": Decimal(10**6), "millions": Decimal(10**6),
    "miliardo": Decimal(10**9), "miliardi": Decimal(10**9), "mld": Decimal(10**9),
    "billion": Decimal(10**9), "billions": Decimal(10**9),
}  # fmt: skip
DEFAULT_UNITS = (
    "kg", "g", "t", "l", "ml", "m", "km", "m²", "mq", "m2", "pz", "pezzi", "pezzo", "unità",
    "ore", "ora", "h", "giorni", "giorno", "mesi", "mese", "anni", "anno", "persone", "persona",
    "dipendenti", "dipendente", "units", "unit", "pcs", "hours", "hour", "days", "day",
    "months", "month", "years", "year", "employees", "employee", "people",
)  # fmt: skip
PERCENT_SIGNS = (r"%", r"per\s?cento", r"percento", r"percent", r"per\s+cent")


def _alternatives(words: Iterable[str], escape: bool = False) -> str:
    """Alternativa regex, le parole più lunghe prima."""
    items = [re.escape(w) if escape else w for w in words]
    return "|".join(sorted(items, key=len, reverse=True))


_MULT = _alternatives(MULTIPLIERS)
_MULT_PART = rf"(?:\s?(?P<mult>{_MULT})(?:\s+(?:di|of))?)?"
_AMOUNT_BEFORE = re.compile(
    rf"(?<![\w$€£])(?P<cur>{_alternatives(CURRENCY_BEFORE)})\s?(?P<num>{NUMBER}){_MULT_PART}{_AFTER}",
    re.IGNORECASE,
)
_AMOUNT_AFTER = re.compile(
    rf"{_BEFORE}(?P<num>{NUMBER}){_MULT_PART}\s?(?P<cur>{_alternatives(CURRENCY_AFTER)})"
    r"(?![\w$€£])",
    re.IGNORECASE,
)
_PERCENT = re.compile(
    rf"{_BEFORE}(?P<num>{NUMBER})\s?(?:{_alternatives(PERCENT_SIGNS)})(?!\w)", re.IGNORECASE
)


@dataclass(frozen=True, slots=True)
class NumberPattern:
    """Formato di un numero, per riscriverne un altro in modo identico.

    template contiene il testo originale (valuta, unità, moltiplicatore) con il segnaposto {n}.
    """

    template: str
    thousands: str  # "" se il numero non raggruppa le migliaia
    decimal: str  # separatore decimale, dedotto dalla lingua se il numero è intero
    decimals: int
    multiplier: Decimal = Decimal(1)  # 1000 per "mila", "k"…

    def render(self, value: Decimal) -> str:
        """Scrive il valore con questo formato."""
        scaled = (value / self.multiplier).quantize(Decimal(1).scaleb(-self.decimals))
        sign = "-" if scaled < 0 else ""
        int_part, _, frac = f"{abs(scaled):f}".partition(".")
        if self.thousands:
            int_part = f"{int(int_part):,}".replace(",", self.thousands)
        number = int_part + (self.decimal + frac if frac else "")
        return self.template.format(n=sign + number)


@dataclass(frozen=True, slots=True)
class ParsedNumber:
    """Numero riconosciuto (già moltiplicato) e formato in cui era scritto."""

    value: Decimal
    pattern: NumberPattern


def parse_number(s: str, language: Language) -> tuple[Decimal, str, str, int]:
    """Interpreta il numero: valore, separatore delle migliaia, decimale e numero di decimali."""
    default_decimal = "." if language is Language.EN else ","
    seps = [c for c in s if not c.isdigit()]
    thousands, decimal = "", default_decimal
    if len(set(seps)) == 2:  # 1.234,56: l'ultimo separatore è il decimale
        thousands, decimal = seps[0], seps[-1]
    elif seps:
        c = seps[0]
        last_group = len(s) - s.rindex(c) - 1
        first_group = s.index(c)
        if c in SPACES or len(seps) > 1:
            thousands = c
        elif last_group != 3 or first_group > 3 or c == default_decimal:
            decimal = c
        else:
            thousands = c
    if decimal == thousands:  # 1.234.567 in inglese: il decimale sarebbe la virgola
        decimal = "," if thousands == "." else "."
    plain = s.replace(thousands, "") if thousands else s
    integer, _, frac = plain.partition(decimal)
    return Decimal(f"{integer}.{frac}" if frac else integer), thousands, decimal, len(frac)


def parse_match(m: re.Match[str], language: Language) -> ParsedNumber:
    """Costruisce valore e formato dal numero trovato, applicando l'eventuale moltiplicatore."""
    value, thousands, decimal, decimals = parse_number(m.group("num"), language)
    mult_txt = m.groupdict().get("mult")
    multiplier = MULTIPLIERS[mult_txt.lower()] if mult_txt else Decimal(1)
    s, e = m.span("num")
    template = m.string[m.start() : s] + "{n}" + m.string[e : m.end()]
    pattern = NumberPattern(template, thousands, decimal, decimals, multiplier)
    return ParsedNumber(value * multiplier, pattern)


class _NumberRecognizer:
    """Base comune: cerca con alcune regex e registra il numero analizzato in ctx.parsed."""

    name: str
    categories: frozenset[Category]
    category: Category

    def regexes(self) -> tuple[re.Pattern[str], ...]:
        """Regex del riconoscitore, in ordine di priorità."""
        raise NotImplementedError

    def find(self, block: TextBlock, ctx: DetectionContext) -> list[Entity]:
        """Trova i numeri del tipo indicato, senza sovrapposizioni tra regex diverse."""
        matches = {m.span(): m for r in self.regexes() for m in r.finditer(block.text)}
        found = []
        for span in drop_overlaps(list(matches)):
            entity = make_entity(block, *span, self.category)
            ctx.parsed[entity] = parse_match(matches[span], ctx.language)
            found.append(entity)
        return found


class AmountRecognizer(_NumberRecognizer):
    """Importi con simbolo, codice o nome della valuta, prima o dopo il numero."""

    name = "importo"
    categories = frozenset({Category.AMOUNT})
    category = Category.AMOUNT

    def regexes(self) -> tuple[re.Pattern[str], ...]:
        """Valuta prima (€ 1.200) e dopo (1.200 euro)."""
        return _AMOUNT_BEFORE, _AMOUNT_AFTER


class QuantityRecognizer(_NumberRecognizer):
    """Numeri seguiti da un'unità di misura o di conteggio (kg, ore, dipendenti…)."""

    name = "quantita"
    categories = frozenset({Category.QUANTITY})
    category = Category.QUANTITY

    def __init__(self, units: Iterable[str] = DEFAULT_UNITS) -> None:
        """Prepara la regex con l'elenco di unità indicato."""
        self._regex = re.compile(
            rf"{_BEFORE}(?P<num>{NUMBER})\s?(?:{_alternatives(units, escape=True)})(?![\w'’])",
            re.IGNORECASE,
        )

    def regexes(self) -> tuple[re.Pattern[str], ...]:
        """Numero seguito da unità."""
        return (self._regex,)


class PercentRecognizer(_NumberRecognizer):
    """Percentuali: 12%, 12,5 per cento, 40 percent."""

    name = "percentuale"
    categories = frozenset({Category.PERCENT})
    category = Category.PERCENT

    def regexes(self) -> tuple[re.Pattern[str], ...]:
        """Numero seguito da % o dalla parola equivalente."""
        return (_PERCENT,)


NUMBER_RECOGNIZERS = (AmountRecognizer(), QuantityRecognizer(), PercentRecognizer())
