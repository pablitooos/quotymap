#!/usr/bin/env python3
"""Real Chromium quote workflow. Run only via tests/run-isolated.py."""
import os, pathlib, re
from playwright.sync_api import sync_playwright, expect
base=os.environ.get('PREVENTIVI_TEST_BASE_URL','').rstrip('/')
if not base or os.environ.get('PREVENTIVI_TEST_DISPOSABLE')!='1':raise SystemExit('Disposable test instance required')
artifacts=pathlib.Path(os.environ.get('PREVENTIVI_QA_ARTIFACTS','/tmp/preventivi-qa-artifacts'));artifacts.mkdir(parents=True,exist_ok=True)
def check(value,message):
 assert value,message
 print('PASS',message,flush=True)
with sync_playwright() as p:
 browser=p.chromium.launch()
 page=browser.new_page(viewport={'width':1440,'height':1000},locale='it-IT')
 errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
 def visit(name,**params):
  from urllib.parse import urlencode
  page.goto(base+'/index.php?'+urlencode({'page':name,**params}))
 def save(label):
  with page.expect_navigation():page.get_by_role('button',name=label,exact=True).click()
 def total(id,value):expect(page.locator('#'+id)).to_have_text(re.compile(re.escape(value)+r'\s*€'))
 visit('dashboard');page.get_by_label('Il tuo nome').fill('Admin QA');page.get_by_label('Email',exact=True).fill('qa@example.test');page.get_by_label(re.compile('Password')).fill('temporary-browser-password-123');save('Crea il tuo spazio')
 visit('clients',new=1);page.get_by_label('Nome / referente').fill('Cliente QA');page.get_by_label('Ragione sociale').fill('Azienda dimostrativa');save('Salva cliente')
 visit('quotes',new=1);page.get_by_label('Titolo',exact=True).fill('Proposta collaudo T05');page.locator('[name="status"]').select_option('accepted')
 body=page.locator('#quote-items tbody');row=body.locator('tr').first
 row.locator('[name="item_description[]"]').fill('Consulenza');row.locator('[name="item_quantity[]"]').fill('2');row.locator('[name="item_price[]"]').fill('100')
 page.locator('#add-item').click();expect(body.locator('tr')).to_have_count(2)
 row=body.locator('tr').nth(1);row.locator('[name="item_description[]"]').fill('Sviluppo');row.locator('[name="item_quantity[]"]').fill('3');row.locator('[name="item_price[]"]').fill('50')
 total('subtotal','350,00');total('tax-total','77,00');total('grand-total','427,00');check(True,'dynamic rows and VAT 22%')
 body.locator('tr').nth(1).locator('.remove-item').click();expect(body.locator('tr')).to_have_count(1);total('subtotal','200,00');check(True,'row removal recalculates totals')
 body.locator('.remove-item').click();expect(body.locator('tr')).to_have_count(1);expect(body.locator('[name="item_description[]"]')).to_have_value('');total('grand-total','0,00');check(True,'last row resets instead of disappearing')
 for i,qty in enumerate(['1.005','2.675','1.255']):
  if i:page.locator('#add-item').click()
  row=body.locator('tr').nth(i);row.locator('[name="item_description[]"]').fill('Voce decimale '+str(i+1));row.locator('[name="item_quantity[]"]').fill(qty);row.locator('[name="item_price[]"]').fill('1')
 total('subtotal','4,95');total('tax-total','1,09');total('grand-total','6,04');check(True,'half-cent rounding uses exact decimal arithmetic')
 page.locator('[name="tax_rate"]').fill('0');total('grand-total','4,95');page.locator('[name="tax_rate"]').fill('22.5');total('tax-total','1,11');total('grand-total','6,06');check(True,'zero and fractional VAT')
 page.locator('[name="tax_rate"]').fill('22');page.screenshot(path=str(artifacts/'quote-editor.png'),full_page=True);save('Salva preventivo')
 expect(page.get_by_text('6,04 €',exact=True)).to_be_visible();check(True,'saved server total agrees with browser')
 link=page.get_by_role('link',name=re.compile('PRE-')).first;link.click();expect(page.locator('.print-sheet')).to_contain_text('6,04 €')
 business=page.locator('.quote-business').bounding_box();recipient=page.locator('.quote-recipient').bounding_box()
 check(recipient['x']>business['x']+business['width'] and abs(recipient['y']-business['y'])<2,'recipient aligned to right of business beneath dates')
 page.set_viewport_size({'width':390,'height':900});check(page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),'quote fits mobile viewport')
 page.set_viewport_size({'width':1440,'height':1000})
 page.evaluate('() => {window.__printCalls=0;window.print=()=>{window.__printCalls++;};}');page.locator('[data-print]').click();check(page.evaluate('window.__printCalls')==1,'print button invokes browser printing')
 page.emulate_media(media='print');expect(page.locator('.sidebar')).to_be_hidden();expect(page.locator('[data-print]')).to_be_hidden();expect(page.locator('.print-sheet')).to_be_visible();check(True,'print media hides navigation and controls')
 check(page.locator('.quote-recipient').bounding_box()['x']>page.locator('.quote-business').bounding_box()['x'],'print preserves two columns')
 page.pdf(path=str(artifacts/'preventivo-t05.pdf'),format='A4',prefer_css_page_size=True,print_background=True)
 page.screenshot(path=str(artifacts/'quote-print.png'),full_page=True);check((artifacts/'preventivo-t05.pdf').stat().st_size>1000,'A4 PDF generated')
 # Expand the rendered document only; preserve database contents and test pagination.
 page.evaluate("""() => {const body=document.querySelector('.print-sheet tbody');const row=body.rows[0];for(let i=0;i<65;i++)body.append(row.cloneNode(true));}""")
 multi=artifacts/'preventivo-multipagina.pdf'
 page.pdf(path=str(multi),format='A4',prefer_css_page_size=True,print_background=True,display_header_footer=False)
 import subprocess
 text=subprocess.check_output(['pdftotext',str(multi),'-'],text=True)
 check('Pagina 1 di ' in text and 'Pagina 2 di ' in text and 'Studio - Preventivi e progetti' not in text and base not in text,'multipage PDF has page numbers without browser title or URL')
 page.emulate_media(media='screen');page.get_by_role('link',name='Modifica',exact=True).click();total('grand-total','6,04');expect(page.locator('#quote-items tbody tr')).to_have_count(3);check(True,'reopened quote preserves rows and totals')
 # Requests with precision beyond the supported units must fail on the server too.
 from urllib.parse import urlencode
 csrf=page.locator('[name="csrf"]').first.input_value()
 payload={'action':'save_quote','csrf':csrf,'client_id':'1','number':'INVALID-PRECISION','title':'Must not be saved','status':'draft','issue_date':'2026-10-18','tax_rate':'22','item_description[]':'Invalid row','item_quantity[]':'1','item_price[]':'1'}
 for field,value in [('item_quantity[]','0.0001'),('item_price[]','1.001'),('tax_rate','22.555')]:
  response=page.request.post(base+'/index.php',data=urlencode({**payload,field:value}),headers={'Content-Type':'application/x-www-form-urlencoded'})
  html=response.text()
  check('non valid' in html and 'INVALID-PRECISION' not in html,'server rejects unsupported precision for '+field)
 check(not errors,'no JavaScript errors: '+str(errors));browser.close()
print('Artifacts:',artifacts)
