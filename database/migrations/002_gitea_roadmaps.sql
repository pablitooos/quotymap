-- Eseguire dopo backup. Ripetibile; conserva progetti e task esistenti.
CREATE TABLE IF NOT EXISTS project_repositories (
 project_id INT UNSIGNED PRIMARY KEY,
 owner VARCHAR(190) NOT NULL,
 repo VARCHAR(190) NOT NULL,
 branch VARCHAR(255) NOT NULL DEFAULT '',
 roadmap_path VARCHAR(500) NOT NULL DEFAULT 'roadmap.md',
 enabled TINYINT(1) NOT NULL DEFAULT 1,
 last_checked_at DATETIME NULL,
 last_synced_at DATETIME NULL,
 last_hash CHAR(64) NULL,
 last_error VARCHAR(500) NULL,
 FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE TABLE IF NOT EXISTS roadmap_task_links (
 task_id INT UNSIGNED PRIMARY KEY,
 project_id INT UNSIGNED NOT NULL,
 external_id VARCHAR(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL,
 is_missing TINYINT(1) NOT NULL DEFAULT 0,
 position INT UNSIGNED NOT NULL DEFAULT 0,
 UNIQUE KEY roadmap_project_external (project_id, external_id),
 FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE,
 FOREIGN KEY (project_id) REFERENCES project_repositories(project_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
