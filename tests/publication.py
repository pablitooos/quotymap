#!/usr/bin/env python3
"""Verify public export boundaries without configuration, DB or network access."""
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('public_export', ROOT / 'scripts/export-public.py')
export = importlib.util.module_from_spec(spec)
spec.loader.exec_module(export)


class Publication(unittest.TestCase):
    def test_paths(self):
        for name in ['.git/config', 'config/local.php', 'config/publication-denylist.txt',
                     'storage/logos/private.png', '.vscode/ftp-sync.json', 'backup.sql',
                     'docs/backup.sql', 'docs/private.pem', 'assets/.env.secret']:
            with self.subTest(name=name):
                self.assertFalse(export.allowed(name))
        for name in ['database/schema.sql', 'database/migrations/002_gitea_roadmaps.sql',
                     'tests/fixtures/schema-v1.sql', 'config/example.php', 'storage/.htaccess']:
            with self.subTest(name=name):
                self.assertTrue(export.allowed(name))

    def test_sensitive_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / 'docs').mkdir()
            probe = folder / 'docs/probe.md'
            for content in ['reserved-marker', 'private' + '@' + 'personal-mail.net',
                            '-----BEGIN ' + 'PRIVATE KEY-----', 'ghp_' + 'A' * 36]:
                probe.write_text(content)
                self.assertTrue(export.audit(folder, ['reserved-marker']))
            probe.write_text('demo@example.test')
            self.assertEqual([], export.audit(folder, ['reserved-marker']))
            probe.unlink()
            probe.symlink_to('/etc/hostname')
            self.assertTrue(export.audit(folder, ['reserved-marker']))
            probe.unlink()
            probe.write_bytes(bytes([255, 254]))
            self.assertTrue(export.audit(folder, ['reserved-marker']))

    def test_document_links(self):
        for name in ['README.md', 'docs/PUBLICATION.md']:
            for target in re.findall(r'\]\(([^)]+)\)', (ROOT / name).read_text()):
                if '://' not in target and not target.startswith('#'):
                    self.assertTrue((ROOT / name).parent.joinpath(target.split('#', 1)[0]).exists(), target)

    def test_snapshot(self):
        # Optional full snapshot verification, with no need to read a private denylist.
        import os
        if not os.environ.get('PREVENTIVI_PUBLIC_SNAPSHOT'):
            self.skipTest('Set PREVENTIVI_PUBLIC_SNAPSHOT to verify an exported directory')
        dest = Path(os.environ['PREVENTIVI_PUBLIC_SNAPSHOT'])
        manifest = json.loads((dest / 'PUBLIC-MANIFEST.json').read_text())
        actual = {p.relative_to(dest).as_posix() for p in dest.rglob('*')
                  if p.is_file() and p.name != 'PUBLIC-MANIFEST.json'}
        self.assertEqual(set(manifest), actual)
        for name, digest in manifest.items():
            self.assertTrue(export.allowed(name), name)
            self.assertEqual(hashlib.sha256((dest / name).read_bytes()).hexdigest(), digest)
        for name, neutral in export.ICON_MAP.items():
            self.assertEqual((dest / name).read_bytes(), (ROOT / neutral).read_bytes())
        self.assertFalse((dest / '.git').exists())
        self.assertFalse((dest / 'config/local.php').exists())


if __name__ == '__main__':
    unittest.main()
