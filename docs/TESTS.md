# Verifiche

## T19 — Font e schede progetto (25 novembre 2026)

Rimossi i tre avvisi del detector: il font dell’interfaccia ora usa la famiglia di sistema senza forzare Inter, il piè di pagina PDF usa `sans-serif` e le schede progetto hanno un bordo sottile coordinato invece del bordo superiore spesso. Il detector Impeccable non segnala più antipattern (`assets/app.css`). La suite `browser_projects_workspace.py` ha superato **26 controlli**; layout desktop/mobile ispezionato.

Preparato `scripts/migrate-preview-db-to-system.sh` per trasferire la copia locale al MariaDB di sistema. La migrazione richiede privilegi root e non è stata eseguita da questo account: sudo interattivo richiede la password dell’utente amministratore.

## T18 — Movimento ridotto e stabile (25 novembre 2026)

**153 controlli browser superati** (`browser_motion.py`: 40; `browser_experience.py`: 113) con Chrome headless su viewport mobile e desktop. Le suite confermano che le pagine non avviano animazioni d’ingresso o loop decorativi, l’illustrazione resta ferma, scroll e interazioni restano usabili, la preferenza di movimento ridotto si aggiorna senza errori e la stampa/PDF non anima.

Rimosse le animazioni staggered delle schede, l’orbita continua e l’inclinazione che inseguiva il puntatore. Restano solo transizioni brevi per hover, apertura dei dettagli e messaggi di stato. Suite lanciate con `PYTHONPATH=/tmp/preventivi-qa-python python3 tests/run-isolated.py browser_motion.py` e lo stesso comando con `browser_experience.py`. Screenshot aggiornati in `/tmp/preventivi-qa-artifacts/motion` e `/tmp/preventivi-qa-artifacts/experience`; anteprime desktop e mobile ispezionate.

## T17 — Sicurezza sessioni e anteprima locale (25 novembre 2026)

**613 controlli superati** sulle modifiche correnti: integrazione HTTP con base path vuoto, in `/area/strumenti` e sotto `/`; sicurezza, brand/form, dashboard, preventivi, workspace progetti, UI compatta e sync roadmap individuale. L’integrazione ora verifica cambio password, rotazione della sessione corrente e invalidazione delle altre sessioni. Suite eseguite con `tests/run-isolated.py`, dati e sessioni temporanei; Playwright/Chrome e relativi adattatori QA restano in `/tmp`.

Verificata una risposta HTTP 200 sia con il server PHP di sviluppo sia attraverso Apache su `http://preventivi.local/`. La configurazione privata `config/local.php` punta a un’istanza MariaDB dedicata su `127.0.0.1:3307`, separata dal servizio di sistema e dai dati di produzione; il vhost Apache è attivo.

Il servizio MariaDB di sistema non era accessibile con l’account di lavoro (`mariadb -uroot` negato e sudo non disponibile in modo non interattivo), quindi per la preview è stata scelta un’istanza isolata. Nessun deploy o accesso a database/configurazioni di produzione.

## T15 — Sync collettivo, toolbar e motion automatico (17 novembre 2026)

**388 controlli e 8 gruppi di verifica del prompt superati**, con Playwright/Chrome headless, PHP e MariaDB su istanze temporanee; nessuna configurazione personale letta o dato reale modificato. I risultati T14 sotto descrivono la versione iniziale con switch, sostituita da T15.

| Suite | Esito |
| --- | --- |
| `bulk_roadmap_sync.py` | 109 controlli HTTP/API: sessione, POST, CSRF, ID, sospesi, contatori, idempotenza, errori sanitizzati, lock, sessione rilasciata e dati/flash preservati |
| `browser_projects_workspace.py` | 24 controlli: toolbar, 11 progetti, batch di quattro Git con errore parziale, coda sequenziale, filtri, doppio invio, reload, storage negato e stop su rete/sessione/risposta invalida |
| `browser_motion.py` | 39 controlli: assenza switch, vecchio opt-out ignorato, preferenza del dispositivo anche dinamica, layout e PDF A4 |
| `browser_compact.py` | 88 regressioni: schede, ricerca, form, aperture, viewport 320/390/768/1440 e touch tablet |
| `manual_roadmap_sync.py` | 91 regressioni HTTP/browser del sync individuale, errori e task assenti |
| `remember_sort.py` | 37 regressioni accesso ricordato e ordinamento nativo |
| `browser_roadmap_prompt.py` | 8 gruppi: testo canonico, copia riuscita/rifiutata/API assente a 390/1440 px e risorsa mancante |

Comandi con Python/Playwright e Chromium disponibili nell’ambiente di test:

```bash
python3 tests/run-isolated.py bulk_roadmap_sync.py
PREVENTIVI_TEST_BASE_PATH=/area/strumenti python3 tests/run-isolated.py browser_projects_workspace.py
python3 tests/run-isolated.py browser_motion.py
python3 tests/run-isolated.py browser_compact.py
python3 tests/run-isolated.py manual_roadmap_sync.py
python3 tests/run-isolated.py remember_sort.py
python3 tests/run-isolated.py browser_roadmap_prompt.py
```

Nell’ambiente corrente Chrome è stato selezionato con l’adattatore temporaneo `/tmp/preventivi-motion-browser/sitecustomize.py` e Playwright con `PYTHONPATH=/tmp/preventivi-motion-browser:/tmp/preventivi-motion-python`. Il vecchio test prompt con `--dump-dom` andava in timeout; è stato convertito a Playwright mantenendo le otto verifiche originali, tutte superate. Queste dipendenze restano fuori dall’applicazione distribuita.

Screenshot desktop/mobile in `/tmp/preventivi-qa-artifacts/projects-workspace/`, motion/PDF in `/tmp/preventivi-qa-artifacts/motion/`; ispezionati toolbar, schede e riepilogo batch. Corretti e riverificati il comando prompt sotto 44 px su tablet touch e il link a un esito nascosto dai filtri con storage negato. Controlli sintattici PHP/JS/Python e diff pulito; roadmap validata col parser dell’app. Limiti: API remota simulata, nessun collaudo del batch sulla VPS/Tunnel, Safari/Firefox o dispositivi fisici. Nessun deploy o migrazione. Cinque file runtime: **index.php**, **app/repository-sync.php**, **app/views/projects.php**, **assets/app.js**, **assets/app.css**; conservare le dipendenze dei rilasci precedenti.

## T14 — Motion graphics (17 novembre 2026)

**147 controlli superati:** 41 in `browser_motion.py`, 88 regressioni in `browser_compact.py`, 18 controlli in `browser_quotes.py`. Esecuzione con Playwright Python e Google Chrome headless già installato, selezionato con un adattatore temporaneo in `/tmp`. Le dipendenze QA sono state installate soltanto in `/tmp`; nessun pacchetto aggiunto al runtime. Ogni suite ha usato il runner isolato, con copia dei sorgenti, database, sessioni e servizi temporanei, senza leggere `config/local.php` personale.

