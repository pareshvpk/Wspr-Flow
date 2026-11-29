import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def ready(url):
    for _ in range(100):
        try:
            urllib.request.urlopen(url, timeout=1).close()
            return
        except OSError:
            time.sleep(.1)
    raise RuntimeError(f'Server did not start: {url}')


def check_narrow_layout(page):
    page.set_viewport_size({'width': 320, 'height': 720})
    page.evaluate('document.fonts.ready')
    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), 'Horizontal overflow at 320 CSS pixels'
    page.set_viewport_size({'width': 1280, 'height': 720})


def check_accessibility(page, violations, screen):
    # A 640 CSS-pixel viewport gives the reflow width of 200% zoom at 1280 pixels.
    page.set_viewport_size({'width': 640, 'height': 720})
    page.evaluate('document.fonts.ready')
    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), f'Horizontal overflow at 200% equivalent width: {screen}'
    page.set_viewport_size({'width': 1280, 'height': 720})
    page.emulate_media(forced_colors='active')
    assert page.evaluate("matchMedia('(forced-colors: active)').matches")
    page.locator('body').click(position={'x': 1, 'y': 1})
    focused = set()
    for _ in range(100):
        page.keyboard.press('Tab')
        info = page.evaluate('''() => {
            const element = document.activeElement;
            const style = getComputedStyle(element);
            return {tag: element.tagName, id: element.id, text: element.outerHTML.slice(0, 300), index: Array.from(document.querySelectorAll('*')).indexOf(element),
                    outline: style.outlineStyle, outlineWidth: style.outlineWidth, shadow: style.boxShadow};
        }''')
        if info['tag'] == 'BODY':
            break
        key = (info['index'], info['tag'], info['id'], info['text'])
        assert key not in focused, f'Possible keyboard trap on {screen}: {key}'
        focused.add(key)
        assert (info['outline'] != 'none' and info['outlineWidth'] != '0px') or info['shadow'] != 'none', f'No visible focus style in forced colors on {screen}: {key}'
    else:
        raise AssertionError(f'Keyboard traversal did not finish on {screen}')
    assert focused, f'No keyboard controls on {screen}'
    page.emulate_media(forced_colors='none')
    axe_script = os.environ.get('AXE_SCRIPT_PATH')
    if axe_script:
        page.add_script_tag(path=axe_script)
        violations.extend((screen, violation) for violation in page.evaluate('async () => (await axe.run()).violations.map(v => ({id: v.id, impact: v.impact, nodes: v.nodes.map(n => n.target)}))'))


