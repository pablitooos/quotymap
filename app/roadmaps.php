<?php
declare(strict_types=1);
if (!defined('STUDIO_APP')) { http_response_code(404); exit; }

class RoadmapSyncException extends RuntimeException {}

class RoadmapHttpException extends RoadmapSyncException {
    public int $statusCode;

    public function __construct(string $message, int $statusCode) {
        parent::__construct($message);
        $this->statusCode = $statusCode;
    }
}

/** An empty stored path enables discovery, in this exact priority order. */
function roadmap_default_paths(): array {
    return ['docs/roadmap.md', 'ROADMAP.md'];
}

function roadmap_schema_ready(): bool {
    static $ready;
    if ($ready === null) {
        $names = db()->query('SHOW TABLES')->fetchAll(PDO::FETCH_COLUMN);
        $ready = in_array('project_repositories', $names, true) && in_array('roadmap_task_links', $names, true);
    }
    return $ready;
}

function roadmap_require_schema(): void {
    if (!roadmap_schema_ready()) throw new InvalidArgumentException('Importa la migrazione 002_gitea_roadmaps.sql prima di collegare un repository.');
}

function roadmap_connection(int $projectId): ?array {
    if (!roadmap_schema_ready()) return null;
    $query = db()->prepare('SELECT * FROM project_repositories WHERE project_id = ?');
    $query->execute([$projectId]);
    return $query->fetch() ?: null;
}

/** The same advisory lock protects configuration changes and the entire remote poll. */
function roadmap_with_lock(int $projectId, callable $callback): mixed {
    $pdo = db();
    $database = (string)$pdo->query('SELECT DATABASE()')->fetchColumn();
    $name = 'preventivi:roadmap:'.substr(hash('sha256', $database), 0, 16).':'.$projectId;
    $query = $pdo->prepare('SELECT GET_LOCK(?, 0)');
    $query->execute([$name]);
    if ((int)$query->fetchColumn() !== 1) throw new RoadmapSyncException('Sincronizzazione già in corso per questo progetto.');
    try { return $callback(); }
    finally {
        $release = $pdo->prepare('SELECT RELEASE_LOCK(?)');
        $release->execute([$name]);
    }
}

function roadmap_save_connection(int $projectId, array $input): void {
    roadmap_require_schema();
    $owner = trim((string)($input['owner'] ?? ''));
    $repo = trim((string)($input['repo'] ?? ''));
    $branch = trim((string)($input['branch'] ?? ''));
    $path = trim((string)($input['roadmap_path'] ?? ''));
    foreach ([$owner, $repo] as $part) {
        if (strlen($part) > 190 || !preg_match('/\A[A-Za-z0-9_.-]+\z/D', $part) || in_array($part, ['.', '..'], true)) {
            throw new InvalidArgumentException('Proprietario e repository devono contenere solo lettere, numeri, punti, trattini e underscore (massimo 190 caratteri).');
        }
    }
    if (strlen($branch) > 255 || !preg_match('//u', $branch) || preg_match('/[\x00-\x20\x7f]/', $branch)) {
        throw new InvalidArgumentException('Branch non valido (massimo 255 caratteri, senza spazi o caratteri di controllo).');
    }
    if (strlen($path) > 500 || !preg_match('//u', $path) || preg_match('/[\\\\\x00-\x20\x7f?#]/', $path)) {
        throw new InvalidArgumentException('Percorso roadmap non valido: usa un percorso relativo senza spazi o parametri.');
    }
    if ($path !== '') {
        foreach (explode('/', $path) as $part) {
            if ($part === '' || $part === '.' || $part === '..') throw new InvalidArgumentException('Il percorso roadmap deve essere relativo e senza segmenti . o ...');
        }
    }
    $enabled = empty($input['enabled']) ? 0 : 1;
    roadmap_with_lock($projectId, function () use ($projectId, $owner, $repo, $branch, $path, $enabled): void {
        $pdo = db();
        $exists = $pdo->prepare('SELECT id FROM projects WHERE id = ?');
        $exists->execute([$projectId]);
        if (!$exists->fetchColumn()) throw new InvalidArgumentException('Progetto non trovato.');
        $old = roadmap_connection($projectId);
        $originChanged = $old && ($old['owner'] !== $owner || $old['repo'] !== $repo || $old['branch'] !== $branch);
        $pathChanged = $old && $old['roadmap_path'] !== $path;
        if ($originChanged) {
            $links = $pdo->prepare('SELECT 1 FROM roadmap_task_links WHERE project_id = ? LIMIT 1');
            $links->execute([$projectId]);
            if ($links->fetchColumn()) throw new InvalidArgumentException('Scollega il repository prima di cambiarne origine o branch: i task esistenti saranno conservati.');
        }
        if ($old) {
            $sql = 'UPDATE project_repositories SET owner=?, repo=?, branch=?, roadmap_path=?, enabled=?';
            if ($originChanged) $sql .= ', last_hash=NULL, last_checked_at=NULL, last_synced_at=NULL, last_error=NULL';
            elseif ($pathChanged) $sql .= ', last_hash=NULL, last_checked_at=NULL, last_error=NULL';
            $query = $pdo->prepare($sql.' WHERE project_id=?');
            $query->execute([$owner, $repo, $branch, $path, $enabled, $projectId]);
        } else {
            $query = $pdo->prepare('INSERT INTO project_repositories (project_id, owner, repo, branch, roadmap_path, enabled) VALUES (?, ?, ?, ?, ?, ?)');
            $query->execute([$projectId, $owner, $repo, $branch, $path, $enabled]);
        }
    });
}

