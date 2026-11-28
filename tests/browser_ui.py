#!/usr/bin/env python3
"""Task-first projects and shared list interactions; disposable instance only."""
import os
import pathlib
import re
import subprocess
from urllib.parse import urlencode
from playwright.sync_api import sync_playwright, expect

base = os.environ.get('PREVENTIVI_TEST_BASE_URL', '').rstrip('/')
app = pathlib.Path(os.environ.get('PREVENTIVI_TEST_APP_DIR', '/nonexistent')).resolve()
if os.environ.get('PREVENTIVI_TEST_DISPOSABLE') != '1' or not str(app).startswith('/tmp/preventivi-qa-'):
    raise SystemExit('Isolated runner required')
artifacts = pathlib.Path('/tmp/preventivi-qa-artifacts/ui')
artifacts.mkdir(parents=True, exist_ok=True)
passed = 0


def check(condition, label):
    global passed
    assert condition, label
    passed += 1
    print('PASS', label, flush=True)


def sql(query):
    source = "define('STUDIO_APP',true);require getenv('PREVENTIVI_TEST_APP_DIR').'/app/bootstrap.php';db()->exec(stream_get_contents(STDIN));"
    subprocess.run(['php', '-r', source], input=query, text=True, check=True, capture_output=True)


with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={'width': 1440, 'height': 1100}, locale='it-IT')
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
    page.get_by_label('Email', exact=True).fill('ui@example.test')
    page.get_by_label(re.compile('Password')).fill('temporary-ui-password-123')
    with page.expect_navigation():
        page.get_by_role('button', name='Crea il tuo spazio').click()
    visit('projects')
    check(not page.locator('[data-list-toolbar]').is_visible(), 'empty list does not expose inactive search')
    for name, company, email in [('Sofia Bianchi', 'Atelier Bianchi', 'sofia@example.test'), ('Marco Verdi', 'Studio Verdi', 'marco@example.test')]:
        post('save_client', name=name, company=company, email=email, phone='0123456789')
    for number, title, status in [('PRE-2026-001', 'Nuova identità digitale', 'accepted'), ('PRE-2026-002', 'Consulenza e sviluppo', 'draft')]:
        post('save_quote', client_id='1', number=number, title=title, status=status, issue_date='2026-11-12', tax_rate='22',
             **{'item_description[]': ['Design e sviluppo'], 'item_quantity[]': ['1'], 'item_price[]': ['2400']})
    for name, status, client, date in [('Sito Atelier Bianchi', 'active', '1', '2026-01-01'),
                                        ('Il mio prossimo progetto', 'active', '', ''),
                                        ('Archivio fotografico', 'completed', '', ''),
                                        ('Portfolio Studio Verdi', 'paused', '2', '')]:
        post('save_project', name=name, status=status, client_id=client, due_date=date,
             description='Un’esperienza chiara, curata e semplice da usare.')
    for title, status, due in [('Preparare i contenuti', 'todo', '2026-10-20'), ('Rifinire le pagine principali', 'in_progress', ''),
                                ('Verificare la versione mobile', 'todo', ''), ('Pubblicare il nuovo sito', 'todo', ''),
                                ('Definire la direzione visiva', 'completed', ''), ('Attività rimossa', 'todo', '')]:
        post('save_task', project_id='1', title=title, status=status, due_date=due)
    post('save_task', project_id='3', title='Selezionare le fotografie', status='completed')
    sql("INSERT INTO project_repositories(project_id,owner,repo,roadmap_path,last_error) VALUES(1,'atelier','sito','', 'Sincronizzazione non disponibile.');"
        "INSERT INTO roadmap_task_links(task_id,project_id,external_id,is_missing,position) VALUES(2,1,'T01',0,1),(6,1,'T99',1,9);")
    visit('projects')
    card = page.locator('#project-1')
    card.locator(':scope > .project-summary').click()
    check(page.locator('.project-card').evaluate_all('(cards)=>cards.map(card=>card.id)').index('project-1') == 0,
          'active projects with nearest due date appear before paused and completed projects')
    expect(card.locator('.project-remaining strong')).to_have_text('4')
    check(card.locator('progress').get_attribute('value') == '1' and card.locator('progress').get_attribute('max') == '5',
          'remaining work and progress exclude missing roadmap tasks')
    expect(card.locator('.project-progress strong')).to_have_text('20%')
    check(card.locator('.project-next strong').all_text_contents() == ['Rifinire le pagine principali', 'Preparare i contenuti', 'Verificare la versione mobile'],
          'preview prioritizes work in progress, then due dates; completed and missing tasks excluded')
    check(card.locator('.project-next').bounding_box()['y'] < card.locator('.project-git').bounding_box()['y'],
          'next tasks appear before Git configuration')
    expect(card.locator('.project-deadline')).to_contain_text('Scaduto il 01/01/2026')
    expect(card.locator('.repository-error')).to_be_visible()
    check(card.locator('.repository-settings > summary').inner_text() == '' and card.locator('.repository-settings > summary svg').count() == 1,
          'Git settings render as an accessible gear icon')
    card.locator('.repository-settings > summary').focus()
    page.keyboard.press('Enter')
    expect(card.get_by_label('Proprietario / organizzazione')).to_be_visible()
    check(True, 'gear opens the existing Git form with keyboard')
    page.keyboard.press('Enter')
    expect(card.get_by_label('Proprietario / organizzazione')).not_to_be_visible()
    card.locator('.project-tasks > summary').click()
    imported = card.locator('.task-editor').filter(has_text='Rifinire le pagine principali')
    check(imported.locator('form').count() == 0, 'imported task remains read-only in expanded list')
    manual = card.locator('.task-editor').filter(has_text='Preparare i contenuti')
    manual.get_by_label('Stato task').select_option('completed')
    with page.expect_navigation():
        manual.get_by_role('button', name='Aggiorna stato').click()
    expect(card.locator('.project-remaining strong')).to_have_text('3')
    check(True, 'manual task update refreshes residual count and progress')
    card.locator('.task-create > summary').click()
    card.get_by_label('Nuovo task', exact=True).fill('Controllare accessibilità e contrasto')
    with page.expect_navigation():
        card.get_by_role('button', name='+ Aggiungi task', exact=True).click()
    expect(card.locator('.project-remaining strong')).to_have_text('4')
    check(True, 'new task can be added independently of full task list')
    expect(page.locator('#project-2 .project-remaining strong')).to_have_text('0')
    page.locator('#project-2 > .project-summary').click()
    page.locator('#project-3 > .project-summary').click()
    expect(page.locator('#project-2 .project-next')).to_contain_text('Nessun task ancora')
    expect(page.locator('#project-3 .project-progress strong')).to_have_text('100%')
    expect(page.locator('#project-3 .project-clear')).to_be_visible()
    check(True, 'empty and all-completed projects have distinct honest states')

    for route, query, visible in [('projects', 'BIANCHI sito', 'Sito Atelier'), ('clients', 'SOFIA', 'Sofia Bianchi'), ('quotes', 'identita', 'Nuova identità')]:
        visit(route)
        page.locator('[data-list-search]').fill(query)
        expect(page.locator('[data-list-item]:visible')).to_have_count(1)
        expect(page.locator('[data-list-item]:visible')).to_contain_text(visible)
        check(True, route + ' search matches case, accents and multiple words')
        if route != 'clients':
            page.locator('[data-list-filter]').select_option('paused' if route == 'projects' else 'draft')
            expect(page.locator('[data-list-item]:visible')).to_have_count(0)
            check(True, route + ' state filter combines with query')
        page.locator('[data-list-search]').fill('nessuna corrispondenza xyz')
        expect(page.locator('[data-list-empty]')).to_be_visible()
        page.get_by_role('button', name='Azzera filtri').click()
        expect(page.locator('[data-list-empty]')).not_to_be_visible()
        check(page.locator('[data-list-item]:visible').count() == (4 if route == 'projects' else 2), route + ' reset restores full list')
        check(page.locator('[data-list-search]').evaluate('(e)=>document.activeElement===e'), route + ' reset returns focus to search')
    visit('dashboard')
    page.locator('.stat-link').first.click()
    check('page=clients' in page.url, 'dashboard metrics navigate to their section')
    visit('dashboard')
    page.locator('.dashboard-task-link').first.click()
    check(page.url.endswith('#project-1'), 'dashboard task navigates directly to its project')

    for width in [320, 390, 768, 1440]:
        page.set_viewport_size({'width': width, 'height': 1000})
        for route, params in [('dashboard', {}), ('projects', {}), ('clients', {}), ('quotes', {}), ('quotes', {'new': 1}),
                              ('quote-items', {}), ('settings', {}), ('quote', {'id': 1})]:
            visit(route, **params)
            check(page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), f'{route} {params} fits {width}px')
            check(page.locator('.sidebar [aria-current="page"]').count() == 1, f'{route} active navigation announced at {width}px')
            page.screenshot(path=str(artifacts / f'{route}{"-form" if params.get("new") else ""}-{width}.png'), full_page=True)
        visit('projects')
        card.locator('.repository-settings > summary').click()
        check(page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), f'expanded Git settings fit {width}px')
        card.locator('.project-tasks > summary').click()
        check(page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), f'expanded tasks fit {width}px')
        page.screenshot(path=str(artifacts / f'expanded-{width}.png'), full_page=True)
        page.locator('[data-list-search]').fill('nessuna corrispondenza xyz')
        expect(page.locator('.project-card:visible')).to_have_count(0)
        check(True, f'filter hides project cards even with flex display at {width}px')
    nojs = browser.new_context(java_script_enabled=False, storage_state=page.context.storage_state(), viewport={'width': 390, 'height': 900})
    fallback = nojs.new_page()
    fallback.goto(base + '/index.php?page=projects')
    expect(fallback.locator('.project-card:visible')).to_have_count(4)
    check(not fallback.locator('[data-list-toolbar]').is_visible(), 'without JavaScript lists remain available without inactive filters')
    fallback.locator('#project-1 > .project-summary').click()
    fallback.locator('#project-1 .repository-settings > summary').click()
    expect(fallback.locator('#project-1').get_by_label('Proprietario / organizzazione')).to_be_visible()
    fallback.locator('#project-1 .project-tasks > summary').click()
    expect(fallback.locator('#project-1 .task-editor').first).to_be_visible()
    check(True, 'Git gear and tasks are usable without JavaScript')
    nojs.close()
    check(not errors, 'no JavaScript errors across sections and forms')
    browser.close()
print(f'{passed} UI checks passed. Screenshots: {artifacts}', flush=True)
