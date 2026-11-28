-- MariaDB. Backup prima di applicare a un'installazione esistente.
ALTER TABLE projects MODIFY client_id INT UNSIGNED NULL;
ALTER TABLE tasks ADD COLUMN IF NOT EXISTS status ENUM('todo','in_progress','completed') NOT NULL DEFAULT 'todo' AFTER is_done;
UPDATE tasks SET status='completed' WHERE is_done=1 AND status='todo';