function roadmap_disconnect(int $projectId): void {
    roadmap_require_schema();
    roadmap_with_lock($projectId, function () use ($projectId): void {
        // Link rows cascade; imported tasks deliberately become ordinary manual tasks.
        $query = db()->prepare('DELETE FROM project_repositories WHERE project_id = ?');
        $query->execute([$projectId]);
    });
}

function roadmap_assert_manual_task(int $taskId): void {
    if (!roadmap_schema_ready()) return;
    $query = db()->prepare('SELECT 1 FROM roadmap_task_links WHERE task_id = ?');
    $query->execute([$taskId]);
    if ($query->fetchColumn()) throw new InvalidArgumentException('Questo task proviene dalla roadmap: modifica il file nel repository o scollega il repository.');
}

/** Wait for an in-flight import before checking whether the task is manual. */
function roadmap_manual_task_action(int $taskId, callable $action): void {
    $pdo = db();
    $pdo->beginTransaction();
    try {
        $query = $pdo->prepare('SELECT id FROM tasks WHERE id=? FOR UPDATE');
        $query->execute([$taskId]);
        if (!$query->fetchColumn()) throw new InvalidArgumentException('Task non trovato.');
        roadmap_assert_manual_task($taskId);
        $action($taskId);
        $pdo->commit();
    } catch (Throwable $error) {
        if ($pdo->inTransaction()) $pdo->rollBack();
        throw $error;
    }
}

/** Explicit removal of one absent imported task; serialized with sync/config changes. */
function roadmap_delete_missing_task(int $projectId, int $taskId): void {
    roadmap_require_schema();
    roadmap_with_lock($projectId, function () use ($projectId, $taskId): void {
        $pdo = db();
        $pdo->beginTransaction();
        try {
            $query = $pdo->prepare('SELECT t.id FROM tasks t JOIN roadmap_task_links l ON l.task_id=t.id AND l.project_id=t.project_id WHERE t.id=? AND t.project_id=? AND l.is_missing=1 FOR UPDATE');
            $query->execute([$taskId, $projectId]);
            if (!$query->fetchColumn()) throw new InvalidArgumentException('Task assente dalla roadmap non trovato. Ricarica la pagina: potrebbe essere stato riattivato da una sincronizzazione.');
            // Deleting the task also removes its link through the existing FK cascade.
            $query = $pdo->prepare('DELETE FROM tasks WHERE id=? AND project_id=?');
            $query->execute([$taskId, $projectId]);
            if ($query->rowCount() !== 1) throw new InvalidArgumentException('Task non trovato.');
            $pdo->commit();
        } catch (Throwable $error) {
            if ($pdo->inTransaction()) $pdo->rollBack();
            throw $error;
        }
    });
}

