#!/usr/bin/env python3
"""Manual Git synchronization via real POST/CSRF and browser, disposable app only.
No production config, real repositories, cron or CLI synchronization is used.
"""
import base64
import hashlib
import http.cookiejar
import http.server
import json
import os
import pathlib
import re
import subprocess
import threading
import time
import urllib.parse
import urllib.request

base = os.environ.get('PREVENTIVI_TEST_BASE_URL', '').rstrip('/')
app = pathlib.Path(os.environ.get('PREVENTIVI_TEST_APP_DIR', '/nonexistent')).resolve()
if (os.environ.get('PREVENTIVI_TEST_DISPOSABLE') != '1' or not base
        or not app.is_dir() or not app.is_relative_to(pathlib.Path('/tmp'))):
    raise SystemExit('Use python3 tests/run-isolated.py manual_roadmap_sync.py; disposable app required.')
passed = 0
secrets = ('qa-readonly-token', 'qa-cf-secret', 'qa-cf-id', 'upstream-private-error')


def check(condition, message):
    global passed
    if not condition:
        raise AssertionError(message)
    passed += 1
    print('PASS', message, flush=True)


def php(code, data=None):
    encoded = base64.b64encode(json.dumps(data).encode()).decode()
    source = """define('STUDIO_APP',true); $_SERVER['SCRIPT_NAME']='/index.php';
require getenv('PREVENTIVI_TEST_APP_DIR').'/app/bootstrap.php';
$input=json_decode(base64_decode($argv[1]),true,512,JSON_THROW_ON_ERROR);
$result=(function() use ($input) { %s })(); echo json_encode($result,JSON_THROW_ON_ERROR);""" % code
    result = subprocess.run(['php', '-r', source, encoded], text=True, capture_output=True,
                            env=os.environ, timeout=20)
    if result.returncode:
        raise AssertionError('Disposable PHP fixture failed, exit %d' % result.returncode)
    return json.loads(result.stdout)


def sql(query, args=None):
    return php('$s=db()->prepare($input[0]);$s->execute($input[1]);return $s->fetchAll();', [query, args or []])


def snapshot():
    return {table: sql('SELECT * FROM ' + table + ' ORDER BY 1') for table in
            ('projects', 'tasks', 'project_repositories', 'roadmap_task_links')}


def task_snapshot():
    return [sql('SELECT * FROM tasks ORDER BY id'), sql('SELECT * FROM roadmap_task_links ORDER BY task_id')]


def block(*lines):
    return '# Roadmap\n<!-- preventivi:tasks:start -->\n' + '\n'.join(lines) + '\n<!-- preventivi:tasks:end -->\n'


class FakeGitea(http.server.BaseHTTPRequestHandler):
    state = {'mode': 'ok', 'requests': [], 'content': '', 'delay': 0}

    def log_message(self, *_):
        pass

    def do_GET(self):
        self.state['requests'].append((self.path, dict(self.headers)))
        time.sleep(self.state['delay'])
        mode = self.state['mode']
        status = 200
        if mode == 'unauthorized':
            status, payload = 401, b'{"message":"qa-readonly-token qa-cf-secret upstream-private-error"}'
        elif mode == 'html':
            payload = b'<html><script>alert("qa-cf-secret")</script>upstream-private-error</html>'
        elif mode == 'bad_json':
            payload = b'{invalid-json qa-cf-secret upstream-private-error'
        else:
            content = self.state['content'].encode()
            payload = json.dumps({'type': 'file', 'encoding': 'base64',
                                  'content': base64.b64encode(content).decode(),
                                  'sha': hashlib.sha1(content).hexdigest()}).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'text/html' if mode == 'html' else 'application/json')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


mock = http.server.ThreadingHTTPServer(('127.0.0.1', 0), FakeGitea)
threading.Thread(target=mock.serve_forever, daemon=True).start()
config_path = app / 'config/local.php'
config_data_path = app / 'config/manual-sync-fixture.json'
original_config = config_path.read_bytes()
cookies = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cookies))


