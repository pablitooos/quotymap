#!/usr/bin/env bash
set -euo pipefail
project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd -- "$project_dir"
printf 'Progetto: %s\n\n' "$project_dir"
printf '%s\n' 'Leggere AGENTS.md, roadmap.md e docs/ARCHITECTURE.md.'
printf '\n%s\n' 'Prossimo task non completato (verificare le dipendenze):'
awk '/^- \[ \] / { print; found=1; exit } END { if (!found) print "Tutti i task risultano completati; verificare il registro." }' roadmap.md
printf '\n%s\n' 'In chat Codex: Esegui il prossimo task di roadmap.md'
printf '%s\n' 'Questo script non chiama API, non avvia agenti e non modifica file.'
printf '\n%s\n' 'Blocchi e prossimo passo:'
awk '/^## Blocchi e prossimo passo/ { show=1; next } show { print }' roadmap.md
