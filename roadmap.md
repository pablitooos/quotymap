# Roadmap — Preventivi

Fonte operativa unica: `roadmap.md` nella radice. Interfaccia italiana per un solo amministratore: dashboard, clienti, preventivi, progetti e task; nessuna fatturazione o registrazione pubblica. PHP 8+, PDO MariaDB e URL `index.php?page=...`, compatibili con sottocartella senza rewrite.

**Ripresa:** `Esegui il prossimo task di roadmap.md`; leggere AGENTS.md e docs/ARCHITECTURE.md. `bash scripts/next-task.sh` stampa il primo task aperto e i blocchi, senza avviare API o agenti.

## Task in ordine

<!-- preventivi:tasks:start -->
- [x] T01 | Definire ambito e architettura | completed
- [x] T02 | Configurare database e protezioni locali | completed
- [x] T03 | Gestire accesso amministratore e sessioni | completed
- [x] T04 | Gestire clienti e impostazioni | completed
- [x] T05 | Verificare preventivi e stampa PDF | completed
- [x] T06 | Gestire progetti e task | completed
- [x] T07 | Verificare dashboard e layout responsive | completed
- [x] T08 | Proteggere accessi e dati riservati | completed
- [x] T09 | Preparare pacchetto e guida rilascio | completed
- [x] T09a | Gestire logo aziendale e PDF | completed
- [x] T09b | Consentire progetti personali senza cliente | completed
- [x] T09c | Gestire i tre stati task | completed
- [x] T09d | Adattare progetti alla larghezza disponibile | completed
- [x] T09e | Archiviare descrizioni dei preventivi | completed
- [x] T09f | Integrare logo e favicon locali | completed
- [x] T09g | Gestire le voci salvate | completed
- [x] T09h | Organizzare riepilogo e strumenti progetto | completed
- [x] T09i | Richiamare descrizioni durante la digitazione | completed
- [x] T09j | Preparare configurazione trasferimenti FTP | completed
- [x] T09k | Implementare PWA e navigazione mobile | completed
- [x] T09l | Sincronizzare roadmap dai repository Gitea | completed
- [x] T09m | Selezionare repository Gitea dall’app | completed
- [x] T09n | Sincronizzare Git dal progetto | completed
- [x] T09o | Gestire percorsi e formato roadmap | completed
- [x] T09p | Uniformare interfaccia, ricerca e filtri | completed
- [x] T09q | Ripristinare il logo aziendale originale | completed
- [x] T09r | Compattare interfaccia e rendere espandibili i progetti | completed
- [x] T10 | Completare rilascio e collaudo VPS | completed
- [x] T11 | Collaudare sincronizzazione Gitea reale | completed
- [x] T12 | Copiare il prompt roadmap dai progetti | completed
- [x] T13 | Ricordare accesso e ordinare progetti | completed
- [x] T14 | Decorare l’app con effetti motion accessibili | completed
- [x] T15 | Sincronizzare tutti i Git e riordinare Progetti | completed
- [x] T16 | Aggiungere motion 3D e rifinire UI desktop mobile e PWA | completed
<!-- preventivi:tasks:end -->

I 29 ID originari sono conservati, con T12–T16 aggiunti, senza task eliminati o rinumerati. Le verifiche locali sono documentate sotto; per T09q, T10 e T11 il completamento remoto è confermato dall’utente il 15 novembre 2026.

## Importare questa roadmap

In Preventivi, nel collegamento Git del progetto, scegliere **Percorso personalizzato** e salvare `roadmap.md` (minuscolo, senza slash iniziale). La ricerca automatica prova soltanto `docs/roadmap.md`, poi `ROADMAP.md`: non trova questo percorso. Non spostare il file e non crearne una seconda copia.

Dopo commit e push su Gitea nel branch configurato, premere **Sincronizza Git**. Il solo upload SFTP non aggiorna la roadmap letta da Gitea. Questa conversione non esegue commit, push o sincronizzazioni remote.

