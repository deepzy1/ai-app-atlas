"""Phase 2.3 acceptance: qualification, conversion, history and privacy boundaries."""
import csv
import io
from decimal import Decimal
from datetime import timedelta
import pytest
from sqlalchemy import MetaData, Table, create_engine, event, func, inspect, select
from sqlalchemy.orm import Session as SQLSession
from backend.database import Base, Session
from backend.lead_schemas import CONSENT_TEXT, CONSENT_VERSION
from backend.migrations import LEAD_COLUMNS, upgrade
from backend.models import DeveloperLead, LeadActivity, LeadFollowUp, Opportunity, SaaSBuildPlan, User, utcnow
from test_leads import admin_login, payload
from test_build_plans import IDEA, generate, register

@pytest.fixture(autouse=True)
def clean_created_enquiries(client):
    # The older suite shares one disposable database and asserts exact totals.
    with Session() as db:
        previous = set(db.scalars(select(DeveloperLead.id)))
    yield
    with Session.begin() as db:
        for lead in db.scalars(select(DeveloperLead)):
            if lead.id not in previous:
                db.delete(lead)


def submit(client, **changes):
    response = client.post('/api/leads', json=payload(client, **changes))
    assert response.status_code == 201, response.text
    receipt = response.json()
    with Session() as db:
        lead_id = db.scalar(select(DeveloperLead.id).order_by(DeveloperLead.id.desc()).limit(1))
    return lead_id, receipt


def test_plan_to_enquiry_snapshot_custom_requirements_and_deletion(client):
    register(client)
    opp = client.post('/api/opportunities', json=IDEA).json()
    plan = generate(client, opp)
    lead_id, receipt = submit(client, application_id=None, build_plan_id=plan['id'],
        project_scope='Pilot for a single retail team', required_features='Private uploaded CSV analysis',
        technology_preferences='Python and SQLite', additional_notes='Keep the pilot within our network.')
    assert set(receipt) == {'message', 'deletion_token'}
    with Session() as db:
        lead = db.get(DeveloperLead, lead_id)
        assert lead.build_plan_id == plan['id']
        assert lead.selected_projects == plan['selected_projects']
        assert lead.build_plan_snapshot == plan
        assert lead.opportunity_id is not None
        assert lead.project_scope == 'Pilot for a single retail team'
        assert lead.technology_preferences == 'Python and SQLite'
        assert lead.consent_at and lead.consent_version == CONSENT_VERSION and lead.consent_text == CONSENT_TEXT
    assert client.patch(f"/api/build-plans/{plan['id']}", json={'expected_revision':1,'summary':'New scope for a different future pilot'}).status_code == 200
    # Customer-owned responses never include developer records, even for this plan owner.
    assert client.get(f'/api/admin/leads/{lead_id}').status_code == 403
    assert all(word not in client.get(f"/api/build-plans/{plan['id']}").text for word in ['private_notes','quoted_amount','qualification_notes'])
    admin_login(client)
    lead = client.get(f'/api/admin/leads/{lead_id}').json()
    assert lead['build_plan_snapshot']['summary'] == plan['summary']
    assert 'deletion_token_hash' not in str(lead)
    assert lead['qualification']['status'] == 'needs_review'
    assert lead['qualification']['missing'] == []
    assert client.post(f'/api/admin/leads/{lead_id}/communications',json={'channel':'internal','outcome':'note','summary':'Private discussion'}).status_code == 201
    assert client.post(f'/api/admin/leads/{lead_id}/follow-ups',json={'summary':'Call decision maker','due_at':(utcnow()+timedelta(days=1)).isoformat()}).status_code == 201
    client.cookies.clear()
    assert client.post('/api/leads/deletion',json={'deletion_token':receipt['deletion_token']}).status_code == 200
    with Session() as db:
        assert db.get(DeveloperLead,lead_id) is None
        assert db.scalar(select(func.count()).select_from(LeadActivity).where(LeadActivity.lead_id == lead_id)) == 0
        assert db.scalar(select(func.count()).select_from(LeadFollowUp).where(LeadFollowUp.lead_id == lead_id)) == 0
        assert db.get(SaaSBuildPlan,plan['id']) is not None
    assert client.post('/api/leads/deletion',json={'deletion_token':receipt['deletion_token']}).status_code == 404


