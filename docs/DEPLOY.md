# Installazione e trasferimento

Nessun deploy è stato effettuato. Lo staging iniziale è `/percorso/di/sviluppo/preventivi`. L’utente ha creato `/var/www/html/preventivi` scrivibile per lo sviluppo; usare questa directory per aprire il progetto dal browser. Non rendere tutta la document root scrivibile universalmente.

## Locale

Verificati PHP 8.3, PDO MySQL e risposta HTTP 200 di Apache su localhost. MariaDB locale configurato, account amministratore creato dall’utente, protezioni HTTP verificate su Apache; T01–T09 completati come registrato nella roadmap. `sudo` richiede password.

Creare DB e utente dedicati (non usare root nell'app), importare `database/schema.sql`, compilare `config/local.php` seguendo l'esempio applicativo e aprire `http://localhost/preventivi/` dopo aver collocato il progetto nella document root. Completare il setup del primo amministratore e i controlli della roadmap.

## VPS OpenLiteSpeed

1. Verificare PHP 8.1+, PDO MySQL, virtual host, percorso della sottocartella in `public_html` e URL HTTPS. PHP CLI e PHP del sito possono differire.
2. Fare backup dei file e del DB esistenti. Preparare DB e utente dedicati sulla VPS.
3. Configurare FTP-sync con il percorso remoto reale, preferendo SFTP/FTPS se disponibile. Non sincronizzare `.git`, `.vscode`, `.github`, log, backup, dump e configurazione locale. Conservare le credenziali fuori dai file condivisi; evitare cancellazioni remote automatiche.
4. Esportare struttura e dati con phpMyAdmin locale; importare con phpMyAdmin VPS. Il dump contiene dati personali e hash: non caricarlo nella cartella pubblica.
5. Sincronizzare i file applicativi e creare `config/local.php` sul server con credenziali VPS. Usare permessi minimi compatibili con l'hosting, mai 0777.
6. Verificare HTTPS, login/logout, dashboard, clienti, preventivi e stampa, progetti e task, con URL in sottocartella.
7. Controllare via HTTP che `config/local.php`, `database/schema.sql`, `AGENTS.md`, documenti e file nascosti non espongano contenuti. 403/404 sono accettabili; contenuti visibili bloccano il rilascio.

OpenLiteSpeed può gestire `.htaccess` diversamente da Apache: non presumere che `Require all denied` venga applicato. Se i controlli falliscono, configurare i contesti/accessi del virtual host oppure spostare configurazione e SQL fuori dalla document root adattando il codice prima di pubblicare.

Per gli aggiornamenti fare backup, applicare migrazioni verificate e sincronizzare solo i file necessari. Per ripristinare usare file e database della stessa versione. Non importare lo schema iniziale sopra dati esistenti senza procedura verificata.

## Anteprima locale `preventivi.local`

Per esporre la copia locale su Apache, prima configura un database di anteprima separato e `config/local.php`. Poi esegui `sudo bash scripts/local-vhost.sh install`: lo script aggiunge un vhost dedicato con `Require local`, registra `127.0.0.1 preventivi.local` in `/etc/hosts`, esegue `apache2ctl configtest` e ricarica Apache. Non cambia il vhost predefinito né il sito VPS. Apri `http://preventivi.local/` e crea un amministratore per la copia di anteprima. Per rimuovere soltanto vhost e voce hosts esegui `sudo bash scripts/local-vhost.sh remove`; database e configurazione restano disponibili.

Se la preview usa l’istanza temporanea su `127.0.0.1:3307`, trasferisci i dati nel MariaDB di sistema con `sudo bash scripts/migrate-preview-db-to-system.sh`. Lo script si interrompe senza modifiche se il database o l’utente di destinazione esistono già; altrimenti copia i dati, crea un account SQL dedicato, aggiorna `config/local.php`, verifica la connessione applicativa e arresta l’istanza temporanea. I file del vecchio database restano disponibili per un eventuale ripristino.

Per l’integrazione Gitea seguire [GITEA-SYNC.md](GITEA-SYNC.md): backup e migrazione `002_gitea_roadmaps.sql`, configurazione server separata e prova del pulsante **Sincronizza Git** nel progetto. Il pacchetto runtime include anche `scripts/sync-roadmaps.php`, protetto dall’accesso HTTP e utilizzabile solo con PHP CLI: è facoltativo per chi desidera anche cron o comandi da terminale. Con sincronizzazione soltanto manuale si possono mantenere `scripts` e `docs` escluse dai trasferimenti. La migrazione SQL resta da importare separatamente se non è già applicata; il pulsante non richiede una nuova migrazione. Nessun cron o collegamento remoto viene attivato dalla preparazione del pacchetto.

## Setup locale automatizzato

Dalla directory definitiva del progetto eseguire `bash scripts/setup-local.sh`. Lo script crea soltanto un database e un utente nuovi chiamati `preventivi`, importa lo schema e genera `config/local.php` con password casuale non stampata. Si interrompe se configurazione, database o utente esistono già: in tal caso usare phpMyAdmin e la configurazione manuale senza sovrascrivere dati. Il comando non è destinato alla VPS.

Per preparare i soli file runtime eseguire `bash scripts/package-release.sh`; il percorso prodotto è stampato e non contiene credenziali, schema, documenti o test. Creare la configurazione VPS separatamente e importare il DB tramite phpMyAdmin.

Lo script `setup-local.sh` richiede sudo una sola volta, crea il DB tramite `setup-local-db.sh` e abilita `.htaccess` solo per `/var/www/html/preventivi` con una configurazione Apache dedicata. Esegue `apache2ctl configtest` prima del reload e rimuove la nuova configurazione se il controllo fallisce; non modifica la configurazione generale di localhost. Non sovrascrive una configurazione Apache dedicata già presente.

## Aggiornamento sicurezza e verifica VPS

L’aggiornamento T08 richiede soltanto i file aggiornati, compreso `app/auth.php` e `.htaccess`: nessuna migrazione DB. I contatori login usano il namespace riservato `auth:ip:` della tabella settings, con i normali privilegi SELECT/INSERT/UPDATE/DELETE già previsti. Non modificare quei record a mano su un sito attivo. I record scaduti vengono eliminati al login successivo. Un’esportazione tramite phpMyAdmin può includerli: non contengono password/IP in chiaro, ed eventuali blocchi scadono entro la finestra prevista.

Dopo l’aggiornamento effettuare nuovamente il login. Sono previsti massimo 5 tentativi login per IP in 15 minuti, scadenza dopo 30 minuti di inattività o 8 ore complessive e rinnovo dell’identificativo ogni 15 minuti. Sul sito HTTPS controllare che PHP rilevi HTTPS e che il cookie abbia Secure, HttpOnly, SameSite=Lax e path della sottocartella. Non abilitare la fiducia automatica in header inoltrati dal client. Con reverse proxy/CDN configurare l’IP reale nel virtual host usando esclusivamente proxy attendibili; il limite per IP non copre attacchi distribuiti.

Gli header CSP ammettono soltanto risorse dello stesso sito e gli stili inline necessari all’attuale interfaccia. Non aggiungere script esterni o inline senza rivedere questa policy. Le pagine PHP inviano Cache-Control no-store; evitare regole OpenLiteSpeed/CDN che forzino la cache delle pagine autenticate. Conservare i file sessione PHP fuori dalla public_html con permessi del servizio PHP.

Per T10 raccogliere prima l’URL definitivo e il percorso remoto reale. Rigenerare il pacchetto dei soli file runtime, caricarlo con FTP-sync, creare la configurazione VPS separata e importare il database tramite phpMyAdmin. Verificare ancora config/local.php, app/auth.php, directory interne, file nascosti e backup via HTTP. I controlli locali Apache non certificano il comportamento di OpenLiteSpeed: applicare e verificare le rewrite nel virtual host e l’eventuale caricamento .htaccess, senza presumere il supporto a direttive Apache come Require. Completare TLS, login/logout, sessioni e flussi principali sul server reale prima di segnare T10 completato.

## Estensioni: logo e progetti personali

L’installazione locale è già stata aggiornata dall’utente con `bash scripts/upgrade-local-db.sh`. Il comando è riservato al percorso locale: crea un dump prima della modifica in /var/backups/preventivi (directory root 0700, file 0600), applica database/migrations/001_personal_projects_task_status.sql e prepara storage/logos scrivibile da Apache con gruppo www-data e modo 2770. Non riusare setup-local.sh per aggiornare dati esistenti.

Per una nuova installazione, database/schema.sql include progetti con cliente facoltativo e task con stato. Per aggiornare un eventuale database VPS precedente, effettuare un backup e importare soltanto la migrazione 001 tramite phpMyAdmin; per il primo trasferimento dell’attuale DB locale già aggiornato basta l’esportazione completa, senza riapplicare lo schema iniziale sui dati.

In Impostazioni → Logo aziendale caricare PNG/JPEG/WebP fino a 2 MB. La piattaforma lo mostra sui preventivi e sul PDF. Il pacchetto di rilascio include storage/.htaccess e gli eventuali file PNG generati presenti in storage/logos, con nomi casuali validi; non include backup, configurazione locale o file caricati arbitrari. Dopo aver scelto il logo, rigenerare il pacchetto prima di trasferire. Il dump contiene il nome del logo, non l’immagine: preservare insieme database e directory dei loghi.

Sulla VPS assegnare storage/logos al proprietario/gruppo corretti del servizio PHP (OpenLiteSpeed può usare un utente diverso da www-data), consentendone la scrittura senza 0777. Verificare PHP GD/Fileinfo, limiti upload/post sufficienti per 2 MB e accesso diretto HTTP negato a storage. Non applicare cancellazioni automatiche FTP-sync ai loghi esistenti. Testare caricamento, sostituzione, rimozione e PDF con logo sul server definitivo.

## Storico descrizioni, sidebar e favicon

Il DB locale contiene già lo storico delle descrizioni esistenti, importate con `php scripts/backfill-description-history.php`. Le nuove descrizioni vengono aggiunte automaticamente al salvataggio, mentre modifica e cancellazione di un preventivo conservano quelle precedenti. Lo storico usa settings, quindi viene trasferito insieme al dump phpMyAdmin; non richiede un’ulteriore modifica dello schema. Per aggiornare una diversa installazione precedente che non importa questo dump, eseguire il backfill con PHP CLI dopo aver aggiornato i sorgenti. È uno script di manutenzione locale/CLI, non un endpoint HTTP e non viene inserito nel pacchetto runtime. Verificare mbstring sul PHP VPS.

Il pacchetto contiene app/quote-history.php, i template aggiornati e assets/favicon.webp. Il logo della sidebar usa gli stessi file dei PDF, da preservare in storage/logos. La favicon dell’installazione può essere personalizzata; l’esportazione pubblica descritta in PUBLICATION.md la sostituisce con un’icona neutra. Non sono necessari accessi a domini esterni per caricare le icone.

## File FTP-sync predisposto

Configurazione locale in `.vscode/ftp-sync.json` e modello in docs/ftp-sync.example.json. Istruzioni specifiche dell’estensione installata in [FTP-SYNC.md](FTP-SYNC.md), compresa apertura del workspace preventivi, campi da compilare e scelta Safe-sync. Nessuna connessione effettuata.
