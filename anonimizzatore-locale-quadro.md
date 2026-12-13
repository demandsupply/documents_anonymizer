# Anonimizzatore locale di documenti

## In una frase
App desktop per Windows, completamente offline, che sostituisce i dati personali nei documenti con dati finti realistici. Prima di salvare mostra un diff affiancato, così i documenti si possono analizzare con un'AI esterna senza inviare dati sensibili al provider.

## Problema e scopo
- **Problema:** per analizzare documenti con un'AI (es. Claude, ChatGPT) bisogna inviarli al provider, e con loro i dati personali e sensibili che contengono.
- **Scopo:** produrre in locale una copia anonimizzata del documento, nello stesso formato dell'originale, da usare al posto dell'originale.
- **Successo:** il documento anonimizzato non contiene dati personali, resta leggibile e coerente per l'AI e mantiene struttura e layout originali.

## Utenti
- Uso personale, un solo utente.
- Pochi file ogni tanto. Non serve elaborare più file insieme.
- Documenti in italiano e in inglese.

## Piattaforma di destinazione
- App desktop **solo Windows**.
- Distribuita come **cartella con l'exe dentro**, avviata con doppio clic. Niente installazione di Python o di altre dipendenze.
- **Schermata di caricamento** all'avvio.
- Exe non firmato: è previsto l'avviso SmartScreen al primo avvio, accettabile per uso personale.

## Stack tecnologico
- **Motore:** Python.
  - Motivo: librerie mature per modificare DOCX, XLSX e PDF mantenendo il layout. In Rust queste librerie mancano.
- **Riconoscimento:** solo pattern, dizionari e regole. **Nessun modello di AI o di machine learning locale** (esclusi sia GLiNER/ONNX sia spaCy).
- **Librerie per i formati (proposte):**
  - python-docx per DOCX
  - openpyxl per XLSX
  - PyMuPDF per PDF: licenza AGPL, accettabile per uso personale
  - modulo `csv` standard per CSV
  - lettura e scrittura testuale per TXT e MD
- **Packaging:** PyInstaller o Nuitka in modalità "cartella" (onedir), che parte più veloce dell'exe a file unico.
- **Interfaccia: PySide6 (Qt).**
  - Tutto in Python, un solo processo, packaging collaudato con PyInstaller/Nuitka.
  - Il diff affiancato in stile RubyMine va **costruito a mano**:
    - due pannelli di testo con scroll sincronizzato;
    - evidenziazioni colorate per categoria;
    - clic sulle parole per anonimizzarle o escluderle.
  - L'aspetto nativo di Windows richiede un po' di lavoro sullo stile per non sembrare datato.
- **Scartato:**
  - Rust come linguaggio del motore: mancano librerie per modificare i documenti.
  - Modelli NER locali: scelta dell'utente.
  - Tauri + Python sidecar: tre tecnologie e due processi, con un vantaggio minimo perché il motore è comunque Python.
  - Python + pywebview: diff Monaco già pronto, ma richiede HTML/JS e ha una community più piccola. L'utente preferisce restare solo in Python.

## Soluzioni esistenti
- **RedactFlow:** app web locale (Presidio + Docker) che usa token e ripristina i dati nella risposta dell'LLM.
  - Prendiamo il flusso guidato a passi.
  - Ci distinguiamo per l'app desktop leggera, i dati realistici e il layout mantenuto.
- **prompt-anonymizer:** anonimizzazione con etichette coerenti e reversibili, multilingue, con app Tauri.
  - Conferma che l'architettura Tauri + Python funziona.
  - È pensato per i prompt, non per restituire file DOCX, XLSX o PDF.
- **docs-anonymizer:** pensato per studi legali (docx, xlsx, pdf), con token e pulizia dei metadati, su uno stack Python molto simile.
  - Prendiamo la pulizia dei metadati.
  - Non supporta l'italiano e non genera dati realistici.
- **PIIPAYA:** app che usa sostituzioni realistiche e coerenti nel testo.
  - Prendiamo l'idea di coerenza narrativa.
  - Supporta pienamente solo macOS.
- **Differenziazione:** nessuna di queste mette insieme dati realistici, numeri coerenti o casuali, diff modificabile, layout mantenuto sui 6 formati, italiano e funzionamento senza modelli.

## Funzionalità

### MVP
**Input e output**
- Input: `.txt`, `.md`, `.docx`, `.xlsx`, `.csv`, `.pdf` (solo PDF nativi, niente OCR).
- Output: nuovo file con la stessa estensione e il layout originale mantenuto. Non sovrascrive mai l'originale (es. `contratto_anon.docx`).

