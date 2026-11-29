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


## Avvisi scadenze: SMTP e PWA

In **Impostazioni → Notifiche e scadenze** scegliere un anticipo da 0 a 30 giorni (predefinito 3), avvisi in app e riepilogo email indipendenti. Il periodo comprende oggi fino al giorno di anticipo incluso, nel fuso Europe/Rome. Sono inclusi preventivi in bozza/inviati, progetti attivi e task non completati di progetti attivi; esclusi elementi già scaduti, senza data, conclusi, in pausa e task assenti dalla roadmap Git.

Il collegamento **Notifiche** nella barra superiore mostra il conteggio non letto e apre l’elenco con link all’elemento. Il conteggio viene aggiornato ogni minuto con app visibile e connessa e al ritorno nella finestra. Segnare come letto conserva l’avviso nell’elenco e non modifica né la scadenza né il riepilogo email. Una data modificata genera un nuovo avviso. Nessun permesso browser richiesto: sono notifiche interne, disponibili anche nella PWA installata; non sono Web Push o notifiche del sistema operativo ad app chiusa. Senza JavaScript elenco e lettura funzionano al caricamento della pagina.

SMTP richiede un host senza schema/percorso, porta, STARTTLS (normalmente 587) o TLS diretto (normalmente 465), mittente e destinatario amministratore. Utente/password sono facoltativi per relay autenticati tramite rete; se richiesto dal provider usare una password applicativa. Sono verificati certificato e nome host; nessun fallback in chiaro. Il provider deve supportare AUTH LOGIN se si indicano credenziali. La password non viene rimandata al browser: campo vuoto conserva quella salvata, il controllo dedicato la cancella. Le credenziali sono conservate nel database, nel namespace riservato `notify:` escluso dalle impostazioni generiche: proteggere accesso DB e backup. L’email di prova usa i valori già salvati; accettazione SMTP non certifica consegna alla casella o assenza di filtri antispam.

Non occorrono migrazioni: si usa la tabella `settings`. Dopo aver salvato i dati, verificare **Invia email di prova** e simulare il riepilogo:

```sh
php /percorso/preventivi/scripts/send-notifications.php --dry-run
```

Per l’invio anche a PWA chiusa configurare cron con lo stesso utente dell’app e PHP CLI 8.1+ con PDO MySQL e OpenSSL. Esempio ogni giorno alle 09:00 (orario del server; impostarlo a Europe/Rome se desiderato):

```cron
0 9 * * * /usr/bin/php /percorso/preventivi/scripts/send-notifications.php
```

Lo script usa `config/local.php`, non avvia sessioni, non espone un endpoint HTTP ed esce con errore se l’invio fallisce. Non stampare configurazioni o credenziali nei log. `--dry-run` non invia né scrive stato. Nessun cron viene installato automaticamente e nessun deploy è implicito.

Un lock MariaDB per installazione impedisce invii cron concorrenti. Dopo accettazione SMTP viene salvata la data: al massimo un riepilogo riuscito al giorno, soltanto se ci sono scadenze. I riepiloghi successivi ripetono gli elementi ancora imminenti, anche se letti in app. Disabilitando le email si interrompono gli invii. Un errore permette il ritentativo; una disconnessione dopo DATA o un arresto fra accettazione e salvataggio dello stato può causare un duplicato al ritentativo: SMTP non garantisce consegna esattamente una volta. I vecchi marcatori letti vengono ripuliti dopo 60 giorni durante un invio riuscito.
