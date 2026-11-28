#!/usr/bin/env bash
# Aggiornamento locale con backup riservato; non usare sulla VPS.
set -euo pipefail
set +x
project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
[[ "$project_dir" == /var/www/html/preventivi ]] || { echo 'Usare la copia locale in /var/www/html/preventivi.' >&2; exit 1; }
if [[ $EUID -ne 0 ]]; then exec sudo bash "$project_dir/scripts/upgrade-local-db.sh"; fi
connection="$(php -r 'define("STUDIO_APP",true);$c=require $argv[1];$d=$c["db"];if(!in_array($d["host"],["localhost","127.0.0.1"],true)||($d["port"]??3306)!=3306||!preg_match("/^[a-zA-Z0-9_]+$/",$d["name"]))exit(1);echo $d["name"];' "$project_dir/config/local.php")"
install -d -o root -g root -m 0700 /var/backups/preventivi
umask 077
backup="$(mktemp /var/backups/preventivi/pre-upgrade-XXXXXXXX.sql)"
mariadb-dump --single-transaction "$connection" > "$backup"
mariadb "$connection" < "$project_dir/database/migrations/001_personal_projects_task_status.sql"
owner="$(stat -c %u "$project_dir")"
install -d -o "$owner" -g www-data -m 2755 "$project_dir/storage"
install -d -o "$owner" -g www-data -m 2770 "$project_dir/storage/logos"
printf 'Database aggiornato. Backup riservato: %s\n' "$backup"
