"""Isolated Phase 2.2 browser acceptance, including a real API server restart."""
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
OUT = ROOT / 'tmp/phase22'
BASE = 'http://127.0.0.1:8003'

def start_server(logfile):
    server = subprocess.Popen([sys.executable,'-m','uvicorn','backend.main:app','--host','127.0.0.1','--port','8003'],
                              cwd=ROOT, stdout=logfile, stderr=subprocess.STDOUT)
    for _ in range(100):
        try:
            if httpx.get(BASE+'/api/health',timeout=1).status_code==200:return server
        except httpx.HTTPError:pass
        if server.poll() is not None:raise RuntimeError('QA server exited; inspect tmp/phase22/server.log')
        time.sleep(.2)
    server.terminate();server.wait(timeout=10)
    raise RuntimeError('QA server did not become ready')

def checks(logfile):
    errors=[]
    server=start_server(logfile)
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(args=['--no-sandbox'])
            context=browser.new_context(viewport={'width':1536,'height':1024})
            page=context.new_page()
            page.on('pageerror',lambda error:errors.append(str(error)))
            page.goto(BASE+'/saas-builder')
            page.get_by_role('button',name='AI Data Analytics',exact=True).click()
            page.locator('#idea-form [name=target_audience]').fill('Small retailers')
            page.get_by_role('button',name='Find My Matches').click()
            expect(page.locator('.roadmap-selector')).to_be_visible()
            page.locator('[data-roadmap-project]').nth(0).check()
            page.locator('[data-roadmap-project]').nth(1).check()
            page.locator('[data-generate-roadmap]').click()
            expect(page.locator('#auth-form')).to_be_visible()
            assert 'next=' in page.url
            page.get_by_role('link',name='Create an account',exact=True).click()
            page.locator('#auth-form [name=name]').fill('Roadmap Builder')
            page.locator('#auth-form [name=email]').fill('phase22-browser@example.invalid')
            page.locator('#auth-form [name=password]').fill('phase22-browser-password-123')
            page.locator('#auth-form button[type=submit]').click()
            expect(page.locator('[data-roadmap-project]:checked')).to_have_count(2)
            page.locator('[data-generate-roadmap]').click()
            expect(page.locator('#roadmap-detail')).to_be_visible()
            plan_url=page.url
            expect(page.locator('.roadmap-milestone')).to_have_count(8)
            expect(page.locator('.roadmap-sources a')).to_have_count(2)
            tasks=page.locator('.roadmap-task').count()
            assert tasks>24
            first=page.locator('[data-task-status-id]').first
            first_id=first.get_attribute('data-task-status-id')
            first.select_option('in_progress')
            expect(page.locator('#roadmap-save-status')).to_contain_text('revision 2')
            page.locator('[data-edit-roadmap]').click()
            dialog=page.locator('#roadmap-dialog')
            dialog.locator('[name=title]').fill('Retail analytics development plan')
            dialog.locator('[name=summary]').fill('Deliver an analytics pilot for small retailers.')
            dialog.get_by_role('button',name='Save changes',exact=True).click()
            expect(dialog).not_to_be_visible()
            expect(page.locator('h1')).to_have_text('Retail analytics development plan')
            page.locator('[data-edit-milestone=database]').click()
            dialog.locator('[name=title]').fill('Retail analytics data model')
            dialog.get_by_role('button',name='Save changes',exact=True).click()
            expect(dialog).not_to_be_visible()
            expect(page.locator('#milestone-database h2')).to_have_text('Retail analytics data model')
            page.locator('[data-edit-task]').first.click()
            dialog.locator('[name=title]').fill('Validate one retailer CSV workflow')
            dialog.locator('[name=description]').fill('Confirm an input CSV and expected chart with the pilot retailer.')
            dialog.locator('[name=priority]').select_option('critical')
            dialog.locator('[name=estimated_hours]').fill('2.5')
            dialog.locator('[name=status]').select_option('blocked')
            dialog.get_by_role('button',name='Save changes',exact=True).click()
            expect(dialog).not_to_be_visible()
            expect(page.locator('#task-status-'+first_id)).to_have_value('blocked')
            page.locator('#roadmap-status-filter').select_option('blocked')
            expect(page.locator('.roadmap-task:visible')).to_have_count(1)
            page.locator('#roadmap-status-filter').select_option('')
            page.locator('#task-status-'+first_id).select_option('done')
            expect(page.locator('.roadmap-task.task-done')).to_have_count(1)
            with page.expect_download() as download:
                page.locator('[data-export-roadmap]').click()
            assert download.value.suggested_filename=='atlas-development-roadmap.json'
            downloaded=json.loads(Path(download.value.path()).read_text())
            assert downloaded['title']=='Retail analytics development plan'
            # Reject a stale edit from a second tab and preserve the user's unsaved form.
            second=page.context.new_page()
            second.goto(plan_url)
            expect(second.locator('#roadmap-detail')).to_be_visible()
            page.locator('[data-edit-roadmap]').click()
            dialog.locator('[name=title]').fill('Updated from first tab')
            dialog.get_by_role('button',name='Save changes',exact=True).click()
            expect(dialog).not_to_be_visible()
            second.locator('[data-edit-roadmap]').click()
            second.locator('#roadmap-dialog [name=title]').fill('Stale overwrite')
            second.locator('#roadmap-dialog button[type=submit]').click()
            expect(second.locator('#roadmap-edit-error')).to_contain_text('another tab')
            assert second.locator('#roadmap-dialog [name=title]').input_value()=='Stale overwrite'
            second.locator('#roadmap-dialog [data-close-dialog]').click()
            second.locator('[data-reload-roadmap]').click()
            expect(second.locator('h1')).to_have_text('Updated from first tab')
            second.close()
            page.reload()
            expect(page.locator('h1')).to_have_text('Updated from first tab')
            expect(page.locator('#task-status-'+first_id)).to_have_value('done')
            # A real process restart uses the same temporary DB and signing secret.
            server.terminate();server.wait(timeout=10)
            server=start_server(logfile)
            page.reload()
            expect(page.locator('#roadmap-detail')).to_be_visible()
            expect(page.locator('#task-status-'+first_id)).to_have_value('done')
            for theme in ['blue','purple','black','white','pink','gold','green','teal','indigo','rose','amber','slate']:
                page.locator('#theme-toggle').click()
                page.locator(f'#header-themes [data-theme-choice={theme}]').click()
                expect(page.locator('html')).to_have_attribute('data-theme',theme)
            page.locator('#theme-toggle').click()
            page.locator('#header-themes [data-theme-choice=blue]').click()
            for width in [1536,1024,768,390,320]:
                page.set_viewport_size({'width':width,'height':900})
                for route in [plan_url,BASE+'/build-plans',BASE+'/saas-builder']:
                    page.goto(route)
                    expect(page.locator('h1')).to_be_visible()
                    if route==plan_url:expect(page.locator('.roadmap-milestone')).to_have_count(8)
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),f'Overflow {width}px {route}'
                if width in [1536,390]:
                    page.goto(plan_url)
                    expect(page.locator('#roadmap-detail')).to_be_visible()
                    page.screenshot(path=str(OUT/f'roadmap-{width}.png'),full_page=True)
                    page.locator('[data-edit-task]').first.click()
                    expect(page.locator('#roadmap-dialog')).to_be_visible()
                    assert page.locator('#roadmap-dialog').evaluate('(el)=>el.scrollWidth<=el.clientWidth')
                    page.screenshot(path=str(OUT/f'editor-{width}.png'))
                    page.locator('#roadmap-dialog [data-close-dialog]').click()
            page.goto(BASE+'/build-plans')
            expect(page.locator('.roadmap-history-card')).to_have_count(1)
            expect(page.locator('.roadmap-history-card')).to_contain_text('Updated from first tab')
            page.get_by_role('link',name='Resume roadmap',exact=False).click()
            expect(page.locator('#task-status-'+first_id)).to_have_value('done')
            # Complete the entire roadmap through the browser's authenticated API and verify UI aggregation.
            plan=page.request.get(BASE+'/api/build-plans/'+plan_url.rsplit('/',1)[1]).json()
            for milestone in plan['milestones']:
                for task in milestone['tasks']:
                    response=page.request.patch(f'{BASE}/api/build-plans/{plan["id"]}/tasks/{task["id"]}',data={'status':'done','expected_revision':plan['revision']})
                    assert response.status==200
                    plan=response.json()
            page.reload()
            expect(page.locator('.roadmap-overview .roadmap-progress strong')).to_have_text('100% complete')
            expect(page.locator('.roadmap-task.task-done')).to_have_count(tasks)
            page.goto(BASE+'/dashboard')
            page.locator('#logout-button').click()
            expect(page).to_have_url(BASE+'/')
            page.goto(plan_url)
            expect(page.get_by_role('heading',name='Sign in to save and track roadmaps')).to_be_visible()
            browser.close()
        assert not errors,errors
        return {'status':'passed','page_errors':errors,'task_count':tasks,'widths':[1536,1024,768,390,320],
                'checks':['idea submission','multi-project selection','sign-in and registration continuation','generation','8 milestones',
                          'overview editing','milestone editing','task editing','status updates','progress','status filtering','download',
                          'stale edit rejection','reload','server restart persistence','12 themes','responsive layouts','edit dialog',
                          'private history','resume','100 percent completion','guest access']}
    finally:
        server.terminate();server.wait(timeout=10)

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='atlas-phase22-') as directory:
        os.environ['DATABASE_URL']='sqlite:///'+directory+'/browser.db'
        os.environ['JWT_SECRET']=secrets.token_urlsafe(48)
        os.environ['SMTP_HOST']=''
        with (OUT/'server.log').open('w') as logfile:
            result=checks(logfile)
        (OUT/'browser-results.json').write_text(json.dumps(result,indent=2))
        print(json.dumps(result,indent=2))
if __name__=='__main__':main()
