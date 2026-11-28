<?php
declare(strict_types=1);
if (PHP_SAPI !== 'cli') { http_response_code(404); exit; }

$dryRun = false;
$projectId = null;
foreach (array_slice($argv, 1) as $argument) {
    if ($argument === '--help') {
        echo "Uso: php scripts/sync-roadmaps.php [--dry-run] [--project=ID]\n";
        echo "Sincronizza i repository abilitati. --dry-run non modifica il database.\n";
        exit(0);
    }
    if ($argument === '--dry-run') { $dryRun = true; continue; }
    if (preg_match('/\A--project=([1-9][0-9]*)\z/D', $argument, $match) && strlen($match[1]) <= 10 && (float)$match[1] <= 4294967295) {
        $projectId = (int)$match[1];
        continue;
    }
    fwrite(STDERR, "Argomento non valido. Usa --help.\n");
    exit(1);
}
define('STUDIO_APP', true);
require dirname(__DIR__).'/app/bootstrap.php';
try {
    roadmap_require_schema();
    if ($projectId !== null) {
        $ids = [$projectId];
    } else {
        $ids = db()->query('SELECT project_id FROM project_repositories WHERE enabled=1 ORDER BY project_id')->fetchAll(PDO::FETCH_COLUMN);
    }
    $failed = false;
    foreach ($ids as $id) {
        try {
            $counts = roadmap_sync((int)$id, $dryRun);
            echo 'Progetto '.(int)$id.($dryRun ? ' (simulazione)' : '').': creati='.$counts['created'].' aggiornati='.$counts['updated'].' assenti='.$counts['missing'].' invariati='.$counts['unchanged']."\n";
        } catch (Throwable $error) {
            $failed = true;
            $message = $error instanceof RoadmapSyncException || $error instanceof InvalidArgumentException
                ? $error->getMessage() : 'Sincronizzazione non riuscita: verifica configurazione e database.';
            fwrite(STDERR, 'Progetto '.(int)$id.': '.$message."\n");
        }
    }
    exit($failed ? 1 : 0);
} catch (Throwable $error) {
    $message = $error instanceof RoadmapSyncException || $error instanceof InvalidArgumentException
        ? $error->getMessage() : 'Sincronizzazione non riuscita: verifica configurazione e database.';
    fwrite(STDERR, $message."\n");
    exit(1);
}
