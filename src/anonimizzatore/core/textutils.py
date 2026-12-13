"""Utilità di testo: chiavi di normalizzazione, maiuscole, tokenizzazione, inizio frase."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from enum import StrEnum

APOSTROPHES = "'’ʼ"
_APOS_TO_ASCII = str.maketrans({"’": "'", "ʼ": "'"})
_WS = re.compile(r"\s+")
_LETTERS = re.compile(r"[^\W\d_]+")
# Sequenze alfanumeriche unite da trattini o apostrofi interni: Rossi-Bianchi, O'Brien, dell'Acqua
_TOKEN = re.compile(r"[^\W_]+(?:[-'’ʼ][^\W_]+)*")
ITALIAN_ELISIONS = frozenset(
    "l d un dell dall nell sull all coll quest quell bell sant nessun c s m t v n".split()
)
ABBREVIATIONS = frozenset(
    "sig sigg dott avv ing arch prof geom rag mr mrs ms dr st spett egr gent on sen cav comm "
    "mons n nr art pag tel cfr es vs".split()
)
_SENTENCE_END = ".!?…:"
_OPENERS = "\"'«“‘([{-–—•*·>"


def normalize_key(s: str, *, strip_accents: bool = False) -> str:
    """Chiave di coerenza: NFC, apostrofi ASCII, spazi compressi, minuscole (casefold)."""
    s = unicodedata.normalize("NFC", s).translate(_APOS_TO_ASCII)
    s = _WS.sub(" ", s).strip().casefold()
    if strip_accents:
        decomposed = unicodedata.normalize("NFD", s)
        s = unicodedata.normalize(
            "NFC", "".join(c for c in decomposed if not unicodedata.combining(c))
        )
    return s


class CasePattern(StrEnum):
    """Schema delle maiuscole di una stringa."""

    UPPER = "upper"
    LOWER = "lower"
    TITLE = "title"
    MIXED = "mixed"


def case_pattern(s: str) -> CasePattern:
    """Classifica le maiuscole di una stringa (ROSSI, rossi, Rossi o miste)."""
    letters = [c for c in s if c.isalpha()]
    if not letters:
        return CasePattern.MIXED
    if all(c.islower() for c in letters):
        return CasePattern.LOWER
    if len(letters) > 1 and all(c.isupper() for c in letters):
        return CasePattern.UPPER
    segments = _LETTERS.findall(s)
    if all(seg[0].isupper() and (len(seg) == 1 or seg[1:].islower()) for seg in segments):
        return CasePattern.TITLE
    return CasePattern.MIXED


def apply_case(s: str, pattern: CasePattern) -> str:
    """Riscrive la stringa con le maiuscole indicate; MIXED la lascia invariata."""
    match pattern:
        case CasePattern.UPPER:
            return s.upper()
        case CasePattern.LOWER:
            return s.lower()
        case CasePattern.TITLE:
            return _LETTERS.sub(lambda m: m.group()[0].upper() + m.group()[1:].lower(), s)
        case _:
            return s


def is_capitalized(token: str) -> bool:
    """Dice se la prima lettera del token è maiuscola."""
    return next((c.isupper() for c in token if c.isalpha()), False)


def is_word_boundary(text: str, pos: int) -> bool:
    """Dice se pos non cade tra due lettere o cifre."""
    if pos <= 0 or pos >= len(text):
        return True
    return not (text[pos - 1].isalnum() and text[pos].isalnum())


def has_word_boundaries(text: str, start: int, end: int) -> bool:
    """Dice se l'intervallo start..end inizia e finisce su un confine di parola."""
    return is_word_boundary(text, start) and is_word_boundary(text, end)


@dataclass(frozen=True, slots=True)
class Token:
    """Parola del testo con i suoi offset."""

    start: int
    end: int
    text: str


def _first_apostrophe(word: str) -> int:
    """Restituisce l'indice del primo apostrofo nella parola, o -1."""
    return next((i for i, c in enumerate(word) if c in APOSTROPHES), -1)


def tokenize(text: str) -> list[Token]:
    """Divide il testo in parole con offset, separando elisioni e genitivi (dell'|Acqua)."""
    tokens: list[Token] = []
    for match in _TOKEN.finditer(text):
        start, word = match.start(), match.group()
        # elisioni italiane: dell'Acqua -> dell' + Acqua (O'Brien resta intero)
        while (i := _first_apostrophe(word)) > 0 and word[:i].casefold() in ITALIAN_ELISIONS:
            tokens.append(Token(start, start + i + 1, word[: i + 1]))
            start, word = start + i + 1, word[i + 1 :]
        end = start + len(word)
        # genitivo inglese: John's -> John + 's
        if len(word) > 2 and word[-2] in APOSTROPHES and word[-1] in "sS":
            tokens.append(Token(start, end - 2, word[:-2]))
            tokens.append(Token(end - 2, end, word[-2:]))
        else:
            tokens.append(Token(start, end, word))
    return tokens


def is_sentence_start(text: str, pos: int) -> bool:
    """Dice se pos inizia una frase o una riga, dove la maiuscola non dà informazioni."""
    i = pos - 1
    while i >= 0 and (text[i] in " \t " or text[i] in _OPENERS):
        i -= 1
    if i < 0 or text[i] in "\r\n":
        return True
    if text[i] not in _SENTENCE_END:
        return False
    if text[i] == ".":
        j = i
        while j > 0 and (text[j - 1].isalpha() or text[j - 1] == "."):
            j -= 1
        before = text[j:i]
        # iniziali (M. Rossi), sigle (S.p.A.) e titoli (Sig. Rossi) non chiudono la frase
        if len(before) == 1 or "." in before or before.casefold() in ABBREVIATIONS:
            return False
    return True
