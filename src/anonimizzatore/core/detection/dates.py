"""Riconoscimento delle date numeriche e testuali, in italiano e in inglese."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING, Literal

from anonimizzatore.core.categories import Category
from anonimizzatore.core.detection.engine import VERSION_BEFORE, make_entity, text_before
from anonimizzatore.core.language import Language
from anonimizzatore.core.options import DateOrder
from anonimizzatore.core.textutils import CasePattern, apply_case, case_pattern

if TYPE_CHECKING:
    from anonimizzatore.core.detection.engine import DetectionContext
    from anonimizzatore.core.models import Entity, TextBlock

IT, EN = Language.IT, Language.EN

# Per ogni mese: nome completo seguito dalle abbreviazioni ammesse.
MONTHS: dict[Language, tuple[tuple[str, ...], ...]] = {
    IT: (
        ("gennaio", "gen"), ("febbraio", "feb"), ("marzo", "mar"), ("aprile", "apr"),
        ("maggio", "mag"), ("giugno", "giu"), ("luglio", "lug"), ("agosto", "ago"),
        ("settembre", "set", "sett"), ("ottobre", "ott"), ("novembre", "nov"),
        ("dicembre", "dic"),
    ),
    EN: (
        ("january", "jan"), ("february", "feb"), ("march", "mar"), ("april", "apr"),
        ("may",), ("june", "jun"), ("july", "jul"), ("august", "aug"),
        ("september", "sep", "sept"), ("october", "oct"), ("november", "nov"),
        ("december", "dec"),
    ),
}  # fmt: skip
# Per ogni giorno della settimana, da lunedì: nome completo e abbreviazioni.
WEEKDAYS: dict[Language, tuple[tuple[str, ...], ...]] = {
    IT: (
        ("lunedì", "lunedi", "lun"), ("martedì", "martedi", "mar"),
        ("mercoledì", "mercoledi", "mer"), ("giovedì", "giovedi", "gio"),
        ("venerdì", "venerdi", "ven"), ("sabato", "sab"), ("domenica", "dom"),
    ),
    EN: (
        ("monday", "mon"), ("tuesday", "tue", "tues"), ("wednesday", "wed"),
        ("thursday", "thu", "thur", "thurs"), ("friday", "fri"), ("saturday", "sat"),
        ("sunday", "sun"),
    ),
}  # fmt: skip
ABBR_MAX_LEN = 5  # oltre, un nome alternativo è una grafia del nome completo
TWO_DIGIT_PIVOT = 50  # anni a 2 cifre: 00-49 -> 2000-2049, 50-99 -> 1950-1999


@dataclass(frozen=True, slots=True)
class NameInfo:
    """Significato di un nome di mese o di giorno della settimana."""

    number: int  # mese 1-12 o giorno della settimana 0-6
    language: Language
    full: bool  # nome completo o abbreviazione


def _names(
    table: dict[Language, tuple[tuple[str, ...], ...]], base: int
) -> dict[str, list[NameInfo]]:
    """Indicizza nomi e abbreviazioni; lo stesso nome può valere in entrambe le lingue."""
    index: dict[str, list[NameInfo]] = {}
    for language, rows in table.items():
        for number, names in enumerate(rows, start=base):
            for name in names:
                full = name == names[0] or len(name) > ABBR_MAX_LEN  # "lunedi" senza accento
                index.setdefault(name, []).append(NameInfo(number, language, full))
    return index


_MONTH_NAMES = _names(MONTHS, 1)
_WEEKDAY_NAMES = _names(WEEKDAYS, 0)


def _alternatives(names: dict[str, list[NameInfo]]) -> str:
    """Alternativa regex dei nomi, i più lunghi prima."""
    return "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))


def pick_name(
    table: dict[Language, tuple[tuple[str, ...], ...]], language: Language, index: int, style: str
) -> str:
    """Nome completo o abbreviazione più corta di un mese o giorno della settimana."""
    names = table[language][index]
    return names[0] if style == "full" else min(names, key=len)


@dataclass(frozen=True, slots=True)
class DatePattern:
    """Formato di una data, per riscriverne un'altra in modo identico.

    template contiene i separatori originali e i segnaposto {W} giorno della settimana,
    {D} giorno, {O} suffisso ordinale, {M} mese, {Y} anno.
    """

    template: str
    day_padded: bool = False
    month_padded: bool = False
    year_digits: int = 4
    month_style: Literal["number", "full", "abbr"] = "number"
    weekday_style: Literal["", "full", "abbr"] = ""
    language: Language = IT  # lingua dei nomi di mese e giorno
    ordinal: str = ""  # "°", "º" o "en" (st/nd/rd/th)
    month_case: CasePattern = CasePattern.LOWER
    weekday_case: CasePattern = CasePattern.LOWER

    def render(self, d: date) -> str:
        """Scrive la data d con questo formato."""
        return self.template.format(
            W=self._weekday(d),
            D=self._day(d),
            O=self._ordinal(d),
            M=self._month(d),
            Y=self._year(d),
        )

    def _day(self, d: date) -> str:
        """Giorno, con lo zero iniziale se il formato lo prevede."""
        return f"{d.day:02d}" if self.day_padded else str(d.day)

    def _month(self, d: date) -> str:
        """Mese come numero o nome, nella lingua e con le maiuscole originali."""
        if self.month_style == "number":
            return f"{d.month:02d}" if self.month_padded else str(d.month)
        return apply_case(
            pick_name(MONTHS, self.language, d.month - 1, self.month_style), self.month_case
        )

    def _year(self, d: date) -> str:
        """Anno a 4 o a 2 cifre."""
        return f"{d.year % 100:02d}" if self.year_digits == 2 else str(d.year)

    def _weekday(self, d: date) -> str:
        """Giorno della settimana nella lingua e con le maiuscole originali."""
        if not self.weekday_style:
            return ""
        name = pick_name(WEEKDAYS, self.language, d.weekday(), self.weekday_style)
        return apply_case(name, self.weekday_case)

    def _ordinal(self, d: date) -> str:
        """Suffisso ordinale: in italiano solo per il primo del mese, in inglese sempre."""
        if self.ordinal != "en":
            return self.ordinal if d.day == 1 else ""
        if d.day in (11, 12, 13):
            return "th"
        return {1: "st", 2: "nd", 3: "rd"}.get(d.day % 10, "th")


@dataclass(frozen=True, slots=True)
class ParsedDate:
    """Data riconosciuta e formato in cui era scritta."""

    date: date
    pattern: DatePattern


# Numeriche: 15/03/2025, 3-15-25, 15.03.2025 (stesso separatore) e ISO 2025-03-15.
_NUMERIC = re.compile(
    r"(?<![\w./-])(?:(?P<a>\d{1,2})(?P<s>[/.-])(?P<b>\d{1,2})(?P=s)(?P<y>\d{4}|\d{2})"
    r"|(?P<iy>\d{4})(?P<is>[/.-])(?P<im>\d{1,2})(?P=is)(?P<id>\d{1,2}))(?!\w|[/.-]\d)"
)
_WD, _MON = _alternatives(_WEEKDAY_NAMES), _alternatives(_MONTH_NAMES)
_WEEKDAY_PART = rf"(?:(?P<W>{_WD})\.?,?\s+)?"
# Testuali: [lunedì] 15 marzo 2025, 1° marzo 2025, 15 mar. 2025, 15th (of) March 2025
_DAY_FIRST = re.compile(
    rf"(?<!\w){_WEEKDAY_PART}(?P<D>\d{{1,2}})(?P<O>°|º|st|nd|rd|th)?\s+"
    rf"(?:of\s+)?(?P<M>{_MON})\.?,?\s+(?P<Y>\d{{4}})(?!\w)",
    re.IGNORECASE,
)
# Testuali inglesi: [Monday,] March 15, 2025, Mar 15 2025, March 15th, 2025
_MONTH_FIRST = re.compile(
    rf"(?<!\w){_WEEKDAY_PART}(?P<M>{_MON})\.?\s+(?P<D>\d{{1,2}})(?P<O>st|nd|rd|th)?,?\s+"
    rf"(?P<Y>\d{{4}})(?!\w)",
    re.IGNORECASE,
)


def expand_year(digits: str) -> int:
    """Converte l'anno a 2 cifre in 4 cifre secondo TWO_DIGIT_PIVOT."""
    year = int(digits)
    if len(digits) == 4:
        return year
    return 2000 + year if year < TWO_DIGIT_PIVOT else 1900 + year