## Evidenze e decisioni utili

- **T01–T09, T09a–T09j:** funzioni di base e sicurezza collaudate localmente: login/sessioni/CSRF, clienti, preventivi e arrotondamenti, stampa A4/PDF, progetti personali, stati task, logo e archivio descrizioni. Evidenze e comandi in docs/TESTS.md; struttura in docs/ARCHITECTURE.md, sicurezza in docs/SECURITY-REVIEW.md e stampa in docs/PRINTING.md. La griglia iniziale T09d è stata rifinita da T09p/T09r: due colonne oltre 1200 px, singola su tablet/mobile e con un solo progetto.
- **T09k:** manifest, service worker con cache dei soli asset pubblici, navigazione inferiore e campi mobili leggibili verificati localmente. Installazione PWA e safe area su iOS/Android fisici restano in T10.
- **T09l–T09o:** importazione deterministica senza AI, ID stabili, task Git in sola lettura, assenti conservati fuori dai conteggi, selettore repository e sincronizzazione manuale. Suite dedicate: 66 sincronizzazione, 86 selettore, 74 pulsante e 71 percorsi. Guida e dipendenze di aggiornamento in docs/GITEA-SYNC.md; prompt in docs/ROADMAP-PROMPT.md. L’utente conferma deploy iniziale e migrazione 002 sulla VPS il 12 novembre 2026: non ripetere la migrazione per i soli aggiornamenti UI.
- **T09p e parte locale T09q:** interfaccia uniforme con ricerca/filtri e SVG stabili per progetto; gestione del logo indisponibile verificata su file mancanti, corrotti, symlink ed errori HTTP. Il riferimento al logo originale è stato conservato nel DB; il ripristino è successivamente confermato dall’utente il 15 novembre 2026.
- **T09r, 12 novembre 2026:** card espandibili native, riepilogo visibile da chiuse, memoria delle aperture per tab/installazione e apertura da dashboard tramite fragment. Pulsanti meno invasivi e target touch di almeno 44 px. Superati 88 controlli dedicati e 512 regressioni su copie temporanee, con 24 progetti, viewport 320/390/768/1440, touch emulato, fallback senza JS/storage, Git e PDF; screenshot ispezionati. Solo per T09r: app/views/projects.php, assets/app.css, assets/app.js; conservare le dipendenze dei precedenti aggiornamenti. Nessuna migrazione necessaria.
- **Verifica di questo formato:** file accettato da `roadmap_parse()` dell’app, senza bootstrap, accesso al DB o chiamate remote. Controllati delimitatori, ID, titoli, stati e coerenza delle checkbox. La verifica riguarda il Markdown locale; la prima importazione di Preventivi richiede il file pubblicato su Gitea.

## Stato e prossimo passo

- **T09q — completato:** il 15 novembre 2026 l’utente conferma il ripristino del logo aziendale originale.
- **T10 — completato:** nella stessa data l’utente conferma rilascio sulla VPS avvenuto e funzionamento corretto dell’applicazione.
- **T11 — completato:** l’utente conferma il collaudo con Gitea eseguito. Resta confermata la preferenza per la sincronizzazione manuale, senza cron.

Queste chiusure si basano sulla conferma dell’utente, senza nuove prove remote dell’agente. Non sono disponibili esiti separati per CSP/proxy, dispositivi PWA fisici e singoli scenari di errore Gitea: la conferma generale non costituisce un verbale tecnico di ciascuna prova. Tutti i task sono chiusi; T12–T16 sono verificati localmente, con rilascio delle nuove funzioni ancora da eseguire.

