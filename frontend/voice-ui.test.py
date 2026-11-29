import subprocess
import time
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parent
server = subprocess.Popen(['node', 'node_modules/vite/bin/vite.js', '--port', '5174', '--strictPort'], cwd=root, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    for _ in range(100):
        try:
            urllib.request.urlopen('http://localhost:5174')
            break
        except OSError:
            time.sleep(.1)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel='msedge', headless=True)
        page = browser.new_page()
        page.add_init_script('''window.SpeechRecognition = class {
          start() { window.activeRecognition = this }
          abort() { this.onend?.() }
          stop() { this.onend?.() }
        }; window.say = text => { const r = window.activeRecognition; r.onresult({results: [[{transcript: text, confidence: 1}]]}); r.onend?.() }''')
        def api(route):
            path = route.request.url
            if path.endswith('/config'): data = {'provider_configured': True}
            elif path.endswith('/contributors'): data = {'id': 1}
            elif path.endswith('/sessions'): data = {'id': 1, 'token': 'test'}
            elif path.endswith('/messages'): data = {'reply': 'Review', 'draft': {'title': 'Title', 'content': 'Original', 'profession': 'Trade', 'language': 'English'}}
            elif path.endswith('/publish'): data = {'id': 9}
            elif path.endswith('/translations'): data = {'id': 4, 'status': 'pending', 'source': {'title': 'Title', 'content': 'Original', 'language': 'English'}, 'translation': {'title': 'Translated', 'content': 'Candidate', 'language': 'Hindi'}}
            elif path.endswith('/translations/4/approve'): data = {'status': 'approved'}
            else: raise AssertionError(path)
            route.fulfill(json=data)
        page.route('**/api/**', api)
        page.goto('http://localhost:5174')
        page.get_by_role('button', name='Share knowledge', exact=True).click()
        page.get_by_label('Your name').fill('Contributor')
        page.get_by_label('Profession or area of expertise').fill('Trade')
        page.get_by_label('Experience').fill('Experience')
        page.get_by_label('I consent to this conversation').check()
        page.get_by_role('button', name='Start the conversation').click()
        page.get_by_label('Voice command mode').check()
        page.get_by_role('button', name='Speak response').click()
        page.get_by_role('button', name='Stop listening').wait_for(timeout=2000)
        page.evaluate("say('finish')")
        page.get_by_text('Answer or skip the remaining questions to review your draft.').wait_for() 
        page.get_by_label('Your response').fill('Original')
        page.get_by_role('button', name='Send response').click()
        page.get_by_label('Voice command mode').check()
        page.get_by_role('button', name='Speak response').click()
        page.get_by_role('button', name='Stop listening').wait_for(timeout=2000)
        page.evaluate("say('approve')")
        assert page.get_by_label('I have reviewed this contribution').is_checked()
        page.get_by_text('Approval selected. Publish separately.').wait_for()
        page.get_by_role('button', name='Approve & publish').click()
        request = page.get_by_role('button', name='Request translation')
        assert request.is_disabled()
        page.get_by_label('I consent to sending this contribution').check()
        request.click()
        page.get_by_text('Candidate', exact=True).wait_for()
        approve = page.get_by_role('button', name='Approve translation')
        assert approve.is_disabled()
        page.get_by_label('I have reviewed this translation').check()
        approve.click()
        page.get_by_text('Translation submitted for safety review.').wait_for()
        browser.close()
    print('Voice UI checks passed')
finally:
    server.terminate()
    server.wait()

