#!/usr/bin/env bash
set -euo pipefail
project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
php "$project_dir/scripts/build-roadmap-prompt.php" --check
release_dir="$(mktemp -d "${TMPDIR:-/tmp}/preventivi-release.XXXXXX")"
mkdir -p "$release_dir/config" "$release_dir/storage/logos" "$release_dir/scripts"
cp -- "$project_dir/storage/.htaccess" "$release_dir/storage/"
cp -- "$project_dir/index.php" "$project_dir/.htaccess" "$release_dir/"
cp -R -- "$project_dir/app" "$project_dir/assets" "$release_dir/"
cp -- "$project_dir/config/example.php" "$project_dir/config/.htaccess" "$release_dir/config/"
cp -- "$project_dir/scripts/sync-roadmaps.php" "$release_dir/scripts/"
for logo in "$project_dir"/storage/logos/*.png; do
  [[ -f "$logo" && ! -L "$logo" ]] || continue
  logo_name="$(basename -- "$logo")"
  [[ "$logo_name" =~ ^[a-f0-9]{32}\.png$ ]] || continue
  cp -- "$logo" "$release_dir/storage/logos/"
done
printf 'Release preparata: %s\n' "$release_dir"
printf '%s\n' 'Creare config/local.php sulla VPS e importare il database separatamente. Nessun upload eseguito.'

printf "%s\n" "Gli eventuali loghi validi sono inclusi in storage/logos: rendere la directory scrivibile da PHP. Non cancellare loghi remoti esistenti."
