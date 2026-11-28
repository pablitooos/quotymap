#!/usr/bin/env python3
"""Roadmap path discovery, source changes and UI on disposable app/DB only.
Mock Gitea listens on localhost; production config and repositories are never read.
"""
import base64
import http.cookiejar
import http.server
import json
import os
import pathlib
import re
import socket
import subprocess
import threading
import urllib.parse
import urllib.request

base = os.environ.get('PREVENTIVI_TEST_BASE_URL', '').rstrip('/')
app = pathlib.Path(os.environ.get('PREVENTIVI_TEST_APP_DIR', '/nonexistent')).resolve()
if (os.environ.get('PREVENTIVI_TEST_DISPOSABLE') != '1' or not base
        or not app.is_dir() or not app.is_relative_to(pathlib.Path('/tmp'))):
    raise SystemExit('Use python3 tests/run-isolated.py roadmap_paths.py; disposable app required.')
passed = 0


def check(condition, message):
    global passed
    if not condition:
        raise AssertionError(message)
    passed += 1
    print('PASS', message, flush=True)


def php(code, data=None):
    encoded = base64.b64encode(json.dumps(data, ensure_ascii=False).encode()).decode()
    source = """define('STUDIO_APP',true); $_SERVER['SCRIPT_NAME']='/index.php';
require getenv('PREVENTIVI_TEST_APP_DIR').'/app/bootstrap.php';
$input=json_decode(base64_decode($argv[1]),true,512,JSON_THROW_ON_ERROR);
try {$result=(function() use ($input) {%s})();echo json_encode(['ok'=>true,'result'=>$result],JSON_THROW_ON_ERROR);}
catch(Throwable $e) {echo json_encode(['ok'=>false,'error'=>$e->getMessage()],JSON_THROW_ON_ERROR);}
""" % code
    result = subprocess.run(['php', '-r', source, encoded], text=True, capture_output=True,
                            env=os.environ, timeout=20)
    if result.returncode:
        raise AssertionError('Disposable PHP fixture failed; exit %d' % result.returncode)
    return json.loads(result.stdout)


def value(code, data=None):
    result = php(code, data)
    if not result['ok']:
        raise AssertionError('PHP operation failed: ' + result['error'])
    return result['result']


def sql(query, args=None):
    return value('$s=db()->prepare($input[0]);$s->execute($input[1]);return $s->fetchAll();', [query, args or []])


def tasks():
    return [sql('SELECT * FROM tasks ORDER BY id'), sql('SELECT * FROM roadmap_task_links ORDER BY task_id')]


def connection():
    return sql('SELECT * FROM project_repositories WHERE project_id=?', [pid])[0]


def save(path):
    value('roadmap_save_connection($input[0],$input[1]);return true;',
          [pid, {**source, 'roadmap_path': path}])


def sync():
    return php('return roadmap_sync($input);', pid)


def block(*lines):
    return '<!-- preventivi:tasks:start -->\n' + '\n'.join(lines) + '\n<!-- preventivi:tasks:end -->\n'


class FakeGitea(http.server.BaseHTTPRequestHandler):
    routes = {}
    requests = []

    def log_message(self, *_):
        pass

    def do_GET(self):
        self.requests.append(self.path)
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == '/api/v1/user/repos':
            status, payload = 200, b'[]'
        else:
            path = urllib.parse.unquote(parsed.path.split('/contents/', 1)[-1])
            mode, content = self.routes.get(path, (404, ''))
            if mode == 'network':
                self.connection.shutdown(socket.SHUT_RDWR)
                self.connection.close()
                return
            status = mode if isinstance(mode, int) else 200
            if mode == 'bad_json':
                payload = b'{qa-private-upstream'
            else:
                data = {'type': 'file', 'encoding': 'base64',
                        'content': '%%%' if mode == 'bad_base64' else base64.b64encode(content.encode()).decode()}
                payload = json.dumps(data if status == 200 else {'message': 'qa-private-upstream'}).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


def fetched():
    return [urllib.parse.unquote(urllib.parse.urlparse(path).path.split('/contents/', 1)[1])
            for path in FakeGitea.requests if '/contents/' in path]


def route(paths):
    FakeGitea.routes = paths
    FakeGitea.requests.clear()


mock = http.server.ThreadingHTTPServer(('127.0.0.1', 0), FakeGitea)
threading.Thread(target=mock.serve_forever, daemon=True).start()
config_path = app / 'config/local.php'
original_config = config_path.read_bytes()
config_data_path = app / 'config/path-fixture.json'
cookies = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cookies))


def get(page='projects'):
    return opener.open(base + '/index.php?' + urllib.parse.urlencode({'page': page})).read().decode()


