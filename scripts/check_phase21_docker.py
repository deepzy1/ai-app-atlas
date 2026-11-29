"""Verify a real enquiry survives a Docker restart, then remove only QA data."""
import hashlib
import json
import os
import subprocess
import time
import uuid
import httpx

compose = [os.environ['ATLAS_COMPOSE_BIN']] if os.getenv('ATLAS_COMPOSE_BIN') else ['docker','compose']

def inside(code):
    result=subprocess.run([*compose,'exec','-T','atlas','python','-c',code],capture_output=True,text=True,check=True)
    return result.stdout.strip()

def snapshot():
    return json.loads(inside("from backend.database import Session; from backend.models import User,SavedApp,UserPreference,UserProgress,Application; from sqlalchemy import select,func; import json,hashlib,os; db=Session(); print(json.dumps({'counts':{m.__tablename__:db.scalar(select(func.count()).select_from(m)) for m in [User,SavedApp,UserPreference,UserProgress,Application]},'secret_hash':hashlib.sha256(os.environ['JWT_SECRET'].encode()).hexdigest()}))"))

def main():
    original=snapshot()
    token=None
    with httpx.Client(base_url='http://127.0.0.1:8000',timeout=15) as client:
        try:
            opportunity=client.post('/api/opportunities',json={'business_idea':'Analyze Excel and CSV data using natural language questions.'})
            opportunity.raise_for_status(); opportunity=opportunity.json()
            application_id=opportunity['recommendations'][0]['application_id']
            email='docker-phase21-'+uuid.uuid4().hex[:10]+'@example.invalid'
            result=client.post('/api/leads',json={'name':'Disposable Docker QA','email':email,
                'business_idea':opportunity['business_idea'],'budget_range':'Not sure yet','expected_timeline':'Exploring',
                'application_id':application_id,'opportunity_token':opportunity['token'],'consent':True})
            result.raise_for_status(); token=result.json()['deletion_token']
            digest=hashlib.sha256(token.encode()).hexdigest()
            subprocess.run([*compose,'restart','atlas'],check=True,capture_output=True,text=True)
            for _ in range(100):
                try:
                    if client.get('/api/health').status_code==200:break
                except httpx.HTTPError:pass
                time.sleep(.2)
            else: raise AssertionError('Docker service did not become ready')
            assert snapshot()==original, 'Existing records or signing secret changed'
            check="from backend.database import Session; from backend.models import DeveloperLead; from sqlalchemy import select; db=Session(); lead=db.scalar(select(DeveloperLead).where(DeveloperLead.deletion_token_hash == "+repr(digest)+")); assert lead is not None and lead.consent and lead.status=='new' and lead.opportunity is not None and lead.application_id=="+str(application_id)+"; print('Lead and opportunity persist after restart')"
            assert inside(check)=='Lead and opportunity persist after restart'
            assert client.get('/api/admin/leads').status_code==401
            assert client.get('/admin/leads').status_code==401
            assert client.get('/api/opportunities/'+opportunity['token']).status_code==200
            print(json.dumps({'status':'passed','real_container_restart':True,'original_records_preserved':original['counts'],
                'signing_secret_preserved':True,'enquiry_and_opportunity_persisted':True,'admin_endpoints_protected':True},indent=2))
        finally:
            if token:
                cleanup=client.post('/api/leads/deletion',json={'deletion_token':token})
                cleanup.raise_for_status()
                assert snapshot()==original
if __name__=='__main__':main()
