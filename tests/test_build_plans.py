"""Phase 2.2: generation, persistence, editing, conflicts and account isolation."""
import secrets
from datetime import timedelta
import pytest
from sqlalchemy import func, inspect, select
from backend.database import Base, Session, engine
from backend.models import BuildPlanTask, Opportunity, SaaSBuildPlan, User, utcnow

IDEA = {'business_idea': 'Analyze Excel and CSV data with natural language questions and charts.',
        'technology': 'Python', 'target_audience': 'Small retailers', 'industry': 'Retail', 'difficulty': 'Beginner'}

def register(client):
    client.cookies.clear()
    account = {'name': 'Roadmap Tester', 'email': secrets.token_hex(8)+'@example.invalid', 'password': 'roadmap-test-password-123'}
    response = client.post('/api/auth/register', json=account)
    assert response.status_code == 201
    return response.json()

@pytest.fixture
def context(client):
    user = register(client)
    opp = client.post('/api/opportunities', json=IDEA).json()
    assert len(opp['recommendations']) >= 2
    yield user, opp
    client.cookies.clear()

def generate(client, opp, count=2):
    response = client.post('/api/build-plans', json={'opportunity_token': opp['token'],
        'application_ids': [m['application_id'] for m in opp['recommendations'][:count]]})
    assert response.status_code == 201, response.text
    return response.json()

def test_generate_validated_project_specific_roadmap_and_persistence(client, context):
    user, opp = context
    plan = generate(client, opp)
    assert [m['key'] for m in plan['milestones']] == ['architecture','database','backend','frontend','ai','security','testing','deployment']
    assert plan['business_idea'] == IDEA['business_idea'] and plan['preferences']['target_audience'] == 'Small retailers'
    assert plan['selected_projects'] == opp['recommendations'][:2]
    tasks = [t for m in plan['milestones'] for t in m['tasks']]
    assert plan['progress']['total'] == len(tasks) and plan['progress']['percent'] == 0
    assert plan['progress']['estimated_hours'] == sum(t['estimated_hours'] for t in tasks)
    assert all(t['status']=='todo' and t['title'] and t['description'] and t['estimated_hours']>0 for t in tasks)
    for project in opp['recommendations'][:2]:
        source_tasks = [t for t in tasks if t['application_id'] == project['application_id']]
        assert source_tasks and any(project['github_url'] in t['description'] for t in source_tasks)
        assert any(project['reusable_features'][0] in t['description'] for t in source_tasks)
    assert all(m['acceptance_criteria'] for m in plan['milestones'])
    assert client.get('/api/build-plans/'+str(plan['id'])).json() == plan
    with Session() as db:
        saved = db.get(SaaSBuildPlan, plan['id'])
        assert saved.user_id == user['id'] and len(saved.tasks) == len(tasks)
        assert 'tasks' not in saved.roadmap['milestones'][0]  # one mutable task source of truth

@pytest.mark.parametrize('change', [
    {'application_ids': []}, {'application_ids': [-1]}, {'application_ids': [True]},
    {'application_ids': ['1']}, {'application_ids': [1,1]}, {'application_ids': list(range(1,8))},
    {'application_ids': [999999]}, {'opportunity_token':'bad'}, {'title':'cannot inject generated content'},
    {'user_id':999},
])
def test_generation_rejects_invalid_input_without_writes(client, context, change):
    _, opp=context
    with Session() as db: before=db.scalar(select(func.count(SaaSBuildPlan.id)))
    body={'opportunity_token':opp['token'],'application_ids':[opp['recommendations'][0]['application_id']]}
    assert client.post('/api/build-plans',json={**body,**change}).status_code == 422
    with Session() as db: assert db.scalar(select(func.count(SaaSBuildPlan.id))) == before

def test_unknown_opportunity_and_empty_recommendations(client, context):
    _, opp=context
    body={'opportunity_token':'x'*43,'application_ids':[opp['recommendations'][0]['application_id']]}
    assert client.post('/api/build-plans',json=body).status_code==404
    empty=client.post('/api/opportunities',json={'business_idea':'zzzzqqqqxxxxx unusualzzzzz'}).json()
    assert client.post('/api/build-plans',json={**body,'opportunity_token':empty['token']}).status_code==422