def post(action, **fields):
    if 'csrf' not in fields and 'csrf[]' not in fields:
        fields['csrf'] = re.search(r'name="csrf" value="([^"]+)"', get('dashboard')).group(1)
    return opener.open(base + '/index.php', urllib.parse.urlencode({'action': action, **fields}).encode()).read().decode()


try:
    conf = value('return config();')
    conf['gitea'] = {'base_url': 'http://127.0.0.1:%d' % mock.server_port,
                     'token': 'qa-readonly-token', 'cf_access_client_id': 'qa-cf-id',
                     'cf_access_client_secret': 'qa-cf-secret', 'allow_private_ips': True,
                     'timeout': 2, 'connect_timeout': 1}
    config_data_path.write_text(json.dumps(conf))
    config_path.write_text("<?php return json_decode(file_get_contents(__DIR__.'/path-fixture.json'),true);")
    post('setup_admin', name='Path QA', email='paths@example.test', password='path-test-password-123')
    sql("INSERT INTO projects(name,description) VALUES('Path Git QA',''),('New Git QA','')")
    projects = {row['name']: int(row['id']) for row in sql('SELECT id,name FROM projects')}
    pid, new_pid = projects['Path Git QA'], projects['New Git QA']
    source = {'owner': 'owner', 'repo': 'project', 'branch': 'feature/roadmap', 'enabled': '1'}
    doc = block('- [ ] T01 | Percorso documentazione | in_progress')
    root = block('- [x] T01 | Percorso radice | completed')
    check(value('return roadmap_default_paths();') == ['docs/roadmap.md', 'ROADMAP.md'],
          'automatic path order is docs/roadmap.md then case-sensitive ROADMAP.md')
    save('')
    route({'docs/roadmap.md': (200, doc), 'ROADMAP.md': (200, root)})
    result = sync()
    check(result['ok'] and result['result']['created'] == 1 and fetched() == ['docs/roadmap.md'],
          'when both paths exist automatic discovery imports docs only')
    original_id = int(sql('SELECT task_id FROM roadmap_task_links')[0]['task_id'])
    check(connection()['roadmap_path'] == '', 'discovery keeps automatic sentinel instead of pinning resolved path')
    check(urllib.parse.parse_qs(urllib.parse.urlparse(FakeGitea.requests[0]).query).get('ref') == ['feature/roadmap'],
          'automatic discovery preserves selected branch')
    route({'docs/roadmap.md': (404, ''), 'ROADMAP.md': (200, root)})
    result = sync()
    check(result['ok'] and fetched() == ['docs/roadmap.md', 'ROADMAP.md'],
          'only docs 404 triggers uppercase root fallback')
    task = sql('SELECT id,title,status FROM tasks')[0]
    check(int(task['id']) == original_id and task['title'] == 'Percorso radice' and task['status'] == 'completed',
          'fallback updates existing stable task without duplication')

    good = tasks()
    for mode, content in [(401, ''), (403, ''), (500, ''), ('network', ''), ('bad_json', ''),
                          ('bad_base64', ''), (200, 'Missing import block'),
                          (200, block('- [x] T01 | Incoerente | todo'))]:
        route({'docs/roadmap.md': (mode, content), 'ROADMAP.md': (200, root)})
        before = connection()
        result = sync()
        after = connection()
        label = str(mode) + (' invalid roadmap' if content else '')
        check(not result['ok'] and fetched() == ['docs/roadmap.md'], label + ' never falls back to root')
        check(tasks() == good and after['last_hash'] == before['last_hash']
              and after['last_synced_at'] == before['last_synced_at'] and bool(after['last_error']),
              label + ' preserves tasks, last good hash/date and records failure')
        check(all(secret not in result['error'] + after['last_error'] for secret in
                  ('qa-private-upstream', 'qa-readonly-token', 'qa-cf-secret')),
              label + ' error contains no upstream credentials or body')
    route({})
    before = connection()
    result = sync()
    check(not result['ok'] and fetched() == ['docs/roadmap.md', 'ROADMAP.md']
          and all(path in result['error'] for path in ('docs/roadmap.md', 'ROADMAP.md')),
          'two missing paths produce actionable error with both candidates')
    check(tasks() == good and connection()['last_hash'] == before['last_hash']
          and connection()['last_synced_at'] == before['last_synced_at'],
          'missing files preserve imported history and last successful metadata')

    custom = 'Documenti/attività.md'
    before = connection()
    save(custom)
    changed = connection()
    check(changed['roadmap_path'] == custom and changed['last_hash'] is None
          and changed['last_error'] is None and changed['last_checked_at'] is None
          and changed['last_synced_at'] == before['last_synced_at'] and tasks() == good,
          'path change preserves task/link identity and last success while resetting stale check/hash/error')
    route({custom: (200, doc), 'docs/roadmap.md': (200, root), 'ROADMAP.md': (200, root)})
    check(sync()['ok'] and fetched() == [custom], 'custom path is exact and never probes automatic candidates')
    check('Documenti/attivit%C3%A0.md' in FakeGitea.requests[0]
          and urllib.parse.parse_qs(urllib.parse.urlparse(FakeGitea.requests[0]).query).get('ref') == ['feature/roadmap'],
          'custom Unicode/case and branch are encoded independently')
    good = tasks()
    route({'docs/roadmap.md': (200, root), 'ROADMAP.md': (200, root)})
    check(not sync()['ok'] and fetched() == [custom] and tasks() == good,
          'custom 404 does not discover other paths or mutate tasks')
    save('roadmap.md')
    route({'roadmap.md': (200, doc), 'docs/roadmap.md': (200, root)})
    check(sync()['ok'] and fetched() == ['roadmap.md'], 'existing lowercase root custom paths retain legacy behavior')
    for key, val in [('owner', 'another'), ('repo', 'another'), ('branch', 'another')]:
        before = connection()
        result = php('roadmap_save_connection($input[0],$input[1]);return true;',
                     [pid, {**source, 'roadmap_path': '', key: val}])
        check(not result['ok'] and connection() == before and tasks() == good,
              'changing ' + key + ' remains blocked with imported links')
    save('')
    route({'docs/roadmap.md': (200, block()), 'ROADMAP.md': (200, root)})
    result = sync()
    check(result['ok'] and result['result']['missing'] == 1 and fetched() == ['docs/roadmap.md']
          and int(sql('SELECT is_missing FROM roadmap_task_links')[0]['is_missing']) == 1,
          'valid empty docs block marks task missing without root fallback or deletion')
    route({'docs/roadmap.md': (200, doc)})
    sync()
    check(int(sql('SELECT task_id FROM roadmap_task_links')[0]['task_id']) == original_id
          and len(sql('SELECT * FROM tasks')) == 1,
          'auto/custom/legacy/auto transitions retain one task with stable ID')

    for fields, label in [({'roadmap_mode': 'unexpected', 'roadmap_path': custom}, 'unknown mode'),
                          ({'roadmap_mode[]': 'auto'}, 'array mode'),
                          ({'roadmap_mode': 'custom', 'roadmap_path': ''}, 'empty custom path'),
                          ({'roadmap_mode': 'custom', 'roadmap_path': '../roadmap.md'}, 'unsafe custom path'),
                          ({'roadmap_mode': 'auto', 'csrf': 'invalid'}, 'invalid CSRF')]:
        before, count = connection(), len(FakeGitea.requests)
        post('save_repository', id=pid, **source, **fields)
        check(connection() == before and len(FakeGitea.requests) == count,
              'save action rejects ' + label + ' without database writes or network')
    post('save_repository', id=pid, **source, roadmap_mode='custom', roadmap_path=custom)
    check(connection()['roadmap_path'] == custom, 'POST custom mode stores selected path with existing links')
    post('save_repository', id=pid, **source, roadmap_mode='auto', roadmap_path='ignored.md')
    check(connection()['roadmap_path'] == '', 'POST auto mode ignores stale custom field and stores automatic sentinel')
    post('save_repository', id=pid, **source, roadmap_path='roadmap.md')
    check(connection()['roadmap_path'] == 'roadmap.md', 'legacy POST without mode retains explicit path')
    post('save_repository', id=pid, **source, roadmap_path='')
    check(connection()['roadmap_path'] == '', 'legacy POST without path or mode selects automatic discovery')
    from playwright.sync_api import sync_playwright, expect
    artifacts = pathlib.Path('/tmp/preventivi-qa-artifacts/roadmap-paths')
    artifacts.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(locale='it-IT')
        browser_cookies = [{'name': cookie.name, 'value': cookie.value,
                            'url': base + '/', 'httpOnly': True} for cookie in cookies]
        context.add_cookies(browser_cookies)
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        for width in (390, 1440):
            page.set_viewport_size({'width': width, 'height': 1000})
            page.goto(base + '/index.php?page=projects')
            new_card = page.locator('#project-' + str(new_pid))
            if new_card.get_attribute('open') is None:
                new_card.locator(':scope > .project-summary').click()
            new_card.locator('.repository-settings > summary').click()
            new_picker = new_card.locator('[data-roadmap-path-picker]')
            new_picker.locator('[data-roadmap-path-toggle]').click()
            check(new_picker.locator('[name="roadmap_mode"][value="auto"]').is_checked()
                  and new_picker.locator('[name="roadmap_path"]').is_disabled()
                  and new_picker.locator('[name="roadmap_path"]').input_value() == '',
                  'new project defaults to automatic empty path at %dpx' % width)
            card = page.locator('#project-' + str(pid))
            if card.get_attribute('open') is None:
                card.locator(':scope > .project-summary').click()
            card.locator('.repository-settings > summary').click()
            picker = card.locator('[data-roadmap-path-picker]')
            before, requests_before = connection(), list(fetched())
            picker.locator('[data-roadmap-path-toggle]').click()
            expect(picker.locator('[data-roadmap-path-summary]')).to_have_text('Automatico: docs/roadmap.md → ROADMAP.md')
            picker.locator('[name="roadmap_mode"][value="custom"]').check()
            field = picker.get_by_label('Percorso roadmap', exact=True)
            expect(field).to_be_visible()
            expect(field).to_be_enabled()
            check(field.evaluate('(input) => input.required && !input.checkValidity()'),
                  'custom mode requires a nonempty path at %dpx' % width)
            check(connection() == before and fetched() == requests_before,
                  'opening path icon and changing mode never writes or fetches roadmap at %dpx' % width)
            field.fill(custom)
            expect(picker.locator('[data-roadmap-path-summary]')).to_have_text(custom)
            check(page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'),
                  'expanded path picker fits viewport at %dpx' % width)
            page.screenshot(path=str(artifacts / ('projects-%d.png' % width)), full_page=True)
            with page.expect_navigation():
                card.get_by_role('button', name='Salva collegamento Git', exact=True).click()
            check(connection()['roadmap_path'] == custom,
                  'browser saves custom path with imported links at %dpx' % width)
            card = page.locator('#project-' + str(pid))
            if card.get_attribute('open') is None:
                card.locator(':scope > .project-summary').click()
            card.locator('.repository-settings > summary').click()
            picker = card.locator('[data-roadmap-path-picker]')
            expect(picker.locator('[data-roadmap-path-summary]')).to_have_text(custom)
            picker.locator('[data-roadmap-path-toggle]').click()
            expect(picker.get_by_label('Percorso roadmap', exact=True)).to_have_value(custom)
            check(picker.locator('[name="roadmap_mode"][value="custom"]').is_checked(),
                  'existing explicit path remains custom on reload at %dpx' % width)
            picker.locator('[name="roadmap_mode"][value="auto"]').check()
            field = picker.get_by_label('Percorso roadmap', exact=True)
            check(field.is_disabled() and field.is_hidden() and not field.evaluate('(input) => input.required'),
                  'returning to auto hides/disables custom field and removes required at %dpx' % width)
            with page.expect_navigation():
                card.get_by_role('button', name='Salva collegamento Git', exact=True).click()
            check(connection()['roadmap_path'] == '' and len(sql('SELECT * FROM tasks')) == 1
                  and int(sql('SELECT task_id FROM roadmap_task_links')[0]['task_id']) == original_id,
                  'browser saves automatic sentinel without losing imported tasks at %dpx' % width)
        check(not errors, 'path picker produces no JavaScript errors')
        context.close()

        nojs = browser.new_context(locale='it-IT', java_script_enabled=False,
                                   viewport={'width': 390, 'height': 1000})
        nojs.add_cookies(browser_cookies)
        page = nojs.new_page()
        page.goto(base + '/index.php?page=projects')
        card = page.locator('#project-' + str(pid))
        if card.get_attribute('open') is None:
            card.locator(':scope > .project-summary').click()
        card.locator('.repository-settings > summary').click()
        picker = card.locator('[data-roadmap-path-picker]')
        picker.locator('[data-roadmap-path-toggle]').click()
        picker.locator('[name="roadmap_mode"][value="custom"]').check()
        field = picker.get_by_label('Percorso roadmap', exact=True)
        check(field.is_visible() and field.is_enabled(), 'native details/radios expose editable custom path without JavaScript')
        field.fill(custom)
        with page.expect_navigation():
            card.get_by_role('button', name='Salva collegamento Git', exact=True).click()
        check(connection()['roadmap_path'] == custom, 'custom path saves without JavaScript')
        card = page.locator('#project-' + str(pid))
        if card.get_attribute('open') is None:
            card.locator(':scope > .project-summary').click()
        card.locator('.repository-settings > summary').click()
        picker = card.locator('[data-roadmap-path-picker]')
        picker.locator('[data-roadmap-path-toggle]').click()
        picker.locator('[name="roadmap_mode"][value="auto"]').check()
        with page.expect_navigation():
            card.get_by_role('button', name='Salva collegamento Git', exact=True).click()
        check(connection()['roadmap_path'] == '', 'automatic mode ignores stale path without JavaScript')
        nojs.close()
        browser.close()
    print('%d roadmap path checks passed; all changes were disposable.' % passed, flush=True)
finally:
    config_path.write_bytes(original_config)
    config_data_path.unlink(missing_ok=True)
    mock.shutdown()
    mock.server_close()
