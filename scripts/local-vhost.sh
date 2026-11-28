#!/usr/bin/env bash
set -euo pipefail
set +x

project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
site_name=preventivi.local
site_file="/etc/apache2/sites-available/${site_name}.conf"
enabled_file="/etc/apache2/sites-enabled/${site_name}.conf"
host_marker='# Preventivi local preview managed by scripts/local-vhost.sh'

if [[ "${1:-install}" == "remove" ]]; then
  if [[ $EUID -ne 0 ]]; then exec sudo bash "$project_dir/scripts/local-vhost.sh" remove; fi
  if [[ -e "$site_file" ]] && ! grep -Fq "$host_marker" "$site_file"; then
    printf '%s\n' "Rifiuto di rimuovere una configurazione non gestita dallo script: $site_file" >&2
    exit 1
  fi
  if [[ -e "$enabled_file" ]]; then a2dissite "${site_name}.conf" >/dev/null; fi
  rm -f -- "$site_file"
  sed -i '\|^[[:space:]]*127\.0\.0\.1[[:space:]]\+preventivi\.local[[:space:]]\+# Preventivi local preview managed by scripts/local-vhost\.sh$|d' /etc/hosts
  apache2ctl configtest
  systemctl reload apache2
  printf '%s\n' 'Vhost preventivi.local rimosso. Database e config/local.php sono stati conservati.'
  exit 0
fi

if [[ "${1:-install}" != install || $# -gt 1 ]]; then
  printf '%s\n' 'Uso: scripts/local-vhost.sh [install|remove]' >&2
  exit 2
fi
if [[ $EUID -ne 0 ]]; then exec sudo bash "$project_dir/scripts/local-vhost.sh" install; fi
[[ "$project_dir" == /var/www/html/preventivi || "$project_dir" == /var/www/html/Preventivi ]] || { printf '%s\n' 'Eseguire dallo staging locale /var/www/html/Preventivi.' >&2; exit 1; }
[[ -f "$project_dir/config/local.php" ]] || { printf '%s\n' 'Configura prima config/local.php per il database di anteprima.' >&2; exit 1; }
[[ ! -e "$site_file" && ! -e "$enabled_file" ]] || { printf '%s\n' 'Il vhost preventivi.local esiste già; verifica manuale necessaria.' >&2; exit 1; }
if grep -Eq '(^|[[:space:]])preventivi\.local([[:space:]]|$)' /etc/hosts; then
  if ! grep -Eq '^[[:space:]]*127\.0\.0\.1([[:space:]].*)?[[:space:]]preventivi\.local([[:space:]]|[[:space:]]+#|$)' /etc/hosts; then
    printf '%s\n' 'preventivi.local è già associato a un altro indirizzo in /etc/hosts; nessuna modifica eseguita.' >&2
    exit 1
  fi
  host_added=0
else
  host_added=1
fi

site_created=0
site_enabled=0
rollback() {
  status=$?
  if [[ $status -ne 0 ]]; then
    if [[ $site_enabled -eq 1 ]]; then a2dissite "${site_name}.conf" >/dev/null 2>&1 || true; fi
    if [[ $site_created -eq 1 ]]; then rm -f -- "$site_file"; fi
    if [[ $host_added -eq 1 ]]; then sed -i '\|^[[:space:]]*127\.0\.0\.1[[:space:]]\+preventivi\.local[[:space:]]\+# Preventivi local preview managed by scripts/local-vhost\.sh$|d' /etc/hosts; fi
  fi
}
trap rollback EXIT

if [[ $host_added -eq 1 ]]; then printf '127.0.0.1 %s %s\n' "$site_name" "$host_marker" >> /etc/hosts; fi
cat > "$site_file" <<APACHE
# Preventivi local preview managed by scripts/local-vhost.sh
<VirtualHost *:80>
    ServerName preventivi.local
    DocumentRoot "$project_dir"
    DirectoryIndex index.php

    <Directory "$project_dir">
        Options -Indexes +FollowSymLinks
        AllowOverride All
        Require local
    </Directory>

    ErrorLog \${APACHE_LOG_DIR}/preventivi.local-error.log
    CustomLog \${APACHE_LOG_DIR}/preventivi.local-access.log combined
</VirtualHost>
APACHE
site_created=1
a2ensite "${site_name}.conf" >/dev/null
site_enabled=1
apache2ctl configtest
systemctl reload apache2
trap - EXIT
printf '%s\n' 'Vhost locale attivo: http://preventivi.local/ (solo richieste locali).'
