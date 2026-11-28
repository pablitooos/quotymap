<?php
declare(strict_types=1);
if (!defined('STUDIO_APP')) { http_response_code(404); exit; }

/** Sync one project per request so the UI can report progress and continue after a failure. */
function roadmap_repository_sync_response(): never {
    header('Content-Type: application/json; charset=utf-8');
    header('Cache-Control: no-store, private');
    $status = 200;
    try {
        if (empty($_SESSION['user_id'])) {
            $status = 401;
            throw new InvalidArgumentException('Sessione scaduta. Accedi nuovamente.');
        }
        if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
            header('Allow: POST');
            $status = 405;
            throw new InvalidArgumentException('Metodo non consentito. Usa POST.');
        }
        if (!is_string($_SESSION['csrf'] ?? null) || !is_string($_POST['csrf'] ?? null) || !hash_equals($_SESSION['csrf'], $_POST['csrf'])) {
            $status = 403;
            throw new InvalidArgumentException('Sessione scaduta. Ricarica la pagina e riprova.');
        }
        $input = $_POST['id'] ?? null;
        if ((!is_string($input) && !is_int($input)) || !preg_match('/\A[1-9][0-9]*\z/D', (string)$input)
            || filter_var($input, FILTER_VALIDATE_INT, ['options' => ['min_range' => 1]]) === false) {
            throw new InvalidArgumentException('Identificativo progetto non valido.');
        }
        $projectId = (int)$input;
        $query = db()->prepare('SELECT id FROM projects WHERE id=?');
        $query->execute([$projectId]);
        if (!$query->fetchColumn()) {
            $status = 404;
            throw new InvalidArgumentException('Progetto non trovato.');
        }
        roadmap_require_schema();
        $connection = roadmap_connection($projectId);
        if (!$connection || !(int)$connection['enabled']) {
            $status = 409;
            throw new InvalidArgumentException($connection ? 'Sincronizzazione disabilitata per questo progetto.' : 'Repository non collegato al progetto.');
        }
        // The sync routine rechecks the connection under its lock and owns the transaction.
        // Release the session before remote I/O so other tabs and requests remain usable.
        if (session_status() === PHP_SESSION_ACTIVE) session_write_close();
        $response = ['counts' => roadmap_sync($projectId)];
    } catch (RoadmapSyncException $error) {
        $status = in_array($error->getMessage(), [
            'Sincronizzazione già in corso per questo progetto.',
            'Repository non collegato al progetto.',
            'Sincronizzazione disabilitata per questo progetto.',
            'Collegamento repository non più disponibile.',
        ], true) ? 409 : 502;
        // roadmap_sync exposes only local diagnostics, never upstream bodies or credentials.
        $response = ['error' => $error->getMessage()];
    } catch (InvalidArgumentException $error) {
        if ($status === 200) $status = 400;
        $response = ['error' => $error->getMessage()];
    } catch (Throwable $error) {
        $status = 500;
        $response = ['error' => 'Sincronizzazione non riuscita. Verifica la configurazione e riprova.'];
    }
    http_response_code($status);
    echo json_encode($response, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_INVALID_UTF8_SUBSTITUTE);
    exit;
}
