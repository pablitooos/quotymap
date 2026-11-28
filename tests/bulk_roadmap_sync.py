#!/usr/bin/env python3
"""Bulk-sync JSON endpoint: real HTTP/CSRF, disposable DB/config and local Gitea only."""
import base64
import concurrent.futures
import http.cookiejar
import http.server
import json
import os
import pathlib
import re
import subprocess
import threading
import urllib.error
import urllib.parse
import urllib.request

base = os.environ.get('PREVENTIVI_TEST_BASE_URL', '').rstrip('/')
app = pathlib.Path(os.environ.get('PREVENTIVI_TEST_APP_DIR', '/nonexistent')).resolve()
sessions = pathlib.Path(os.environ.get('PREVENTIVI_TEST_SESSION_DIR', '/nonexistent')).resolve()
if (os.environ.get('PREVENTIVI_TEST_DISPOSABLE') != '1' or not base
        or not app.is_dir() or not app.is_relative_to(pathlib.Path('/tmp'))
        or not sessions.is_dir() or not sessions.is_relative_to(pathlib.Path('/tmp'))):
    raise SystemExit('Use python3 tests/run-isolated.py bulk_roadmap_sync.py; disposable app required.')
passed = 0
secrets = ('qa-readonly-token', 'qa-cf-secret', 'qa-cf-id', 'upstream-private-error')


def check(condition, message):
    global passed
    assert condition, message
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
    state = {'requests': [], 'mode': 'ok', 'content': '', 'entered': threading.Event(), 'resume': threading.Event()}

    def log_message(self, *_):
        pass

    def do_GET(self):
        self.state['requests'].append((self.path, dict(self.headers)))
        mode = self.state['mode']
        if mode == 'slow':
            self.state['entered'].set()
            self.state['resume'].wait(timeout=5)
        status = 200
        if mode in ('unauthorized', 'forbidden', 'server_error'):
            status = {'unauthorized': 401, 'forbidden': 403, 'server_error': 503}[mode]
            payload = b'{"message":"qa-readonly-token qa-cf-secret upstream-private-error"}'
        elif mode == 'html':
            payload = b'<html><script>alert("qa-cf-secret")</script>upstream-private-error</html>'
        elif mode == 'bad_json':
            payload = b'{invalid-json qa-cf-secret upstream-private-error'
        else:
            payload = json.dumps({'type': 'file', 'encoding': 'base64',
                                  'content': base64.b64encode(self.state['content'].encode()).decode()}).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'text/html' if mode == 'html' else 'application/json')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


mock = http.server.ThreadingHTTPServer(('127.0.0.1', 0), FakeGitea)
threading.Thread(target=mock.serve_forever, daemon=True).start()
config_path = app / 'config/local.php'
config_data_path = app / 'config/bulk-sync-fixture.json'
original_config = config_path.read_bytes()
cookies = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cookies))
endpoint = base + '/index.php?page=gitea-sync'


def get(page='dashboard'):
    return opener.open(base + '/index.php?' + urllib.parse.urlencode({'page': page})).read().decode()


def post(action, **fields):
    fields.setdefault('csrf', re.search(r'name="csrf" value="([^"]+)"', get()).group(1))
    return opener.open(base + '/index.php', urllib.parse.urlencode({'action': action, **fields}).encode()).read().decode()


def write_config(conf):
    config_data_path.write_text(json.dumps(conf))
    if not getattr(write_config, 'installed', False):
        config_path.write_text("<?php return json_decode(file_get_contents(__DIR__.'/bulk-sync-fixture.json'),true);")
        write_config.installed = True


def api(fields=None, method='POST', authenticated=True):
    request = urllib.request.Request(endpoint, data=urllib.parse.urlencode(fields or {}).encode() if method == 'POST' else None,
                                     method=method)
    try:
        response = (opener if authenticated else urllib.request.build_opener()).open(request, timeout=15)
    except urllib.error.HTTPError as error:
        response = error
    body = response.read().decode()
    check('application/json' in response.headers.get('Content-Type', '')
          and 'no-store' in response.headers.get('Cache-Control', '') and not response.headers.get('Location'),
          'sync response is private JSON without redirect (%d)' % response.status)
    check(not any(secret in body for secret in secrets) and '<script>' not in body,
          'sync response exposes no remote body, HTML or credentials')
    return response.status, json.loads(body)


