#!/usr/bin/env python3
"""Gitea picker API and browser behavior, using only disposable config and DB."""
import base64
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
if (os.environ.get('PREVENTIVI_TEST_DISPOSABLE') != '1' or not base
        or not app.is_dir() or not app.is_relative_to(pathlib.Path('/tmp'))):
    raise SystemExit('Use python3 tests/run-isolated.py repository_picker.py; disposable app required.')
passed = 0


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


class FakeGitea(http.server.BaseHTTPRequestHandler):
    state = {'mode': 'ok', 'requests': []}

    def log_message(self, *_):
        pass

    def do_GET(self):
        self.state['requests'].append((self.path, dict(self.headers)))
        parsed = urllib.parse.urlparse(self.path)
        page = urllib.parse.parse_qs(parsed.query).get('page', ['1'])[0]
        mode = self.state['mode']
        status = 200
        if mode == 'unauthorized':
            status, payload = 401, b'{"message":"qa-readonly-token qa-cf-secret"}'
        elif mode == 'html':
            payload = b'<html><script>alert("qa-cf-secret")</script>Cloudflare login</html>'
        elif mode == 'bad_json':
            payload = b'{invalid qa-cf-secret'
        elif mode == 'object':
            payload = b'{"name":"unexpected","message":"qa-cf-secret"}'
        elif mode == 'invalid_repo':
            payload = json.dumps([{'name': '../unsafe', 'owner': {'login': '<script>'},
                                   'default_branch': 'main'}]).encode()
        else:
            pages = {
                '1': [{'name': 'alfa', 'owner': {'login': 'smoke'}, 'default_branch': 'main',
                       'description': '<img src=x onerror=alert(1)>', 'clone_url': 'private-clone',
                       'private': True},
                      {'name': 'beta', 'owner': {'login': 'org'}, 'default_branch': 'develop'}],
                '2': [{'name': 'gamma', 'owner': {'login': 'smoke'}, 'default_branch': 'trunk'}],
                '3': [],
            }
            payload = json.dumps(pages.get(page, [])).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'text/html' if mode == 'html' else 'application/json')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


mock = http.server.ThreadingHTTPServer(('127.0.0.1', 0), FakeGitea)
threading.Thread(target=mock.serve_forever, daemon=True).start()
config_path = app / 'config/local.php'
original_config = config_path.read_bytes()
cookies = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cookies))
endpoint = base + '/index.php?page=gitea-repositories'


def get(page='dashboard'):
    return opener.open(base + '/index.php?' + urllib.parse.urlencode({'page': page})).read().decode()


def post(action, **fields):
    fields.setdefault('csrf', re.search(r'name="csrf" value="([^"]+)"', get()).group(1))
    return opener.open(base + '/index.php', urllib.parse.urlencode({'action': action, **fields}).encode()).read().decode()


def api(fields=None, method='POST', authenticated=True):
    data = urllib.parse.urlencode(fields or {}).encode() if method == 'POST' else None
    request = urllib.request.Request(endpoint, data=data, method=method)
    try:
        response = (opener if authenticated else urllib.request.build_opener()).open(request)
    except urllib.error.HTTPError as error:
        response = error
    body = response.read().decode()
    check('application/json' in response.headers.get('Content-Type', ''), 'API response is JSON (%d)' % response.status)
    check('qa-readonly-token' not in body and 'qa-cf-secret' not in body
          and '<script>' not in body and 'private-clone' not in body, 'API response never exposes upstream secrets or HTML')
    return response.status, json.loads(body)


