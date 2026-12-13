# Piano d'implementazione — Anonimizzatore locale di documenti

> **Destinatario:** agente AI di sviluppo (es. Claude Code / OpenCode).
> **Documento di riferimento:** `anonimizzatore-locale-quadro.md` (requisiti, decisioni, rischi). In caso di conflitto vale questo piano; in caso di dubbio non coperto da nessuno dei due, **fermati e chiedi all'utente**.
> **Riferimento grafico:** bozza dell'interfaccia su https://claude.ai/artifact/HVoWSn7G5aDAZvX34ZDE6Y — pagine "Tema Moderno (predefinito)" e "Minimal definitivo". Le pagine "Tema Minimal" (sostituita da "Minimal definitivo") e "Windows 98" sono scartate: ignorarle.

---

## 0. Istruzioni per l'agente

1. Lavora **una fase alla volta**, nell'ordine indicato. Non iniziare una fase finché i **criteri di completamento** della precedente non sono soddisfatti e i test passano.
2. A fine fase: esegui `ruff check`, `ruff format --check`, `pytest`; fai un commit con messaggio `fase N: <titolo>`; scrivi all'utente un riepilogo di 3-5 righe (cosa è stato fatto, cosa resta, eventuali deviazioni dal piano).
3. **Privacy prima di tutto**, in ogni riga di codice:
   - nessuna chiamata di rete, in nessun modulo (niente `requests`, `urllib`, telemetria, controllo aggiornamenti);
   - **mai** scrivere nei log, nei messaggi d'errore o nei file temporanei il contenuto dei documenti o i valori riconosciuti. Nei log solo conteggi, categorie, nomi di file e posizioni (es. `blocco docx:p:42, categoria=persona`);
   - l'originale non viene mai modificato né sovrascritto.
4. **Lingua:** identificatori e nomi di file in **inglese**; **commenti e docstring in italiano** (ogni funzione e metodo ha una docstring di una riga che dice cosa fa); testi dell'interfaccia e messaggi all'utente in **italiano**; documentazione (`README.md`) in italiano.
5. Quando il piano dice **"verificare"** (es. nomi di parametri di una libreria), controlla la documentazione della versione installata prima di scrivere il codice: non assumere API a memoria.
6. Se una scelta del piano si rivela tecnicamente impraticabile, **non improvvisare un'alternativa importante**: descrivi il problema e proponi 1-2 opzioni all'utente.
7. Le sezioni marcate **[UTENTE]** sono attività che richiedono l'utente (documenti reali, prova su Windows, download): segnalale quando ci arrivi.

---

## 1. Scelte di dettaglio (confermate dall'utente)

Scelte non coperte dal brainstorming, definite durante la stesura del piano e **confermate dall'utente**. I riferimenti I1-I8 sono usati nelle fasi.

| # | Scelta | Dove incide |
|---|---|---|
| I1 | Le categorie sono in **tre gruppi**: *Stringhe* (persona, luogo, indirizzo, azienda, email, URL), *Numeri* (data, importo, quantità, percentuale), *Identificativi* (telefono, IBAN, codice fiscale, P.IVA, CAP, carta, IP). "Tutti i dati personali" = tutti e tre. | Fase 3, 11 |
| I2 | Il JSON dei valori fittizi viene consumato **dall'inizio per ogni documento** (ordine deterministico, nessun cursore persistente tra documenti). | Fase 5 |
| I3 | DOCX con "pulizia metadati" attiva (default): **commenti eliminati e revisioni accettate** (il testo cancellato sparisce). Con pulizia disattivata: commenti e testo delle revisioni vengono anonimizzati, gli autori sostituiti con "Autore". | Fase 8 |
| I4 | XLSX/CSV: la **riga d'intestazione è la riga 1** di ogni foglio (modificabile in una versione successiva). | Fase 6, 7 |
| I5 | XLSX: le celle numeriche **senza** formato data/valuta/percentuale non vengono anonimizzate automaticamente (spesso sono codici, anni, ID), salvo se la colonna è selezionata dall'utente. | Fase 7 |
| I6 | XLSX, modalità numeri **coerenti**: le formule restano; il valore in cache delle formule viene trasformato in base al formato della cella (data → spostata dello stesso offset, valuta → scalata dello stesso fattore, percentuale → invariata). Esatto per somme/medie/differenze, approssimato per formule non lineari: segnalato nel report. Modalità **fittizi**: le formule che dipendono da celle anonimizzate vengono sostituite dal valore (fittizio) e l'app avvisa. | Fase 7 |
| I7 | Un anno isolato ("nel 2023") **non** è una data da anonimizzare; regioni e nazioni non sono dati personali. | Fase 3, 4 |
| I8 | Ordine giorno/mese per date ambigue: automatico in base alla lingua del documento (IT → giorno/mese, EN → mese/giorno), modificabile nelle impostazioni. | Fase 3 |

---

## 2. Stack e dipendenze

| Componente | Scelta | Licenza | Note |
|---|---|---|---|
| Linguaggio | Python **3.14** | — | unica versione installata; tutte le dipendenze hanno ruote Windows per 3.14 |
| UI | **PySide6-Essentials** | LGPL | solo moduli QtCore, QtGui, QtWidgets (niente Addons/WebEngine) |
| PDF | **pymupdf-lite `>=2.2,<3`** | AGPL | PyMuPDF ufficiale Artifex senza dipendenze (il pacchetto `pymupdf` 2.x richiede `onnxruntime` e `pymupdf_layout`, cioè ML); si importa sempre come `import pymupdf`. Non installarlo insieme a `pymupdf`: scrivono la stessa cartella |
| XLSX (lettura) | **openpyxl** | MIT | solo lettura/classificazione; la scrittura avviene a livello XML |
| OOXML (scrittura) | **lxml** + `zipfile` | BSD | DOCX e XLSX modificati a livello XML per massima fedeltà |
| Validazione identificativi | **python-stdnum** | LGPL | codice fiscale, P.IVA, IBAN, Luhn |
| Telefoni | **phonenumbers** | Apache-2.0 | dati di formato, nessun modello ML |
| Ricerca dizionari | **pyahocorasick** | BSD | verificare ruota Windows per 3.12; fallback: trie in Python puro (`core/detection/trie.py`) |
| Valori di riserva | **Faker** | MIT | usato solo quando il JSON dei valori fittizi è esaurito |
| Test | pytest, pytest-qt | — | |
| Qualità | ruff | — | |
| Packaging | **PyInstaller** (onedir, windowed) | GPL con eccezione | |

**Vietato:** qualsiasi modello di AI/ML (spaCy, transformers, ONNX, GLiNER…), qualsiasi libreria di rete.

---

## 3. Struttura del repository

```
anonimizzatore/
├─ pyproject.toml
├─ README.md
├─ packaging/
│  ├─ anonimizzatore.spec
│  └─ build.ps1
├─ resources/
│  ├─ dictionaries/            # generati in fase 2
│  │  ├─ it_first_names.tsv    # nome<TAB>genere(m|f|u)
│  │  ├─ en_first_names.tsv
│  │  ├─ it_surnames.txt
│  │  ├─ en_surnames.txt
│  │  ├─ it_comuni.tsv         # nome<TAB>sigla_provincia<TAB>codice_catastale
│  │  ├─ it_provinces.tsv      # nome<TAB>sigla
│  │  ├─ world_cities.txt
│  │  ├─ it_common_words.txt   # parole comuni (per ambiguità)
│  │  ├─ en_common_words.txt
│  │  ├─ ambiguous_names.txt   # Rosa, Bianco, Fiore, Marino, Paris, May, Will…
│  │  └─ SOURCES.md            # fonti, licenze, data di download
│  ├─ fake_values.default.json
│  ├─ splash.png
│  └─ icon.ico
├─ scripts/
│  ├─ download_sources.py      # scarica i sorgenti dei dizionari in _raw/ (unico uso della rete, solo sviluppo)
│  ├─ build_dictionaries.py    # rigenera resources/dictionaries dai file sorgente
│  └─ make_fixtures.py         # genera i documenti di test
├─ src/anonimizzatore/
│  ├─ __main__.py
│  ├─ app.py                   # bootstrap, splash, guardia di rete
│  ├─ cli.py                   # CLI di sviluppo/debug
│  ├─ core/
│  │  ├─ categories.py
│  │  ├─ models.py
│  │  ├─ options.py
│  │  ├─ language.py
│  │  ├─ textutils.py
│  │  ├─ resources.py          # caricamento dizionari
│  │  ├─ detection/
│  │  │  ├─ engine.py
│  │  │  ├─ overlap.py
│  │  │  ├─ trie.py
│  │  │  ├─ identifiers.py     # email, telefono, IBAN, CF, P.IVA, CAP, carta, URL, IP
│  │  │  ├─ numbers.py         # importi, quantità, percentuali
│  │  │  ├─ dates.py
│  │  │  ├─ persons.py
│  │  │  ├─ places.py
│  │  │  ├─ addresses.py
│  │  │  ├─ companies.py
│  │  │  ├─ custom_terms.py
│  │  │  └─ propagation.py
│  │  ├─ replacement/
│  │  │  ├─ engine.py
│  │  │  ├─ pool.py
│  │  │  ├─ consistency.py
│  │  │  ├─ casing.py
│  │  │  ├─ numeric.py
│  │  │  └─ generators/
│  │  │     ├─ persons.py  places.py  companies.py
│  │  │     ├─ identifiers.py  contacts.py
│  │  ├─ formats/
│  │  │  ├─ base.py
│  │  │  ├─ registry.py
│  │  │  ├─ text_handler.py    # .txt, .md
│  │  │  ├─ csv_handler.py
│  │  │  ├─ ooxml/
│  │  │  │  ├─ package.py      # zip, parti, rels
│  │  │  │  ├─ runs.py         # mappatura testo logico ↔ nodi <t>
│  │  │  │  ├─ sweep.py        # sostituzione letterale in parti secondarie
│  │  │  │  └─ metadata.py
│  │  │  ├─ docx_handler.py
│  │  │  ├─ xlsx_handler.py
│  │  │  └─ pdf/
│  │  │     ├─ handler.py
│  │  │     ├─ fonts.py
│  │  │     └─ layout.py
│  │  ├─ preview.py
│  │  ├─ leakcheck.py
│  │  ├─ session.py
│  │  └─ storage.py
│  └─ ui/
│     ├─ main_window.py
│     ├─ workers.py
│     ├─ theme.py               # gestione temi
│     ├─ themes/
│     │  ├─ modern.qss
│     │  └─ minimal.qss
│     ├─ pages/
│     │  ├─ load_page.py  options_page.py  diff_page.py  save_page.py
│     ├─ widgets/
│     │  ├─ diff_view.py  code_pane.py  line_gutter.py
│     │  ├─ category_legend.py  column_selector.py  category_tree.py
│     └─ dialogs/
│        ├─ settings_dialog.py  lists_dialog.py  presets_dialog.py
└─ tests/
   ├─ unit/  formats/  e2e/  ui/
   └─ fixtures/                # generati da scripts/make_fixtures.py (+ cartella real/ ignorata da git)
```

