# Verifica successiva alla pubblicazione — 18 ottobre 2026

## Audit di aggiornamento — 25 novembre 2026

Il sorgente locale mantiene CSP e X-Frame-Options restrittivi in `app/bootstrap.php`. Un controllo GET anonimo della VPS conferma però che la risposta HTTPS pubblica continua a inviare soltanto `Content-Security-Policy: upgrade-insecure-requests` e `X-Frame-Options: SAMEORIGIN`; la differenza non è risolta. Cache-Control no-store, nosniff e HSTS sono presenti. Il login è visibile senza dati applicativi. Le richieste anonime a configurazione, schema, codice backend, storage, script CLI e `.git/config` hanno restituito HTTP 403 senza esporre contenuti. Dettagli e azioni per il gestore hosting in [HOSTING-HEADERS.txt](HOSTING-HEADERS.txt).

La revisione del codice ha aggiunto un cambio password amministratore autenticato con invalidazione delle altre sessioni, una correzione di contrasto per i badge Bozza/Da fare e il caricamento aggregato dei repository e dei task nella vista Progetti. Nessuna modifica è stata pubblicata sulla VPS. MFA o restrizione di rete restano possibili misure aggiuntive per l’accesso amministrativo pubblico. Le suite automatiche e le pagine autenticate non sono state rieseguite in questo audit.

L’utente riferisce sincronizzazione FTP, importazione DB e funzionamento corretto sulla VPS. Questo conferma l’avvio, non una verifica indipendente della sicurezza di OpenLiteSpeed. URL fornito successivamente: https://app.example.com/preventivi/ . Eseguiti controlli HTTP anonimi in sola lettura il 18 ottobre 2026; risultati più sotto. Nessuna garanzia di invulnerabilità o certificazione.

## Verificato sul codice locale

Revisione mirata di entrypoint, azioni, sessioni, logo, storico e regole HTTP. Presenza di controllo login sulle pagine riservate e sulle mutazioni, CSRF, query parametrizzate, escaping HTML, password hash, contatori login persistenti per IP, timeout/rotazione sessioni, controllo MIME e ricodifica logo, percorsi immagine vincolati, header no-store/CSP e direttive di blocco file. Non è un penetration test completo.

La suite isolata aggiornata supera 29 controlli di autenticazione/sessione: nessun tentativo di accesso o modifica dei dati sulla VPS è stato effettuato durante questi test.

## Correzione preparata

In app/auth.php la sessione autenticata viene ora associata all’installazione PHP tramite app_context. Questo impedisce di accettare una sessione di un’app diversa che condivida lo stesso archivio PHP e utilizzi variabili user_id/timestamp simili. Test di sessione con contesto di un altro progetto respinto. Non sostituisce la separazione dei processi/permessi fra siti.

Il file va sincronizzato sulla VPS con FTP-sync; l’agente non lo ha pubblicato. Le sessioni precedenti al cambiamento richiederanno nuovamente il login. Nessuna migrazione DB. Una variazione del percorso dell’installazione invalida analogamente le sessioni, intenzionalmente.

## Da verificare sul server reale

Con l’URL pubblico: TLS/certificato, redirect HTTP, header effettivi, cookie Secure, pagina login anziché setup, assenza di dati senza autenticazione, blocchi 403/404 di config/backend/storage/backup e assenza di listing. Non basta che un file PHP risponda vuoto 200 per dimostrarne la protezione.

Richiedono accesso amministrativo al server: patch PHP/OpenLiteSpeed/MariaDB/GD, permessi e proprietari, isolamento PHP fra siti, esposizione MariaDB/phpMyAdmin/pannello, configurazione proxy/IP reale, caching, log e backup ripristinabili. Non verificati dall’agente.

Il throttling attuale è per IP e non copre tentativi distribuiti da molti IP. Non sono implementati MFA, VPN o un controllo di accesso aggiuntivo del virtual host. Valutare MFA o accesso limitato per il gestionale amministrativo pubblico.

Riferimenti: https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html e https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html .

## Risultati esterni — https://app.example.com/preventivi/

Verifiche GET senza credenziali, invio di form, tentativi di login, scansione di porte o modifiche ai dati. Tutti i risultati riguardano il comportamento pubblico visto attraverso il front-end che si identifica come Cloudflare; non dimostrano la configurazione o la versione del server origin.

