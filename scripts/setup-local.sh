#!/usr/bin/env bash
set -euo pipefail
project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ $EUID -ne 0 ]]; then
  exec sudo bash "$project_dir/scripts/setup-local.sh"
fi
[[ "$project_dir" == /var/www/html/preventivi ]] || { printf '%s\n' 'Eseguire dalla copia definitiva in /var/www/html/preventivi.' >&2; exit 1; }
conf=/etc/apache2/conf-available/preventivi-local.conf
[[ ! -e "$conf" ]] || { printf '%s\n' 'Configurazione Apache preventivi-local esistente: verifica manuale necessaria.' >&2; exit 1; }
bash "$project_dir/scripts/setup-local-db.sh"
conf_tmp="$(mktemp)"
trap 'rm -f -- "$conf_tmp"' EXIT
cat > "$conf_tmp" <<'APACHE'
<Directory /var/www/html/preventivi>
    AllowOverride All
    Require all granted
</Directory>
APACHE
install -o root -g root -m 0644 "$conf_tmp" "$conf"
a2enconf preventivi-local >/dev/null
if ! apache2ctl configtest; then
  a2disconf preventivi-local >/dev/null
  rm -f -- "$conf"
  printf '%s\n' 'Controllo Apache fallito: configurazione aggiunta rimossa; database e config locale conservati.' >&2
  exit 1
fi
systemctl reload apache2
printf '%s\n' 'Setup locale completato: http://localhost/preventivi/ . Verificare le protezioni HTTP prima di usare dati reali.'
