import csv
import io
from unittest.mock import patch

import pytest
from sqlalchemy import select
from backend.database import Session, engine
from backend.models import Administrator, DeveloperLead, Opportunity, User
from backend.notifications import notify_lead


def payload(client, **changes):
    return {
        'name': 'Enquiry Test', 'email': 'enquiry@example.invalid', 'phone': '+919876543210',
        'company': 'Test company', 'business_idea': 'A support assistant for our company product documents.',
        'required_customizations': 'Adapt to our workflows', 'required_features': 'Document answers with citations',
        'application_id': client.get('/api/apps?limit=1').json()['items'][0]['id'],
        'budget_range': '₹2–5 lakh', 'expected_timeline': '1–3 months', 'consent': True, **changes,
    }


def admin_login(client):
    client.cookies.clear()
    account = {'name': 'Admin Test', 'email': 'admin-test@example.invalid', 'password': 'admin-test-password-123'}
    with Session.begin() as db:
        user = db.scalar(select(User).where(User.email == account['email']))
    if not user:
        assert client.post('/api/auth/register', json=account).status_code == 201
        with Session.begin() as db:
            user = db.scalar(select(User).where(User.email == account['email']))
            db.add(Administrator(user_id=user.id))
    assert client.post('/api/auth/login', json=account).status_code == 200


def test_guest_submission_persistence_privacy_and_deletion(client):
    client.cookies.clear()
    response = client.post('/api/leads', json=payload(client))
    assert response.status_code == 201
    result = response.json()
    assert set(result) == {'message', 'deletion_token'}
    assert 'enquiry@example.invalid' not in response.text and 'private_notes' not in response.text
    engine.dispose()
    with Session() as db:
        lead = db.scalar(select(DeveloperLead).where(DeveloperLead.email == 'enquiry@example.invalid').order_by(DeveloperLead.id.desc()))
        lead_id = lead.id
        assert lead.project_url.startswith('https://github.com/')
        assert lead.required_features and lead.required_customizations and lead.consent
        assert lead.deletion_token_hash != result['deletion_token']
        assert lead.status == 'new'
    assert client.get('/api/admin/leads/'+str(lead_id)).status_code == 401
    assert client.get('/api/leads/'+str(lead_id)).status_code == 404
    assert client.post('/api/leads/deletion', json={'deletion_token':result['deletion_token']}).status_code == 200
    with Session() as db: assert db.get(DeveloperLead, lead_id) is None
    assert client.post('/api/leads/deletion', json={'deletion_token':result['deletion_token']}).status_code == 404


@pytest.mark.parametrize('change',[
    {'name':' '}, {'email':'bad'}, {'phone':'abc'}, {'business_idea':'short'},
    {'consent':False}, {'consent':'true'}, {'consent':1}, {'name':'<script>alert(1)</script>'},
    {'additional_notes':'a\x00b'}, {'email':'test@example.invalid\r\nBcc: attack@example.invalid'},
    {'private_notes':'public users cannot set this'}, {'status':'won'}, {'project_url':'javascript:alert(1)'},
    {'application_id':-1}, {'required_features':'x'*3001},
])
def test_submission_validation(client, change):
    assert client.post('/api/leads', json=payload(client, **change)).status_code == 422


def test_honeypot_rate_limit_and_csrf(client):
    assert client.post('/api/leads', json=payload(client, website='https://spam.invalid')).status_code == 400
    for _ in range(4): assert client.post('/api/leads', json=payload(client,website='spam')).status_code == 400
    assert client.post('/api/leads', json=payload(client)).status_code == 429
    assert client.post('/api/leads', json=payload(client),headers={'Origin':'https://evil.invalid'}).status_code == 403
    assert client.post('/api/leads', json=payload(client),headers={'Sec-Fetch-Site':'cross-site'}).status_code == 403
    assert client.post('/api/leads',json={'name':'a'*70000}).status_code == 413


def test_all_admin_routes_deny_guests_and_regular_users(client):
    paths=['/api/admin/leads','/api/admin/leads/stats','/api/admin/leads/export','/api/admin/leads/1','/admin/leads']
    client.cookies.clear()
    for path in paths: assert client.get(path).status_code == 401
    assert client.patch('/api/admin/leads/1', json={}).status_code == 401
    assert client.delete('/api/admin/leads/1').status_code == 401
    account={'name':'Ordinary','email':'ordinary@example.invalid','password':'ordinary-password-123'}
    assert client.post('/api/auth/register',json=account).status_code == 201
    assert client.get('/api/auth/me').json()['is_admin'] is False
    for path in paths: assert client.get(path).status_code == 403
    assert client.patch('/api/admin/leads/1',json={'status':'won'}).status_code == 403
    assert client.delete('/api/admin/leads/1').status_code == 403
    assert client.post('/api/auth/register',json={**account,'email':'malicious@example.invalid','is_admin':True}).json().get('is_admin') is not True
    client.cookies.clear()


