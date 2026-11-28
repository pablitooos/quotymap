#!/usr/bin/env python3
"""Editable saved descriptions and structured projects; disposable app only."""
import os,pathlib,re
from urllib.parse import urlencode
from playwright.sync_api import sync_playwright,expect
base=os.environ.get('PREVENTIVI_TEST_BASE_URL','').rstrip('/')
if os.environ.get('PREVENTIVI_TEST_DISPOSABLE')!='1' or not os.environ.get('PREVENTIVI_TEST_APP_DIR','').startswith('/tmp/preventivi-qa-'):raise SystemExit('Isolated runner required')
artifacts=pathlib.Path('/tmp/preventivi-qa-artifacts/library');artifacts.mkdir(parents=True,exist_ok=True);passed=0
def check(ok,label):
 global passed
 assert ok,label
 passed+=1;print('PASS',label,flush=True)
with sync_playwright() as p:
 browser=p.chromium.launch();page=browser.new_page(viewport={'width':1440,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 def visit(route,**params):page.goto(base+'/index.php?'+urlencode({'page':route,**params}))
 def save(label):
  with page.expect_navigation():page.get_by_role('button',name=label,exact=True).click()
 def post(action,**data):
  csrf=page.locator('[name="csrf"]').first.input_value()
  return page.request.post(base+'/index.php',data=urlencode({'action':action,'csrf':csrf,**data},doseq=True),headers={'Content-Type':'application/x-www-form-urlencoded'}).text()
 visit('dashboard');page.get_by_label('Il tuo nome').fill('QA');page.get_by_label('Email',exact=True).fill('qa@example.test');page.get_by_label(re.compile('Password')).fill('temporary-library-password-123');save('Crea il tuo spazio')
 visit('quotes');page.get_by_role('link',name='Gestisci voci').click();check('page=quote-items' in page.url,'saved descriptions reachable from quotes')
 page.get_by_label('Descrizione della voce').fill('Servizio originale');save('Aggiungi voce');expect(page.locator('.description-entry')).to_have_count(1);check(True,'manual description creation')
 post('save_client',name='Cliente QA')
 quote={'client_id':'1','number':'LIB-001','title':'Proposta esistente','status':'draft','issue_date':'2026-10-18','tax_rate':'22','item_description[]':['Servizio originale'],'item_quantity[]':['1'],'item_price[]':['100']}
 post('save_quote',**quote);visit('quote-items');page.get_by_role('link',name='Modifica',exact=True).click();page.get_by_label('Descrizione della voce').fill('Servizio corretto');save('Salva voce');expect(page.locator('.description-entry')).to_contain_text('Servizio corretto');check('Servizio originale' not in page.locator('.description-entry').inner_text(),'description rename replaces old suggestion')
 visit('quote',id=1);check('Servizio originale' in page.locator('.print-sheet').inner_text(),'existing quote unchanged after catalogue rename')
 post('save_quote',**{**quote,'id':'1'});visit('quotes',new=1);values=page.locator('#quote-description-history option').evaluate_all('(o)=>o.map(x=>x.value)');check('Servizio corretto' in values and 'Servizio originale' not in values,'saving an old quote does not restore renamed suggestion')
 visit('quote-items');page.once('dialog',lambda dialog:dialog.accept());save('Rimuovi');check(not page.locator('.description-entry').count(),'remove saved suggestion')
 post('save_quote',**{**quote,'id':'1','item_description[]':['Servizio corretto']});visit('quotes',new=1);check(not page.locator('#quote-description-history option').count(),'saving old text does not restore removed suggestion')
 visit('quote-items');page.get_by_label('Descrizione della voce').fill('Servizio corretto');save('Aggiungi voce');check(page.locator('.description-entry').count()==1,'explicitly adding a removed description restores it')
 html=post('delete_description',history_key='auth:ip:not-a-description');check('Voce non valida' in html,'catalogue cannot modify private settings namespaces')
 csrf=page.locator('[name="csrf"]').first.input_value();response=page.request.post(base+'/index.php',data=urlencode({'action':'save_description','csrf':'bad','description':'Forbidden'}),headers={'Content-Type':'application/x-www-form-urlencoded'});check('Sessione scaduta' in response.text(),'catalogue mutations require CSRF')
 for i in range(2):post('save_project',name=f'Progetto organizzato {i+1}',status='active',client_id='',description='Obiettivo: completare il sito e la documentazione.')
 post('save_task',project_id='1',title='Analisi iniziale',status='completed');post('save_task',project_id='1',title='Design interfaccia',status='in_progress');post('save_task',project_id='1',title='Pubblicazione',status='todo')
 visit('projects');card=page.locator('#project-1');card.locator(':scope > .project-summary').click();card.locator('.project-tasks > summary').click();expect(card.get_by_role('button',name='Elimina progetto',exact=True)).to_be_visible();expect(card.get_by_role('button',name='Elimina task',exact=True).first).to_be_visible();check(not card.locator('.project-more,.task-more').count(),'project deletion visible; task deletion available with task list');check(card.locator('progress').get_attribute('value')=='1' and card.locator('progress').get_attribute('max')=='3','project progress reflects completed tasks')
 expect(card.locator('.project-tasks .section-heading')).to_contain_text('2 aperti · 1 completati');check(True,'project task summary counts')
 check(not card.locator('.task-create').get_attribute('open') and not card.get_by_label('Nuovo task',exact=True).is_visible(),'new task form collapsed by default')
 card.locator('.task-create > summary').click();card.get_by_label('Nuovo task',exact=True).fill('Task aggiunto dal nuovo pannello')
 with page.expect_navigation():card.get_by_role('button',name='+ Aggiungi task',exact=True).click()
 card=page.locator('#project-1');check(card.locator('.task-description strong').all_text_contents().count('Task aggiunto dal nuovo pannello')==1,'expandable new task form saves')
 for width in [320,390,768,1440]:
  page.set_viewport_size({'width':width,'height':900})
  for route in ['projects','quote-items']:
   visit(route);check(page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),f'{route} fits {width}px');page.screenshot(path=str(artifacts/f'{route}-{width}.png'),full_page=True)
 check(not errors,'no JavaScript errors');browser.close()
print(f'{passed} library/layout checks passed')
