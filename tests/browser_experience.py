#!/usr/bin/env python3
"""Responsive 3D workspace and PWA behavior, against disposable data only."""
import os
import pathlib
import re
from urllib.parse import quote, urlencode, urlparse
from playwright.sync_api import sync_playwright, expect

app = pathlib.Path(os.environ.get('PREVENTIVI_TEST_APP_DIR', '/nonexistent')).resolve()
assert os.environ.get('PREVENTIVI_TEST_DISPOSABLE') == '1' and str(app).startswith('/tmp/preventivi-qa-')
base = os.environ['PREVENTIVI_TEST_BASE_URL'].rstrip('/')
artifacts = pathlib.Path('/tmp/preventivi-qa-artifacts/experience')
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
        csrf = page.locator('[name=csrf]').first.input_value()
        response = page.request.post(base + '/index.php', data=urlencode({'action': action, 'csrf': csrf, **data}, doseq=True),
                                     headers={'Content-Type': 'application/x-www-form-urlencoded'})
        assert response.ok and 'Operazione completata.' in response.text(), action

    visit('dashboard')
    expect(page.locator('[name=password]')).to_have_attribute('autocomplete', 'new-password')
    page.get_by_label('Il tuo nome').fill('Studio Demo')
    page.get_by_label('Email', exact=True).fill('experience@example.test')
    page.get_by_label(re.compile('Password')).fill('temporary-experience-password-123')
    with page.expect_navigation():
        page.get_by_role('button', name='Crea il tuo spazio').click()
    post('save_client', name='Sofia Bianchi', company='Atelier Bianchi', email='sofia@example.test', phone='+39 123456789')
    post('save_quote', client_id='1', number='PRE-2026-001', title='Identità digitale Atelier', status='accepted', issue_date='2026-11-18', tax_rate='22',
         **{'item_description[]': ['Design e sviluppo'], 'item_quantity[]': ['1'], 'item_price[]': ['2400']})
    for name in ['Sito Atelier Bianchi', 'Nuova collezione', 'Portfolio fotografico']:
        post('save_project', name=name, status='active', client_id='1', description='Dalla prima idea al lancio.', due_date='2026-12-20')
    post('save_task', project_id='1', title='Preparare i contenuti', status='in_progress')

    routes = [('dashboard', {}), ('clients', {}), ('clients', {'edit': 1}), ('quotes', {}), ('quotes', {'edit': 1}),
              ('projects', {}), ('projects', {'new': 1}), ('settings', {}), ('quote-items', {}), ('quote', {'id': 1})]
    for width in [320, 390, 768, 1024, 1440]:
        page.set_viewport_size({'width': width, 'height': 900})
        for route, params in routes:
            visit(route, **params)
            check(page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), f'{route} {params} fits {width}px')
            if route != 'quote':
                scene = page.locator('.page-header .motion-scene')
                expect(scene).to_have_attribute('aria-hidden', 'true')
                check(scene.evaluate('(e)=>getComputedStyle(e).pointerEvents') == 'none', f'{route} ornament cannot intercept controls at {width}px')
        visit('dashboard')
        page.wait_for_timeout(750)
        page.screenshot(path=str(artifacts / f'dashboard-{width}.png'), full_page=True)
        visit('projects')
        page.locator('#project-1').evaluate('(e)=>e.open=true')
        page.wait_for_timeout(750)
        page.evaluate('window.scrollTo(0,0)')
        page.screenshot(path=str(artifacts / f'projects-{width}.png'), full_page=True)

    page.set_viewport_size({'width': 1440, 'height': 900})
    visit('dashboard')
    scene = page.locator('.page-header .motion-scene')
    check(page.evaluate('document.getAnimations().length === 0'), 'workspace has no automatic entrance or looping animations')
    check(scene.locator('.motion-document-front').evaluate('(e)=>getComputedStyle(e).animationName') == 'none', 'header illustration remains still while idle')
    page.emulate_media(reduced_motion='reduce')
    expect(page.locator('html')).to_have_attribute('data-motion', 'reduced')
    check(True, 'live reduced-motion preference is reflected in the page')
    check(page.evaluate('document.getAnimations().length === 0'), 'live reduced-motion leaves no running animation')
    page.emulate_media(reduced_motion='no-preference')
    page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
    page.evaluate('document.querySelector(".main").style.minHeight="3000px"; window.scrollTo(0, 2000)')
    check(page.locator('.motion-document-front').evaluate('(e)=>getComputedStyle(e).animationName') == 'none', 'scrolling does not restart illustration motion')

    visit('clients', edit=1)
    expect(page.locator('[name=phone]')).to_have_attribute('type', 'tel')
    check(True, 'phone editor requests a telephone keyboard')
    visit('quotes', edit=1)
    page.set_viewport_size({'width': 390, 'height': 844})
    page.locator('#add-item').click()
    page.locator('[name="item_description[]"]').last.fill('Consulenza aggiuntiva')
    page.locator('[name="item_price[]"]').last.fill('100')
    expect(page.locator('#grand-total')).to_have_text('3.050,00 €')
    check(True, 'mobile quote editor retains dynamic rows and real totals')

    visit('dashboard')
    check(page.title() == 'Panoramica · Studio', 'page title identifies the current workspace section')
    page.evaluate("navigator.serviceWorker.ready.then(() => navigator.serviceWorker.controller || new Promise(r => navigator.serviceWorker.addEventListener('controllerchange', r, {once:true})))")
    # A sibling install owns its own cache and must survive activation here.
    sibling = 'studio-static-' + quote(urlparse(base).path + '-sibling', safe='') + ':1'
    page.evaluate('(key)=>caches.open(key)', sibling)
    page.evaluate("navigator.serviceWorker.getRegistration().then(r => r.unregister())")
    page.reload()
    page.evaluate('navigator.serviceWorker.ready')
    caches = page.evaluate('caches.keys()')
    check(sibling in caches, 'PWA activation preserves a sibling installation cache')
    current = page.evaluate(r"async () => { const keys=await caches.keys(); const own=keys.find(k => k.startsWith('studio-static-' + encodeURIComponent(new URL('.',location.href).pathname.replace(/\/$/,'') || '/') + ':')); return own ? (await (await caches.open(own)).keys()).map(r=>r.url) : []; }")
    check(len(current) >= 6 and all('/assets/' in url for url in current), 'PWA cache contains only public assets')

    context.set_offline(True)
    expect(page.locator('[data-connection-status]')).to_contain_text('Sei offline')
    expect(page.locator('.stat h2').first).to_have_text('1')
    check(True, 'connection notice preserves the currently displayed business data')
    page.reload()
    expect(page.get_by_role('heading', name='Sei offline')).to_be_visible()
    expect(page.locator('a')).to_have_text('Riprova')
    check(page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'offline PWA shell fits mobile')
    page.screenshot(path=str(artifacts / 'offline-mobile.png'), full_page=True)
    context.set_offline(False)
    page.locator('a').click()
    expect(page.locator('.stats')).to_be_visible()
    context.set_offline(True)
    expect(page.locator('[data-connection-status]')).to_be_visible()
    context.set_offline(False)
    expect(page.locator('[data-connection-status]')).to_contain_text('Connessione ripristinata')
    check(True, 'PWA recovers navigation and announces reconnection')

    page.evaluate("""() => {
      window.installCalls=0;
      const event=new Event('beforeinstallprompt', {cancelable:true});
      event.prompt=async()=>{window.installCalls++};
      event.userChoice=Promise.resolve({outcome:'dismissed'});
      window.dispatchEvent(event);
    }""")
    expect(page.locator('[data-pwa-install]')).to_be_visible()
    page.locator('[data-pwa-install]').click()
    check(page.evaluate('window.installCalls') == 1, 'PWA installation requires an explicit click')
    expect(page.locator('[data-pwa-install]')).to_be_hidden()

    auth = context.storage_state()
    touch = browser.new_context(storage_state=auth, viewport={'width': 768, 'height': 1024}, has_touch=True, is_mobile=True)
    tab = touch.new_page()
    tab.goto(base + '/index.php?page=projects')
    targets = tab.locator('.page-header .button, .project-summary').evaluate_all('(es)=>es.map(e=>e.getBoundingClientRect().height)')
    check(all(height >= 44 for height in targets), 'tablet primary actions have 44px touch targets')
    touch.close()

    standalone = browser.new_context(storage_state=auth, viewport={'width': 390, 'height': 844})
    standalone.add_init_script("const original=window.matchMedia.bind(window); window.matchMedia=q=>q==='(display-mode: standalone)'?{matches:true,addEventListener(){}}:original(q)")
    tab = standalone.new_page()
    tab.goto(base + '/index.php?page=dashboard')
    expect(tab.locator('html')).to_have_attribute('data-standalone', '')
    expect(tab.locator('[data-pwa-install]')).to_be_hidden()
    check(True, 'standalone detection hides redundant install action')
    standalone.close()

    nojs = browser.new_context(storage_state=auth, java_script_enabled=False, viewport={'width': 390, 'height': 844})
    tab = nojs.new_page()
    tab.goto(base + '/index.php?page=projects')
    tab.locator('#project-1 > summary').click()
    expect(tab.locator('#project-1 .project-next')).to_be_visible()
    check(tab.locator('.motion-document-front').evaluate('(e)=>getComputedStyle(e).animationName') == 'none', 'without JS project controls work and the scene stays static')
    nojs.close()
    check(not errors, 'no application JavaScript errors')
    context.close()
    browser.close()
print(f'{passed} checks passed')