Comandi per ripetere in un ambiente Python con Playwright e il suo Chromium disponibili:

```bash
python3 tests/run-isolated.py browser_motion.py
python3 tests/run-isolated.py browser_compact.py
python3 tests/run-isolated.py browser_quotes.py
PREVENTIVI_TEST_BASE_PATH=/area/strumenti python3 tests/run-isolated.py browser_motion.py
```

Verificati avvio degli effetti consentiti, arresto immediato da tastiera, scelta conservata dopo reload/navigazione, precedenza e cambi della preferenza di sistema, storage negato e JavaScript disabilitato. Conteggi, importi e valori reali di progress restano corretti. Viewport 320/390/768/1440 senza overflow; comando motion di almeno 44 px su mobile, navigazione inferiore, touch emulato e schede native apribili. Regressioni su 24 progetti, ricerca, form, memoria delle aperture, righe dei preventivi e arrotondamenti. Stampa priva di effetti e controllo motion; PDF A4 e multipagina con totali e numerazione corretti. Zero errori JavaScript rilevati. Sintassi JS/Python e `git diff --check` corretti; roadmap accettata da `roadmap_parse()` con 32 ID.

Screenshot fittizi desktop/mobile e PDF in `/tmp/preventivi-qa-artifacts/motion/`; ispezionati anche gli screenshot delle schede progetti e dell’accesso. La suite motion è stata rieseguita nella sottocartella `/area/strumenti` dopo la rifinitura del form di accesso. Limiti: nessun collaudo Safari/Firefox, dispositivi fisici o misurazione del consumo batteria. Nessun deploy. Per questo intervento i soli file runtime sono **assets/app.css** e **assets/app.js**; il versionamento degli asset e del service worker tramite filemtime è già presente.

Il 18 ottobre 2026 sono stati verificati PHP 8.3.6 e MariaDB con un'istanza temporanea eseguita dall'utente `dev`, socket e dati in `/tmp`, porta 3307. Nessun dato del servizio MariaDB di sistema è stato utilizzato.

## Esiti reali

- Sintassi PHP corretta per bootstrap, azioni e configurazione esempio.
- 20 controlli HTTP superati: primo avvio, creazione amministratore, CSRF, escaping HTML, cliente, preventivo e totale IVA, numero duplicato, dettaglio stampabile, progetto, task, completamento task, vincoli di eliminazione cliente, impostazioni, dashboard, logout, login errato e valido, modifica preventivo, array annidati quantità, array nel campo action, eliminazione task.
- Accesso diretto a bootstrap, azioni e configurazione esempio: HTTP 404, anche sul server PHP che non interpreta `.htaccess`.
- Esportazione con `mariadb-dump` e importazione in database nuovo riuscite. Query dopo ripristino: **1 amministratore, 1 cliente, 1 preventivo, 1 progetto, 2 righe preventivo, 6 impostazioni**; imponibile **350,00 €**, totale IVA 22% **427,00 €**.

Non è stato effettuato un test visivo con browser automatizzato. Il server PHP di sviluppo non verifica le regole Apache/OpenLiteSpeed: occorre verificare sul server finale che `config/local.php`, schema SQL e documentazione non siano accessibili via HTTP. Il blocco dei tentativi login è conservato nella sessione e può essere aggirato eliminando i cookie; prima di esporre l'applicazione pubblicamente aggiungere limitazione persistente dei tentativi e/o protezione a livello server.

## Ripetere le verifiche HTTP

Usare esclusivamente un database temporaneo vuoto. Lo script crea l'amministratore e dati di test; non deve essere eseguito contro dati personali o produzione. Richiede Python 3 senza pacchetti aggiuntivi.

1. Crea una directory temporanea con `mktemp -d /tmp/studio-db.XXXXXX` e inizializza i dati tramite `mariadb-install-db --datadir=PERCORSO --auth-root-authentication-method=normal --skip-test-db`.
2. Avvia come utente corrente `mariadbd --datadir=PERCORSO --socket=PERCORSO/mysql.sock --port=3307 --bind-address=127.0.0.1 --pid-file=PERCORSO/mysql.pid --log-error=PERCORSO/mysql.log`. Non usare il datadir del servizio di sistema.
3. Connettiti usando `mariadb --socket=PERCORSO/mysql.sock -uroot`, crea un database temporaneo, un utente temporaneo con password scelta per il test e concedi solo i permessi su quel database. Importa `database/schema.sql`.
4. In una **copia separata** del progetto, crea `config/local.php` con host `127.0.0.1`, porta `3307`, database e utente temporanei, base path `/preventivi`. Non sovrascrivere la configurazione reale.
5. Dalla cartella superiore della copia `preventivi`, avvia `php -S 127.0.0.1:8091`.
6. Esegui dalla copia del progetto:

```bash
PREVENTIVI_TEST_BASE_URL=http://127.0.0.1:8091/preventivi \
PREVENTIVI_TEST_DISPOSABLE=1 python3 tests/integration.py
```

Per la verifica dump/import, esporta il database temporaneo con `mariadb-dump --socket=PERCORSO/mysql.sock -uroot NOME_DB > /tmp/studio-test.sql`, crea un secondo database temporaneo e importa il file. La query usata per il confronto è:

```sql
SELECT (SELECT COUNT(*) FROM users) admin,
       (SELECT COUNT(*) FROM clients) clients,
       (SELECT COUNT(*) FROM quotes) quotes,
       (SELECT COUNT(*) FROM projects) projects,
       (SELECT COUNT(*) FROM quote_items) items,
       (SELECT COUNT(*) FROM settings) settings;
SELECT SUM(quantity * unit_price) subtotal FROM quote_items;
```

Alla fine arresta il server PHP e MariaDB temporanei, rimuovi la configurazione di test, il dump e i dati temporanei. I dump contengono informazioni riservate e non vanno caricati nella public_html.

## Installazione Apache locale

18 ottobre 2026: dopo setup eseguito dall’utente, verificati HTTP 200 su `/preventivi/` (pagina creazione admin) e asset CSS/JS. HTTP 403 per config/local.php, config/example.php, app/bootstrap.php, app/actions.php, database/schema.sql, docs/DEPLOY.md, AGENTS.md, .gitignore e scripts/setup-local.sh. Verifica in sola lettura; nessun dato di test creato nel database definitivo.

18 ottobre 2026: l’utente conferma account amministratore creato e pagine aperte e verificate nel browser. Questa conferma riguarda la navigazione generale; prove specifiche di righe dinamiche, arrotondamenti, stampa PDF e layout mobile ancora da confermare.

## T05 — Browser e stampa (18 ottobre 2026)

Chromium headless installato per il collaudo via Playwright Python. Il runner `tests/run-isolated.py` crea una copia dei sorgenti (escludendo la configurazione reale), un database MariaDB e un server PHP su porte locali temporanee; li arresta e rimuove al termine anche in caso di errore. Non usa il database di sistema o credenziali personali.

