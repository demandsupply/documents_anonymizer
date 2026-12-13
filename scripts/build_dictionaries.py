"""Costruisce resources/dictionaries/ dai file sorgente in _raw/ (solo sviluppo).

Uso: python scripts/build_dictionaries.py [--raw CARTELLA] [--out CARTELLA]
"""

from __future__ import annotations

import argparse
import csv
import io
import re
import tarfile
import zipfile
from collections import Counter, defaultdict
from collections.abc import Iterable
from pathlib import Path

import openpyxl

from anonimizzatore.core.models import Gender
from anonimizzatore.core.textutils import CasePattern, apply_case, normalize_key

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "resources" / "dictionaries"
DEFAULT_RAW = DEFAULT_OUT / "_raw"

MIN_COMMON_FREQ = 5  # occorrenze minime in minuscolo perché una parola sia "comune"
MIN_IT_SURNAME_FREQ = 2  # scarta i cognomi presenti una sola volta a Firenze
EN_SURNAME_LIMIT = 30_000  # cognomi USA più frequenti
MIN_ONS_TOTAL = 30  # nascite totali 1996-2025 per tenere un nome britannico
GENDER_MAJORITY = 0.8  # quota minima di un sesso per assegnare il genere
MANUAL_AMBIGUOUS = (
    "Rosa Bianco Bianca Fiore Marino Serena Sole Paris May Will Mark Bill Rose Grace Hope "
    "Brown Green White Young King".split()
)
_NAME_OK = re.compile(r"^[^\W\d_]+(?:[ '\-][^\W\d_]+)*$")


def title(name: str) -> str:
    """Normalizza un nome: spazi singoli e iniziali maiuscole (DE LUCA -> De Luca)."""
    return apply_case(" ".join(name.split()), CasePattern.TITLE)


def valid_name(name: str) -> bool:
    """Dice se la stringa è un nome plausibile: lettere, spazi, apostrofi, trattini."""
    return len(name) >= 2 and bool(_NAME_OK.match(name))


def valid_place(name: str) -> bool:
    """Dice se la stringa è un nome di città utile: almeno 3 caratteri, niente cifre né sigle."""
    return len(name) >= 3 and not any(c.isdigit() for c in name) and not name.isupper()


def decode(data: bytes) -> str:
    """Decodifica in UTF-8 (anche con BOM) o, in alternativa, in cp1252."""
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252")


def csv_rows(data: bytes, delimiter: str) -> list[dict[str, str]]:
    """Legge un CSV con intestazione e restituisce le righe come dizionari."""
    return list(csv.DictReader(io.StringIO(decode(data)), delimiter=delimiter))


def to_int(value: object) -> int:
    """Converte un conteggio in intero; i valori mancanti o oscurati ([x]) valgono 0."""
    try:
        return int(str(value).strip())
    except ValueError:
        return 0


def resolve_gender(counts: Counter[str], tags: set[str]) -> Gender:
    """Genere dai conteggi (maggioranza dell'80%) se ci sono, altrimenti dalle sole etichette."""
    m, f = counts["m"], counts["f"]
    if m + f:
        if m >= GENDER_MAJORITY * (m + f):
            return Gender.MALE
        if f >= GENDER_MAJORITY * (m + f):
            return Gender.FEMALE
        return Gender.UNKNOWN
    if tags == {"m"}:
        return Gender.MALE
    if tags == {"f"}:
        return Gender.FEMALE
    return Gender.UNKNOWN


class NameStats:
    """Raccoglie, per ogni nome, i conteggi per sesso e le etichette di genere senza conteggio."""

    def __init__(self) -> None:
        """Crea statistiche vuote."""
        self.display: dict[str, str] = {}
        self.counts: defaultdict[str, Counter[str]] = defaultdict(Counter)
        self.tags: defaultdict[str, set[str]] = defaultdict(set)

    def add(self, name: str, gender: str, count: int = 0) -> None:
        """Registra un nome con il genere ("m", "f", "u") e, se noto, il numero di persone."""
        name = title(name)
        if not valid_name(name):
            return
        key = normalize_key(name)
        self.display.setdefault(key, name)
        if count:
            self.counts[key][gender] += count
        else:
            self.tags[key].add(gender)

    def resolve(self) -> dict[str, Gender]:
        """Restituisce ogni nome con il genere prevalente, o U se incerto."""
        return {n: resolve_gender(self.counts[k], self.tags[k]) for k, n in self.display.items()}