def test_edit_plan_milestone_task_and_progress_conflicts(client, context):
    _, opp=context
    plan=generate(client,opp,1);url='/api/build-plans/'+str(plan['id'])
    response=client.patch(url,json={'title':'Retail analytics pilot','summary':'Deliver a validated retail workflow.','expected_revision':1})
    assert response.status_code==200
    plan=response.json();assert plan['title']=='Retail analytics pilot' and plan['revision']==2
    assert client.patch(url,json={'title':'Stale overwrite','expected_revision':1}).status_code==409
    plan=client.patch(url,json={'milestone':{'key':'database','title':'Retail data model','description':'Account, tenant and analysis records.'},'expected_revision':2}).json()
    assert plan['milestones'][1]['title']=='Retail data model'
    task=plan['milestones'][0]['tasks'][0];taskurl=url+'/tasks/'+str(task['id'])
    plan=client.patch(taskurl,json={'title':'Confirm customer workflow','description':'Record a real CSV input and expected chart output.',
        'priority':'critical','estimated_hours':2.5,'status':'in_progress','expected_revision':plan['revision']}).json()
    assert plan['progress']['in_progress']==1 and plan['progress']['status']=='in_progress'
    edited=plan['milestones'][0]['tasks'][0]
    assert edited['title']=='Confirm customer workflow' and edited['estimated_hours']==2.5
    assert client.patch(taskurl,json={'status':'blocked','expected_revision':3}).status_code==409
    for status in ['blocked','done','todo']:
        response=client.patch(taskurl,json={'status':status,'expected_revision':plan['revision']})
        assert response.status_code==200
        plan=response.json()
        assert plan['progress']['blocked']==int(status=='blocked')
        assert plan['progress']['done']==int(status=='done')
        assert plan['progress']['remaining_hours']==plan['progress']['estimated_hours']-(2.5 if status=='done' else 0)
    # Complete every task to prove milestone and overall progress use current persisted task state.
    for milestone in plan['milestones']:
        for item in milestone['tasks']:
            plan=client.patch(url+'/tasks/'+str(item['id']),json={'status':'done','expected_revision':plan['revision']}).json()
    assert plan['progress']['percent']==100 and plan['progress']['status']=='done'
    assert all(m['progress']['status']=='done' for m in plan['milestones'])
    assert client.get(url).json()==plan

@pytest.mark.parametrize('change', [
    {'status':'invalid'}, {'priority':'urgent'}, {'estimated_hours':-1}, {'estimated_hours':161},
    {'estimated_hours':True}, {'estimated_hours':'NaN'}, {'title':' '}, {'description':'<script>oops</script>'},
    {'status':None}, {'title':None}, {'application_id':1}, {'plan_id':1}, {},
])
def test_invalid_task_updates_are_atomic(client, context, change):
    _,opp=context;plan=generate(client,opp,1);url='/api/build-plans/'+str(plan['id'])
    task=plan['milestones'][0]['tasks'][0]
    assert client.patch(url+'/tasks/'+str(task['id']),json={**change,'expected_revision':1}).status_code==422
    assert client.get(url).json()==plan

def test_plan_validation(client, context):
    _,opp=context;plan=generate(client,opp,1);url='/api/build-plans/'+str(plan['id'])
    for change in [{},{'title':None},{'summary':''},{'revision':99},{'milestone':{'key':'unknown','title':'X','description':'Y'}}, {'title':'<b>HTML</b>'}]:
        assert client.patch(url,json={'expected_revision':1,**change}).status_code==422
    assert client.patch(url,json={'title':'Missing revision'}).status_code==422
    assert client.get(url).json()==plan

