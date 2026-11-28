<?php
declare(strict_types=1);
if (PHP_SAPI!=='cli') { http_response_code(404); exit; }
define('STUDIO_APP',true);
require dirname(__DIR__).'/app/bootstrap.php';
try {
    db()->beginTransaction();
    remember_existing_quote_descriptions();
    db()->commit();
    echo "Storico descrizioni inizializzato. Preventivi e righe conservati.\n";
} catch (Throwable $error) {
    if (db()->inTransaction()) db()->rollBack();
    fwrite(STDERR,"Impossibile inizializzare lo storico: verifica configurazione e log PHP.\n");
    error_log((string)$error);
    exit(1);
}