**Selezione di cosa anonimizzare**
- Tutti i dati personali, oppure solo le stringhe, oppure solo i numeri, oppure entrambi.
- Selezione per singola categoria.
- Anonimizzazione di **termini specifici** indicati dall'utente, per esempio tutte le ricorrenze di "Valerio".

**Riconoscimento basato su pattern**
- **Con pattern e verifica del codice di controllo:** email, telefoni, IBAN, codice fiscale, P.IVA, CAP, carte di credito, URL e IP.
- **Numeri:** date nei vari formati, importi, quantità, percentuali.
- **Con dizionari:** nomi e cognomi italiani e inglesi, comuni italiani (elenco ISTAT), città estere.
- **Con regole di contesto:**
  - "Sig./Dott./Avv. + parola maiuscola" → persona
  - "nato a / residente in + parola" → luogo
  - "via/piazza/corso + …" → indirizzo
  - "… S.r.l./S.p.A./Ltd/Inc." → azienda
- **Lista personale persistente** di termini da anonimizzare sempre, che si arricchisce con l'uso.

**Sostituzione**
- Dati finti realistici.
  - Nomi, città e testi simili vengono presi da un **JSON di valori fittizi**, in ordine.
  - Se i valori del JSON finiscono, l'app avvisa l'utente e genera da sé i valori mancanti.
  - Codice fiscale, P.IVA, IBAN e gli altri codici vengono **generati dall'app**, validi e con il carattere di controllo corretto.
- Coerenza nel documento: lo stesso valore originale riceve sempre lo stesso valore finto.
- Il valore finto ha lunghezza simile all'originale, per non rompere il layout, soprattutto nei PDF.
- Due modalità per i numeri, a scelta:
  - **coerenti:** date spostate tutte dello stesso intervallo, importi moltiplicati per lo stesso fattore;
  - **fittizi:** valori casuali.

**Anteprima e correzione**
- Diff affiancato in stile RubyMine: originale a sinistra, risultato previsto a destra.
- Colori diversi per categoria, con legenda.
- Correzione manuale nel diff: clic su una parola per anonimizzarla o escluderla, e aggiunta alla lista personale.

**Flusso e preset**
- Flusso guidato a passi: carica → scegli cosa anonimizzare → anteprima/diff → correggi → salva.
- Preset salvati, per esempio "Contratti: tutto" oppure "Report: solo nomi e importi".

**Gestione specifica per formato**
- **XLSX e CSV:** anonimizzazione per colonna intera (es. "Cliente", "Città").
- **XLSX:**
  - le date sono numeri seriali;
  - formule che dipendono da celle anonimizzate: in modalità "fittizi" la formula viene sostituita dal suo valore, oppure l'app avvisa.
- **Testo spezzato:** in DOCX una parola può stare in più run di formattazione, in PDF può andare a capo. Il motore ricompone il testo per riconoscerlo e poi ridistribuisce la sostituzione.
- **Copertura completa del documento:** intestazioni, piè di pagina, note, commenti, caselle di testo, fogli nascosti.
- **Pulizia dei metadati:** autore, revisioni, commenti, proprietà del documento.

**Controlli e privacy**
- Controllo finale "fuga di dati": i valori originali trovati vengono cercati di nuovo nel file di output, con un avviso se ne restano.
- Avviso nell'app sui limiti:
  - controllare sempre il risultato;
  - i quasi-identificatori (es. "l'amministratore delegato di X nel 2023") non vengono riconosciuti in automatico.
- Nessuna connessione di rete: niente telemetria, niente aggiornamenti automatici.
- File temporanei cancellati alla chiusura.

### Versioni successive
- **Mappa di de-anonimizzazione (reversibile).** Funzionamento previsto:
  - un file JSON locale con le corrispondenze originale → finto;
  - si incolla la risposta dell'AI e l'app ripristina i valori veri, con un diff di controllo;
  - gestione delle varianti (solo cognome, maiuscole, iniziali);
  - in modalità "numeri coerenti" si possono ripristinare anche i valori calcolati dall'AI con operazioni lineari (somme, medie, differenze);
  - la mappa va protetta, per esempio con cifratura a password, e va mostrato un avviso perché non venga inviata all'AI.
- **Modalità token** (`[PERSONA_1]`) in alternativa ai dati realistici, utile insieme alla mappa.
  - Sarebbe un'opzione nella schermata di scelta: "Sostituisci con: dati realistici / etichette".
  - È possibile combinarla con i numeri coerenti: token per nomi e luoghi, numeri coerenti per importi e date.