/** Remove only imports still absent from this project, under the sync lock. */
function roadmap_delete_missing_tasks(int $projectId): int {
    roadmap_require_schema();
    return roadmap_with_lock($projectId, function () use ($projectId): int {
        $pdo = db();
        $pdo->beginTransaction();
        try {
            $query = $pdo->prepare('SELECT id FROM projects WHERE id=? FOR UPDATE');
            $query->execute([$projectId]);
            if (!$query->fetchColumn()) throw new InvalidArgumentException('Progetto non trovato.');
            // Recheck absence at deletion time; reactivated and manual tasks survive.
            // Existing FK cascade removes only the corresponding roadmap links.
            $query = $pdo->prepare('DELETE t FROM tasks t JOIN roadmap_task_links l ON l.task_id=t.id AND l.project_id=t.project_id WHERE t.project_id=? AND l.is_missing=1');
            $query->execute([$projectId]);
            $deleted = $query->rowCount();
            $pdo->commit();
            return $deleted;
        } catch (Throwable $error) {
            if ($pdo->inTransaction()) $pdo->rollBack();
            throw $error;
        }
    });
}

/** Parse only the explicit machine-readable section, with no inference from prose. */
function roadmap_parse(string $markdown): array {
    if (strlen($markdown) > 1048576) throw new RoadmapSyncException('Roadmap oltre il limite di 1 MiB.');
    if (!preg_match('//u', $markdown)) throw new RoadmapSyncException('La roadmap deve essere UTF-8 valida.');
    $start = '<!-- preventivi:tasks:start -->';
    $end = '<!-- preventivi:tasks:end -->';
    if (substr_count($markdown, $start) !== 1 || substr_count($markdown, $end) !== 1) {
        throw new RoadmapSyncException('La roadmap deve contenere un solo blocco preventivi:tasks:start / preventivi:tasks:end.');
    }
    if (!preg_match('/(?:\A|\r\n|\r|\n)'.preg_quote($start, '/').'(?:\r\n|\r|\n|\z)/', $markdown)
        || !preg_match('/(?:\A|\r\n|\r|\n)'.preg_quote($end, '/').'(?:\r\n|\r|\n|\z)/', $markdown)) {
        throw new RoadmapSyncException('I marcatori della roadmap devono occupare ciascuno una riga separata.');
    }
    $from = strpos($markdown, $start) + strlen($start);
    $until = strpos($markdown, $end);
    if ($until < $from) throw new RoadmapSyncException('Marcatori della roadmap in ordine non valido.');
    $lines = preg_split('/\r\n|\n|\r/', substr($markdown, $from, $until - $from));
    $tasks = [];
    $seen = [];
    foreach ($lines as $line) {
        if (trim($line) === '') continue;
        if (!preg_match('/\A- \[([ x])\] ([A-Za-z0-9][A-Za-z0-9._-]{0,63}) \| ([^|]+) \| (todo|in_progress|completed)\z/uD', $line, $match)) {
            throw new RoadmapSyncException('Formato task non valido nel blocco roadmap. Usa: - [ ] T01 | Titolo breve | todo.');
        }
        $title = $match[3];
        if ($title !== trim($title) || mb_strlen($title, 'UTF-8') > 120 || preg_match('/\p{C}/u', $title)) {
            throw new RoadmapSyncException('Ogni titolo deve avere da 1 a 120 caratteri, senza controlli, pipe o spazi esterni.');
        }
        if (($match[1] === 'x') !== ($match[4] === 'completed')) throw new RoadmapSyncException('Checkbox e stato del task non sono coerenti.');
        $id = $match[2];
        if (isset($seen[$id])) throw new RoadmapSyncException('La roadmap contiene ID task duplicati.');
        $seen[$id] = true;
        $tasks[] = ['id' => $id, 'title' => $title, 'status' => $match[4]];
        if (count($tasks) > 1000) throw new RoadmapSyncException('La roadmap supera il limite di 1000 task.');
    }
    return $tasks;
}