Riproduzione nell’ambiente corrente:

```bash
PYTHONPATH=/tmp/preventivi-browser-tools python3 tests/run-isolated.py
python3 tests/run-isolated.py integration.py
```

Requisiti del collaudo: Python 3, PHP/PDO MySQL, mariadb-install-db, mariadbd e client mariadb; per il primo comando occorrono inoltre Playwright Python e il suo Chromium (`python3 -m playwright install chromium` nell’ambiente Python scelto). Le dipendenze browser non sono richieste dall’app sulla VPS. La cartella `/tmp/preventivi-browser-tools` è temporanea: se rimossa, reinstallare Playwright in un ambiente Python dedicato e aggiornare PYTHONPATH o usare il relativo interprete.

**Esito: 14 controlli browser superati**, più i 20 controlli di regressione HTTP:

- Aggiunta/rimozione righe e reset dell’ultima riga con ricalcolo.
- Importi standard, IVA 22%, zero e frazionaria.
- Arrotondamento per riga nei casi al mezzo centesimo: 1,005 + 2,675 + 1,255 unità a 1 € producono 4,95 € di imponibile, IVA 1,09 € e totale 6,04 €.
- Coerenza dei totali prima/dopo salvataggio e riapertura delle tre righe.
- Pulsante stampa collegato a window.print; modalità print priva di navigazione e comandi.
- PDF generato e controllato con pdfinfo/pdftotext: una pagina A4 con le tre righe e totale 6,04 €. Screenshot del form e del layout print ispezionati.
- Rifiuto server di quantità sotto 0,001 o con precisione eccessiva, prezzo con oltre due decimali e IVA con oltre due decimali.
- Nessun errore JavaScript.

Correzione: il precedente Math.round su numeri binari produceva 4,93 € nell’anteprima del caso sopra. Il JavaScript ora usa interi BigInt in millesimi per quantità e centesimi per prezzi, arrotonda ogni riga e poi l’IVA. Il server rifiuta precisioni non supportate, evitando normalizzazioni silenziose dopo il salvataggio. Il campo IVA dichiara step 0,01 e limiti 0–100 nel form.

Artefatti fittizi dell’ultimo test in `/tmp/preventivi-qa-artifacts/`: quote-editor.png, quote-print.png, preventivo-t05.pdf. Non includerli nel rilascio. Il layout mobile e la dashboard restano oggetto di T07; le protezioni di T08 e i controlli reali sulla VPS restano aperti.

## T07 — Dashboard e navigazione responsive (18 ottobre 2026)

Eseguito `tests/browser_dashboard.py` con Chromium headless su database e applicazione temporanei tramite il runner isolato. Dimensioni viewport: 320×900, 390×900, 768×900 e 1440×900. Il collaudo riguarda viewport simulati nel browser desktop, non dispositivi fisici.

```bash
PYTHONPATH=/tmp/preventivi-browser-tools python3 tests/run-isolated.py browser_dashboard.py
```

**135 controlli superati, zero fallimenti nelle asserzioni finali.** Verificati:

- Dashboard vuota con contatori a zero e messaggi introduttivi; stati vuoti di clienti, preventivi e progetti.
- Cinque destinazioni della navigazione cliccabili a ogni larghezza, sezione attiva e `aria-current="page"` unico.
- Dashboard popolata con un cliente, preventivo accettato di 1.506.172,83 € IVA inclusa e una bozza esclusa dal valore accettato; conteggio di un progetto attivo su tre stati; due task aperti con quello completato escluso e task con scadenza ordinato prima del task senza scadenza.
- Accesso al dettaglio dal preventivo recente e menu Preventivi attivo nel dettaglio.
- Assenza di overflow orizzontale della pagina in dashboard e sezioni, anche con riferimenti lunghi senza spazi. Le tabelle larghe scorrono nel proprio contenitore.
- Logout visibile a tutte le larghezze, logout effettivo a 390 px e ritorno al login anche tentando nuovamente la dashboard.
- Nessun errore JavaScript.

Difetti riprodotti e corretti: pulsante logout nascosto dal footer mobile; schede/grid allargate dalla dimensione minima dei contenuti; dettagli dei task uniti al titolo; tabella dettaglio preventivo più larga dello schermo a 320 px. Il footer mobile ora mostra un’uscita compatta, le griglie possono restringersi e i riferimenti lunghi vanno a capo. Le schede statistiche diventano a colonna singola sotto 361 px; menu e tabella mantengono lo scorrimento locale. Sidebar scorrevole anche quando la sua altezza disponibile è ridotta.

Screenshot di stati vuoti, dashboard popolata e progetti per le quattro larghezze in `/tmp/preventivi-qa-artifacts/t07/`; ispezionati layout desktop e mobile. Collaudo di regressione T05 rieseguito dopo le modifiche CSS/HTML: 14 controlli superati e PDF A4 generato. Nessuna modifica alla configurazione o ai dati dell’installazione personale. Il runner ha arrestato i servizi temporanei e rimosso la copia/DB di test.

## T08 — Sicurezza e portabilità (18 ottobre 2026)

Eseguiti 28 controlli in `tests/security.py` sulla copia isolata in `/preventivi`. La suite funzionale da 26 controlli è stata eseguita anche con base path vuoto (radice) e `/area/strumenti`; i due controlli aggiunti verificano path cookie e configurazione Secure quando PHP riceve HTTPS=on. HTTPS/TLS della VPS non è stato ancora verificato.

```bash
python3 tests/run-isolated.py security.py
PREVENTIVI_TEST_BASE_PATH=/area/strumenti python3 tests/run-isolated.py security.py
PREVENTIVI_TEST_BASE_PATH=/ python3 tests/run-isolated.py security.py
```

Il runner ora isola anche i file sessione PHP, usa 4 worker PHP per il test sicurezza e arresta l’intero gruppo di processi temporanei. Non legge la configurazione reale. Per evitare attese artificiali di 15 minuti/8 ore, il test modifica solo record DB e timestamp delle sessioni nella copia temporanea tramite PHP CLI; nessun endpoint o parametro di test è presente nell’applicazione distribuita.

Verificati cookie HttpOnly/SameSite e path, flag Secure con HTTPS=on, no-store/CSP/anti-frame, rigenerazione ID al setup/login, unico amministratore, rifiuto ID inventati, blocco operazioni anonime e CSRF, routing malformato, logout e replay di vecchie sessioni, 5 tentativi con 5 cookie jar/email/header X-Forwarded-For diversi, blocco del sesto anche con password corretta, scadenza del blocco e reset al successo, timeout inattività e assoluto, rotazione periodica e invalidazione di vecchi token. Otto tentativi realmente concorrenti con cookie distinti e 4 worker: esattamente 5 password verificate e 3 richieste bloccate.