`tests/fixtures/real/` è in `.gitignore`: conterrà i documenti reali dell'utente e non deve mai finire nel repository.

---

## 4. Contratti principali (da rispettare)

### 4.1 Categorie — `core/categories.py`

```python
class Category(StrEnum):
    PERSON = "persona"; PLACE = "luogo"; ADDRESS = "indirizzo"; COMPANY = "azienda"
    EMAIL = "email"; URL = "url"
    DATE = "data"; AMOUNT = "importo"; QUANTITY = "quantita"; PERCENT = "percentuale"
    PHONE = "telefono"; IBAN = "iban"; TAX_CODE = "codice_fiscale"; VAT = "partita_iva"
    POSTAL_CODE = "cap"; CARD = "carta"; IP = "ip"
    CUSTOM = "termine_personalizzato"

class CategoryGroup(StrEnum):
    STRINGS = "stringhe"; NUMBERS = "numeri"; IDENTIFIERS = "identificativi"

GROUPS: dict[CategoryGroup, frozenset[Category]]   # vedi ipotesi I1
LABELS_IT: dict[Category, str]                      # "Persone", "Luoghi", …
COLORS: dict[Category, str]                         # colore esadecimale per il diff
```

### 4.2 Modello dati — `core/models.py`

```python
class FileFormat(StrEnum): TXT, MD, CSV, XLSX, DOCX, PDF
class BlockKind(StrEnum): BODY, TABLE_CELL, HEADER, FOOTER, FOOTNOTE, ENDNOTE,
                          COMMENT, TEXTBOX, REVISION_DELETED, SHEET_CELL, ANNOTATION, TOC, METADATA
class CellType(StrEnum): TEXT, NUMBER, DATE, FORMULA, BOOL, EMPTY
class Confidence(IntEnum): LOW = 1; MEDIUM = 2; HIGH = 3
class DetectionSource(StrEnum): PATTERN, CHECKSUM, DICTIONARY, CONTEXT, PROPAGATION,
                                CUSTOM_TERM, COLUMN, MANUAL

@dataclass(frozen=True, slots=True)
class ColumnRef:
    sheet: str            # "" per CSV
    letter: str           # "B" (CSV: indice 0-based come stringa)
    header: str | None

@dataclass(slots=True)
class TextBlock:
    id: str               # stabile e univoco: "docx:word/document.xml:p:42", "xlsx:Foglio1!B3", "pdf:3:b7"
    text: str             # testo logico (\n ammesso)
    kind: BlockKind
    location: str         # etichetta leggibile per UI: "Pagina 3", "Foglio1!B3", "Intestazione"
    column: ColumnRef | None = None
    cell_type: CellType | None = None
    raw_value: object | None = None    # valore tipizzato della cella (float, datetime…)
    number_format: str | None = None   # formato della cella XLSX

@dataclass(slots=True)
class DocumentIR:
    path: Path
    format: FileFormat
    language: Language                 # "it" | "en"
    blocks: list[TextBlock]
    columns: list[ColumnRef]           # vuoto per formati non tabellari
    warnings: list[str]                # es. "Il documento contiene immagini: il loro contenuto non viene analizzato"

@dataclass(frozen=True, slots=True)
class Entity:
    block_id: str
    start: int; end: int               # offset nel TextBlock.text
    text: str
    category: Category
    source: DetectionSource
    confidence: Confidence

@dataclass(frozen=True, slots=True)
class Replacement:
    entity: Entity
    new_text: str                      # mai contenente \n, salvo distribuzione su più righe (PDF)

@dataclass(frozen=True, slots=True)
class ManualOverride:
    action: Literal["add", "remove", "recategorize"]
    scope: Literal["occurrence", "all"]
    block_id: str; start: int; end: int
    category: Category | None = None
```

### 4.3 Opzioni — `core/options.py`

```python
class NumericMode(StrEnum): COHERENT = "coerenti"; FICTITIOUS = "fittizi"
class DateOrder(StrEnum): AUTO, DMY, MDY

@dataclass
class CustomTerm:
    term: str; category: Category = Category.CUSTOM
    whole_word: bool = True; case_sensitive: bool = False

@dataclass
class ColumnRule:
    column: ColumnRef
    category: Category                 # categoria assegnata all'intera colonna

@dataclass
class AnonymizationOptions:
    categories: set[Category]
    numeric_mode: NumericMode = NumericMode.COHERENT
    custom_terms: list[CustomTerm] = field(default_factory=list)      # del documento + lista personale
    exclusions: list[str] = field(default_factory=list)               # mai anonimizzare
    column_rules: list[ColumnRule] = field(default_factory=list)
    include_low_confidence: bool = True
    date_order: DateOrder = DateOrder.AUTO
    clean_metadata: bool = True
    seed: int | None = None            # None → generato e fissato dalla sessione
```

### 4.4 Gestori di formato — `formats/base.py`

```python
class LoadedDocument(Protocol):
    ir: DocumentIR
    def save(self, replacements: Mapping[str, Sequence[Replacement]],
             out_path: Path, options: AnonymizationOptions) -> SaveReport: ...

class FormatHandler(Protocol):
    extensions: tuple[str, ...]
    def open(self, path: Path) -> LoadedDocument: ...
    def extract_for_leak_check(self, path: Path) -> Iterable[tuple[str, str]]:
        """(posizione leggibile, testo) per OGNI parte del file, metadati inclusi."""

@dataclass
class SaveReport:
    out_path: Path
    warnings: list[str]                # es. "3 sostituzioni nel PDF compresse oltre il 25%"
    stats: dict[Category, int]
```

`LoadedDocument` conserva lo stato interno (alberi XML, documento PyMuPDF…) tra `open` e `save`. `save` scrive **sempre su un file nuovo**.

### 4.5 Rilevamento — `detection/engine.py`

```python
class Recognizer(Protocol):
    name: str
    categories: frozenset[Category]
    def find(self, block: TextBlock, ctx: DetectionContext) -> list[Entity]: ...

@dataclass
class DetectionContext:
    language: Language
    options: AnonymizationOptions
    resources: Resources               # dizionari caricati una volta all'avvio
    date_order: DateOrder              # risolto (DMY o MDY)

def detect(ir: DocumentIR, options: AnonymizationOptions, resources: Resources,
           overrides: Sequence[ManualOverride] = ()) -> list[Entity]:
    """1) riconoscitori su ogni blocco; 2) regole di colonna; 3) propagazione;
    4) termini personalizzati; 5) esclusioni; 6) override manuali;
    7) risoluzione sovrapposizioni; 8) filtro categorie/confidenza."""
```

### 4.6 Sostituzione — `replacement/engine.py`

```python
class Replacer:
    def __init__(self, pool: FakePool, options: AnonymizationOptions,
                 language: Language, document_text_index: DocumentTextIndex, seed: int): ...
    def build(self, entities: Sequence[Entity]) -> dict[str, list[Replacement]]:
        """Deterministico dato il seed. Usa e aggiorna la ConsistencyMap interna:
        richiamato più volte nella stessa sessione, i valori già assegnati non cambiano."""
    @property
    def warnings(self) -> list[str]: ...   # es. "Nomi del JSON esauriti: generati 4 valori"
```

### 4.7 Sessione — `core/session.py`

