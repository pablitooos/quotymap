#!/usr/bin/env python3
"""Missing-logo recovery and decorative project identities on disposable data."""
import base64
import json
import os
import pathlib
import re
import subprocess
from urllib.parse import urlencode, urljoin
from playwright.sync_api import sync_playwright, expect

base = os.environ.get('PREVENTIVI_TEST_BASE_URL', '').rstrip('/')
app = pathlib.Path(os.environ.get('PREVENTIVI_TEST_APP_DIR', '/nonexistent')).resolve()
if os.environ.get('PREVENTIVI_TEST_DISPOSABLE') != '1' or not str(app).startswith('/tmp/preventivi-qa-'):
    raise SystemExit('Isolated runner required')
artifacts = pathlib.Path('/tmp/preventivi-qa-artifacts/branding')
artifacts.mkdir(parents=True, exist_ok=True)
passed = 0


def check(condition, label):
    global passed
    assert condition, label
    passed += 1
    print('PASS', label, flush=True)


def php(code):
    return subprocess.check_output(['php', '-r', "define('STUDIO_APP',true);require getenv('PREVENTIVI_TEST_APP_DIR').'/app/bootstrap.php';" + code], text=True).strip()


logo = subprocess.check_output(['php', '-r', "$im=imagecreatetruecolor(420,110);imagefill($im,0,0,imagecolorallocate($im,255,255,255));imagestring($im,5,25,45,'ATELIER / STUDIO',imagecolorallocate($im,20,125,112));imagepng($im);"])
with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={'width': 1440, 'height': 1100}, locale='it-IT')
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))

    def visit(route, **params):
        page.goto(base + '/index.php?' + urlencode({'page': route, **params}))

    def save(label):
        with page.expect_navigation():
            page.get_by_role('button', name=label, exact=True).click()

    def post(action, **data):
        token = page.locator('[name="csrf"]').first.input_value()
        response = page.request.post(base + '/index.php', data=urlencode({'action': action, 'csrf': token, **data}, doseq=True),
                                     headers={'Content-Type': 'application/x-www-form-urlencoded'})
        assert response.ok and 'Operazione completata.' in response.text(), action

    visit('dashboard')
    page.get_by_label('Il tuo nome').fill('Branding QA')
    page.get_by_label('Email', exact=True).fill('branding@example.test')
    page.get_by_label(re.compile('Password')).fill('temporary-branding-password-123')
    save('Crea il tuo spazio')
    post('save_client', name='Atelier Bianchi')
    post('save_quote', client_id='1', number='QA-001', title='Identità digitale', status='draft', issue_date='2026-11-12', tax_rate='22',
         **{'item_description[]': ['Design'], 'item_quantity[]': ['1'], 'item_price[]': ['250']})
    visit('settings')
    expect(page.get_by_role('heading', name='Sicurezza accesso')).to_be_visible()
    check(page.get_by_label('Password attuale').get_attribute('autocomplete') == 'current-password' and
          page.get_by_label(re.compile('^Nuova password')).get_attribute('autocomplete') == 'new-password' and
          page.get_by_label('Conferma nuova password').get_attribute('autocomplete') == 'new-password',
          'password-change form exposes accessible labels and password-manager autocomplete')
    page.get_by_label('Nome attività', exact=True).fill('Atelier / Studio')
    save('Salva impostazioni')
    page.get_by_label('File del logo').set_input_files({'name': 'brand.png', 'mimeType': 'image/png', 'buffer': logo})
    save('Carica logo')
    expect(page.locator('.sidebar-logo')).to_be_visible()
    check(page.locator('.sidebar-logo').evaluate('(image)=>image.complete&&image.naturalWidth===420'), 'uploaded sidebar logo is decoded and visible')
    stored = php('echo logo_filename();')
    logo_path = app / 'storage/logos' / stored
    original = logo_path.read_bytes()
    source = urljoin(base + '/', page.locator('.sidebar-logo').get_attribute('src'))
    anon = browser.new_context()
    response = anon.request.get(source)
    check('image/png' not in response.headers.get('content-type', ''), 'logo endpoint remains authenticated')
    anon.close()
    logo_path.unlink()
    visit('dashboard')
    expect(page.locator('.sidebar-logo')).to_have_count(0)
    expect(page.locator('[data-brand-fallback]')).to_contain_text('Atelier / Studio')
    check(php('echo logo_filename();') == stored, 'missing file produces readable brand fallback without modifying stored reference')
    response = page.request.get(source)
    check(response.status == 404 and response.body() == b'', 'missing logo endpoint gives empty 404 instead of private file information')
    visit('settings')
    expect(page.locator('[data-logo-warning]')).to_be_visible()
    check(not page.locator('.logo-preview img').count(), 'settings explains re-upload and does not render a broken preview')
    visit('quote', id=1)
    check(not page.locator('.business-logo').count(), 'quote skips missing image and retains business identity')
    expect(page.locator('.quote-business h1')).to_have_text('Atelier / Studio')
    check(php('echo logo_filename();') == stored, 'viewing quote and settings never clears missing logo reference')
    logo_path.write_bytes(b'not a PNG')
    visit('settings')
    check(page.locator('[data-logo-warning]').is_visible() and page.locator('.sidebar-logo').count() == 0, 'corrupted image uses the same explicit recovery flow')
    logo_path.unlink()
    outside = app / 'storage' / 'external-test.png'
    outside.write_bytes(original)
    logo_path.symlink_to(outside)
    visit('settings')
    check(page.locator('.sidebar-logo').count() == 0 and page.request.get(source).status == 404, 'symlink logo remains rejected')
    logo_path.unlink()
    logo_path.write_bytes(original)
    visit('settings')
    expect(page.locator('.sidebar-logo')).to_be_visible()
    expect(page.locator('[data-logo-warning]')).not_to_be_visible()
    check(page.locator('.sidebar-logo').evaluate('(image)=>image.complete&&image.naturalWidth>0'), 'restoring the exact file restores the original image without database changes')
    # Simulate a web-server/proxy error after the on-disk file was validated.
    page.route('**/index.php?page=logo*', lambda route: route.fulfill(status=404, body=''))
    visit('settings')
    expect(page.locator('.sidebar-logo')).not_to_be_visible()
    expect(page.locator('[data-brand-fallback]')).to_be_visible()
    expect(page.locator('[data-logo-warning]')).to_be_visible()
    check(True, 'HTTP image failures show fallback even when error precedes deferred script')
    page.unroute('**/index.php?page=logo*')
    logo_path.unlink()
    visit('settings')
    page.get_by_label('File del logo').set_input_files({'name': 'restored.png', 'mimeType': 'image/png', 'buffer': logo})
    save('Carica logo')
    check(page.locator('.sidebar-logo').evaluate('(image)=>image.complete&&image.naturalWidth===420'), 're-upload replaces an unavailable reference through normal validated upload')
    for i, (name, status) in enumerate([('Sito Atelier Bianchi', 'active'), ('Portfolio personale', 'active'),
                                       ('Identità visiva', 'paused'), ('Archivio fotografico', 'completed'),
                                       ('Nuovo laboratorio', 'active'), ('Appunti e idee', 'active')], 1):
        post('save_project', name=name, status=status, client_id='1' if i == 1 else '')
        post('save_task', project_id=str(i), title='Rifinire i dettagli del progetto', status='completed' if status == 'completed' else 'in_progress')
        if i == 1:
            post('save_task', project_id='1', title='Verificare la versione mobile', status='todo')
            post('save_task', project_id='1', title='Condividere la prima proposta', status='todo')
    visit('projects')
    identities = page.locator('.project-card').evaluate_all('(cards)=>Object.fromEntries(cards.map(card=>[card.id,card.dataset.projectTheme]))')
    check(len(set(identities.values())) == 6, 'projects have six distinct stable visual accents')
    check(page.locator('.project-emblem svg').count() == 6 and page.locator('.project-watermark[aria-hidden="true"]').count() == 6,
          'project emblems and watermarks use local decorative SVG without extra accessible labels')
    post('save_project', id='1', name='Sito Atelier Bianchi aggiornato', status='paused', client_id='1')
    visit('projects')
    check(page.locator('#project-1').get_attribute('data-project-theme') == identities['project-1'], 'renaming or changing status preserves project visual identity')
    post('save_project', id='1', name='Sito Atelier Bianchi', status='active', client_id='1')
    for width in [320, 390, 768, 1440]:
        page.set_viewport_size({'width': width, 'height': 1000})
        for route in ['projects', 'dashboard', 'settings']:
            visit(route)
            check(page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), f'{route} decoration fits {width}px')
            check(page.locator('.sidebar-logo').evaluate('(image)=>image.complete&&image.naturalWidth===420'), f'original uploaded logo loads at {width}px on {route}')
            page.screenshot(path=str(artifacts / f'{route}-{width}.png'), full_page=True)
    fallback = browser.new_context(java_script_enabled=False, storage_state=page.context.storage_state())
    fallback_page = fallback.new_page()
    logo_path = app / 'storage/logos' / php('echo logo_filename();')
    logo_path.unlink()
    fallback_page.goto(base + '/index.php?page=settings')
    expect(fallback_page.locator('[data-brand-fallback]')).to_be_visible()
    expect(fallback_page.locator('[data-logo-warning]')).to_be_visible()
    check(True, 'server-side missing-logo handling works without JavaScript')
    fallback.close()
    check(not errors, 'no JavaScript errors during image recovery or decorated navigation')
    browser.close()
print(f'{passed} branding checks passed. Screenshots: {artifacts}', flush=True)
