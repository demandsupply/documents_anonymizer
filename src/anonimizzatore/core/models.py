"""Modello dati condiviso da riconoscimento, sostituzione, formati e interfaccia."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum, StrEnum
from pathlib import Path
from typing import Literal

from anonimizzatore.core.categories import Category
from anonimizzatore.core.language import Language


class UnsupportedFormatError(ValueError):
    """L'estensione del file non è tra i formati supportati."""


class FileFormat(StrEnum):
    """Formato di file supportato."""

    TXT = "txt"
    MD = "md"
    CSV = "csv"
    XLSX = "xlsx"
    DOCX = "docx"
    PDF = "pdf"

    @classmethod
    def from_path(cls, path: Path) -> FileFormat:
        """Restituisce il formato corrispondente all'estensione, o solleva un errore."""
        ext = path.suffix.lower().lstrip(".")
        try:
            return cls(ext)
        except ValueError:
            raise UnsupportedFormatError(f"Formato non supportato: .{ext}") from None


class BlockKind(StrEnum):
    """Parte del documento da cui proviene un blocco di testo."""

    BODY = "body"
    TABLE_CELL = "table_cell"
    HEADER = "header"
    FOOTER = "footer"
    FOOTNOTE = "footnote"
    ENDNOTE = "endnote"
    COMMENT = "comment"
    TEXTBOX = "textbox"
    REVISION_DELETED = "revision_deleted"
    SHEET_CELL = "sheet_cell"
    ANNOTATION = "annotation"
    TOC = "toc"
    METADATA = "metadata"


class CellType(StrEnum):
    """Tipo del contenuto di una cella di foglio di calcolo."""

    TEXT = "text"
    NUMBER = "number"
    DATE = "date"
    FORMULA = "formula"
    BOOL = "bool"
    EMPTY = "empty"


class Gender(StrEnum):
    """Genere di un nome proprio."""

    MALE = "m"
    FEMALE = "f"
    UNKNOWN = "u"


class Confidence(IntEnum):
    """Affidabilità di un riconoscimento."""

    LOW = 1
    MEDIUM = 2
    HIGH = 3


class DetectionSource(StrEnum):
    """Regola che ha prodotto un riconoscimento."""

    PATTERN = "pattern"
    CHECKSUM = "checksum"
    DICTIONARY = "dictionary"
    CONTEXT = "context"
    PROPAGATION = "propagation"
    CUSTOM_TERM = "custom_term"
    COLUMN = "column"
    MANUAL = "manual"


@dataclass(frozen=True, slots=True)
class ColumnRef:
    """Riferimento a una colonna di XLSX o CSV."""

    sheet: str  # "" per i CSV
    letter: str  # "B" (CSV: indice da 0 come stringa)
    header: str | None


@dataclass(slots=True)
class TextBlock:
    """Unità di testo logico estratta dal documento."""

    id: str  # stabile e univoco: "docx:word/document.xml:p:42", "xlsx:Foglio1!B3", "pdf:3:b7"
    text: str  # testo logico (\n ammesso)
    kind: BlockKind
    location: str  # etichetta leggibile per l'interfaccia: "Pagina 3", "Foglio1!B3"
    column: ColumnRef | None = None
    cell_type: CellType | None = None
    raw_value: object | None = None  # valore tipizzato della cella (float, datetime…)
    number_format: str | None = None  # formato della cella XLSX


@dataclass(slots=True)
class DocumentIR:
    """Rappresentazione intermedia del documento, indipendente dal formato."""

    path: Path
    format: FileFormat
    language: Language
    blocks: list[TextBlock]
    columns: list[ColumnRef] = field(default_factory=list)  # vuoto per i formati non tabellari
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class Entity:
    """Dato personale riconosciuto in un blocco di testo."""

    block_id: str
    start: int  # offset in TextBlock.text
    end: int
    text: str
    category: Category
    source: DetectionSource
    confidence: Confidence

    def __post_init__(self) -> None:
        """Rifiuta offset incoerenti, che porterebbero a sostituire il testo sbagliato."""
        if not 0 <= self.start < self.end or self.end - self.start != len(self.text):
            raise ValueError("Entity con offset non validi")  # mai includere il testo


@dataclass(frozen=True, slots=True)
class Replacement:
    """Valore finto che sostituisce un'entità."""

    entity: Entity
    new_text: str  # mai con \n, salvo distribuzione su più righe (PDF)


@dataclass(frozen=True, slots=True)
class ManualOverride:
    """Correzione manuale dell'utente nel diff."""

    action: Literal["add", "remove", "recategorize"]
    scope: Literal["occurrence", "all"]
    block_id: str
    start: int
    end: int
    category: Category | None = None
