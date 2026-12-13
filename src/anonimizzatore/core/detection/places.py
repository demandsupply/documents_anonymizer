"""Riconoscimento di comuni italiani e città del mondo (regioni e nazioni escluse, ipotesi I7)."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from anonimizzatore.core.categories import Category
from anonimizzatore.core.detection.engine import drop_overlaps, make_entity, text_before
from anonimizzatore.core.detection.trie import Automaton
from anonimizzatore.core.models import Confidence, DetectionSource
from anonimizzatore.core.textutils import normalize_key

if TYPE_CHECKING:
    from anonimizzatore.core.detection.engine import DetectionContext
    from anonimizzatore.core.models import Entity, TextBlock

# Sigla di provincia tra parentesi dopo il comune: "Milano (MI)".
_PROVINCE_AFTER = re.compile(r"[ \t]*\((?P<code>[A-Z]{2})\)")
# Regioni italiane (ipotesi I7: non sono dati personali); i comuni al loro interno non contano.
REGIONS = (
    "Abruzzo", "Basilicata", "Calabria", "Campania", "Emilia-Romagna", "Emilia Romagna",
    "Friuli-Venezia Giulia", "Friuli Venezia Giulia", "Lazio", "Liguria", "Lombardia", "Marche",
    "Molise", "Piemonte", "Puglia", "Sardegna", "Sicilia", "Toscana", "Trentino-Alto Adige",
    "Trentino Alto Adige", "Umbria", "Valle d'Aosta", "Vallée d'Aoste", "Veneto",
)  # fmt: skip
_REGIONS = Automaton(REGIONS)
# Codice postale inglese o stato + ZIP subito dopo: "London NW1 6XE", "Springfield, IL 62704".
_POSTCODE_AFTER = re.compile(
    r"[ \t]*,?[ \t]*(?:[A-Z]{1,2}\d[A-Z\d]?[ \t]?\d[A-Z]{2}|[A-Z]{2}[ \t]+\d{5})(?!\w)"
)
# Parole che, subito prima, indicano un luogo: "nato a", "residente in", "con sede in".
_PLACE_BEFORE = re.compile(
    r"(?:(?<!\w)(?:a|ad|in|di|da|from|at|near|to)|\d{5})[ \t]+$", re.IGNORECASE
)


class PlaceRecognizer:
    """Comuni, province e città con l'iniziale maiuscola; i nomi ambigui vogliono un contesto."""

    name = "luogo"
    categories = frozenset({Category.PLACE})

    def find(self, block: TextBlock, ctx: DetectionContext) -> list[Entity]:
        """Trova i luoghi del dizionario, includendo la sigla di provincia se presente."""
        res, text = ctx.resources, block.text
        common = res.common_words[ctx.language]
        spans = [
            (s, e)
            for automaton in (res.comuni, res.provinces, res.world_cities)
            for s, e, _ in automaton.iter_matches(text)
        ]
        regions = [(s, e) for s, e, _ in _REGIONS.iter_matches(text)]
        found = []
        for start, end in drop_overlaps(spans):
            if not text[start].isupper() or any(start < e and s < end for s, e in regions):
                continue  # minuscolo, o dentro il nome di una regione ("Valle d'Aosta")
            if (m := _PROVINCE_AFTER.match(text, end)) and m.group("code") in res.province_codes:
                end, with_context = m.end(), True
            else:
                with_context = bool(
                    _PLACE_BEFORE.search(text_before(text, start, 12))
                    or _POSTCODE_AFTER.match(text, end)
                )
            name = _PROVINCE_AFTER.sub("", text[start:end])
            key = normalize_key(name)
            ambiguous = key in res.ambiguous or key in common  # "Bra", "Sale", "Nice"
            # "Marco", "Paola", "Sofia" sono soprattutto nomi; i capoluoghi (Roma) restano luoghi
            person_like = name not in res.provinces and any(
                key in names for names in res.first_names.values()
            )
            if (ambiguous or person_like) and not with_context:
                continue
            found.append(
                make_entity(
                    block, start, end, Category.PLACE, DetectionSource.DICTIONARY, Confidence.MEDIUM
                )
            )
        return found