La limitazione persistente usa righe nella tabella settings esistente con upsert e lock InnoDB: nessuna migrazione e nessun cambiamento a dati aziendali o credenziali reali. I dati interni non compaiono nelle impostazioni aziendali. La vecchia limitazione solo per sessione descritta nelle prime verifiche è stata sostituita da questa implementazione.

Regressioni sul codice aggiornato: 20 test HTTP, 14 test browser preventivi/PDF, 135 test dashboard/mobile superati. Sintassi PHP verificata. Apache reale in sola lettura: app/CSS/JS HTTP 200; 13 percorsi interni/backup HTTP 403, fra cui configurazione, auth.php, bootstrap/azioni, schema, docs, AGENTS, file nascosti, script, test Python, .bak, suffisso ~ e .save. Verificati gli header delle pagine; nessun tentativo di login fallito o scrittura sui dati personali effettuato durante questi controlli.

Pacchetto rigenerato e controllato in `/tmp/preventivi-release.zy4dac`: esattamente 10 file runtime, inclusi auth.php e protezioni, senza config/local.php, dump, script o documenti. Nessun upload VPS. Restano a T10 le verifiche sul server OpenLiteSpeed reale, HTTPS e configurazione proxy/caching.

## Estensioni precedenti a T10: logo e progetti/task

Comando:

```bash
PREVENTIVI_TEST_LEGACY_SCHEMA=1 PYTHONPATH=/tmp/preventivi-browser-tools python3 tests/run-isolated.py browser_features.py
```

Il runner importa tests/fixtures/schema-v1.sql in un MariaDB temporaneo, crea cliente/progetto/task vecchi, applica due volte la migrazione 001 e controlla che collegamenti e task completati/da fare siano conservati. Poi pulisce soltanto le fixture temporanee e collauda le nuove funzioni su una copia. L’installazione personale non viene utilizzata per i dati di prova.

**29 controlli feature superati**, con creazione dal vero form di un progetto personale senza clienti, modifica, indicazione Personale, quote selector disabilitata e rifiuto server di un preventivo cliente su progetto personale. Riprodotto il precedente caso di cliente selezionato e preventivo vuoto: il progetto ora si salva. Task creato in corso, completato e riaperto; contatori e badge dashboard coerenti.

Upload effettivo PNG trasparente via browser; endpoint autenticato PNG valido, proporzioni 600×140 conservate, singolo file generato. SVG con script rifiutato senza sovrascrivere il logo precedente, sostituzione con pulizia del file vecchio, rimozione del riferimento e del file. PDF generato con logo; pdfimages conferma immagine 600×140 e maschera alpha incorporati. Dopo rimozione il preventivo è stampabile senza logo. Progetti/impostazioni entro il viewport a 320/390/768/1440 px e nessun errore JS. Screenshot e PDF in /tmp/preventivi-qa-artifacts/features.

Regressioni rieseguite sul codice aggiornato: 20 HTTP, 28 sicurezza, 14 preventivi/PDF, 135 dashboard/mobile, tutte superate. Lint PHP e bash degli script superati. Apache reale: storage, loghi, view e SQL della migrazione HTTP 403. L’utente ha eseguito l’upgrade locale; verificati schema e permessi storage/logos dev:www-data 2770. Nessun logo o progetto di prova inserito nel database personale. Pacchetto rigenerato in /tmp/preventivi-release.KbaBxK; eventuale logo personale futuro va incluso rigenerando ancora il pacchetto.

## Rifiniture progetti, storico descrizioni e branding

```bash
PYTHONPATH=/tmp/preventivi-browser-tools python3 tests/run-isolated.py browser_refinements.py
```

**34 controlli dedicati superati**. Scheda singola a larghezza piena a 320/390/768/1440 px; più progetti impilati anziché affiancati. Archivio descrizioni disponibile nei preventivi successivi, righe iniziali e dinamiche collegate alla datalist, testo libero e prezzo indipendente. Voci con apici e markup conservate tramite escaping; import di una riga preesistente collaudato in copia, persistenza dopo modifica/eliminazione, rollback su numero duplicato e deduplica case/spazi verificati.

Logo aziendale caricato visibile nella sidebar alle quattro larghezze, testo Studio sostituito, link alla dashboard funzionante e nessun overflow. Rimozione logo ripristina un fallback leggibile. Favicon WebP disponibile localmente e dichiarata su login/setup. Nessun errore JS. Screenshot desktop/mobile in /tmp/preventivi-qa-artifacts/refinements ispezionati.

Regressioni: 14 preventivi/PDF, 29 logo/progetti/task, 20 HTTP, 28 sicurezza, 135 dashboard/mobile superate. Sintassi PHP verificata; favicon locale risponde HTTP 200 image/webp. Eseguito backfill sul DB locale in transazione: aggiunti soltanto record nello storico, preventivi e righe conservati. Package rigenerato in /tmp/preventivi-release.5cbiO3; nessun trasferimento VPS effettuato.

## Gestione voci e layout progetti

```bash
PYTHONPATH=/tmp/preventivi-browser-tools python3 tests/run-isolated.py browser_library.py
```

23 controlli dedicati superati: pagina raggiungibile dai preventivi, aggiunta/rinomina/rimozione descrizioni, preventivo precedente invariato, assenza di ricomparsa della voce vecchia dopo salvataggio di quel preventivo, ripristino tramite aggiunta esplicita, protezione CSRF e rifiuto chiavi di altri namespace settings. Verificati riepilogo/barra su tre task con un completato, modulo nuovo task chiuso e funzionamento dopo apertura/salvataggio. Gestione voci e progetti entro il viewport a 320/390/768/1440 px, nessun errore JS. Screenshot in /tmp/preventivi-qa-artifacts/library ispezionati.

I test precedenti di creazione task sono stati aggiornati per aprire esplicitamente il nuovo pannello prima di compilare i campi. Non sono richieste migrazioni o nuovi privilegi DB. Pacchetto rigenerato in /tmp/preventivi-release.PN84GZ; include app/views/quote-items.php e helper aggiornati.

Regressioni finali su questa versione: 29 logo/progetti/task, 34 rifiniture storico/branding, 20 HTTP, 28 sicurezza, 14 preventivi/PDF e 135 dashboard/mobile superati. Lint PHP superato. I test usano applicazione, database e sessioni temporanei; nessuna modifica ai dati personali.

## Richiami automatici e configurazione FTP-sync

`tests/browser_autocomplete.py`, eseguito con il runner isolato e Playwright, ha superato 20 controlli: comparsa durante digitazione e filtro, selezione mouse, frecce/Invio e freccia su iniziale, ricerca con case/accenti, Esc/Tab e click esterno, testo libero, contenuti con markup trattati come testo, righe nuove e selezione touch a 320/390/768/1440 px con popup dentro il viewport. Nessun errore JS. Screenshot desktop in /tmp/preventivi-qa-artifacts/autocomplete ispezionato. Regresioni: 34 storico/branding e 14 preventivi/PDF superate. Un primo avvio del DB temporaneo in parallelo è fallito prima del test PDF; la ripetizione isolata è riuscita.

