#!/usr/bin/env bash
set -Eeuo pipefail
set +x
umask 077

project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
config_file="$project_dir/config/local.php"
preview_user="${SUDO_USER:-dev}"
preview_home="$(getent passwd "$preview_user" | cut -d: -f6)"
source_socket="$preview_home/.local/share/preventivi-preview/mysql.sock"
system_db=preventivi_preview
system_user=preventivi_preview_local
system_host=127.0.0.1
temporary_dir=
created_database=0
created_user=0
config_updated=0
config_verified=0
staged_config=

if [[ $EUID -ne 0 ]]; then exec sudo bash "$project_dir/scripts/migrate-preview-db-to-system.sh"; fi
[[ "$project_dir" == /var/www/html/preventivi || "$project_dir" == /var/www/html/Preventivi ]] || { printf '%s\n' 'Eseguire dalla preview locale /var/www/html/Preventivi.' >&2; exit 1; }
[[ -f "$config_file" ]] || { printf '%s\n' 'Manca config/local.php; la preview non è configurata.' >&2; exit 1; }
for required_command in mariadb mariadb-dump mariadb-admin; do
  command -v "$required_command" >/dev/null 2>&1 || {
    printf 'Comando richiesto non trovato: %s\n' "$required_command" >&2
    exit 1
  }
done

temporary_dir="$(mktemp -d /tmp/preventivi-db-migration.XXXXXX)"
chmod 0700 "$temporary_dir"

cleanup() {
  status=$?
  if [[ $status -ne 0 && $config_verified -eq 0 ]]; then
    if [[ $config_updated -eq 1 && -f "$temporary_dir/config.before" ]]; then
      cp --preserve=all "$temporary_dir/config.before" "$config_file"
    fi
    if [[ $created_database -eq 1 || $created_user -eq 1 ]]; then
      {
        if [[ $created_database -eq 1 ]]; then printf 'DROP DATABASE IF EXISTS `%s`;\n' "$system_db"; fi
        if [[ $created_user -eq 1 ]]; then printf "DROP USER IF EXISTS '%s'@'%s';\n" "$system_user" "$system_host"; fi
      } | mariadb --protocol=socket -uroot >/dev/null 2>&1 || true
    fi
  fi
  if [[ -n "$temporary_dir" && -d "$temporary_dir" ]]; then
    python3 -c 'import shutil,sys; shutil.rmtree(sys.argv[1])' "$temporary_dir"
  fi
  if [[ -n "$staged_config" && -f "$staged_config" ]]; then
    python3 -c 'import os,sys; os.unlink(sys.argv[1])' "$staged_config"
  fi
  exit "$status"
}
trap cleanup EXIT
trap 'status=$?; printf "Errore inatteso durante la migrazione (riga %s, codice %s).\\n" "$LINENO" "$status" >&2' ERR

# Read the preview connection from the private PHP config without printing secrets.
IFS=$'\t' read -r source_host source_port source_name source_user source_password < <(
  php -r 'define("STUDIO_APP", true); $c=require $argv[1]; $d=$c["db"]; echo implode("\t", array_map("base64_encode", [(string)$d["host"],(string)($d["port"]??3306),(string)$d["name"],(string)$d["user"],(string)$d["password"]])).PHP_EOL;' "$config_file"
)
source_host="$(printf '%s' "$source_host" | base64 --decode)"
source_port="$(printf '%s' "$source_port" | base64 --decode)"
source_name="$(printf '%s' "$source_name" | base64 --decode)"
source_user="$(printf '%s' "$source_user" | base64 --decode)"
source_password="$(printf '%s' "$source_password" | base64 --decode)"
[[ "$source_host" == 127.0.0.1 && "$source_port" == 3307 && "$source_name" == preventivi_preview ]] || {
  printf '%s\n' 'config/local.php non punta al database isolato atteso; migrazione interrotta.' >&2
  exit 1
}
[[ -S "$source_socket" ]] || { printf '%s\n' 'MariaDB isolato non è attivo; nessun dato copiato.' >&2; exit 1; }

