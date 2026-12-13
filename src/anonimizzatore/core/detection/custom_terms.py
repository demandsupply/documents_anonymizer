"""Ricerca dei termini indicati dall'utente, in ogni punto del documento."""

from __future__ import annotations

from typing import TYPE_CHECKING

from anonimizzatore.core.detection.engine import make_entity
from anonimizzatore.core.detection.trie import fold
from anonimizzatore.core.models import Confidence, DetectionSource
from anonimizzatore.core.textutils import has_word_boundaries

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from anonimizzatore.core.detection.engine import DetectionContext
    from anonimizzatore.core.models import Entity, TextBlock
    from anonimizzatore.core.options import CustomTerm


def occurrences(text: str, term: str, *, whole_word: bool, case_sensitive: bool) -> Iterator[int]:
    """Posizioni in cui il termine compare nel testo, rispettando le opzioni."""
    if not term:
        return
    haystack, needle = (text, term) if case_sensitive else (fold(text), fold(term))
    pos = haystack.find(needle)
    while pos >= 0:
        if not whole_word or has_word_boundaries(text, pos, pos + len(term)):
            yield pos
        pos = haystack.find(needle, pos + 1)


class CustomTermRecognizer:
    """Termini personalizzati: ogni occorrenza diventa un'entità sicura."""

    name = "termini_personalizzati"

    def __init__(self, terms: Sequence[CustomTerm]) -> None:
        """Memorizza i termini da cercare, ignorando quelli vuoti."""
        self._terms = [t for t in terms if t.term.strip()]
        self.categories = frozenset(t.category for t in self._terms)

    def find(self, block: TextBlock, ctx: DetectionContext | None = None) -> list[Entity]:
        """Trova tutte le occorrenze dei termini nel blocco."""
        found = []
        for t in self._terms:
            term = t.term.strip()
            for pos in occurrences(
                block.text, term, whole_word=t.whole_word, case_sensitive=t.case_sensitive
            ):
                found.append(
                    make_entity(
                        block,
                        pos,
                        pos + len(term),
                        t.category,
                        DetectionSource.CUSTOM_TERM,
                        Confidence.HIGH,
                    )
                )
        return found
