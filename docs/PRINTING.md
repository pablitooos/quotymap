# Stampa dei preventivi

Apri il preventivo e scegli **Stampa / Salva PDF**. Per rimuovere data/ora, titolo dell’app e URL aggiunti dal browser, apri **Altre impostazioni** e disattiva **Intestazioni e piè di pagina**. È una preferenza del browser: il sito non può impostarla automaticamente.

Il documento aggiunge autonomamente **Pagina X di Y** nel margine inferiore destro tramite CSS paged media. Verificato con Chromium; usare Chrome o Edge recenti. Nei browser senza supporto ai margin box CSS la numerazione potrebbe mancare. Controllare l’anteprima prima di salvare.

Azienda a sinistra e cliente a destra sotto le date, anche su carta A4. Sullo schermo stretto le due sezioni si impilano per leggibilità.

## Verifica locale del 19 ottobre 2026

18 controlli browser preventivi/PDF e 24 catalogo/layout superati in ambiente isolato. Generati PDF A4 a una e più pagine; testo estratto conferma numerazione e assenza di titolo/URL con header/footer automatici disattivati. Screenshot stampa e progetti mobile ispezionati. Nessuna modifica al database reale.