cat > "$temporary_dir/source.cnf" <<SOURCE_CNF
[client]
host=$source_host
port=$source_port
user=$source_user
password="$source_password"
SOURCE_CNF
chmod 0600 "$temporary_dir/source.cnf"
unset source_password
source_tables="$(mariadb --defaults-extra-file="$temporary_dir/source.cnf" -Nse "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='${source_name}'")"
[[ "$source_tables" =~ ^[1-9][0-9]*$ ]] || { printf '%s\n' 'Lo schema della preview non è leggibile o non contiene tabelle.' >&2; exit 1; }

database_exists="$(mariadb --protocol=socket -uroot -Nse "SELECT COUNT(*) FROM information_schema.schemata WHERE schema_name='${system_db}'")"
user_exists="$(mariadb --protocol=socket -uroot -Nse "SELECT COUNT(*) FROM mysql.user WHERE User='${system_user}' AND Host='${system_host}'")"
[[ "$database_exists" == 0 && "$user_exists" == 0 ]] || {
  printf '%s\n' 'Il database o l’account di destinazione esiste già nel MariaDB di sistema; nessun dato è stato modificato.' >&2
  exit 1
}

mariadb-dump --defaults-extra-file="$temporary_dir/source.cnf" --single-transaction --skip-lock-tables "$source_name" > "$temporary_dir/preview.sql"
[[ -s "$temporary_dir/preview.sql" ]] || { printf '%s\n' 'Il dump della preview è vuoto; migrazione interrotta.' >&2; exit 1; }

system_password="$(php -r 'echo bin2hex(random_bytes(32));')"
mariadb --protocol=socket -uroot -e "CREATE DATABASE \`$system_db\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
created_database=1
{
  printf "CREATE USER '%s'@'%s' IDENTIFIED BY '%s';\n" "$system_user" "$system_host" "$system_password"
  printf "GRANT SELECT, INSERT, UPDATE, DELETE ON %s.* TO '%s'@'%s';\n" "$system_db" "$system_user" "$system_host"
} | mariadb --protocol=socket -uroot
created_user=1
mariadb --protocol=socket -uroot "$system_db" < "$temporary_dir/preview.sql"

cp --preserve=all "$config_file" "$temporary_dir/config.before"
printf '{"password":"%s"}\n' "$system_password" > "$temporary_dir/destination.json"
chmod 0600 "$temporary_dir/destination.json"
staged_config="$project_dir/config/.local.php.migration.$$"
unset system_password
php -r '
define("STUDIO_APP", true);
$config = require $argv[1];
$destination = json_decode(file_get_contents($argv[2]), true, 512, JSON_THROW_ON_ERROR);
$config["db"] = ["host" => "127.0.0.1", "port" => 3306, "name" => "preventivi_preview", "user" => "preventivi_preview_local", "password" => $destination["password"]];
$output = "<?php\nif (!defined(\"STUDIO_APP\")) { http_response_code(404); exit; }\nreturn " . var_export($config, true) . ";\n";
if (file_put_contents($argv[3], $output, LOCK_EX) === false) exit(1);
' "$config_file" "$temporary_dir/destination.json" "$staged_config"
config_owner="$(stat -c %U "$config_file")"
chown "$config_owner:www-data" "$staged_config"
chmod 0640 "$staged_config"
config_updated=1
mv -- "$staged_config" "$config_file"

if ! php -r 'define("STUDIO_APP", true); require "app/bootstrap.php"; $pdo=db(); $tables=(int)$pdo->query("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema=DATABASE()")->fetchColumn(); if ($tables !== (int)$argv[1]) exit(1); echo "Connessione al database di sistema riuscita (".$tables." tabelle).\n";' "$source_tables"; then
  printf '%s\n' 'La verifica applicativa non è riuscita; la configurazione verrà ripristinata.' >&2
  exit 1
fi
config_verified=1

if mariadb-admin --socket="$source_socket" -uroot shutdown >/dev/null 2>&1; then
  printf '%s\n' 'Istanza MariaDB isolata arrestata; i suoi file restano disponibili per un eventuale ripristino.'
else
  printf '%s\n' 'Migrazione completata; l’istanza isolata è ancora attiva e può essere arrestata manualmente.'
fi
printf '%s\n' 'Preview collegata al MariaDB di sistema su 127.0.0.1:3306. Ricarica http://preventivi.local/.'
