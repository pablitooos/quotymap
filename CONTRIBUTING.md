# Contribuire a Quotymap

Quotymap è un gestionale PHP 8.1+ con PDO e MariaDB. L’interfaccia usa HTML server-rendered, CSS e JavaScript. Non richiede Python, Node, Composer o una compilazione.

## Ambiente di sviluppo

1. Crea un fork e un branch per la modifica.
2. Prepara PHP con PDO MySQL, mbstring, cURL, GD e Fileinfo, un server Apache e un database MariaDB dedicato allo sviluppo.
3. Segui [l’installazione](docs/DEPLOY.md): importa `database/schema.sql` nel database vuoto e copia `config/example.php` in `config/local.php`. Usa soltanto dati dimostrativi.
4. Configura `app.base_path` per la sottocartella scelta e crea l’amministratore dal browser.

## Dove lavorare

- `index.php`: ingresso e selezione delle pagine tramite `?page=...`.
- `app/`: logica PHP, accesso ai dati e template.
- `assets/`: CSS, JavaScript e icone.
- `database/schema.sql`: schema per nuove installazioni MariaDB.
- `database/migrations/`: aggiornamenti delle installazioni esistenti.
- `scripts/`: soli comandi PHP per storico descrizioni, prompt roadmap e sync Gitea facoltativo.

Consulta [l’architettura](docs/ARCHITECTURE.md) prima di cambiare autenticazione, routing o persistenza. Conserva prepared statement, escaping HTML, validazione server e CSRF. Non aggiungere registrazione pubblica o fatturazione senza discuterne prima.

## Verificare una modifica

Controlla la sintassi dei file PHP modificati con `php -l percorso/file.php`. Se modifichi il prompt, esegui `php scripts/build-roadmap-prompt.php` e poi lo stesso comando con `--check`, includendo la risorsa generata nel commit.

Prova nel browser i flussi interessati e quelli collegati: login/logout, clienti, preventivi con totali e stampa, progetti e task. Verifica anche gli URL in sottocartella e, per modifiche UI, le dimensioni mobile. Le suite automatiche dell’ambiente privato non sono incluse nel repository pubblico: questi controlli manuali non equivalgono a una regressione automatica completa.

## Modifiche al database e pull request

Per cambiare il database aggiungi una migrazione SQL numerata e aggiorna anche lo schema iniziale. Prova sia un’installazione vuota sia l’aggiornamento di un database dimostrativo della versione precedente. Documenta ordine, prerequisiti e possibili effetti sui dati; non importare lo schema iniziale sopra un database esistente.

Nella pull request descrivi il problema, il comportamento ottenuto e le verifiche effettivamente eseguite, con versione PHP/MariaDB. Non includere configurazione locale, credenziali, dump, log o dati personali. Per problemi di sicurezza evita di pubblicare segreti o dati utilizzabili per accedere a installazioni reali.
