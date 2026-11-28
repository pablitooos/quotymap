<p align="center"><img src="docs/media/public-icon-192.png" width="80" alt="Quotymap: documento con segno di spunta"></p>

# Quotymap

**Preventivi facili e veloci. Solo quello che ti serve.**

Scegli il cliente, scrivi le voci, inserisci quantità e prezzi: **il tuo preventivo è pronto da stampare o salvare in PDF**. Quotymap nasce per questo, senza fatturazione, contabilità o moduli superflui che complicano il lavoro.

Ritrova le descrizioni già usate, personalizza l’intestazione con il tuo logo e tieni in ordine i clienti. Quando il preventivo diventa un progetto, puoi seguirne task e scadenze nello stesso spazio. E se lavori con agenti AI di coding, puoi anche raccogliere le loro roadmap in un riepilogo dei progetti.

![Illustrazione animata: scelta del cliente, compilazione delle voci e preparazione di un preventivo da stampare o salvare in PDF](docs/media/overview.gif)

<p align="center"><strong>Cliente → Voci e prezzi → Preventivo PDF</strong><br><sub>Semplice da usare · Nessuna fatturazione · Sul tuo server</sub></p>

[Installazione](#installazione-da-zero) · [Utilizzo](#utilizzo-quotidiano) · [Roadmap degli agenti AI](#dalla-roadmap-al-riepilogo) · [Illustrazione statica](docs/media/overview.png)

## Dal cliente al preventivo, in pochi passaggi

1. **Scegli il cliente.** Crea il contatto una volta e ritrovalo nei preventivi successivi.
2. **Aggiungi il lavoro da proporre.** Inserisci descrizioni, quantità e prezzi; riutilizza le voci già salvate. Quotymap calcola i totali.
3. **Salva e condividi.** Apri la stampa con la tua intestazione e scegli **Salva come PDF** dal browser.

## Quello che serve per lavorare

Clienti, preventivi e progetti personali nello stesso spazio, con un solo amministratore e i dati sul tuo server.

| Clienti | Preventivi | Progetti | Task e roadmap |
| --- | --- | --- | --- |
| Contatti, aziende e note | Righe, quantità, imposte e stampa PDF | Lavori personali o collegati a un cliente | Stati, scadenze e importazione da Gitea |

Dashboard con riepiloghi navigabili, ricerca e filtri, descrizioni riutilizzabili, logo aziendale, layout mobile, illustrazioni statiche e transizioni brevi. La versione attuale evita animazioni decorative continue e rispetta la preferenza di movimento ridotto. La PWA offre installazione nei browser compatibili e una pagina di ripiego offline; i dati aziendali richiedono la connessione. Non gestisce fatture, pagamenti o registrazioni pubbliche.

## Dalla roadmap al riepilogo

Per chi sviluppa con agenti AI, c’è anche un collegamento facoltativo alle roadmap. Non serve configurarlo per creare preventivi.

![Illustrazione del collegamento facoltativo: roadmap degli agenti AI, sync Git e riepilogo dei task](docs/media/roadmaps.gif)

1. **L’agente aggiorna la roadmap.** Nel tuo flusso di coding, chiedi all’agente di mantenere task brevi, ID stabili e stati nel blocco Markdown previsto. Da Progetti puoi copiare il prompt già pronto per preparare la roadmap.
2. **Tu sincronizzi i repository.** Dopo commit e push su Gitea, premi **Sincronizza Git** sul progetto oppure **Sincronizza tutti i Git** per aggiornare tutti i collegamenti attivi. Il cron è facoltativo.
3. **Quotymap costruisce il riepilogo automaticamente.** Importa ID, titolo e stato; aggiorna conteggi, avanzamento e prossimi passi. Le rinomine conservano l’identità del task; i task non più presenti restano conservati fuori dai conteggi.

**L’agente scrive la roadmap; Quotymap ti aiuta a seguirla.** L’importazione è deterministica e non richiede API AI o abbonamenti a modelli. Legge il blocco strutturato della roadmap, senza interpretare liberamente l’intero documento. Funziona con gli agenti che mantengono il [formato supportato](docs/GITEA-SYNC.md#formato-roadmap); il nome e il percorso del file sono configurabili. Il riepilogo si aggiorna alla sincronizzazione, senza monitoraggio continuo obbligatorio.

Le illustrazioni usano dati inventati. Versioni statiche: [preventivi](docs/media/overview.png) e [roadmap](docs/media/roadmaps.png).

## Requisiti

- PHP **8.1+** con PDO MySQL, mbstring, cURL, GD e Fileinfo.
- MariaDB e un database dedicato. L’utente dell’app usa SELECT, INSERT, UPDATE e DELETE; importazione e migrazioni richiedono un utente con i privilegi DDL necessari.
- Apache con le protezioni `.htaccess` abilitate, oppure regole equivalenti configurate e verificate su OpenLiteSpeed. Gli URL usano `index.php?page=...`: il routing funziona anche in sottocartella senza riscrivere gli URL.
- HTTPS per l’uso pubblico e per la PWA; `localhost` è l’eccezione di sviluppo prevista dai browser.

Nessun Composer, npm o servizio AI necessario per usare l’app.

## Installazione da zero

### 1. Scarica il progetto

```bash
git clone https://github.com/pablitooos/quotymap.git
cd quotymap
```

Colloca i file nella cartella servita dal web server. Gli script locali Debian/Ubuntu sotto descritti richiedono il percorso `/var/www/html/preventivi`.

### 2. Crea database e configurazione

Crea un database MariaDB vuoto con codifica `utf8mb4` e un utente dedicato. Importa **una sola volta, nel database vuoto**, [database/schema.sql](database/schema.sql), ad esempio tramite phpMyAdmin.

```bash
cp config/example.php config/local.php
```

Modifica `config/local.php`: inserisci host, porta, database, utente e password; imposta `app.base_path` a `/preventivi` se l’URL è `https://app.example.com/preventivi/`, oppure a `''` nella radice del sito. Lascia l’integrazione Gitea vuota se non la usi. Questo file contiene segreti e deve restare sul server, fuori da Git.

**Alternativa automatica locale:** su Debian/Ubuntu, con Apache, MariaDB, PHP e gruppo `www-data` già disponibili, colloca il progetto in `/var/www/html/preventivi` ed esegui:

```bash
bash scripts/setup-local.sh
```

Lo script richiede sudo, crea un nuovo database/utente `preventivi`, genera una password casuale e la configurazione locale, importa lo schema e abilita una configurazione Apache dedicata dopo il controllo di sintassi. Si interrompe se trova una configurazione, un database/utente omonimo o la configurazione Apache dedicata. Serve solo per nuove installazioni locali: non eseguire anche il setup manuale sullo stesso database.

### 3. Configura permessi e protezioni web

Consenti al processo PHP di scrivere in `storage/logos`, con proprietario e gruppo adatti al tuo server; evita permessi `0777`. Limita la lettura di `config/local.php` agli utenti di servizio necessari.

Prima di usare dati reali, verifica che le richieste HTTP a `config/local.php`, `database/schema.sql`, `.git/config`, `docs/` e `storage/` restituiscano **403 o 404**. Su OpenLiteSpeed configura esplicitamente le regole equivalenti se `.htaccess` non viene applicato. Guida completa: [docs/DEPLOY.md](docs/DEPLOY.md).

Per una preview con dominio locale, dopo aver configurato il database e `config/local.php`, puoi usare `sudo bash scripts/local-vhost.sh install`. Il vhost limita l’accesso alle richieste locali e apre l’app su `http://preventivi.local/`. Dettagli e rimozione in [docs/DEPLOY.md](docs/DEPLOY.md).

### 4. Crea l’amministratore

Apri l’URL configurato, ad esempio `http://localhost/preventivi/`, e crea l’unico amministratore. Il setup si disabilita dopo la creazione. Accedi e compila intestazione aziendale e valori predefiniti in **Impostazioni**; puoi caricare un logo PNG, JPEG o WebP fino a 2 MB.

## Utilizzo quotidiano

1. **Clienti:** crea un contatto con i dati necessari per i preventivi.
2. **Preventivi → Nuovo preventivo:** scegli il cliente, aggiungi descrizioni, quantità, prezzi e imposte; salva e apri la stampa. Dal browser scegli **Salva come PDF**. Le descrizioni precedenti vengono proposte durante la digitazione; **Gestisci voci** modifica il catalogo dei suggerimenti.
3. **Progetti → Nuovo progetto:** associa un cliente oppure lascia **Personale · nessun cliente**. Il preventivo è facoltativo.
4. **Apri una scheda progetto:** aggiungi task, scadenze e note; usa gli stati **Da fare**, **In corso** e **Completato**. Ricerca, filtri e ordinamento aiutano a trovare i prossimi passi.
5. **Impostazioni → Sicurezza accesso:** cambia la password confermando quella attuale; la nuova deve avere almeno 12 caratteri. Le altre sessioni vengono invalidate al successivo accesso.
6. **Dashboard:** segui riepiloghi e task aperti. **Ricordami per 30 giorni** è facoltativo al login; logout revoca l’accesso ricordato del browser.

Per importare task da una roadmap, configura Gitea soltanto lato server e usa **Collega repository Git**, poi **Sincronizza Git** o **Sincronizza tutti i Git**. L’app legge Gitea: non esegue push e non pubblica codice su GitHub. Formato, token di sola lettura e Cloudflare Access: [docs/GITEA-SYNC.md](docs/GITEA-SYNC.md).

Su HTTPS, usa **Installa app** quando disponibile oppure il menu del browser **Aggiungi a schermata Home**. La cache contiene soltanto asset pubblici; le pagine autenticate e i POST usano la rete. Installazione e comportamento dipendono dal browser e dal dispositivo.

## Aggiornamenti e backup

Prima di aggiornare conserva un backup riservato di database, `config/local.php` e `storage/logos`. Non importare lo schema iniziale sopra dati esistenti. Applica solo le migrazioni mancanti, in ordine, seguendo [docs/DEPLOY.md](docs/DEPLOY.md). Configurazione, database e loghi sono specifici dell’installazione e vanno preservati insieme.

`bash scripts/package-release.sh` prepara i file runtime per il proprio server; **include eventuali loghi personali e non è un archivio da pubblicare su GitHub**. Non esegue upload. Per una copia pubblica usa il flusso separato in [docs/PUBLICATION.md](docs/PUBLICATION.md).

## Sviluppo e verifiche

```bash
python3 tests/run-isolated.py integration.py
python3 tests/run-isolated.py security.py
php scripts/build-roadmap-prompt.php --check
```

Il runner richiede gli strumenti MariaDB, PHP con i moduli indicati, Python 3 e socket locali. Crea app, database e sessioni temporanei senza leggere `config/local.php`. Le suite browser richiedono anche Playwright e il relativo Chromium. Per rigenerare illustrazione e icone pubbliche: `python3 scripts/build-public-media.py` con Pillow nell’ambiente di sviluppo; non serve all’app.

[Architettura](docs/ARCHITECTURE.md) · [Roadmap](roadmap.md) · [Prove e limiti](docs/TESTS.md) · [Stampa](docs/PRINTING.md) · [Pubblicazione e privacy](docs/PUBLICATION.md)
