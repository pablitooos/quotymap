#!/usr/bin/env python3
"""Prepare a new public snapshot; never push, copy Git history or read local.php."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TOP_FILES = {'.gitignore', '.htaccess', 'AGENTS.md', 'README.md', 'index.php', 'roadmap.md'}
DIRS = {'app', 'assets', 'docs', 'scripts', 'tests', '.github'}
ICON_MAP = {'assets/favicon.webp': 'docs/media/public-favicon.webp',
            'assets/apple-touch-icon.png': 'docs/media/public-icon-180.png',
            'assets/icon-192.png': 'docs/media/public-icon-192.png',
            'assets/icon-512.png': 'docs/media/public-icon-512.png'}
SECRET = re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|AKIA[A-Z0-9]{16}')
EMAIL = re.compile(r'[\w.+-]+@([\w.-]+\.[A-Za-z]{2,})')


def allowed(name):
    p = Path(name)
    if any(part in {'.git', '__pycache__', 'node_modules', 'vendor', 'backups', 'logs', 'releases'} for part in p.parts):
        return False
    if p.suffix.lower() in {'.log', '.bak', '.dump', '.pem', '.key', '.p12', '.pfx', '.pyc', '.zip', '.gz'}:
        return False
    if p.name == '.env' or p.name.startswith('.env.'):
        return False
    if p.suffix == '.sql':
        return name == 'database/schema.sql' or p.parent.as_posix() in {'database/migrations', 'tests/fixtures'}
    if p.parts[0] == 'config':
        return name in {'config/example.php', 'config/.htaccess'}
    if p.parts[0] == 'storage':
        return name == 'storage/.htaccess'
    return name in TOP_FILES or p.parts[0] in DIRS


def audit(folder, denylist):
    problems = []
    for path in sorted(folder.rglob('*')):
        if path.is_symlink():
            problems.append(f'{path.relative_to(folder)}: symlink')
            continue
        if not path.is_file():
            continue
        name = path.relative_to(folder).as_posix()
        if not allowed(name) and name != 'PUBLIC-MANIFEST.json':
            problems.append(f'{name}: percorso non ammesso')
        data = path.read_bytes()
        if SECRET.search(data):
            problems.append(f'{name}: possibile segreto')
        try:
            content = data.decode('utf-8')
        except UnicodeError:
            if name not in set(ICON_MAP) | set(ICON_MAP.values()) | {'docs/media/overview.gif', 'docs/media/overview.png', 'docs/media/roadmaps.gif', 'docs/media/roadmaps.png'}:
                problems.append(f'{name}: file binario da revisionare')
            continue
        lower = content.lower()
        if any(term.lower() in lower for term in denylist):
            problems.append(f'{name}: riferimento privato (valore omesso)')
        for domain in EMAIL.findall(content):
            if not (domain.endswith(('.test', '.invalid', '.example')) or domain in {'example.com', 'example.org', 'example.net'}):
                problems.append(f'{name}: indirizzo email da revisionare (valore omesso)')
                break
    return problems


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit', type=Path, help='Verifica una copia esportata senza modificarla')
    parser.add_argument('--denylist', type=Path, default=ROOT / 'config/publication-denylist.txt')
    args = parser.parse_args()
    if not args.denylist.is_file():
        parser.error('Serve una denylist privata: vedere docs/PUBLICATION.md')
    terms = [s.strip() for s in args.denylist.read_text().splitlines() if s.strip() and not s.startswith('#')]
    if not terms:
        parser.error('La denylist privata non può essere vuota')
    if args.audit:
        problems = audit(args.audit.resolve(), terms)
        for problem in problems:
            print(problem)
        if problems:
            raise SystemExit(1)
        print('Controlli automatici superati; resta necessaria la revisione dei contenuti e dei media.')
        return
    names = subprocess.check_output(['git', 'ls-files', '--cached', '--others', '--exclude-standard', '-z'], cwd=ROOT).decode().split('\0')
    selected = sorted({name for name in names if name and allowed(name)})
    dest = Path(tempfile.mkdtemp(prefix='quotymap-public-'))
    try:
        for name in selected:
            source = ROOT / ICON_MAP.get(name, name)
            # Never follow a symlink, including symlinked parent directories.
            if source.is_symlink() or any(p.is_symlink() for p in source.parents if p != ROOT.parent):
                raise RuntimeError('Symlink escluso dalla pubblicazione')
            if not source.is_file():
                raise RuntimeError('File sorgente o icona pubblica assente')
            target = dest / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        problems = audit(dest, terms)
        if problems:
            for problem in problems:
                print(problem)
            raise RuntimeError('Esportazione bloccata dai controlli privacy')
        manifest = {p.relative_to(dest).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in sorted(dest.rglob('*')) if p.is_file()}
        (dest / 'PUBLIC-MANIFEST.json').write_text(json.dumps(manifest, indent=2) + '\n')
    except Exception:
        shutil.rmtree(dest)
        raise
    print(f'Copia pubblicabile preparata: {dest}')
    print('Senza cronologia Git, configurazione, dati, loghi privati o upload. Nessun push eseguito.')


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, OSError) as error:
        raise SystemExit(str(error))
