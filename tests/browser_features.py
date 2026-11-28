#!/usr/bin/env python3
"""Logo, personal projects, optional quote regression and task statuses. Disposable app only."""
import os,pathlib,re,subprocess
from urllib.parse import urlencode
from playwright.sync_api import sync_playwright,expect
base=os.environ.get('PREVENTIVI_TEST_BASE_URL','').rstrip('/');app=pathlib.Path(os.environ.get('PREVENTIVI_TEST_APP_DIR',''))
if os.environ.get('PREVENTIVI_TEST_DISPOSABLE')!='1' or not str(app).startswith('/tmp/preventivi-qa-'):raise SystemExit('Isolated runner required')
artifacts=pathlib.Path('/tmp/preventivi-qa-artifacts/features');artifacts.mkdir(parents=True,exist_ok=True)
passed=0
def check(condition,label):
 global passed
 assert condition,label
 passed+=1;print('PASS',label,flush=True)
logo=subprocess.check_output(['php','-r',"$im=imagecreatetruecolor(600,140);imagealphablending($im,false);imagesavealpha($im,true);imagefill($im,0,0,imagecolorallocatealpha($im,255,255,255,127));imagefilledrectangle($im,10,10,110,130,imagecolorallocate($im,22,136,120));imagestring($im,5,150,60,'STUDIO QA',imagecolorallocate($im,21,43,62));imagepng($im);"])
with sync_playwright() as p:
 browser=p.chromium.launch();page=browser.new_page(viewport={'width':1440,'height':1000},locale='it-IT');errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 def visit(route,**params):page.goto(base+'/index.php?'+urlencode({'page':route,**params}))
 def save(label):
  with page.expect_navigation():page.get_by_role('button',name=label,exact=True).click()
 def post(action,**data):
  token=page.locator('[name="csrf"]').first.input_value()
  return page.request.post(base+'/index.php',data=urlencode({'action':action,'csrf':token,**data}),headers={'Content-Type':'application/x-www-form-urlencoded'}).text()
 visit('dashboard');page.get_by_label('Il tuo nome').fill('Admin QA');page.get_by_label('Email',exact=True).fill('qa@example.test');page.get_by_label(re.compile('Password')).fill('temporary-features-password-123');save('Crea il tuo spazio')
 visit('projects',new=1);page.get_by_label('Nome progetto',exact=True).fill('Obiettivo personale');check(page.locator('[name="quote_id"]').is_disabled(),'personal project disables client quote selector');save('Salva progetto')
 expect(page.get_by_role('heading',name='Obiettivo personale',exact=True)).to_be_visible();check('Identificativo non valido' not in page.content(),'personal project without clients or quote saves')
 card=page.locator('.project-card').filter(has=page.get_by_role('heading',name='Obiettivo personale',exact=True));check(card.get_by_text('Personale',exact=True).is_visible(),'personal project listed with badge')
 card.locator(':scope > .project-summary').click();card.locator('.task-create > summary').click();card.get_by_label('Nuovo task',exact=True).fill('Scrivere idea');card.get_by_label('Stato iniziale').select_option('in_progress');save('+ Aggiungi task')
 card=page.locator('.project-card').first;card.locator('.project-tasks > summary').click();expect(card.locator('.badge').filter(has_text=re.compile('^In corso$'))).to_have_count(2);check(True,'task starts in progress')
 card.get_by_label('Stato task').select_option('completed');save('Aggiorna stato');expect(page.locator('.task-editor strong')).to_have_attribute('style','text-decoration:line-through');check(True,'task marked completed')
 visit('dashboard');check(page.locator('.stats .stat h2').all_text_contents()==['0','0,00 €','1','0'],'personal project counted and completed task excluded')
 visit('projects');page.locator('.project-tasks > summary').click();page.get_by_label('Stato task').select_option('in_progress');save('Aggiorna stato');visit('dashboard');check(page.locator('.stats .stat h2').all_text_contents()[-1]=='1','reopened in-progress task counted');check(page.locator('.grid-2 .badge.in_progress').is_visible(),'dashboard shows task progress')
 # A client project with the actual empty quote SELECT reproduces the original bug.
 visit('clients',new=1);page.get_by_label('Nome / referente').fill('Cliente QA');save('Salva cliente')
 visit('projects',new=1);page.get_by_label('Nome progetto',exact=True).fill('Progetto cliente senza preventivo');page.get_by_label('Cliente (facoltativo)').select_option(label='Cliente QA');save('Salva progetto');check(page.get_by_role('heading',name='Progetto cliente senza preventivo').is_visible(),'client project with blank quote saves without invalid ID error')
 # Personal projects cannot take a client quote through a crafted request.
 post('save_quote',client_id='1',number='FEATURES-001',title='Preventivo con logo',status='draft',issue_date='2026-10-18',tax_rate='22',**{'item_description[]':'Consulenza','item_quantity[]':'1','item_price[]':'100'})
 html=post('save_project',client_id='',quote_id='1',name='Invalid association',status='active');check('progetto personale non può' in html,'server rejects client quote on personal project')
 visit('projects');personal=page.locator('.project-card').filter(has=page.get_by_role('heading',name='Obiettivo personale',exact=True));personal.get_by_role('link',name='Modifica progetto').click();expect(page.get_by_label('Cliente (facoltativo)')).to_have_value('');page.get_by_label('Note del progetto').fill('Note personali aggiornate');save('Salva progetto');page.locator('#project-1 .project-notes > summary').click();check(page.get_by_text('Note personali aggiornate').is_visible(),'personal project edits preserve null client')
 # Upload actual bytes using the settings UI, then verify the authenticated PNG.
 visit('settings');page.get_by_label('Nome attività',exact=True).fill('Studio QA');save('Salva impostazioni')
 page.get_by_label('File del logo').set_input_files({'name':'company.png','mimeType':'image/png','buffer':logo});save('Carica logo');img=page.locator('.logo-preview img');expect(img).to_be_visible();check(img.evaluate('(image)=>image.complete&&image.naturalWidth===600&&image.naturalHeight===140'),'logo upload preserves proportions')
 response=page.request.get(__import__('urllib.parse',fromlist=['urljoin']).urljoin(base+'/',img.get_attribute('src')));check(response.headers.get('content-type')=='image/png' and response.body().startswith(b'\x89PNG'),'authenticated endpoint serves normalized PNG');old_files=list((app/'storage/logos').glob('*.png'));check(len(old_files)==1,'only generated PNG stored')
 page.get_by_label('File del logo').set_input_files({'name':'bad.svg','mimeType':'image/svg+xml','buffer':b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'});save('Carica logo');check('logo PNG, JPEG o WebP valido' in page.content() and old_files[0].exists(),'invalid upload rejected without replacing logo')
 page.get_by_label('File del logo').set_input_files({'name':'replacement.png','mimeType':'image/png','buffer':logo});save('Carica logo');check(not old_files[0].exists() and len(list((app/'storage/logos').glob('*.png')))==1,'logo replacement cleans up old file')
 visit('quote',id='1');expect(page.locator('.print-sheet .business-logo')).to_be_visible();page.emulate_media(media='print');check(page.locator('.business-logo').is_visible(),'logo visible in print media');page.pdf(path=str(artifacts/'preventivo-con-logo.pdf'),format='A4',prefer_css_page_size=True);page.screenshot(path=str(artifacts/'quote-logo-print.png'),full_page=True);check((artifacts/'preventivo-con-logo.pdf').stat().st_size>1000,'PDF with logo generated');page.emulate_media(media='screen')
 # Responsive project status controls and logo settings must remain within the page.
 for width in [320,390,768,1440]:
  page.set_viewport_size({'width':width,'height':900})
  for route in ['projects','settings']:
   visit(route);check(page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),f'{route} fits {width}px')
  visit('projects');page.screenshot(path=str(artifacts/f'projects-{width}.png'),full_page=True)
 visit('settings');save('Rimuovi logo');check(not page.locator('.logo-preview').count() and not list((app/'storage/logos').glob('*.png')),'logo removal clears setting and file')
 visit('quote',id='1');check(page.locator('.business-logo').count()==0,'quote remains printable without logo')
 check(not errors,'no JavaScript errors');browser.close()
print(f'{passed} feature checks passed. Artifacts: {artifacts}')
