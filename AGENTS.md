# Istruzioni persistenti

Progetto personale in italiano per un amministratore: dashboard, clienti, preventivi, progetti e task. Nessuna fatturazione o registrazione pubblica.

Quando l'utente scrive **Esegui il prossimo task di roadmap.md**:
1. Leggi questo file, `roadmap.md` e `docs/ARCHITECTURE.md`; esegui `bash scripts/next-task.sh`.
2. Completa il primo task non completato con dipendenze soddisfatte, leggendo solo i file pertinenti.
3. Esegui verifiche mirate e correggi i problemi riscontrati.
4. Aggiorna roadmap con evidenze reali, limiti e prossimo passo; non segnare completo ciò che non è verificato.
5. Riferisci risultato e limiti sinteticamente. Lo stato persistente è nei file, non nella memoria della chat.

PHP 8+, PDO MariaDB, entrypoint `index.php?page=...`, configurazione `config/local.php`, schema `database/schema.sql`. URL e asset devono funzionare in sottocartella senza rewrite. Usare prepared statement, escaping, validazione server, sessioni, password hash e CSRF. Non pubblicare credenziali, dump o log. Non distruggere dati esistenti. Nessun deploy o upload VPS senza istruzione esplicita.

Gli agenti sono temporanei: assegnare responsabilità e file distinti, coordinare integrazione e conservare risultati nella roadmap. Il comando di shell stampa il contesto: non avvia API o un modello AI.

Ruoli e responsabilità: `docs/AGENTS.md`. Per task con attività indipendenti è consentito delegare ai ruoli descritti, evitando modifiche concorrenti agli stessi file.
