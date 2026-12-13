import pytest

from anonimizzatore.core.detection.engine import DetectionContext
from anonimizzatore.core.language import Language
from anonimizzatore.core.models import BlockKind, TextBlock
from anonimizzatore.core.options import AnonymizationOptions, DateOrder
from anonimizzatore.core.resources import get_resources


@pytest.fixture(scope="session")
def resources():
    return get_resources()


@pytest.fixture
def detect(resources):
    """Esegue un riconoscitore su un testo; restituisce le entità e il contesto."""

    def _detect(recognizer, text, language=Language.IT, date_order=DateOrder.AUTO):
        options = AnonymizationOptions(set(), date_order=date_order)
        ctx = DetectionContext.create(language, options, resources)
        entities = recognizer.find(TextBlock("b1", text, BlockKind.BODY, ""), ctx)
        for e in entities:
            assert text[e.start : e.end] == e.text
        return entities, ctx

    return _detect


@pytest.fixture
def texts(detect):
    """Restituisce solo i testi riconosciuti."""

    def _texts(recognizer, text, language=Language.IT, date_order=DateOrder.AUTO):
        return [e.text for e in detect(recognizer, text, language, date_order)[0]]

    return _texts


@pytest.fixture
def analyze(resources):
    """Esegue l'analisi completa su un documento fatto di blocchi di testo."""

    def _analyze(*texts, language=Language.IT, overrides=(), blocks=None, **option_args):
        from pathlib import Path

        from anonimizzatore.core.categories import ALL_PERSONAL_DATA
        from anonimizzatore.core.detection.engine import detect
        from anonimizzatore.core.models import DocumentIR, FileFormat

        if blocks is None:
            blocks = [TextBlock(f"b{i}", t, BlockKind.BODY, "") for i, t in enumerate(texts)]
        option_args.setdefault("categories", set(ALL_PERSONAL_DATA))
        options = AnonymizationOptions(**option_args)
        ir = DocumentIR(Path("doc.txt"), FileFormat.TXT, language, blocks)
        return detect(ir, options, resources, overrides)

    return _analyze


@pytest.fixture
def found(analyze):
    """Analisi completa: coppie (testo, categoria) delle entità trovate."""

    def _found(*texts, **kwargs):
        return [(e.text, str(e.category)) for e in analyze(*texts, **kwargs).entities]

    return _found