def make_date(year: int, month: int, day: int) -> date | None:
    """Costruisce la data, o None se non esiste (31/02)."""
    try:
        return date(year, month, day)
    except ValueError:
        return None


def template_of(m: re.Match[str], placeholders: dict[str, str]) -> str:
    """Sostituisce i gruppi trovati con i segnaposto, lasciando il resto del testo com'è."""
    spans = sorted(
        (m.start(g), m.end(g), ph) for g, ph in placeholders.items() if m.group(g) is not None
    )
    out, pos = [], m.start()
    for start, end, ph in spans:
        out.append(m.string[pos:start])
        out.append(ph)
        pos = end
    out.append(m.string[pos : m.end()])
    return "".join(out)


def padded(digits: str, other: str) -> bool:
    """Dice se un campo numerico usa lo zero iniziale (05, oppure due cifre come l'altro campo)."""
    return digits.startswith("0") or (len(digits) == 2 and len(other) == 2)


def parse_numeric(m: re.Match[str], order: DateOrder) -> ParsedDate | None:
    """Interpreta una data numerica; se giorno e mese sono ambigui decide order."""
    if m.group("iy"):
        y, ms, ds = m.group("iy"), m.group("im"), m.group("id")
        tpl = template_of(m, {"iy": "{Y}", "im": "{M}", "id": "{D}"})
    else:
        a, b, y = m.group("a"), m.group("b"), m.group("y")
        day_first = int(a) > 12 or (int(b) <= 12 and order is DateOrder.DMY)
        ds, ms = (a, b) if day_first else (b, a)
        names = {"a": "{D}", "b": "{M}"} if day_first else {"a": "{M}", "b": "{D}"}
        tpl = template_of(m, names | {"y": "{Y}"})
    d = make_date(expand_year(y), int(ms), int(ds))
    if d is None:
        return None
    pattern = DatePattern(tpl, padded(ds, ms), padded(ms, ds), len(y))
    return ParsedDate(d, pattern)