def read_istat(raw: Path) -> tuple[list[tuple[str, str, str]], dict[str, str]]:
    """Comuni (nome, sigla, codice catastale) e province (nome -> sigla) dal file ISTAT."""
    sheet = openpyxl.load_workbook(raw / "istat_comuni.xlsx", read_only=True).worksheets[0]
    rows = sheet.iter_rows(values_only=True)
    col = {" ".join(str(h or "").split()): i for i, h in enumerate(next(rows))}
    i_it, i_other = col["Denominazione in italiano"], col["Denominazione altra lingua"]
    i_sigla, i_code = col["Sigla automobilistica"], col["Codice Catastale del Comune"]
    i_prov = next(i for h, i in col.items() if h.startswith("Denominazione dell'Unità territ"))
    comuni: list[tuple[str, str, str]] = []
    provinces: dict[str, str] = {}
    for row in rows:
        if not row[i_code]:
            continue
        sigla, code = str(row[i_sigla]).strip(), str(row[i_code]).strip()
        for name in (row[i_it], row[i_other]):
            for part in str(name or "").split("/"):  # es. "Bolzano/Bozen"
                if part.strip():
                    comuni.append((part.strip(), sigla, code))
        for part in str(row[i_prov]).split("/"):
            provinces.setdefault(part.strip(), sigla)
    return comuni, provinces


def read_geonames(raw: Path) -> set[str]:
    """Città estere sopra i 15.000 abitanti, con i loro nomi italiani e inglesi."""
    names: dict[str, set[str]] = {}
    with zipfile.ZipFile(raw / "geonames_cities15000.zip") as z, z.open("cities15000.txt") as f:
        for line in io.TextIOWrapper(f, encoding="utf-8"):
            c = line.rstrip("\n").split("\t")
            if c[8] != "IT":  # i comuni italiani vengono da ISTAT
                names[c[0]] = {c[1], c[2]}
    with (
        zipfile.ZipFile(raw / "geonames_alternateNamesV2.zip") as z,
        z.open("alternateNamesV2.txt") as f,
    ):
        for line in io.TextIOWrapper(f, encoding="utf-8"):
            c = line.rstrip("\n").split("\t")
            # lingua it/en, escluse forme colloquiali (c[6]) e storiche (c[7])
            if c[1] in names and c[2] in ("it", "en") and c[6] != "1" and c[7] != "1":
                names[c[1]].add(c[3])
    return {n for group in names.values() for n in group if valid_place(n)}


def read_leipzig(path: Path) -> set[str]:
    """Parole che compaiono in minuscolo almeno MIN_COMMON_FREQ volte nel corpus Leipzig."""
    words: set[str] = set()
    with tarfile.open(path) as tar:
        member = next(m for m in tar.getmembers() if m.name.endswith("-words.txt"))
        with io.TextIOWrapper(tar.extractfile(member), encoding="utf-8") as f:
            for line in f:
                parts = line.rstrip("\n").split("\t")  # id, parola, frequenza
                word_ok = len(parts) >= 3 and parts[1].isalpha() and parts[1].islower()
                if word_ok and to_int(parts[2]) >= MIN_COMMON_FREQ:
                    words.add(parts[1])
    return words


def read_it_surnames(raw: Path) -> list[str]:
    """Cognomi dei residenti a Firenze presenti almeno MIN_IT_SURNAME_FREQ volte."""
    with zipfile.ZipFile(raw / "firenze_cognomi_2013.zip") as z:
        member = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        rows = csv_rows(z.read(member), ",")
    return [
        title(r["cognome"])
        for r in rows
        if to_int(r["frequenza"]) >= MIN_IT_SURNAME_FREQ and valid_name(title(r["cognome"]))
    ]


def read_en_surnames(raw: Path) -> list[str]:
    """I cognomi più frequenti del censimento USA 2010."""
    with zipfile.ZipFile(raw / "census_2010_surnames.zip") as z:
        rows = csv_rows(z.read("Names_2010Census.csv"), ",")
    rows = sorted(
        (r for r in rows if r["name"] != "ALL OTHER NAMES"), key=lambda r: to_int(r["rank"])
    )
    return [title(r["name"]) for r in rows[:EN_SURNAME_LIMIT] if valid_name(r["name"])]