```python
class Session:
    def __init__(self, path: Path, storage: Storage, resources: Resources): ...
    ir: DocumentIR
    def analyze(self, options: AnonymizationOptions) -> AnalysisResult: ...
    def add_override(self, o: ManualOverride) -> AnalysisResult: ...
    def undo_override(self) -> AnalysisResult: ...
    def save(self, out_path: Path | None = None, *, force: bool = False) -> SaveResult: ...
    def close(self) -> None:          # cancella i temporanei

@dataclass
class AnalysisResult:
    entities: list[Entity]
    replacements: dict[str, list[Replacement]]
    preview: Preview
    stats: dict[Category, int]
    warnings: list[str]

@dataclass
class SaveResult:
    status: Literal["saved", "leaks_found"]
    out_path: Path | None
    leaks: list[Leak]                  # se non vuoto e force=False, il file NON è stato salvato
    report: SaveReport | None
```

---

## 5. Fasi

Per ogni fase: **Obiettivo → Attività → File → Test → Criteri di completamento.**

---

### Fase 0 — Setup del progetto

**Attività**
1. Creare il repository con la struttura della sezione 3, `pyproject.toml` (src layout, dipendenze della sezione 2 con versioni minime fissate), `.gitignore` (inclusi `tests/fixtures/real/`, `dist/`, `build/`).
2. Configurare ruff (line length 100) e pytest.
3. `app.py` minimale: apre una finestra vuota "Anonimizzatore". `__main__.py` chiama `app.main()`.
4. **Guardia di rete** in `app.py`, attivata prima di qualsiasi altro import applicativo: sostituisce `socket.socket` e `socket.create_connection` con funzioni che sollevano `NetworkDisabledError`.
5. Logging: file in `%LOCALAPPDATA%\AnonimizzatoreLocale\logs\app.log`, rotazione 1 MB × 3, livello INFO. Un `logging.Filter` tronca qualsiasi messaggio oltre 300 caratteri (difesa in profondità contro la registrazione accidentale di contenuti).

**Test**
- `test_network_guard.py`: con la guardia attiva, `socket.create_connection(("example.com", 80))` solleva `NetworkDisabledError`.

**Completamento:** `python -m anonimizzatore` apre la finestra; `pytest` e `ruff` passano.

---

### Fase 1 — Modello dati, utilità di testo, lingua

**Attività**
1. Implementare `categories.py`, `models.py`, `options.py` come da sezione 4.
2. `textutils.py`:
   - `normalize_key(s) -> str`: casefold, spazi multipli → uno, rimozione accenti opzionale, usato come chiave di coerenza;
   - `case_pattern(s) -> CasePattern` (`UPPER`, `LOWER`, `TITLE`, `MIXED`) e `apply_case(s, pattern)`;
   - `is_capitalized(token)`, `word_boundaries(text)`, `tokenize(text) -> list[Token(start, end, text)]` (unicode-aware, apostrofi italiani gestiti: `dell'Acqua` → `dell'` + `Acqua`);
   - `is_sentence_start(text, pos)`.
3. `language.py`: `detect_language(texts: Iterable[str]) -> Language` contando le parole funzionali italiane e inglesi (liste incluse nel modulo, ~100 parole ciascuna). Default `it` in caso di parità o testo vuoto.

**Test:** casi di `apply_case`, tokenizzazione con apostrofi e trattini, rilevamento lingua su 6 testi (3 it, 3 en, uno misto).

**Completamento:** test verdi, copertura dei moduli > 90%.

---

### Fase 2 — Dizionari: ricerca, preparazione, caricamento

**Obiettivo:** avere i dizionari in `resources/dictionaries/` con fonti e licenze documentate.

**Attività**
1. **Ricerca fonti** (se non hai accesso a internet: prepara l'elenco delle fonti candidate e chiedi all'utente di scaricare i file **[UTENTE]**). Requisiti: licenza compatibile con uso personale e redistribuzione nell'exe; preferire dati ufficiali o open data.
   - comuni e province italiane con codice catastale: elenco ufficiale ISTAT;
   - nomi propri italiani e inglesi **con genere**;
   - cognomi italiani e inglesi (i più frequenti; obiettivo ≥ 10.000 italiani, ≥ 10.000 inglesi);
   - città del mondo (es. GeoNames `cities15000`, CC-BY: verificare);
   - liste di parole comuni italiane e inglesi (frequenze), per riconoscere i nomi ambigui.
2. `scripts/build_dictionaries.py`: legge i file sorgente da una cartella indicata, normalizza (UTF-8, una voce per riga, deduplica, ordina) e scrive i file della sezione 3. Genera `ambiguous_names.txt` = intersezione tra (nomi ∪ cognomi ∪ comuni) e parole comuni, più una lista manuale iniziale (`Rosa, Bianco, Bianca, Fiore, Marino, Serena, Sole, Paris, May, Will, Mark, Bill, Rose, Grace, Hope, Brown, Green, White, Young, King…`).
3. `SOURCES.md`: per ogni file, fonte, URL, licenza, data di download, trasformazioni applicate.
4. `core/resources.py`: classe `Resources` caricata una volta (lazy, thread-safe) con:
   - `first_names: dict[Language, dict[str, Gender]]`, `surnames: dict[Language, set[str]]` (chiavi normalizzate);
   - `comuni`, `provinces`, `world_cities` come automi di ricerca (`trie.py`: wrapper su pyahocorasick con fallback in Python puro, stessa interfaccia `iter_matches(text) -> Iterable[(start, end, key)]`);
   - `common_words: dict[Language, set[str]]`, `ambiguous: set[str]`;
   - `belfiore_codes: list[str]` (per generare codici fiscali).

**Test:** caricamento di tutti i file; tempo di caricamento < 1,5 s e RAM aggiuntiva < 150 MB (misurare con `tracemalloc`, registrare il valore nel README); ricerca di comuni composti ("Reggio nell'Emilia", "San Giovanni in Persiceto").

**Completamento:** dizionari presenti e documentati; `Resources` testata. **[UTENTE]** conferma delle fonti scelte.

---

### Fase 3 — Riconoscitori a pattern (identificativi e numeri)

**Regole comuni:** ogni riconoscitore restituisce `Entity` con offset esatti; confini di parola rispettati; nessuna dipendenza dall'ordine di chiamata.

**Attività — `identifiers.py`**

| Categoria | Riconoscimento | Validazione | Confidenza |
|---|---|---|---|
| Email | regex RFC-pragmatica | — | HIGH |
| URL | `https?://…` e `www.…` fino a spazio/parentesi chiusa finale | — | HIGH |
| IP | IPv4 con ottetti 0-255; IPv6 base | — | HIGH |
| Telefono | `phonenumbers.PhoneNumberMatcher` con regioni IT, GB, US, leniency VALID; inoltre numeri italiani senza prefisso (cellulari `3xx`, fissi `0x`) | `phonenumbers.is_valid_number` | HIGH |
| IBAN | regex paese + 2 cifre + BBAN con spazi opzionali a gruppi di 4 | `stdnum.iban.is_valid` | HIGH |
| Codice fiscale | 16 caratteri con lettere di omocodia ammesse | `stdnum.it.codicefiscale.is_valid` | HIGH |
| P.IVA | 11 cifre, opz. prefisso `IT` | `stdnum.it.iva.is_valid` **e** (prefisso `IT` **o** parola di contesto entro 30 caratteri: `P.IVA`, `P. IVA`, `partita iva`, `VAT`, `C.F./P.IVA`) | HIGH |
| CAP | 5 cifre | solo con contesto: preceduto da `CAP`, oppure seguito da un comune (entro 2 token), oppure dentro un indirizzo riconosciuto | MEDIUM |
| Carta | 13-19 cifre con spazi/trattini | Luhn + prefisso IIN noto (4, 51-55, 2221-2720, 34/37, 6011/65) | HIGH |

**Attività — `dates.py`**
- Formati numerici: `d/m/yyyy`, `d-m-yyyy`, `d.m.yyyy`, `yyyy-mm-dd`, anni a 2 cifre; testuali IT (`15 marzo 2025`, `15 mar. 2025`, `lunedì 15 marzo 2025`, `1° marzo 2025`), EN (`March 15, 2025`, `15 March 2025`, `Mar 15 2025`, `15th March 2025`).
- Validazione con `datetime.date` (scartare 31/02).
- Ordine giorno/mese: se un campo > 12 decide; altrimenti `ctx.date_order`.
- Restituire, oltre all'`Entity`, un `ParsedDate(date, pattern)` dove `pattern` descrive il formato (separatore, zero padding, anno a 2/4 cifre, nome del mese e lingua, presenza del giorno della settimana) per poterlo riprodurre identico in fase 5. Conservare i dati analizzati in una mappa `entity → parsed` interna al rilevamento (`detection.engine.ParsedValues`).
- Anno isolato: ignorato (ipotesi I7).

**Attività — `numbers.py`**
- **Importi:** simbolo o codice valuta prima o dopo (`€`, `EUR`, `euro`, `$`, `USD`, `£`, `GBP`), formati `1.234,56` / `1,234.56` / `1234,56` / `1 234,56` (anche spazio non separabile), moltiplicatori testuali (`mila`, `milioni`, `miliardi`, `k`, `thousand`, `million`, `billion`) inclusi nello span. Determinare il separatore decimale dal formato e dalla lingua. Restituire `ParsedNumber(value: Decimal, pattern)`.
- **Quantità:** numero seguito da unità di una lista configurabile (`kg, g, t, l, ml, m, km, m², mq, m2, pz, pezzi, unità, ore, h, giorni, mesi, anni, persone, dipendenti, units, pcs, hours, days, months, years, employees`).
- **Percentuali:** numero + `%` o `per cento` / `percent`.
- Numeri senza unità né valuta: **non** riconosciuti (troppi falsi positivi), salvo regole di colonna.