def test_plan_submission_enforces_owner_and_membership(client):
    register(client)
    opp = client.post('/api/opportunities',json=IDEA).json()
    plan = generate(client,opp)
    body = payload(client, application_id=None, build_plan_id=plan['id'])
    client.cookies.clear()
    assert client.post('/api/leads',json=body).status_code == 401
    register(client)
    assert client.post('/api/leads',json=body).status_code == 404
    assert client.post('/api/leads',json={**body,'build_plan_id':9999999}).status_code == 404
    owned = generate(client,opp)
    excluded = next(a['id'] for a in client.get('/api/apps?limit=250').json()['items'] if a['id'] not in [m['application_id'] for m in owned['selected_projects']])
    assert client.post('/api/leads',json={**body,'build_plan_id':owned['id'],'application_id':excluded}).status_code == 422
    another = client.post('/api/opportunities',json=IDEA).json()
    assert client.post('/api/leads',json={**body,'build_plan_id':owned['id'],'opportunity_token':another['token']}).status_code == 422


@pytest.mark.parametrize('change',[
    {'build_plan_id':True}, {'build_plan_id':'1'}, {'project_scope':'x'*3001},
    {'technology_preferences':'x'*501}, {'consent_at':'2020-01-01'}, {'consent_version':'forged'},
    {'build_plan_snapshot':{}}, {'selected_projects':[]}, {'qualification_status':'qualified'},
    {'quote_status':'sent'}, {'quote_sent_at':'2026-01-01'},
])
def test_customer_cannot_set_private_or_server_context_fields(client,change):
    assert client.post('/api/leads',json=payload(client,**change)).status_code == 422


def test_qualification_quotes_conflicts_and_lifecycle(client):
    lead_id,_ = submit(client,project_scope='One tenant pilot',technology_preferences='Python')
    admin_login(client)
    path=f'/api/admin/leads/{lead_id}'
    assert client.patch(path,json={'qualification_status':'qualified','qualification_notes':'Budget and buyer verified'}).status_code == 200
    assert client.patch(path,json={'quote_status':'sent'}).status_code == 422
    assert client.get(path).json()['quote_sent_at'] is None
    draft=client.patch(path,json={'quoted_amount':'1400.50','quote_currency':'USD','quote_description':'CSV pilot delivery in three milestones'}).json()
    assert draft['quote_status']=='draft' and draft['status']=='new'
    sent=client.patch(path,json={'quote_status':'sent','expected_revision':draft['revision']}).json()
    assert sent['quote_status']=='sent' and sent['status']=='quotation_sent' and sent['quote_sent_at']
    assert client.patch(path,json={'private_notes':'Stale overwrite','expected_revision':draft['revision']}).status_code == 409
    assert client.get(path).json()['private_notes']==''
    assert client.patch(path,json={'quote_status':'accepted','status':'lost'}).status_code == 422
    assert client.patch(path,json={'quote_status':'accepted','quoted_amount':None}).status_code == 422
    won=client.patch(path,json={'quote_status':'accepted','status':'quotation_sent'}).json()
    assert won['status']=='won' and won['quote_status']=='accepted'
    assert won['quote_sent_at']==sent['quote_sent_at']
    lost=client.patch(path,json={'quote_status':'declined'}).json()
    assert lost['status']=='lost'
    assert client.patch(path,json={'qualification_status':'not_fit'}).json()['qualification_status']=='not_fit'
    assert client.patch(path,json={'status':'contacted','quote_status':'draft','quoted_amount':None}).status_code == 200
    final=client.get(path).json()
    assert final['quote_sent_at']==sent['quote_sent_at']
    changes=[a for a in final['activities'] if a['kind']=='lead_updated']
    assert any(a['details']['after']['quote_status']=='accepted' for a in changes)
    assert any(a['details']['after']['quote_description']=='CSV pilot delivery in three milestones' for a in changes)
    assert client.patch(path,json={}).status_code == 422