def read_it_first_names(raw: Path) -> dict[str, Gender]:
    """Nomi italiani: conteggi ufficiali dei Comuni, più le etichette di genere di Wikidata."""
    stats = NameStats()
    for r in csv_rows((raw / "reggioemilia_nomi_storico.csv").read_bytes(), ","):
        stats.add(r["NOME"], r["SESSO"].lower(), to_int(r["DIFFUSIONE"]))
    for r in csv_rows((raw / "vicenza_nomi_2024.csv").read_bytes(), ";"):
        stats.add(r["NOME"], r["SESSO"].lower(), to_int(r["OCCORRENZE"]))
    for path in sorted(raw.glob("vallesavio_nomi_*.csv")):
        # i nomi delle colonne cambiano tra gli anni: si leggono per posizione
        rows = list(csv.reader(io.StringIO(decode(path.read_bytes())), delimiter=";"))
        for row in rows[1:]:
            if len(row) >= 4:
                if row[0].strip():
                    stats.add(row[0], "m", to_int(row[1]))
                if row[2].strip():
                    stats.add(row[2], "f", to_int(row[3]))
    for r in csv_rows((raw / "wikidata_it_given_names.csv").read_bytes(), ","):
        stats.add(r["label"], r["gender"])
    return stats.resolve()


def read_en_first_names(raw: Path) -> dict[str, Gender]:
    """Nomi inglesi: conteggi ONS (Inghilterra e Galles) più gli elenchi del censimento USA 1990."""
    stats = NameStats()
    book = openpyxl.load_workbook(raw / "ons_babynames_1996_2025.xlsx", read_only=True)
    for sheet, gender in (("Table_1", "f"), ("Table_2", "m")):
        rows = book[sheet].iter_rows(values_only=True)
        header = next(r for r in rows if r and r[0] == "Name")
        counts = [i for i, h in enumerate(header) if str(h).endswith("Count")]
        for row in rows:
            total = sum(to_int(row[i]) for i in counts)
            if row[0] and total >= MIN_ONS_TOTAL:
                stats.add(str(row[0]), gender, total)
    census = (("m", "census_1990_male_first.txt"), ("f", "census_1990_female_first.txt"))
    for gender, name in census:
        for line in (raw / name).read_text(encoding="ascii").splitlines():
            if line.split():
                stats.add(line.split()[0], gender)  # colonne: nome, %, % cumulata, rango
    return stats.resolve()


def ambiguous_names(candidates: Iterable[str], common_words: set[str]) -> set[str]:
    """Nomi propri che sono anche parole comuni (Rosa, Bianco, May), più l'elenco manuale."""
    return {c for c in candidates if normalize_key(c) in common_words} | set(MANUAL_AMBIGUOUS)


def write_lines(path: Path, lines: Iterable[str]) -> int:
    """Scrive righe UTF-8 senza duplicati, in ordine alfabetico, e ne restituisce il numero."""
    unique = sorted(set(lines), key=lambda s: (normalize_key(s), s))
    path.write_text("".join(f"{line}\n" for line in unique), encoding="utf-8", newline="\n")
    return len(unique)


def build(raw: Path, out: Path) -> dict[str, int]:
    """Genera tutti i dizionari e restituisce il numero di voci per file."""
    out.mkdir(parents=True, exist_ok=True)
    comuni, provinces = read_istat(raw)
    cities = read_geonames(raw)
    common = {
        "it": read_leipzig(raw / "leipzig_ita_news_2023_100K.tar.gz"),
        "en": read_leipzig(raw / "leipzig_eng_news_2023_100K.tar.gz"),
    }
    first = {"it": read_it_first_names(raw), "en": read_en_first_names(raw)}
    surnames = {"it": read_it_surnames(raw), "en": read_en_surnames(raw)}
    files: dict[str, Iterable[str]] = {}
    for lang in ("it", "en"):
        files[f"{lang}_first_names.tsv"] = (f"{n}\t{g}" for n, g in first[lang].items())
        files[f"{lang}_surnames.txt"] = surnames[lang]
        files[f"{lang}_common_words.txt"] = common[lang]
    files["it_comuni.tsv"] = ("\t".join(c) for c in comuni)
    files["it_provinces.tsv"] = (f"{n}\t{s}" for n, s in provinces.items())
    files["world_cities.txt"] = cities
    candidates = [
        *first["it"],
        *first["en"],
        *surnames["it"],
        *surnames["en"],
        *(c[0] for c in comuni),
        *cities,
    ]
    files["ambiguous_names.txt"] = ambiguous_names(candidates, common["it"] | common["en"])
    return {name: write_lines(out / name, lines) for name, lines in files.items()}


def main() -> None:
    """Legge gli argomenti, costruisce i dizionari e stampa i conteggi."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=DEFAULT_RAW)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    for name, n in build(args.raw, args.out).items():
        print(f"{name:28} {n:>8}")


if __name__ == "__main__":
    main()
