# Installazione e aggiornamenti

## Nuova installazione

1. Prepara PHP 8.1+ con PDO MySQL, mbstring, cURL, GD e Fileinfo, Apache oppure OpenLiteSpeed configurato per eseguire PHP, e MariaDB.
2. Colloca i sorgenti nella cartella del sito. Crea un database MariaDB vuoto e un utente dedicato; importa una sola volta `database/schema.sql`, ad esempio con phpMyAdmin.
3. Copia `config/example.php` in `config/local.php` e imposta la connessione. Configura `app.base_path` con la sottocartella URL (ad esempio `/quotymap`) oppure `''` alla radice. Mantieni disattivata l’integrazione Gitea se non serve.
4. Consenti a PHP la scrittura in `storage/logos` con permessi minimi adeguati al server. Evita `0777` e proteggi la configurazione locale.
5. Apri il sito, crea il primo amministratore e prova login/logout, clienti, preventivi, stampa, progetti e task. Il setup si disabilita dopo la creazione dell’amministratore.

Lo schema e le migrazioni richiedono un account con i privilegi DDL necessari. L’utente usato normalmente dall’app necessita di SELECT, INSERT, UPDATE e DELETE. In sviluppo usa un database separato e dati inventati.

## Server web

Abilita HTTPS nell’installazione pubblica. Su Apache abilita `.htaccess` e mod_rewrite per applicare i blocchi d’accesso: il routing dell’app usa query string, senza richiedere rewrite degli URL. Su OpenLiteSpeed configura e verifica regole equivalenti nel virtual host.

Prima di inserire dati reali controlla via HTTP che `config/local.php`, `database/schema.sql`, `.git/config`, `app/auth.php`, `docs/` e `storage/` restituiscano 403 o 404. I file interni non devono essere scaricabili. Non pubblicare dump, backup, log o credenziali nella document root.

Controlla cookie Secure su HTTPS, HttpOnly e SameSite, path della sottocartella e assenza di cache per le pagine autenticate. Dietro proxy configura l’IP reale esclusivamente per proxy attendibili.

## Aggiornamenti

Conserva un backup riservato di database, `config/local.php` e `storage/logos`. Aggiorna i sorgenti preservando questi dati e applica soltanto le migrazioni mancanti, in ordine numerico. Non reimportare lo schema iniziale sopra dati esistenti. Per tornare indietro servono file e database della stessa versione.

Su installazioni precedenti, `php scripts/backfill-description-history.php` permette di inizializzare lo storico dalle descrizioni dei preventivi esistenti. Richiede la configurazione dell’installazione e modifica il database: eseguilo solo dopo backup. Per Gitea consulta [GITEA-SYNC.md](GITEA-SYNC.md); il comando PHP CLI per cron è facoltativo.

Per modificare il codice consulta [CONTRIBUTING.md](../CONTRIBUTING.md).