function roadmap_public_ip(string $address): bool {
    if (!filter_var($address, FILTER_VALIDATE_IP, FILTER_FLAG_NO_PRIV_RANGE | FILTER_FLAG_NO_RES_RANGE)) return false;
    $packed = inet_pton($address);
    if ($packed === false) return false;
    if (strlen($packed) === 16) {
        // Global unicast only, excluding transition, protocol-assignment and documentation ranges.
        if ((ord($packed[0]) & 0xe0) !== 0x20) return false;
        if (substr($packed, 0, 3) === "\x20\x01\x00" || (substr($packed, 0, 3) === "\x20\x01\x01")) return false;
        if (substr($packed, 0, 4) === "\x20\x01\x0d\xb8" || substr($packed, 0, 2) === "\x20\x02") return false;
        if (substr($packed, 0, 2) === "\x3f\xff" && (ord($packed[2]) & 0xf0) === 0) return false;
        return true;
    }
    $octets = array_values(unpack('C4', $packed));
    [$a, $b, $c] = $octets;
    if ($a === 0 || $a >= 224 || ($a === 100 && $b >= 64 && $b <= 127)) return false;
    if ($a === 192 && $b === 0 && ($c === 0 || $c === 2)) return false;
    if ($a === 198 && ($b === 18 || $b === 19 || ($b === 51 && $c === 100))) return false;
    if ($a === 203 && $b === 0 && $c === 113) return false;
    return true;
}

/** Validate one fixed server origin and pin its checked DNS answers for this request. */
function roadmap_remote_options(array $settings): array {
    $base = rtrim(trim((string)($settings['base_url'] ?? '')), '/');
    $url = parse_url($base);
    $private = ($settings['allow_private_ips'] ?? false) === true;
    if (!$url || empty($url['host']) || !isset($url['scheme']) || !in_array($url['scheme'], $private ? ['https', 'http'] : ['https'], true)
        || isset($url['user']) || isset($url['pass']) || isset($url['query']) || isset($url['fragment'])
        || preg_match('/[\x00-\x20\x7f\\\\]/', $base)) {
        throw new RoadmapSyncException('Configura un indirizzo HTTPS Gitea valido, senza credenziali o parametri.');
    }
    $token = trim((string)($settings['token'] ?? ''));
    $cfId = trim((string)($settings['cf_access_client_id'] ?? ''));
    $cfSecret = trim((string)($settings['cf_access_client_secret'] ?? ''));
    foreach ([$token, $cfId, $cfSecret] as $secret) {
        if (preg_match('/[\x00-\x20\x7f]/', $secret)) throw new RoadmapSyncException('Credenziali Gitea o Cloudflare non valide.');
    }
    if ($token === '' || (($cfId === '') !== ($cfSecret === ''))) throw new RoadmapSyncException('Configura il token Gitea e, se usato, entrambe le credenziali Cloudflare Access.');
    $host = trim($url['host'], '[]');
    $port = (int)($url['port'] ?? ($url['scheme'] === 'https' ? 443 : 80));
    if ($port < 1 || $port > 65535) throw new RoadmapSyncException('Porta Gitea non valida.');
    $isIp = filter_var($host, FILTER_VALIDATE_IP) !== false;
    if ($isIp) {
        $addresses = [$host];
    } else {
        if (!preg_match('/\A[A-Za-z0-9.-]+\z/D', $host)) throw new RoadmapSyncException('Hostname Gitea non valido.');
        $records = @dns_get_record($host, DNS_A | DNS_AAAA);
        $addresses = [];
        foreach ($records ?: [] as $record) {
            if (isset($record['ip'])) $addresses[] = $record['ip'];
            if (isset($record['ipv6'])) $addresses[] = $record['ipv6'];
        }
        // Localhost is supported only by the explicit local-test configuration.
        if (!$addresses && $private && strtolower($host) === 'localhost') $addresses = ['127.0.0.1'];
    }
    if (!$addresses) throw new RoadmapSyncException('Impossibile risolvere il server Gitea.');
    foreach ($addresses as $address) {
        if (!$private && !roadmap_public_ip($address)) throw new RoadmapSyncException('Il server Gitea deve risolvere esclusivamente indirizzi IP pubblici.');
    }
    $headers = ['Accept: application/json', 'Authorization: token '.$token];
    if ($cfId !== '') {
        $headers[] = 'CF-Access-Client-Id: '.$cfId;
        $headers[] = 'CF-Access-Client-Secret: '.$cfSecret;
    }
    // One checked address is sufficient and avoids differences in libcurl multi-address support.
    $address = $addresses[0];
    $resolve = $isIp ? [] : [$host.':'.$port.':'.(str_contains($address, ':') ? '['.$address.']' : $address)];
    return [$base, $headers, $resolve];
}