**Test (`tests/unit/test_identifiers.py`, `test_dates.py`, `test_numbers.py`):** per ogni categoria almeno 8 positivi e 8 negativi realistici in italiano e inglese. Negativi obbligatori: numero di 11 cifre senza contesto (non P.IVA), `31/02/2025`, CAP senza contesto, numero di protocollo, anno isolato, versione software `1.2.3`.

**Completamento:** test verdi.

---

### Fase 4 — Riconoscitori di stringhe, propagazione, risoluzione

**`persons.py`** (in ordine di confidenza)
1. **Titolo + nomi** (HIGH): `Sig.`, `Sig.ra`, `Sigg.`, `Dott.`, `Dott.ssa`, `Avv.`, `Ing.`, `Arch.`, `Prof.`, `Prof.ssa`, `Geom.`, `Rag.`, `Mr`, `Mrs`, `Ms`, `Dr`, `Miss`, `Sir` (+ punto opzionale) seguiti da 1-3 token maiuscoli. Il titolo **non** fa parte dello span.
2. **Nome + cognome** (MEDIUM): token nel dizionario nomi + token maiuscolo successivo (cognome nel dizionario, oppure non presente tra le parole comuni). Anche ordine inverso `Rossi Mario` (frequente nei documenti amministrativi). Anche tutto maiuscolo (`MARIO ROSSI`). Nomi composti (`Maria Grazia`, `Gian Luca`) e cognomi con particella (`De Luca`, `Dell'Acqua`, `Di Stefano`, `van der Berg`, `O'Brien`).
3. **Contesto** (MEDIUM): `il sottoscritto`, `la sottoscritta`, `Gentile`, `Caro/Cara`, `Egregio`, `Dear`, `Hi`, `firmato`, `signed by`, `Cordiali saluti,\n` / `Best regards,\n` seguito da riga con 2-3 token maiuscoli.
4. **Nome isolato** (LOW): token nel dizionario nomi, maiuscolo, non a inizio frase oppure a inizio frase ma non nelle parole comuni, e **non** in `ambiguous`.

**`places.py`**
- Comuni italiani e città del mondo tramite automa, solo match con iniziale maiuscola e confini di parola (MEDIUM).
- Se il nome è in `ambiguous` o nelle parole comuni: richiedere contesto (preposizione `a/in/di/da` + maiuscola, CAP precedente, sigla provincia `(MI)` successiva, `nato a`, `residente in`, `con sede in`) altrimenti scartare.
- La sigla di provincia tra parentesi dopo un comune fa parte dello span del luogo.
- Regioni e nazioni: non riconosciute (ipotesi I7).

**`addresses.py`** (HIGH)
- IT: `(via|v\.|viale|v\.le|piazza|p\.zza|p\.za|piazzale|corso|c\.so|largo|vicolo|strada|località|loc\.|contrada|frazione)` + 1-6 token + `,`? + numero civico (`\d+[a-zA-Z]?(/\d+)?`, `snc`).
- EN: numero civico + 1-5 token + (`Street|St|Road|Rd|Avenue|Ave|Lane|Ln|Drive|Dr|Boulevard|Blvd|Way|Close|Court|Ct|Place|Pl|Square|Sq`); CAP UK (regex postcode) e ZIP US solo dentro indirizzo.
- Un indirizzo completo (`Via Roma 10, 20100 Milano (MI)`) produce entità separate: INDIRIZZO, CAP, LUOGO.

**`companies.py`**
- HIGH: 1-5 token maiuscoli (ammessi `&`, `-`, `'`, `.`) + forma giuridica (`S.r.l.`, `Srl`, `S.r.l.s.`, `S.p.A.`, `SpA`, `S.n.c.`, `S.a.s.`, `S.c.a.r.l.`, `Soc. Coop.`, `Ltd`, `Limited`, `LLC`, `Inc.`, `Corp.`, `PLC`, `GmbH`, `S.A.`, `B.V.`), con varianti di punteggiatura e maiuscole. La forma giuridica fa parte dello span.
- MEDIUM: `Spett.le` / `Spettabile` / `società` / `ditta` / `azienda` + token maiuscoli.

**`custom_terms.py`** (HIGH, source CUSTOM_TERM): ogni `CustomTerm` cercato con i suoi flag (es. tutte le ricorrenze di "Valerio" come PERSONA). Per i termini personalizzati di categoria PERSONA si usa la logica dei nomi in sostituzione (fase 5).

