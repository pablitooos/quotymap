#!/usr/bin/env python3
"""Roadmap integration against run-isolated.py's disposable app and MariaDB only.
Uses a local fake Gitea, never the real config/local.php or a remote repository.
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
    raise SystemExit('Use python3 tests/run-isolated.py roadmap_sync.py; disposable app required.')


passed = 0


def check(condition, message):
    global passed
    if not condition:
        raise AssertionError(message)
    passed += 1
    print('PASS', message, flush=True)


def php(code, data=None):
    encoded = base64.b64encode(json.dumps(data, ensure_ascii=False).encode()).decode()
    source = """define('STUDIO_APP', true); $_SERVER['SCRIPT_NAME']='/index.php';
require getenv('PREVENTIVI_TEST_APP_DIR').'/app/bootstrap.php';
if (!function_exists('roadmap_parse')) require getenv('PREVENTIVI_TEST_APP_DIR').'/app/roadmaps.php';
$input=json_decode(base64_decode($argv[1]),true,512,JSON_THROW_ON_ERROR);
try { $result=(function() use ($input) { %s })(); echo json_encode(['ok'=>true,'result'=>$result],JSON_THROW_ON_ERROR); }
catch(Throwable $e) { echo json_encode(['ok'=>false,'error'=>$e->getMessage(),'class'=>get_class($e)],JSON_THROW_ON_ERROR); }
""" % code
    result = subprocess.run(['php', '-r', source, encoded], text=True, capture_output=True,
                            env=os.environ, timeout=30)
    if result.returncode:
        raise AssertionError('PHP helper failed (see disposable integration setup); exit %d' % result.returncode)
    try:
        return json.loads(result.stdout)
    except ValueError:
        raise AssertionError('PHP helper did not return JSON') from None


def value(code, data=None):
    result = php(code, data)
    if not result['ok']:
        raise AssertionError('PHP operation failed: ' + result['error'])
    return result['result']


def sql(query, args=None):
    return value('$s=db()->prepare($input[0]); $s->execute($input[1]); return $s->fetchAll();', [query, args or []])


def snapshot():
    return [sql('SELECT * FROM tasks ORDER BY id'),
            sql('SELECT * FROM roadmap_task_links ORDER BY task_id'),
            sql('SELECT * FROM project_repositories ORDER BY project_id')]


def block(*lines):
    return '# Project notes ignored\n- [ ] non-task prose\n<!-- preventivi:tasks:start -->\n' + '\n'.join(lines) + '\n<!-- preventivi:tasks:end -->\nLong history ignored.\n'


class FakeGitea(http.server.BaseHTTPRequestHandler):
    state = {'mode': 'ok', 'content': '', 'requests': [], 'redirect': ''}

    def log_message(self, *_):
        pass

    def do_GET(self):
        self.state['requests'].append((self.path, dict(self.headers)))
        mode = self.state['mode']
        if mode == 'redirect':
            self.send_response(302)
            self.send_header('Location', self.state['redirect'])
            self.end_headers()
            return
        if mode == 'unauthorized':
            self.send_response(401)
            self.end_headers()
            return
        if mode == 'bad_json':
            payload = b'{invalid-json'
        else:
            content = self.state['content'].encode()
            payload = json.dumps({'type': 'file', 'encoding': 'base64',
                                  'content': base64.b64encode(content).decode(),
                                  'sha': hashlib.sha1(content).hexdigest()}).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


class RedirectSink(http.server.BaseHTTPRequestHandler):
    calls = []

    def log_message(self, *_):
        pass

    def do_GET(self):
        self.calls.append(dict(self.headers))
        self.send_response(403)
        self.end_headers()


mock = http.server.ThreadingHTTPServer(('127.0.0.1', 0), FakeGitea)
sink = http.server.ThreadingHTTPServer(('127.0.0.1', 0), RedirectSink)
for server in (mock, sink):
    threading.Thread(target=server.serve_forever, daemon=True).start()
config_path = app / 'config/local.php'
original_config = config_path.read_bytes()
try:
    conf = value('return config();')
    conf['gitea'] = {'base_url': 'http://127.0.0.1:%d' % mock.server_port,
                     'token': 'qa-readonly-token', 'cf_access_client_id': 'qa-cf-id',
                     'cf_access_client_secret': 'qa-cf-secret', 'allow_private_ips': True,
                     'timeout': 2, 'connect_timeout': 1}
    encoded_config = base64.b64encode(json.dumps(conf).encode()).decode()
    config_path.write_text("<?php return json_decode(base64_decode('%s'),true);" % encoded_config)

    valid = block('- [ ] T01 | Login breve | todo', '- [ ] T02 | Connessione è pronta | in_progress',
                  '- [x] T03 | Completato | completed', '- [ ] t01 | ID distinto | todo')
    parsed = value('return roadmap_parse($input);', valid)
    check([(r['id'], r['status']) for r in parsed] ==
          [('T01', 'todo'), ('T02', 'in_progress'), ('T03', 'completed'), ('t01', 'todo')],
          'parser recognizes explicit states, UTF-8 and case-sensitive IDs; ignores prose outside block')
    invalid = [
        ('missing markers', '- [ ] T01 | Missing markers | todo'),
        ('duplicate IDs', block('- [ ] T01 | One | todo', '- [ ] T01 | Two | todo')),
        ('inconsistent checkbox', block('- [x] T01 | Wrong | todo')),
        ('inconsistent completed', block('- [ ] T01 | Wrong | completed')),
        ('unknown state', block('- [ ] T01 | Wrong | blocked')),
        ('overlong title', block('- [ ] T01 | ' + 'è' * 121 + ' | todo')),
        ('invalid ID', block('- [ ] bad/id | Wrong | todo')),
        ('ambiguous blocks', valid + valid),
        ('inline markers', valid.replace('<!-- preventivi:tasks:start -->', 'inline <!-- preventivi:tasks:start -->')),
        ('unexpected line', block('A paragraph inside the task block')),
        ('too many tasks', block(*['- [ ] T%d | Title | todo' % n for n in range(1001)])),
    ]
    for label, content in invalid:
        check(not php('return roadmap_parse($input);', content)['ok'], 'parser rejects ' + label)
    check(len(value('return roadmap_parse($input);', block('- [ ] T01 | ' + 'è' * 120 + ' | todo'))) == 1,
          '120-character UTF-8 title accepted')
    check(not php('return roadmap_parse(base64_decode($input));', base64.b64encode(b'\xff').decode())['ok'],
          'parser rejects invalid UTF-8')
    check(not php('return roadmap_parse(str_repeat("a",1048577));')['ok'], 'parser rejects files over 1 MiB')
    check(not php('return roadmap_remote_options($input);', {**conf['gitea'], 'allow_private_ips': False})['ok'],
          'production remote policy rejects private address and unencrypted origin')

    sql("INSERT INTO projects(name,description) VALUES('Roadmap QA','')")
    pid = int(sql('SELECT MAX(id) id FROM projects')[0]['id'])
    sql("INSERT INTO tasks(project_id,title,status,is_done) VALUES(?, 'Manual preserved', 'todo',0)", [pid])
    manual = int(sql('SELECT MAX(id) id FROM tasks')[0]['id'])
    connection = {'owner': 'owner', 'repo': 'project', 'branch': 'feature/roadmap',
                  'roadmap_path': 'docs/attività.md', 'enabled': '1'}
    value('roadmap_save_connection($input[0],$input[1]); return true;', [pid, connection])
    FakeGitea.state['content'] = valid
    first = value('return roadmap_sync($input);', pid)
    check(first['created'] == 4, 'first sync creates four imported tasks')
    rows = sql('SELECT t.*,l.external_id,l.is_missing FROM tasks t JOIN roadmap_task_links l ON l.task_id=t.id ORDER BY l.position')
    check([(r['status'], int(r['is_done'])) for r in rows] ==
          [('todo', 0), ('in_progress', 0), ('completed', 1), ('todo', 0)], 'statuses and compatibility completion flag agree')
    request_path, headers = FakeGitea.state['requests'][-1]
    headers = {key.lower(): val for key, val in headers.items()}
    check('/api/v1/repos/owner/project/contents/docs/attivit%C3%A0.md' in request_path
          and urllib.parse.parse_qs(urllib.parse.urlparse(request_path).query).get('ref') == ['feature/roadmap'],
          'Gitea contents API encodes file path and branch')
    check(headers.get('authorization') == 'token qa-readonly-token'
          and headers.get('cf-access-client-id') == 'qa-cf-id'
          and headers.get('cf-access-client-secret') == 'qa-cf-secret', 'Gitea and Cloudflare service credentials sent')
    original_ids = {r['external_id']: int(r['id']) for r in rows}
    value('return roadmap_sync($input);', pid)
    check(len(sql('SELECT * FROM tasks')) == 5, 'repeated sync does not duplicate imported or manual tasks')

    FakeGitea.state['content'] = block('- [x] T01 | Nome aggiornato | completed',
                                      '- [ ] T02 | Connessione è pronta | in_progress',
                                      '- [ ] t01 | ID distinto | todo')
    value('return roadmap_sync($input);', pid)
    changed = sql("SELECT t.*,l.is_missing FROM tasks t JOIN roadmap_task_links l ON l.task_id=t.id WHERE l.external_id='T01'")[0]
    missing = sql("SELECT t.*,l.is_missing FROM tasks t JOIN roadmap_task_links l ON l.task_id=t.id WHERE l.external_id='T03'")[0]
    check(int(changed['id']) == original_ids['T01'] and changed['title'] == 'Nome aggiornato'
          and changed['status'] == 'completed', 'stable ID preserves task identity on rename and status change')
    check(int(missing['id']) == original_ids['T03'] and int(missing['is_missing']) == 1,
          'removed task retained and marked missing')
    FakeGitea.state['content'] = valid
    value('return roadmap_sync($input);', pid)
    restored = sql("SELECT task_id,is_missing FROM roadmap_task_links WHERE external_id='T03'")[0]
    check(int(restored['task_id']) == original_ids['T03'] and int(restored['is_missing']) == 0,
          'returning task restored with original identity')

    good_tasks = snapshot()[:2]
    FakeGitea.state['content'] = block('- [x] T01 | Would replace | completed', '- [ ] T01 | Duplicate | todo')
    php('return roadmap_sync($input);', pid)
    check(snapshot()[:2] == good_tasks and bool(sql('SELECT last_error FROM project_repositories')[0]['last_error']),
          'invalid entire roadmap preserves last good tasks and records error')
    FakeGitea.state['mode'] = 'unauthorized'
    php('return roadmap_sync($input);', pid)
    check(snapshot()[:2] == good_tasks and bool(sql('SELECT last_error FROM project_repositories')[0]['last_error']),
          'Gitea authorization failure preserves last good tasks')
    FakeGitea.state['mode'] = 'redirect'
    FakeGitea.state['redirect'] = 'http://127.0.0.1:%d/leak' % sink.server_port
    php('return roadmap_sync($input);', pid)
    check(not RedirectSink.calls and snapshot()[:2] == good_tasks,
          'redirects rejected without forwarding service credentials')
    FakeGitea.state['mode'] = 'ok'
    FakeGitea.state['content'] = valid
    value('return roadmap_sync($input);', pid)
    before_dry = snapshot()
    FakeGitea.state['content'] = block('- [x] T90 | Dry run only | completed')
    dry = value('return roadmap_sync($input,true);', pid)
    check(dry['created'] == 1 and snapshot() == before_dry, 'dry-run previews changes without writing tasks or metadata')
    FakeGitea.state['mode'] = 'bad_json'
    php('return roadmap_sync($input,true);', pid)
    check(snapshot() == before_dry, 'failed dry-run does not write error metadata')
    FakeGitea.state['mode'] = 'ok'
    FakeGitea.state['content'] = valid

    value('roadmap_save_connection($input[0],$input[1]); return true;', [pid, {**connection, 'enabled': '0'}])
    request_count = len(FakeGitea.state['requests'])
    paused_state = snapshot()
    php('return roadmap_sync($input);', pid)
    check(len(FakeGitea.state['requests']) == request_count and snapshot() == paused_state, 'disabled connection skips fetch and all mutations')
    value('roadmap_save_connection($input[0],$input[1]); return true;', [pid, connection])
    check(not php('roadmap_save_connection($input[0],$input[1]); return true;',
                  [pid, {**connection, 'repo': 'different'}])['ok'], 'source cannot change while imported task links exist')

    lock_code = """define('STUDIO_APP',true); require getenv('PREVENTIVI_TEST_APP_DIR').'/app/bootstrap.php';
