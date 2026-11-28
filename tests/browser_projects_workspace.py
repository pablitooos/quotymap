#!/usr/bin/env python3
"""Projects toolbar and one-click Git batches on a disposable app and mock Gitea."""
import base64
import http.server
import json
import os
import pathlib
import re
import subprocess
import threading
import time
from urllib.parse import parse_qs, urlencode
from playwright.sync_api import sync_playwright, expect

app = pathlib.Path(os.environ.get('PREVENTIVI_TEST_APP_DIR', '/nonexistent')).resolve()
assert os.environ.get('PREVENTIVI_TEST_DISPOSABLE') == '1' and str(app).startswith('/tmp/preventivi-qa-')
base = os.environ['PREVENTIVI_TEST_BASE_URL'].rstrip('/')
artifacts = pathlib.Path('/tmp/preventivi-qa-artifacts/projects-workspace')
artifacts.mkdir(parents=True, exist_ok=True)
passed = 0


def check(ok, label):
    global passed
    assert ok, label
    passed += 1
    print('PASS', label, flush=True)


def php(code):
    result = subprocess.run(['php', '-r', "define('STUDIO_APP',true); require getenv('PREVENTIVI_TEST_APP_DIR').'/app/bootstrap.php';" + code],
                            text=True, capture_output=True, check=True)
    return result.stdout


class Gitea(http.server.BaseHTTPRequestHandler):
    requests = []
    active = 0
    maximum = 0

    def log_message(self, *_):
        pass

    def do_GET(self):
        Gitea.active += 1
        Gitea.maximum = max(Gitea.maximum, Gitea.active)
        Gitea.requests.append(self.path)
        try:
            time.sleep(.15)
            if '/broken/' in self.path:
                code, data = 500, {'message': 'upstream-private-body qa-only-token'}
            else:
                code = 200
                content = '<!-- preventivi:tasks:start -->\n- [ ] T01 | Prossimo passo Git | in_progress\n<!-- preventivi:tasks:end -->'
                data = {'type': 'file', 'encoding': 'base64', 'content': base64.b64encode(content.encode()).decode()}
            payload = json.dumps(data).encode()
            self.send_response(code)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        finally:
            Gitea.active -= 1