def get(page='projects', client=None):
    return (client or opener).open(base + '/index.php?' + urllib.parse.urlencode({'page': page})).read().decode()


def csrf(client=None):
    return re.search(r'name="csrf" value="([^"]+)"', get('dashboard', client)).group(1)


def post(action, client=None, **fields):
    client = client or opener
    if 'csrf' not in fields and 'csrf[]' not in fields:
        fields['csrf'] = csrf(client)
    response = client.open(base + '/index.php', urllib.parse.urlencode({'action': action, **fields}).encode())
    return response.geturl(), response.read().decode()


def write_config(conf):
    # Runtime JSON avoids stale PHP opcode-cache entries when testing config changes.
    config_data_path.write_text(json.dumps(conf))
    if not getattr(write_config, 'installed', False):
        config_path.write_text("<?php return json_decode(file_get_contents(__DIR__.'/manual-sync-fixture.json'),true);")
        write_config.installed = True


try:
    conf = php('return config();')
    conf['gitea'] = {'base_url': 'http://127.0.0.1:%d' % mock.server_port,
                     'token': 'qa-readonly-token', 'cf_access_client_id': 'qa-cf-id',
                     'cf_access_client_secret': 'qa-cf-secret', 'allow_private_ips': True,
                     'timeout': 3, 'connect_timeout': 1}
    write_config(conf)
    post('setup_admin', name='Manual sync QA', email='manual-sync@example.test', password='manual-sync-password-123')
    sql("INSERT INTO projects(name,description) VALUES('Manual Git QA',''),('No Git QA','')")
    projects = {row['name']: int(row['id']) for row in sql('SELECT id,name FROM projects')}
    pid, unlinked_id = projects['Manual Git QA'], projects['No Git QA']
    sql("INSERT INTO tasks(project_id,title,status,is_done) VALUES(?, 'Manual preserved', 'todo', 0)", [pid])
    manual_id = int(sql('SELECT MAX(id) id FROM tasks')[0]['id'])
    connection = {'owner': 'owner', 'repo': 'project', 'branch': 'main', 'roadmap_path': 'roadmap.md', 'enabled': '1'}
    php('roadmap_save_connection($input[0],$input[1]);return true;', [pid, connection])
    initial = block('- [ ] T01 | Prima attività | todo', '- [ ] T02 | Lavoro attuale | in_progress',
                    '- [x] T03 | Attività terminata | completed')
    FakeGitea.state['content'] = initial
    anonymous = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    before, request_count = snapshot(), len(FakeGitea.state['requests'])
    url, html = post('sync_repository', client=anonymous, id=pid)
    check('page=login' in url and snapshot() == before and len(FakeGitea.state['requests']) == request_count,
          'anonymous synchronization requires login without fetching or mutation')

    for fields, label in [({'csrf': 'expired'}, 'expired CSRF'), ({'csrf[]': 'array', 'csrf': ''}, 'malformed CSRF'),
                          ({'id': 'abc'}, 'noninteger project'), ({'id': '-1'}, 'negative project'),
                          ({'id': '0'}, 'zero project'), ({'id': '999999'}, 'unknown project'),
                          ({'id[]': str(pid), 'id': ''}, 'array project'), ({'id': unlinked_id}, 'unlinked project')]:
        # Real array-shaped input must omit the scalar id/csrf field.
        payload = {'id': pid, **fields}
        if 'id[]' in payload:
            del payload['id']
        if 'csrf[]' in payload:
            del payload['csrf']
            payload['csrf[]'] = csrf()
        count = len(FakeGitea.state['requests'])
        before = snapshot()
        _, html = post('sync_repository', **payload)
        check(snapshot() == before and len(FakeGitea.state['requests']) == count,
              label + ' rejects before fetching or mutation')
        check(all(secret not in html for secret in secrets), label + ' response exposes no service credentials')

    before, count = snapshot(), len(FakeGitea.state['requests'])
    opener.open(base + '/index.php?' + urllib.parse.urlencode({'page': 'projects', 'action': 'sync_repository',
                                                               'id': pid, 'csrf': csrf()})).read()
    check(snapshot() == before and len(FakeGitea.state['requests']) == count,
          'GET with synchronization parameters is read-only')

    count = len(FakeGitea.state['requests'])
    url, html = post('sync_repository', id=pid)
    check(url.endswith('page=projects#project-' + str(pid)), 'successful POST redirects to associated project card')
    check(len(FakeGitea.state['requests']) == count + 1, 'POST fetches roadmap once; redirect GET never fetches')
    check('3 nuovi, 0 aggiornati, 0 assenti, 0 invariati' in html, 'success flash reports exact first-import counts')
    imported = sql('SELECT t.*,l.external_id FROM tasks t JOIN roadmap_task_links l ON l.task_id=t.id ORDER BY l.position')
    check([(row['status'], int(row['is_done'])) for row in imported] ==
          [('todo', 0), ('in_progress', 0), ('completed', 1)], 'manual POST imports all states and compatible completion flag')
    ids = {row['external_id']: int(row['id']) for row in imported}
    check(len(sql('SELECT * FROM tasks')) == 4, 'manual task preserved alongside imported tasks')
    metadata = sql('SELECT * FROM project_repositories WHERE project_id=?', [pid])[0]
    check(bool(metadata['last_checked_at'] and metadata['last_synced_at']) and metadata['last_error'] is None,
          'successful POST records check/import dates and clears error')
    _, html = post('sync_repository', id=pid)
    check(len(sql('SELECT * FROM tasks')) == 4 and '0 nuovi, 0 aggiornati, 0 assenti, 3 invariati' in html,
          'repeated manual POST is idempotent with unchanged count')
    count, before = len(FakeGitea.state['requests']), snapshot()
    get()
    get()
    check(snapshot() == before and len(FakeGitea.state['requests']) == count,
          'refresh and revisiting projects never repeat synchronization')

    changed = block('- [x] T01 | Prima attività conclusa | completed', '- [ ] T02 | Lavoro attuale | in_progress',
                    '- [x] T04 | Nuovo completamento | completed')
    FakeGitea.state['content'] = changed
    _, html = post('sync_repository', id=pid)
    check('1 nuovi, 1 aggiornati, 1 assenti, 1 invariati' in html, 'changed roadmap flash reports exact create/update/missing/unchanged counts')
    renamed = sql('SELECT title,status FROM tasks WHERE id=?', [ids['T01']])[0]
    check(renamed == {'title': 'Prima attività conclusa', 'status': 'completed'}, 'rename and status update preserve stable task identity')
    missing = sql('SELECT is_missing FROM roadmap_task_links WHERE task_id=?', [ids['T03']])[0]
    check(int(missing['is_missing']) == 1 and len(sql('SELECT * FROM tasks WHERE id=?', [ids['T03']])) == 1,
          'missing imported task is retained and flagged')
    check(sql('SELECT title,status,is_done FROM tasks WHERE id=?', [manual_id])[0] ==
          {'title': 'Manual preserved', 'status': 'todo', 'is_done': 0}, 'manual task remains independent after changed roadmap')
    check(all(secret not in html for secret in secrets), 'success response contains no credentials')

    good = task_snapshot()
    for mode in ('unauthorized', 'html', 'bad_json', 'invalid_roadmap'):
        FakeGitea.state['mode'] = mode
        FakeGitea.state['content'] = block('- [x] T01 | Invalid state | todo') if mode == 'invalid_roadmap' else changed
        _, html = post('sync_repository', id=pid)
        metadata = sql('SELECT last_hash,last_synced_at,last_checked_at,last_error FROM project_repositories WHERE project_id=?', [pid])[0]
        check(task_snapshot() == good and bool(metadata['last_error']) and bool(metadata['last_checked_at']),
              mode + ' preserves last good tasks and records failure')
        check(all(secret not in html + metadata['last_error'] for secret in secrets)
              and '<script>alert(' not in html, mode + ' uses sanitized flash and stored error')
        check('Sincronizzazione Git completata:' not in html and 'ultima importazione riuscita' in html,
              mode + ' displays failed synchronization without success flash')
    FakeGitea.state.update(mode='ok', content=changed)
    post('sync_repository', id=pid)
    check(sql('SELECT last_error FROM project_repositories WHERE project_id=?', [pid])[0]['last_error'] is None,
          'later successful manual sync clears previous failure')

    php('roadmap_save_connection($input[0],$input[1]);return true;', [pid, {**connection, 'enabled': '0'}])
    before, count = snapshot(), len(FakeGitea.state['requests'])
    _, html = post('sync_repository', id=pid)
    check(snapshot() == before and len(FakeGitea.state['requests']) == count,
          'forged POST to paused source rejects without fetch or metadata changes')
    php('roadmap_save_connection($input[0],$input[1]);return true;', [pid, connection])

    conf_without_gitea = {key: val for key, val in conf.items() if key != 'gitea'}
    write_config(conf_without_gitea)
    before, count = task_snapshot(), len(FakeGitea.state['requests'])
    _, html = post('sync_repository', id=pid)
    check(task_snapshot() == before, 'missing server config preserves imported tasks')
    check(len(FakeGitea.state['requests']) == count, 'missing server config does not fetch repository')
    check('Sincronizzazione Git completata:' not in html, 'missing server config does not report success')
    check(all(secret not in html for secret in secrets), 'missing-config response exposes no credentials')
    write_config(conf)
    post('sync_repository', id=pid)

    holder_code = """define('STUDIO_APP',true);require getenv('PREVENTIVI_TEST_APP_DIR').'/app/bootstrap.php';
roadmap_with_lock((int)$argv[1],function(){echo "locked\\n";flush();usleep(8000000);});"""
    holder = subprocess.Popen(['php', '-r', holder_code, str(pid)], stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True, env=os.environ)
    try:
        check(holder.stdout.readline().strip() == 'locked', 'concurrent import fixture holds project lock')
        before, count = snapshot(), len(FakeGitea.state['requests'])
        _, html = post('sync_repository', id=pid)
        check(snapshot() == before and len(FakeGitea.state['requests']) == count,
              'concurrent manual POST fails before fetch and preserves all project data')
        check('Sincronizzazione Git completata:' not in html and all(secret not in html for secret in secrets),
              'concurrent rejection displays safe error without success flash')
    finally:
        holder.terminate()
        holder.communicate(timeout=5)

    # Explicit removal of absent imports must survive later sync and protect other tasks.
    before, count = snapshot(), len(FakeGitea.state['requests'])
    missing_html = get()
    check('name="action" value="delete_missing_task"' in missing_html and 'Elimina task assente' in missing_html,
          'missing imports expose explicit CSRF-protected removal controls')
    url, _ = post('delete_missing_task', client=anonymous, id=ids['T03'], project_id=pid)
    check('page=login' in url and snapshot() == before, 'anonymous missing-task removal requires login')
    for fields, label in [({'csrf': 'expired'}, 'expired CSRF'),
                          ({'project_id': unlinked_id}, 'wrong project'),
                          ({'id': ids['T01']}, 'active imported task'),
                          ({'id': manual_id}, 'manual task'),
                          ({'id': 999999}, 'unknown task'),
                          ({'id': '-1'}, 'negative task')]:
        _, html = post('delete_missing_task', **{'id': ids['T03'], 'project_id': pid, **fields})
        check(snapshot() == before, label + ' cannot delete an absent task')
    opener.open(base + '/index.php?' + urllib.parse.urlencode({'page': 'projects', 'action': 'delete_missing_task',
                                                               'id': ids['T03'], 'project_id': pid})).read()
    check(snapshot() == before, 'GET cannot delete an absent task')
    check(len(FakeGitea.state['requests']) == count, 'removal checks never fetch Git')
    # The same advisory lock used by sync prevents deletion during an in-flight import.
    holder = subprocess.Popen(['php', '-r', holder_code, str(pid)], stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True, env=os.environ)
    try:
        check(holder.stdout.readline().strip() == 'locked', 'missing-task removal lock fixture started')
        _, html = post('delete_missing_task', id=ids['T03'], project_id=pid)
        check(snapshot() == before and 'Sincronizzazione già in corso' in html,
              'concurrent sync lock rejects removal without changes')
    finally:
        holder.terminate()
        holder.communicate(timeout=5)
    # A stale form cannot delete a task that has been reactivated since rendering.
    sql('UPDATE roadmap_task_links SET is_missing=0 WHERE task_id=?', [ids['T03']])
    reactivated = snapshot()
    post('delete_missing_task', id=ids['T03'], project_id=pid)
    check(snapshot() == reactivated, 'reactivated import rejects stale deletion')
    sql('UPDATE roadmap_task_links SET is_missing=1 WHERE task_id=?', [ids['T03']])
    _, html = post('delete_missing_task', id=ids['T03'], project_id=pid)
    check(not sql('SELECT id FROM tasks WHERE id=?', [ids['T03']])
          and not sql('SELECT task_id FROM roadmap_task_links WHERE task_id=?', [ids['T03']]),
          'explicit removal deletes only chosen task and cascades its link')
    remaining = snapshot()
    check(remaining['projects'] == before['projects']
          and remaining['project_repositories'] == before['project_repositories']
          and remaining['tasks'] == [r for r in before['tasks'] if int(r['id']) != ids['T03']]
          and remaining['roadmap_task_links'] == [r for r in before['roadmap_task_links'] if int(r['task_id']) != ids['T03']],
          'other projects, tasks and Git configuration are unchanged')
    post('delete_missing_task', id=ids['T03'], project_id=pid)
    check(snapshot() == remaining, 'repeated deletion cannot mutate another task')
    FakeGitea.state['content'] = changed
    post('sync_repository', id=pid)
    check(not sql("SELECT task_id FROM roadmap_task_links WHERE project_id=? AND external_id='T03'", [pid]),
          'later sync does not restore a deleted ID absent from the roadmap')

    FakeGitea.state['content'] = block('- [ ] T01 | <script>alert(1)</script> | todo')
    _, html = post('sync_repository', id=pid)
    check('&lt;script&gt;alert(1)&lt;/script&gt;' in html and '<script>alert(1)</script>' not in html,
          'manual import escapes repository task titles in project view')

    if os.environ.get('PREVENTIVI_TEST_HTTP_ONLY') == '1':
        print('%d HTTP checks passed; browser checks not requested; all database changes were disposable.' % passed, flush=True)
        raise SystemExit(0)

    from playwright.sync_api import sync_playwright, expect
    artifacts = pathlib.Path('/tmp/preventivi-qa-artifacts/manual-roadmap-sync')
    artifacts.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(locale='it-IT')
        context.add_cookies([{'name': cookie.name, 'value': cookie.value, 'url': base + '/', 'httpOnly': True}
                            for cookie in cookies])
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        for width in (390, 1440):
            page.set_viewport_size({'width': width, 'height': 1000})
            FakeGitea.state['content'] = block('- [x] T01 | Attività conclusa | completed',
                                              '- [ ] T02 | Collegamento attuale | in_progress',
                                              '- [ ] T04 | Prossima attività | todo',
                                              '- [ ] UI%d | Verifica schermo | todo' % width)
            sql("UPDATE project_repositories SET last_checked_at='2001-01-01 00:00:00' WHERE project_id=?", [pid])
            page.goto(base + '/index.php?page=projects')
            card = page.locator('#project-' + str(pid))
            if card.get_attribute('open') is None:
                card.locator(':scope > .project-summary').click()
            form = card.locator('[data-repository-sync]')
            button = form.get_by_role('button', name='Sincronizza Git', exact=True)
            expect(button).to_be_visible()
            expect(button).to_be_enabled()
            check(form.evaluate('(element) => element.closest("details").classList.contains("project-card")'),
                  'manual sync button is available in the open project outside settings at %dpx' % width)
            check(page.locator('#project-' + str(unlinked_id)).locator('[data-repository-sync]').count() == 0,
                  'unlinked project has no sync button at %dpx' % width)
            count = len(FakeGitea.state['requests'])
            # Inspect the actual submit event before browser navigation; Playwright's
            # locator assertions otherwise wait until the new document is loaded.
            form.evaluate("""(element) => element.addEventListener('submit', () => {
                const button = element.querySelector('button');
                const repeatBlocked = !element.dispatchEvent(new Event('submit', {bubbles: true, cancelable: true}));
                sessionStorage.setItem('manual-sync-busy', JSON.stringify({
                    disabled: button.disabled, text: button.textContent,
                    busy: element.getAttribute('aria-busy'), repeatBlocked
                }));
            }, {once: true})""")
            FakeGitea.state['delay'] = .3
            with page.expect_navigation():
                button.click(no_wait_after=True)
            FakeGitea.state['delay'] = 0
            busy = page.evaluate('JSON.parse(sessionStorage.getItem("manual-sync-busy"))')
            check(busy == {'disabled': True, 'text': 'Sincronizzazione…', 'busy': 'true', 'repeatBlocked': True},
                  'actual submit exposes loading state and blocks repeat submit at %dpx' % width)
            card = page.locator('#project-' + str(pid))
            expect(card.locator('[data-repository-sync] button')).to_have_text('Sincronizza Git')
            expect(card.locator('[data-repository-sync] button')).to_be_enabled()
            check(len(FakeGitea.state['requests']) == count + 1,
                  'loading state disables repeat submits and performs exactly one fetch at %dpx' % width)
            check(page.url.endswith('#project-' + str(pid)), 'browser returns to synchronized project at %dpx' % width)
            check(card.locator('progress').get_attribute('value') == '1'
                  and card.locator('progress').get_attribute('max') == '5',
                  'page reload updates completion and total excluding missing tasks at %dpx' % width)
            summary = card.locator('.repository-summary')
            expect(card.locator('.project-next')).to_contain_text('Collegamento attuale')
            expect(card.locator('.project-next')).to_contain_text('Prossima attività')
            check('2001-01-01' not in summary.inner_text() and 'Ultimo controllo: mai' not in summary.inner_text(),
                  'page reload updates compact summary and last-check date at %dpx' % width)
            check(page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'),
                  'manual sync layout fits %dpx viewport' % width)
            page.screenshot(path=str(artifacts / ('projects-%d.png' % width)), full_page=True)
            count, before = len(FakeGitea.state['requests']), snapshot()
            page.reload()
            check(snapshot() == before and len(FakeGitea.state['requests']) == count,
                  'browser reload after successful POST is read-only at %dpx' % width)

        php('roadmap_save_connection($input[0],$input[1]);return true;', [pid, {**connection, 'enabled': '0'}])
        page.goto(base + '/index.php?page=projects')
        expect(page.locator('#project-' + str(pid)).get_by_role('button', name='Sincronizza Git', exact=True)).to_be_disabled()
        check(True, 'paused source renders a disabled manual sync button')
        php('roadmap_save_connection($input[0],$input[1]);return true;', [pid, connection])
        write_config(conf_without_gitea)
        page.goto(base + '/index.php?page=projects')
        expect(page.locator('#project-' + str(pid)).get_by_role('button', name='Sincronizza Git', exact=True)).to_be_disabled()
        check(True, 'missing configuration renders a disabled manual sync button')
        check(not errors, 'manual sync interaction produces no JavaScript errors')
        browser.close()
    print('%d manual roadmap checks passed; all database changes were disposable.' % passed, flush=True)
finally:
    config_path.write_bytes(original_config)
    mock.shutdown()
    mock.server_close()