**T12 — completato localmente, 15 novembre 2026:** pulsante **Copia prompt roadmap** nella sezione Progetti, con esito accessibile e pannello per selezione manuale anche senza JavaScript. Fonte `docs/ROADMAP-PROMPT.md`, risorsa runtime generata in `app/roadmap-prompt.txt`; istruzioni estese ai nuovi repository privi di roadmap. Otto gruppi di verifiche dedicati superati, inclusi Chromium a 390/1440 px con appunti simulati (successo/rifiuto/API assente), testo identico alla fonte senza `docs` nel runtime, accesso autenticato e file mancante; 20 regressioni HTTP superate. Sintassi PHP/JS/bash, allineamento prompt e pacchetto runtime verificati. Dettagli in docs/TESTS.md. Nessun nuovo deploy effettuato.

Prossimo passo operativo: rilasciare T12, la correzione task assenti e T13–T16 con il proprio flusso. Per T12/T15 seguire docs/GITEA-SYNC.md; per T13 i sei file runtime sono indicati in docs/TESTS.md. T15 comprende anche gli asset aggiornati di T14 e richiede cinque file runtime indicati sotto; i sette file di T16 sono elencati nel relativo report. Nessuna migrazione richiesta per questi aggiornamenti.

Trasferimenti soltanto con istruzione esplicita: seguire docs/DEPLOY.md e docs/GITEA-SYNC.md, conservare configurazione privata e dati. Non pubblicare credenziali, dump o log; nessuna modifica automatica a cron, Webuzo o SFTP.

## Manutenzione

Mantenere sincronizzati il blocco importabile e i limiti descritti fuori dal blocco. Usare titoli brevi, preservare gli ID e non riciclarli; non aggiungere cronologia ripetitiva. Le evidenze dettagliate restano nei documenti citati e nello storico Git. La percentuale dell’app conta i task presenti nel blocco, senza stimare impegno o tempo residuo.

### Correzione task assenti — 16 novembre 2026

I task Git eliminati dal file restavano consultabili senza un’azione di rimozione.
Aggiunto **Elimina task assente** per la singola riga, con login/CSRF, verifica
progetto/stato e lock condiviso col sync. Nessuna migrazione o cancellazione
automatica. **70 controlli HTTP superati** su DB/app/mock isolati; review
indipendente e lintPHP OK. Browser non collaudato (Playwright assente).
Tre file runtime da aggiornare con il flusso autorizzato; nessun deploy eseguito.
[Report](docs/TASK-ASSENTI-REPORT.md). Conservati gli ID e stati del blocco roadmap.

### T14 — Motion graphics e decorazioni — 17 novembre 2026

Completato localmente: sfondo luminoso, orbite nell’intestazione, dettagli colorati delle statistiche, ingressi sfalsati delle schede e microinterazioni su pulsanti e progetti. Il comando **Animazioni** introdotto inizialmente è stato rimosso su richiesta dell’utente in T15; gli effetti sono ora automatici. La preferenza di movimento ridotto del dispositivo ha precedenza, anche se cambia a pagina aperta. Senza JavaScript restano decorazioni statiche e controlli nativi. Effetti esclusi dalla stampa; nessuna nuova dipendenza runtime, richiesta esterna o migrazione.

**41 controlli motion, 88 regressioni UI compatta e 18 controlli preventivi/PDF superati** su app/DB/sessioni temporanei con Chrome. Screenshot desktop/mobile ispezionati; viewport 320/390/768/1440, tastiera, touch emulato, storage negato, fallback senza JavaScript e PDF A4. Dettagli in [docs/TESTS.md](docs/TESTS.md). Limiti: Safari/Firefox e dispositivi fisici non collaudati. File runtime: assets/app.css e assets/app.js; prossimo passo: trasferimento con il flusso dell’utente e verifica sul browser effettivo. Nessun deploy eseguito.


### T13 — Accesso ricordato e ordinamento progetti — 17 novembre 2026