`tests/ftp-config.cjs` usa is-ignored.js dell’estensione installata lukasz-wronski.ftp-sync 0.3.9 e ha superato 108 casi su percorsi relativi, locali assoluti e remoti. Verificati inclusione di runtime/.htaccess/loghi e blocco di config locale, documenti, DB, script, test, backup, file nascosti e temporanei. JSON valido, password vuota, auto-upload e watcher generati disattivati. Controllato file locale 0600 e presenza modello/template workspace. Nessuna connessione, credenziale reale o upload usato nel collaudo. Guida operativa in docs/FTP-SYNC.md.

18 ottobre 2026, verifica post-pubblicazione: suite sicurezza aggiornata 29/29 superati, incluso rifiuto di sessione con app_context di un’altra applicazione. Test solo in copia/DB temporanei. Upload/import VPS riferiti dall’utente; URL richiesto, verifiche remore e configurazione server non ancora eseguite. Dettagli in SECURITY-REVIEW.md.

18 ottobre 2026: verifica anonima di https://app.example.com/preventivi/ completata. Login su 8 viste riservate, 20 percorsi interni/backup 404; cookie e no-store presenti, HTTP→HTTPS confermato. Rilevata differenza CSP (solo upgrade-insecure-requests) e X-Frame-Options (SAMEORIGIN) rispetto agli header locali: vedi SECURITY-REVIEW.md per correzione e limiti. Nessuna credenziale o POST inviati, nessuna lettura di dati autenticati.


## Sincronizzazione roadmap Gitea — 12 novembre 2026

Comandi eseguiti su copie dell’app con MariaDB, sessioni e server temporanei:

```sh
PYTHONPATH=/tmp/preventivi-browser-tools python3 tests/run-isolated.py roadmap_sync.py
python3 tests/run-isolated.py integration.py
python3 tests/run-isolated.py security.py
```

Esito: **66 controlli dedicati + 20 HTTP + 29 sicurezza superati**. La nuova suite usa un mock Gitea locale con credenziali di test, mai la configurazione personale. Verifica parser e limiti UTF-8, ID sensibili alle maiuscole incluso `0`, marcatori, checkbox/stati, autenticazione Gitea/Access e codifica branch/percorso, idempotenza e rinomina, scomparsa/ritorno di task, errori API e JSON, redirect senza inoltro credenziali, dry-run senza scritture, connessioni disabilitate e rifiuto di cambi sorgente impliciti. Lock contesi impediscono sync/salvataggio/scollegamento concorrenti. Un test con due processi PHP verifica che una mutazione manuale attenda un task non ancora committed dall’importazione, rifiuti la modifica dopo il commit del link Git e non invochi la callback. Le azioni costruite a mano e i controlli CSRF non modificano i task importati; i manuali restano modificabili.

Chromium a 390/1440 px: form Git aperto e salvataggio, titolo lungo con markup trattato come testo, task importato senza comandi di modifica, avanzamento senza task assenti, nessun overflow o errore JavaScript. Screenshot `/tmp/preventivi-qa-artifacts/roadmaps/projects-390.png` e `projects-1440.png` ispezionati. Disconnessione conserva tutti i task. La migrazione 002 è ripetibile ed è stata anche applicata a uno schema temporaneo privo delle nuove tabelle, preservando i task; senza migrazione la UI e le azioni manuali funzionano.

La prima regressione sicurezza ha rilevato che il bootstrap CLI saltava anche l’impostazione dei cookie usata dalla verifica HTTPS; corretto mantenendo i parametri cookie e saltando soltanto avvio sessione/header in CLI. Suite sicurezza finale 29/29. Dopo l’aggiunta della transazione per le mutazioni manuali, rieseguiti i 20 controlli HTTP e i 66 dedicati con esito positivo. Nessun dato reale modificato. Le prove locali non verificano Tunnel/Access/Gitea dell’utente né PHP/HTTPS sulla VPS; migrazione reale e cron restano da attivare.

Verifiche finali: lint degli otto file PHP nuovi/modificati, sintassi Python e bash, `git diff --check` superati. Pacchetto runtime rigenerato: helper/view e unico script cron presenti e identici ai sorgenti, `--help` eseguibile dal pacchetto, configurazione locale, database, documenti e impostazioni IDE esclusi. Nessun trasferimento remoto.

## Selettore dinamico repository — 12 novembre 2026

`PYTHONPATH=/tmp/preventivi-browser-tools python3 tests/run-isolated.py repository_picker.py`: **86 controlli superati** con mock Gitea e DB/config/sessioni temporanei. Verificati rifiuto anonimi, metodo, CSRF e pagine non valide prima di contattare Gitea; JSON minimo senza dati remoti extra o segreti; pagine brevi 2+1+0 senza troncare il catalogo; credenziali Gitea/Access inviate soltanto dal server; errori HTTP, HTML e JSON sanitizzati; nessuna scrittura DB per elenco o selezione.

Chromium a 390/1440 px: caricamento all’apertura, filtro e ulteriori pagine preservando selezione, catalogo condiviso fra schede senza richieste duplicate, aggiornamento della prima pagina, collegamento corrente assente dal catalogo conservato, compilazione e salvataggio, inserimento manuale dopo errore di autenticazione, errore di rete con recupero e label con markup mostrate come testo. Nessun overflow o errore JS. Durante review corretto un suggerimento branch rimasto legato alla scelta precedente: ora passa da main a develop cambiando repository, conserva un branch scritto dall’utente e ripristina il branch vuoto salvato tornando alla sorgente originale. Tutti e tre i casi coperti a entrambe le larghezze. Screenshot `/tmp/preventivi-qa-artifacts/repository-picker/projects-390.png` e `projects-1440.png` ispezionati.

Regressioni dopo refactor del client HTTP: 66 controlli sincronizzazione, 20 HTTP e 29 sicurezza superati. Nessuna nuova migrazione. L’utente riferisce deploy e migrazione 002 sulla VPS; questo collaudo non ha contattato Gitea reale né modificato dati personali o configurazione remota.


## Pulsante Sincronizza Git — 12 novembre 2026

`PYTHONPATH=/tmp/preventivi-browser-tools python3 tests/run-isolated.py manual_roadmap_sync.py`: **74 controlli superati**. La suite usa app, DB, sessioni, configurazione e mock Gitea temporanei. Verifica accesso e CSRF, ID mancanti/array/non esistenti, GET senza mutazioni, prima importazione con stati/is_done coerenti, conteggi reali, rinomina con identità conservata, assenti senza cancellazione, task manuali intatti e POST ripetuti senza duplicati. Il redirect GET non legge nuovamente Gitea. Errori di autenticazione, HTML/JSON e formato roadmap conservano l’ultima importazione, senza esporre segreti. Connessione sospesa, configurazione assente e lock conteso impediscono la richiesta remota quando appropriato. Titoli con markup sono mostrati come testo.