with tempfile.TemporaryDirectory() as directory:
    env = os.environ.copy()
    env['SKILLVAULT_DB'] = str(Path(directory) / 'test.db')
    for key in ('GEMINI_API_KEY',):
        env.pop(key, None)
    subprocess.run([sys.executable, '-c', "from backend import main, review; main.initialize(); review.create_reviewer('browser', 'isolated-browser-test-password-1234567890')"], cwd=ROOT, env=env, check=True)
    for port in (8000, 5173):
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', port))
    api = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'backend.main:app', '--port', '8000'], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    web = subprocess.Popen(['node', 'node_modules/vite/bin/vite.js', '--port', '5173', '--strictPort'], cwd=ROOT / 'frontend', stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        ready('http://localhost:8000/api/health')
        ready('http://localhost:5173')
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel='msedge', headless=True)
            page = browser.new_page()
            errors = []
            violations = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            payload = {'name': 'Test contributor', 'profession': 'Carpentry', 'experience': 'Ten years'}
            assert page.request.post('http://localhost:5173/api/contributors', data=payload).status == 422
            assert page.request.post('http://localhost:5173/api/contributors', data={**payload, 'consent': False}).status == 400
            page.goto('http://localhost:5173')
            check_narrow_layout(page)
            check_accessibility(page, violations, 'home')
            page.keyboard.press('Tab')
            assert page.get_by_role('button', name='SkillVault home').evaluate('(element) => element === document.activeElement')
            page.keyboard.press('Tab')
            page.keyboard.press('Tab')
            assert page.get_by_role('button', name='Share knowledge', exact=True).evaluate('(element) => element === document.activeElement')
            page.keyboard.press('Enter')
            page.get_by_role('heading', name='Your knowledge has a story.').wait_for()
            assert page.get_by_role('heading', name='Your knowledge has a story.').evaluate('(element) => element === document.activeElement')
            check_narrow_layout(page)
            check_accessibility(page, violations, 'contribute')
            page.get_by_label('Your name').fill('Test contributor')
            page.get_by_label('Profession or area of expertise').fill('Carpentry')
            page.get_by_label('Experience').fill('Ten years')
            start = page.get_by_role('button', name='Start the conversation')
            assert start.is_disabled()
            page.get_by_label('I consent to this conversation').check()
            start.click()
            page.get_by_label('Your response').wait_for()
            check_narrow_layout(page)
            check_accessibility(page, violations, 'conversation')
            command_mode = page.get_by_label('Voice command mode')
            command_mode.check()
            command_mode.uncheck()
            for text in ('Unique cedar grain', 'Visible lines', 'Darker lines', 'None', 'Unknown', 'Observe', 'Take care'):
                page.get_by_label('Your response').fill(text)
                with page.expect_response(lambda response: '/messages' in response.url):
                    page.get_by_role('button', name='Send response').click()
                page.wait_for_function("document.querySelector('#response')?.value === '' || !document.querySelector('#response')")
            page.get_by_role('heading', name='Make it yours.').wait_for()
            check_narrow_layout(page)
            check_accessibility(page, violations, 'review')
            assert page.get_by_text('Visible lines', exact=True).count() > 0
            publish = page.get_by_role('button', name='Approve & publish')
            assert publish.is_disabled()
            page.get_by_label('I have reviewed this contribution').check()
            category = page.get_by_label('Category (optional')
            category.fill('not in transcript')
            page.get_by_text('The category must match text in the transcript exactly.').wait_for()
            assert publish.is_disabled()
            category.fill('Unique cedar grain')
            page.get_by_label('I have reviewed this contribution').check()
            with page.expect_response(lambda response: response.url.endswith('/publish')) as published:
                publish.click()
            record_id = published.value.json()['id']
            page.get_by_text('awaiting a safety review', exact=False).wait_for()
            assert str(record_id) in page.locator('main').inner_text()
            page.get_by_role('button', name='Library', exact=True).click()
            check_narrow_layout(page)
            check_accessibility(page, violations, 'library')
            page.get_by_label('Search the library').fill('Unique cedar grain')
            page.get_by_label('Category', exact=True).fill('Unique cedar grain')
            page.get_by_role('button', name='Search', exact=False).click()
            page.get_by_text('No knowledge found yet.').wait_for()
            response = page.request.post(f'http://localhost:5173/api/review/{record_id}/approve', headers={'X-Review-User': 'browser', 'X-Review-Token': 'isolated-browser-test-password-1234567890'}, data={'rationale': 'Isolated test review'})
            assert response.status == 200
            api.terminate()
            api.wait(timeout=10)
            api = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'backend.main:app', '--port', '8000'], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            ready('http://localhost:8000/api/health')
            page.get_by_role('button', name='Search', exact=False).click()
            page.get_by_text('Shared by Test contributor').click()
            page.get_by_role('heading', name='Original transcript').wait_for()
            check_narrow_layout(page)
            check_accessibility(page, violations, 'detail')
            assert page.get_by_text('Visible lines', exact=True).count() > 0
            assert page.get_by_role('button', name='Read aloud').count() > 0
            page.get_by_role('button', name='Ask a question', exact=True).click()
            check_narrow_layout(page)
            check_accessibility(page, violations, 'learn')
            page.get_by_label('Your question').fill('Unique cedar grain')
            page.get_by_role('button', name='Find an answer', exact=False).click()
            page.get_by_text('Unique cedar grain', exact=False).last.wait_for()
            assert not errors, errors
            assert not violations, violations
            browser.close()
        print('Browser workflow passed with isolated database and local safety review.')
    finally:
        web.terminate()
        api.terminate()
        web.wait(timeout=10)
        api.wait(timeout=10)








