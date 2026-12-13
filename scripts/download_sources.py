"""Scarica i file sorgente dei dizionari in resources/dictionaries/_raw/ (solo sviluppo).

È l'unico modulo del progetto che usa la rete: non fa parte dell'app né dell'exe.
Uso: python scripts/download_sources.py [--force]
"""

import argparse
import urllib.parse
import urllib.request
from pathlib import Path

RAW = Path(__file__).resolve().parents[1] / "resources" / "dictionaries" / "_raw"
GEONAMES = "https://download.geonames.org/export/dump/"
LEIPZIG = "https://downloads.wortschatz-leipzig.de/corpora/"
CENSUS = "https://www2.census.gov/topics/genealogy/"
SAVIO = "https://servizisit.unionevallesavio.it/geonextservices/gnsvcopendata/csv/1/"
ONS = (
    "https://www.ons.gov.uk/file?uri=/peoplepopulationandcommunity/birthsdeathsandmarriages/"
    "livebirths/datasets/babynamesinenglandandwalesfrom1996/1996to2025/babynames1996to2025.xlsx"
)
ISTAT = "https://www.istat.it/storage/codici-unita-amministrative/Elenco-comuni-italiani.xlsx"
FIRENZE = "https://data.comune.fi.it/datastore/download.php?id=6069&type=1&format=csv"
REGGIO_EMILIA = (
    "https://opendata.comune.re.it/dataset/d4f17b44-9820-4ec9-8995-3c9f67b72d3c/resource/"
    "76affc9d-aa1f-4a18-8522-22c4850fe65b/download/diffusionenomistorico.csv"
)
VICENZA = (
    "https://dati.veneto.it/SpodCkanApi/api/2/rest/dataset/6733452b-878e-4bf5-9593-42a6bc5d0e53.csv"
)
VALLE_SAVIO_YEARS = (2015, 2016, 2017, 2018, 2022, 2023, 2024, 2025)
SOURCES: dict[str, str] = {
    "istat_comuni.xlsx": ISTAT,
    "geonames_cities15000.zip": GEONAMES + "cities15000.zip",
    "geonames_alternateNamesV2.zip": GEONAMES + "alternateNamesV2.zip",
    "leipzig_ita_news_2023_100K.tar.gz": LEIPZIG + "ita_news_2023_100K.tar.gz",
    "leipzig_eng_news_2023_100K.tar.gz": LEIPZIG + "eng_news_2023_100K.tar.gz",
    "firenze_cognomi_2013.zip": FIRENZE,
    "census_2010_surnames.zip": CENSUS + "2010surnames/names.zip",
    "census_1990_male_first.txt": CENSUS + "1990surnames/dist.male.first",
    "census_1990_female_first.txt": CENSUS + "1990surnames/dist.female.first",
    "ons_babynames_1996_2025.xlsx": ONS,
    "reggioemilia_nomi_storico.csv": REGGIO_EMILIA,
    "vicenza_nomi_2024.csv": VICENZA,
    # 2019-2021 non pubblicati con questo nome sul portale
    **{f"vallesavio_nomi_{y}.csv": f"{SAVIO}OD_NOMI_NATI_{y}" for y in VALLE_SAVIO_YEARS},
}
# Nomi propri di lingua italiana con genere (maschile, femminile, unisex).
WIKIDATA_QUERY = """
PREFIX wd: <http://www.wikidata.org/entity/>
PREFIX wdt: <http://www.wikidata.org/prop/direct/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT ?label ?gender WHERE {
  VALUES (?cls ?gender) { (wd:Q12308941 "m") (wd:Q11879590 "f") (wd:Q3409032 "u") }
  ?item wdt:P31 ?cls; wdt:P407 wd:Q652 .
  OPTIONAL { ?item wdt:P1705 ?native }
  OPTIONAL { ?item rdfs:label ?it FILTER(LANG(?it) = "it") }
  OPTIONAL { ?item rdfs:label ?mul FILTER(LANG(?mul) = "mul") }
  BIND(STR(COALESCE(?native, ?it, ?mul)) AS ?label)
}"""
# QLever (Università di Friburgo): mirror pubblico di Wikidata, più stabile del servizio
# ufficiale query.wikidata.org, che limita le richieste e va spesso in errore 500.
WIKIDATA = "https://qlever.dev/api/wikidata?query=" + urllib.parse.quote(WIKIDATA_QUERY)
HEADERS = {"User-Agent": "anonimizzatore-dictionary-builder/0.1"}


def fetch(url: str, dest: Path) -> None:
    """Scarica un URL in un file, passando da un file temporaneo."""
    headers = dict(HEADERS)
    if url == WIKIDATA:
        headers["Accept"] = "text/csv"  # formato della risposta SPARQL
    request = urllib.request.Request(url, headers=headers)
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(request, timeout=300) as response, tmp.open("wb") as out:
        while chunk := response.read(1 << 20):
            out.write(chunk)
    tmp.replace(dest)


def main() -> None:
    """Scarica i sorgenti mancanti (o tutti, con --force) e il risultato della query Wikidata."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="riscarica anche i file presenti")
    args = parser.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    for name, url in {**SOURCES, "wikidata_it_given_names.csv": WIKIDATA}.items():
        dest = RAW / name
        if dest.exists() and not args.force:
            continue
        print(f"scarico {name}...", flush=True)
        fetch(url, dest)


if __name__ == "__main__":
    main()