try:
    conf = php('return config();')
    conf['gitea'] = {'base_url': 'http://127.0.0.1:%d' % mock.server_port,
                     'token': 'qa-readonly-token', 'cf_access_client_id': 'qa-cf-id',
                     'cf_access_client_secret': 'qa-cf-secret', 'allow_private_ips': True,
                     'timeout': 2, 'connect_timeout': 1}
    encoded = base64.b64encode(json.dumps(conf).encode()).decode()
    config_path.write_text("<?php return json_decode(base64_decode('%s'),true);" % encoded)
    post('setup_admin', name='Picker QA', email='picker@example.test', password='picker-test-password-123')
    csrf = re.search(r'name="csrf" value="([^"]+)"', get()).group(1)

    for fields, method, authenticated, expected in [
        ({'csrf': csrf, 'repository_page': '1'}, 'POST', False, 401),
        ({'csrf': 'invalid', 'repository_page': '1'}, 'POST', True, 403),
        ({'repository_page': '1'}, 'POST', True, 403),
        ({}, 'GET', True, 405),
        ({'csrf': csrf, 'repository_page': '0'}, 'POST', True, 400),
        ({'csrf': csrf, 'repository_page': '-1'}, 'POST', True, 400),
        ({'csrf': csrf, 'repository_page': '1.5'}, 'POST', True, 400),
        ({'csrf': csrf, 'repository_page[]': '1'}, 'POST', True, 400),
        ({'csrf[]': csrf, 'repository_page': '1'}, 'POST', True, 403),
    ]:
        count = len(FakeGitea.state['requests'])
        status, body = api(fields, method, authenticated)
        check(status == expected and len(FakeGitea.state['requests']) == count,
              'API rejects unauthorized, malformed or unsafe request before calling Gitea (%d)' % expected)

    before = snapshot()
    expected_pages = [
        [{'owner': 'smoke', 'repo': 'alfa', 'default_branch': 'main'},
         {'owner': 'org', 'repo': 'beta', 'default_branch': 'develop'}],
        [{'owner': 'smoke', 'repo': 'gamma', 'default_branch': 'trunk'}], []]
    for number, expected in enumerate(expected_pages, 1):
        status, body = api({'csrf': csrf, 'repository_page': number})
        check(status == 200 and body == {'repositories': expected, 'next_page': number + 1 if expected else None},
              'catalog page %d exposes only selector fields and preserves short-page pagination' % number)
        path, headers = FakeGitea.state['requests'][-1]
        query = urllib.parse.parse_qs(urllib.parse.urlparse(path).query)
        check(urllib.parse.urlparse(path).path == '/api/v1/user/repos'
              and query.get('page') == [str(number)] and query.get('limit') == ['50'],
              'catalog uses authenticated user repositories with explicit page and limit')
        headers = {key.lower(): val for key, val in headers.items()}
        check(headers.get('authorization') == 'token qa-readonly-token'
              and headers.get('cf-access-client-id') == 'qa-cf-id'
              and headers.get('cf-access-client-secret') == 'qa-cf-secret',
              'catalog sends Gitea and Cloudflare credentials only server side')
    check(snapshot() == before, 'listing repositories does not write projects, tasks or import metadata')
    for mode in ('unauthorized', 'html', 'bad_json', 'object', 'invalid_repo'):
        FakeGitea.state['mode'] = mode
        status, body = api({'csrf': csrf, 'repository_page': '1'})
        check(status >= 400 and isinstance(body.get('error'), str) and snapshot() == before,
              'invalid upstream %s returns safe error without changing project data' % mode)
    FakeGitea.state['mode'] = 'ok'

    for name in ('Picker new', 'Picker custom', 'Picker existing', 'Picker default branch'):
        sql('INSERT INTO projects(name,description) VALUES(?,\'\')', [name])
    projects = {row['name']: int(row['id']) for row in sql('SELECT id,name FROM projects')}
    new_id, custom_id, existing_id = (projects[name] for name in ('Picker new', 'Picker custom', 'Picker existing'))
    php('roadmap_save_connection($input[0],$input[1]);return true;', [existing_id,
        {'owner': 'legacy', 'repo': 'absent', 'branch': 'stable', 'roadmap_path': 'roadmap.md', 'enabled': '1'}])
    blank_branch_id = projects['Picker default branch']
    php('roadmap_save_connection($input[0],$input[1]);return true;', [blank_branch_id,
        {'owner': 'smoke', 'repo': 'alfa', 'branch': '', 'roadmap_path': 'roadmap.md', 'enabled': '1'}])

    from playwright.sync_api import sync_playwright, expect
    artifacts = pathlib.Path('/tmp/preventivi-qa-artifacts/repository-picker')
    artifacts.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(locale='it-IT')
        context.add_cookies([{'name': cookie.name, 'value': cookie.value,
                             'url': base + '/', 'httpOnly': True} for cookie in cookies])
        page = context.new_page()
        errors, requests = [], []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.on('request', lambda request: requests.append(request.url) if 'page=gitea-repositories' in request.url else None)
        for width in (390, 1440):
            page.set_viewport_size({'width': width, 'height': 1000})
            before = snapshot()
            page.goto(base + '/index.php?page=projects')
            count = len(FakeGitea.state['requests'])
            card = page.locator('#project-' + str(new_id))
            if card.get_attribute('open') is None:
                card.locator(':scope > .project-summary').click()
            card.locator('.repository-settings > summary').click()
            select = card.locator('[data-repository-select]')
            expect(select.locator('option[value="smoke/alfa"]')).to_have_count(1)
            check(len(FakeGitea.state['requests']) == count + 1, 'opening settings loads the catalog once at %dpx' % width)
            select.select_option('smoke/alfa')
            expect(card.locator('[name="owner"]')).to_have_value('smoke')
            expect(card.locator('[name="repo"]')).to_have_value('alfa')
            expect(card.locator('[name="branch"]')).to_have_value('main')
            check(snapshot() == before, 'selecting repository fills fields and branch without saving at %dpx' % width)
            select.select_option('org/beta')
            expect(card.locator('[name="branch"]')).to_have_value('develop')
            check(True, 'automatic branch follows repository changes at %dpx' % width)
            card.locator('[name="branch"]').fill('feature/custom')
            select.select_option('smoke/alfa')
            expect(card.locator('[name="branch"]')).to_have_value('feature/custom')
            check(True, 'typed branch survives a subsequent repository choice at %dpx' % width)
            card.locator('[name="branch"]').fill('')
            select.select_option('smoke/alfa')
            expect(card.locator('[name="branch"]')).to_have_value('main')
            blank_branch = page.locator('#project-' + str(blank_branch_id))
            if blank_branch.get_attribute('open') is None:
                blank_branch.locator(':scope > .project-summary').click()
            blank_branch.locator('.repository-settings > summary').click()
            blank_branch.locator('[data-repository-select]').select_option('org/beta')
            expect(blank_branch.locator('[name="branch"]')).to_have_value('develop')
            blank_branch.locator('[data-repository-select]').select_option('smoke/alfa')
            expect(blank_branch.locator('[name="branch"]')).to_have_value('')
            check(True, 'returning to saved source restores its blank default branch at %dpx' % width)
            card.locator('[data-repository-filter]').fill('alfa')
            expect(select.locator('option[value="org/beta"]')).to_have_count(0)
            card.locator('[data-repository-more]').click()
            expect(card.locator('[data-repository-more]')).to_be_enabled()
            expect(card.locator('[data-repository-filter]')).to_have_value('alfa')
            expect(select).to_have_value('smoke/alfa')
            card.locator('[data-repository-filter]').fill('')
            expect(select.locator('option[value="smoke/gamma"]')).to_have_count(1)
            check(True, 'load more appends short pages and preserves selection and filter at %dpx' % width)
            card.locator('[data-repository-more]').click()
            expect(card.locator('[data-repository-more]')).to_be_hidden()
            count = len(FakeGitea.state['requests'])
            if card.get_attribute('open') is None:
                card.locator(':scope > .project-summary').click()
            card.locator('.repository-settings > summary').click()
            if card.get_attribute('open') is None:
                card.locator(':scope > .project-summary').click()
            card.locator('.repository-settings > summary').click()
            existing = page.locator('#project-' + str(existing_id))
            if existing.get_attribute('open') is None:
                existing.locator(':scope > .project-summary').click()
            existing.locator('.repository-settings > summary').click()
            expect(existing.locator('[data-repository-select]')).to_have_value('legacy/absent')
            expect(existing.locator('[name="branch"]')).to_have_value('stable')
            check(len(FakeGitea.state['requests']) == count, 'reopening and other cards reuse memory catalog at %dpx' % width)
            existing.locator('[data-repository-select]').select_option('org/beta')
            expect(existing.locator('[name="branch"]')).to_have_value('stable')
            check(snapshot() == before, 'existing branch and saved source stay intact until save at %dpx' % width)
            card.locator('[data-repository-load]').click()
            expect(select.locator('option[value="smoke/gamma"]')).to_have_count(0)
            expect(select).to_have_value('smoke/alfa')
            check(len(FakeGitea.state['requests']) == count + 1, 'refresh reloads first page without stale options at %dpx' % width)
            check(page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'),
                  'repository picker fits viewport at %dpx' % width)
            page.screenshot(path=str(artifacts / ('projects-%d.png' % width)), full_page=True)

        # Final selected values use the existing form action and server validation.
        card = page.locator('#project-' + str(new_id))
        with page.expect_navigation():
            card.get_by_role('button', name='Salva collegamento Git', exact=True).click()
        row = sql('SELECT owner,repo,branch FROM project_repositories WHERE project_id=?', [new_id])[0]
        check(row == {'owner': 'smoke', 'repo': 'alfa', 'branch': 'main'}, 'picker saves selected repository using standard connection action')

        # Server failure remains visible and editable through manual fallback.
        FakeGitea.state['mode'] = 'unauthorized'
        page.goto(base + '/index.php?page=projects')
        card = page.locator('#project-' + str(custom_id))
        if card.get_attribute('open') is None:
            card.locator(':scope > .project-summary').click()
        card.locator('.repository-settings > summary').click()
        expect(card.locator('[data-repository-status]')).not_to_have_text('')
        expect(card.locator('[data-repository-load]')).to_be_enabled()
        manual = card.locator('[data-repository-manual]')
        if not manual.evaluate('(element) => element.open'):
            manual.locator('summary').click()
        card.locator('[name="owner"]').fill('manual')
        card.locator('[name="repo"]').fill('fallback')
        with page.expect_navigation():
            card.get_by_role('button', name='Salva collegamento Git', exact=True).click()
        check(sql('SELECT owner,repo FROM project_repositories WHERE project_id=?', [custom_id])[0]
              == {'owner': 'manual', 'repo': 'fallback'}, 'manual entry saves when catalog authorization fails')
        FakeGitea.state['mode'] = 'ok'
        page.goto(base + '/index.php?page=projects')
        card = page.locator('#project-' + str(new_id))
        if card.get_attribute('open') is None:
            card.locator(':scope > .project-summary').click()
        card.locator('.repository-settings > summary').click()
        expect(card.locator('[data-repository-select] option[value="org/beta"]')).to_have_count(1)
        count = len(FakeGitea.state['requests'])
        route_pattern = '**/index.php?page=gitea-repositories'
        page.route(route_pattern, lambda route: route.abort())
        card.locator('[data-repository-load]').click()
        expect(card.locator('[data-repository-status]')).to_contain_text('Verifica la connessione')
        expect(card.locator('[data-repository-load]')).to_be_enabled()
        check(len(FakeGitea.state['requests']) == count,
              'network failure exposes retry and manual fallback without upstream requests')
        expect(card.locator('[data-repository-select]')).to_have_value('smoke/alfa')
        expect(card.locator('[name="branch"]')).to_have_value('main')
        check(True, 'network failure preserves selected source and branch')
        page.unroute(route_pattern)
        card.locator('[data-repository-load]').click()
        expect(card.locator('[data-repository-select] option[value="org/beta"]')).to_have_count(1)
        check(len(FakeGitea.state['requests']) == count + 1, 'catalog can recover with refresh after network failure')

        markup = '<img src=x onerror="window.repositoryInjected=true">'
        page.route(route_pattern, lambda route: route.fulfill(status=200,
                   content_type='application/json', body=json.dumps({'repositories': [
                       {'owner': 'safe', 'repo': markup, 'default_branch': 'main'}], 'next_page': None})))
        card.locator('[data-repository-load]').click()
        expect(card.locator('[data-repository-select]')).to_contain_text(markup)
        check(not page.evaluate('Boolean(window.repositoryInjected)')
              and card.locator('[data-repository-picker] img').count() == 0,
              'catalog labels are rendered as literal option text without HTML execution')
        page.unroute(route_pattern)
        check(bool(requests) and all(url.startswith(base + '/index.php?') for url in requests),
              'browser catalog requests preserve configured application subfolder')
        check(not errors, 'repository picker produces no JavaScript errors')
        browser.close()
    print('%d repository picker checks passed; all config and database changes were disposable.' % passed, flush=True)
finally:
    config_path.write_bytes(original_config)
    mock.shutdown()
    mock.server_close()
