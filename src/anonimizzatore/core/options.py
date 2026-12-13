"""Opzioni di anonimizzazione scelte dall'utente."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from anonimizzatore.core.categories import ALWAYS_ACTIVE, Category
from anonimizzatore.core.language import Language
from anonimizzatore.core.models import ColumnRef


class NumericMode(StrEnum):
    """Modalità di sostituzione dei numeri."""

    COHERENT = "coerenti"
    FICTITIOUS = "fittizi"


class DateOrder(StrEnum):
    """Ordine di giorno e mese nelle date ambigue."""

    AUTO = "auto"
    DMY = "dmy"
    MDY = "mdy"


def resolve_date_order(order: DateOrder, language: Language) -> DateOrder:
    """Ipotesi I8: AUTO diventa giorno/mese per l'italiano, mese/giorno per l'inglese."""
    if order is not DateOrder.AUTO:
        return order
    return DateOrder.MDY if language is Language.EN else DateOrder.DMY


@dataclass
class CustomTerm:
    """Termine indicato dall'utente da anonimizzare in ogni occorrenza."""

    term: str
    category: Category = Category.CUSTOM
    whole_word: bool = True
    case_sensitive: bool = False


@dataclass
class ColumnRule:
    """Anonimizzazione di un'intera colonna con una categoria."""

    column: ColumnRef
    category: Category


@dataclass
class AnonymizationOptions:
    """Insieme delle scelte dell'utente per un'anonimizzazione."""

    categories: set[Category]
    numeric_mode: NumericMode = NumericMode.COHERENT
    custom_terms: list[CustomTerm] = field(default_factory=list)  # del documento + lista personale
    exclusions: list[str] = field(default_factory=list)  # mai anonimizzare
    column_rules: list[ColumnRule] = field(default_factory=list)
    include_low_confidence: bool = True
    date_order: DateOrder = DateOrder.AUTO
    clean_metadata: bool = True
    seed: int | None = None  # None: generato e fissato dalla sessione

    def active_categories(self) -> frozenset[Category]:
        """Restituisce le categorie scelte più quelle sempre attive (termini personalizzati)."""
        return frozenset(self.categories) | ALWAYS_ACTIVE