roadmap_with_lock((int)$argv[1],function(){echo "locked\\n";flush();usleep(4000000);});"""
    holder = subprocess.Popen(['php', '-r', lock_code, str(pid)], stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True, env=os.environ)
    try:
        check(holder.stdout.readline().strip() == 'locked', 'concurrency fixture owns project synchronization lock')
        locked_snapshot = snapshot()
        for operation in ('return roadmap_sync($input[0]);',
                          'roadmap_save_connection($input[0],$input[1]); return true;',
                          'roadmap_disconnect($input[0]); return true;'):
            check(not php(operation, [pid, connection])['ok'] and snapshot() == locked_snapshot,
                  'concurrent ' + operation.split('roadmap_')[1].split('(')[0] + ' rejects safely while project locked')
    finally:
        holder.terminate()
        holder.communicate(timeout=5)

    # A task exists inside the import transaction before its Git link does.
    # Manual mutation must wait for that commit and re-check the committed link.
    writer_code = """define('STUDIO_APP',true); require getenv('PREVENTIVI_TEST_APP_DIR').'/app/bootstrap.php';
$pdo=db(); $pdo->beginTransaction();
$s=$pdo->prepare("INSERT INTO tasks(project_id,title,status,is_done) VALUES(?, 'Race imported', 'todo', 0)");
$s->execute([(int)$argv[1]]); $id=(int)$pdo->lastInsertId(); echo $id."\\n";flush();
usleep(1200000);
$s=$pdo->prepare("INSERT INTO roadmap_task_links(task_id,project_id,external_id,position,is_missing) VALUES(?,?,'RACE',999,0)");
$s->execute([$id,(int)$argv[1]]); $pdo->commit(); echo "committed\\n";"""
    writer = subprocess.Popen(['php', '-r', writer_code, str(pid)], stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True, env=os.environ)
    try:
        race_id = int(writer.stdout.readline().strip())
        started = time.monotonic()
        mutation = value("""$called=false; $blocked=false;
