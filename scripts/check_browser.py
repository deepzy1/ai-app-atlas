"""End-to-end UI checks against an explicitly started local server."""
import json
import uuid
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'tmp/browser'
OUT.mkdir(parents=True, exist_ok=True)

def main():
    errors, failures = [], []
    email = f'atlas-browser-{uuid.uuid4().hex[:10]}@example.invalid'
    with sync_playwright() as p:
        browser = p.chromium.launch(args=['--no-sandbox'])
        page = browser.new_page(viewport={'width':1586,'height':1040}, device_scale_factor=1)
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.goto('http://127.0.0.1:8000')
        expect(page.locator('.app-card')).to_have_count(6)
        expect(page.locator('.app-card').first.locator('h3')).to_contain_text('AI Data Analyst')
        page.screenshot(path=str(OUT / 'desktop.png'), full_page=True, animations='disabled')
        page.keyboard.press('Control+k')
        expect(page.locator('#header-search')).to_be_focused()
        page.locator('#header-search').fill('travel')
        expect(page).to_have_url('http://127.0.0.1:8000/explore?q=travel')
        expect(page.locator('.app-card').first).to_be_visible()
        page.locator('#difficulty-filter').select_option('Beginner')
        expect(page.locator('.difficulty').first).to_contain_text('Beginner')
        page.locator('[data-view=list]').click()
        expect(page.locator('.cards.list')).to_be_visible()
        page.goto('http://127.0.0.1:8000')
        expect(page.locator('.app-card')).to_have_count(6)
        page.locator('[data-compare]').first.click()
        page.locator('.topnav [data-route=compare]').click()
        expect(page.locator('.compare-column')).to_have_count(1)
        page.locator('.compare-remove').click()
        expect(page.get_by_text('Good ideas deserve a closer look')).to_be_visible()
        page.goto('http://127.0.0.1:8000/register')
        page.locator('[name=name]').fill('Browser Test')
        page.locator('[name=email]').fill(email)
        page.locator('[name=password]').fill('atlas-browser-password-123')
        page.locator('button[type=submit]').click()
        expect(page).to_have_url('http://127.0.0.1:8000/dashboard')
        page.goto('http://127.0.0.1:8000')
        expect(page.locator('.app-card')).to_have_count(6)
        page.locator('[data-save]').first.click()
        page.locator('.topnav [data-route=saved]').click()
        expect(page.locator('.app-card')).to_have_count(1)
        page.locator('.app-card h3 a').click()
        expect(page.locator('#setup')).to_be_visible()
        page.locator('[data-progress]').click()
        expect(page.locator('[data-progress]')).to_contain_text('Completed')
        for name in ['blue','purple','black','white','pink','gold','green','teal','indigo','rose','amber','slate']:
            page.locator(f'#rail-themes [data-theme-choice={name}]').click()
            expect(page.locator('html')).to_have_attribute('data-theme', name)
        page.reload()
        expect(page.locator('html')).to_have_attribute('data-theme','slate')
        page.goto('http://127.0.0.1:8000')
        expect(page.locator('.app-card')).to_have_count(6)
        page.locator('#rail-themes [data-theme-choice=black]').click()
        page.screenshot(path=str(OUT/'dark.png'),full_page=True,animations='disabled')
        page.locator('#rail-themes [data-theme-choice=blue]').click()
        page.goto('http://127.0.0.1:8000/dashboard')
        expect(page.locator('.account-stat').nth(1)).to_contain_text('1')
        page.locator('#logout-button').click()
        expect(page).to_have_url('http://127.0.0.1:8000/')
        for width in [1024,768,390,320]:
            page.set_viewport_size({'width':width,'height':900})
            page.goto('http://127.0.0.1:8000')
            expect(page.locator('.app-card')).to_have_count(6)
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), f'Overflow at {width}px'
            if width==390:
                page.screenshot(path=str(OUT/'mobile.png'),full_page=False,animations='disabled')
                page.locator('#menu-toggle').click()
                expect(page.locator('#sidebar')).to_have_class('sidebar open')
                page.locator('[data-category="RAG & Knowledge"]').click()
                expect(page.locator('h1')).to_have_text('RAG & Knowledge')
                expect(page.locator('#sidebar')).to_have_class('sidebar')
        browser.close()
    # Remove only the test account created by this run, including FK-dependent data.
    import sys
    sys.path.insert(0,str(ROOT))
    from backend.database import Session
    from backend.models import User
    from sqlalchemy import select
    with Session.begin() as db:
        user=db.scalar(select(User).where(User.email==email))
        if user: db.delete(user)
    assert not errors, errors
    print(json.dumps({'status':'passed','browser_errors':errors,'widths':[1586,1024,768,390,320],
                      'checks':['search','keyboard shortcut','filters','list view','compare','registration','saved apps','detail guide','progress','12 themes','theme persistence','logout','mobile navigation','no horizontal overflow']},indent=2))

if __name__=='__main__': main()
