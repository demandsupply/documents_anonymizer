import pytest

from anonimizzatore.core.categories import Category
from anonimizzatore.core.detection.custom_terms import CustomTermRecognizer, occurrences
from anonimizzatore.core.detection.engine import is_header_cell
from anonimizzatore.core.detection.overlap import resolve
from anonimizzatore.core.language import Language
from anonimizzatore.core.models import (
    BlockKind,
    ColumnRef,
    Confidence,
    DetectionSource,
    Entity,
    ManualOverride,
    TextBlock,
)
from anonimizzatore.core.options import ColumnRule, CustomTerm

IT, EN = Language.IT, Language.EN
P = Category.PERSON

# --- casi obbligatori del piano ---


def test_rosa_flower_vs_person(found):
    assert found("La rosa è un fiore. Rosa è un bel nome.") == []
    assert found("Ho incontrato Rosa Bianchi.") == [("Rosa Bianchi", "persona")]


def test_bra_sentence_start_vs_context(found):
    assert found("Bra in inglese significa reggiseno.") == []
    assert ("Bra", "luogo") in found("Mario è nato a Bra.")


def test_propagation_of_surname(analyze):
    result = analyze("Mario Rossi ha firmato.", "Il sig. Rossi conferma. Poi rossi tramonti.")
    persons = [(e.block_id, e.text) for e in result.entities if e.category is P]
    assert persons == [("b0", "Mario Rossi"), ("b1", "Rossi")]


def test_propagation_variants(found):
    text = "Mario Rossi è qui. M. Rossi, ROSSI e Rossi Mario sono la stessa persona; Mario anche."
    persons = [t for t, c in found(text) if c == "persona"]
    assert persons == ["Mario Rossi", "M. Rossi", "ROSSI", "Rossi Mario", "Mario"]


def test_ambiguous_first_name_not_propagated(found):
    persons = [t for t, c in found("Rosa Bianchi è arrivata. La rosa e Rosa.") if c == "persona"]
    assert persons == ["Rosa Bianchi"]


def test_uppercase_inverse_name(found):
    assert found("ROSSI MARIO") == [("ROSSI MARIO", "persona")]


def test_company_and_short_name(found):
    result = found("Rossi Impianti S.r.l. fattura. Rossi Impianti paga.")
    assert result == [("Rossi Impianti S.r.l.", "azienda"), ("Rossi Impianti", "azienda")]


def test_custom_term(analyze):
    terms = [CustomTerm("Valerio", Category.PERSON)]
    result = analyze("Valerio ha detto a VALERIO di non chiamare Valeriomania.", custom_terms=terms)
    assert [(e.text, e.source) for e in result.entities] == [
        ("Valerio", DetectionSource.CUSTOM_TERM),
        ("VALERIO", DetectionSource.CUSTOM_TERM),
    ]


def test_exclusion_of_milano(found):
    text = "Vivo a Milano e lavoro a Torino. 20121 Milano (MI)."
    assert found(text, exclusions=["milano"]) == [("Torino", "luogo"), ("20121", "cap")]


# --- termini personalizzati ---


def test_custom_term_options():
    text = "Acme, ACME e acmeland"
    assert list(occurrences(text, "acme", whole_word=True, case_sensitive=False)) == [0, 6]
    assert list(occurrences(text, "acme", whole_word=False, case_sensitive=False)) == [0, 6, 13]
    assert list(occurrences(text, "ACME", whole_word=True, case_sensitive=True)) == [6]


def test_custom_term_default_category():
    rec = CustomTermRecognizer([CustomTerm("Progetto Fenice"), CustomTerm("  ")])
    block = TextBlock("b", "Il Progetto Fenice parte.", BlockKind.BODY, "")
    [e] = rec.find(block)
    assert (e.text, e.category, e.confidence) == (
        "Progetto Fenice",
        Category.CUSTOM,
        Confidence.HIGH,
    )


# --- regole di colonna ---


def _sheet():
    col = ColumnRef("Foglio1", "B", "Cliente")
    other = ColumnRef("Foglio1", "C", "Note")
    blocks = [
        TextBlock("xlsx:Foglio1!B1", "Cliente", BlockKind.SHEET_CELL, "B1", column=col),
        TextBlock("xlsx:Foglio1!B2", " Zorblat Quenby ", BlockKind.SHEET_CELL, "B2", column=col),
        TextBlock("xlsx:Foglio1!B3", "", BlockKind.SHEET_CELL, "B3", column=col),
        TextBlock("xlsx:Foglio1!C2", "Zorblat Quenby", BlockKind.SHEET_CELL, "C2", column=other),
    ]
    return col, blocks


