"""Disposable production-image, HTTPS-proxy, restart and restoration acceptance.

Never uses the running app's volume. Requires Docker and openssl. Local test TLS
uses a dedicated self-signed CA, not a public Let's Encrypt certificate.
"""
import argparse
import json
import os
from pathlib import Path
import secrets
import socket
import ssl
import subprocess
import sys
import time

import httpx

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'tmp/phase24'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--docker', default='docker')
    parser.add_argument('--compose')
    parser.add_argument('--snap-compat', action='store_true', help='QA only: omit no-new-privileges, which this snap Docker host rejects')
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    tag = secrets.token_hex(4)
    project, volume, nginx = f'atlas-qa-{tag}', f'atlas-qa-{tag}-data', f'atlas-qa-{tag}-nginx'
    envfile = OUT / f'{tag}.env'
    origin = 'https://atlas.example.invalid:18445'
    envfile.write_text(f'JWT_SECRET={secrets.token_urlsafe(48)}\nPUBLIC_ORIGIN={origin}\nALLOWED_HOSTS=atlas.example.invalid,127.0.0.1\nATLAS_VOLUME={volume}\nATLAS_HTTP_PORT=18088\nATLAS_IMAGE=ai-app-atlas:phase24-qa\n')
    envfile.chmod(0o600)
    compose = ([args.compose] if args.compose else [args.docker, 'compose']) + ['--env-file', str(envfile), '-p', project, '-f', 'docker-compose.production.yml']
    override = OUT / f'{tag}-override.yml'
    if args.snap_compat:
        override.write_text('services:\n  atlas:\n    security_opt: !reset []\n')
        compose += ['-f', str(override)]

    def command(parts, **kwargs):
        result = subprocess.run(parts, cwd=ROOT, text=True, capture_output=True, **kwargs)
        if result.returncode:
            raise RuntimeError(result.stderr[-6000:] or result.stdout[-6000:])
        return result.stdout

    def dc(*parts, **kwargs):
        return command(compose + list(parts), **kwargs)

    def wait_health(client):
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            try:
                response = client.get('/api/health')
                if response.status_code == 200:
                    return response.json()
            except httpx.HTTPError:
                pass
            time.sleep(.3)
        raise RuntimeError('Isolated production service did not become ready')

    command([args.docker, 'volume', 'create', volume])
    results = {'status': 'running', 'cloud_resources_created': 0, 'volume': volume,
               'no_new_privileges_runtime_verified': not args.snap_compat}
    try:
        print('Building isolated production image...', flush=True)
        build = dc('build')
        (OUT / 'docker-build.log').write_text(build)
        dc('up', '-d', '--wait', '--wait-timeout', '90')
        with httpx.Client(base_url='http://127.0.0.1:18088', timeout=10, trust_env=False) as direct:
            results['catalog_entries'] = wait_health(direct)['applications']
            assert direct.get('/api/health', headers={'host':'evil.invalid'}).status_code == 400
            # An untrusted forwarded-host header cannot change the Host check.
            assert direct.get('/api/health', headers={'host':'evil.invalid','x-forwarded-host':'atlas.example.invalid'}).status_code == 400
        container = dc('ps', '-q', 'atlas').strip()
        info = json.loads(command([args.docker, 'inspect', container]))[0]
        assert info['Config']['User'] == 'atlas'
        assert info['HostConfig']['ReadonlyRootfs']
        assert info['HostConfig']['PortBindings']['8000/tcp'][0]['HostIp'] == '127.0.0.1'
        assert info['HostConfig']['LogConfig']['Config']['max-size'] == '10m'
        assert info['HostConfig']['RestartPolicy']['Name'] == 'unless-stopped'
        results['container_hardening'] = True

        tls = OUT / f'tls-{tag}'
        tls.mkdir()
        command(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','2',
                 '-keyout',str(tls/'privkey.pem'),'-out',str(tls/'fullchain.pem'),
                 '-subj','/CN=atlas.example.invalid','-addext','subjectAltName=DNS:atlas.example.invalid'])
        config = (ROOT/'deploy/nginx/https.conf').read_text().replace('__DOMAIN__','atlas.example.invalid')
        config = config.replace('listen 80', 'listen 127.0.0.1:18085').replace('listen 443','listen 127.0.0.1:18445')
        config = '\n'.join(line for line in config.splitlines() if 'listen [::]' not in line)
        config = config.replace('https://atlas.example.invalid$request_uri','https://atlas.example.invalid:18445$request_uri')
        (tls/'atlas.conf').write_text(config)
        (tls/'atlas-proxy.conf').write_text((ROOT/'deploy/nginx/proxy.conf').read_text().replace('__PORT__','18088'))
        command([args.docker,'run','-d','--name',nginx,'--network','host',
                 '-v',f'{tls}:/etc/letsencrypt/live/atlas.example.invalid:ro',
                 '-v',f'{tls}/atlas.conf:/etc/nginx/conf.d/default.conf:ro',
                 '-v',f'{tls}/atlas-proxy.conf:/etc/nginx/snippets/atlas-proxy.conf:ro','nginx:stable-alpine'])
        command([args.docker,'exec',nginx,'nginx','-t'])
        original_resolve = socket.getaddrinfo
        def resolve(host, *positional, **named):
            return original_resolve('127.0.0.1' if host == 'atlas.example.invalid' else host, *positional, **named)
        socket.getaddrinfo = resolve
        context = ssl.create_default_context(cafile=str(tls/'fullchain.pem'))
        with httpx.Client(base_url=origin, verify=context, timeout=15, trust_env=False) as api:
            wait_health(api)
            with httpx.Client(trust_env=False) as http:
                redirect = http.get('http://127.0.0.1:18085/explore',headers={'host':'atlas.example.invalid'})
                assert redirect.status_code == 301 and redirect.headers['location'] == origin+'/explore'
            for path in ['/','/explore','/compare','/learning-paths','/saved','/saas-builder','/privacy','/build-plans','/login','/register','/dashboard']:
                assert api.get(path).status_code == 200, path
            for path in ['/docs','/redoc','/openapi.json']:
                assert api.get(path).status_code == 404
            assert api.get('/admin/leads').status_code == 401
            account = {'name':'QA Production', 'email':'qa-production@example.invalid','password':'production-qa-password-123'}
            registered = api.post('/api/auth/register',json=account,headers={'origin':origin})
            assert registered.status_code == 201, registered.text
            assert all(value in registered.headers['set-cookie'].lower() for value in ['secure','httponly','samesite=lax'])
            assert api.get('/api/auth/me').status_code == 200
            assert api.get('/api/admin/leads').status_code == 403
            app = api.get('/api/apps').json()['items'][0]
            assert api.post(f'/api/saved/{app["id"]}').status_code == 200
            assert api.post('/api/preferences',json={'theme':'teal'}).status_code == 200
            assert api.post(f'/api/progress/{app["id"]}',json={'status':'completed'}).status_code == 200
            idea = api.post('/api/opportunities',json={'business_idea':'Build an AI retail data analytics dashboard for shop owners'}).json()
            plan = api.post('/api/build-plans',json={'opportunity_token':idea['token'],'application_ids':[idea['recommendations'][0]['application_id']]} )
            assert plan.status_code == 201, plan.text
            plan_id = plan.json()['id']
            enquiry = {'name':'QA Customer','email':'qa-customer@example.invalid','business_idea':'Private retail analytics dashboard for store owners', 'budget_range':'Exploring','expected_timeline':'Flexible','consent':True,'build_plan_id':plan_id}
            submitted = api.post('/api/leads',json=enquiry)
            assert submitted.status_code == 201, submitted.text
            deletion = submitted.json()['deletion_token']
            assert api.post('/api/auth/login',json=account,headers={'origin':'https://attacker.invalid'}).status_code == 403
            assert api.post('/api/auth/login',content='x'*65537).status_code == 413
            # Trusted proxy overwrites spoofed forwarding headers. Separate clients
            # therefore share the true loopback QA address, not attacker input.
            response = api.get('/api/health',headers={'x-forwarded-for':'198.51.100.123'})
            assert response.status_code == 200
            assert response.headers['strict-transport-security'] == 'max-age=31536000'
            dc('exec','-T','atlas','python','scripts/sqlite_backup.py','backup','--database','/var/data/atlas.db','--output','/var/data/qa-backup.db')
            dc('cp','atlas:/var/data/qa-backup.db',str(OUT/'qa-backup.db'))
            (OUT/'qa-backup.db').chmod(0o600)
            dc('restart','atlas')
            wait_health(api)
            assert api.get('/api/auth/me').json()['theme'] == 'teal'
            assert api.get('/api/saved').json()[0]['id'] == app['id']
            assert api.get('/api/progress').json()[0]['status'] == 'completed'
            assert api.get(f'/api/build-plans/{plan_id}').status_code == 200
            # Recreate the container as well as restarting it.
            dc('up','-d','--force-recreate','--wait','--wait-timeout','90')
            wait_health(api)
            assert api.get('/api/auth/me').status_code == 200
            assert api.get(f'/api/build-plans/{plan_id}').status_code == 200
            assert api.post('/api/leads/deletion',json={'deletion_token':deletion}).status_code == 200
            assert api.post('/api/leads/deletion',json={'deletion_token':deletion}).status_code == 404
            assert api.get(f'/api/build-plans/{plan_id}').status_code == 200
            # Restore the snapshot into the stopped production volume, then boot
            # the real app and prove the original session and enquiry survive.
            dc('stop','atlas')
            dc('run','--rm','--no-deps','-T','atlas','python','-c',
               'from pathlib import Path; from scripts.sqlite_backup import copy_database; '
               'p=Path("/var/data"); d=p/"before-restore"; d.mkdir(); '
               '[(p/n).rename(d/n) for n in ("atlas.db","atlas.db-wal","atlas.db-shm") if (p/n).exists()]; '
               'copy_database(p/"qa-backup.db",p/"atlas.db")')
            dc('up','-d','--wait','--wait-timeout','90')
            wait_health(api)
            assert api.get('/api/auth/me').json()['theme'] == 'teal'
            assert api.get(f'/api/build-plans/{plan_id}').status_code == 200
            assert api.post('/api/leads/deletion',json={'deletion_token':deletion}).status_code == 200
            assert api.get('/api/saved').json()[0]['id'] == app['id']
            results['restored_application_boot_and_workflows'] = True
            codes = [api.post('/api/auth/login',json={**account,'password':'incorrect-password-123'}).status_code for _ in range(24)]
            assert 429 in codes and 401 in codes
            results['edge_and_application_rate_limit'] = True
            results.update({'https_proxy':'passed with local test CA','http_redirect':True,
                'secure_cookie_session':True,'restart_persistence':True,'recreate_persistence':True,
                'enquiry_privacy_deletion':True,'pages_and_api':'passed'})
        # Restore into another filename and compare all rows to the original snapshot.
        from scripts.sqlite_backup import copy_database, verify
        import sqlite3
        restored = OUT / 'qa-restored.db'
        if restored.exists():
            restored.unlink()
        copy_database(OUT/'qa-backup.db',restored)
        verify(restored)
        with sqlite3.connect(OUT/'qa-backup.db') as before, sqlite3.connect(restored) as after:
            assert list(before.iterdump()) == list(after.iterdump())
        results['backup_restore_all_rows'] = True
        logs = dc('logs','--no-color','atlas')
        (OUT/'production.log').write_text(logs)
        assert idea['token'] not in logs and deletion not in logs and account['password'] not in logs
        assert account['email'] not in logs and enquiry['business_idea'] not in logs
        nginx_logs = command([args.docker,'exec',nginx,'cat','/var/log/nginx/atlas-access.log'])
        assert idea['token'] not in nginx_logs and deletion not in nginx_logs
        results['logs_omit_sensitive_values'] = True
        results['status'] = 'passed'
        print(json.dumps(results,indent=2), flush=True)
    finally:
        # Preserve diagnostic evidence even when startup or a later assertion fails.
        diagnostic = subprocess.run(compose+['logs','--no-color','atlas'],cwd=ROOT,capture_output=True,text=True)
        (OUT/'docker-last.log').write_text(diagnostic.stdout + diagnostic.stderr)
        (OUT/'docker-result.json').write_text(json.dumps(results,indent=2))
        subprocess.run([args.docker,'rm','-f',nginx],capture_output=True)
        subprocess.run(compose+['down'],cwd=ROOT,capture_output=True)
        subprocess.run([args.docker,'volume','rm',volume],capture_output=True)
        envfile.unlink(missing_ok=True)
        override.unlink(missing_ok=True)

if __name__ == '__main__':
    # Permit execution as a standalone file from the project root.
    sys.path.insert(0,str(ROOT))
    main()
