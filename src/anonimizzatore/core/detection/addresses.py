"""Riconoscimento degli indirizzi italiani e inglesi, con i codici postali che contengono."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from anonimizzatore.core.categories import Category
from anonimizzatore.core.detection.engine import make_entity
from anonimizzatore.core.models import Confidence, DetectionSource

if TYPE_CHECKING:
    from anonimizzatore.core.detection.engine import DetectionContext
    from anonimizzatore.core.models import Entity, TextBlock

_STREET_IT = (
    r"via|v\.le|v\.|viale|piazzale|piazza|p\.zza|p\.za|corso|c\.so|largo|vicolo|strada"
    r"|località|loc\.|contrada|frazione|fraz\."
)
# Parole del nome della via: maiuscole, preposizioni, numeri seguiti da maiuscola (XX Settembre).
_LINK_IT = r"di|del|della|dello|dei|degli|delle|d'|dell'|de|da|dal|dalla|san|sant'|e|al|alla"
_NAME_WORD_IT = (
    r"(?:[A-ZÀ-Ý][\w'’.-]*|\d{1,2}(?=[ \t]+[A-ZÀ-Ý])"
    rf"|(?:{_LINK_IT})(?=[ \t]*[A-ZÀ-Ý]))"
)
_CIVIC = (
    r"(?:n\.?\s*|n°\s*)?(?P<num>\d+[a-zA-Z]?(?:/(?:\d+[a-zA-Z]?|[a-zA-Z]))?|snc|s\.n\.c\.)(?!\w)"
)
_ADDRESS_IT = re.compile(
    rf"(?<!\w)(?i:{_STREET_IT})[ \t]+(?:{_NAME_WORD_IT}[ \t]*){{1,6}}?,?[ \t]*{_CIVIC}"
)
_CAP_AFTER_IT = re.compile(r"[ \t]*[,-]?[ \t]*(?P<cap>\d{5})(?!\w)")

_STREET_EN = (
    r"(?:Street|Road|Avenue|Lane|Drive|Boulevard|Way|Close|Court|Place|Square)\b"
    r"|(?:St|Rd|Ave|Ln|Dr|Blvd|Ct|Pl|Sq)\b\.?"  # le abbreviazioni includono il punto
)
_ADDRESS_EN = re.compile(
    rf"(?<![\w/-])\d+[A-Za-z]?[ \t]+(?:[A-Z][\w'’.-]*[ \t]+){{1,5}}?(?:{_STREET_EN})"
)
# Codici postali inglesi, riconosciuti solo sulla stessa riga dopo un indirizzo.
_POSTCODE_EN = re.compile(r"(?<!\w)(?:[A-Z]{1,2}\d[A-Z\d]?[ \t]?\d[A-Z]{2}|\d{5}(?:-\d{4})?)(?!\w)")
_EN_TAIL = 80  # caratteri esaminati dopo un indirizzo inglese


class AddressRecognizer:
    """Indirizzi con via e numero civico; il CAP che li segue diventa un'entità a parte."""

    name = "indirizzo"
    categories = frozenset({Category.ADDRESS, Category.POSTAL_CODE})

    def find(self, block: TextBlock, ctx: DetectionContext) -> list[Entity]:
        """Trova gli indirizzi italiani e inglesi e i codici postali che li accompagnano."""
        text, found = block.text, []
        for m in _ADDRESS_IT.finditer(text):
            found.append(self._address(block, m.start(), m.end()))
            if cap := _CAP_AFTER_IT.match(text, m.end()):
                found.append(self._postcode(block, *cap.span("cap")))
        for m in _ADDRESS_EN.finditer(text):
            found.append(self._address(block, m.start(), m.end()))
            line_end = text.find("\n", m.end())
            tail_end = min(m.end() + _EN_TAIL, len(text) if line_end < 0 else line_end)
            for pc in _POSTCODE_EN.finditer(text, m.end(), tail_end):
                found.append(self._postcode(block, pc.start(), pc.end()))
        return found

    @staticmethod
    def _address(block: TextBlock, start: int, end: int) -> Entity:
        """Entità indirizzo, sicura: via e numero civico insieme non lasciano dubbi."""
        return make_entity(
            block, start, end, Category.ADDRESS, DetectionSource.PATTERN, Confidence.HIGH
        )

    @staticmethod
    def _postcode(block: TextBlock, start: int, end: int) -> Entity:
        """Entità codice postale trovata dentro un indirizzo."""
        return make_entity(
            block, start, end, Category.POSTAL_CODE, DetectionSource.CONTEXT, Confidence.HIGH
        )
