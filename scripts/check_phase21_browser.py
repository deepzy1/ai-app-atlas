"""Real-browser checks with a temporary database; never writes to the live volume."""
import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
from pathlib import Path
import httpx
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'tmp/phase21'
OUT.mkdir(parents=True, exist_ok=True)
BASE = 'http://127.0.0.1:8002'

def run_checks():
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(args=['--no-sandbox'])
        page = browser.new_page(viewport={'width':1536,'height':1024}, device_scale_factor=1)
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.goto(BASE+'/')
        expect(page.get_by_role('heading',name='Discover AI projects. Build your business idea.')).to_be_visible()
        expect(page.locator('.app-card')).to_have_count(6)
        # Verify every curated learning-path guide resolves to a real catalog page.
        page.goto(BASE+'/learning-paths')
        expect(page.locator('.learning-card')).to_have_count(3)
        expect(page.locator('.learning-step')).to_have_count(9)
        learning_links=page.locator('.learning-step a').evaluate_all('(links)=>links.map(a=>a.getAttribute("href"))')
        for href in learning_links:
            page.goto(BASE+href)
            expect(page.locator('#setup')).to_be_visible()
        page.goto(BASE)
        page.locator('.topnav [data-route=saas-builder]').click()
        expect(page.get_by_role('heading',name='SaaS Opportunity Engine')).to_be_visible()
        page.screenshot(path=str(OUT/'builder-desktop.png'),full_page=True)
        page.get_by_role('button',name='AI Data Analytics',exact=True).click()
        page.locator('#idea-form [name=target_audience]').fill('Small retailers')
        page.locator('#idea-form [name=technology]').select_option('Python')
        page.locator('#idea-form [name=difficulty]').select_option('Beginner')
        page.get_by_role('button',name='Find My Matches').click()
        expect(page.locator('.opportunity-card').first).to_be_visible()
        first=page.locator('.opportunity-card').first
        first.locator('summary').click()
        expect(first.get_by_role('heading',name='What you could reuse')).to_be_visible()
        first.get_by_role('button',name='Generate build plan').click()
        expect(first.get_by_role('heading',name='MVP development roadmap')).to_be_visible()
        with page.expect_download() as download:
            first.get_by_role('button',name='Save roadmap').click()
        assert download.value.suggested_filename=='atlas-mvp-roadmap.txt'
        first.get_by_role('button',name='Contact Developer',exact=True).click()
        dialog=page.locator('#enquiry-dialog')
        expect(dialog).to_be_visible()
        assert dialog.locator('[name=business_idea]').input_value().startswith('I want a data analytics')
        assert dialog.locator('#enquiry-source').input_value().startswith('https://github.com/')
        dialog.locator('[name=name]').fill('Qualified Browser Client')
        dialog.locator('[name=email]').fill('qualified-browser@example.invalid')
        dialog.locator('[name=phone]').fill('+919876543210')
        dialog.locator('[name=consent]').check()
        dialog.get_by_role('button',name='Submit project enquiry').click()
        expect(dialog.get_by_role('heading',name='Your enquiry is saved')).to_be_visible()
        deletion_code=dialog.locator('code').inner_text()
        dialog.get_by_role('button',name='Close dialog').click()
        page.reload()
        expect(page.get_by_role('button',name='Draft 1')).to_be_visible()
        page.get_by_role('button',name='Draft 1').click()
        expect(page.locator('.opportunity-card').first).to_be_visible()
        # Server-side grant on a disposable account in the isolated database.
        account={'name':'Browser Developer','email':'browser-admin@example.invalid','password':'browser-admin-password-123'}
        with httpx.Client(base_url=BASE) as client:
            client.post('/api/auth/register',json=account).raise_for_status()
        grant=subprocess.run([sys.executable,'-m','backend.admin','--email',account['email']],cwd=ROOT,capture_output=True,text=True)
        assert grant.returncode==0, grant.stderr
        page.goto(BASE+'/login')
        page.locator('#auth-form [name=email]').fill(account['email'])
        page.locator('#auth-form [name=password]').fill(account['password'])
        page.locator('#auth-form button[type=submit]').click()
        expect(page).to_have_url(BASE+'/dashboard')
        page.locator('#admin-nav').click()
        expect(page.get_by_role('heading',name='Developer enquiries',exact=True)).to_be_visible()
        expect(page.locator('.lead-table tbody tr')).to_have_count(1)
        page.get_by_role('button',name='Review',exact=True).click()
        lead=page.locator('#lead-dialog')
        expect(lead.get_by_text('Contact consent recorded',exact=False)).to_be_visible()
        lead.locator('[name=status]').select_option('requirements_gathered')
        lead.locator('[name=quoted_amount]').fill('125000')
        lead.locator('[name=private_notes]').fill('Qualified: workflow and decision maker confirmed.')
        expect(lead.get_by_role('link',name='Open WhatsApp')).to_be_visible()
        lead.get_by_role('button',name='Save enquiry changes').click()
        expect(lead).not_to_be_visible()
        expect(page.locator('.lead-status')).to_have_text('Requirements gathered')
        expect(page.locator('.lead-metrics>div').last.locator('strong')).to_have_text('1')
        page.locator('#lead-filter [name=q]').fill('Qualified Browser')
        page.locator('#lead-filter button[type=submit]').click()
        expect(page.locator('.lead-table tbody tr')).to_have_count(1)
        with page.expect_download() as export:
            page.get_by_role('link',name='Export CSV').click()
        assert export.value.suggested_filename=='atlas-enquiries.csv'
        page.screenshot(path=str(OUT/'admin-desktop.png'),full_page=True)
        # Existing saved apps, comparison, progress, search and theme behavior.
        page.goto(BASE+'/')
        expect(page.locator('.app-card')).to_have_count(6)
        page.locator('[data-save]').first.click()
        page.locator('.topnav [data-route=saved]').click()
        expect(page.locator('.app-card')).to_have_count(1)
        page.locator('[data-compare]').first.click()
        page.locator('.topnav [data-route=compare]').click()
        expect(page.locator('.compare-column')).to_have_count(1)
        expect(page.locator('.compare-column [data-contact]')).to_be_visible()
        page.locator('.compare-column [data-contact]').click()
        expect(page.locator('#enquiry-source')).not_to_have_value('')
        page.locator('#enquiry-dialog [data-close-dialog]').click()
        page.locator('.compare-column a[data-nav]').click()
        expect(page.locator('.detail-actions [data-contact]')).to_be_visible()
        page.locator('[data-progress]').click()
        expect(page.locator('[data-progress]')).to_contain_text('Completed')
        for theme in ['blue','purple','black','white','pink','gold','green','teal','indigo','rose','amber','slate']:
            page.locator(f'#rail-themes [data-theme-choice={theme}]').click()
            expect(page.locator('html')).to_have_attribute('data-theme',theme)
        page.reload()
        expect(page.locator('html')).to_have_attribute('data-theme','slate')
        page.locator('#rail-themes [data-theme-choice=blue]').click()
        page.goto(BASE+'/')
        page.keyboard.press('Control+k')
        page.locator('#header-search').fill('travel')
        expect(page).to_have_url(BASE+'/explore?q=travel')
        page.locator('#difficulty-filter').select_option('Beginner')
        page.locator('[data-view=list]').click()
        expect(page.locator('.cards.list')).to_be_visible()
        # Responsive discovery, builder, form and private dashboard.
        for width in [1536,1024,768,390,320]:
            page.set_viewport_size({'width':width,'height':900})
            for route in ['/','/saas-builder','/admin/leads','/privacy']:
                page.goto(BASE+route)
                expect(page.locator('h1')).to_be_visible()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), f'Overflow at {width}px on {route}'
            if width==390:
                page.goto(BASE+'/saas-builder')
                expect(page.get_by_role('heading',name='SaaS Opportunity Engine')).to_be_visible()
                page.screenshot(path=str(OUT/'builder-mobile.png'),full_page=True)
                page.locator('.service-section [data-contact]').click()
                expect(page.locator('#enquiry-dialog')).to_be_visible()
                assert page.locator('#enquiry-dialog').evaluate('(el)=>el.scrollWidth<=el.clientWidth'), 'Dialog overflow'
                page.screenshot(path=str(OUT/'enquiry-mobile.png'),full_page=True)
                page.locator('#enquiry-dialog [data-close-dialog]').click()
        page.set_viewport_size({'width':1536,'height':1024})
        page.goto(BASE+'/privacy')
        page.locator('[name=deletion_token]').fill(deletion_code)
        page.get_by_role('button',name='Delete my enquiry data').click()
        expect(page.locator('#privacy-result')).to_contain_text('deleted')
        page.goto(BASE+'/admin/leads')
        expect(page.locator('.lead-table')).to_contain_text('No enquiries match')
        page.goto(BASE+'/dashboard')
        page.locator('#logout-button').click()
        expect(page).to_have_url(BASE+'/')
        with httpx.Client(base_url=BASE) as client:
            assert client.get('/admin/leads').status_code==401
        browser.close()
    assert not errors, errors
    return {'status':'passed','page_errors':errors,'widths':[1536,1024,768,390,320],
        'checks':['discovery','three learning paths and nine working guide links','catalog-grounded matching','reuse and gaps','build plan','roadmap download','guest enquiry','prefill','draft reopen','CLI admin grant','private dashboard','lead editing','qualification metrics','CSV export','WhatsApp link','saved apps','compare CTA','detail CTA','progress','12 themes','theme persistence','search','filters','list view','responsive layouts','privacy deletion','logout','unauthorized access']}

def main():
    with tempfile.TemporaryDirectory(prefix='atlas-browser-') as directory:
        os.environ['DATABASE_URL']='sqlite:///'+directory+'/browser.db'
        os.environ['JWT_SECRET']=secrets.token_urlsafe(48)
        os.environ['SMTP_HOST']=''
        with open(OUT/'server.log','w') as logfile:
            server=subprocess.Popen([sys.executable,'-m','uvicorn','backend.main:app','--host','127.0.0.1','--port','8002'],cwd=ROOT,stdout=logfile,stderr=subprocess.STDOUT)
            try:
                for _ in range(80):
                    try:
                        if httpx.get(BASE+'/api/health',timeout=1).status_code==200:break
                    except httpx.HTTPError:pass
                    time.sleep(.25)
                else: raise RuntimeError('Temporary QA server did not start')
                result=run_checks()
                (OUT/'browser-results.json').write_text(json.dumps(result,indent=2))
                print(json.dumps(result,indent=2))
            finally:
                server.terminate()
                server.wait(timeout=10)
if __name__=='__main__': main()
