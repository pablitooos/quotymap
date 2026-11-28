# Ruoli degli agenti

Gli agenti avviati in chat sono temporanei. Il codice, questa documentazione e la roadmap sono la memoria persistente; non occorrono servizi AI accesi sulla VPS né chiavi API per usare l’app.

| Ruolo | Responsabilità | File principali |
|---|---|---|
| Coordinatore | Selezione task, integrazione, verifiche e aggiornamento stato | roadmap.md, index.php |
| Backend | PDO, validazione, autenticazione e schema | app/, database/ |
| Interfaccia | Layout responsive, accessibilità, stampa e interazioni | assets/ |
| Pianificazione e rilascio | Ripresa, installazione, pacchetto e guida VPS | docs/, scripts/, AGENTS.md |

Nel task successivo il coordinatore legge solo istruzioni, roadmap e file necessari. Delega attività indipendenti assegnando file distinti quando il lavoro lo richiede. I risultati devono essere integrati e verificati prima di segnare il task completato. Nessun agente deve trasferire file sulla VPS durante lo sviluppo locale.