def test_column_rule(analyze):
    col, blocks = _sheet()
    result = analyze(blocks=blocks, column_rules=[ColumnRule(col, P)])
    by_block = {e.block_id: (e.text, e.source) for e in result.entities}
    assert by_block["xlsx:Foglio1!B2"] == ("Zorblat Quenby", DetectionSource.COLUMN)
    assert "xlsx:Foglio1!B1" not in by_block  # intestazione
    # la colonna fa scoprire il nome anche altrove, per propagazione
    assert by_block["xlsx:Foglio1!C2"] == ("Zorblat Quenby", DetectionSource.PROPAGATION)


def test_header_cell_ids():
    def block(block_id):
        return TextBlock(block_id, "x", BlockKind.SHEET_CELL, "")

    assert is_header_cell(block("xlsx:Foglio 1!AB1"))
    assert is_header_cell(block("csv:r1c3"))
    assert not is_header_cell(block("xlsx:Foglio1!B12"))
    assert not is_header_cell(block("csv:r12c1"))


# --- correzioni manuali ---


def test_override_remove_occurrence_and_all(analyze):
    texts = ("Vivo a Torino.", "Torino è bella.")
    one = analyze(*texts, overrides=[ManualOverride("remove", "occurrence", "b0", 7, 13)])
    assert [e.block_id for e in one.entities] == ["b1"]
    every = analyze(*texts, overrides=[ManualOverride("remove", "all", "b0", 7, 13)])
    assert every.entities == []


def test_override_add_and_recategorize(analyze):
    overrides = [
        ManualOverride("add", "all", "b0", 0, 7, Category.COMPANY),
        ManualOverride("recategorize", "occurrence", "b1", 7, 13, Category.PERSON),
    ]
    result = analyze("Fenicex lavora.", "Vivo a Torino con Fenicex.", overrides=overrides)
    got = [(e.block_id, e.text, e.category, e.source) for e in result.entities]
    assert got == [
        ("b0", "Fenicex", Category.COMPANY, DetectionSource.MANUAL),
        ("b1", "Torino", Category.PERSON, DetectionSource.MANUAL),
        ("b1", "Fenicex", Category.COMPANY, DetectionSource.MANUAL),
    ]


def test_override_outside_document_is_ignored(analyze):
    bad = [ManualOverride("add", "occurrence", "b9", 0, 3, P)]
    assert analyze("testo", overrides=bad).entities == []


# --- sovrapposizioni ---


def _e(start, end, category, source=DetectionSource.PATTERN, conf=Confidence.MEDIUM):
    return Entity("b", start, end, "x" * (end - start), category, source, conf)


@pytest.mark.parametrize(
    ("a", "b"),
    [
        (_e(0, 5, P, DetectionSource.MANUAL), _e(0, 9, P, conf=Confidence.HIGH)),
        (_e(0, 5, P, DetectionSource.CUSTOM_TERM), _e(0, 9, P, DetectionSource.COLUMN)),
        (_e(0, 5, P, DetectionSource.COLUMN), _e(0, 9, P, conf=Confidence.HIGH)),
        (_e(0, 5, P, conf=Confidence.HIGH), _e(2, 9, P)),
        (_e(0, 9, Category.PLACE), _e(0, 5, P)),
        (_e(0, 5, Category.ADDRESS), _e(0, 5, Category.COMPANY)),
        (_e(0, 5, Category.COMPANY), _e(0, 5, P)),
        (_e(0, 5, P), _e(0, 5, Category.PLACE)),
        (_e(0, 5, Category.PLACE), _e(0, 5, Category.DATE)),
        (_e(0, 5, Category.IBAN), _e(0, 5, Category.ADDRESS)),
    ],
)
def test_overlap_winner(a, b):
    assert resolve([b, a]) == [a]
    assert resolve([a, b]) == [a]


def test_overlap_keeps_disjoint_and_other_blocks():
    x, y = _e(0, 3, P), _e(4, 8, P)
    z = Entity("c", 0, 3, "xxx", P, DetectionSource.PATTERN, Confidence.LOW)
    assert resolve([y, z, x]) == [x, y, z]


# --- filtro finale ---


def test_filter_categories_and_low_confidence(found):
    text = "Ieri Giulia ha pagato € 50 a Torino."
    assert found(text, categories={Category.AMOUNT}) == [("€ 50", "importo")]
    assert ("Giulia", "persona") in found(text)
    assert ("Giulia", "persona") not in found(text, include_low_confidence=False)


def test_custom_terms_always_active(found):
    terms = [CustomTerm("Fenicex")]
    assert found("Il Fenicex.", categories=set(), custom_terms=terms) == [
        ("Fenicex", "termine_personalizzato")
    ]


def test_parsed_values_follow_kept_entities(analyze):
    result = analyze("Pagati € 1.200 il 15/03/2025.", categories={Category.DATE})
    [entity] = result.entities
    assert list(result.parsed) == [entity]


def test_english_document(found):
    result = found("Dear Mr. Brown, Acme Widgets Ltd. moved to 10 Downing Street.", language=EN)
    assert result == [
        ("Brown", "persona"),
        ("Acme Widgets Ltd.", "azienda"),
        ("10 Downing Street", "indirizzo"),
    ]
