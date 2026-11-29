"""Check an isolated Docker instance on port 8001, including a real restart."""
import json
import subprocess
import time
import uuid
from pathlib import Path
import httpx

ROOT=Path(__file__).resolve().parents[1]
CONTAINER='atlas-validation-atlas-1'

def main():
    email=f'atlas-docker-{uuid.uuid4().hex[:10]}@example.invalid'
    client=httpx.Client(base_url='http://127.0.0.1:8001',timeout=15)
    count=client.get('/api/health').json()['applications']
    account={'name':'Docker Persistence Test','email':email,'password':'docker-validation-password-123'}
    response=client.post('/api/auth/register',json=account);response.raise_for_status()
    app_id=client.get('/api/apps').json()['items'][0]['id']
    client.post(f'/api/saved/{app_id}').raise_for_status()
    client.post('/api/preferences',json={'theme':'purple'}).raise_for_status()
    client.post(f'/api/progress/{app_id}',json={'status':'completed'}).raise_for_status()
    subprocess.run(['docker','restart',CONTAINER],check=True,capture_output=True)
    deadline=time.monotonic()+40
    while True:
        try:
            health=client.get('/api/health');health.raise_for_status();break
        except (httpx.HTTPError,ValueError):
            if time.monotonic()>deadline:raise
            time.sleep(.3)
    assert health.json()['applications']==count
    # The existing JWT cookie also survives: the secret was not regenerated.
    assert client.get('/api/auth/me').json()['email']==email
    assert client.get('/api/auth/me').json()['theme']=='purple'
    assert client.get('/api/saved').json()[0]['id']==app_id
    assert client.get('/api/progress').json()==[{'app_id':app_id,'status':'completed'}]
    client.post('/api/auth/logout').raise_for_status()
    client.post('/api/auth/login',json=account).raise_for_status()
    assert client.get('/api/auth/me').json()['email']==email
    # Delete only this run's disposable account. FKs cascade dependent test data.
    cleanup="from backend.database import Session\nfrom backend.models import User\nfrom sqlalchemy import select\nwith Session.begin() as db:\n user=db.scalar(select(User).where(User.email=="+repr(email)+"))\n if user: db.delete(user)\n"
    subprocess.run(['docker','exec','-i',CONTAINER,'python','-'],input=cleanup,text=True,check=True,capture_output=True)
    result={'status':'passed','catalog_entries':count,'container_restart':True,
            'persisted':['user','password hash','saved app','learning progress','theme preference','JWT session']}
    output=ROOT/'tmp/docker-result.json';output.parent.mkdir(exist_ok=True);output.write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2));client.close()

if __name__=='__main__':main()
