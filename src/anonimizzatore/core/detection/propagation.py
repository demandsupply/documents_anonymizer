"""Propagazione: le altre forme di persone e aziende già trovate, in tutto il documento."""

from __future__ import annotations

from typing import TYPE_CHECKING

from anonimizzatore.core.categories import Category
from anonimizzatore.core.detection.companies import legal_form_start
from anonimizzatore.core.detection.engine import make_entity
from anonimizzatore.core.detection.persons import Lexicon, is_particle
from anonimizzatore.core.detection.trie import Automaton, fold_key
from anonimizzatore.core.models import Confidence, DetectionSource
from anonimizzatore.core.textutils import tokenize

if TYPE_CHECKING:
    from collections.abc import Sequence

    from anonimizzatore.core.detection.engine import DetectionContext
    from anonimizzatore.core.models import DocumentIR, Entity


class _Variants:
    """Forme da cercare, ognuna con categoria, confidenza e obbligo di iniziale maiuscola."""

    def __init__(self) -> None:
        """Parte da un insieme vuoto."""
        self.items: dict[str, tuple[Category, Confidence, bool]] = {}

    def add(self, form: str, category: Category, confidence: Confidence, capital: bool) -> None:
        """Aggiunge una forma; se già presente tiene la confidenza più alta."""
        key = fold_key(form)
        if not key:
            return
        old = self.items.get(key)
        if old is None or confidence > old[1]:
            self.items[key] = (category, confidence, capital)
        elif old[1] == confidence and not capital:
            self.items[key] = (old[0], old[1], False)


def split_person(text: str, lex: Lexicon) -> tuple[str, str]:
    """Divide un nome di persona in (nomi, cognome); una parte può essere vuota."""
    tokens = [t for t in tokenize(text) if len(t.text) > 1 or is_particle(t)]  # senza iniziali
    if not tokens:
        return "", ""
    if len(tokens) == 1:
        word = tokens[0].text
        alone_is_given = lex.is_first_name(word) and not lex.is_surname(word)
        return (word, "") if alone_is_given else ("", word)
    first_is_given = lex.is_first_name(tokens[0].text)
    if not first_is_given and lex.is_first_name(tokens[-1].text):  # Rossi Mario
        g = len(tokens) - 1
        while g > 1 and lex.is_first_name(tokens[g - 1].text) and not is_particle(tokens[g - 1]):
            g -= 1
        return text[tokens[g].start :], text[: tokens[g - 1].end]
    g = 1  # Mario [Maria] Rossi: almeno una parola resta al cognome
    while g < len(tokens) - 1 and lex.is_first_name(tokens[g].text) and not is_particle(tokens[g]):
        g += 1
    return text[: tokens[g - 1].end], text[tokens[g].start :]


def person_variants(entity: Entity, lex: Lexicon, out: _Variants) -> None:
    """Forma completa, cognome, nome non ambiguo, iniziale + cognome, cognome + nome."""
    conf, person = entity.confidence, Category.PERSON
    single = len(entity.text.split()) == 1  # "rossi" minuscolo è un colore
    out.add(entity.text, person, conf, capital=single)
    given, surname = split_person(entity.text, lex)
    if surname:
        out.add(surname, person, conf, capital=True)
    if given and not any(lex.is_ambiguous(w.text) for w in tokenize(given)):
        out.add(given, person, conf, capital=True)
    if given and surname:
        out.add(f"{given[0]}. {surname}", person, conf, capital=True)
        out.add(f"{given[0]}.{surname}", person, conf, capital=True)
        out.add(f"{surname} {given}", person, conf, capital=True)


def company_variants(entity: Entity, lex: Lexicon, out: _Variants) -> None:
    """Forma completa e nome senza forma giuridica, se non è una parola comune da sola."""
    single = len(entity.text.split()) == 1
    out.add(entity.text, Category.COMPANY, entity.confidence, capital=single)
    cut = legal_form_start(entity.text)
    if cut is None:
        return
    base = entity.text[:cut].strip()
    words = base.split()
    if len(words) >= 2 or (words and not lex.is_common(words[0])):
        out.add(base, Category.COMPANY, entity.confidence, capital=True)


def propagate(entities: Sequence[Entity], ir: DocumentIR, ctx: DetectionContext) -> list[Entity]:
    """Cerca nel documento le varianti di persone e aziende trovate; i luoghi non si propagano."""
    lex, variants = Lexicon(ctx), _Variants()
    for e in entities:
        if e.category is Category.PERSON:
            person_variants(e, lex, variants)
        elif e.category is Category.COMPANY:
            company_variants(e, lex, variants)
    if not variants.items:
        return []
    automaton = Automaton(variants.items)
    existing = {(e.block_id, e.start, e.end) for e in entities}
    found = []
    for block in ir.blocks:
        for start, end, key in automaton.iter_matches(block.text):
            category, confidence, capital = variants.items[key]
            if capital and not block.text[start].isupper():
                continue  # "rossi" minuscolo è un colore, non il cognome
            if (block.id, start, end) in existing:
                continue
            found.append(
                make_entity(block, start, end, category, DetectionSource.PROPAGATION, confidence)
            )
    return found
