#!/usr/bin/env python3
"""Visible description suggestions, keyboard/touch and dynamic rows. Disposable DB only."""
import os,re,pathlib
from urllib.parse import urlencode
from playwright.sync_api import sync_playwright,expect
base=os.environ.get('PREVENTIVI_TEST_BASE_URL','').rstrip('/')
if os.environ.get('PREVENTIVI_TEST_DISPOSABLE')!='1':raise SystemExit('Use isolated runner')
passed=0

def check(ok,message):
 global passed
 assert ok,message
 passed+=1;print('PASS',message,flush=True)
with sync_playwright() as p:
 browser=p.chromium.launch();context=browser.new_context(viewport={'width':1440,'height':1000},has_touch=True);page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 def visit(route,**params):page.goto(base+'/index.php?'+urlencode({'page':route,**params}))
 def post(action,**data):
  csrf=page.locator('[name="csrf"]').first.input_value()
  response=page.request.post(base+'/index.php',data=urlencode({'action':action,'csrf':csrf,**data}),headers={'Content-Type':'application/x-www-form-urlencoded'});assert response.ok
 visit('dashboard');page.get_by_label('Il tuo nome').fill('QA');page.get_by_label('Email',exact=True).fill('qa@example.test');page.get_by_label(re.compile('Password')).fill('temporary-autocomplete-password-123')
 with page.expect_navigation():page.get_by_role('button',name='Crea il tuo spazio').click()
 post('save_client',name='Cliente QA')
 for description in ['Consulenza web','Consulenza SEO','Révisione grafica','Design <logo> "aziendale"']:post('save_description',description=description)
 visit('quotes',new=1);description=page.locator('[name="item_description[]"]').first;popup=page.get_by_role('listbox',name='Descrizioni salvate')
 description.fill('cons');expect(popup).to_be_visible();expect(popup.get_by_role('option')).to_have_count(2);check(True,'typing immediately shows filtered suggestions')
 pathlib.Path('/tmp/preventivi-qa-artifacts/autocomplete').mkdir(parents=True,exist_ok=True);page.screenshot(path='/tmp/preventivi-qa-artifacts/autocomplete/desktop.png')
 popup.get_by_role('option',name='Consulenza web',exact=True).click();expect(description).to_have_value('Consulenza web');expect(popup).to_be_hidden();check(True,'mouse selection fills description')
 description.fill('cons');description.press('ArrowDown');description.press('Enter');expect(description).to_have_value('Consulenza SEO');check(description.get_attribute('aria-expanded')=='false','keyboard down/enter selects first suggestion')
 description.fill('cons');description.press('ArrowUp');description.press('Enter');expect(description).to_have_value('Consulenza web');check(True,'keyboard up selects last suggestion')
 description.fill('revision');expect(popup.get_by_role('option')).to_have_count(1);check(True,'case and accents normalized in search')
 description.press('Escape');expect(popup).to_be_hidden();check(True,'escape closes suggestions')
 description.fill('new description');expect(popup).to_be_hidden();check(description.input_value()=='new description','unmatched free text remains editable')
 description.fill('Design');popup.get_by_role('option').click();expect(description).to_have_value('Design <logo> "aziendale"');check(True,'suggestions use literal text without markup execution')
 page.locator('#add-item').click();second=page.locator('[name="item_description[]"]').nth(1);second.fill('SEO');expect(popup).to_be_visible();second.press('ArrowDown');second.press('Enter');expect(second).to_have_value('Consulenza SEO');check(True,'dynamic rows have automatic suggestions')
 second.fill('cons');page.get_by_label('Titolo',exact=True).click();expect(popup).to_be_hidden();check(True,'outside focus closes list')
 second.fill('cons');second.press('Tab');expect(popup).to_be_hidden();check(True,'tab closes list and preserves focus navigation')
 for width in [320,390,768,1440]:
  page.set_viewport_size({'width':width,'height':844});description.fill('cons');description.scroll_into_view_if_needed();expect(popup).to_be_visible()
  box=popup.bounding_box();check(box['x']>=0 and box['x']+box['width']<=width+1,f'{width}px: popup stays inside viewport')
  popup.get_by_role('option',name='Consulenza web',exact=True).tap();expect(description).to_have_value('Consulenza web');check(True,f'{width}px: touch selection works')
 check(not errors,'no JS errors');browser.close()
print(f'{passed} autocomplete checks passed')