def test_guests_other_users_and_foreign_tasks_are_denied(client, context):
    owner,opp=context;plan=generate(client,opp,1);url='/api/build-plans/'+str(plan['id'])
    taskurl=url+'/tasks/'+str(plan['milestones'][0]['tasks'][0]['id'])
    otherplan=generate(client,opp,1)
    foreign=otherplan['milestones'][0]['tasks'][0]['id']
    assert client.patch(url+'/tasks/'+str(foreign),json={'status':'done','expected_revision':1}).status_code==404
    client.cookies.clear()
    for path in ['/api/build-plans',url]:assert client.get(path).status_code==401
    assert client.post('/api/build-plans',json={'opportunity_token':opp['token'],'application_ids':[opp['recommendations'][0]['application_id']]}).status_code==401
    for path in [url,taskurl]:assert client.patch(path,json={'status':'done','expected_revision':1}).status_code==401
    register(client)
    assert client.get('/api/build-plans').json()['total']==0
    assert client.get(url).status_code==404
    assert client.patch(url,json={'title':'Stolen','expected_revision':1}).status_code==404
    assert client.patch(taskurl,json={'status':'done','expected_revision':1}).status_code==404
    assert client.get('/api/build-plans/99999999').status_code==404
    with Session() as db:
        assert db.get(SaaSBuildPlan,plan['id']).user_id==owner['id']
        assert db.get(BuildPlanTask,plan['milestones'][0]['tasks'][0]['id']).status=='todo'

def test_history_pagination_and_retained_snapshot(client, context):
    user,opp=context;first=generate(client,opp,1);second=generate(client,opp,2)
    listing=client.get('/api/build-plans?limit=1').json()
    assert listing['total']==2 and listing['items'][0]['id']==second['id']
    assert client.get('/api/build-plans?limit=1&offset=1').json()['items'][0]['id']==first['id']
    assert client.get('/api/build-plans?limit=0').status_code==422
    assert client.get('/api/build-plans?offset=-1').status_code==422
    # Expiration and privacy deletion may remove an opportunity, while the private saved snapshot remains.
    with Session() as db:
        opportunity=db.scalar(select(Opportunity).where(Opportunity.token==opp['token']))
        opportunity.created_at=utcnow()-timedelta(days=31);db.commit()
    client.post('/api/opportunities',json=IDEA)
    with Session() as db:
        saved=db.get(SaaSBuildPlan,first['id']);assert saved.opportunity_id is None
    engine.dispose()
    assert client.get('/api/build-plans/'+str(first['id'])).json()==first
    Base.metadata.create_all(engine)  # repeated safe initialization preserves existing accounts/plans
    with Session() as db:
        assert db.get(User,user['id']) and db.get(SaaSBuildPlan,second['id'])
    tables=inspect(engine).get_table_names()
    assert 'saas_build_plans' in tables and 'build_plan_tasks' in tables

def test_csrf_and_generation_rate_limit(client, context):
    _,opp=context
    body={'opportunity_token':opp['token'],'application_ids':[opp['recommendations'][0]['application_id']]}
    assert client.post('/api/build-plans',json=body,headers={'Origin':'https://evil.invalid'}).status_code==403
    assert client.post('/api/build-plans',json=body,headers={'Sec-Fetch-Site':'cross-site'}).status_code==403
    for _ in range(20):assert client.post('/api/build-plans',json=body).status_code==201
    assert client.post('/api/build-plans',json=body).status_code==429

def test_additive_initialization_preserves_legacy_database(tmp_path):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session as SQLSession
    upgrade_engine=create_engine('sqlite:///'+str(tmp_path/'legacy.db'))
    legacy=[table for name,table in Base.metadata.tables.items() if name not in {'saas_build_plans','build_plan_tasks'}]
    Base.metadata.create_all(upgrade_engine,tables=legacy)
    with SQLSession(upgrade_engine) as db:
        user=User(name='Existing account',email='legacy@example.invalid',password_hash='unchanged-hash',token_version=7)
        db.add(user);db.commit();user_id=user.id
    assert 'saas_build_plans' not in inspect(upgrade_engine).get_table_names()
    Base.metadata.create_all(upgrade_engine)
    Base.metadata.create_all(upgrade_engine)
    with SQLSession(upgrade_engine) as db:
        user=db.get(User,user_id)
        assert user.email=='legacy@example.invalid' and user.password_hash=='unchanged-hash' and user.token_version==7
        assert db.scalar(select(func.count(SaaSBuildPlan.id)))==0
        assert db.scalar(select(func.count(BuildPlanTask.id)))==0
    assert 'saas_build_plans' in inspect(upgrade_engine).get_table_names()
    upgrade_engine.dispose()