/** Only server-built API paths are allowed; credentials never leave the configured origin. */
function roadmap_request_json(string $apiPath, array $query = [], bool $catalog = false): mixed {
    if (!extension_loaded('curl')) throw new RoadmapSyncException('L’estensione PHP cURL è necessaria per sincronizzare Gitea.');
    try { $settings = config()['gitea'] ?? []; }
    catch (Throwable $error) { throw new RoadmapSyncException('Configurazione Gitea non disponibile. Verifica config/local.php.'); }
    if (!is_array($settings)) throw new RoadmapSyncException('Configurazione Gitea non valida. Verifica config/local.php.');
    [$base, $headers, $resolve] = roadmap_remote_options($settings);
    if (!str_starts_with($apiPath, '/api/v1/') || preg_match('/[\x00-\x20\x7f\\\\?#]/', $apiPath)) {
        throw new RoadmapSyncException('Percorso API Gitea non valido.');
    }
    $url = $base.$apiPath;
    if ($query) $url .= '?'.http_build_query($query, '', '&', PHP_QUERY_RFC3986);
    $body = '';
    $overflow = false;
    $curl = curl_init($url);
    if ($curl === false) throw new RoadmapSyncException('Impossibile inizializzare la connessione Gitea.');
    curl_setopt_array($curl, [
        CURLOPT_HTTPHEADER => $headers, CURLOPT_CONNECTTIMEOUT => 5, CURLOPT_TIMEOUT => 20,
        CURLOPT_FOLLOWLOCATION => false, CURLOPT_MAXREDIRS => 0,
        CURLOPT_SSL_VERIFYPEER => true, CURLOPT_SSL_VERIFYHOST => 2,
        CURLOPT_PROXY => '', CURLOPT_RESOLVE => $resolve,
        CURLOPT_PROTOCOLS => CURLPROTO_HTTPS | ((($settings['allow_private_ips'] ?? false) === true) ? CURLPROTO_HTTP : 0),
        CURLOPT_WRITEFUNCTION => static function ($handle, string $chunk) use (&$body, &$overflow): int {
            if (strlen($body) + strlen($chunk) > 2097152) { $overflow = true; return 0; }
            $body .= $chunk;
            return strlen($chunk);
        },
    ]);
    try {
        $ok = curl_exec($curl);
        $status = (int)curl_getinfo($curl, CURLINFO_RESPONSE_CODE);
        if ($overflow) throw new RoadmapSyncException('Risposta Gitea oltre il limite di 2 MiB.');
        if ($ok === false) {
            if (in_array(curl_errno($curl), [CURLE_SSL_CONNECT_ERROR, CURLE_PEER_FAILED_VERIFICATION, CURLE_SSL_CERTPROBLEM, CURLE_SSL_CIPHER, CURLE_SSL_CACERT_BADFILE], true)) {
                throw new RoadmapSyncException('Connessione TLS Gitea non riuscita: verifica certificato e tunnel.');
            }
            throw new RoadmapSyncException('Connessione Gitea non riuscita: verifica rete, DNS e tunnel.');
        }
        if ($status === 401) throw new RoadmapHttpException('Autenticazione Gitea non riuscita (HTTP 401): verifica il token Gitea e le credenziali Cloudflare Access.', $status);
        if ($status === 403) throw new RoadmapHttpException($catalog
            ? 'Accesso Gitea negato (HTTP 403): verifica i permessi read:user e read:repository del token e la policy Cloudflare Access.'
            : 'Accesso Gitea negato (HTTP 403): verifica i permessi del token e la policy Cloudflare Access.', $status);
        if ($status !== 200) throw new RoadmapHttpException($catalog
            ? 'Gitea non ha restituito l’elenco repository (HTTP '.$status.'): verifica accesso e disponibilità del server.'
            : 'Gitea non ha restituito il file richiesto (HTTP '.$status.'): verifica accesso, repository, branch e percorso.', $status);
        try {
            // Keep JSON objects distinct from arrays, including an empty object versus an empty list.
            return json_decode($body, false, 512, JSON_THROW_ON_ERROR);
        } catch (JsonException $error) {
            throw new RoadmapSyncException('Risposta Gitea non valida: atteso JSON valido.');
        }
    } finally { curl_close($curl); }
}

