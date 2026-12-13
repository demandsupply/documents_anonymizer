"""Correzioni manuali e risoluzione delle sovrapposizioni tra entità."""

from __future__ import annotations

from collections import defaultdict
from typing import TYPE_CHECKING

from anonimizzatore.core.categories import Category
from anonimizzatore.core.detection.custom_terms import occurrences
from anonimizzatore.core.models import Confidence, DetectionSource, Entity
from anonimizzatore.core.textutils import normalize_key

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from anonimizzatore.core.models import DocumentIR, ManualOverride, TextBlock

C = Category
# A parità di tutto il resto: identificativi > indirizzo > azienda > persona > luogo > numeri.
CATEGORY_PRIORITY: dict[Category, int] = {
    **dict.fromkeys(
        (C.EMAIL, C.URL, C.PHONE, C.IBAN, C.TAX_CODE, C.VAT, C.POSTAL_CODE, C.CARD, C.IP), 6
    ),
    C.ADDRESS: 5,
    C.COMPANY: 4,
    C.PERSON: 3,
    C.PLACE: 2,
    **dict.fromkeys((C.DATE, C.AMOUNT, C.QUANTITY, C.PERCENT), 1),
    C.CUSTOM: 0,
}
SOURCE_PRIORITY = {
    DetectionSource.MANUAL: 3,
    DetectionSource.CUSTOM_TERM: 2,
    DetectionSource.COLUMN: 1,
}


def rank(e: Entity) -> tuple[int, int, int, int]:
    """Chiave di vittoria: fonte, confidenza, lunghezza, categoria."""
    return (
        SOURCE_PRIORITY.get(e.source, 0),
        int(e.confidence),
        e.end - e.start,
        CATEGORY_PRIORITY[e.category],
    )


def resolve(entities: Iterable[Entity]) -> list[Entity]:
    """Tiene in ogni blocco le entità vincenti; chi si sovrappone a una vincente è scartato."""
    by_block: defaultdict[str, list[Entity]] = defaultdict(list)
    for e in entities:
        by_block[e.block_id].append(e)
    result: list[Entity] = []
    for block_entities in by_block.values():
        kept: list[Entity] = []
        # a parità di chiave vince la prima per posizione: risultato stabile
        for e in sorted(block_entities, key=lambda e: (tuple(-x for x in rank(e)), e.start)):
            if all(e.end <= k.start or e.start >= k.end for k in kept):
                kept.append(e)
        result.extend(kept)
    return sorted(result, key=lambda e: (e.block_id, e.start))


def manual(block: TextBlock, start: int, end: int, category: Category) -> Entity:
    """Entità aggiunta o ricategorizzata dall'utente: vince su tutte."""
    return Entity(
        block.id, start, end, block.text[start:end], category,
        DetectionSource.MANUAL, Confidence.HIGH,
    )  # fmt: skip


def apply_overrides(
    entities: list[Entity], overrides: Sequence[ManualOverride], ir: DocumentIR
) -> list[Entity]:
    """Applica in ordine le correzioni dell'utente: aggiunte, rimozioni, cambi di categoria."""
    blocks = {b.id: b for b in ir.blocks}
    result = list(entities)
    for o in overrides:
        block = blocks.get(o.block_id)
        if block is None or not 0 <= o.start < o.end <= len(block.text):
            continue  # correzione di un documento diverso: ignorata
        text = block.text[o.start : o.end]
        key = normalize_key(text)
        if o.scope == "all":

            def hit(e: Entity, key: str = key) -> bool:
                """Dice se l'entità ha lo stesso testo della correzione."""
                return normalize_key(e.text) == key
        else:

            def hit(e: Entity, o: ManualOverride = o) -> bool:
                """Dice se l'entità si sovrappone all'occorrenza corretta."""
                return e.block_id == o.block_id and e.start < o.end and o.start < e.end

        match o.action:
            case "remove":
                result = [e for e in result if not hit(e)]
            case "recategorize" if o.category is not None:
                changed = [
                    manual(blocks[e.block_id], e.start, e.end, o.category) for e in result if hit(e)
                ]
                result = [e for e in result if not hit(e)] + changed
            case "add" if o.category is not None:
                if o.scope == "all":
                    result += [
                        manual(b, pos, pos + len(text), o.category)
                        for b in ir.blocks
                        for pos in occurrences(b.text, text, whole_word=True, case_sensitive=False)
                    ]
                else:
                    result.append(manual(block, o.start, o.end, o.category))
    return result
