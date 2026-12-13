"""Motore di riconoscimento: contesto condiviso e interfaccia comune dei riconoscitori."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

from anonimizzatore.core.models import Confidence, DetectionSource, Entity
from anonimizzatore.core.options import resolve_date_order
from anonimizzatore.core.textutils import normalize_key

if TYPE_CHECKING:
    from collections.abc import Sequence

    from anonimizzatore.core.categories import Category
    from anonimizzatore.core.detection.dates import ParsedDate
    from anonimizzatore.core.detection.numbers import ParsedNumber
    from anonimizzatore.core.language import Language
    from anonimizzatore.core.models import DocumentIR, ManualOverride, TextBlock
    from anonimizzatore.core.options import AnonymizationOptions, DateOrder
    from anonimizzatore.core.resources import Resources

CONTEXT_WINDOW = 30  # caratteri esaminati prima di un valore per cercare parole di contesto
# Prima di un numero: "versione 1.2.3.4", "v2.0.1" non sono IP né date.
VERSION_BEFORE = re.compile(r"(?:\bv|\bver|versione?|release|build)\.?\s*$", re.IGNORECASE)

# Date e numeri analizzati, per riprodurne il formato identico nella sostituzione (fase 5).
type ParsedValues = dict[Entity, ParsedDate | ParsedNumber]


@dataclass
class DetectionContext:
    """Informazioni condivise da tutti i riconoscitori durante un'analisi."""

    language: Language
    options: AnonymizationOptions
    resources: Resources
    date_order: DateOrder  # già risolto: DMY o MDY
    parsed: ParsedValues = field(default_factory=dict)

    @classmethod
    def create(
        cls, language: Language, options: AnonymizationOptions, resources: Resources
    ) -> DetectionContext:
        """Crea il contesto ricavando l'ordine giorno/mese dalle opzioni e dalla lingua."""
        return cls(language, options, resources, resolve_date_order(options.date_order, language))


class Recognizer(Protocol):
    """Riconoscitore di una o più categorie di dati in un blocco di testo."""

    name: str
    categories: frozenset[Category]

    def find(self, block: TextBlock, ctx: DetectionContext) -> list[Entity]:
        """Restituisce le entità trovate nel blocco."""
        ...


def make_entity(
    block: TextBlock,
    start: int,
    end: int,
    category: Category,
    source: DetectionSource = DetectionSource.PATTERN,
    confidence: Confidence = Confidence.HIGH,
) -> Entity:
    """Crea un'entità del blocco prendendo il testo dagli offset indicati."""
    return Entity(block.id, start, end, block.text[start:end], category, source, confidence)


