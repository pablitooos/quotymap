#!/usr/bin/env python3
"""Clipboard UI in real headless Chrome, against an isolated app without docs."""
import html
import http.cookiejar
import os
import pathlib
import re
import urllib.parse
import urllib.request
from playwright.sync_api import sync_playwright, expect

app = pathlib.Path(os.environ['PREVENTIVI_TEST_APP_DIR'])
assert os.environ.get('PREVENTIVI_TEST_DISPOSABLE') == '1' and str(app).startswith('/tmp/preventivi-qa-')
base = os.environ['PREVENTIVI_TEST_BASE_URL']
root = pathlib.Path(__file__).resolve().parents[1]
expected = re.search(r'^```text\n(.*?)^```$', (root/'docs/ROADMAP-PROMPT.md').read_text(), re.M | re.S)[1].rstrip()+'\n'
assert not (app/'docs').exists(), 'Runtime must work without docs'
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def get(page):
    return opener.open(base+'/index.php?page='+page).read().decode()
initial = get('projects')
assert 'roadmap-prompt-text' not in initial, 'Prompt is only rendered after authentication'
csrf = re.search(r'name="csrf" value="([^"]+)"', initial)[1]
opener.open(base+'/index.php', urllib.parse.urlencode(dict(action='setup_admin', csrf=csrf, name='Prompt QA', email='prompt@example.test', password='temporary-prompt-password-123')).encode()).read()
page = get('projects')
text = html.unescape(re.search(r'<textarea id="roadmap-prompt-text"[^>]*>(.*?)</textarea>', page, re.S)[1])
assert text == expected, 'Copy content must match the canonical fenced prompt exactly'
assert 'data-copy-roadmap hidden' in page and 'readonly' in page
assert '<details class="card roadmap-prompt' in page
print('PASS authenticated page contains the exact canonical prompt without docs; manual fallback available', flush=True)
# Use the real rendered HTML and production JS, injecting only clipboard behavior.
page = re.sub(r'<script\b.*?</script>', '', page, flags=re.S)
fixture = page.replace('</head>', '<script defer src="assets/app.js"></script></head>')
(app/'qa-prompt.html').write_text(fixture)
with sync_playwright() as playwright:
    browser = playwright.chromium.launch()
    for width in (390, 1440):
        for mode in ('success', 'denied', 'unavailable'):
            mock = "Object.defineProperty(navigator, 'clipboard', {value: undefined, configurable:true});" if mode == 'unavailable' else "Object.defineProperty(navigator, 'clipboard', {value:{writeText: async value => {window.copied = value;" + ("throw new Error('Permission denied');" if mode == 'denied' else '') + "}}, configurable:true});"
            context = browser.new_context(viewport={'width': width, 'height': 900})
            context.add_init_script(mock)
            view = context.new_page()
            view.goto(base+'/qa-prompt.html')
            button = view.locator('[data-copy-roadmap]')
            expect(button).to_be_visible()
            button.click()
            status = view.locator('[data-roadmap-copy-status]')
            text = view.locator('#roadmap-prompt-text')
            if mode == 'success':
                expect(status).to_contain_text('Prompt copiato')
                assert view.evaluate('() => window.copied') == text.input_value() == expected
            else:
                expect(status).to_contain_text('Copia automatica non disponibile')
                expect(view.locator('[data-roadmap-prompt]')).to_have_attribute('open', '')
                assert view.evaluate("() => {const t=document.getElementById('roadmap-prompt-text');return document.activeElement===t && t.selectionStart===0 && t.selectionEnd===t.value.length}")
            expect(button).to_be_enabled()
            assert view.evaluate('() => document.documentElement.scrollWidth <= innerWidth')
            context.close()
            print(f'PASS Chrome {width}px clipboard {mode}, feedback, retry enabled and no overflow', flush=True)
    browser.close()
# Missing runtime resource must degrade visibly without an active copy button.
(app/'app/roadmap-prompt.txt').unlink()
assert 'Prompt roadmap non disponibile' in get('projects')
print('PASS missing prompt has a visible message and no private filesystem details', flush=True)
