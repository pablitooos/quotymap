# Architettura

Gestionale personale in italiano per un unico amministratore: clienti, preventivi, progetti e task. Backend PHP 8.1+ con PDO e MariaDB; frontend HTML server-rendered, CSS e JavaScript senza build. Non sono previste fatturazione o registrazione pubblica.

`index.php` è il front controller. Una lista fissa seleziona pagine e template in `app/` mediante `?page=...`. Gli URL e gli asset devono funzionare in sottocartella senza rewrite. `config/example.php` documenta la configurazione; `config/local.php` conserva i valori dell’installazione ed è escluso da Git.

Le operazioni di modifica richiedono sessione, POST, validazione server e CSRF. Le query usano prepared statement e l’output HTML viene sottoposto a escaping. Le password sono memorizzate come hash; sessioni e accesso ricordato sono gestiti in `app/auth.php`. La configurazione del server deve impedire l’accesso HTTP alle directory interne.

`database/schema.sql` serve alle nuove installazioni. Le migrazioni in `database/migrations/` aggiornano installazioni precedenti: conservare sempre dati e configurazione. Preventivi e righe ricalcolano gli importi sul server. La stampa HTML permette di salvare PDF dal browser; i loghi caricati restano in `storage/logos` e non si versionano.

La sincronizzazione Gitea legge roadmap strutturate dal server e aggiorna task e riepiloghi. Non richiede modelli AI e non scrive nei repository remoti. Il pulsante nell’app funziona senza script CLI; `scripts/sync-roadmaps.php` è facoltativo per terminale o cron. Formato e configurazione in [GITEA-SYNC.md](GITEA-SYNC.md).

La PWA memorizza soltanto asset pubblici e offre una pagina offline. I dati aziendali richiedono la rete. Cache e percorsi devono restare circoscritti alla singola installazione.

Per contribuire e verificare le modifiche consulta [CONTRIBUTING.md](../CONTRIBUTING.md).