def test_admin_management_filters_statistics_export_delete(client):
    client.cookies.clear()
    submitted = client.post('/api/leads',json=payload(client,name='=FORMULA()',company='Unique Pipeline Co')).json()
    admin_login(client)
    assert client.get('/admin/leads').status_code == 200
    assert client.get('/api/auth/me').json()['is_admin'] is True
    response=client.get('/api/admin/leads',params={'q':'Unique Pipeline Co'}).json()
    assert response['total'] == 1
    lead_id=response['items'][0]['id']
    assert 'deletion_token_hash' not in str(response)
    for status in ['contacted','requirements_gathered','quotation_sent','won','lost','quotation_sent']:
        response=client.patch(f'/api/admin/leads/{lead_id}',json={'status':status,'quoted_amount':'250000.50','private_notes':'Private only','quote_currency':'INR'})
        assert response.status_code == 200
        assert response.json()['status'] == status and response.json()['private_notes'] == 'Private only'
    for invalid in [{'status':'not-valid'},{'quoted_amount':-1},{'quoted_amount':'NaN'},{'quoted_amount':'1.123'},{'name':None},{'email':'bad'},{'phone':'bad'}]:
        assert client.patch(f'/api/admin/leads/{lead_id}',json=invalid).status_code == 422
    assert client.patch(f'/api/admin/leads/{lead_id}',json={'company':'Changed company','required_customizations':'CRM integration'}).status_code == 200
    lead=client.get(f'/api/admin/leads/{lead_id}').json()
    assert lead['whatsapp_link']=='https://wa.me/919876543210'
    assert lead['email_link'].startswith('mailto:')
    stats=client.get('/api/admin/leads/stats').json()
    assert stats['qualified'] >= 1 and stats['pipeline_by_currency']['INR']=='250000.50'
    assert client.get('/api/admin/leads?status=quotation_sent').json()['total'] >= 1
    assert client.get('/api/admin/leads?status=invalid').status_code == 422
    export=client.get('/api/admin/leads/export?q=Changed%20company')
    rows=list(csv.DictReader(io.StringIO(export.content.decode('utf-8-sig'))))
    assert rows[0]['name']=="'=FORMULA()" and rows[0]['private_notes']=='Private only'
    assert 'deletion_token_hash' not in export.text
    assert export.headers['cache-control']=='no-store'
    assert client.get('/api/admin/leads?q=does-not-exist').json()['total'] == 0
    assert client.delete(f'/api/admin/leads/{lead_id}').status_code == 200
    assert client.get(f'/api/admin/leads/{lead_id}').status_code == 404
    client.cookies.clear()
    assert client.post('/api/leads/deletion',json={'deletion_token':submitted['deletion_token']}).status_code == 404


def test_catalog_grounded_matching_roadmap_and_lead_context(client):
    client.cookies.clear()
    request={'business_idea':'Analyze Excel and CSV data with natural language questions and charts.','technology':'Python','target_audience':'Small retailers','industry':'Retail','difficulty':'Beginner'}
    result=client.post('/api/opportunities',json=request)
    assert result.status_code == 201
    result=result.json()
    assert result['recommendations']
    assert result['requirements'] and 'Data analysis' in result['requirements']
    token=result['token']
    assert client.get('/api/opportunities/'+token).json()['business_idea'] == request['business_idea']
    matches=result['recommendations']
    assert matches[0]['slug'] in {'ai-data-analysis-agent', 'ai-data-visualisation-agent'}
    assert 'ai-data-analysis-agent' in [match['slug'] for match in matches[:3]]
    for match in matches:
        source=client.get('/api/apps/'+match['slug']).json()
        assert match['technologies']==source['technologies']
        assert match['github_url']==source['github_url']
        assert match['difficulty']=='Beginner'
        assert match['reusable_features'] and match['match_reasons'] and match['missing_features']
        assert match['commercial_potential']['audience']=='Small retailers'
        assert 'match_percentage' not in match
    match=matches[0]
    plan=client.get(f"/api/opportunities/{token}/plans/{match['application_id']}").json()
    assert len(plan['phases']) == 5 and plan['project_url']==match['github_url']
    assert client.get(f'/api/opportunities/{token}/plans/999999').status_code == 404
    assert client.get('/api/opportunities/'+'x'*43).status_code == 404
    submitted=client.post('/api/leads',json=payload(client,application_id=match['application_id'],opportunity_token=token,business_idea=request['business_idea']))
    assert submitted.status_code == 201
    with Session() as db:
        lead=db.scalar(select(DeveloperLead).where(DeveloperLead.opportunity_id.is_not(None)).order_by(DeveloperLead.id.desc()))
        opp_id=lead.opportunity_id
        assert lead.opportunity.business_idea == request['business_idea']
    assert client.post('/api/leads/deletion',json={'deletion_token':submitted.json()['deletion_token']}).status_code == 200
    with Session() as db: assert db.get(Opportunity,opp_id) is None
    assert client.post('/api/opportunities',json={**request,'technology':'NotInCatalog'}).json()['recommendations']==[]
    assert client.post('/api/opportunities',json={'business_idea':'zzzzqqqqxxxxx unusualzzzzz'}).json()['recommendations']==[]
    assert client.post('/api/leads',json=payload(client,application_id=999999)).status_code == 404


def test_notification_failure_never_loses_lead(client, monkeypatch):
    client.cookies.clear()
    monkeypatch.setenv('SMTP_HOST','smtp.example.invalid')
    monkeypatch.setenv('SMTP_FROM','atlas@example.invalid')
    monkeypatch.setenv('DEVELOPER_EMAIL','developer@example.invalid')
    with patch('backend.notifications.smtplib.SMTP',side_effect=OSError('offline')):
        result=client.post('/api/leads',json=payload(client))
    assert result.status_code == 201
    assert client.post('/api/leads/deletion',json={'deletion_token':result.json()['deletion_token']}).status_code == 200
    monkeypatch.delenv('SMTP_HOST')
    notify_lead(1,'unused@example.invalid')  # Unconfigured SMTP is a safe no-op.