function roadmap_fetch(array $connection): string {
    if ($connection['roadmap_path'] !== '') return roadmap_fetch_file($connection, $connection['roadmap_path']);
    foreach (roadmap_default_paths() as $path) {
        try {
            return roadmap_fetch_file($connection, $path);
        } catch (RoadmapHttpException $error) {
            // Only an absent file permits trying the next conventional location.
            if ($error->statusCode !== 404) throw $error;
        }
    }
    throw new RoadmapSyncException('Roadmap non trovata: cerca docs/roadmap.md o ROADMAP.md, oppure imposta un percorso personalizzato.');
}

function roadmap_fetch_file(array $connection, string $roadmapPath): string {
    $path = implode('/', array_map('rawurlencode', explode('/', $roadmapPath)));
    $apiPath = '/api/v1/repos/'.rawurlencode($connection['owner']).'/'.rawurlencode($connection['repo']).'/contents/'.$path;
    $query = $connection['branch'] !== '' ? ['ref' => $connection['branch']] : [];
    $data = roadmap_request_json($apiPath, $query);
    if (!($data instanceof stdClass) || ($data->type ?? '') !== 'file' || ($data->encoding ?? '') !== 'base64' || !is_string($data->content ?? null)) {
        throw new RoadmapSyncException('Risposta Gitea non valida: atteso un file con contenuto base64.');
    }
    $content = base64_decode($data->content, true);
    if ($content === false) throw new RoadmapSyncException('Il contenuto base64 restituito da Gitea non è valido.');
    if (strlen($content) > 1048576) throw new RoadmapSyncException('Roadmap oltre il limite di 1 MiB.');
    return $content;
}

/** Return only fields needed by the picker, never entire remote records or URLs. */
function roadmap_list_repositories(int $page = 1): array {
    if ($page < 1 || $page > 1000) throw new InvalidArgumentException('Pagina repository non valida: usa un numero da 1 a 1000.');
    $data = roadmap_request_json('/api/v1/user/repos', ['page' => $page, 'limit' => 50], true);
    if (!is_array($data)) throw new RoadmapSyncException('Risposta Gitea non valida: atteso un elenco repository.');
    $repositories = [];
    $seen = [];
    foreach ($data as $item) {
        if (!($item instanceof stdClass) || !(($item->owner ?? null) instanceof stdClass)) {
            throw new RoadmapSyncException('Risposta Gitea non valida: dati repository incompleti.');
        }
        $owner = $item->owner->login ?? null;
        $repo = $item->name ?? null;
        $branch = $item->default_branch ?? null;
        foreach ([$owner, $repo] as $part) {
            if (!is_string($part) || strlen($part) > 190 || !preg_match('/\A[A-Za-z0-9_.-]+\z/D', $part) || in_array($part, ['.', '..'], true)) {
                throw new RoadmapSyncException('Risposta Gitea non valida: proprietario o nome repository non utilizzabile.');
            }
        }
        if (!is_string($branch) || strlen($branch) > 255 || !preg_match('//u', $branch) || preg_match('/[\x00-\x20\x7f]|\p{C}/u', $branch)) {
            throw new RoadmapSyncException('Risposta Gitea non valida: branch predefinito non utilizzabile.');
        }
        $key = $owner.'/'.$repo;
        if (isset($seen[$key])) continue;
        $seen[$key] = true;
        $repositories[] = ['owner' => $owner, 'repo' => $repo, 'default_branch' => $branch];
    }
    if ($data && $page === 1000) throw new RoadmapSyncException('Raggiunto il limite di 1000 pagine repository: usa il collegamento manuale per gli altri repository.');
    // Servers may enforce a smaller page size. Only an empty response proves the end.
    return ['repositories' => $repositories, 'next_page' => $data ? $page + 1 : null];
}

