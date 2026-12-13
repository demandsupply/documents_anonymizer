import dataclasses
from pathlib import Path

import pytest

from anonimizzatore.core.categories import Category
from anonimizzatore.core.language import Language
from anonimizzatore.core.models import (
    Confidence,
    DetectionSource,
    Entity,
    FileFormat,
    UnsupportedFormatError,
)
from anonimizzatore.core.options import (
    AnonymizationOptions,
    DateOrder,
    resolve_date_order,
)


def make_entity(start=0, end=5, text="Mario"):
    return Entity("b1", start, end, text, Category.PERSON, DetectionSource.PATTERN, Confidence.HIGH)


def test_file_format_from_path():
    assert FileFormat.from_path(Path("Contratto.DOCX")) is FileFormat.DOCX
    assert FileFormat.from_path(Path("note.md")) is FileFormat.MD


def test_file_format_unsupported():
    with pytest.raises(UnsupportedFormatError, match=r"\.odt"):
        FileFormat.from_path(Path("lettera.odt"))


def test_entity_valid():
    assert make_entity().text == "Mario"


@pytest.mark.parametrize(("start", "end"), [(-1, 4), (5, 5), (3, 2), (0, 4)])
def test_entity_invalid_offsets_without_leaking_text(start, end):
    with pytest.raises(ValueError) as exc:
        make_entity(start, end, "Mario")
    assert "Mario" not in str(exc.value)


def test_entity_is_frozen():
    with pytest.raises(dataclasses.FrozenInstanceError):
        make_entity().text = "Luigi"  # type: ignore[misc]


def test_resolve_date_order():
    assert resolve_date_order(DateOrder.AUTO, Language.IT) is DateOrder.DMY
    assert resolve_date_order(DateOrder.AUTO, Language.EN) is DateOrder.MDY
    assert resolve_date_order(DateOrder.DMY, Language.EN) is DateOrder.DMY


def test_options_defaults_not_shared():
    a = AnonymizationOptions(categories={Category.PERSON})
    b = AnonymizationOptions(categories={Category.PERSON})
    a.exclusions.append("Milano")
    assert b.exclusions == []


def test_active_categories_include_custom():
    options = AnonymizationOptions(categories={Category.DATE})
    assert options.active_categories() == {Category.DATE, Category.CUSTOM}
