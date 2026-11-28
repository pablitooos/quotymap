#!/usr/bin/env python3
"""Compact projects and touch controls on a disposable instance only."""
import os
import pathlib
import re
import subprocess
from urllib.parse import urlencode
from playwright.sync_api import sync_playwright, expect

app = pathlib.Path(os.environ.get('PREVENTIVI_TEST_APP_DIR', '/nonexistent')).resolve()
if os.environ.get('PREVENTIVI_TEST_DISPOSABLE') != '1' or not str(app).startswith('/tmp/preventivi-qa-'):
    raise SystemExit('Isolated runner required')
base = os.environ['PREVENTIVI_TEST_BASE_URL'].rstrip('/')
artifacts = pathlib.Path('/tmp/preventivi-qa-artifacts/compact')
artifacts.mkdir(parents=True, exist_ok=True)
passed = 0


def check(ok, label):
    global passed
    assert ok, label
    passed += 1
    print('PASS', label, flush=True)


with sync_playwright() as p:
    browser = p.chromium.launch()
    context = browser.new_context(viewport={'width': 1440, 'height': 1000}, locale='it-IT')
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

    visit('dashboard')
    page.get_by_label('Il tuo nome').fill('Demo')
    page.get_by_label('Email', exact=True).fill('compact@example.test')
    page.get_by_label(re.compile('Password')).fill('temporary-compact-password-123')
    with page.expect_navigation():
        page.get_by_role('button', name='Crea il tuo spazio').click()
    post('save_client', name='Cliente dimostrativo', email='demo@example.test')
    post('save_quote', client_id='1', number='P-001', title='Sito web', status='draft', issue_date='2026-11-12', tax_rate='22',
         **{'item_description[]': ['Progettazione'], 'item_quantity[]': ['1'], 'item_price[]': ['100']})
    for i in range(1, 25):
        post('save_project', name=f'Progetto {i:02d}' if i != 24 else 'Progetto con un titolo molto lungo ' * 5,
             status='active', client_id='1', description='Note dimostrative.', due_date='2027-01-01')
    post('save_task', project_id='1', title='Primo passo', status='todo')
    visit('projects')
    cards = page.locator('details.project-card')
    card = page.locator('#project-1')
    check(cards.count() == 24 and page.locator('.project-card[open]').count() == 0, '24 projects start collapsed')
    check(not card.locator('.project-next').is_visible(), 'collapsed cards hide detail actions and task previews')
    expect(card.locator('.project-remaining strong')).to_have_text('1')
    expect(card.locator('progress')).to_be_visible()
    check(True, 'remaining work and progress remain visible while closed')
    summary = card.locator(':scope > summary')
    summary.focus()
    page.keyboard.press('Enter')
    expect(card.locator('.project-next')).to_be_visible()
    expect(card.get_by_role('link', name='Modifica progetto Progetto 01')).to_be_visible()
    check(True, 'keyboard opens project and exposes edit action')
    summary.focus()
    page.keyboard.press('Space')
    expect(card.locator('.project-next')).not_to_be_visible()
    check(True, 'Space closes project')
    summary.click()
    page.reload()
    expect(card).to_have_attribute('open', '')
    check(True, 'open card survives page reload in the current tab')
    page.goto(base + '/?page=projects')
    expect(card).to_have_attribute('open', '')
    check(True, 'directory and index.php entrypoints share disclosure state')
    card.locator('.task-create > summary').click()
    card.get_by_label('Nuovo task', exact=True).fill('Secondo passo')
    with page.expect_navigation():
        card.get_by_role('button', name='+ Aggiungi task', exact=True).click()
    expect(card.locator('.project-next')).to_contain_text('Secondo passo')
    check(True, 'saving a task returns to the expanded project')
    summary.click()
    page.reload()
    check(card.get_attribute('open') is None, 'closed state survives page reload')
    visit('dashboard')
    page.locator('.dashboard-task-link').first.click()
    expect(card.locator('.project-next')).to_be_visible()
    check(page.url.endswith('#project-1'), 'dashboard fragment opens the destination project')
    page.evaluate("location.hash = 'project-2'")
    expect(page.locator('#project-2')).to_have_attribute('open', '')
    check(True, 'changing fragment on the same page opens the requested project')
    page.locator('[data-list-search]').fill('Progetto 24')
    expect(page.locator('.project-card:visible')).to_have_count(0)
    page.get_by_role('button', name='Azzera filtri').click()
    expect(page.locator('.project-card:visible')).to_have_count(24)
    check(True, 'search and reset include both open and closed cards')

    for width in [320, 390, 768, 1440]:
        page.set_viewport_size({'width': width, 'height': 900})
        for route, params in [('dashboard', {}), ('clients', {}), ('clients', {'new': 1}), ('quotes', {}),
                              ('quotes', {'new': 1}), ('quote', {'id': 1}), ('quote-items', {}),
                              ('settings', {}), ('projects', {}), ('projects', {'new': 1})]:
            visit(route, **params)
            check(page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), f'{route} {params} fits {width}px')
            if width <= 390:
                small = page.locator('.button:visible, td .actions>a:visible').evaluate_all(
                    '(items)=>items.filter(e=>e.getBoundingClientRect().height < 43.5).map(e=>e.textContent)')
                check(not small, f'{route} {params} touch controls keep 44px targets at {width}px: {small}')
        visit('projects')
        page.evaluate("document.querySelectorAll('.project-card').forEach(e=>e.open=false)")
        expect(page.locator('.project-card[open]')).to_have_count(0)
        height = card.bounding_box()['height']
        check(height < 225, f'collapsed project takes less than 225px at {width}px ({height:.0f}px)')
        expect(page.locator('#project-24 h2')).to_contain_text('titolo molto lungo')
        page.screenshot(path=str(artifacts / f'projects-closed-{width}.png'), full_page=True)
        summary.click()
        card.locator('.project-tasks > summary').click()
        card.locator('.task-create > summary').click()
        card.locator('.repository-settings > summary').click()
        check(page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), f'expanded project and forms fit {width}px')
        page.screenshot(path=str(artifacts / f'projects-open-{width}.png'), full_page=True)

    auth = context.storage_state()
    touch = browser.new_context(storage_state=auth, viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
    phone = touch.new_page()
    phone.goto(base + '/index.php?page=projects')
    phone.locator('#project-1 > summary').tap()
    expect(phone.locator('#project-1 .project-next')).to_be_visible()
    phone.locator('#project-1 > summary').tap()
    expect(phone.locator('#project-1 .project-next')).not_to_be_visible()
    check(True, 'touch opens and closes a project without navigation')
    check(phone.locator('.sidebar nav').bounding_box()['y'] > 700, 'mobile navigation stays at the bottom')
    phone.set_viewport_size({'width': 768, 'height': 1024})
    phone.goto(base + '/index.php?page=projects')
    phone.locator('#project-1 > summary').tap()
    phone.locator('#project-1 .repository-settings > summary').tap()
    check(phone.evaluate('matchMedia("(pointer:coarse)").matches'), 'tablet emulation uses a touch pointer')
    check(not phone.locator('.button:visible, .icon-button:visible').evaluate_all(
        '(items)=>items.filter(e=>e.getBoundingClientRect().height < 43.5).length'), 'tablet actions and Git gear retain 44px targets')
    check(phone.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), 'expanded tablet project fits without horizontal scroll')
    touch.close()

    nojs = browser.new_context(storage_state=auth, java_script_enabled=False, viewport={'width': 390, 'height': 844})
    fallback = nojs.new_page()
    fallback.goto(base + '/index.php?page=projects')
    expect(fallback.locator('.project-card[open]')).to_have_count(0)
    fallback.locator('#project-1 > summary').click()
    fallback.locator('#project-1 .task-create > summary').click()
    fallback.locator('#project-1').get_by_label('Nuovo task', exact=True).fill('Task senza JavaScript')
    with fallback.expect_navigation():
        fallback.get_by_role('button', name='+ Aggiungi task', exact=True).click()
    fallback.locator('#project-1 > summary').click()
    expect(fallback.locator('#project-1 .project-next')).to_contain_text('Task senza JavaScript')
    check(True, 'native project disclosure and task creation work without JavaScript')
    nojs.close()
    blocked = browser.new_context(storage_state=auth)
    blocked.add_init_script("Object.defineProperty(window, 'sessionStorage', {get() {throw new Error('Unavailable')}})")
    isolated = blocked.new_page()
    isolated.goto(base + '/index.php?page=projects#project-1')
    expect(isolated.locator('#project-1 .project-next')).to_be_visible()
    isolated.locator('#project-1 > summary').click()
    expect(isolated.locator('#project-1 .project-next')).not_to_be_visible()
    check(True, 'blocked storage preserves fragment navigation and native controls')
    blocked.close()
    check(not errors, 'no JavaScript errors across sections')
    browser.close()
print(f'{passed} compact UI checks passed. Screenshots: {artifacts}', flush=True)
