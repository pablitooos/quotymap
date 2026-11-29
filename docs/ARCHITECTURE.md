# Architettura

Gestionale personale in italiano per un unico amministratore: clienti, preventivi, progetti e task. Backend PHP 8.1+ con PDO e MariaDB; frontend HTML server-rendered, CSS e JavaScript senza build. Non sono previste fatturazione o registrazione pubblica.

`index.php` è il front controller. Una lista fissa seleziona pagine e template in `app/` mediante `?page=...`. Gli URL e gli asset devono funzionare in sottocartella senza rewrite. `config/example.php` documenta la configurazione; `config/local.php` conserva i valori dell’installazione ed è escluso da Git.

Le operazioni di modifica richiedono sessione, POST, validazione server e CSRF. Le query usano prepared statement e l’output HTML viene sottoposto a escaping. Le password sono memorizzate come hash; sessioni e accesso ricordato sono gestiti in `app/auth.php`. La configurazione del server deve impedire l’accesso HTTP alle directory interne.

`database/schema.sql` serve alle nuove installazioni. Le migrazioni in `database/migrations/` aggiornano installazioni precedenti: conservare sempre dati e configurazione. Preventivi e righe ricalcolano gli importi sul server. La stampa HTML permette di salvare PDF dal browser; i loghi caricati restano in `storage/logos` e non si versionano.

La sincronizzazione Gitea legge roadmap strutturate dal server e aggiorna task e riepiloghi. Non richiede modelli AI e non scrive nei repository remoti. Il pulsante nell’app funziona senza script CLI; `scripts/sync-roadmaps.php` è facoltativo per terminale o cron. Formato e configurazione in [GITEA-SYNC.md](GITEA-SYNC.md).

La PWA memorizza soltanto asset pubblici e offre una pagina offline. I dati aziendali richiedono la rete. Cache e percorsi devono restare circoscritti alla singola installazione.

Per contribuire e verificare le modifiche consulta [CONTRIBUTING.md](../CONTRIBUTING.md).


## Notifiche scadenze

`app/notifications.php` seleziona scadenze correnti di preventivi aperti, progetti attivi e relativi task non completati, escludendo import Git assenti. Intervallo inclusivo Europe/Rome, anticipo configurabile 0–30 giorni. Configurazione SMTP e stato sotto chiavi `notify:` della tabella settings, escluse dal helper generico `setting()`. Nessuna migrazione. Password solo lato server; TLS con certificato verificato e AUTH LOGIN, senza dipendenze aggiuntive.

La route autenticata `notifications` offre elenco e POST/CSRF per lettura; la chiave identifica tipo, ID e data. La route JSON autenticata `notification-count` restituisce soltanto il numero non letto con no-store. `assets/app.js` aggiorna il contatore con finestra visibile ogni minuto e al ritorno in app, senza memorizzare dati aziendali nel browser. App e PWA condividono questa funzione; nessun push a finestra chiusa.

`scripts/send-notifications.php` è CLI e supporta `--dry-run`; cron facoltativo da configurare esplicitamente. Riepilogo giornaliero amministratore separato dalla lettura in app; lock MariaDB per installazione e data dopo accettazione SMTP limitano duplicati. SMTP non garantisce esattamente una consegna in caso di esito remoto incerto o arresto prima del salvataggio. Errori sanitizzati, nessun corpo/risposta remota nelle eccezioni. Procedura in docs/DEPLOY.md.

## Priorità dei task e interfaccia

I progetti possono essere ordinati per la prima scadenza dei task aperti, con scaduti prima e date assenti in fondo, oltre agli ordinamenti per stato, data progetto e quantità di task. Filtri GET per scaduti, oggi, oggi–settimo giorno incluso e task senza data funzionano anche senza JavaScript. Completati e task assenti dalla roadmap sono esclusi dalle scadenze. Le card chiuse evidenziano conteggi, titolo e prima data con avvisi testuali e colore. Ricerca e stato sono combinabili con il filtro scadenze. La finestra delle notifiche resta configurabile separatamente.

Azioni con sfondi distinti, card responsive e target touch condivisi nelle sezioni; la campanella notifiche conserva nome accessibile e badge aggiornato senza sostituire l’icona. La rimozione collettiva dei task assenti richiede sessione, POST/CSRF e lock del progetto condiviso col sync; la query limita progetto e assenza corrente, con transazione e cancellazione dei relativi collegamenti tramite foreign key.
