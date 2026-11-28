# Prompt per una roadmap breve e importabile

Copiare il testo seguente nella sessione Claude Code o Codex del singolo progetto. L’agente snellisce la roadmap e prepara il riepilogo; Preventivi legge il file senza AI.

La ricerca automatica prova `docs/roadmap.md`, poi `ROADMAP.md`. Se il progetto usa un altro percorso, come `roadmap.md` nella radice, mantenerlo e impostarlo con l’icona del percorso personalizzato in Preventivi. Non creare due roadmap indipendenti. Le esclusioni SFTP di `docs`/`scripts` possono restare: servono commit e push su Gitea nel branch configurato, non il caricamento della roadmap sulla VPS.

```text
Prepara la roadmap di questo repository per renderla importabile nell’app Preventivi; se esiste già, snelliscila.

Leggi AGENTS.md, CLAUDE.md se presente e le istruzioni pertinenti. Individua la roadmap operativa: cerca docs/roadmap.md, poi ROADMAP.md, rispettando eventuali percorsi diversi indicati nelle istruzioni. Se esistono più file, determina la fonte dalle istruzioni e dai riferimenti; chiedimi soltanto se rimane un’ambiguità reale. Mantieni il percorso esistente, senza spostare file o creare una seconda fonte. Se non esiste una roadmap, creala nel percorso prescritto dalle istruzioni oppure in docs/roadmap.md, ricavando le attività dai requisiti effettivi del progetto; se mancano requisiti sufficienti, chiedili senza inventare task. Leggi soltanto gli altri file necessari a chiarire attività e stati.

Modifica soltanto la roadmap selezionata. Non eseguire attività, non cambiare codice o istruzioni esterne alla roadmap, non fare commit, push, deploy o chiamate ad API. Non inserire credenziali o dati riservati.

Obiettivo: una roadmap breve da rileggere, con attività ancora utili, titoli minimi e informazioni sufficienti a riprendere il lavoro. Questa richiesta autorizza a rimuovere i task completati ormai consolidati e i dettagli obsoleti secondo i criteri seguenti, senza chiedere conferma per ogni riga.

Potatura:
- Conserva attività aperte, in corso o bloccate, dipendenze ancora valide, limiti irrisolti, verifiche mancanti e prossimo passo. Non eliminare attività solo perché vecchie o perché il loro stato è incerto.
- Mantieni i completati recenti o significativi per l’ambito di lavoro attuale. Rimuovi dal riepilogo i completati consolidati senza dipendenze o questioni aperte; elimina dettagli tecnici superati, log ripetitivi e resoconti duplicati. Conserva in poche righe le decisioni e le evidenze ancora necessarie.
- Non inventare completamenti, annullamenti o avanzamenti. Non creare task aggregati fittizi come “storico completato”: altererebbero il conteggio dell’app. Non fondere task aperti con identità distinte.
- Non produrre un archivio lungo da leggere a ogni ripresa. Se il repository è versionato, la storia resta in Git; se un’informazione storica critica non è comprimibile, segnalala invece di eliminarla. Puoi lasciare fuori dal blocco una nota compatta con gli ID dismessi, quando utile a impedirne il riuso.

Inserisci esattamente un blocco con delimitatori su righe separate:

<!-- preventivi:tasks:start -->
- [ ] T01 | Titolo breve | todo
- [ ] T02 | Titolo breve | in_progress
- [x] T03 | Titolo breve | completed
<!-- preventivi:tasks:end -->

Le righe sono esempi di formato: sostituiscile con attività reali ancora utili secondo i criteri sopra. Se non ci sono attività, lascia soltanto i due delimitatori.

Regole obbligatorie:
1. Una riga per task, con ID, titolo e stato separati da " | ", preceduti da "- [ ] " oppure "- [x] ". Nel blocco sono consentite soltanto righe task e righe vuote: niente intestazioni, tabelle, commenti o descrizioni. Massimo 1000 task; non trasformare ogni dettaglio in un’attività.
2. ID univoci e stabili, conformi a [A-Za-z0-9][A-Za-z0-9._-]{0,63}. Preserva gli ID compatibili dei task mantenuti. Non rinumerare, non riciclare ID dismessi e non cambiare ID per un nuovo titolo o stato. Se trovi ID incompatibili o duplicati, segnala il problema e proponi una mappatura prima di sostituirli.
3. Titoli italiani concreti, idealmente 3–8 parole, massimo 120 caratteri, su una riga e senza "|". Escludi spiegazioni, percentuali, cronologia e prefissi ridondanti.
4. Stati ammessi: todo, in_progress, completed. Usa [x] soltanto per completed; [ ] per gli altri. Per i task bloccati conserva lo stato verificato e descrivi brevemente il blocco fuori dal riepilogo: non introdurre un quarto stato.
5. Usa completed soltanto con completamento verificato, in_progress con avvio esplicito e todo per attività da avviare. Una checkbox vuota senza segnali di avvio corrisponde a todo. Non marcare completo ciò che resta da verificare. Se testo ed evidenze si contraddicono, conserva le informazioni coinvolte e chiedimi di chiarire lo stato prima di produrre un blocco ambiguo.
6. Fuori dal blocco conserva soltanto contesto operativo essenziale, dipendenze, evidenze utili e limiti aperti. Rendi coerenti gli stati eventualmente ripetuti. Aggiungi una breve nota per mantenere in futuro blocco e dettagli sincronizzati, titoli brevi e roadmap priva di cronologia superflua.

Controlla unicità dei delimitatori e degli ID, formato delle righe, lunghezza dei titoli, limite di task e corrispondenza tra checkbox e stato. Riferisci brevemente percorso, numero di task per stato, cosa hai sintetizzato o dismesso ed eventuali dubbi. Non dichiarare verifiche del codice non eseguite. La nuova versione sarà leggibile da Preventivi dopo commit e push su Gitea nel branch configurato.
```

Un task rimosso dal blocco viene conservato nell’app e segnalato come assente dalla roadmap; resta escluso dal conteggio dell’avanzamento attuale. La percentuale descrive quindi le attività mantenute, non tutto lo storico del progetto.

## Pulsante nell’app

In **Progetti → Copia prompt roadmap** si copia soltanto il blocco `text` sopra, pronto da incollare in Claude Code o Codex. Il pannello **Prompt roadmap per Claude/Codex** consente la copia manuale anche senza JavaScript; se il browser rifiuta gli appunti, il pulsante apre il pannello e seleziona il testo.

Questo documento resta la fonte del prompt. Dopo averlo modificato eseguire `php scripts/build-roadmap-prompt.php` e versionare anche `app/roadmap-prompt.txt`. `php scripts/build-roadmap-prompt.php --check` verifica l’allineamento; il packaging richiede questo controllo. La risorsa runtime evita di caricare `docs` sulla VPS.