try { roadmap_manual_task_action($input, function($id) use (&$called) {
    $called=true; $s=db()->prepare("UPDATE tasks SET title='Forged race mutation',status='completed',is_done=1 WHERE id=?"); $s->execute([$id]);
}); } catch(InvalidArgumentException $e) { $blocked=true; }
return ['called'=>$called,'blocked'=>$blocked];""", race_id)
        elapsed = time.monotonic() - started
        output, errors = writer.communicate(timeout=5)
        check(writer.returncode == 0 and output.strip() == 'committed', 'concurrent import fixture commits task and Git link')
        check(elapsed >= .7 and mutation == {'called': False, 'blocked': True},
              'manual mutation waits for in-flight import and rejects without invoking callback')
        race = sql('SELECT t.title,t.status,t.is_done,l.external_id FROM tasks t JOIN roadmap_task_links l ON l.task_id=t.id WHERE t.id=?', [race_id])
        check(len(race) == 1 and race[0]['title'] == 'Race imported' and race[0]['status'] == 'todo'
              and int(race[0]['is_done']) == 0 and race[0]['external_id'] == 'RACE',
              'concurrent imported task and link remain intact after rejected mutation')
        sql('DELETE FROM tasks WHERE id=?', [race_id])
    finally:
        if writer.poll() is None:
            writer.terminate()
            writer.communicate(timeout=5)

    # Exercise the actual POST handlers with a real authenticated CSRF session.
    cookies = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cookies))
    def get(page='dashboard'):
        return opener.open(base + '/index.php?' + urllib.parse.urlencode({'page': page})).read().decode()
    def post(action, **fields):
        fields.setdefault('csrf', re.search(r'name="csrf" value="([^"]+)"', get()).group(1))
        return opener.open(base + '/index.php', urllib.parse.urlencode({'action': action, **fields}).encode()).read().decode()
    post('setup_admin', name='Roadmap QA', email='roadmap@example.test', password='roadmap-test-password-123')
    imported = original_ids['T01']
    before_forgery = snapshot()[:2]
    for action, fields in [('toggle_task', {}), ('update_task_status', {'status': 'completed'}), ('delete_task', {})]:
        post(action, id=imported, **fields)
        check(snapshot()[:2] == before_forgery, 'forged imported task ' + action + ' rejected')
    post('save_repository', id=pid, csrf='invalid', **{**connection, 'enabled': '0'})
    check(int(sql('SELECT enabled FROM project_repositories')[0]['enabled']) == 1, 'repository actions enforce CSRF')
    post('update_task_status', id=manual, status='in_progress')
    check(sql('SELECT status FROM tasks WHERE id=?', [manual])[0]['status'] == 'in_progress', 'manual tasks remain editable')
    FakeGitea.state['content'] = block('- [ ] T01 | <script>alert(1)</script>' + 'A' * 95 + ' | todo')
    value('return roadmap_sync($input);', pid)
    html = get('projects')
    check('&lt;script&gt;alert(1)&lt;/script&gt;' in html and '<script>alert(1)</script>' not in html,
          'imported task titles escaped in project view')

    from playwright.sync_api import sync_playwright, expect
    artifacts = pathlib.Path('/tmp/preventivi-qa-artifacts/roadmaps')
    artifacts.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(locale='it-IT')
        context.add_cookies([{'name': cookie.name, 'value': cookie.value,
                             'url': base + '/', 'httpOnly': True} for cookie in cookies])
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        for width in (390, 1440):
            page.set_viewport_size({'width': width, 'height': 1000})
            page.goto(base + '/index.php?page=projects')
            card = page.locator('#project-' + str(pid))
            if card.get_attribute('open') is None:
                card.locator(':scope > .project-summary').click()
            card.locator('.repository-settings > summary').click()
            expect(card.get_by_label('Repository', exact=True)).to_have_value('project')
            expect(card.get_by_label('Proprietario / organizzazione')).to_have_value('owner')
            expect(card.get_by_label('Percorso roadmap')).to_have_value('docs/attività.md')
            check(card.locator('progress').get_attribute('max') == '2',
                  'missing imported tasks excluded from project progress at %dpx' % width)
            if card.get_attribute('open') is None:
                card.locator(':scope > .project-summary').click()
            card.locator('.project-tasks > summary').click()
            check(card.locator('.task-editor').filter(has_text='Git · T01').locator('form').count() == 0,
                  'imported task has no mutation form at %dpx' % width)
            check(page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'),
                  'Git settings and long imported title fit %dpx' % width)
            with page.expect_navigation():
                card.get_by_role('button', name='Salva collegamento Git', exact=True).click()
            expect(page.locator('#project-' + str(pid))).to_be_visible()
            check(sql('SELECT roadmap_path FROM project_repositories WHERE project_id=?', [pid])[0]['roadmap_path'] == 'docs/attività.md',
                  'Git form saves through browser at %dpx' % width)
            card = page.locator('#project-' + str(pid))
            if card.get_attribute('open') is None:
                card.locator(':scope > .project-summary').click()
            card.locator('.repository-settings > summary').click()
            if card.get_attribute('open') is None:
                card.locator(':scope > .project-summary').click()
            card.locator('.project-tasks > summary').click()
            page.screenshot(path=str(artifacts / ('projects-%d.png' % width)), full_page=True)
        FakeGitea.state['content'] = block('- [ ] 0 | Task zero | todo')
        value('return roadmap_sync($input);', pid)
        zero_id = int(sql("SELECT task_id FROM roadmap_task_links WHERE external_id='0'")[0]['task_id'])
        page.goto(base + '/index.php?page=projects')
        card = page.locator('#project-' + str(pid))
        if card.get_attribute('open') is None:
            card.locator(':scope > .project-summary').click()
        card.locator('.project-tasks > summary').click()
        zero_task = card.locator('.task-editor').filter(has_text='Git · 0')
        check(zero_task.count() == 1 and zero_task.locator('form').count() == 0,
              'numeric zero external ID displayed as imported read-only task')
        post('update_task_status', id=zero_id, status='completed')
        check(sql('SELECT status FROM tasks WHERE id=?', [zero_id])[0]['status'] == 'todo',
              'numeric zero external ID protected against forged mutation')
        check(not errors, 'Git project view produces no JavaScript errors')
        browser.close()

    cli = ['php', str(app / 'scripts/sync-roadmaps.php')]
    help_result = subprocess.run(cli + ['--help'], text=True, capture_output=True, timeout=10)
    check(help_result.returncode == 0 and '--dry-run' in help_result.stdout, 'cron CLI documents dry-run')
    cli_before = snapshot()
    dry_cli = subprocess.run(cli + ['--dry-run', '--project=' + str(pid)], text=True, capture_output=True, timeout=30)
    check(dry_cli.returncode == 0 and snapshot() == cli_before, 'cron CLI dry-run leaves database unchanged')
    FakeGitea.state['mode'] = 'unauthorized'
    failed_cli = subprocess.run(cli + ['--project=' + str(pid)], text=True, capture_output=True, timeout=30)
    check(failed_cli.returncode != 0, 'cron CLI exits nonzero on failed synchronization')
    check('qa-readonly-token' not in failed_cli.stdout + failed_cli.stderr
          and 'qa-cf-secret' not in failed_cli.stdout + failed_cli.stderr, 'CLI failure output contains no credentials')
    FakeGitea.state['mode'] = 'ok'

    before_disconnect_tasks = sql('SELECT * FROM tasks ORDER BY id')
    post('disconnect_repository', id=pid)
    check(not sql('SELECT * FROM project_repositories WHERE project_id=?', [pid])
          and not sql('SELECT * FROM roadmap_task_links WHERE project_id=?', [pid])
          and sql('SELECT * FROM tasks ORDER BY id') == before_disconnect_tasks,
          'disconnect removes connection and links while preserving every imported and manual task')
    post('save_repository', id=pid, **{**connection, 'repo': 'different'})
    check(sql('SELECT repo FROM project_repositories WHERE project_id=?', [pid])[0]['repo'] == 'different',
          'new source can be configured after explicit disconnect')

    # Repeat the migration against the disposable DB and retain existing data.
    socket_path = os.environ.get('PREVENTIVI_TEST_DB_SOCKET')
    migrations = sorted((app / 'database/migrations').glob('002*.sql'))
    check(bool(socket_path and migrations), 'disposable migration fixture available')
    migration_before = snapshot()
    root_client = ['mariadb', '--socket=' + socket_path, '-uroot', 'qa']
    for _ in range(2):
        subprocess.run(root_client, input=migrations[0].read_text(), text=True, capture_output=True, check=True)
    check(snapshot() == migration_before, 'repository migration repeatable and preserves existing tasks')
    subprocess.run(root_client, input='DROP TABLE roadmap_task_links; DROP TABLE project_repositories;',
                   text=True, capture_output=True, check=True)
    check('Manual preserved' in get('projects'), 'projects remain readable before repository migration')
    post('update_task_status', id=manual, status='completed')
    check(sql('SELECT status FROM tasks WHERE id=?', [manual])[0]['status'] == 'completed',
          'manual task actions continue on database without repository tables')
    legacy_tasks = sql('SELECT * FROM tasks ORDER BY id')
    subprocess.run(root_client, input=migrations[0].read_text(), text=True, capture_output=True, check=True)
    check(sql('SELECT * FROM tasks ORDER BY id') == legacy_tasks and not sql('SELECT * FROM project_repositories'),
          'migration creates missing repository tables while preserving existing projects and manual tasks')
    print('%d roadmap checks passed; all database changes were disposable.' % passed, flush=True)
finally:
    config_path.write_bytes(original_config)
    for server in (mock, sink):
        server.shutdown()
        server.server_close()
