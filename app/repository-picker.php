<?php
declare(strict_types=1);
if (!defined('STUDIO_APP')) { http_response_code(404); exit; }

/** Authenticated, read-only API for the repository picker; no redirects or remote diagnostics. */
function roadmap_repository_picker_response(): never {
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
        $input = $_POST['repository_page'] ?? '1';
        if ((!is_string($input) && !is_int($input)) || !preg_match('/\A[1-9][0-9]{0,3}\z/D', (string)$input) || (int)$input > 1000) {
            $status = 400;
            throw new InvalidArgumentException('Pagina repository non valida: usa un numero da 1 a 1000.');
        }
        // No session writes are needed during the remote call; let other tabs continue.
        if (session_status() === PHP_SESSION_ACTIVE) session_write_close();
        $response = roadmap_list_repositories((int)$input);
    } catch (RoadmapSyncException $error) {
        $status = 502;
        $response = ['error' => $error->getMessage()];
    } catch (InvalidArgumentException $error) {
        if ($status === 200) $status = 400;
        $response = ['error' => $error->getMessage()];
    } catch (Throwable $error) {
        $status = 500;
        $response = ['error' => 'Impossibile caricare i repository. Verifica la configurazione e riprova.'];
    }
    http_response_code($status);
    echo json_encode($response, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_INVALID_UTF8_SUBSTITUTE);
    exit;
}
