"""Motore di riconoscimento: contesto condiviso e interfaccia comune dei riconoscitori."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

from anonimizzatore.core.models import Confidence, DetectionSource, Entity
from anonimizzatore.core.options import resolve_date_order

if TYPE_CHECKING:
    from anonimizzatore.core.categories import Category
    from anonimizzatore.core.detection.dates import ParsedDate
    from anonimizzatore.core.detection.numbers import ParsedNumber
    from anonimizzatore.core.language import Language
    from anonimizzatore.core.models import TextBlock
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