Completato localmente: checkbox **Ricordami per 30 giorni** al login, token casuale con hash nel DB, rotazione, scadenza fissa e revoca al logout. Nessuna modifica ai limiti delle sessioni senza opt-in. Progetti ordinabili per task residui decrescenti o data crescente, con scelta conservata nella sessione e form utilizzabile senza JavaScript. Task completati e assenti esclusi dal conteggio; progetti senza scadenza in fondo.

**37 controlli dedicati e 49 regressioni superati** su app/DB/sessioni temporanei; dettagli e limiti in [docs/TESTS.md](docs/TESTS.md). Nessuna migrazione o modifica ai dati personali. Browser grafico e dispositivi fisici non collaudati per T13. Prossimo passo: trasferimento dei sei file runtime con il flusso dell’utente e prova sul browser effettivo; nessun deploy eseguito.

### T15 — Git collettivo e pagina Progetti — 17 novembre 2026

Completato localmente: effetti automatici senza switch; ricerca, stato, ordinamento e strumenti roadmap riuniti in un’unica barra compatta. **Sincronizza tutti i Git** importa le roadmap di tutti i collegamenti attivi, anche se filtrati, con coda sequenziale, avanzamento, errori per progetto e reload dei conteggi. Esclude collegamenti sospesi, conserva task manuali e prosegue dopo errori dei singoli repository; rete/sessione/risposte invalide fermano la coda senza ritentare operazioni dall’esito incerto. Senza JavaScript resta il sync individuale; senza sessionStorage il riepilogo offre un link di refresh.

**388 controlli e 8 gruppi prompt superati**, su copie app/DB/sessioni e mock Gitea temporanei: 109 API, 24 nuova UI, 39 motion automatico, 88 UI compatta, 91 sync singolo, 37 accesso/ordinamento; copia prompt a 390/1440 px. UI verificata anche in `/area/strumenti`, viewport 320–1604 e touch tablet; screenshot e PDF A4 ispezionati. Backend/API e relativi test affidati al ruolo Backend su file distinti; review indipendente della coda ha individuato un link a progetto filtrato, corretto e verificato. Corretta anche l’altezza touch del comando prompt. Dettagli e limiti in [docs/TESTS.md](docs/TESTS.md).

File runtime da aggiornare insieme: **index.php**, **app/repository-sync.php** (nuovo), **app/views/projects.php**, **assets/app.js**, **assets/app.css**. Nessuna migrazione, nuova credenziale, scrittura su Gitea o deploy. Prossimo passo: trasferimento autorizzato col flusso dell’utente e prova attraverso il Tunnel reale. Safari/Firefox, dispositivi fisici e sync collettivo sulla VPS non collaudati.

### T16 — Motion 3D e UI desktop, mobile e PWA — 18 novembre 2026

Completato localmente: composizione CSS 3D con documenti, sfera, orbita e risposta limitata al mouse nelle intestazioni e nell’accesso. Effetti automatici, statici senza JS, sospesi fuori vista e con pagina nascosta, esclusi dalla stampa e disattivati dal movimento ridotto. Nessuna libreria, sensore o risorsa remota. Gerarchia visiva, spaziature, statistiche, schede progetto, moduli, ricerca e navigazione mobile uniformati; target touch da 44 px e safe area conservati. Email/telefoni con controlli coerenti e importi in modifica formattati come sul server.

PWA: installazione su clic nei browser che espongono l’evento, messaggi accessibili di connessione, nuova pagina offline e cache isolata per cartella, senza dati aziendali. L’indicazione di rete segue il browser e non certifica il server. Le vecchie cache statiche senza cartella nel nome sono conservate per non interferire con altre installazioni.

**415 controlli superati** su app/DB/sessioni temporanei: 112 UI/PWA in `/preventivi` e 112 in `/area/strumenti`, 88 UI compatta, 39 motion, 18 preventivi/PDF, 26 barra progetti/Git con mock locale e 20 HTTP. Viewport 320/390/768/1024/1440, barra progetti anche 1280/1604; screenshot desktop/mobile/accesso/offline ispezionati. Corretta la sovrapposizione icona/testo della ricerca emersa nel controllo visivo. L’asserzione T15 che richiedeva pulsanti mobili a tutta larghezza è stata aggiornata al nuovo layout compatto, verificando contenimento, target touch e spazio dell’icona. Sintassi e whitespace verificati. Dettagli in [docs/TESTS.md](docs/TESTS.md).