Chromium 390/1440 px: pulsante subito disponibile fuori dai details, submit reale con stato busy, testo Sincronizzazione… e blocco doppi submit; ritorno alla scheda e aggiornamento di riepilogo, data e avanzamento. Refresh successivo senza nuova importazione. Pulsanti disabilitati per sospensione/configurazione assente, nessun pulsante sui progetti senza Git. Nessun overflow o errore JS. Screenshot `/tmp/preventivi-qa-artifacts/manual-roadmap-sync/projects-390.png` e `projects-1440.png` ispezionati. La verifica dello stato durante il submit è stata corretta nella fixture per osservarlo prima della navigazione; le modifiche di configurazione del test usano un wrapper stabile e dati JSON temporanei per evitare l’opcode cache del server PHP.

Regressioni finali: **66 sincronizzazione + 20 HTTP + 29 sicurezza superati**. Lint PHP/JavaScript e `git diff --check` superati; pacchetto runtime con i quattro file aggiornati verificato senza configurazione privata. Nessuna nuova migrazione. Nessun dato personale, cron o file VPS modificato: il collegamento Gitea reale resta da collaudare dopo il trasferimento dell’utente.


## Percorsi roadmap e prompt breve — 12 novembre 2026

`PYTHONPATH=/tmp/preventivi-browser-tools python3 tests/run-isolated.py roadmap_paths.py`: **71 controlli superati**. Tutti i dati sono copie temporanee con mock Gitea. Verificati priorità `docs/roadmap.md`, fallback a `ROADMAP.md` esclusivamente su 404, branch e percorsi con maiuscole/Unicode, percorso legacy esplicito, errore se entrambi mancano. Autenticazione/rete/JSON/base64/formato non validi fermano la ricerca senza perdere task, hash o data dell’ultima importazione riuscita. Un blocco valido vuoto segnala i task assenti senza cercare un’altra fonte.

Cambio automatico/custom senza duplicare task o perdere link; salvataggio preserva l’ultima importazione e resetta metadati obsoleti, mentre cambio proprietario/repository/branch resta protetto. POST con modalità non valida/array, percorso custom vuoto o non sicuro e CSRF errato non scrivono né leggono Gitea. Browser Chromium a 390/1440 px: nuovo collegamento automatico, ingranaggio, validazione custom, anteprima letterale, salvataggio e ricaricamento, ritorno automatico, layout senza overflow e nessun errore JavaScript. Provati anche salvataggio custom e ritorno automatico senza JavaScript. Screenshot `/tmp/preventivi-qa-artifacts/roadmap-paths/projects-390.png` e `projects-1440.png` ispezionati.

Regressioni: **66 sync + 86 selettore + 74 sync manuale + 20 HTTP + 29 sicurezza**, tutte superate: **346 controlli totali**. Lint PHP/JavaScript, compilazione Python e `git diff --check` superati. Le dipendenze browser mancanti sono state ripristinate soltanto in `/tmp/preventivi-browser-tools`, usando la cache browser esistente. Prompt riletto per preservare attività aperte, dipendenze, limiti e ID stabili durante la potatura dei completati consolidati; nessuna roadmap esterna modificata. Nessuna nuova migrazione o modifica delle esclusioni SFTP; VPS e Gitea reale restano da collaudare dopo il trasferimento dell’utente.


## T09p — UI/UX e task residui (12 novembre 2026)

**103 controlli UI superati** nella nuova suite `browser_ui.py` sul runner isolato. Verifica conteggi e anteprima senza task assenti/completati, priorità dei task in corso, aggiornamento manuale e aggiunta task, sola lettura Git, ingranaggio da tastiera e fallback senza JavaScript; ricerca combinata con stato, normalizzazione accenti/case, reset e feedback vuoto su clienti/preventivi/progetti. Navigazione dalla dashboard, tutte le sezioni e il form preventivo a 320/390/768/1440 px, inclusi pannelli Git/task espansi. Screenshot in `/tmp/preventivi-qa-artifacts/ui` (solo dati dimostrativi).

Comando: `PYTHONPATH=/tmp/preventivi-browser-tools python3 tests/run-isolated.py browser_ui.py`. Il runner richiede le dipendenze browser locali già descritte; nessuna dipendenza aggiunta all’app. I test preesistenti di task/note sono stati adattati all’apertura dei pannelli; il test griglia distingue scheda singola a tutta larghezza e più schede affiancate su desktop. Le aspettative Git sui prossimi task ora leggono l’anteprima comune ai task manuali e importati.

Regressioni superate: dashboard/responsive 135, preventivi/PDF 18, logo/task 29, storico/branding/griglia 34, catalogo/task 24, sincronizzazione manuale 74, percorsi roadmap 71, selettore repository 86. Un avvio concorrente di MariaDB temporaneo è fallito prima del collaudo catalogo: ripetizione isolata completata, 24 controlli superati. Verifiche su copie temporanee: nessun accesso a configurazione/DB personali o Gitea reale. Restano da provare i dispositivi fisici e l’installazione pubblicata; nessun deploy effettuato.


## T09q — Logo indisponibile e SVG (12 novembre 2026)

**41 controlli dedicati superati** con `PYTHONPATH=/tmp/preventivi-browser-tools python3 tests/run-isolated.py browser_branding.py`. Riprodotto file PNG mancante dopo upload valido; verificate conservazione del riferimento DB, fallback della sidebar, messaggio impostazioni e preventivo senza immagine rotta. Coperti file corrotto, symlink rifiutato, endpoint autenticato/404 senza dettagli privati, ripristino dello stesso file, errori HTTP prima dello script differito e nuovo upload mentre il file precedente manca. Fallback server verificato anche senza JavaScript.

Verificate sei identità SVG/colori distinte e stabili dopo rinomina/cambio stato, decorazioni escluse dall’albero accessibile, assenza di overflow e logo caricato su progetti/dashboard/impostazioni a 320/390/768/1440 px. Screenshot dimostrativi in `/tmp/preventivi-qa-artifacts/branding`; viste desktop/mobile ispezionate. Regressioni: **103 UI + 29 logo/task/PDF** superate; lint PHP/JS, sintassi Python e diff whitespace corretti.

Diagnosi della copia locale reale eseguita in sola lettura: riferimento logo valido nel DB, relativo PNG assente; ricerca del medesimo basename nelle cartelle locali senza copie recuperabili. Nessun riferimento cancellato, file del logo personale ricreato o dato personale modificato. La correzione evita il riquadro rotto e rende esplicito il ripristino: per recuperare l’immagine originale occorre ripristinare il file esatto o caricarla da Impostazioni → Logo aziendale. La provenienza locale/VPS dello screenshot non è ancora confermata; nessun deploy o verifica autenticata remota.


## T09r — Card espandibili e comandi compatti (12 novembre 2026)

