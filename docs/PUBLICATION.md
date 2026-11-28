# Preparare il repository pubblico

**Non attivare un mirror integrale Gitea → GitHub e non eseguire push dello storico privato.** Eliminare un file dall’ultimo commit o aggiungerlo al `.gitignore` non lo elimina dai commit precedenti, dai messaggi o dalle identità autore.

Il 28 novembre 2026 è stato recuperato da Gitea il commit `06ec911`, integrando la nuova versione con la preparazione pubblica locale. La conferma dell’utente sulla preview locale è distinta dai test automatici isolati. La copia pubblica viene generata da questa versione integrata, con cronologia separata e senza metadati del repository privato.

## Copia pubblica separata

1. Recuperare la versione aggiornata in un ambiente privato, conservando configurazione e dati dell’installazione. Leggere anche le nuove istruzioni `.md`.
2. Creare `config/publication-denylist.txt`, escluso da Git, con un riferimento riservato per riga: domini personali, nomi cliente, indirizzi, identificativi, percorsi e altre stringhe da bloccare. Non inserirvi stringhe dimostrative necessarie ai test. Il controllo non stampa i valori trovati. In questo ambiente il file è già predisposto con i riferimenti identificati; estenderlo se emergono nuovi dati.
3. Eseguire `python3 scripts/export-public.py`. Lo script legge i file versionati e quelli nuovi non ignorati nelle directory ammesse; filtra i percorsi e blocca i symlink. Include configurazione d’esempio, schema e migrazioni applicative, fixture e sorgenti. Non legge la configurazione privata né il database e non copia `.git`, loghi caricati, dump, backup o file dell’editor. Le icone dell’installazione sono sostituite **nella sola copia esportata** con quelle neutre in `docs/media`; gli asset locali restano invariati.
4. Revisionare tutti i file della cartella temporanea stampata, inclusi immagini, fixture e documenti. `PUBLIC-MANIFEST.json` elenca i file esportati con SHA-256. L’illustrazione del README è sintetica. Eventuali nuovi file binari non previsti bloccano l’esportazione e richiedono una revisione esplicita del flusso.
5. Ripetere il controllo con `python3 scripts/export-public.py --audit /percorso/copia-esportata`. Il controllo è euristico: cerca riferimenti della denylist, email non dimostrative e alcuni formati di chiave/token, ma non riconosce ogni segreto, dato personale o testo nelle immagini. Per revisioni più ampie usare anche uno scanner di segreti aggiornato, in locale, senza caricare materiale riservato su servizi esterni.
6. Dopo la revisione, inizializzare un nuovo repository Git **dentro la copia esportata**, con identità autore pubblica dedicata ed email GitHub noreply scelta dall’account. Creare un commit iniziale e verificarne autore, committer e messaggio; non importare branch o tag privati. Collegare il repository pubblico e pubblicare soltanto questa copia. Questo flusso non esegue automaticamente `git init`, commit o push.

Per gli aggiornamenti successivi rigenerare una copia dalla versione privata verificata, confrontarla con il precedente snapshot pubblico e riportare le sole differenze nel repository pubblico. Non copiare la sua directory `.git` nel progetto privato e non usare `git push --mirror`. Una cronologia pubblica già esistente richiede revisione propria: questo script non la riscrive né la controlla.

## Esito della preparazione locale

Rimossi dai documenti e dalle fixture i riferimenti individuati a domini personali, attività e percorsi privati, conservando le evidenze tecniche con URL dimostrativi. I report HTTP storici ora usano destinazioni anonimizzate: non sono URL su cui ripetere i test. Le email dimostrative dei test usano domini riservati. `.gitignore` esclude ulteriori formati di backup, dump e chiavi; schema, migrazioni e fixture SQL restano versionabili.

La cronologia privata contiene ancora riferimenti personali e metadati autore: è conservata e non va pubblicata. Le icone originali possono contenere identità personale e rimangono nella copia di lavoro; lo snapshot usa sostituti neutri. Nessun controllo autorizza a pubblicare dati del database, configurazione, loghi personali o dump.

`scripts/package-release.sh` serve al trasferimento della propria installazione e può includere loghi dell’utente: non usarlo per un rilascio pubblico. Non vengono modificati mirror Gitea, servizi o configurazioni remote. La pubblicazione autorizzata usa soltanto il repository separato generato dallo snapshot.


## Baseline della prima pubblicazione

Versione privata integrata: `06ec911`. Prima del push autorizzato sono passati 28 controlli HTTP, 29 di sicurezza e quattro test di esportazione; verificati lint PHP e sintassi JS/bash. Il repository pubblico nasce con un solo commit radice dello snapshot revisionato e identità autore con email noreply pubblica. Il codice dell’app include le modifiche più recenti recuperate da Gitea; database e configurazione dell’installazione restano privati.