**Regole di colonna** (`engine.py`, source COLUMN, HIGH): per ogni `ColumnRule`, ogni cella non vuota della colonna (esclusa l'intestazione) diventa un'unica entità con la categoria indicata. Per colonne numeriche: categoria numerica scelta dall'utente.

**`propagation.py`** (source PROPAGATION, confidenza = quella dell'entità di origine)
- Per ogni PERSONA trovata, cercare nel documento intero: forma completa, cognome da solo (anche multi-parola), nome da solo **solo se** non ambiguo, iniziale + cognome (`M. Rossi`), varianti di maiuscole.
- Per ogni AZIENDA: nome senza forma giuridica (`Rossi Impianti` da `Rossi Impianti S.r.l.`) se ≥ 2 token o non è una parola comune.
- Per LUOGO: nessuna propagazione (già coperto dal dizionario).

**Esclusioni:** rimuovono qualsiasi entità il cui testo normalizzato coincide con un termine escluso (confronto con `normalize_key`).

**`overlap.py` — `resolve(entities) -> list[Entity]`**
1. Override manuali `remove` → entità eliminate; `add` → entità HIGH con source MANUAL.
2. In caso di sovrapposizione vince, in ordine: MANUAL > CUSTOM_TERM > COLUMN > confidenza più alta > span più lungo > priorità di categoria (identificativi > indirizzo > azienda > persona > luogo > numeri).
3. Un'entità contenuta in una vincente viene scartata; sovrapposizioni parziali: si tiene la vincente intera.

**Filtro finale:** categorie non selezionate scartate; LOW scartate se `include_low_confidence=False`.

**Test**
- Corpus di 30 frasi annotate a mano (`tests/unit/data/annotated_it.jsonl`, `annotated_en.jsonl`) con le entità attese; calcolare precisione e richiamo per categoria e salvarli in un report di test (non vincolanti, ma da riportare all'utente).
- Casi obbligatori: `Rosa` fiore vs `Rosa Bianchi`; `Bra` (comune) a inizio frase vs `nato a Bra`; `Mario Rossi` poi `il sig. Rossi` (propagazione); `ROSSI MARIO`; `Rossi Impianti S.r.l.` + `Rossi Impianti`; termine personalizzato `Valerio`; esclusione di `Milano`.

**Completamento:** test verdi; report precisione/richiamo mostrato all'utente.

---

### Fase 5 — Sostituzione

**`pool.py` — schema di `fake_values.json`** (definito qui, risolve la domanda aperta)

```json
{
  "schema_version": 1,
  "it": {
    "first_names": [{"value": "Gualtiero", "gender": "m"}, {"value": "Ilaria", "gender": "f"}],
    "last_names": ["Ferrandi", "Cavallin"],
    "cities": ["Vercelli", "Montebelluna"],
    "streets": ["Via dei Tigli", "Viale Brennero"],
    "companies": ["Altavia", "Ortensia Sistemi"],
    "email_domains": ["posta-demo.it"]
  },
  "en": { "...": "stesse chiavi" }
}
```

- Il file utente è `%APPDATA%\AnonimizzatoreLocale\fake_values.json`, copiato da `resources/fake_values.default.json` al primo avvio. Lo schema è validato all'apertura; se non è valido → messaggio chiaro con la riga dell'errore e uso del default.
- `fake_values.default.json` (creato dall'agente): almeno 150 nomi per genere, 300 cognomi, 150 città, 150 vie, 100 aziende per lingua. Valori **poco comuni ma plausibili**; nessuna azienda reale nota.
- **Selezione** (`FakePool.take(category, language, original, *, gender=None, max_len_delta=None)`):
  1. scorrere la lista **in ordine** dall'inizio (ipotesi I2) saltando i valori già usati nella sessione;
  2. scartare valori uguali all'originale o presenti nel testo del documento (`DocumentTextIndex.contains_word`);
  3. rispettare il genere se noto;
  4. **lunghezza simile:** prendere il primo valore con `|len(v) - len(orig)| ≤ max(2, 20% di len(orig))`; se nessuno lo soddisfa, il primo valore disponibile;
  5. lista esaurita → avviso (una volta per categoria) e generazione con Faker (`it_IT` / `en_US`) con gli stessi vincoli.

**`consistency.py` — `ConsistencyMap`**
- Chiave `(categoria logica, normalize_key(originale))` → valore finto.
- Persone a livello di **componenti**: `first_name_map`, `surname_map`. `Mario Rossi` → `Gualtiero Ferrandi` implica `Rossi` → `Ferrandi`, `Mario` → `Gualtiero`, `M. Rossi` → `G. Ferrandi`. Lo stesso cognome dentro un'azienda (`Rossi Impianti S.r.l.`) usa `surname_map` → `Ferrandi Impianti S.r.l.`.
- Genere del nome originale dal dizionario → nome finto dello stesso genere (accordo grammaticale con `il sig.`/`la sig.ra`).
- Persistente per tutta la sessione: un nuovo `analyze` o un override non cambia i valori già assegnati.

**`casing.py`:** il valore finto assume il `case_pattern` dell'originale (`ROSSI` → `FERRANDI`).

**Generatori** (`generators/`) — tutti deterministici dato il `random.Random(seed)` della sessione:

| Categoria | Regola |
|---|---|
| Persona | componenti dal pool, come sopra |
| Luogo | dal pool `cities`; la sigla provincia, se presente, presa da un comune casuale dell'elenco ISTAT |
| Indirizzo | via dal pool + civico casuale con lo stesso formato (`10/B` → `27/C`) |
| Azienda | parte con cognomi mappati se presenti, altrimenti dal pool; **forma giuridica conservata** |
| Email | `nome.cognome` finti (se l'email contiene il nome di una persona mappata) altrimenti parte locale casuale della stessa lunghezza; dominio dal pool. Stesso formato (punti, trattini, maiuscole) |
| URL | host sostituito con dominio dal pool; percorso sostituito con segmenti casuali di uguale lunghezza; schema conservato |
| Telefono | stesso prefisso internazionale e stesso tipo (mobile/fisso), stesse cifre di raggruppamento e separatori; numero risultante valido per `phonenumbers` |
| IBAN | stesso paese e lunghezza, stessa spaziatura; per IT calcolare CIN e cifre di controllo (verificare l'algoritmo CIN); valido per `stdnum.iban` |
| Codice fiscale | generato da nome/cognome finti (se l'entità è vicina, entro 200 caratteri, a una persona mappata) altrimenti casuali; data casuale 1950-2000; codice catastale da `belfiore_codes`; carattere di controllo corretto; valido per `stdnum` |
| P.IVA | 7 cifre casuali + codice ufficio valido (001-100, 120, 121, 888, 999) + cifra di controllo; prefisso `IT` conservato |
| CAP | 5 cifre plausibili; se segue un luogo sostituito, coerente con la provincia non è richiesto |
| Carta | stesso IIN di rete (prima cifra) e lunghezza, Luhn valido, stessi separatori |
| IP | indirizzi nei blocchi di documentazione (192.0.2.0/24, 198.51.100.0/24, 203.0.113.0/24), stesso numero di caratteri se possibile |
| Termine personalizzato | categoria del termine; se `CUSTOM`: stringa alfabetica casuale pronunciabile di lunghezza simile |

**`numeric.py`**
- **Coerenti** (parametri estratti una volta per sessione):
  - date: `offset_days` ∈ [−365, −30] ∪ [30, 365]; giorno della settimana testuale ricalcolato;
  - importi: `amount_factor` ∈ [0,75; 0,95] ∪ [1,05; 1,25], 2 decimali; stesso numero di decimali e formato dell'originale;
  - quantità: `quantity_factor` separato, stesso intervallo; risultato arrotondato al formato originale (intero resta intero, minimo 1 se l'originale ≥ 1);
  - percentuali: invariate.
- **Fittizi:** date casuali entro ±2 anni dall'originale; importi e quantità casuali con lo stesso numero di cifre intere e decimali; percentuali casuali 0-100 con gli stessi decimali.
- Formattazione identica all'originale (separatori, simbolo e sua posizione, spazi, nome del mese nella stessa lingua e abbreviazione, zero padding) usando il `pattern` salvato in fase 3.

**Test**
- Tutti i generatori: 1.000 valori per tipo validi per `stdnum`/`phonenumbers`, nessuno uguale all'originale.
- Coerenza: stesso originale → stesso finto; varianti di persona coerenti; ri-analisi con override non cambia i valori esistenti.
- Formato numeri e date: 30 casi di round-trip di formato.
- Esaurimento pool: pool con 2 nomi e documento con 5 persone → 3 generati da Faker + avviso.

**Completamento:** test verdi; esempio prima/dopo su un testo di 1 pagina mostrato all'utente.

---

### Fase 6 — Formati testuali: TXT, MD, CSV e CLI di sviluppo

**`text_handler.py`**
- Codifica: rilevare BOM; altrimenti tentare UTF-8, poi cp1252. Conservare codifica, BOM e terminatori di riga (`\r\n`/`\n`) in scrittura.
- Blocchi: un `TextBlock` per paragrafo (separati da righe vuote) con id `txt:<n>`; gli offset di ogni blocco nel file sono memorizzati per la scrittura.
- MD: stesso gestore; le entità dentro la sintassi Markdown (link `[testo](url)`) vengono sostituite normalmente; nessun parsing Markdown necessario.

**`csv_handler.py`**
- Codifica come sopra; dialetto con `csv.Sniffer` (delimitatore `,` `;` `\t` `|`); conservare quoting, delimitatore, terminatori, BOM.
- Un blocco per cella (`csv:r<riga>c<col>`), `ColumnRef(sheet="", letter=str(col), header=valore riga 1)`.
- Scrittura con `csv.writer` usando lo stesso dialetto; le celle non toccate vengono riscritte identiche (verificare con test byte-per-byte su un CSV senza sostituzioni).

**`cli.py`** (solo sviluppo, non incluso nell'exe):
```
python -m anonimizzatore.cli analyze <file> [--categories ...] [--numeric coerenti|fittizi] [--term Valerio]
python -m anonimizzatore.cli run <file> --out <file>
```
`analyze` stampa una tabella con categoria, posizione e **lunghezza** dell'entità (non il valore, salvo con `--show-values`, da usare solo con i fixture).

**`leakcheck.py`** (prima versione, completata in fase 10): `find_leaks(handler, out_path, originals) -> list[Leak]`.

**Test:** round-trip su fixture `.txt` (UTF-8, cp1252, CRLF), `.md`, `.csv` (`;` con virgolette, BOM, colonna selezionata). Nessuna perdita, struttura identica (stesso numero di righe e colonne).

**Completamento:** CLI funzionante sui tre formati.

---

### Fase 7 — XLSX

**Lettura** (`xlsx_handler.open`)
1. `openpyxl.load_workbook(path, data_only=False)` e `data_only=True` per avere formula e valore in cache.
2. Per ogni foglio (anche nascosti), per ogni cella non vuota: `TextBlock` con id `xlsx:<foglio>!<cella>`, `cell_type`, `raw_value`, `number_format`, `column` (header dalla riga 1, ipotesi I4).
   - Testo → `text` = stringa.
   - Numero/data → `text` = rappresentazione formattata secondo `number_format` (per la preview); classificazione automatica: formato data → DATA; formato con simbolo di valuta → IMPORTO; formato percentuale → PERCENTUALE; altrimenti nessuna categoria automatica (ipotesi I5).
   - Formula → `cell_type=FORMULA`, `raw_value` = valore in cache.
3. Blocchi aggiuntivi: commenti delle celle (`xlsx:<foglio>!<cella>:comment`), intestazioni/piè di pagina di stampa, testo dei collegamenti ipertestuali.
4. Avvisi in `ir.warnings` se presenti: grafici, tabelle pivot, immagini, oggetti incorporati, nomi di foglio che contengono entità ("i nomi dei fogli non vengono modificati").

**Scrittura** (`ooxml/package.py` + `xlsx_handler.save`) — a livello XML, **senza** risalvare con openpyxl (che perde grafici e immagini):
1. Copiare lo zip parte per parte; modificare solo le parti necessarie.
2. `xl/sharedStrings.xml`: stringhe semplici e rich text (`<r><t>`), usando `ooxml/runs.py` (stessa logica dei run DOCX). Se una stringa condivisa è usata da celle con decisioni diverse (es. solo una colonna selezionata), creare una **nuova** voce `<si>` per le celle sostituite e aggiornare l'indice nella cella; aggiornare gli attributi `count`/`uniqueCount`.
3. `xl/worksheets/sheetN.xml`: stringhe inline (`<is>`), valori numerici `<v>` (date come numero seriale Excel: convertire con il sistema di date del workbook, 1900 o 1904), formule `<f>` secondo l'ipotesi I6:
   - per individuare le dipendenze usare `openpyxl.formula.Tokenizer`, espandere gli intervalli con `openpyxl.utils.range_boundaries`, gestire riferimenti ad altri fogli;
   - **coerenti:** formula conservata, `<v>` trasformato secondo il formato della cella; se la formula non è lineare (contiene `*`/`/` tra due celle anonimizzate, `PRODUCT`, `POWER`…) aggiungere un avviso;
   - **fittizi:** se dipende da celle anonimizzate, `<f>` rimosso e `<v>` = valore fittizio della sua categoria; avviso con il conteggio.
4. Commenti (`xl/comments*.xml`, `xl/threadedComments/*`), intestazioni/piè di pagina (`<oddHeader>` ecc.), destinazioni dei collegamenti nei `.rels`.
5. **Sweep** (`ooxml/sweep.py`): sostituzione letterale originale → finto in tutte le altre parti XML testuali (cache dei grafici `c:strCache`, record delle cache pivot, `docProps`), con confini di parola. Le cache numeriche dei grafici in modalità coerente: avviso, non trattate nell'MVP.
6. Metadati (se `clean_metadata`): vedi fase 10.

**Test** (fixture generati con openpyxl in `make_fixtures.py`, più manipolazione XML dove openpyxl non arriva):
- stringhe condivise usate in più celle con selezione per colonna parziale;
- rich text con nome spezzato in due run;
- date (sistema 1900 e 1904), valuta `€ #.##0,00`, percentuali, celle numeriche semplici (non toccate);
- formule `SUM`, `AVERAGE`, `=A1*B1`, riferimento a un altro foglio, in entrambe le modalità;
- foglio nascosto, commento con nome, collegamento `mailto:`;
- workbook con grafico (lo zip conserva la parte del grafico dopo il salvataggio).
- Verifiche: il file si riapre con openpyxl; stesso numero di fogli, celle, stili; parti non modificate identiche byte per byte; nessuna perdita.

**Completamento:** test verdi. **[UTENTE]** aprire in Excel 3 file di output di prova e confermare che non compaiono messaggi di riparazione.

---

### Fase 8 — DOCX

**`ooxml/runs.py` — mappatura testo logico ↔ nodi**
- Per un elemento `w:p` (o `<si>` XLSX) costruire il testo logico visitando i discendenti in ordine:
  - `w:t` → testo; `w:tab` → `\t`; `w:br`, `w:cr` → `\n`; `w:noBreakHyphen` → `-`; `w:softHyphen` → ignorato;
  - **esclusi:** `w:instrText`, `w:delText` (gestiti a parte), contenuto di `w:fldChar`;
  - inclusi i run dentro `w:hyperlink`, `w:ins`, `w:smartTag`, `w:sdtContent`, `w:fldSimple`.
- Mappa carattere → `(nodo, offset)`.
- `apply(replacements)`: in ordine di offset decrescente, il testo sostitutivo viene scritto nel **primo** nodo dello span (mantenendo la sua formattazione), i caratteri dello span negli altri nodi vengono rimossi; nodi `w:t` vuoti eliminati se il run resta vuoto; `xml:space="preserve"` impostato quando servono spazi iniziali/finali.

**Lettura (`docx_handler.open`)**
- Parti analizzate: `word/document.xml`, `word/header*.xml`, `word/footer*.xml`, `word/footnotes.xml`, `word/endnotes.xml`, `word/comments.xml`; dentro ognuna tutti i `w:p`, inclusi tabelle (anche annidate) e caselle di testo (`w:txbxContent`, anche nella variante `mc:AlternateContent` → trattare **entrambi** i rami `mc:Choice` e `mc:Fallback`).
- Id blocco: `docx:<parte>:p:<indice progressivo>`; `kind` dal contesto.
- Testo delle revisioni eliminate (`w:delText`): blocchi `REVISION_DELETED` solo se `clean_metadata=False`.
- Avvisi: immagini (il loro contenuto non viene analizzato), grafici e oggetti incorporati (`word/embeddings/`), campi unione.

**Scrittura (`docx_handler.save`)**
1. Applicare le sostituzioni con `runs.apply`.
2. **Sweep** su: `w:instrText` (es. `HYPERLINK "mailto:…"`), destinazioni nei `.rels` con `TargetMode="External"`, testi alternativi delle immagini (`wp:docPr/@descr`, `@title`), `word/charts/*.xml`, `customXml/`.
3. Se `clean_metadata` (ipotesi I3):
   - **accettare le revisioni:** rimuovere `w:del`, `w:moveFrom`, `w:rPrChange`, `w:pPrChange`, `w:sectPrChange`, `w:tblPrChange`, `w:trPrChange`, `w:tcPrChange`, `w:numberingChange`; "scartocciare" `w:ins` e `w:moveTo` (tenere il contenuto); rimuovere `w:moveFromRangeStart/End`, `w:moveToRangeStart/End`;
   - **eliminare i commenti:** svuotare `word/comments.xml` (e `commentsExtended`, `commentsIds`, `commentsExtensible` se presenti), rimuovere `w:commentRangeStart`, `w:commentRangeEnd` e i run con `w:commentReference`;
   - `word/people.xml`: rimuovere le persone;
   - metadati del pacchetto (fase 10).
4. Se `clean_metadata=False`: autori di commenti e revisioni (`w:author`, `w:initials`) → `Autore` / `A`.

**Test** (fixture generati in `make_fixtures.py` con lxml da un DOCX minimo, più **[UTENTE]** 5 documenti reali creati con Word):
- nome spezzato in 3 run con formattazioni diverse (grassetto, corsivo);
- tabella annidata, intestazione e piè di pagina distinti per la prima pagina, nota a piè di pagina, casella di testo con `AlternateContent`;
- revisioni (inserimento e cancellazione con un nome), commento con nome, link `mailto:`, campo `HYPERLINK`, immagine con testo alternativo contenente un nome.
- Verifiche: XML ben formato e valido per Word (riaprire con `python-docx` come controllo strutturale, aggiunto solo nei test); stesso numero di paragrafi, tabelle, sezioni; formattazione del primo run conservata; nessuna perdita (leak check su **tutte** le parti dello zip).

**Completamento:** test verdi. **[UTENTE]** aprire in Word 5 output e confermare: nessun errore, layout invariato.

---

### Fase 9 — PDF

**Lettura (`pdf/handler.py`, `pdf/layout.py`)**
1. `page.get_text("rawdict", flags=...)` (verificare i flag: conservare gli spazi; **disattivare** la conservazione delle legature per avere i caratteri separati, oppure espandere le legature in fase di mappatura).
2. `TextBlock` per ogni blocco di testo PyMuPDF: righe unite con `\n`; id `pdf:<pagina>:b<blocco>`; `location` = `Pagina N`.
3. Per ogni carattere del testo logico conservare: pagina, bbox, span di appartenenza (font, dimensione, flag, colore, origine, direzione della riga).
4. Blocchi aggiuntivi: annotazioni con testo (commenti, note), campi modulo (widget), voci del sommario (`doc.get_toc()`), URI dei link (`page.get_links()`), metadati.
5. Avvisi: pagine senza testo (probabile scansione: "pagina N senza testo, non analizzata"), testo ruotato non a 0/90/180/270 gradi, immagini.

**Scrittura**
1. Per ogni sostituzione calcolare i rettangoli: unione delle bbox dei caratteri **per riga** (un'entità su due righe → due rettangoli).
2. Distribuzione del testo sostitutivo su più righe: se l'originale ha *k* parole per riga e il sostitutivo ha lo stesso numero di parole, mantenere la stessa divisione; altrimenti tutto sulla prima riga e la seconda vuota.
3. `page.add_redact_annot(rect)` per ogni rettangolo, poi `page.apply_redactions(...)` con le opzioni che **non** toccano immagini e grafica vettoriale (verificare i nomi dei parametri nella versione installata, es. `images=PDF_REDACT_IMAGE_NONE`, `graphics=PDF_REDACT_LINE_ART_NONE`). Nessun riempimento colorato: lo sfondo deve restare visibile.
4. **Risoluzione del font** (`pdf/fonts.py`), in ordine:
   1. font incorporato **completo** (nome senza prefisso di subset `ABCDEF+`) oppure subset che contiene tutti i glifi necessari (`pymupdf.Font(fontbuffer=…).has_glyph`): estrarlo con `doc.extract_font(xref)` e registrarlo nella pagina;
   2. font di sistema Windows della stessa famiglia (`C:\Windows\Fonts`), con tabella nome → file per le famiglie comuni (Arial, Calibri, Cambria, Times New Roman, Verdana, Tahoma, Segoe UI, Garamond, Georgia, Courier New) e variante grassetto/corsivo;
   3. font Base-14 secondo i flag (serif → Times, mono → Courier, altrimenti Helvetica; grassetto/corsivo).
   Cache dei font per documento.
5. Inserimento: `page.insert_text` all'**origine** del primo carattere, stessa dimensione e colore, rotazione per testo a 90/180/270 gradi.
6. **Adattamento della larghezza:** larghezza disponibile = larghezza del rettangolo originale + spazio libero fino al carattere successivo della riga (max +10%). Se il testo è più largo: compressione orizzontale con il parametro `morph` (matrice di scala) fino al 75%; oltre, ridurre la dimensione fino all'85%; oltre ancora, inserire comunque e aggiungere un avviso con pagina e posizione.
7. Annotazioni, widget, sommario, link: sostituire il testo/URI con le stesse mappe.
8. Metadati (fase 10). Salvataggio con `garbage=3, deflate=True` (verificare) per eliminare gli oggetti orfani che contengono il testo originale.

**Test**
- Fixture generati con PyMuPDF: testo con font incorporato completo, con subset (font TTF incorporato e poi sottoinsieme), con Base-14; testo su due colonne; nome che va a capo; testo ruotato di 90 gradi; tabella disegnata con linee; sfondo colorato; annotazione con nome; link `mailto:`; metadati autore.
- **Verifica visiva automatica:** renderizzare ogni pagina prima e dopo a 100 dpi (`page.get_pixmap`) e confrontare i pixel **fuori** dai rettangoli sostituiti (con margine di 2 px): differenza = 0. Dentro i rettangoli: presenza di testo (pixel non di sfondo).
- Nessuna perdita: estrazione del testo di tutte le pagine, annotazioni, metadati, sommario; ricerca grezza dei valori originali anche nei byte dei flussi decompressi.

**Completamento:** test verdi. **[UTENTE]** 5 PDF reali (generati da Word, da browser, da gestionale) controllati a occhio.

---

### Fase 10 — Pipeline, pulizia metadati, controllo perdite, archiviazione

**`ooxml/metadata.py` (DOCX e XLSX)**
- `docProps/core.xml`: svuotare `dc:creator`, `cp:lastModifiedBy`, `dc:title`, `dc:subject`, `dc:description`, `cp:keywords`, `cp:category`; `cp:revision` = 1; date di creazione e modifica = data di salvataggio.
- `docProps/app.xml`: svuotare `Company`, `Manager`, `HyperlinkBase`.
- `docProps/custom.xml`: rimuovere tutte le proprietà.
- XLSX: `xl/persons/person.xml` (autori dei commenti thread) anonimizzato.

**PDF:** `doc.set_metadata({})`, rimozione dei metadati XMP (verificare il metodo), rimozione dei file incorporati; con `clean_metadata` le annotazioni di tipo commento vengono eliminate, altrimenti anonimizzate.

**TXT/MD/CSV:** nessun metadato interno.

**`leakcheck.py` (versione completa)**
- `originals`: testi originali di tutte le entità sostituite + varianti (`normalize_key`, solo cifre per identificativi numerici, IBAN senza spazi, componenti delle persone con ≥ 3 caratteri).
- Sorgenti: `handler.extract_for_leak_check(out_path)`, che per i formati zip deve coprire **ogni** parte (XML con entità decodificate, `.rels`, zip annidati in `embeddings/` aperti ricorsivamente) e per il PDF testo, annotazioni, metadati, sommario, link e flussi decompressi.
- Ricerca con confini di parola, ignorando le corrispondenze che coincidono con un valore finto.
- `Leak(valore_mascherato, posizione)`: il valore è mostrato mascherato in UI (`M**** R****`), mai registrato nei log.

**`session.py`**
- `analyze` → `detect` + `Replacer.build` + `preview.build`.
- `save`: scrive in un file temporaneo dentro `TemporaryDirectory` di sessione → leak check → se pulito (o `force=True`) sposta nella destinazione finale; altrimenti restituisce `leaks_found` senza salvare.
- Nome di output predefinito: `<nome>_anon.<ext>`; se esiste, `<nome>_anon_2.<ext>` ecc.
- `close()` e `atexit`: cancellazione dei temporanei.

**`preview.py` — `Preview`**
```python
@dataclass
class Highlight:
    start: int; end: int               # offset nel testo della preview
    category: Category; confidence: Confidence
    block_id: str; entity_index: int

@dataclass
class Preview:
    left: str; right: str              # stesso numero di righe (invariante, verificata con assert)
    left_highlights: list[Highlight]; right_highlights: list[Highlight]
    block_offsets_left: dict[str, int]; block_offsets_right: dict[str, int]
    def locate(self, side: Literal["left", "right"], offset: int) -> tuple[str, int] | None:
        """offset nella preview → (block_id, offset nel blocco)."""
```
- Un blocco per riga logica; blocchi separati da `\n`. Prefissi identici a sinistra e a destra per contestualizzare: XLSX `Foglio1!B3 │ `, PDF intestazione `── Pagina N ──` prima della prima riga della pagina, DOCX `[Intestazione]`, `[Nota]`, `[Commento]` ecc.

**`storage.py`** — cartella `%APPDATA%\AnonimizzatoreLocale\` (da `QStandardPaths.AppDataLocation`, ma il modulo non deve importare Qt: passare il percorso dall'app):
- `settings.json` (`date_order`, `theme` = `"modern"` | `"minimal"`, default `"modern"`, ultimo preset, ultima cartella);
- `personal_terms.json` (lista di `CustomTerm`);
- `exclusions.json`;
- `presets.json` (`name`, `categories`, `numeric_mode`, `clean_metadata`, `include_low_confidence`); preset predefiniti: "Tutti i dati personali", "Solo stringhe", "Solo numeri";
- `fake_values.json`.
Ogni file ha `schema_version`; scrittura atomica (file temporaneo + `os.replace`).

**Test e2e (`tests/e2e/`)**: per ognuno dei 6 formati un fixture completo → `Session.analyze` → 2 override (un add, un remove) → `save` → nessuna perdita, valori finti stabili tra analisi successive, metadati puliti.

**Completamento:** CLI `run` usa `Session` per tutti i formati; e2e verdi.

---

### Fase 11 — UI: struttura, caricamento, opzioni

**`main_window.py`**: `QMainWindow` con `QStackedWidget` a 4 pagine (wizard), barra dei passi in alto (`1 Carica → 2 Opzioni → 3 Anteprima → 4 Salva`), pulsanti Indietro/Avanti, barra di stato (`QStatusBar`) con a sinistra lo stato ("Pronto · nessuna connessione di rete") e **in basso a destra il selettore del tema** (`Moderno` / `Minimal`, widget permanente della barra di stato, vedi fase 13). Menu: *File* (Apri, Esci), *Strumenti* (Liste personali, Preset, Valori fittizi → apre la cartella, Impostazioni), *Aiuto* (Informazioni, Limiti dell'anonimizzazione).

**`workers.py`**: `QThread` + oggetto worker con segnali `finished(result)`, `failed(message)`, `progress(int)`. Tutte le operazioni di `Session` (apertura, analisi, salvataggio) girano fuori dal thread UI; la UI mostra un indicatore di attività e disabilita i comandi.

**Pagina 1 — Carica (`load_page.py`)**
- Area drag & drop + pulsante "Scegli file…" (filtro sui 6 formati).
- Dopo l'apertura: nome, formato, dimensione, lingua rilevata (modificabile con un menu a tendina), avvisi di `ir.warnings` in un riquadro giallo.
- Errori (file protetto da password, corrotto, formato non supportato) → messaggio chiaro in italiano, nessun crash.

**Pagina 2 — Opzioni (`options_page.py`)**
- Preset (menu a tendina) + "Salva come preset…".
- Scelta rapida: `Tutti i dati personali` / `Solo stringhe` / `Solo numeri` / `Personalizzato`.
- `category_tree.py`: albero con i 3 gruppi e le categorie, caselle tristato, pallino del colore di categoria.
- Numeri: `Coerenti` / `Fittizi` con una riga di spiegazione ciascuno.
- **Termini da anonimizzare:** campo multiriga (uno per riga) + menu categoria + casella "Aggiungi alla lista personale".
- Casella "Includi riconoscimenti a bassa confidenza" (default attiva) e "Pulisci metadati, commenti e revisioni" (default attiva).
- Solo XLSX/CSV — `column_selector.py`: tabella per foglio con colonna, intestazione, 3 esempi di valori (dal documento: sono dati locali, visualizzarli è lecito), casella "Anonimizza tutta la colonna", categoria suggerita dall'intestazione (parole chiave `nome`, `cognome`, `cliente`, `città`, `comune`, `indirizzo`, `email`, `telefono`, `iban`, `cf`, `codice fiscale`, `p.iva`, `data`, `importo`, `totale`, `prezzo`, `name`, `city`, `address`, `phone`, `date`, `amount`, `price`).

**Test (pytest-qt):** navigazione del wizard, selezione di gruppi che aggiorna le categorie, preset salvato e ricaricato, selettore di colonne popolato da un CSV.

**Completamento:** dalla pagina 2 l'analisi parte e si arriva a una pagina 3 temporanea che mostra il numero di entità.

---

### Fase 12 — Diff affiancato e correzioni manuali

**`code_pane.py`** — sottoclasse di `QPlainTextEdit` in sola lettura:
- font monospaziato (Consolas 10pt), a capo disattivato (`NoWrap`), gutter con numeri di riga (`line_gutter.py`, pattern standard "LineNumberArea");
- evidenziazioni con `setExtraSelections`, colori presi dalla palette del **tema attivo** (`Theme`): nel tema Moderno tinta e sottolineatura del colore di categoria, nel Minimal tinta più chiara e sottolineatura di 2 px nei colori della sua palette; bassa confidenza con sottolineatura tratteggiata; entità selezionata con bordo più scuro;
- righe che contengono modifiche: leggera tinta di sfondo su tutta la riga (come RubyMine) e marcatore nel gutter.

**`diff_view.py`** — `QSplitter` orizzontale con due `CodePane` (sinistra "Originale", destra "Anonimizzato"):
- **scroll sincronizzato** verticale e orizzontale collegando le scrollbar, con flag di guardia contro i cicli;
- selezione speculare: cliccando un'entità a sinistra si evidenzia la corrispondente a destra e viceversa;
- barra superiore: legenda (`category_legend.py`, con conteggi per categoria e clic per filtrare/nascondere una categoria), contatore "N modifiche", pulsanti ◀ ▶ (anche **F7 / Shift+F7**) per navigare tra le modifiche, casella "Mostra solo righe modificate" (nasconde le righe invariate in entrambi i pannelli mantenendo l'allineamento).

**Interazioni** (menu contestuale da clic destro o da clic sinistro su un'entità):
- su un'entità: "Non anonimizzare questa occorrenza", "Non anonimizzare mai «X»" (→ esclusioni permanenti), "Cambia categoria ▸";
- su una parola o una selezione non evidenziata: "Anonimizza come ▸ categoria" con sottovoci "solo qui" / "tutte le occorrenze" / "sempre (lista personale)".
- Ogni azione crea un `ManualOverride` (o aggiorna liste e opzioni) → `Session.add_override` nel worker → aggiornamento della preview **mantenendo** la posizione di scroll e la selezione.
- **Ctrl+Z** annulla l'ultimo override.
- Il mapping clic → blocco usa `Preview.locate`.

**Pagina 4 — Salva (`save_page.py`)**
- Percorso di destinazione (predefinito `<nome>_anon.<ext>` nella stessa cartella, modificabile).
- Riepilogo: entità per categoria, avvisi di sostituzione (pool esaurito, PDF compressi, formule).
- Dopo il salvataggio: esito del controllo perdite. Se pulito → messaggio verde, pulsanti "Apri cartella" e "Anonimizza un altro file". Se ci sono perdite → riquadro rosso con l'elenco (valori mascherati e posizioni), pulsanti "Torna all'anteprima" e "Salva comunque" (con conferma).
- Riquadro fisso "Controlla sempre il documento prima di inviarlo: l'anonimizzazione automatica può non riconoscere tutto (es. ruoli o descrizioni che identificano una persona)".

**Test (pytest-qt):** allineamento delle righe tra i due pannelli; scroll sincronizzato; clic su un'entità → menu → remove → la preview si aggiorna e l'entità sparisce in entrambi i pannelli; Ctrl+Z la ripristina; F7 sposta il cursore alla modifica successiva; "mostra solo righe modificate" mantiene l'allineamento.

**Prestazioni:** documento di 50 pagine (fixture generato) → analisi completa < 5 s, aggiornamento dopo override < 1 s su un PC con 8 GB di RAM; RAM totale dell'app < 400 MB. Se non rispettati: profilare e riferire all'utente prima di ottimizzare.

**Completamento:** flusso completo dalla UI su tutti e 6 i formati.

---

### Fase 13 — Avvio, stile, packaging

**Avvio (`app.py`)**
1. Guardia di rete.
2. `QApplication` + `QSplashScreen` con `splash.png` e messaggio "Caricamento dizionari…", mostrato **prima** di importare i moduli pesanti.
3. Caricamento di `Resources` in un worker; al termine apertura di `MainWindow` e chiusura dello splash.
4. Primo avvio: creazione della cartella dati e copia dei default.

**Temi** — due temi completi, entrambi da implementare, che seguono la bozza grafica (vedi riferimento in cima):
- **Moderno (predefinito):** sfondo grigio chiarissimo, schede bianche con bordo sottile e angoli arrotondati, un solo colore principale blu, barra dei passi con cerchi numerati, diff con evidenziazioni **colorate per categoria** (colori della bozza, sottolineatura piena del colore pieno su sfondo tinta).
- **Minimal:** scala di grigi e nero, molto spazio bianco, linee sottili al posto delle schede, passi come testo numerato (`01 Carica`), pulsante principale nero, campi con sola linea inferiore. Nel diff le evidenziazioni sono **colorate per categoria** ma in chiave sobria: sfondo con tinta molto chiara + sottolineatura di 2 px nel colore della categoria (Persone `#3b5bdb`, Luoghi `#2f855a`, Indirizzi `#7048e8`, Aziende `#b7791f`, Email/URL `#c2255c`, Numeri `#d9480f`, Identificativi `#0c8599`); legenda con quadratini del colore e conteggi; tooltip al passaggio del mouse con categoria e valore originale; bassa confidenza con sottolineatura puntinata nel colore della categoria, senza tinta.
- `ui/theme.py`: classe `Theme` (nome, file QSS, palette delle evidenziazioni per categoria, colori del diff: righe modificate, gutter, selezione) e `ThemeManager` con `apply(theme)` che imposta il QSS sull'applicazione e notifica i widget personalizzati (`CodePane`, `CategoryLegend`, barra dei passi) tramite segnale `theme_changed`, perché ridisegnino evidenziazioni e colori.
- **Selettore in basso a destra:** controllo a due voci nella barra di stato, presente in tutte le pagine del wizard. Il cambio è immediato (senza riavvio, senza perdere lo stato della sessione, mantenendo scroll e selezione nel diff) e viene salvato in `settings.json`; all'avvio si applica il tema salvato, `modern` se assente.
- Font di sistema Segoe UI, testo del diff in Consolas; colori di categoria e grigi con contrasto ≥ 4.5:1 sul testo.
- **Test (pytest-qt):** il cambio tema aggiorna il QSS e le evidenziazioni del diff; la scelta persiste dopo il riavvio; il cambio durante l'anteprima non altera le entità né la posizione di scroll.

**Packaging (`packaging/anonimizzatore.spec`, `build.ps1`)**
- PyInstaller **onedir**, `windowed`, icona, informazioni di versione Windows.
- `datas`: `resources/` (dizionari, default JSON, splash, icona).
- Escludere moduli Qt non usati (QtWebEngine, QtQml, QtQuick, Qt3D, QtMultimedia, QtNetwork, QtSql, QtCharts…) e i moduli di test.
- Escludere `cli.py` e le dipendenze di sviluppo.
- `build.ps1`: crea venv pulito, installa dipendenze fissate, esegue i test, costruisce, comprime `dist/AnonimizzatoreLocale/` in uno zip con data e versione.
- Obiettivo dimensione: cartella < 250 MB (riportare il valore reale).

**Completamento:** l'exe si avvia su Windows, lo splash compare, tutti i formati funzionano. **[UTENTE]** prova su PC reale: avvio, un file per formato, avviso SmartScreen gestito.

---

### Fase 14 — Collaudo finale e documentazione

**Attività**
1. **[UTENTE]** Mettere in `tests/fixtures/real/` almeno 3 documenti reali per formato. Eseguire la CLI di sviluppo in modalità report (solo conteggi e posizioni) e passare con l'utente in rassegna i falsi positivi e negativi più frequenti; aggiustare regole, liste di ambiguità e parole comuni.
2. Controllo finale di privacy del codice: `grep` per `requests`, `urllib`, `http`, `socket` (solo la guardia), `print(` di contenuti, log con valori.
3. `README.md` in italiano: installazione (scompattare lo zip, avviare l'exe, avviso SmartScreen), uso passo per passo, categorie e modalità numeriche, liste personali e preset, dove sono i file dati, **limiti noti** (vedi sotto), fonti e licenze dei dizionari, licenze delle dipendenze (PyMuPDF AGPL).
4. Elenco dei limiti noti mostrato anche in *Aiuto → Limiti dell'anonimizzazione*:
   - riconoscimento basato su regole e dizionari: nomi rari senza contesto possono sfuggire;
   - quasi-identificatori non riconosciuti;
   - contenuto delle immagini non analizzato; PDF scansionati non supportati;
   - nomi dei fogli Excel, cache numeriche dei grafici e tabelle pivot non trasformati (solo avviso + controllo perdite);
   - PDF: il font sostitutivo può differire leggermente dall'originale.

**Completamento:** l'utente conferma il collaudo; release `v1.0.0`.

---

## 6. Fuori ambito (v1)

- Mappa di de-anonimizzazione e ripristino della risposta dell'AI (vedi `anonimizzatore-locale-quadro.md`, "Versioni successive").
- Modalità token (`[PERSONA_1]`).
- Elaborazione di più file insieme; OCR; modelli AI/ML di qualsiasi tipo.
- Anteprima grafica delle pagine PDF nel diff (possibile evoluzione: pannelli con le pagine renderizzate).
- Riga d'intestazione XLSX/CSV configurabile; rinomina dei fogli; trasformazione delle cache numeriche dei grafici.

## 7. Riepilogo fasi

| Fase | Titolo | Dipende da | Coinvolge l'utente |
|---|---|---|---|
| 0 | Setup | — | |
| 1 | Modello dati, testo, lingua | 0 | |
| 2 | Dizionari | 1 | ✔ fonti / download |
| 3 | Riconoscitori a pattern | 1 | |
| 4 | Riconoscitori di stringhe | 2, 3 | ✔ report precisione |
| 5 | Sostituzione | 4 | ✔ esempio prima/dopo |
| 6 | TXT, MD, CSV + CLI | 5 | |
| 7 | XLSX | 6 | ✔ prova in Excel |
| 8 | DOCX | 6 | ✔ documenti Word reali |
| 9 | PDF | 6 | ✔ PDF reali |
| 10 | Pipeline, metadati, perdite, archiviazione | 7, 8, 9 | |
| 11 | UI: struttura e opzioni | 10 | |
| 12 | Diff e correzioni | 11 | |
| 13 | Avvio e packaging | 12 | ✔ prova su Windows |
| 14 | Collaudo e documentazione | 13 | ✔ documenti reali |

Le fasi 7, 8 e 9 sono indipendenti tra loro e possono essere svolte in qualsiasi ordine.
