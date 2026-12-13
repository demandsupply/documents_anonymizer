"""Riconoscimento dei nomi di aziende: forma giuridica o parola di contesto."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from anonimizzatore.core.categories import Category
from anonimizzatore.core.detection.engine import make_entity
from anonimizzatore.core.language import EN_FUNCTION_WORDS, IT_FUNCTION_WORDS
from anonimizzatore.core.models import Confidence, DetectionSource
from anonimizzatore.core.textutils import normalize_key

if TYPE_CHECKING:
    from anonimizzatore.core.detection.engine import DetectionContext
    from anonimizzatore.core.models import Entity, TextBlock

# Forme giuridiche, con o senza punti e spazi e in qualsiasi maiuscolo (S.r.l., SRL, srl).
LEGAL_FORMS = (
    r"s\.?\s?c\.?\s?a\.?\s?r\.?\s?l\.?",
    r"s\.?\s?r\.?\s?l\.?(?:\s?s\.?)?",
    r"s\.?\s?p\.?\s?a\.?",
    r"s\.?\s?n\.?\s?c\.?",
    r"s\.?\s?a\.?\s?s\.?",
    r"soc\.?\s?coop\.?",
    r"ltd\.?",
    r"limited",
    r"llc",
    r"inc\.?",
    r"corp\.?",
    r"plc",
    r"gmbh",
    r"s\.a\.",
    r"b\.v\.",
)
_FORM = rf"(?i:{'|'.join(LEGAL_FORMS)})"
# Parola del nome: maiuscola o cifra iniziale (3M, Rossi & Figli, Dell'Orto, A.B.C.).
_WORD = r"[A-ZÀ-Ý0-9][\w&'’.-]*"
_CONNECTOR = r"(?:&|e|and|di|de|del|della|dei|of)"
_NAME_WORD = rf"(?!(?:{_FORM})(?!\w)){_WORD}"  # una forma giuridica chiude il nome
_COMPANY_FORM = re.compile(
    rf"(?<![\w.])(?P<name>{_NAME_WORD}"
    rf"(?:[ \t]+(?:{_NAME_WORD}|{_CONNECTOR}(?=[ \t]+[A-ZÀ-Ý0-9&]))){{0,7}})"
    rf"[ \t]*,?[ \t]+(?P<form>{_FORM})(?![\w])"
)
MAX_NAME_WORDS = 5
# Parole che precedono il nome senza farne parte.
_LEADING = frozenset(
    {"spett.le", "spettabile", "società", "ditta", "azienda", "presso", "cliente", "fornitore"}
)
_COMPANY_CONTEXT = re.compile(
    r"(?<!\w)(?:spett\.le|spettabile|società|ditta|azienda)[ \t]+", re.IGNORECASE
)
_FUNCTION_WORDS = IT_FUNCTION_WORDS | EN_FUNCTION_WORDS
_ABBREVIATIONS = frozenset({"co.", "f.lli", "bros.", "int.", "ing.", "dott.", "geom."})


def legal_form_start(text: str) -> int | None:
    """Posizione in cui inizia la forma giuridica finale del nome, o None."""
    m = re.search(rf"[ \t]*,?[ \t]+(?:{_FORM})$", text)
    return m.start() if m else None


def _trim_name(text: str, start: int, end: int) -> int:
    """Sposta l'inizio dopo articoli e parole introduttive ("La", "Spett.le") e oltre 5 parole."""
    words = [(m.start() + start, m.group()) for m in re.finditer(r"\S+", text[start:end])]
    # una parola che finisce con il punto chiude la frase precedente ("6XE. Acme Ltd")
    for k in range(len(words) - 1, 0, -1):
        w = words[k - 1][1]
        if w.endswith(".") and len(w) > 2 and w.lower() not in _ABBREVIATIONS:
            words = words[k:]
            break
    while words and (
        normalize_key(words[0][1]) in _LEADING
        or normalize_key(words[0][1]) in _FUNCTION_WORDS
        or re.fullmatch(_CONNECTOR, words[0][1])
        or words[0][1].isdigit()  # "fattura n. 45 della Rossi Snc"
    ):
        words.pop(0)
    real = [w for w in words if not re.fullmatch(_CONNECTOR, w[1])]
    if len(real) > MAX_NAME_WORDS:
        first_kept = real[-MAX_NAME_WORDS]
        words = words[words.index(first_kept) :]
    return words[0][0] if words else end


class CompanyRecognizer:
    """Aziende: nome + forma giuridica (sicuro) o nome dopo "Spett.le", "ditta", "società"."""

    name = "azienda"
    categories = frozenset({Category.COMPANY})

    def find(self, block: TextBlock, ctx: DetectionContext) -> list[Entity]:
        """Trova i nomi di aziende; la forma giuridica fa parte dell'entità."""
        text, found = block.text, []
        taken: list[tuple[int, int]] = []
        for m in _COMPANY_FORM.finditer(text):
            start = _trim_name(text, m.start("name"), m.end("name"))
            if start >= m.end("name"):
                continue
            taken.append((start, m.end()))
            found.append(self._entity(block, start, m.end(), Confidence.HIGH))
        for m in _COMPANY_CONTEXT.finditer(text):
            run = re.match(
                rf"{_WORD}(?:[ \t]+(?:{_WORD}|{_CONNECTOR}(?=[ \t]+[A-ZÀ-Ý0-9])))*", text[m.end() :]
            )
            if run is None:
                continue
            start = _trim_name(text, m.end(), m.end() + run.end())
            end = m.end() + run.end()
            if start < end and all(end <= s or start >= e for s, e in taken):
                taken.append((start, end))  # "Spett.le Ditta Rossi": una sola entità
                found.append(self._entity(block, start, end, Confidence.MEDIUM))
        return found

    @staticmethod
    def _entity(block: TextBlock, start: int, end: int, confidence: Confidence) -> Entity:
        """Entità azienda con la confidenza indicata."""
        source = (
            DetectionSource.PATTERN if confidence is Confidence.HIGH else DetectionSource.CONTEXT
        )
        return make_entity(block, start, end, Category.COMPANY, source, confidence)
