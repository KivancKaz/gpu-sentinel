"""Optional UI check. Install Playwright and Chromium separately."""
import json
import os
import subprocess
import sys
from playwright.sync_api import sync_playwright


def inspect(page, demo):
    args = [sys.executable, '-m', 'gpu_sentinel', 'dashboard', '--no-browser']
    if demo:
        args.append('--demo')
    proc = subprocess.Popen(args, stdout=subprocess.PIPE, text=True)
    try:
        page.goto(proc.stdout.readline().strip())
        page.wait_for_function("document.querySelector('#mode').textContent!=='Bağlanıyor'")
        if demo:
            assert 'DEMO' in page.inner_text('#mode')
            assert '60 / 60' in page.inner_text('#range')
        with page.expect_download() as export:
            page.click('#save')
        assert 'free_mib' in export.value.path().read_text()
        page.get_by_role('button', name='Donanım').click()
        with page.expect_download() as export:
            page.click('#export')
        assert json.loads(export.value.path().read_text(encoding='utf-8'))['demo'] == demo
        page.get_by_role('button', name='Eşikler').click()
        page.locator('#max').fill('80')
        assert 'max-load 80' in page.inner_text('#cmd')
        page.click('#reset')
        assert 'max-load 15' in page.inner_text('#cmd')
        page.set_viewport_size({'width': 375, 'height': 850})
        for tab in ['Genel bakış', 'Donanım', 'Eşikler']:
            page.get_by_role('button', name=tab, exact=True).click()
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        print('PASS', 'demo' if demo else 'local')
    finally:
        proc.terminate()
        proc.wait(timeout=10)
        page.close()


if __name__ == '__main__':
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get('CHROMIUM'))
        for simulate in [True, False]:
            inspect(browser.new_page(), simulate)
        browser.close()