- URL principale HTTPS 200 con login e senza pagina di setup. Connessione HTTPS accettata dal client con verifica certificato predefinita, non un audit completo TLS.
- Otto percorsi riservati (dashboard, clienti, preventivi, progetti, impostazioni, voci, logo e dettaglio preventivo) mostrano il login per il visitatore anonimo.
- Venti percorsi interni/configurazione/storage/backup restituiscono HTTP 404; nessun listing osservato. I file assenti non si distinguono dai file negati con 404: questo non prova da solo quale regola agisca all’origine.
- Cookie preventivi_session: Secure, HttpOnly, SameSite=Lax, Path=/preventivi/. Nessun identificativo di sessione conservato nel report.
- Cache-Control: no-store, private; Cloudflare risponde CF-Cache-Status DYNAMIC sul login.
- Nosniff, HSTS e protezione frame SAMEORIGIN presenti. HSTS osservato: max-age=15552000; includeSubDomains; preload (presenza della direttiva, non verifica di iscrizione a liste preload).
- CSS, favicon e JS HTTP 200. Primo tentativo JS in timeout, retry riuscito.
- HTTP passa a HTTPS nel controllo ripetuto con lo stesso User-Agent. Primo tentativo senza tale header aveva dato 403; risultato transitorio non interpretato come configurazione permanente.

### Differenza negli header da risolvere

Osservato un solo header CSP: `upgrade-insecure-requests`. Mancano le direttive di limitazione di script, oggetti, form e frame presenti in app/bootstrap.php locale. Osservato inoltre X-Frame-Options SAMEORIGIN invece del DENY locale. Sono differenze riprodotte anche con query nuova per ridurre effetti di cache.

Questo non dimostra una vulnerabilità sfruttabile o un accesso ai dati, ma rende inefficace la policy CSP aggiuntiva prevista dall’app. Non è possibile attribuirne la causa al solo Cloudflare o al solo OpenLiteSpeed: può dipendere anche da file pubblicati diversi, regole del virtual host o trasformazioni degli header nel proxy.

Azioni concrete, senza modificare globalmente gli altri siti:

1. Sincronizzare le versioni locali di app/auth.php (contesto sessione) e app/bootstrap.php (header attesi). Il codice di quest’ultimo contiene già la policy completa.
2. Ripetere la verifica HTTPS. Se la CSP resta diversa, controllare regole di risposta/header del virtual host e del proxy per il solo percorso /preventivi/; preservare gli header dell’app oppure configurare gli stessi valori limitatamente a quella cartella.
3. Valore CSP atteso: `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'`.
4. X-Frame-Options atteso DENY; preservare no-store per l’intera area autenticata. Non applicare automaticamente questa CSP a WordPress o agli altri siti, che possono richiedere risorse differenti.

La sincronizzazione della correzione di contesto sessione non è verificabile leggendo il sorgente PHP via HTTP (correttamente non accessibile); occorre conferma dell’upload e nuovo login. Non richieste password. Restano non verificati aggiornamenti, isolamento, privilegi DB, backup e infrastruttura, come sopra. T10 non è dichiarato completamente concluso.

## Ricontrollo dopo sincronizzazione riferita dall’utente

18 ottobre 2026: nuove richieste anonime, senza credenziali e senza POST. Login su tutte le 7 viste riservate controllate, 12 percorsi interni/configurazione/storage/backup HTTP 404, CSS/JS/favicon 200, cookie Secure/HttpOnly/Lax/path corretti, no-store e HTTP→HTTPS confermati. Nessun dato autenticato esposto nei percorsi controllati.

La differenza CSP persiste dopo la sincronizzazione dichiarata dall’utente: un solo header `Content-Security-Policy: upgrade-insecure-requests`, X-Frame-Options SAMEORIGIN. Non è stata ripristinata la policy completa che compare nel bootstrap locale. Non considerare la risincronizzazione come risoluzione di questo punto. Il controllo anonimo non può attestare il contenuto PHP privato caricato, né la causa precisa della differenza.

Restano da verificare le regole di risposta/header nell’origin o nel proxy per /preventivi/, eventualmente con l’assistenza del gestore VPS. Preparata una richiesta concreta in HOSTING-HEADERS.txt. Questi esiti non dimostrano uno sfruttamento, ma non autorizzano una conferma di completa risoluzione o invulnerabilità. T10 resta aperto sul ripristino CSP e sui limiti già descritti.
