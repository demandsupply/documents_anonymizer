# Fonti e licenze dei dizionari

I file di questa cartella sono generati da `scripts/build_dictionaries.py` a partire dai sorgenti
scaricati con `scripts/download_sources.py` in `_raw/` (cartella esclusa da git).
Data di download di tutti i sorgenti: **13/12/2026**.

Per rigenerarli:

```
python scripts/download_sources.py
python scripts/build_dictionaries.py
```

## File generati

| File | Voci | Fonti | Trasformazioni |
|---|---:|---|---|
| `it_comuni.tsv` | 8.015 | ISTAT | nome<TAB>sigla provincia<TAB>codice catastale; i comuni bilingui (es. Bolzano/Bozen) hanno una riga per ogni nome |
| `it_provinces.tsv` | 112 | ISTAT | nome dell'unità territoriale sovracomunale<TAB>sigla |
| `world_cities.txt` | 40.870 | GeoNames | città fuori dall'Italia con più di 15.000 abitanti: nome locale, nome ASCII e nomi italiani e inglesi (es. Londra, Monaco di Baviera); esclusi nomi storici, colloquiali, con cifre o in sole maiuscole |
| `it_first_names.tsv` | 5.773 | Comuni di Reggio Emilia e Vicenza, Unione Valle del Savio, Wikidata | nome<TAB>genere (m/f/u); genere dai conteggi ufficiali se un sesso supera l'80%, altrimenti dalle etichette di Wikidata; u se incerto |
| `en_first_names.tsv` | 17.747 | ONS, US Census Bureau 1990 | come sopra; nomi ONS con almeno 30 nascite nel periodo 1996-2025 |
| `it_surnames.txt` | 32.070 | Comune di Firenze | cognomi dei residenti presenti almeno 2 volte |
| `en_surnames.txt` | 30.000 | US Census Bureau 2010 | i 30.000 cognomi più frequenti |
| `it_common_words.txt` | 17.888 | Leipzig Corpora Collection (`ita_news_2023_100K`) | parole presenti **in minuscolo** almeno 5 volte (distingue "rosa" da "Mario") |
| `en_common_words.txt` | 13.517 | Leipzig Corpora Collection (`eng_news_2023_100K`) | come sopra |
| `ambiguous_names.txt` | 3.143 | derivato | nomi, cognomi, comuni e città che sono anche parole comuni, più un elenco manuale (Rosa, Bianco, Fiore, Paris, May, Will…) |

Tutti i nomi sono normalizzati con iniziali maiuscole (DE LUCA → De Luca), senza duplicati, in
ordine alfabetico, UTF-8 con fine riga LF.

## Sorgenti

| Fonte | URL | Licenza | Attribuzione richiesta |
|---|---|---|---|
| ISTAT, Elenco dei comuni italiani (aggiornato al 21/02/2026) | https://www.istat.it/it/archivio/6789 | CC BY 4.0 | "Fonte: ISTAT" |
| GeoNames, `cities15000` e `alternateNamesV2` | https://download.geonames.org/export/dump/ | CC BY 4.0 | "Dati GeoNames (www.geonames.org)" |
| Comune di Firenze, Cognomi residenti 2013 | https://opendata.comune.fi.it/page_dataset_show?id=cognomi-residenti | CC BY 4.0 | "Fonte: Comune di Firenze" |
| Comune di Reggio Emilia, Serie storica dei nomi dei residenti | https://opendata.comune.re.it | CC BY 4.0 | "Fonte: Comune di Reggio Emilia" |
| Comune di Vicenza, Nomi residenti per età e sesso 2024 | https://dati.veneto.it | CC BY 4.0 | "Fonte: Comune di Vicenza" |
| Unione dei Comuni Valle del Savio, Nomi attribuiti ai nati (2015-2018, 2022-2025) | https://dati.unionevallesavio.it | CC BY 4.0 | "Fonte: Unione dei Comuni Valle del Savio" |
| Wikidata, nomi propri di lingua italiana (via QLever, https://qlever.dev) | https://www.wikidata.org | CC0 | nessuna |
| ONS, Baby names in England and Wales 1996-2025 | https://www.ons.gov.uk/peoplepopulationandcommunity/birthsdeathsandmarriages/livebirths/datasets/babynamesinenglandandwalesfrom1996 | Open Government Licence v3.0 | "Contains public sector information licensed under the Open Government Licence v3.0" |
| US Census Bureau, Frequently Occurring Surnames 2010 | https://www.census.gov/topics/population/genealogy/data/2010_surnames.html | pubblico dominio | nessuna |
| US Census Bureau, 1990 Census name files | https://www.census.gov/topics/population/genealogy/data/1990_census/1990_census_namefiles.html | pubblico dominio | nessuna |
| Leipzig Corpora Collection, `ita_news_2023_100K`, `eng_news_2023_100K` | https://wortschatz.uni-leipzig.de/en/download | CC BY (corpora scaricabili; le query online sono invece CC BY-NC). Testo verificato il 13/12/2026: "The text corpora offered for download are made available under the Creative Commons licence CC BY." | D. Goldhahn, T. Eckart, U. Quasthoff: "Building Large Monolingual Dictionaries at the Leipzig Corpora Collection: From 100 to 200 Languages", LREC 2012 |

Le attribuzioni vanno riportate anche nel `README.md` e nella finestra *Aiuto → Informazioni*.
