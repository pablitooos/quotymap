# Configurazione FTP-sync

Preparata per l’estensione installata **lukasz-wronski.ftp-sync 0.3.9**, verificando README e codice locali. Non è stata effettuata alcuna connessione o pubblicazione.

## Aprire la cartella corretta

Questa estensione legge `.vscode/ftp-sync.json` nella **prima cartella del workspace**, senza una sottocartella sorgente configurabile per il wizard di sincronizzazione. Aprire quindi `/var/www/html/preventivi` come cartella VS Code, oppure usare **File → Apri area di lavoro da file** e scegliere `preventivi.code-workspace`. Se si mantiene aperta soltanto `/var/www/html`, il file dentro preventivi non viene letto.

## Compilare il file

Aprire `.vscode/ftp-sync.json` e sostituire:

- `host`: hostname/IP del servizio FTP, senza `ftp://` e senza percorso. `ftp.example.invalid` è un segnaposto non operativo.
- `username`: utente FTP effettivo.
- `remotePath`: percorso della sottocartella visto dall’utente FTP. `/public_html/preventivi` è un esempio: se il login FTP apre già public_html, usare `/preventivi`; se apre una home diversa, indicare il percorso corretto. Non usare un URL HTTP.
- `port` e `secure`: configurati per **FTPS esplicito su porta 21**, con `protocol: "ftp"`, `secure: true` e modalità passiva. Adeguarli al servizio fornito dalla VPS. Per un servizio FTP senza TLS usare secure false; per SFTP usare protocol sftp e la relativa porta SSH.

Lasciare `password` vuota: l’estensione la chiede al collegamento. Il file locale è 0600 ed escluso da Git e dal caricamento FTP; il modello senza credenziali è in `docs/ftp-sync.example.json`.

## File inclusi ed esclusi

Le regole `allow` e `ignore` sono **espressioni regolari**, come richiesto da questa versione dell’estensione. Consentono i file runtime: index.php, .htaccess, app, assets, config/example.php, config/.htaccess, storage/.htaccess e i loghi con basename casuale valido in storage/logos.

Escludono config/local.php e gli altri file specifici dell’ambiente, .vscode/.git/.github e gli altri file nascosti (eccetto .htaccess), database e migrazioni SQL, docs, tests, scripts, release, backup, log, dump, file temporanei e workspace. I loghi restano inclusi: il DB conserva solo il loro nome, quindi vanno trasferiti assieme al dump. Non caricare i dump sotto public_html.

`uploadOnSave: false` e `generatedFiles.extensionsToInclude: []` disattivano gli invii automatici. La modalità di sincronizzazione **non è una proprietà del JSON**: si sceglie nel wizard.

## Caricare

1. Compilare i dati e verificare il percorso remoto nell’account FTP.
2. Dalla palette comandi lanciare **Ftp-sync: Sync Local to Remote** e scegliere la cartella del progetto (`.`).
3. Scegliere **Safe-sync**, che conserva i file remoti senza corrispondenza locale, poi **Review** per controllare le operazioni. Evitare Full-sync, che elimina gli orfani remoti, fra cui loghi caricati successivamente sulla VPS.
4. Dopo la revisione eseguire le operazioni con il comando di commit dell’estensione o avviare di nuovo il wizard con Run. Il file config/local.php della VPS va creato separatamente con credenziali DB VPS e base_path corretto: è intenzionalmente escluso dagli upload.
5. Esportare/importare il DB tramite phpMyAdmin e completare i controlli T10 in docs/DEPLOY.md: HTTPS, OpenLiteSpeed, PHP/estensioni, storage e flussi principali.

Non utilizzare Init per rigenerare il file già preparato. Per ottenere un pacchetto runtime indipendente dall’estensione rimane disponibile `bash scripts/package-release.sh`.

## Verifica delle esclusioni

Nel presente ambiente:

```bash
/tmp/preventivi-browser-tools/playwright/driver/node tests/ftp-config.cjs
```

Il test usa il matcher dell’estensione realmente installata e controlla 108 combinazioni di percorsi relativi/locali/remoti, senza collegarsi al server. Se si modificano le regole, rieseguirlo prima dell’upload.
