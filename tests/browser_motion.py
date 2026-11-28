#!/usr/bin/env python3
"""Motion preferences, native controls, responsive layout and print on a disposable app."""
import os
import pathlib
import re
from urllib.parse import urlencode
from playwright.sync_api import sync_playwright, expect

app = pathlib.Path(os.environ.get('PREVENTIVI_TEST_APP_DIR', '/nonexistent')).resolve()
if os.environ.get('PREVENTIVI_TEST_DISPOSABLE') != '1' or not str(app).startswith('/tmp/preventivi-qa-'):
    raise SystemExit('Isolated runner required')
base = os.environ['PREVENTIVI_TEST_BASE_URL'].rstrip('/')
artifacts = pathlib.Path('/tmp/preventivi-qa-artifacts/motion')
artifacts.mkdir(parents=True, exist_ok=True)
passed = 0


def check(ok, label):
    global passed
    assert ok, label
    passed += 1
    print('PASS', label, flush=True)


with sync_playwright() as p:
    browser = p.chromium.launch()
    context = browser.new_context(viewport={'width': 1440, 'height': 1000}, locale='it-IT', reduced_motion='no-preference')
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))

    def visit(route, **params):
        page.goto(base + '/index.php?' + urlencode({'page': route, **params}))

    def post(action, **data):
        csrf = page.locator('[name="csrf"]').first.input_value()
        response = page.request.post(base + '/index.php', data=urlencode({'action': action, 'csrf': csrf, **data}, doseq=True),
                                     headers={'Content-Type': 'application/x-www-form-urlencoded'})
        assert response.ok and 'Operazione completata.' in response.text(), action

    def no_motion(label):
        page.wait_for_function('() => document.getAnimations().filter(a => a.playState === "running").length === 0')
        check(True, label)

    visit('dashboard')
    check(page.locator('.motion-toggle').count() == 0, 'automatic motion has no manual toggle on setup')
    page.wait_for_timeout(850)
    page.screenshot(path=str(artifacts / 'setup-desktop.png'), full_page=True)
    page.get_by_label('Il tuo nome').fill('Studio Demo')
    page.get_by_label('Email', exact=True).fill('motion@example.test')
    page.get_by_label(re.compile('Password')).fill('temporary-motion-password-123')
    with page.expect_navigation():
        page.get_by_role('button', name='Crea il tuo spazio').click()
    post('save_client', name='Sofia Bianchi', company='Atelier Bianchi', email='sofia@example.test')
    post('save_quote', client_id='1', number='PRE-2026-001', title='Identità digitale Atelier', status='accepted', issue_date='2026-11-17', tax_rate='22',
         **{'item_description[]': ['Design e sviluppo'], 'item_quantity[]': ['1'], 'item_price[]': ['2400']})
    for name in ['Sito Atelier Bianchi', 'Nuova collezione', 'Portfolio fotografico']:
        post('save_project', name=name, status='active', client_id='1', description='Un’esperienza curata, dalla prima idea al lancio.', due_date='2026-12-20')
    post('save_task', project_id='1', title='Definire la direzione visiva', status='completed')
    post('save_task', project_id='1', title='Preparare i contenuti', status='in_progress')
    visit('dashboard')
    expect(page.locator('html')).to_have_attribute('data-motion', 'full')
    check(page.locator('.stat h2').all_text_contents() == ['1', '2.928,00 €', '3', '1'], 'dashboard preserves exact totals and counts')
    check(page.evaluate('document.getAnimations().length === 0'), 'workspace pages do not autoplay entrances or infinite decorative motion')
    check(page.locator('.motion-document-front').evaluate('(e)=>getComputedStyle(e).animationName') == 'none', 'header illustration stays composed and still')
    page.screenshot(path=str(artifacts / 'dashboard-desktop.png'), full_page=True)
    check(page.locator('.motion-toggle').count() == 0, 'workspace has no motion toggle')
    page.evaluate("localStorage.setItem('preventivi:reduce-motion:' + new URL('.', location.href).pathname, '1')")
    page.reload()
    expect(page.locator('html')).to_have_attribute('data-motion', 'full')
    check(True, 'previous manual opt-out does not alter the device motion preference')
    visit('projects')
    page.emulate_media(reduced_motion='reduce')
    no_motion('live system preference stops effects including pseudo-elements')
    page.emulate_media(reduced_motion='no-preference')
    expect(page.locator('html')).to_have_attribute('data-motion', 'full')
    check(True, 'brief interaction feedback follows the device motion preference')

    card = page.locator('#project-1')
    summary = card.locator(':scope > summary')
    summary.focus()
    page.keyboard.press('Enter')
    expect(card.locator('.project-next')).to_be_visible()
    check(card.locator('progress').get_attribute('value') == '1' and card.locator('progress').get_attribute('max') == '2', 'project retains real progress values')
    page.wait_for_timeout(250)
    page.screenshot(path=str(artifacts / 'projects-desktop.png'), full_page=True)
    summary.click()
    expect(card.locator('.project-next')).not_to_be_visible()
    check(True, 'native project open and close controls remain usable')

    for width in [320, 390, 768, 1440]:
        page.set_viewport_size({'width': width, 'height': 900})
        for route in ['dashboard', 'clients', 'quotes', 'projects', 'settings']:
            visit(route)
            check(page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), f'{route} fits {width}px with decorative layers')
        if width <= 390:
            visit('dashboard')
            page.wait_for_timeout(850)
            page.screenshot(path=str(artifacts / f'dashboard-{width}.png'), full_page=True)
            check(page.locator('.sidebar nav').bounding_box()['y'] > 700, f'mobile navigation remains fixed at {width}px')

    visit('quote', id=1)
    page.emulate_media(media='print')
    no_motion('print has no running animations')
    check(page.locator('.motion-toggle').count() == 0, 'PDF has no motion control')
    check(page.locator('.layout').evaluate('(e)=>getComputedStyle(e,"::before").display') == 'none', 'decorative background is absent from PDF')
    expect(page.locator('.totals')).to_contain_text('2.928,00 €')
    pdf = page.pdf(path=str(artifacts / 'quote.pdf'), format='A4', prefer_css_page_size=True)
    check(pdf.startswith(b'%PDF'), 'quote still exports to A4 PDF')
    page.emulate_media(media='screen')

    auth = context.storage_state()
    blocked = browser.new_context(storage_state=auth, viewport={'width': 390, 'height': 844})
    blocked.add_init_script("Object.defineProperty(window, 'localStorage', {get() {throw new Error('Unavailable')}})")
    fallback = blocked.new_page()
    fallback.on('pageerror', lambda error: errors.append(str(error)))
    fallback.goto(base + '/index.php?page=projects')
    expect(fallback.locator('html')).to_have_attribute('data-motion', 'full')
    fallback.locator('#project-1 > summary').click()
    expect(fallback.locator('#project-1 .project-next')).to_be_visible()
    check(True, 'blocked storage preserves still illustrations and application interactions')
    blocked.close()

    nojs = browser.new_context(storage_state=auth, java_script_enabled=False, viewport={'width': 390, 'height': 844})
    fallback = nojs.new_page()
    fallback.goto(base + '/index.php?page=projects')
    fallback.locator('#project-1 > summary').click()
    expect(fallback.locator('#project-1 .project-next')).to_be_visible()
    check(fallback.locator('.motion-toggle').count() == 0, 'without JS content and disclosures work with no inactive motion control')
    nojs.close()

    system = browser.new_context(storage_state=auth, reduced_motion='reduce')
    fallback = system.new_page()
    fallback.goto(base + '/index.php?page=dashboard')
    expect(fallback.locator('html')).to_have_attribute('data-motion', 'reduced')
    check(fallback.evaluate('document.getAnimations().length === 0'), 'initial reduced-motion preference prevents all effects')
    system.close()
    check(not errors, 'no JavaScript errors during motion and application interactions')
    browser.close()
print(f'{passed} motion checks passed. Screenshots and PDF: {artifacts}', flush=True)
