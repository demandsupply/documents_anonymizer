"""Caricamento dei dizionari, una sola volta per processo e in modo sicuro tra thread."""

from __future__ import annotations

import sys
import threading
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from anonimizzatore.core.detection.trie import Automaton, fold_key
from anonimizzatore.core.language import Language
from anonimizzatore.core.models import Gender
from anonimizzatore.core.textutils import normalize_key


def resources_dir() -> Path:
    """Restituisce la cartella resources/, sia in sviluppo sia nell'exe di PyInstaller."""
    bundle = getattr(sys, "_MEIPASS", None)
    if bundle:
        return Path(bundle) / "resources"
    return Path(__file__).resolve().parents[3] / "resources"


def _rows(path: Path) -> Iterator[list[str]]:
    """Restituisce le righe non vuote di un file UTF-8, divise sulle tabulazioni."""
    with path.open(encoding="utf-8") as f:
        for line in f:
            if line := line.rstrip("\n"):
                yield line.split("\t")


@dataclass(frozen=True, slots=True)
class Comune:
    """Comune italiano con sigla della provincia e codice catastale."""

    name: str
    province: str
    cadastral_code: str


@dataclass(slots=True)
class Resources:
    """Dizionari in memoria. Chiavi di nomi e parole normalizzate con normalize_key."""

    first_names: dict[Language, dict[str, Gender]]
    surnames: dict[Language, frozenset[str]]
    comuni: Automaton
    comuni_info: dict[str, list[Comune]]  # chiave fold_key -> comuni omonimi
    provinces: Automaton
    province_codes: frozenset[str]  # sigle: "MI", "RM"…
    world_cities: Automaton
    common_words: dict[Language, frozenset[str]]
    ambiguous: frozenset[str]
    belfiore_codes: tuple[str, ...]

    @classmethod
    def load(cls, base: Path | None = None) -> Resources:
        """Legge tutti i dizionari dalla cartella resources/ indicata (o da quella predefinita)."""
        d = (base or resources_dir()) / "dictionaries"
        first_names: dict[Language, dict[str, Gender]] = {}
        surnames: dict[Language, frozenset[str]] = {}
        common: dict[Language, frozenset[str]] = {}
        for lang in Language:
            first_names[lang] = {
                normalize_key(n): Gender(g) for n, g in _rows(d / f"{lang}_first_names.tsv")
            }
            surnames[lang] = frozenset(
                normalize_key(r[0]) for r in _rows(d / f"{lang}_surnames.txt")
            )
            common[lang] = frozenset(r[0] for r in _rows(d / f"{lang}_common_words.txt"))
        comuni_info: defaultdict[str, list[Comune]] = defaultdict(list)
        for name, sigla, code in _rows(d / "it_comuni.tsv"):
            comuni_info[fold_key(name)].append(Comune(name, sigla, code))
        provinces = list(_rows(d / "it_provinces.tsv"))
        codes = {c.cadastral_code for group in comuni_info.values() for c in group}
        return cls(
            first_names=first_names,
            surnames=surnames,
            comuni=Automaton(comuni_info),
            comuni_info=dict(comuni_info),
            provinces=Automaton(name for name, _ in provinces),
            province_codes=frozenset(sigla for _, sigla in provinces),
            world_cities=Automaton(r[0] for r in _rows(d / "world_cities.txt")),
            common_words=common,
            ambiguous=frozenset(normalize_key(r[0]) for r in _rows(d / "ambiguous_names.txt")),
            belfiore_codes=tuple(sorted(codes)),
        )


_lock = threading.Lock()
_instance: Resources | None = None


def get_resources() -> Resources:
    """Restituisce i dizionari, caricandoli al primo uso."""
    global _instance
    if _instance is None:
        with _lock:
            if _instance is None:
                _instance = Resources.load()
    return _instance