function roadmap_sync(int $projectId, bool $dryRun = false): array {
    roadmap_require_schema();
    return roadmap_with_lock($projectId, function () use ($projectId, $dryRun): array {
        $pdo = db();
        $connection = roadmap_connection($projectId);
        if (!$connection) throw new RoadmapSyncException('Repository non collegato al progetto.');
        if (!(int)$connection['enabled']) throw new RoadmapSyncException('Sincronizzazione disabilitata per questo progetto.');
        try {
            $content = roadmap_fetch($connection);
            $tasks = roadmap_parse($content);
            $hash = hash('sha256', $content);
            $query = $pdo->prepare('SELECT l.*, t.title, t.status, t.is_done FROM roadmap_task_links l JOIN tasks t ON t.id=l.task_id WHERE l.project_id=?');
            $query->execute([$projectId]);
            $existing = [];
            foreach ($query->fetchAll() as $row) $existing[$row['external_id']] = $row;
            $counts = ['created' => 0, 'updated' => 0, 'missing' => 0, 'unchanged' => 0];
            $incoming = [];
            foreach ($tasks as $position => $task) {
                $incoming[$task['id']] = true;
                $old = $existing[$task['id']] ?? null;
                if (!$old) ++$counts['created'];
                elseif ($old['title'] !== $task['title'] || $old['status'] !== $task['status'] || (int)$old['is_done'] !== (int)($task['status'] === 'completed') || (int)$old['is_missing'] || (int)$old['position'] !== $position) ++$counts['updated'];
                else ++$counts['unchanged'];
            }
            foreach ($existing as $id => $old) {
                if (!isset($incoming[$id]) && !(int)$old['is_missing']) ++$counts['missing'];
            }
            if ($dryRun) return $counts;
            if ($connection['last_hash'] === $hash && $connection['last_synced_at'] !== null && $counts['created'] === 0 && $counts['updated'] === 0 && $counts['missing'] === 0) {
                $query = $pdo->prepare('UPDATE project_repositories SET last_checked_at=NOW(), last_error=NULL WHERE project_id=?');
                $query->execute([$projectId]);
                return $counts;
            }
            $pdo->beginTransaction();
            try {
                $lock = $pdo->prepare('SELECT project_id FROM project_repositories WHERE project_id=? FOR UPDATE');
                $lock->execute([$projectId]);
                if (!$lock->fetchColumn()) throw new RoadmapSyncException('Collegamento repository non più disponibile.');
                $insertTask = $pdo->prepare('INSERT INTO tasks (project_id, title, status, is_done) VALUES (?, ?, ?, ?)');
                $insertLink = $pdo->prepare('INSERT INTO roadmap_task_links (task_id, project_id, external_id, position, is_missing) VALUES (?, ?, ?, ?, 0)');
                $updateTask = $pdo->prepare('UPDATE tasks SET title=?, status=?, is_done=? WHERE id=? AND project_id=?');
                $updateLink = $pdo->prepare('UPDATE roadmap_task_links SET position=?, is_missing=0 WHERE task_id=?');
                foreach ($tasks as $position => $task) {
                    $old = $existing[$task['id']] ?? null;
                    $done = (int)($task['status'] === 'completed');
                    if ($old) {
                        $updateTask->execute([$task['title'], $task['status'], $done, $old['task_id'], $projectId]);
                        $updateLink->execute([$position, $old['task_id']]);
                    } else {
                        $insertTask->execute([$projectId, $task['title'], $task['status'], $done]);
                        $insertLink->execute([(int)$pdo->lastInsertId(), $projectId, $task['id'], $position]);
                    }
                }
                $markMissing = $pdo->prepare('UPDATE roadmap_task_links SET is_missing=1 WHERE task_id=?');
                foreach ($existing as $id => $old) if (!isset($incoming[$id])) $markMissing->execute([$old['task_id']]);
                $query = $pdo->prepare('UPDATE project_repositories SET last_checked_at=NOW(), last_synced_at=NOW(), last_hash=?, last_error=NULL WHERE project_id=?');
                $query->execute([$hash, $projectId]);
                $pdo->commit();
            } catch (Throwable $error) {
                if ($pdo->inTransaction()) $pdo->rollBack();
                throw $error;
            }
            return $counts;
        } catch (Throwable $error) {
            $message = $error instanceof RoadmapSyncException ? $error->getMessage() : 'Sincronizzazione non riuscita: verifica configurazione e disponibilità del database.';
            if (!$dryRun) {
                try {
                    $query = $pdo->prepare('UPDATE project_repositories SET last_checked_at=NOW(), last_error=? WHERE project_id=?');
                    $query->execute([$message, $projectId]);
                } catch (Throwable $ignored) { /* Never expose database details or remote responses. */ }
            }
            throw new RoadmapSyncException($message);
        }
    });
}
