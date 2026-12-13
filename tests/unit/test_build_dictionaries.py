import importlib.util
from collections import Counter
from pathlib import Path

import pytest

from anonimizzatore.core.models import Gender

_PATH = Path(__file__).resolve().parents[2] / "scripts" / "build_dictionaries.py"
_spec = importlib.util.spec_from_file_location("build_dictionaries", _PATH)
bd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bd)


@pytest.mark.parametrize(
    ("counts", "tags", "expected"),
    [
        ({"m": 90, "f": 10}, set(), Gender.MALE),
        ({"m": 10, "f": 90}, {"m"}, Gender.FEMALE),  # i conteggi prevalgono sulle etichette
        ({"m": 60, "f": 40}, set(), Gender.UNKNOWN),
        ({}, {"m"}, Gender.MALE),
        ({}, {"f"}, Gender.FEMALE),
        ({}, {"m", "f"}, Gender.UNKNOWN),
        ({}, {"u"}, Gender.UNKNOWN),
    ],
)
def test_resolve_gender(counts, tags, expected):
    assert bd.resolve_gender(Counter(counts), tags) is expected


def test_name_stats_merges_variants():
    stats = bd.NameStats()
    stats.add("MARIA", "f", 100)
    stats.add("Maria", "m")
    stats.add("x1", "m")
    assert stats.resolve() == {"Maria": Gender.FEMALE}


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("DE LUCA", "De Luca"), ("D'AMICO", "D'Amico"), ("  mario   rossi ", "Mario Rossi")],
)
def test_title(raw, expected):
    assert bd.title(raw) == expected


def test_valid_name_and_place():
    assert bd.valid_name("Dell'Acqua")
    assert bd.valid_name("Anna-Maria")
    assert not bd.valid_name("A")
    assert not bd.valid_name("R2D2")
    assert bd.valid_place("Londra")
    assert not bd.valid_place("NYC")
    assert not bd.valid_place("Zone 5")


def test_to_int():
    assert bd.to_int("12") == 12
    assert bd.to_int(7) == 7
    assert bd.to_int("[x]") == 0
    assert bd.to_int(None) == 0


def test_ambiguous_names():
    found = bd.ambiguous_names(["Rosa", "Mario", "Costa"], {"rosa", "costa"})
    assert {"Rosa", "Costa"} <= found
    assert "Mario" not in found
    assert "May" in found  # elenco manuale


def test_write_lines(tmp_path):
    path = tmp_path / "x.txt"
    assert bd.write_lines(path, ["b", "a", "b"]) == 2
    assert path.read_bytes() == b"a\nb\n"