mock = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Gitea)
threading.Thread(target=mock.serve_forever, daemon=True).start()
config_path = app / 'config/local.php'
original = config_path.read_bytes()
try:
    config = json.loads(php('echo json_encode(config());'))
    config['gitea'] = {'base_url': f'http://127.0.0.1:{mock.server_port}', 'token': 'qa-only-token', 'allow_private_ips': True}
    encoded = base64.b64encode(json.dumps(config).encode()).decode()
    config_path.write_text("<?php return json_decode(base64_decode('" + encoded + "'),true);")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(viewport={'width': 1604, 'height': 1000}, locale='it-IT')
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))

        def visit(**params):
            page.goto(base + '/index.php?' + urlencode({'page': 'projects', **params}))

        def post(action, **data):
            csrf = page.locator('[name=csrf]').first.input_value()
            response = page.request.post(base + '/index.php', data=urlencode({'action': action, 'csrf': csrf, **data}),
                                         headers={'Content-Type': 'application/x-www-form-urlencoded'})
            assert response.ok and 'Operazione completata.' in response.text()

        visit()
        page.get_by_label('Il tuo nome').fill('Studio Demo')
        page.get_by_label('Email', exact=True).fill('workspace@example.test')
        page.get_by_label(re.compile('Password')).fill('temporary-workspace-password-123')
        with page.expect_navigation():
            page.get_by_role('button', name='Crea il tuo spazio').click()
        visit()
        expect(page.get_by_role('button', name='Sincronizza tutti i Git')).to_be_disabled()
        check(True, 'bulk sync is disabled when no connections are eligible')
        names = ['Progetto Aurora', 'Progetto Orizzonte', 'Portfolio fotografico', 'Progetto con errore Git', 'Git sospeso',
                 'Progetto personale', 'Nuova collezione', 'Archivio immagini', 'Studio digitale', 'Sito associazione', 'Prossimo lancio']
        for index, name in enumerate(names, 1):
            post('save_project', name=name, status='active' if index < 9 else 'paused', description='Note del progetto')
        for project, repo, enabled in [(1, 'first', True), (2, 'second', True), (3, 'third', True), (4, 'broken', True), (5, 'suspended', False)]:
            data = {'id': str(project), 'owner': 'demo', 'repo': repo, 'roadmap_mode': 'custom', 'roadmap_path': 'roadmap.md'}
            if enabled:
                data['enabled'] = '1'
            post('save_repository', **data)
        post('save_task', project_id='1', title='Task manuale da conservare', status='todo')
        visit(sort='tasks')
        check(page.locator('.projects-toolbar [data-list-toolbar]').count() == 1 and
              page.locator('.projects-toolbar .project-sort').count() == 1, 'search and sorting share a single toolbar')
        check(page.locator('.projects-header [data-copy-roadmap]').count() == 0 and
              page.locator('.projects-toolbar [data-copy-roadmap]').count() == 1, 'roadmap tools are grouped below the main actions')
        for width in [320, 390, 768, 1280, 1604]:
            page.set_viewport_size({'width': width, 'height': 1000})
            check(page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), f'projects workspace fits {width}px')
            expect(page.get_by_role('button', name='Sincronizza tutti i Git')).to_be_visible()
            if width <= 390:
                sync_box = page.locator('[data-sync-all] button').bounding_box()
                new_box = page.get_by_role('link', name='+ Nuovo progetto', exact=True).bounding_box()
                header_box = page.locator('.projects-header').bounding_box()
                boxes = [sync_box, new_box]
                check(all(box['height'] >= 44 and box['x'] >= header_box['x'] and
                          box['x'] + box['width'] <= header_box['x'] + header_box['width'] for box in boxes),
                      f'compact mobile header actions remain accessible within the header at {width}px')
                check(page.locator('[data-list-search]').evaluate('(e)=>parseFloat(getComputedStyle(e).paddingLeft)') >= 40,
                      f'search text leaves room for its icon at {width}px')
            page.wait_for_timeout(600)
            page.screenshot(path=str(artifacts / f'projects-{width}.png'), full_page=True)
        page.set_viewport_size({'width': 1604, 'height': 1000})
        page.locator('[data-list-search]').fill('Progetto Aurora')
        expect(page.locator('.project-card:visible')).to_have_count(1)
        bulk = page.locator('[data-sync-all] button')
        with page.expect_navigation():
            bulk.click()
            expect(bulk).to_be_disabled()
            page.locator('[data-sync-all]').evaluate('(form)=>form.requestSubmit()')
            expect(page.locator('[data-bulk-sync]')).to_be_visible()
        expect(page.locator('[data-bulk-sync-status]')).to_have_text('3 Git sincronizzati, 1 con errori.')
        check(len(Gitea.requests) == 4 and Gitea.maximum == 1, 'one click syncs all four active connections sequentially, including filtered projects, without duplicates')
        check(not any('suspended' in path for path in Gitea.requests), 'suspended and unlinked projects are excluded')
        check(page.locator('#project-1 .project-remaining strong').inner_text() == '2', 'project counters refresh automatically after synchronization')
        check(php("echo db()->query(\"SELECT COUNT(*) FROM tasks WHERE title='Task manuale da conservare'\")->fetchColumn();") == '1', 'manual task is preserved')
        page.locator('[data-bulk-sync-details] > summary').click()
        check(page.locator('[data-bulk-sync-results] li').count() == 4 and page.locator('[data-bulk-sync-results] .sync-error').count() == 1,
              'summary retains individual successes and the failed project after reload')
        check('qa-only-token' not in page.content() and 'upstream-private-body' not in page.content(), 'batch errors expose no secrets or upstream bodies')
        page.screenshot(path=str(artifacts / 'batch-results.png'), full_page=True)
        page.reload()
        expect(page.locator('[data-bulk-sync]')).not_to_be_visible()
        check(True, 'one-time batch result is removed after display')

        # Authentication failure stops the queue; no automatic retry or reload.
        calls = []
        def expired(route):
            calls.append(route.request.post_data)
            route.fulfill(status=403, content_type='application/json', body=json.dumps({'error': 'Sessione scaduta.'}))
        page.route('**/index.php?page=gitea-sync', expired)
        bulk.click()
        expect(page.locator('[data-bulk-sync-status]')).to_contain_text('Procedura interrotta')
        expect(bulk).to_be_enabled()
        check(len(calls) == 1, 'expired CSRF/session stops remaining projects and restores the button')
        page.unroute('**/index.php?page=gitea-sync', expired)

        calls.clear()
        def invalid(route):
            calls.append(route.request.post_data)
            route.fulfill(status=200, content_type='application/json', body='null')
        page.route('**/index.php?page=gitea-sync', invalid)
        bulk.click()
        expect(page.locator('[data-bulk-sync-status]')).to_contain_text('Procedura interrotta')
        check(len(calls) == 1, 'malformed API response stops the queue without claiming success')
        page.unroute('**/index.php?page=gitea-sync', invalid)

        calls.clear()
        def interrupted(route):
            calls.append(route.request.post_data)
            route.abort('failed')
        page.route('**/index.php?page=gitea-sync', interrupted)
        bulk.click()
        expect(page.locator('[data-bulk-sync-status]')).to_contain_text('Procedura interrotta')
        check(len(calls) == 1 and 'Verifica l’esito' in page.locator('[data-bulk-sync-results]').text_content(),
              'network interruption stops without retrying an uncertain mutation')
        page.unroute('**/index.php?page=gitea-sync', interrupted)

        auth = context.storage_state()
        blocked = browser.new_context(storage_state=auth, viewport={'width': 390, 'height': 1000})
        blocked.add_init_script("Object.defineProperty(window, 'sessionStorage', {get() {throw new Error('Unavailable')}})")
        phone = blocked.new_page()
        phone.on('pageerror', lambda error: errors.append(str(error)))
        phone.goto(base + '/index.php?page=projects')
        phone.locator('[data-list-search]').fill('Progetto Aurora')
        phone.get_by_role('button', name='Sincronizza tutti i Git').click()
        expect(phone.locator('[data-bulk-sync-status]')).to_contain_text('3 Git sincronizzati, 1 con errori.')
        expect(phone.get_by_role('link', name='Visualizza progetti aggiornati')).to_be_visible()
        check(len(Gitea.requests) == 8, 'blocked storage still completes the batch and provides a refresh link')
        phone.locator('[data-bulk-sync-details] > summary').click()
        phone.locator('[data-bulk-sync-results] a[href="#project-2"]').click()
        expect(phone.locator('#project-2')).to_be_visible()
        expect(phone.locator('#project-2')).to_have_attribute('open', '')
        check(True, 'result links reveal filtered projects even when storage is unavailable')
        blocked.close()
        nojs = browser.new_context(storage_state=auth, java_script_enabled=False, viewport={'width': 390, 'height': 1000})
        fallback = nojs.new_page()
        fallback.goto(base + '/index.php?page=projects')
        expect(fallback.locator('[data-sync-all]')).not_to_be_visible()
        fallback.locator('#project-1 > summary').click()
        expect(fallback.locator('#project-1 [data-repository-sync] button')).to_be_enabled()
        expect(fallback.get_by_label('Ordina progetti per')).to_be_visible()
        check(True, 'native sorting and individual Git sync remain available without JavaScript')
        nojs.close()
        check(not errors, 'no JavaScript errors across batch, toolbar and fallbacks')
        browser.close()
finally:
    config_path.write_bytes(original)
    mock.shutdown()
    mock.server_close()
print(f'{passed} projects workspace checks passed. Screenshots: {artifacts}', flush=True)
