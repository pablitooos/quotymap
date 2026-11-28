#!/usr/bin/env python3
"""Project width, persistent quote descriptions and branding. Isolated app only."""
import os,pathlib,re,subprocess
from urllib.parse import urlencode,urljoin
from playwright.sync_api import sync_playwright,expect
base=os.environ.get('PREVENTIVI_TEST_BASE_URL','').rstrip('/');app=pathlib.Path(os.environ.get('PREVENTIVI_TEST_APP_DIR',''))
if os.environ.get('PREVENTIVI_TEST_DISPOSABLE')!='1' or not str(app).startswith('/tmp/preventivi-qa-'):raise SystemExit('Isolated runner required')
artifacts=pathlib.Path('/tmp/preventivi-qa-artifacts/refinements');artifacts.mkdir(parents=True,exist_ok=True)
passed=0
def check(ok,label):
 global passed
 assert ok,label
 passed+=1;print('PASS',label,flush=True)
logo=subprocess.check_output(['php','-r',"$im=imagecreatetruecolor(300,90);imagefill($im,0,0,imagecolorallocate($im,255,255,255));imagestring($im,5,15,35,'LOGO AZIENDALE',imagecolorallocate($im,22,136,120));imagepng($im);"])
with sync_playwright() as p:
 browser=p.chromium.launch();page=browser.new_page(viewport={'width':1440,'height':1000},locale='it-IT');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 def visit(route,**params):page.goto(base+'/index.php?'+urlencode({'page':route,**params}))
 def save(label):
  with page.expect_navigation():page.get_by_role('button',name=label,exact=True).click()
 def post(action,**data):
  token=page.locator('[name="csrf"]').first.input_value()
  response=page.request.post(base+'/index.php',data=urlencode({'action':action,'csrf':token,**data},doseq=True),headers={'Content-Type':'application/x-www-form-urlencoded'})
  return response.text()
 visit('dashboard');favicon=page.locator('link[rel="icon"]');check(favicon.get_attribute('href')=='assets/favicon.webp','favicon configured on login/setup')
 response=page.request.get(urljoin(base+'/',favicon.get_attribute('href')));check(response.ok and response.body()[0:4]==b'RIFF','local WebP favicon available')
 page.get_by_label('Il tuo nome').fill('Admin QA');page.get_by_label('Email',exact=True).fill('qa@example.test');page.get_by_label(re.compile('Password')).fill('temporary-refinements-password-123');save('Crea il tuo spazio')
 post('save_project',name='Primo progetto personale',client_id='',quote_id='',status='active')
 visit('projects')
 for width in [320,390,768,1440]:
  page.set_viewport_size({'width':width,'height':900})
  check(page.evaluate('''() => {const main=document.querySelector('.main'),card=document.querySelector('.project-card'),css=getComputedStyle(main);const usable=main.clientWidth-parseFloat(css.paddingLeft)-parseFloat(css.paddingRight);return Math.abs(card.getBoundingClientRect().width-usable)<2;}'''),f'{width}px: one project uses entire content width')
 post('save_project',name='Secondo progetto',client_id='',quote_id='',status='active');visit('projects')
 check(page.locator('.project-card').evaluate_all('(cards)=>cards[1].getBoundingClientRect().left>cards[0].getBoundingClientRect().left'),'multiple projects share desktop grid')
 visit('clients',new=1);page.get_by_label('Nome / referente').fill('Cliente QA');save('Salva cliente')
 quote={'client_id':'1','number':'HISTORY-001','title':'Preventivo storico','status':'draft','issue_date':'2026-10-18','tax_rate':'22','item_description[]':['Consulenza web','Design <logo> "aziendale"'],'item_quantity[]':['1','2'],'item_price[]':['100','50']}
 html=post('save_quote',**quote);check('Operazione completata' in html,'quote with historical descriptions saved')
 visit('quotes',new=1);values=page.locator('#quote-description-history option').evaluate_all('(options)=>options.map(o=>o.value)')
 check(values==['Consulenza web','Design <logo> "aziendale"'],'descriptions escaped and suggested on later quote')
 # Simulate a pre-existing quote line saved before history was introduced.
 legacy="define('STUDIO_APP',true);require getenv('PREVENTIVI_TEST_APP_DIR').'/app/bootstrap.php';db()->exec(\"INSERT INTO quote_items(quote_id,description,quantity,unit_price) VALUES(1,'Voce precedente allo storico',1,0)\");db()->beginTransaction();remember_existing_quote_descriptions();db()->commit();"
 subprocess.run(['php','-r',legacy],check=True)
 visit('quotes',new=1)
 check('Voce precedente allo storico' in page.locator('#quote-description-history option').evaluate_all('(options)=>options.map(o=>o.value)'),'existing quote lines imported into history without a schema migration')
 check(page.locator('[name="item_description[]"]').get_attribute('data-history-list')=='quote-description-history','first description input connected to history')
 page.locator('#add-item').click();check(page.locator('[name="item_description[]"]').nth(1).get_attribute('data-history-list')=='quote-description-history','dynamic description input connected to history')
 page.locator('[name="item_description[]"]').first.fill('Consulenza web');page.locator('[name="item_price[]"]').first.fill('125');page.locator('[name="item_description[]"]').nth(1).fill('Nuova voce libera');page.get_by_label('Titolo',exact=True).fill('Richiamo descrizioni');page.get_by_label('Numero preventivo',exact=True).fill('HISTORY-002');save('Salva preventivo');check('HISTORY-002' in page.content(),'reused descriptions remain editable with independent price')
 post('save_quote',**{**quote,'id':'1','item_description[]':['Testo aggiornato'],'item_quantity[]':['1'],'item_price[]':['1']})
 post('delete_quote',id='1');visit('quotes',new=1);values=page.locator('#quote-description-history option').evaluate_all('(options)=>options.map(o=>o.value)');check(all(v in values for v in ['Consulenza web','Design <logo> "aziendale"','Testo aggiornato','Nuova voce libera']),'history survives quote edits and deletion')
 post('save_quote',**{**quote,'number':'HISTORY-002','item_description[]':['Should never enter history'],'item_quantity[]':['1'],'item_price[]':['1']});visit('quotes',new=1);check('Should never enter history' not in page.locator('#quote-description-history option').evaluate_all('(options)=>options.map(o=>o.value)'),'failed quote save rolls back new history')
 post('save_quote',**{**quote,'number':'HISTORY-003','item_description[]':['consulenza   WEB'],'item_quantity[]':['1'],'item_price[]':['1']});visit('quotes',new=1);values=page.locator('#quote-description-history option').evaluate_all('(options)=>options.map(o=>o.value)');check(sum(v.lower().replace('   ',' ')== 'consulenza web' for v in values)==1,'history deduplicates casing and whitespace')
 visit('settings');page.get_by_label('File del logo').set_input_files({'name':'brand.png','mimeType':'image/png','buffer':logo});save('Carica logo')
 for width in [320,390,768,1440]:
  page.set_viewport_size({'width':width,'height':900});visit('projects');brand=page.locator('.sidebar .brand');expect(brand.locator('img')).to_be_visible()
  check(brand.locator('img').evaluate('(img)=>img.complete&&img.naturalWidth===300'),f'{width}px: uploaded sidebar logo loads')
  check('Studio' not in brand.inner_text(),f'{width}px: logo replaces Studio text')
  check(page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),f'{width}px: branded projects fit viewport')
  brand.click();check('page=dashboard' in page.url,f'{width}px: logo links to dashboard')
  visit('projects');page.screenshot(path=str(artifacts/f'projects-logo-{width}.png'),full_page=True)
 visit('settings');save('Rimuovi logo');check(page.locator('.sidebar .brand img').count()==0 and page.locator('.sidebar .brand').inner_text().strip()!='','removing logo restores readable fallback')
 check(not errors,'no JavaScript errors');browser.close()
print(f'{passed} refinement checks passed. Artifacts: {artifacts}')