def test_communications_follow_ups_filters_and_private_csv(client):
    lead_id,_=submit(client,name='Follow-up Client')
    other,_=submit(client,name='Other Client')
    admin_login(client)
    path=f'/api/admin/leads/{lead_id}'
    before=client.get(path).json()
    for channel in ['email','whatsapp']:
        item=client.post(path+'/communications',json={'channel':channel,'outcome':'compose_opened','summary':'Compose opened; delivery unverified'}).json()
        assert item['outcome']=='compose_opened' and item['details']['source']=='external_compose_link'
    after=client.get(path).json()
    assert (after['status'],after['quote_sent_at'],after['revision'])==(before['status'],before['quote_sent_at'],before['revision'])
    assert client.post(path+'/communications',json={'channel':'email','outcome':'sent','summary':'Developer reports follow-up sent'}).json()['details']['source']=='developer_reported'
    assert client.post(path+'/communications',json={'channel':'phone','outcome':'compose_opened','summary':'Bad channel'}).status_code==422
    assert client.post(path+'/communications',json={'channel':'email','outcome':'sent','summary':'<script>bad</script>'}).status_code==422
    assert client.post(path+'/follow-ups',json={'summary':'No timezone','due_at':'2026-12-01T10:00'}).status_code==422
    assert client.post(path+'/follow-ups',json={'summary':'','due_at':'bad'}).status_code==422
    due=(utcnow()-timedelta(hours=1)).isoformat()
    follow=client.post(path+'/follow-ups',json={'summary':'Discuss scope','due_at':due}).json()
    assert follow['completed_at'] is None
    assert client.get('/api/admin/leads',params={'follow_up':'overdue','q':'Follow-up Client'}).json()['total']==1
    assert client.patch(f'/api/admin/leads/{other}/follow-ups/{follow["id"]}',json={'completed':True}).status_code==404
    assert client.patch(path+f'/follow-ups/{follow["id"]}',json={'completed':'yes'}).status_code==422
    for completed in [True,False,True]:
        result=client.patch(path+f'/follow-ups/{follow["id"]}',json={'completed':completed}).json()
        assert bool(result['completed_at'])==completed
    assert client.get('/api/admin/leads',params={'follow_up':'pending','q':'Follow-up Client'}).json()['total']==0
    assert client.get('/api/admin/leads?qualification_status=qualified&q=Follow-up').json()['total']==0
    assert client.get('/api/admin/leads?follow_up=invalid').status_code==422
    assert client.get('/api/admin/leads?qualification_status=invalid').status_code==422
    client.patch(path,json={'qualification_status':'qualified','private_notes':'Private proposal notes','project_scope':'Distinct pilot scope'})
    assert client.get('/api/admin/leads?q=Distinct%20pilot%20scope').json()['total']==1
    export=client.get('/api/admin/leads/export?q=Follow-up&qualification_status=qualified')
    rows=list(csv.DictReader(io.StringIO(export.content.decode('utf-8-sig'))))
    assert len(rows)==1 and rows[0]['private_notes']=='Private proposal notes'
    assert export.headers['cache-control']=='no-store'
    assert client.delete(path).status_code==200
    with Session() as db:
        assert db.get(LeadFollowUp,follow['id']) is None
        assert db.scalar(select(func.count()).select_from(LeadActivity).where(LeadActivity.lead_id==lead_id))==0


@pytest.mark.parametrize('role',['guest','customer'])
def test_new_admin_endpoints_protected(client,role):
    client.cookies.clear()
    if role=='customer':register(client)
    expected=401 if role=='guest' else 403
    actions=[('POST','/api/admin/leads/1/communications',{'channel':'internal','outcome':'note','summary':'No access'}),
             ('POST','/api/admin/leads/1/follow-ups',{'summary':'Private','due_at':utcnow().isoformat()}),
             ('PATCH','/api/admin/leads/1/follow-ups/1',{'completed':True})]
    for method,path,body in actions:
        assert client.request(method,path,json=body).status_code==expected
    for path in ['/api/admin/leads?qualification_status=qualified','/api/admin/leads/export?follow_up=overdue']:
        assert client.get(path).status_code==expected


def test_metrics_match_actual_records_and_no_currency_mixing(client):
    ids=[submit(client,name='Metrics '+str(i))[0] for i in range(5)]
    admin_login(client)
    for lead_id,changes in zip(ids,[
        {'quoted_amount':'100.10','quote_currency':'USD'},
        {'quoted_amount':'200.20','quote_currency':'INR','quote_status':'sent'},
        {'quoted_amount':'300.30','quote_currency':'EUR','quote_status':'accepted'},
        {'quoted_amount':'400.40','quote_currency':'USD','quote_status':'declined'},
        {'qualification_status':'not_fit'},
    ]):assert client.patch(f'/api/admin/leads/{lead_id}',json=changes).status_code==200
    stats=client.get('/api/admin/leads/stats').json()
    with Session() as db:
        leads=list(db.scalars(select(DeveloperLead)))
    counts={}
    pipeline={}
    for lead in leads:
        counts[lead.status]=counts.get(lead.status,0)+1
        if lead.status not in ['won','lost'] and lead.quote_status in ['draft','sent'] and lead.quoted_amount is not None:
            pipeline[lead.quote_currency]=pipeline.get(lead.quote_currency,Decimal('0.00'))+lead.quoted_amount
    total=len(leads);won=counts.get('won',0);lost=counts.get('lost',0)
    qualified=sum(l.qualification_status=='qualified' for l in leads)
    assert stats['counts']==counts and stats['total']==total and stats['qualified']==qualified
    assert stats['quotations_sent']==sum(l.quote_was_sent for l in leads)
    assert stats['pipeline_by_currency']=={k:str(v) for k,v in pipeline.items()}
    assert stats['conversion_rate']==round(won/total*100,1)
    assert stats['qualification_rate']==round(qualified/total*100,1)
    assert stats['closed_win_rate']==(round(won/(won+lost)*100,1) if won+lost else 0)