def pick_language(
    month: list[NameInfo], weekday: list[NameInfo] | None, fallback: Language
) -> Language | None:
    """Sceglie la lingua comune a mese e giorno della settimana; a parità quella del documento."""
    languages = {i.language for i in month}
    if weekday is not None:
        languages &= {i.language for i in weekday}
    if not languages:
        return None
    return fallback if fallback in languages else next(iter(languages))


def parse_textual(m: re.Match[str], fallback: Language) -> ParsedDate | None:
    """Interpreta una data con il nome del mese."""
    month_txt, wd_txt, ordinal = m.group("M"), m.group("W"), (m.group("O") or "").lower()
    month_infos = _MONTH_NAMES[month_txt.lower()]
    wd_infos = _WEEKDAY_NAMES[wd_txt.lower()] if wd_txt else None
    if ordinal in ("st", "nd", "rd", "th"):
        month_infos = [i for i in month_infos if i.language is EN]
    language = pick_language(month_infos, wd_infos, fallback)
    if language is None:
        return None
    month = next(i for i in month_infos if i.language is language)
    d = make_date(int(m.group("Y")), month.number, int(m.group("D")))
    if d is None:
        return None
    weekday = next((i for i in wd_infos or () if i.language is language), None)
    pattern = DatePattern(
        template=template_of(m, {"W": "{W}", "D": "{D}", "O": "{O}", "M": "{M}", "Y": "{Y}"}),
        day_padded=m.group("D").startswith("0"),
        month_style="full" if month.full else "abbr",
        weekday_style="" if weekday is None else ("full" if weekday.full else "abbr"),
        language=language,
        ordinal="en" if ordinal in ("st", "nd", "rd", "th") else ordinal,
        month_case=case_pattern(month_txt),
        weekday_case=case_pattern(wd_txt) if wd_txt else CasePattern.LOWER,
    )
    return ParsedDate(d, pattern)


class DateRecognizer:
    """Date complete (giorno, mese e anno); un anno da solo non è una data (ipotesi I7)."""

    name = "data"
    categories = frozenset({Category.DATE})

    def find(self, block: TextBlock, ctx: DetectionContext) -> list[Entity]:
        """Trova le date valide e ne registra valore e formato in ctx.parsed."""
        text, found = block.text, []
        taken: list[tuple[int, int]] = []
        for regex in (_DAY_FIRST, _MONTH_FIRST):
            for m in regex.finditer(text):
                if (parsed := parse_textual(m, ctx.language)) is not None:
                    found.append(self._register(block, m, parsed, ctx))
                    taken.append(m.span())
        for m in _NUMERIC.finditer(text):
            if VERSION_BEFORE.search(text_before(text, m.start())):
                continue
            if any(m.start() < e and s < m.end() for s, e in taken):
                continue
            if (parsed := parse_numeric(m, ctx.date_order)) is not None:
                found.append(self._register(block, m, parsed, ctx))
        return sorted(found, key=lambda e: e.start)

    @staticmethod
    def _register(
        block: TextBlock, m: re.Match[str], parsed: ParsedDate, ctx: DetectionContext
    ) -> Entity:
        """Crea l'entità e associa la data analizzata nel contesto."""
        entity = make_entity(block, m.start(), m.end(), Category.DATE)
        ctx.parsed[entity] = parsed
        return entity