Sette file runtime: **index.php**, **app/pwa.php**, **app/views/projects.php**, **app/views/settings.php**, **app/views/quote-items.php**, **assets/app.css**, **assets/app.js**. Conservare le dipendenze dei task precedenti. Nessuna migrazione o modifica ai dati personali, nessun deploy. Prossimo passo: trasferimento soltanto su istruzione esplicita e prova sulla PWA effettiva. Safari/Firefox, installazione reale, safe area e tastiera su dispositivi fisici non collaudati; evento d’installazione e rilevamento standalone simulati in Chromium.


## Preparazione pubblicazione GitHub — 28 novembre 2026

Preparata sulla copia locale basata su `0a99fc2`: README con illustrazione GIF sintetica, alternativa statica, requisiti e procedure di installazione e utilizzo. Riferimenti personali individuati nei documenti/report e nelle fixture anonimizzati; cronologia privata conservata e da non pubblicare. Le icone personali locali restano invariate: `scripts/export-public.py` le sostituisce soltanto nello snapshot con icone neutre. Esportazione separata senza `.git`, configurazione, dump, backup, loghi o upload; manifest SHA-256 e controlli euristici con denylist privata ignorata da Git. Procedura e limiti in [docs/PUBLICATION.md](docs/PUBLICATION.md).

Verificati quattro test privacy/esportazione (inclusi casi di rifiuto, manifest, sostituzione icone e link) e 20 controlli HTTP su app/DB temporanei. Sintassi Python/JS, prompt runtime e whitespace verificati; illustrazione statica ispezionata. Nessun accesso al DB/configurazione personali, push, deploy o modifica mirror.

**Non concluso:** sincronizzazione della nuova versione Gitea e pubblicazione. GitHub risultava ancora vuoto, Gitea privato non raggiungibile; occorre recuperare le modifiche più recenti in un ambiente privato, conciliarle con questa preparazione e ripetere la revisione. Non attivare un mirror integrale: lo storico contiene riferimenti personali e metadati autore. Lo scanner non certifica l’assenza di ogni dato personale/segreto e non revisiona automaticamente il contenuto delle immagini.


## Integrazione versione Gitea e pubblicazione autorizzata — 28 novembre 2026

Gitea nuovamente raggiungibile: recuperato e integrato in fast-forward `06ec911`, comprendente cambio password/sessioni, template pagina separati, query aggregate, UI stabile e script preview. Conservate le modifiche privacy locali; conflitti README/review risolti includendo entrambe le revisioni. La precedente indisponibilità della versione aggiornata è superata. L’utente conferma la visualizzazione delle migliorie su `preventivi.local`; non sono stati modificati configurazione o database personali né eseguiti script di migrazione/vhost.

README aggiornato con cambio password, preview e comportamento grafico corrente. Corretta nei nuovi script la compatibilità con il percorso locale minuscolo, mantenendo anche quello maiuscolo; vhost generato con il percorso effettivo. Script verificati nella sintassi senza eseguirne operazioni privilegiate.

Sulla versione integrata: **28 controlli HTTP + 29 sicurezza + 4 test pubblicazione superati**, lint di 25 PHP applicativi, sintassi JS/bash, prompt runtime e whitespace corretti. Preparato snapshot pubblico con manifest e sostituzione icone; controlli privacy ripetuti. Autorizzata dall’utente la pubblicazione su GitHub dello snapshot con cronologia autonoma, senza mirror dello storico privato. Esito remoto da registrare dopo il push; nessun deploy VPS previsto.