def test_real_legacy_upgrade_preserves_records_drafts_and_consent(tmp_path):
    engine=create_engine('sqlite:///'+str(tmp_path/'legacy.db'))
    legacy=MetaData()
    for name,table in Base.metadata.tables.items():
        if name not in ['developer_leads','lead_activities','lead_follow_ups']:table.to_metadata(legacy)
    old=Table('developer_leads',legacy,*(c._copy() for c in DeveloperLead.__table__.columns if c.name not in LEAD_COLUMNS))
    legacy.create_all(engine)
    with SQLSession(engine) as db:
        db.add(User(id=1,name='Existing owner',email='owner@example.invalid',password_hash='unchanged',token_version=3))
        db.add(Opportunity(id=1,token='k'*43,business_idea='Preserve this existing opportunity draft',preferences={'technology':'Python'},recommendations=[]))
        db.flush()
        db.add(SaaSBuildPlan(user_id=1,opportunity_id=1,title='Existing roadmap',summary='Existing summary',business_idea='Existing business requirements',preferences={},selected_projects=[],roadmap={'milestones':[]}))
        db.commit()
    with engine.begin() as connection:
        connection.execute(old.insert().values(name='Legacy Client',email='legacy@example.invalid',business_idea='Existing confidential business requirements',consent=True,status='quotation_sent',quoted_amount=Decimal('500.50'),private_notes='Do not lose private notes',deletion_token_hash='a'*64))
    Base.metadata.create_all(engine)
    def fail_during_upgrade(connection, cursor, statement, parameters, context, executemany):
        if statement.startswith('ALTER TABLE developer_leads ADD COLUMN technology_preferences'):
            raise RuntimeError('Injected migration interruption')
    event.listen(engine, 'before_cursor_execute', fail_during_upgrade)
    with pytest.raises(RuntimeError, match='Injected migration interruption'):
        upgrade(engine)
    event.remove(engine, 'before_cursor_execute', fail_during_upgrade)
    assert 'project_scope' not in {c['name'] for c in inspect(engine).get_columns('developer_leads')}
    upgrade(engine);upgrade(engine)
    with SQLSession(engine) as db:
        lead=db.scalar(select(DeveloperLead))
        assert lead.name=='Legacy Client' and lead.private_notes=='Do not lose private notes'
        assert lead.quoted_amount==Decimal('500.50') and lead.consent
        assert lead.consent_at is None and lead.consent_version=='phase21-legacy' and lead.consent_text==''
        assert lead.qualification_status=='qualified' and lead.quote_status=='sent'
        assert lead.quote_was_sent and lead.quote_sent_at is None
        lead.status = 'won'
        db.commit()
        # Historical quote counts survive lifecycle changes without inventing a sent date.
        from backend.leads import lead_statistics
        assert lead_statistics(db)['quotations_sent'] == 1
        assert lead.build_plan_snapshot=={} and lead.selected_projects==[] and lead.revision==1
        assert db.get(Opportunity,1).token=='k'*43
        assert db.get(User,1).password_hash=='unchanged' and db.get(User,1).token_version==3
        assert db.scalar(select(SaaSBuildPlan)).title=='Existing roadmap'
    assert set(LEAD_COLUMNS)<={c['name'] for c in inspect(engine).get_columns('developer_leads')}
    engine.dispose()


def test_empty_analytics_has_zero_denominators():
    from backend.leads import lead_statistics
    engine = create_engine('sqlite:///:memory:')
    Base.metadata.create_all(engine)
    with SQLSession(engine) as db:
        stats = lead_statistics(db)
        assert stats['total'] == stats['qualified'] == stats['quotations_sent'] == 0
        assert stats['conversion_rate'] == stats['qualification_rate'] == stats['closed_win_rate'] == 0
        assert stats['counts'] == stats['pipeline_by_currency'] == {}
    engine.dispose()
