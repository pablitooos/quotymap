# Rimozione esplicita dei task assenti dalla roadmap

16 novembre 2026. Richiesta: rimuovere i tre task Control Git0/1/2, già eliminati
dalla roadmap ma ancora presenti nella sezione “Assente dalla roadmap” di Preventivi.
L’app conserva intenzionalmente gli import assenti fuori dai conteggi; mancava
un comando per eliminarli. Non si può risolvere rimuovendo ancora righe dal file Git.

## Modifica locale

- app/roadmaps.php: nuova roadmap_delete_missing_task(projectId,taskId), stesso
  lock MariaDB per progetto del sync/configurazione/disconnessione; transazione
  e lettura bloccante del task/link scoped con is_missing=1. Elimina la singola
  riga tasks e la FK esistente elimina il suo link. Nessuna richiesta Git.
- app/actions.php: nuovo POST delete_missing_task dopo autenticazione/CSRF già
  esistenti; ritorno alla scheda progetto e flash. Task manuali/import attivi,
  progetto errato, ID inesistenti e task riattivati non sono eliminabili.
- app/views/projects.php: pulsante “Elimina task assente” per ogni riga conservata,
  input escaped e conferma con lo stesso meccanismo già usato dalle eliminazioni.
- tests/manual_roadmap_sync.py: regressioni HTTP dedicate e modalità facoltativa
  PREVENTIVI_TEST_HTTP_ONLY=1; comportamento browser predefinito invariato.
- docs/ARCHITECTURE.md, docs/GITEA-SYNC.md e roadmap.md aggiornati. Nessun ID
  aggiunto/rinumerato nel blocco task della roadmap.

## Prove effettive

Preparazione in /tmp/demo-preventivi-missing-fix0700 senza config/local.php,
DB quotidiano o credenziali reali. Runner temporaneo MariaDB/PHP/mockGitea soltanto
loopback, distrutti al termine anche su errore. Primi due tentativi del runner
completo: verifiche HTTP passate, interruzione prima del browser per Playwright
non disponibile (ModuleNotFoundError); non sono suite complete verdi.
Finale esplicitamente HTTP:

```sh
PREVENTIVI_TEST_HTTP_ONLY=1 python3 /tmp/demo-preventivi-missing-fix/tests/run-isolated.py manual_roadmap_sync.py
```

**70 controlli HTTP superati**, exit0. Log privato verification-http.log nella
stessa directory. Coperti login/CSRF, GET inerte, task/progetto errati, import
attivo/manuale, lock concorrente, riattivazione prima della cancellazione,
cascata del solo link scelto, invarianza altri progetti/task/configurazione,
ripetizione della richiesta e nuovo sync senza ricreare l’ID ancora assente.
Verificate anche tutte le precedenti prove HTTP di sincronizzazione manuale.
`php -l` sui tre file PHP modificati: OK.
Review indipendente readonly QA/sicurezza: nessun finding; reviewer ha letto
il log finale e ripetuto lint, senza accesso al DB quotidiano o modifiche ai file.
Browser/layout non attestati in questa sessione. Nessuna dipendenza installata.

## Consegna e operazioni escluse

Applicati solo sorgenti/test/documenti locali di Preventivi, con controllo hash
prima della copia per conservare lavoro altrui. La cancellazione preesistente
di preventivi.code-workspace è preservata. Nessun commit/sync Git di Preventivi,
nessuna configurazione, account, database reale o file dell’installazione privata modificati.
Nessun deploy/SFTP/SSH/cron o nuova migrazione. I tre record sull’istanza online
non risultano rimossi da questa sessione.
Per attivare trasferire soltanto app/roadmaps.php, app/actions.php e
app/views/projects.php con il proprio flusso autorizzato; aprire la sezione dei
task assenti e premere “Elimina task assente” sulle tre righe0/1/2.
Finché gli ID restano fuori dalla roadmap, i sync successivi non li ricreano.
Se un ID ricompare nel file verrà importato nuovamente, come previsto dal contratto.
