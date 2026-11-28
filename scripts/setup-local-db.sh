#!/usr/bin/env bash
# Solo prima installazione locale. Nessuna credenziale in argv o nell'output.
set -euo pipefail
set +x
project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ $EUID -ne 0 ]]; then
  printf '%s\n' 'Eseguire dalla directory definitiva: sudo bash scripts/setup-local-db.sh' >&2
  exit 1
fi
command -v mariadb >/dev/null
command -v php >/dev/null
getent group www-data >/dev/null
[[ ! -e "$project_dir/config/local.php" ]] || { printf '%s\n' 'Configurazione esistente: nessuna modifica eseguita.' >&2; exit 1; }
existing="$(mariadb --batch --skip-column-names <<'SQL'
SELECT (SELECT COUNT(*) FROM INFORMATION_SCHEMA.SCHEMATA WHERE SCHEMA_NAME='preventivi') + (SELECT COUNT(*) FROM mysql.user WHERE User='preventivi');
SQL
)"
[[ "$existing" == 0 ]] || { printf '%s\n' 'Database o utente preventivi già esistenti: usare il setup manuale, nessuna modifica eseguita.' >&2; exit 1; }
password="$(php -r 'echo bin2hex(random_bytes(32));')"
owner="$(stat -c %u "$project_dir")"
umask 077
config_tmp="$(mktemp "$project_dir/config/.local.XXXXXX")"
trap 'rm -f -- "$config_tmp"' EXIT
printf "<?php\nreturn [\n 'db'=>['host'=>'127.0.0.1','port'=>3306,'name'=>'preventivi','user'=>'preventivi','password'=>'%s'],\n 'app'=>['base_path'=>'/preventivi'],\n];\n" "$password" > "$config_tmp"
# Il file rimane recuperabile se l'importazione dello schema fallisce.
mariadb <<SQL
CREATE DATABASE preventivi CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'preventivi'@'127.0.0.1' IDENTIFIED BY '$password';
GRANT SELECT, INSERT, UPDATE, DELETE ON preventivi.* TO 'preventivi'@'127.0.0.1';
SQL
chown "$owner:www-data" "$config_tmp"
chmod 0640 "$config_tmp"
# link non sovrascrive una configurazione apparsa nel frattempo.
ln -- "$config_tmp" "$project_dir/config/local.php"
unset password
mariadb preventivi < "$project_dir/database/schema.sql"
install -d -o "$owner" -g www-data -m 2755 "$project_dir/storage"
install -d -o "$owner" -g www-data -m 2770 "$project_dir/storage/logos"
printf '%s\n' 'Database e configurazione locale creati. Aprire http://localhost/preventivi/ e creare il primo amministratore.'
