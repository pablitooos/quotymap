<?php
declare(strict_types=1);
if (!defined('STUDIO_APP')) { http_response_code(404); exit; }
function project_schema_ready(): bool {
    static $ready;
    if ($ready===null) {
        $column=db()->query("SHOW COLUMNS FROM tasks LIKE 'status'")->fetch();
        $client=db()->query("SHOW COLUMNS FROM projects LIKE 'client_id'")->fetch();
        $ready=(bool)$column && ($client['Null']??'')==='YES';
    }
    return $ready;
}
function require_project_schema(): void {
    if (!project_schema_ready()) throw new InvalidArgumentException('Aggiorna il database MariaDB applicando le migrazioni mancanti in database/migrations dopo un backup. Consulta docs/DEPLOY.md.');
}
function task_status(array $task): string {
    return $task['status']??(!empty($task['is_done'])?'completed':'todo');
}
