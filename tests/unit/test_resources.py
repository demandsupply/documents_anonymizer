import time
import tracemalloc

import pytest

from anonimizzatore.core.language import Language
from anonimizzatore.core.models import Gender
from anonimizzatore.core.resources import Resources, get_resources

IT, EN = Language.IT, Language.EN


@pytest.fixture(scope="module")
def res():
    return Resources.load()


def test_load_time():
    # misura separata dalla memoria: tracemalloc rallenta molto l'esecuzione
    start = time.perf_counter()
    Resources.load()
    elapsed = time.perf_counter() - start
    print(f"\nCaricamento dizionari: {elapsed:.2f} s")
    assert elapsed < 1.5


def test_load_memory():
    tracemalloc.start()
    res = Resources.load()
    current, _ = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    del res
    # memoria allocata da Python; gli automi di pyahocorasick (in C) non sono inclusi
    print(f"\nMemoria dizionari (Python): {current / 2**20:.0f} MB")
    assert current < 150 * 2**20


def test_first_names(res):
    assert res.first_names[IT]["mario"] is Gender.MALE
    assert res.first_names[IT]["maria"] is Gender.FEMALE
    assert "andrea" in res.first_names[IT]
    assert res.first_names[EN]["james"] is Gender.MALE
    assert res.first_names[EN]["emily"] is Gender.FEMALE


def test_surnames(res):
    assert "rossi" in res.surnames[IT]
    assert "de luca" in res.surnames[IT]
    assert "smith" in res.surnames[EN]


def test_comuni(res):
    milano = res.comuni_info["milano"]
    assert [(c.province, c.cadastral_code) for c in milano] == [("MI", "F205")]
    text = "nato a Reggio nell'Emilia, residente a San Giovanni in Persiceto e a Bra"
    names = [text[s:e] for s, e, _ in res.comuni.iter_matches(text)]
    assert "Reggio nell'Emilia" in names
    assert "San Giovanni in Persiceto" in names
    assert "Bra" in names


def test_provinces_and_codes(res):
    assert "MI" in res.province_codes
    assert "Milano" in res.provinces
    assert "A074" in res.belfiore_codes


def test_world_cities(res):
    assert "London" in res.world_cities
    assert "Londra" in res.world_cities
    assert "Parigi" in res.world_cities


def test_common_words_and_ambiguous(res):
    assert "rosa" in res.common_words[IT]
    assert "mario" not in res.common_words[IT]
    assert "will" in res.common_words[EN]
    assert {"rosa", "may", "bianco"} <= res.ambiguous
    assert "mario" not in res.ambiguous


def test_get_resources_is_singleton():
    assert get_resources() is get_resources()