**88 controlli dedicati superati**: `PYTHONPATH=/tmp/preventivi-browser-tools python3 tests/run-isolated.py browser_compact.py`. Provati 24 progetti, card inizialmente chiuse, riepilogo sempre visibile, apertura/chiusura con Enter/Spazio/touch, salvataggio task con ritorno alla scheda aperta, memoria di apertura/chiusura nel tab, equivalenza degli ingressi cartella/index.php, fragment dalla dashboard e cambiato sulla stessa pagina. Verificati filtri, nomi lunghi, funzionamento senza JavaScript e con sessionStorage negato. A 320/390/768/1440 px: nessun overflow nelle sezioni principali e nei form cliente/preventivo/progetto, compresi task e impostazioni Git aperti. Pulsanti almeno 44 px su telefono e tablet touch emulati; navigazione mobile in basso. Con nomi brevi le card chiuse misurano circa 145 px su telefono e 157 px su tablet/desktop; i titoli lunghi restano leggibili e possono aumentare l’altezza. Screenshot in `/tmp/preventivi-qa-artifacts/compact`; viste mobile/desktop e Clienti mobile ispezionate.

**512 controlli di regressione superati**: 103 UI, 24 catalogo/task, 18 preventivi/PDF, 29 logo/progetti, 86 selettore Git, 71 percorsi roadmap, 66 sincronizzazione, 74 sincronizzazione manuale e 41 branding. I test dei pannelli sono stati adeguati all’apertura esplicita della scheda. Il primo processo del test manuale ha terminato con segnale 143 dopo tutti i controlli; ripetizione conclusa con exit 0 e 74/74 superati. I primi tentativi nel sandbox non consentivano socket locali; i collaudi effettivi sono stati eseguiti con PHP/MariaDB/Chromium su copie temporanee. Lint PHP/JS, sintassi Python dei test modificati e whitespace verificati.

Totale: **600 controlli**, senza accesso al DB/configurazione personali o a Gitea reale. Nessuna migrazione o pubblicazione. Da verificare installazione effettiva PWA, safe area su dispositivi fisici iOS/Android e resa dell’installazione pubblicata; i test touch sono emulati in Chromium. File runtime della sola modifica T09r: `app/views/projects.php`, `assets/app.css`, `assets/app.js`; gli aggiornamenti Git precedenti mantengono le loro dipendenze.

## T12 — Copia prompt roadmap (15 novembre 2026)

`python3 tests/run-isolated.py browser_roadmap_prompt.py`: otto gruppi di verifiche superati su copia dell’app e MariaDB temporanei, senza cartella `docs` nel runtime. Verificati rendering solo dopo autenticazione, uguaglianza esatta tra testo della textarea e blocco canonico documentale, markup readonly e pannello nativo per copia manuale. In Chromium headless, con larghezza effettiva controllata di 390 e 1440 px, sei scenari con Clipboard API simulata: successo, permesso negato e API assente. Verificati contenuto passato a writeText, feedback, pulsante nuovamente abilitato, apertura/focus/selezione completa nel fallback e assenza di overflow. La fixture usa HTML realmente restituito da Progetti e l’intero JS di produzione; il mock non certifica gli appunti del sistema operativo o dispositivi fisici. File runtime mancante: messaggio visibile senza percorsi privati. Il pannello senza JavaScript è verificato nel markup, senza un’ulteriore sessione browser dedicata.

`python3 tests/run-isolated.py integration.py`: 20 controlli HTTP superati dopo la modifica. Verificati lint PHP delle view e generatore, sintassi JS/bash, allineamento con `php scripts/build-roadmap-prompt.php --check` e creazione del pacchetto runtime con `bash scripts/package-release.sh`. Il packaging include i file del prompt tramite la directory app senza richiedere docs sulla VPS. Nessun accesso a database personali, Gitea reale o VPS da questi test.


## T13 — Accesso ricordato e ordinamento progetti (17 novembre 2026)

`python3 tests/run-isolated.py remember_sort.py`: **37 controlli HTTP superati** su copie temporanee di app, MariaDB e sessioni PHP, sotto `/preventivi`. Verificati opt-in esplicito, nessun token su login errato o ordinario, scadenza cookie di 30 giorni, path/HttpOnly/SameSite, hash senza validatore in chiaro nel DB, ripristino senza cookie di sessione, rigenerazione ID/CSRF e redirect dal vecchio URL login. Coperti ripristino dopo inattività e durata assoluta, POST scaduti rifiutati per CSRF, rotazione con scadenza invariata, richieste concorrenti, replay oltre la tolleranza, cookie malformati o contraffatti, revoca con logout o nuovo login senza opt-in, indipendenza dei dispositivi, scadenza server e cambio password.

Ordinamenti verificati con progetti di tutti gli stati, task da fare/in corso/completati e import assenti: quantità decrescente, parità per data, date crescenti con scaduti prima e date assenti in fondo, scelta ricordata nella sessione, valori scalari/array non validi e assenza delle tabelle Git. Verificato il markup del form GET senza dipendenze JavaScript. Per simulare quest’ultimo caso le tabelle sono eliminate esclusivamente dal DB temporaneo via il suo socket amministrativo; l’utente DB dell’app conserva i soli permessi SELECT/INSERT/UPDATE/DELETE.

Regressioni finali `security.py` (29 controlli) e `integration.py` (20 controlli) superate: **86 controlli totali** con la suite dedicata. Lint dei cinque PHP modificati, compilazione dei due test Python, `git diff --check`, allineamento prompt runtime e parsing della roadmap (31 task) superati. Il runner richiede il permesso di aprire socket locali per PHP e MariaDB.

Limiti: nessun nuovo collaudo in browser grafico (Playwright non disponibile), HTTPS effettivo/proxy, riavvio su dispositivi fisici o installazione VPS. La chiusura del browser è simulata conservando soltanto il cookie persistente; la resa visiva e l’eventuale cancellazione automatica dei cookie del browser restano da verificare. Il nuovo cookie riusa i parametri Secure del cookie di sessione già coperti dal test HTTPS di `security.py`.

File runtime da trasferire insieme: `index.php`, `app/auth.php`, `app/bootstrap.php`, `app/actions.php`, `app/views/projects.php`, `assets/app.css`. Conservare le altre modifiche già presenti nei file condivisi, inclusa la rimozione esplicita dei task assenti. Non servono migrazioni, import del DB, configurazioni o nuove dipendenze. Nessun deploy o accesso a DB/configurazione personali effettuato.

## T16 — Motion 3D e UI/PWA (18 novembre 2026)

**415 controlli superati** su copie temporanee di app, MariaDB e sessioni; Chromium headless tramite Playwright 1.65.1 disponibile nella cache locale. Nessun accesso alla configurazione, al database personale, a Gitea reale o alla VPS. Il runner arresta i processi e rimuove le copie. I socket locali richiedono esecuzione fuori dal sandbox; i primi avvii senza socket o con versione browser non allineata non costituiscono prove superate.

