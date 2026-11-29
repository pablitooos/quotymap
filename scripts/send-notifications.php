<?php
declare(strict_types=1);
if (PHP_SAPI!=='cli') { http_response_code(404); exit; }
if (array_diff(array_slice($argv,1),['--dry-run','--help'])) { fwrite(STDERR,"Argomento non valido. Usa --help.\n");exit(1); }
if (in_array('--help',$argv,true)) { echo "Uso: php scripts/send-notifications.php [--dry-run]\nRiepilogo SMTP giornaliero delle scadenze imminenti.\n";exit; }
define('STUDIO_APP',true);
date_default_timezone_set('Europe/Rome');
require dirname(__DIR__).'/app/bootstrap.php';
try { echo notification_send_daily(in_array('--dry-run',$argv,true))."\n"; }
catch (Throwable $error) { fwrite(STDERR,($error instanceof InvalidArgumentException?$error->getMessage():'Notifiche non riuscite: controlla database e configurazione.')."\n");exit(1); }
