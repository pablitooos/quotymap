#!/usr/bin/env python3
"""T07: responsive navigation, empty states, populated dashboard. Disposable DB only."""
import os, pathlib, re
from urllib.parse import urlencode
from playwright.sync_api import sync_playwright, expect
base=os.environ.get('PREVENTIVI_TEST_BASE_URL','').rstrip('/')
if not base or os.environ.get('PREVENTIVI_TEST_DISPOSABLE')!='1': raise SystemExit('Disposable test instance required')
artifacts=pathlib.Path('/tmp/preventivi-qa-artifacts/t07');artifacts.mkdir(parents=True,exist_ok=True)
failures=[];passed=0

def check(condition,message):
 global passed
 if condition: passed+=1;print('PASS',message,flush=True)
 else:failures.append(message);print('FAIL',message,flush=True)
with sync_playwright() as p:
 browser=p.chromium.launch();page=browser.new_page(viewport={'width':1440,'height':1000},locale='it-IT');errors=[]
 page.on('pageerror',lambda e: errors.append(str(e)))
 def visit(route,**params):page.goto(base+'/index.php?'+urlencode({'page':route,**params}))
 def post(action,**data):
  csrf=page.locator('[name="csrf"]').first.input_value()
  response=page.request.post(base+'/index.php',data=urlencode({'action':action,'csrf':csrf,**data},doseq=True),headers={'Content-Type':'application/x-www-form-urlencoded'})
  assert response.ok and 'Operazione completata.' in response.text(),action
 def fits(message):check(page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'),message)
 visit('dashboard');page.get_by_label('Il tuo nome').fill('Admin QA');page.get_by_label('Email',exact=True).fill('qa@example.test');page.get_by_label(re.compile('Password')).fill('temporary-browser-password-123')
 with page.expect_navigation():page.get_by_role('button',name='Crea il tuo spazio').click()
 for width in [320,390,768,1440]:
  page.set_viewport_size({'width':width,'height':900});visit('dashboard')
  check(page.locator('.stats .stat h2').all_text_contents()==['0','0,00 €','0','0'],f'{width}px: empty dashboard counters')
  check(page.get_by_text('Il prossimo lavoro parte da qui.').is_visible() and page.get_by_text('Spazio ai prossimi obiettivi.').is_visible(),f'{width}px: dashboard empty states')
  fits(f'{width}px: empty dashboard fits viewport')
  for route,label in [('clients','Clienti'),('quotes','Preventivi'),('projects','Progetti'),('settings','Impostazioni'),('dashboard','Panoramica')]:
   page.locator('.sidebar nav').get_by_role('link',name=label,exact=True).click()
   check('page='+route in page.url and page.locator('.sidebar nav a.active').inner_text().strip().endswith(label),f'{width}px: navigation {label}')
   fits(f'{width}px: {label} fits viewport')
   check(page.locator('.sidebar nav [aria-current="page"]').count()==1,f'{width}px: {label} current section announced')
   empty_text={'clients':'Nessun cliente ancora.','quotes':'Nessuna proposta ancora.','projects':'Fai spazio al prossimo progetto.'}.get(route)
   if empty_text:check(page.get_by_text(re.compile(re.escape(empty_text))).is_visible(),f'{width}px: {label} empty state')
  check(page.get_by_role('button',name='Esci dall’account').is_visible(),f'{width}px: logout available')
  page.screenshot(path=str(artifacts/f'empty-{width}.png'),full_page=True)
 # All writes go through the disposable app with its own cookie/CSRF token.
 post('save_client',name='Cliente dimostrativo',company='Studio QA',email='client@example.test')
 post('save_quote',client_id='1',number='QA-ACCEPTED',title='Proposta estesa '+'RiferimentoProgetto'*5,status='accepted',issue_date='2026-10-18',tax_rate='22',**{'item_description[]':'Consulenza','item_quantity[]':'1','item_price[]':'1234567.89'})
 post('save_quote',client_id='1',number='QA-DRAFT',title='Bozza da non sommare',status='draft',issue_date='2026-10-18',tax_rate='22',**{'item_description[]':'Sviluppo','item_quantity[]':'1','item_price[]':'999'})
 for status in ['active','completed','paused']:post('save_project',client_id='1',name='Progetto '+status+' '+('CodiceLungo'*6),status=status,description='Descrizione progetto dimostrativo')
 post('save_task',project_id='1',title='Task con scadenza',due_date='2026-10-20')
 post('save_task',project_id='1',title='Task senza scadenza')
 post('save_task',project_id='1',title='Task già concluso')
 post('toggle_task',id='3')
 for width in [320,390,768,1440]:
  page.set_viewport_size({'width':width,'height':900});visit('dashboard')
  check(page.locator('.stats .stat h2').all_text_contents()==['1','1.506.172,83 €','1','2'],f'{width}px: populated aggregates exclude drafts and inactive projects/completed tasks')
  fits(f'{width}px: populated dashboard fits viewport')
  todo=page.locator('.grid-2 > section').nth(1)
  check(todo.locator('.task-row strong').all_text_contents()==['Task con scadenza','Task senza scadenza'],f'{width}px: tasks sorted by due date, completed excluded')
  check(page.locator('.badge.accepted').is_visible() and page.locator('.badge.draft').is_visible(),f'{width}px: recent quote statuses visible')
  page.screenshot(path=str(artifacts/f'dashboard-{width}.png'),full_page=True)
  page.get_by_role('link',name=re.compile('Proposta estesa')).click();check('page=quote' in page.url,f'{width}px: dashboard opens quote')
  check(page.locator('.sidebar nav a.active').inner_text().strip().endswith('Preventivi'),f'{width}px: quote highlights Preventivi navigation')
  fits(f'{width}px: quote detail fits viewport')
  for route in ['clients','quotes','projects','settings']:
   visit(route);fits(f'{width}px: populated {route} fits viewport')
  visit('projects');page.screenshot(path=str(artifacts/f'projects-{width}.png'),full_page=True)
 # Exercise the mobile logout instead of merely checking its CSS visibility.
 page.set_viewport_size({'width':390,'height':844});visit('dashboard')
 logout=page.get_by_role('button',name='Esci dall’account')
 if logout.is_visible():
  with page.expect_navigation():logout.click()
  check(page.get_by_role('heading',name='Bentornato.').is_visible(),'mobile logout returns to login')
  visit('dashboard');check(page.get_by_role('heading',name='Bentornato.').is_visible(),'logged-out dashboard requires login')
 check(not errors,'no JavaScript errors')
 browser.close()
print(f'{passed} checks passed; {len(failures)} failed. Artifacts: {artifacts}',flush=True)
if failures:raise SystemExit('\n'.join(failures))