```bash
PYTHONPATH=/tmp/preventivi-browser-tools python3 tests/run-isolated.py browser_experience.py
PREVENTIVI_TEST_BASE_PATH=/area/strumenti PYTHONPATH=/tmp/preventivi-browser-tools python3 tests/run-isolated.py browser_experience.py
PYTHONPATH=/tmp/preventivi-browser-tools python3 tests/run-isolated.py browser_compact.py
PYTHONPATH=/tmp/preventivi-browser-tools python3 tests/run-isolated.py browser_motion.py
PYTHONPATH=/tmp/preventivi-browser-tools python3 tests/run-isolated.py browser_quotes.py
PYTHONPATH=/tmp/preventivi-browser-tools python3 tests/run-isolated.py browser_projects_workspace.py
PYTHONPATH=/tmp/preventivi-browser-tools python3 tests/run-isolated.py integration.py
```

| Suite | Controlli | Esito |
| --- | ---: | --- |
| Nuova UI/PWA in `/preventivi` | 112 | Superati |
| Nuova UI/PWA in `/area/strumenti` | 112 | Superati |
| UI compatta e 24 progetti | 88 | Superati |
| Movimento, accessibilità e fallback | 39 | Superati |
| Preventivi, arrotondamenti e PDF A4 | 18 | Superati |
| Barra progetti e sync Git con mock | 26 | Superati |
| Integrazione HTTP | 20 | Superati |

La nuova suite copre dashboard, elenchi, modifica cliente/preventivo, nuovo progetto, impostazioni, archivio voci e dettaglio preventivo a 320/390/768/1024/1440 px. Verificati assenza di overflow, decorazioni escluse dall’interazione, inclinazione col mouse, azzeramento al movimento ridotto in tempo reale, arresto fuori vista, telefono con tipo tel, righe dinamiche e importo esatto, titolo della sezione, navigazione touch e details senza JavaScript. Le regressioni conservano memoria delle aperture, fragment, filtri, storage negato, task e pannelli Git. La suite progetti verifica anche 1280/1604 px. Aggiornata l’asserzione sui pulsanti mobili T15 per verificare le nuove azioni compatte entro l’intestazione con altezza minima 44 px; aggiunto controllo sul padding del testo rispetto all’icona di ricerca.

PWA verificata con service worker effettivo su localhost: attivazione, conservazione della cache di un’altra installazione con percorso simile, soli asset pubblici nella cache corrente, perdita di connessione mentre la dashboard è aperta, navigazione offline verso la pagina di ripiego, riprova e ripristino della connessione. L’evento d’installazione è simulato per controllare che richieda un clic e non sia riutilizzato; il rilevamento standalone è simulato tramite matchMedia. Questo non certifica l’installabilità o l’esperienza del sistema operativo. L’indicazione online/offline segue navigator.onLine, non esegue ping o retry dei POST.

Durante il primo passaggio è emersa una differenza di separatore delle migliaia tra Intl e PHP su importi di quattro cifre: il formato JS ora raggruppa esplicitamente ogni tre cifre, mantenendo i calcoli interi esistenti. Nel controllo visivo è stata corretta la sovrapposizione dell’icona di ricerca al placeholder introdotta dal nuovo padding condiviso. Screenshot in `/tmp/preventivi-qa-artifacts/experience`, `motion`, `compact` e `projects-workspace`; ispezionate dashboard desktop/mobile, progetti, accesso e pagina offline. Generati e verificati i PDF dalle suite esistenti. Lint dei cinque PHP modificati, sintassi JS/Python e `git diff --check` superati.

Limiti: Safari/Firefox, installazione PWA reale, safe area e tastiera su dispositivi fisici non collaudati. Nessuna misura quantitativa FPS/consumo su hardware fisico. Le due animazioni continue usano transform e sono abilitate soltanto in vista; nessun canvas, libreria o download esterno. Nessun deploy o migrazione. Sette file runtime da aggiornare insieme: `index.php`, `app/pwa.php`, `app/views/projects.php`, `app/views/settings.php`, `app/views/quote-items.php`, `assets/app.css`, `assets/app.js`, preservando gli aggiornamenti precedenti. Architettura e stato persistente aggiornati.


## Preparazione pubblica e privacy — 28 novembre 2026

`python3 tests/publication.py` con `PREVENTIVI_PUBLIC_SNAPSHOT` impostato alla copia temporanea: quattro test superati. Verificati esclusione dei percorsi privati, conservazione di schema/migrazioni/fixture SQL, rifiuto di riferimenti riservati, email non dimostrative, alcuni formati di chiave/token, symlink e binari inattesi. Verificati tutti gli hash e la lista completa del manifest, sostituzione delle quattro icone con asset neutri, assenza di `.git`/configurazione e link locali del README/guida pubblicazione. Esportazione e audit completati con denylist privata; non è uno scanner completo di segreti e non riconosce dati nelle immagini.

`python3 tests/run-isolated.py integration.py`: 20 controlli HTTP superati con app, MariaDB e sessioni temporanei. Il primo avvio sandbox non poteva creare socket; esecuzione autorizzata con socket locali conclusa con exit 0. Nessun accesso alla configurazione o al DB personali. Sintassi Python dei due script e dei test interessati, sintassi JS del test FTP, allineamento del prompt runtime e `git diff --check` superati. Nessuna nuova suite browser: la modifica alle fixture sostituisce soltanto nomi dimostrativi e relative ricerche. Il matcher FTP non è stato rieseguito: dipende dall’estensione locale e dalla configurazione privata.

Media sintetici generati con Pillow: GIF in loop (32 frame salvati dopo ottimizzazione dei 48 frame sorgente), alternativa statica ispezionata e icone neutre. Nessuno screenshot con dati reali. La cronologia privata è stata esaminata per percorsi riservati e riferimenti personali, che sono presenti; non è stata riscritta e non va pubblicata. Versione più recente Gitea, cronologia pubblica, rendering effettivo del README su GitHub e pubblicazione restano da verificare. Vedere PUBLICATION.md.


## Integrazione Gitea `06ec911` — 28 novembre 2026

Dopo il recupero e l’integrazione del nuovo commit, rieseguiti con exit 0 `integration.py` (**28 controlli**, inclusi cambio password, rotazione sessione e revoca delle altre sessioni) e `security.py` (**29 controlli**) tramite runner isolato con socket autorizzati. App, database e sessioni temporanei; nessuna configurazione personale letta. Quattro test `publication.py` superati sullo snapshot aggiornato, inclusi manifest e icone neutre; audit ripetuto. Lint su 25 PHP applicativi, sintassi JS e dei due script preview, allineamento prompt e whitespace corretti. Nessuna nuova prova browser o modifica a servizi, dati personali o VPS. I controlli di esportazione restano euristici, con revisione dei riferimenti testuali e media sintetici separata dalla cronologia privata.