### Scartate
- **Modelli AI/ML locali** (GLiNER, ONNX, spaCy, anche come modulo opzionale): l'utente vuole solo riconoscimento a pattern.
- **Elaborazione di più file insieme:** non necessaria.
- **OCR per PDF scansionati:** i PDF sono tutti nativi.

## Dati e integrazioni
- **Dati salvati in locale:**
  - JSON dei valori fittizi;
  - lista personale dei termini;
  - dizionari di nomi e comuni;
  - preset.
- **Nessuna integrazione esterna.** Nessun servizio di rete.
- **Da verificare:** licenze e fonti dei dizionari di nomi e cognomi. L'elenco dei comuni ISTAT è pubblico.

## Vincoli
- Solo Windows, uso personale.
- PC con 8 GB di RAM, da usare il meno possibile, e GPU integrata.
- Completamente offline.
- Nessun modello di AI locale.

## Requisiti non funzionali
- **Privacy:** nessun dato esce dal PC, file temporanei rimossi, originale mai modificato.
- **Leggerezza:**
  - exe di dimensioni contenute (stima: decine di MB);
  - avvio rapido;
  - basso consumo di RAM;
  - documenti lunghi elaborati a pezzi.
- **Fedeltà:** layout e formattazione dell'output uguali all'input.
- **Lingue dei documenti:** italiano e inglese.

## Criticità e rischi
| Rischio | Mitigazione |
|---|---|
| Senza un modello si perdono nomi, città e aziende non presenti nei dizionari e senza contesto (cognomi rari) | Regole di contesto, lista personale che cresce con l'uso, correzione manuale nel diff come passaggio centrale, selezione per colonna in XLSX/CSV |
| Parole ambigue (Rosa, Bianco, Fiore, Marino, Paris) producono falsi positivi o negativi | Peso del contesto (maiuscola, titolo, posizione), lista di esclusioni, revisione nel diff |
| Layout del PDF rotto dalla sostituzione (font ripiegato su Helvetica, testo che esce dal riquadro) | Recupero di font, dimensione, colore e posizione di ogni porzione di testo; valori finti di lunghezza simile |
| Testo spezzato in run DOCX o su più righe PDF | Ricomposizione del testo prima del riconoscimento e ridistribuzione della sostituzione |
| Formule XLSX incoerenti con i valori fittizi | Modalità coerente, oppure sostituzione della formula con il valore e avviso |
| Dati residui in metadati, intestazioni, commenti, fogli nascosti | Pulizia dei metadati, analisi di tutte le parti del documento, controllo finale "fuga di dati" |
| Valori finti non validi (codice fiscale con controllo errato) che l'AI segnala come errori | Generazione dei codici con carattere di controllo corretto |
| Avviso SmartScreen o falso positivo dell'antivirus sull'exe | Accettato per uso personale |

## Decisioni prese
- Uso personale, solo Windows, un file alla volta.
- Cartella con exe dentro e schermata di caricamento.
- Motore in Python, interfaccia PySide6 (Qt).
- Due temi grafici: **Moderno** (predefinito) e **Minimal** (scala di grigi, con il diff colorato per categoria: versione "Minimal definitivo" della bozza), con selettore in basso a destra. Bozza: https://claude.ai/artifact/HVoWSn7G5aDAZvX34ZDE6Y
- Riconoscimento solo a pattern, dizionari e regole. Niente modelli AI/ML.
- Dati finti realistici, con JSON per nomi e luoghi e codici generati dall'app.
- Numeri: modalità coerente o fittizia, a scelta dell'utente.
- Diff affiancato con correzione manuale e possibilità di indicare termini specifici.
- Accettate tutte le funzionalità proposte:
  - flusso guidato;
  - pulizia dei metadati;
  - controllo "fuga di dati";
  - lunghezza simile;
  - colori per categoria;
  - preset;
  - anonimizzazione per colonna;
  - avviso sui limiti;
  - gestione del testo spezzato;
  - gestione delle formule;
  - copertura completa del documento;
  - nessuna rete;
  - motore separato dall'interfaccia.
- Mappa di de-anonimizzazione e modalità token rimandate a una versione futura.
- Valori del JSON esauriti: l'app avvisa e genera i valori mancanti.

## Domande aperte
- **Struttura del JSON dei valori fittizi** (categorie, campi, elenchi separati per italiano e inglese): da definire nel piano.
- **Fonti e licenze dei dizionari di nomi e cognomi:** il piano deve prevedere un'attività di ricerca dedicata.

## Prossimo passo
Stesura del piano d'implementazione.