def drop_overlaps(spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Tiene gli intervalli che non si sovrappongono, preferendo i primi e i più lunghi."""
    kept: list[tuple[int, int]] = []
    for start, end in sorted(spans, key=lambda s: (s[0], s[0] - s[1])):
        if not kept or start >= kept[-1][1]:
            kept.append((start, end))
    return kept


def text_before(text: str, pos: int, width: int = CONTEXT_WINDOW) -> str:
    """Restituisce i caratteri che precedono pos, al massimo width."""
    return text[max(0, pos - width) : pos]


# --- analisi completa del documento ---

# Celle della riga d'intestazione (ipotesi I4): "xlsx:Foglio1!B1", "csv:r1c2".
_HEADER_CELL = re.compile(r"^(?:xlsx:.+![A-Z]+1|csv:r1c\d+)$")
# Sigla di provincia finale, ignorata nel confronto con le esclusioni: "Milano (MI)".
_PROVINCE_SUFFIX = re.compile(r"\s*\([A-Z]{2}\)$")


@dataclass
class DetectionResult:
    """Entità definitive del documento e valori analizzati di date e numeri."""

    entities: list[Entity]
    parsed: ParsedValues


def default_recognizers() -> list[Recognizer]:
    """Riconoscitori automatici, nell'ordine in cui vengono eseguiti."""
    from anonimizzatore.core.detection.addresses import AddressRecognizer
    from anonimizzatore.core.detection.companies import CompanyRecognizer
    from anonimizzatore.core.detection.dates import DateRecognizer
    from anonimizzatore.core.detection.identifiers import IDENTIFIER_RECOGNIZERS
    from anonimizzatore.core.detection.numbers import NUMBER_RECOGNIZERS
    from anonimizzatore.core.detection.persons import PersonRecognizer
    from anonimizzatore.core.detection.places import PlaceRecognizer

    return [
        *IDENTIFIER_RECOGNIZERS,
        DateRecognizer(),
        *NUMBER_RECOGNIZERS,
        AddressRecognizer(),
        CompanyRecognizer(),
        PersonRecognizer(),
        PlaceRecognizer(),
    ]


def is_header_cell(block: TextBlock) -> bool:
    """Dice se il blocco è una cella della riga d'intestazione di un foglio o CSV."""
    return _HEADER_CELL.match(block.id) is not None


def column_entities(ir: DocumentIR, options: AnonymizationOptions) -> list[Entity]:
    """Per ogni regola di colonna, ogni cella non vuota (intestazione esclusa) è un'entità."""
    found = []
    for rule in options.column_rules:
        for block in ir.blocks:
            if block.column != rule.column or is_header_cell(block):
                continue
            stripped = block.text.strip()
            if not stripped:
                continue
            start = block.text.index(stripped)
            found.append(
                make_entity(
                    block,
                    start,
                    start + len(stripped),
                    rule.category,
                    DetectionSource.COLUMN,
                    Confidence.HIGH,
                )
            )
    return found


def exclusion_key(text: str) -> str:
    """Chiave di confronto con le esclusioni, senza la sigla di provincia finale."""
    return normalize_key(_PROVINCE_SUFFIX.sub("", text))


def apply_exclusions(entities: list[Entity], exclusions: Sequence[str]) -> list[Entity]:
    """Toglie le entità il cui testo coincide con un termine da non anonimizzare mai."""
    excluded = {normalize_key(x) for x in exclusions if x.strip()}
    if not excluded:
        return entities
    return [e for e in entities if exclusion_key(e.text) not in excluded]


def keep_selected(entities: list[Entity], options: AnonymizationOptions) -> list[Entity]:
    """Filtro finale: categorie scelte e, se richiesto, niente entità poco sicure."""
    active = options.active_categories()
    return [
        e
        for e in entities
        if e.category in active
        and (options.include_low_confidence or e.confidence > Confidence.LOW)
    ]


def detect(
    ir: DocumentIR,
    options: AnonymizationOptions,
    resources: Resources,
    overrides: Sequence[ManualOverride] = (),
) -> DetectionResult:
    """Analisi completa del documento, nei passi 1-8 del piano (vedi sotto)."""
    # 1 riconoscitori, 2 regole di colonna, 3 propagazione, 4 termini personalizzati,
    # 5 esclusioni, 6 correzioni manuali, 7 sovrapposizioni, 8 filtro categorie/confidenza
    from anonimizzatore.core.detection.custom_terms import CustomTermRecognizer
    from anonimizzatore.core.detection.overlap import apply_overrides, resolve
    from anonimizzatore.core.detection.propagation import propagate

    ctx = DetectionContext.create(ir.language, options, resources)
    recognizers = default_recognizers()
    entities = [e for block in ir.blocks for r in recognizers for e in r.find(block, ctx)]
    entities += column_entities(ir, options)
    entities += propagate(entities, ir, ctx)
    custom = CustomTermRecognizer(options.custom_terms)
    entities += [e for block in ir.blocks for e in custom.find(block, ctx)]
    entities = apply_exclusions(entities, options.exclusions)
    entities = apply_overrides(entities, overrides, ir)
    entities = keep_selected(resolve(entities), options)
    kept = set(entities)
    parsed = {e: v for e, v in ctx.parsed.items() if e in kept}
    return DetectionResult(entities, parsed)
