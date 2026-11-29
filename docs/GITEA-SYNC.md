# Roadmap Gitea → task Preventivi

La VPS legge le roadmap pubblicate su Gitea quando premi **Sincronizza Git** e aggiorna i task del progetto associato. Non usa servizi AI, non clona repository e non scrive su Gitea. Il contenuto discorsivo della roadmap resta nel repository; nell’app arrivano soltanto ID, titolo breve e stato. Il cron è facoltativo.

Flusso: pulsante autenticato in Preventivi → PHP sulla VPS → HTTPS → Cloudflare Access → Cloudflare Tunnel sul Raspberry → API Gitea. Le stesse funzioni possono essere eseguite anche da PHP CLI. Tunnel e credenziali vanno preparati sul proprio server; questa guida non costituisce un deploy già eseguito.

## Preparare Raspberry, Tunnel e accesso

1. Pubblicare il servizio Gitea tramite un hostname HTTPS del Tunnel, per esempio `https://git.example.com`. Se `cloudflared` gira sullo stesso Raspberry, l’origine può essere il servizio locale Gitea; non occorre esporre la porta del Raspberry sul router. Configurare Gitea per l’URL pubblico effettivo, evitando redirect verso un hostname diverso.
2. In Cloudflare Access creare un’applicazione Self-hosted che protegga l’hostname, incluse le richieste `/api/v1/*`.
3. Generare un service token dedicato a Preventivi. Aggiungere una policy con azione **Service Auth**, includendo quel token tramite selettore **Service Token**. L’app invia `CF-Access-Client-Id` e `CF-Access-Client-Secret`; una policy che richiede il login interattivo produce una pagina HTML o un redirect e impedisce il cron. Eventuali policy per l’accesso umano devono consentire separatamente la navigazione desiderata.
4. Usare un token API dell’account proprietario dei repository oppure un account dedicato con accesso di sola lettura ai repository da importare. Per il selettore dinamico abilitare `read:user` e `read:repository`, senza permessi di scrittura; l’elenco dipende dall’account associato al token. Un account dedicato deve già poter vedere i repository desiderati. Il routing Gitea applica gli scope utente e repository all’endpoint `/user/repos`: [sorgente ufficiale](https://github.com/go-gitea/gitea/blob/main/routers/api/v1/api.go).
5. Conservare i segreti sul server. Il token Gitea autentica l’accesso ai repository; la coppia del service token Cloudflare permette di attraversare Access. Sono credenziali distinte. Il token del connettore Tunnel serve a `cloudflared` sul Raspberry e non va copiato in Preventivi.

Riferimenti ufficiali: [Cloudflare service token e policy Service Auth](https://developers.cloudflare.com/cloudflare-one/access-controls/service-credentials/service-tokens/), [autenticazione API Gitea](https://docs.gitea.com/development/api-usage/), [lettura contenuti repository Gitea](https://docs.gitea.com/api/next/operations/repo-get-contents/). Consultare anche lo Swagger della propria versione Gitea.

## Configurare Preventivi

Il PHP che serve il sito deve avere PDO MySQL, cURL e mbstring. Se si usa anche la CLI, verificare questi moduli nell’eseguibile scelto: CLI e sito possono utilizzare installazioni PHP differenti.

Per aggiornare un database esistente fare prima un backup e importare `database/migrations/002_gitea_roadmaps.sql` tramite phpMyAdmin. Non importare lo schema iniziale sopra dati esistenti. Una nuova installazione usa lo schema completo aggiornato. Applicare le migrazioni precedenti se il database non le contiene ancora.

In `config/local.php`, aggiungere la chiave `gitea` all’array restituito, conservando le chiavi `db` e `app` esistenti:

```php
'gitea' => [
    'base_url' => 'https://git.example.com',
    'token' => 'TOKEN_GITEA_SOLA_LETTURA',
    'cf_access_client_id' => 'CLIENT_ID_ACCESS',
    'cf_access_client_secret' => 'CLIENT_SECRET_ACCESS',
    'allow_private_ips' => false,
],
```

`base_url` è l’URL di Gitea, senza `/api/v1` e senza credenziali nell’URL. Se l’installazione Gitea usa un sottopercorso, includerlo. Con Tunnel resta un hostname pubblico HTTPS: `allow_private_ips` deve rimanere `false`. L’eccezione per indirizzi privati è destinata ai test locali controllati, non è necessaria per raggiungere il Raspberry attraverso Cloudflare. Se Access non è utilizzato, lasciare entrambi i campi Cloudflare vuoti; quando è utilizzato servono entrambi.

Non inserire token nella UI, nei repository, nelle roadmap o nei comandi cron. Non condividere `config/local.php` o stamparne il contenuto nei log. Usare permessi file limitati agli utenti che eseguono PHP e cron; verificare che configurazione, script CLI e directory interne siano inaccessibili via HTTP come descritto in [DEPLOY.md](DEPLOY.md).

### Esclusioni SFTP e permessi dello script

Mantenere `scripts` e `docs` nelle esclusioni SFTP. Per la sincronizzazione tramite pulsante non serve caricare `scripts/sync-roadmaps.php` né la documentazione sulla VPS. Trasferire forzatamente il solo script se si desidera usare anche la CLI o il cron. Il cron esegue `php /percorso/preventivi/scripts/sync-roadmaps.php`: al file PHP serve il permesso di lettura, non quello di esecuzione. Usare `0600` se il cron gira con lo stesso utente proprietario del file, oppure `0640` se legge tramite il gruppo assegnato. Anche le directory superiori devono essere attraversabili e configurazione/moduli dell’app leggibili dall’utente del cron. Non cambiare proprietari o gruppi senza conoscere l’utente effettivo del cron e di PHP.

Il file contiene una guardia `PHP_SAPI !== 'cli'` che risponde 404 prima di caricare configurazione o database. Il `.htaccess` dell’app nega inoltre l’accesso HTTP a `scripts`, quando le regole sono applicate dal server. Dopo il caricamento verificare una risposta 403/404 al percorso web dello script; i permessi filesystem non sostituiscono queste protezioni. Lo script non si richiama direttamente tramite URL: la sincronizzazione web usa il pulsante autenticato nell’app.

Le esclusioni SFTP non influenzano la lettura da Gitea. Versionare e pubblicare la roadmap sul branch Gitea configurato: il solo caricamento forzato sulla VPS non aggiorna il contenuto letto dall’integrazione. Non occorre rendere la directory `docs` accessibile dal web.

Nell’app aprire **Progetti → Collega repository Git** (oppure **Gestisci collegamento Git**). Con la configurazione Gitea presente l’elenco si carica all’apertura: usare **Filtra repository** e scegliere un elemento in **Repository Gitea**. Proprietario e nome vengono compilati automaticamente; per una nuova associazione viene proposto il branch predefinito. Il branch resta modificabile e quello di un collegamento esistente non viene sostituito automaticamente. **Carica altri** aggiunge le pagine successive; il filtro cerca nei repository già caricati. **Aggiorna elenco** rilegge la prima pagina. Il catalogo è condiviso fra le schede soltanto in memoria nella pagina aperta.

Il caricamento dell’elenco e la selezione non salvano l’associazione e non importano task: premere **Salva collegamento Git**. Un collegamento corrente resta selezionato anche se non compare nel catalogo; senza JavaScript o se Gitea non risponde usare **Inserimento manuale**. Esempio manuale: proprietario `demo`, repository `sito-cliente`, branch `main`. La roadmap deve essere presente nel branch indicato su Gitea dopo commit e push.

Per i nuovi collegamenti la ricerca è **Automatica**: prova `docs/roadmap.md`, poi `ROADMAP.md` nella radice soltanto se il primo percorso risponde HTTP 404. Le maiuscole contano. Se entrambi esistono, prevale `docs/roadmap.md`; errori di accesso, rete o formato interrompono l’importazione senza cercare un altro file.

L’icona a ingranaggio accanto a **Roadmap** apre le opzioni: scegliere **Percorso personalizzato**, inserire un percorso relativo alla radice (per esempio `roadmap.md`) e salvare. Per ripristinare la ricerca scegliere **Automatica**. Funziona anche senza JavaScript. I collegamenti già salvati conservano il loro percorso come personalizzato: nessuna conversione silenziosa. Cambiare il solo percorso mantiene task, ID e ultima importazione riuscita; dopo il salvataggio premere **Sincronizza Git**. Usare gli stessi ID quando si sposta la stessa roadmap. Non occorre scollegare il repository.

Il selettore non richiede nuove migrazioni oltre alla 002. Per aggiornare il rilascio precedente trasferire, con il proprio flusso di deploy, `index.php`, `app/actions.php`, `app/roadmaps.php`, il nuovo `app/repository-picker.php`, `app/views/project-repository.php`, `assets/app.js` e `assets/app.css`. Conservare la configurazione privata della VPS. Il browser chiama soltanto l’app Preventivi: token Gitea e Cloudflare restano sul server. L’endpoint di elenco richiede sessione amministratore e CSRF e non aggiorna task o collegamenti. [API ufficiale di elenco Gitea](https://docs.gitea.com/api/operations/user-current-list-repos/).

## Formato roadmap

Il parser legge un solo blocco delimitato dai seguenti commenti, su righe separate. Ogni riga task segue esattamente questo modello:

```markdown
<!-- preventivi:tasks:start -->
- [ ] T01 | Login amministratore | todo
- [ ] T02 | Collegamento repository | in_progress
- [x] T03 | Importazione task | completed
<!-- preventivi:tasks:end -->
```

Regole:

- Il blocco è obbligatorio, univoco e può essere vuoto. Per indicare deliberatamente una roadmap senza task mantenere entrambi i delimitatori, senza righe task in mezzo.
- ID univoco nel blocco, stabile nel tempo, lungo da 1 a 64 caratteri ASCII e conforme a `[A-Za-z0-9][A-Za-z0-9._-]{0,63}`. Non riutilizzare un vecchio ID per un’attività diversa. Cambiare ID equivale a introdurre un task nuovo e far scomparire quello precedente.
- Titolo su una riga, non vuoto, massimo 120 caratteri. Puntare a 3–8 parole. Non inserire il separatore `|` nel titolo.
- Stati ammessi: `todo`, `in_progress`, `completed`. Usare `[ ]` per i primi due e `[x]` per `completed`; checkbox e stato devono concordare.
- Massimo 1000 task. Dentro il blocco usare soltanto righe task nel formato indicato e righe vuote; mantenere note, intestazioni, dipendenze e dettagli fuori dal blocco.
- Formato non valido, ID duplicati o delimitatori mancanti impediscono l’importazione: non sono un invito a cancellare i task già presenti.

In **Progetti → Copia prompt roadmap** è disponibile il testo pronto per Claude Code/Codex; il pannello **Prompt roadmap per Claude/Codex** consente anche la copia manuale.

Il [prompt di conversione](ROADMAP-PROMPT.md) permette di preparare roadmap esistenti con Claude Code o Codex. Il suo uso riguarda il lavoro sul repository; il cron non chiama alcun modello AI.

## Sincronizzare dal progetto

Dopo aver salvato il collegamento, premi **Sincronizza Git** nella scheda del progetto, accanto al riepilogo Git. Il comando legge la roadmap già pubblicata sul branch configurato, aggiorna i task e mostra quanti sono nuovi, aggiornati, assenti o invariati. Durante l’operazione il pulsante mostra **Sincronizzazione…**; al termine la pagina torna al progetto aggiornato. Funziona anche senza JavaScript.

Il pulsante richiede accesso amministratore e token CSRF. Non effettua commit, push o scritture su Gitea. Se la connessione è sospesa, riattivarla in **Gestisci collegamento Git**; se la configurazione Gitea manca, completarla sul server. Un errore conserva i task dell’ultima importazione riuscita. Non occorre impostare un cron.

Nell’intestazione di **Progetti**, **Sincronizza tutti i Git** aggiorna con un clic tutti i collegamenti attivi, anche quando i filtri nascondono alcuni progetti. Mantieni aperta la pagina: vedrai avanzamento ed esiti, poi l’elenco si ricaricherà con i dati aggiornati. Gli errori dei singoli repository non fermano gli altri; sessione scaduta o connessione interrotta richiedono di verificare l’esito e ricaricare prima di riprovare. I collegamenti sospesi sono esclusi. Con storage del browser non disponibile, usa **Visualizza progetti aggiornati** al termine. La funzione collettiva richiede JavaScript; i pulsanti individuali continuano a funzionare senza.

Per T15 trasferire con il proprio flusso **index.php**, **app/repository-sync.php** (nuovo), **app/views/projects.php**, **assets/app.js** e **assets/app.css** insieme. Non servono migrazioni o nuove credenziali; conservare le dipendenze dei precedenti aggiornamenti. Il trasferimento resta un’operazione esplicitamente autorizzata dall’utente.

Per aggiornare la versione che contiene già il selettore, includendo pulsante e percorsi automatici, trasferire `app/actions.php`, `app/roadmaps.php`, `app/views/project-repository.php`, `assets/app.js` e `assets/app.css`. Nessuna nuova migrazione o modifica delle esclusioni SFTP. Le credenziali già configurate restano valide; non serve caricare la documentazione per usare queste funzioni.

## Eliminare task assenti superati

Un nuovo sync conserva i task non più presenti nella roadmap nella sezione
**task assenti dalla roadmap**, fuori dai conteggi. Per eliminarne uno aprire
quella sezione e usare **Elimina task assente** sulla sua riga. L’azione richiede
login amministratore e CSRF; non modifica Git né effettua richieste remote.
Elimina soltanto il task scelto e il relativo collegamento. Gli altri task e
l’associazione del repository restano invariati; nessuna nuova migrazione.
Un ulteriore sync non lo ricrea finché l’ID resta assente dal file. Se l’ID torna
nella roadmap verrà importato nuovamente: non riutilizzare ID dismessi per altro.
Una sincronizzazione in corso impedisce l’eliminazione; ricaricare la pagina e
riprovare quando conclusa. Un task già riattivato non può essere eliminato con
un vecchio form.

Per aggiornare una versione priva del pulsante trasferire con il proprio flusso
approvato **solo** `app/roadmaps.php`, `app/actions.php` e `app/views/projects.php`.
Non sostituire la configurazione privata e non importare schema o migrazioni.
Verifica la sincronizzazione su un database di sviluppo e un repository dimostrativo prima di usarla con dati reali.

## CLI e cron facoltativi

Dalla cartella del progetto, eseguire prima:

```sh
php scripts/sync-roadmaps.php --dry-run
```

Il dry run verifica accesso e parsing e mostra le modifiche previste senza scrivere task o stato della sincronizzazione. Controllare il riepilogo prima della prima esecuzione effettiva:

```sh
php scripts/sync-roadmaps.php
```

Solo se si desiderano aggiornamenti automatici, dopo una prova riuscita configurare il cron con l’utente autorizzato a leggere la configurazione e ad accedere al database. Esempio ogni 15 minuti; sostituire cartella ed eseguibile PHP con quelli reali della VPS:

```cron
*/15 * * * * /usr/bin/php /percorso/preventivi/scripts/sync-roadmaps.php
```

Configurare la destinazione dell’output cron e degli errori fuori dalla directory pubblica, con permessi limitati. Non inserire segreti sulla riga di comando. Non impostare il cron sul Raspberry: è la VPS a interrogare Gitea. Nessun webhook o endpoint pubblico di importazione è necessario.

## Comportamento dei task

La roadmap è la fonte dei titoli e degli stati dei task importati. A parità di progetto e ID, sincronizzare più volte aggiorna lo stesso task. Una rinomina del titolo conserva il collegamento; un task manuale non viene abbinato solo perché ha lo stesso titolo. I task manuali restano indipendenti.

Un task precedentemente importato ma assente dall’ultimo blocco valido viene segnalato come assente dalla roadmap, conservando i suoi dati. Non viene cancellato o completato automaticamente. Se torna con lo stesso ID, viene nuovamente riconosciuto. La barra di avanzamento conta attività completate sul totale, non stima tempo o impegno residuo.

Se Raspberry, Tunnel o Gitea non rispondono, i dati già importati restano disponibili. Anche un’autenticazione fallita o una roadmap non valida conserva i task dell’ultima importazione riuscita. Controllare l’esito e la data dell’ultima sincronizzazione nel progetto; la frequenza cron non garantisce che i dati siano aggiornati quando la sorgente è offline.

Prima dell’uso reale verificare almeno: lettura attraverso il proprio Tunnel, prima importazione, aggiornamento dello stesso ID, segnalazione di un ID rimosso, conservazione dei task con connessione fallita e indipendenza di un task manuale. La verifica locale non certifica il collegamento alla propria VPS o al Raspberry.

## Aggiornamento pulsante prompt roadmap

Trasferire con il proprio flusso di deploy `app/views/projects.php`, `app/views/roadmap-prompt.php`, `app/roadmap-prompt.txt`, `assets/app.js` e `assets/app.css`. Nessuna migrazione o modifica delle credenziali. `docs` e `scripts` possono restare esclusi dall’SFTP: il testo è incluso nella risorsa runtime e nel pacchetto di rilascio. Nessun upload viene eseguito durante la generazione del prompt.

### Eliminazione collettiva

Quando un progetto ha più task assenti, il pannello **task assenti dalla roadmap** offre **Elimina tutti i task assenti**, con conteggio e conferma. Rimuove soltanto i task ancora assenti di quel progetto al momento dell’operazione: conserva quelli manuali, presenti nella roadmap, riattivati da un sync e appartenenti ad altri progetti. Usa lo stesso blocco della sincronizzazione e restituisce il numero effettivamente eliminato. L’operazione è definitiva; un ID che ricompare nella roadmap potrà essere importato nuovamente.