def session_flash(value=None, write=False, timeout=5):
    sid = next(cookie.value for cookie in cookies if cookie.name == 'preventivi_session')
    code = """session_name('preventivi_session');session_id(getenv('QA_SESSION_ID'));session_start();
if (getenv('QA_WRITE_FLASH')==='1') $_SESSION['flash']=json_decode(stream_get_contents(STDIN),true);
echo json_encode($_SESSION['flash']??null);session_write_close();"""
    result = subprocess.run(['php', '-d', 'session.save_path=' + str(sessions), '-r', code],
                            input=json.dumps(value), text=True, capture_output=True, timeout=timeout,
                            env={**os.environ, 'QA_SESSION_ID': sid, 'QA_WRITE_FLASH': '1' if write else '0'})
    assert result.returncode == 0, 'Disposable session fixture failed'
    return json.loads(result.stdout)


try:
    conf = php('return config();')
    conf['gitea'] = {'base_url': 'http://127.0.0.1:%d' % mock.server_port,
                     'token': 'qa-readonly-token', 'cf_access_client_id': 'qa-cf-id',
                     'cf_access_client_secret': 'qa-cf-secret', 'allow_private_ips': True}
    write_config(conf)
    post('setup_admin', name='Bulk sync QA', email='bulk-sync@example.test', password='bulk-sync-password-123')
    token = re.search(r'name="csrf" value="([^"]+)"', get()).group(1)
    for name in ('First Git', 'Second Git', 'Disabled Git', 'No Git'):
        sql("INSERT INTO projects(name,description) VALUES(?,'')", [name])
    projects = {row['name']: int(row['id']) for row in sql('SELECT id,name FROM projects')}
    pid, other, disabled, unlinked = (projects[name] for name in ('First Git', 'Second Git', 'Disabled Git', 'No Git'))
    for project_id in (pid, other, disabled):
        php('roadmap_save_connection($input[0],$input[1]);return true;', [project_id,
            {'owner': 'owner', 'repo': 'repo-' + str(project_id), 'branch': 'main',
             'roadmap_path': 'roadmap.md', 'enabled': int(project_id != disabled)}])
    sql("INSERT INTO tasks(project_id,title,status,is_done) VALUES(?,'Manual preserved','todo',0)", [pid])
    manual_id = int(sql('SELECT MAX(id) id FROM tasks')[0]['id'])
    initial = block('- [ ] T01 | Prima attività | todo', '- [ ] T02 | Lavoro attuale | in_progress',
                    '- [x] T03 | Terminata | completed')
    FakeGitea.state['content'] = initial

    invalids = [({'csrf': token, 'id': pid}, 'POST', False, 401),
                ({'csrf': 'expired', 'id': pid}, 'POST', True, 403),
                ({'id': pid}, 'POST', True, 403),
                ({'csrf[]': token, 'id': pid}, 'POST', True, 403),
                ({}, 'GET', True, 405)]
    for bad in ('', '0', '-1', '1.5', '+1', '01', ' 1', '1 ', '1e0', '1 OR 1=1', '99999999999999999999999'):
        invalids.append(({'csrf': token, 'id': bad}, 'POST', True, 400))
    invalids.extend([({'csrf': token}, 'POST', True, 400),
                     ({'csrf': token, 'id[]': pid}, 'POST', True, 400),
                     ({'csrf': token, 'id': '999999'}, 'POST', True, 404),
                     ({'csrf': token, 'id': unlinked}, 'POST', True, 409),
                     ({'csrf': token, 'id': disabled}, 'POST', True, 409)])
    before = snapshot()
    for fields, method, authenticated, expected in invalids:
        count = len(FakeGitea.state['requests'])
        status, body = api(fields, method, authenticated)
        check(status == expected and isinstance(body.get('error'), str)
              and len(FakeGitea.state['requests']) == count,
              'unsafe or unavailable sync rejected before Gitea (HTTP %d)' % expected)
    check(snapshot() == before, 'rejected requests preserve all project data and import metadata')

    marker = {'message': 'Existing flash preserved', 'type': 'success'}
    session_flash(marker, write=True)
    status, body = api({'csrf': token, 'id': pid, 'action': 'save_client', 'name': 'Never inserted'})
    check(status == 200 and body == {'counts': {'created': 3, 'updated': 0, 'missing': 0, 'unchanged': 0}},
          'first project sync reports imported tasks using existing transaction')
    check(sql('SELECT id FROM clients WHERE name=?', ['Never inserted']) == [], 'sync route cannot dispatch other form actions')
    check(session_flash() == marker, 'JSON sync preserves existing flash and does not create its own')
    path, headers = FakeGitea.state['requests'][-1]
    headers = {key.lower(): value for key, value in headers.items()}
    check(path == '/api/v1/repos/owner/repo-%d/contents/roadmap.md?ref=main' % pid
          and headers.get('authorization') == 'token qa-readonly-token'
          and headers.get('cf-access-client-secret') == 'qa-cf-secret',
          'server alone sends credentials to the configured project repository')
    tasks_before = task_snapshot()
    status, body = api({'csrf': token, 'id': pid})
    check(status == 200 and body['counts'] == {'created': 0, 'updated': 0, 'missing': 0, 'unchanged': 3}
          and task_snapshot() == tasks_before, 'repeat sync is idempotent and preserves task IDs')
    FakeGitea.state['content'] = block('- [x] T01 | Prima aggiornata | completed', '- [ ] T04 | Nuova | todo')
    status, body = api({'csrf': token, 'id': pid})
    check(status == 200 and body['counts'] == {'created': 1, 'updated': 1, 'missing': 2, 'unchanged': 0},
          'changed roadmap reports created, updated and missing counters')
    check(sql('SELECT title FROM tasks WHERE id=?', [manual_id]) == [{'title': 'Manual preserved'}],
          'import preserves manual tasks')

    tasks_before = task_snapshot()
    metadata = sql('SELECT last_hash,last_synced_at FROM project_repositories WHERE project_id=?', [pid])
    for mode in ('unauthorized', 'forbidden', 'server_error', 'html', 'bad_json'):
        FakeGitea.state['mode'] = mode
        status, body = api({'csrf': token, 'id': pid})
        check(status == 502 and isinstance(body.get('error'), str) and task_snapshot() == tasks_before
              and sql('SELECT last_hash,last_synced_at FROM project_repositories WHERE project_id=?', [pid]) == metadata,
              'remote %s yields a sanitized 502 and preserves imported tasks/hash' % mode)
    FakeGitea.state['mode'] = 'ok'
    FakeGitea.state['content'] = 'Invalid roadmap without protected block: upstream-private-error'
    status, body = api({'csrf': token, 'id': pid})
    check(status == 502 and task_snapshot() == tasks_before, 'invalid roadmap fails without partial task changes')

    # A failed project must not poison the next independent request in the bulk queue.
    FakeGitea.state['content'] = initial
    status, body = api({'csrf': token, 'id': other})
    check(status == 200 and body['counts']['created'] == 3, 'other project can sync after an earlier project failure')
    without_gitea = {key: value for key, value in conf.items() if key != 'gitea'}
    write_config(without_gitea)
    count = len(FakeGitea.state['requests'])
    tasks_before = task_snapshot()
    status, body = api({'csrf': token, 'id': other})
    check(status == 502 and len(FakeGitea.state['requests']) == count and task_snapshot() == tasks_before,
          'missing server configuration returns safe error without remote access or data loss')
    write_config(conf)

    # Hold the exact same advisory lock through a separate PDO connection.
    lock_code = """define('STUDIO_APP',true);require getenv('PREVENTIVI_TEST_APP_DIR').'/app/bootstrap.php';
roadmap_with_lock((int)$argv[1],function(){echo "locked\\n";flush();fgets(STDIN);});"""
    lock = subprocess.Popen(['php', '-r', lock_code, str(pid)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, text=True, env=os.environ)
    try:
        assert lock.stdout.readline().strip() == 'locked', 'Disposable lock fixture failed'
        count = len(FakeGitea.state['requests'])
        status, body = api({'csrf': token, 'id': pid})
        check(status == 409 and len(FakeGitea.state['requests']) == count and task_snapshot() == tasks_before,
              'concurrent sync honors project advisory lock before remote work')
    finally:
        lock.communicate('\n', timeout=5)

    FakeGitea.state['mode'] = 'slow'
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(api, {'csrf': token, 'id': pid})
        try:
            assert FakeGitea.state['entered'].wait(timeout=5), 'Slow mock was not reached'
            check(session_flash(timeout=1) == marker, 'session lock is released while remote sync is running')
        finally:
            FakeGitea.state['resume'].set()
        status, body = pending.result(timeout=10)
        check(status == 200 and isinstance(body.get('counts'), dict), 'slow remote sync completes after releasing session')
    check(session_flash() == marker, 'all successful and failed syncs leave existing flash intact')
    print('%d bulk sync API checks passed; isolated base path: %s' % (passed, urllib.parse.urlparse(base).path))
finally:
    FakeGitea.state['resume'].set()
    config_path.write_bytes(original_config)
    config_data_path.unlink(missing_ok=True)
    mock.shutdown()
    mock.server_close()
