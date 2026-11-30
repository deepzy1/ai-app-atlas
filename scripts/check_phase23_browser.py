"""Disposable Phase 2.3 customer-to-developer browser acceptance; no real messaging."""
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

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'tmp/phase23'
BASE='http://127.0.0.1:8004'


def start_server(log):
    server=subprocess.Popen([sys.executable,'-m','uvicorn','backend.main:app','--host','127.0.0.1','--port','8004'],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
    try:
        for _ in range(100):
            try:
                if httpx.get(BASE+'/api/health',timeout=1).status_code==200:return server
            except httpx.HTTPError:pass
            if server.poll() is not None:raise RuntimeError('Phase 2.3 QA server exited')
            time.sleep(.2)
        raise RuntimeError('Phase 2.3 QA server not ready')
    except Exception:
        server.terminate();server.wait(timeout=10)
        raise


def run_checks(log):
    server=start_server(log)
    errors=[]
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(args=['--no-sandbox'])
            customer=browser.new_context(viewport={'width':1536,'height':1024})
            page=customer.new_page()
            page.on('pageerror',lambda error:errors.append(str(error)))
            page.goto(BASE+'/saas-builder')
            page.get_by_role('button',name='AI Data Analytics',exact=True).click()
            page.locator('#idea-form [name=technology]').select_option('Python')
            page.get_by_role('button',name='Find My Matches').click()
            expect(page.locator('[data-roadmap-project]').first).to_be_visible()
            page.locator('[data-roadmap-project]').nth(0).check()
            page.locator('[data-roadmap-project]').nth(1).check()
            page.locator('[data-generate-roadmap]').click()
            page.get_by_role('link',name='Create an account',exact=True).click()
            page.locator('#auth-form [name=name]').fill('Phase 23 Customer')
            page.locator('#auth-form [name=email]').fill('phase23-customer@example.invalid')
            page.locator('#auth-form [name=password]').fill('phase23-customer-password')
            page.locator('#auth-form button[type=submit]').click()
            expect(page.locator('[data-roadmap-project]:checked')).to_have_count(2)
            page.locator('[data-generate-roadmap]').click()
            expect(page.locator('#roadmap-detail')).to_be_visible()
            plan_url=page.url
            page.locator('[data-contact-roadmap]').click()
            enquiry=page.locator('#enquiry-dialog')
            expect(enquiry).to_contain_text('all selected foundations')
            assert enquiry.locator('[name=project_scope]').input_value()
            assert enquiry.locator('[name=technology_preferences]').input_value()=='Python'
            enquiry.locator('[name=required_features]').fill('Private retail dashboard with CSV upload')
            enquiry.locator('[name=phone]').fill('+919876543210')
            enquiry.locator('[name=project_scope]').fill('Pilot for five retail analysts')
            enquiry.locator('[name=budget_range]').select_option('₹2–5 lakh')
            enquiry.locator('[name=expected_timeline]').select_option('1–3 months')
            enquiry.locator('[name=consent]').check()
            enquiry.locator('[data-close-dialog]').click()
            page.locator('[data-contact-roadmap]').click()
            expect(enquiry.locator('[name=phone]')).to_have_value('+919876543210')
            expect(enquiry.locator('[name=consent]')).not_to_be_checked()
            enquiry.locator('#enquiry-app').select_option(index=1)
            expect(enquiry.locator('[name=required_features]')).to_have_value('Private retail dashboard with CSV upload')
            enquiry.locator('[name=consent]').check()
            enquiry.get_by_role('button',name='Submit project enquiry').click()
            expect(enquiry.get_by_role('heading',name='Your enquiry is saved')).to_be_visible()
            deletion=enquiry.locator('code').inner_text()
            enquiry.locator('[data-close-dialog]').click()
            # An enquiry submission does not change the owner's roadmap response.
            plan_id=plan_url.rsplit('/',1)[1]
            assert page.request.get(BASE+'/api/admin/leads').status==403
            own=page.request.get(BASE+'/api/build-plans/'+plan_id)
            assert 'private_notes' not in own.text() and 'quoted_amount' not in own.text()

            account={'name':'Phase 23 Developer','email':'phase23-developer@example.invalid','password':'phase23-developer-password'}
            with httpx.Client(base_url=BASE) as api:
                assert api.post('/api/auth/register',json=account).status_code==201
            granted=subprocess.run([sys.executable,'-m','backend.admin','--email',account['email']],cwd=ROOT,capture_output=True,text=True)
            assert granted.returncode==0,granted.stderr
            developer=browser.new_context(viewport={'width':1536,'height':1024})
            # Intercept the compose destination so QA never contacts WhatsApp.
            developer.route('https://wa.me/**',lambda route:route.fulfill(status=200,body='Compose destination intercepted for QA.'))
            admin=developer.new_page()
            admin.on('pageerror',lambda error:errors.append(str(error)))
            admin.goto(BASE+'/login')
            admin.locator('#auth-form [name=email]').fill(account['email'])
            admin.locator('#auth-form [name=password]').fill(account['password'])
            admin.locator('#auth-form button[type=submit]').click()
            expect(admin).to_have_url(BASE+'/dashboard')
            admin.goto(BASE+'/admin/leads')
            admin.get_by_role('button',name='Review',exact=True).click()
            lead=admin.locator('#lead-dialog')
            expect(lead).to_contain_text('Build-plan snapshot')
            expect(lead).to_contain_text('2026-11-30')
            assert lead.locator('#crm-extras .crm-section').count()>=4
            lead_id=lead.locator('#lead-update-form').get_attribute('data-id')
            lead.locator('[name=qualification_status]').select_option('qualified')
            lead.locator('[name=qualification_notes]').fill('Buyer, pilot scope and budget confirmed')
            lead.locator('[name=quoted_amount]').fill('125000.50')
            lead.locator('[name=quote_description]').fill('Five-user pilot with private CSV analysis and training')
            lead.locator('[name=private_notes]').fill('Private negotiation notes')
            lead.get_by_role('button',name='Save enquiry changes').click()
            expect(lead).not_to_be_visible()
            admin.get_by_role('button',name='Review',exact=True).click()
            lead.locator('[name=quote_status]').select_option('sent')
            lead.get_by_role('button',name='Save enquiry changes').click()
            expect(lead).not_to_be_visible()
            expect(admin.locator('.lead-status')).to_have_text('Quotation sent')
            admin.get_by_role('button',name='Review',exact=True).click()
            # Scheduling/communication must preserve unsaved edits in the main form.
            lead.locator('[name=private_notes]').fill('Unsaved developer note must survive activity refresh')
            follow=lead.locator('#follow-up-form')
            follow.locator('[name=summary]').fill('Review pilot proposal with buyer')
            follow.locator('[name=due_at]').fill('2026-01-01T10:00')
            follow.get_by_role('button',name='Schedule follow-up').click()
            expect(lead.locator('.crm-follow-ups')).to_contain_text('Overdue')
            expect(lead.locator('[name=private_notes]')).to_have_value('Unsaved developer note must survive activity refresh')
            communication=lead.locator('#communication-form')
            communication.locator('[name=channel]').select_option('email')
            communication.locator('[name=outcome]').select_option('sent')
            communication.locator('[name=summary]').fill('Developer reports proposal email sent')
            communication.get_by_role('button',name='Add communication record').click()
            expect(lead.locator('.crm-history')).to_contain_text('Developer reports proposal email sent')
            email=lead.get_by_role('link',name='Compose email',exact=True)
            assert email.get_attribute('href').startswith('mailto:phase23-customer@example.invalid?subject=')
            email.dispatch_event('click')
            expect(lead.locator('.crm-history')).to_contain_text('Compose link opened')
            with admin.expect_popup() as opened:
                lead.get_by_role('link',name='Open WhatsApp',exact=True).click()
            opened.value.close()
            expect(lead.locator('.crm-history')).to_contain_text('delivery unverified')
            detail=admin.request.get(BASE+f'/api/admin/leads/{lead_id}').json()
            assert detail['status']=='quotation_sent' and detail['quote_status']=='sent'
            assert {a['channel'] for a in detail['activities'] if a['outcome']=='compose_opened'}=={'email','whatsapp'}
            lead.locator('[data-follow-up]').click()
            expect(lead.locator('.crm-follow-ups')).to_contain_text('Completed')
            lead.locator('[data-follow-up]').click()
            expect(lead.locator('.crm-follow-ups')).to_contain_text('Overdue')
            lead.locator('[data-close-dialog]').click()
            admin.locator('#lead-filter [name=qualification_status]').select_option('qualified')
            admin.locator('#lead-filter [name=follow_up]').select_option('overdue')
            admin.locator('#lead-filter button[type=submit]').click()
            expect(admin.locator('[data-lead]')).to_have_count(1)
            with admin.expect_download() as exported:
                admin.get_by_role('link',name='Export CSV').click()
            assert 'Private negotiation notes' in Path(exported.value.path()).read_text()

            # Reject stale form saves without losing the typed text.
            admin.get_by_role('button',name='Review',exact=True).click()
            lead.locator('[name=private_notes]').fill('Stale tab draft')
            assert admin.request.patch(BASE+f'/api/admin/leads/{lead_id}',data={'private_notes':'Concurrent update'}).status==200
            lead.get_by_role('button',name='Save enquiry changes').click()
            expect(lead.locator('#lead-error')).to_contain_text('another tab')
            expect(lead.locator('[name=private_notes]')).to_have_value('Stale tab draft')
            lead.locator('[data-close-dialog]').click()
            admin.get_by_role('button',name='Review',exact=True).click()
            lead.locator('[name=quote_status]').select_option('accepted')
            lead.get_by_role('button',name='Save enquiry changes').click()
            expect(lead).not_to_be_visible()
            expect(admin.locator('.lead-status')).to_have_text('Won')
            stats=admin.request.get(BASE+'/api/admin/leads/stats').json()
            assert stats['total']==stats['qualified']==stats['quotations_sent']==1
            assert stats['counts']['won']==1 and stats['pipeline_by_currency']=={} and stats['conversion_rate']==100

            for width in [1536,1024,768,390,320]:
                admin.set_viewport_size({'width':width,'height':900})
                admin.goto(BASE+'/admin/leads')
                expect(admin.locator('h1')).to_be_visible()
                assert admin.evaluate('document.documentElement.scrollWidth<=innerWidth'),f'CRM overflow {width}'
                admin.get_by_role('button',name='Review',exact=True).click()
                expect(lead).to_be_visible()
                assert lead.evaluate('(el)=>el.scrollWidth<=el.clientWidth'),f'Lead dialog overflow {width}'
                if width in [1536,390]:
                    admin.screenshot(path=str(OUT/f'crm-{width}.png'))
                    lead.get_by_role('heading',name='Lead qualification',exact=True).scroll_into_view_if_needed()
                    admin.screenshot(path=str(OUT/f'qualification-{width}.png'))
                    lead.get_by_role('heading',name='Follow-ups',exact=True).scroll_into_view_if_needed()
                    admin.screenshot(path=str(OUT/f'follow-ups-{width}.png'))
                lead.locator('[data-close-dialog]').click()
                page.set_viewport_size({'width':width,'height':900})
                page.goto(plan_url)
                expect(page.locator('[data-contact-roadmap]')).to_be_visible()
                page.locator('[data-contact-roadmap]').click()
                expect(enquiry).to_be_visible()
                assert enquiry.evaluate('(el)=>el.scrollWidth<=el.clientWidth'),f'Customer dialog overflow {width}'
                if width in [1536,390]:page.screenshot(path=str(OUT/f'enquiry-{width}.png'))
                enquiry.locator('[data-close-dialog]').click()
            # All themes apply to the CRM using the shared Atlas tokens.
            admin.set_viewport_size({'width':1536,'height':1024})
            for theme in ['blue','purple','black','white','pink','gold','green','teal','indigo','rose','amber','slate']:
                admin.locator('#theme-toggle').click()
                admin.locator(f'#header-themes [data-theme-choice={theme}]').click()
                expect(admin.locator('html')).to_have_attribute('data-theme',theme)
            server.terminate();server.wait(timeout=10)
            server=start_server(log)
            admin.reload()
            admin.get_by_role('button',name='Review',exact=True).click()
            expect(lead.locator('[name=private_notes]')).to_have_value('Concurrent update')
            expect(lead.locator('.crm-follow-ups')).to_contain_text('Overdue')
            expect(lead.locator('.crm-history')).to_contain_text('proposal email sent')
            expect(lead.locator('[name=quote_status]')).to_have_value('accepted')
            lead.locator('[data-close-dialog]').click()
            page.goto(BASE+'/privacy')
            page.locator('[name=deletion_token]').fill(deletion)
            page.get_by_role('button',name='Delete my enquiry data').click()
            expect(page.locator('#privacy-result')).to_contain_text('deleted')
            admin.reload()
            expect(admin.locator('.lead-table')).to_contain_text('No enquiries match')
            page.goto(plan_url)
            expect(page.locator('#roadmap-detail')).to_be_visible()
            assert admin.request.get(BASE+f'/api/admin/leads/{lead_id}').status==404
            assert page.request.get(BASE+'/api/admin/leads/export').status==403
            browser.close()
        assert not errors,errors
        return {'status':'passed','page_errors':errors,'widths':[1536,1024,768,390,320],
            'checks':['customer registration','multi-project roadmap','prefilled enquiry','draft reopening','fresh consent','custom requirements preserved',
                      'owner privacy','developer login','qualification','quote draft','quote sent','quote accepted','lifecycle synchronization',
                      'follow-up schedule/complete/reopen','communication records','compose links never mark sent','unsaved CRM edits preserved',
                      'search/filter/export','stale edit rejection','accurate conversion metrics','responsive customer and CRM dialogs',
                      '12 themes','server restart persistence','privacy deletion','saved roadmap preserved']}
    finally:
        server.terminate();server.wait(timeout=10)


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='atlas-phase23-') as directory:
        os.environ['DATABASE_URL']='sqlite:///'+directory+'/browser.db'
        os.environ['JWT_SECRET']=secrets.token_urlsafe(48)
        os.environ['SMTP_HOST']=''
        with (OUT/'server.log').open('w') as log:
            result=run_checks(log)
        (OUT/'browser-results.json').write_text(json.dumps(result,indent=2))
        print(json.dumps(result,indent=2))
if __name__=='__main__':main()
