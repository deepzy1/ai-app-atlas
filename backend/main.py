import json
import logging
import os
import threading
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.middleware.trustedhost import TrustedHostMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .auth import DUMMY_HASH, current_user, passwords, set_cookie
from .catalog import seed_catalog, serialize
from .database import Base, ROOT, engine, get_db
from .models import Administrator, Application, Category, SavedApp, User, UserPreference, UserProgress
from .leads import router as leads_router, require_admin
from .build_plans import router as build_plans_router
from .migrations import upgrade
from .schemas import Login, Preferences, Progress, Register
from .settings import ALLOWED_HOSTS, PRODUCTION, PUBLIC_ORIGIN

log = logging.getLogger('atlas')
if PRODUCTION:
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s %(message)s')

@asynccontextmanager
async def lifespan(_):
    Base.metadata.create_all(engine)
    upgrade(engine)
    seed_catalog()
    log.info('Application initialized; SQLite schema and catalog ready')
    yield

app = FastAPI(title='AI App Atlas', lifespan=lifespan,
              docs_url=None if PRODUCTION else '/docs',
              redoc_url=None if PRODUCTION else '/redoc',
              openapi_url=None if PRODUCTION else '/openapi.json')
if ALLOWED_HOSTS:
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS, www_redirect=False)
app.include_router(leads_router)
app.include_router(build_plans_router)
app.mount('/static', StaticFiles(directory=ROOT / 'frontend/static'), name='static')
attempts = defaultdict(deque)
attempt_lock = threading.Lock()

@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    # Validation errors must not echo passwords or customer input.
    return JSONResponse({'detail': [{k: e[k] for k in ('type', 'loc', 'msg')} for e in exc.errors()]}, status_code=422)

@app.middleware('http')
async def response_headers(request: Request, call_next):
    response = await guarded_request(request, call_next)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['Permissions-Policy'] = 'camera=(), microphone=(), geolocation=()'
    response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    if PRODUCTION:
        response.headers['Strict-Transport-Security'] = 'max-age=31536000'
        route = request.scope.get('route')
        # Route templates omit bearer opportunity tokens, IDs and query strings.
        log.info('request method=%s route=%s status=%s', request.method,
                 getattr(route, 'path', 'unmatched'), response.status_code)
    if request.url.path.startswith(('/api/', '/admin/')):
        response.headers['Cache-Control'] = 'no-store'
    return response

async def guarded_request(request: Request, call_next):
    origin = request.headers.get('origin')
    if request.method in {'POST','DELETE','PUT','PATCH'} and request.headers.get('sec-fetch-site') == 'cross-site':
        return JSONResponse({'detail': 'Cross-site requests are not allowed'}, status_code=403)
    if request.method in {'POST','DELETE','PUT','PATCH'} and origin:
        # TLS terminates at a reverse proxy on hosts such as Render. Compare
        # public authorities rather than the internal HTTP scheme.
        try:
            parsed = urlsplit(origin)
        except ValueError:
            return JSONResponse({'detail': 'Invalid Origin header'}, status_code=403)
        if (parsed.scheme not in {'http', 'https'} or parsed.netloc != request.headers.get('host')
                or parsed.path or parsed.query or parsed.fragment or parsed.username
                or (PRODUCTION and origin != PUBLIC_ORIGIN)):
            return JSONResponse({'detail': 'Cross-origin requests are not allowed'}, status_code=403)
    if request.method in {'POST', 'PATCH', 'PUT'} and request.url.path.startswith('/api/'):
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > 65536:
                return JSONResponse({'detail': 'Request body is too large'}, status_code=413)
        request._body = bytes(body)
    try:
        return await call_next(request)
    except Exception:
        if not PRODUCTION:
            raise
        log.error('Unhandled request failure; customer input and SQL omitted')
        return JSONResponse({'detail': 'Internal server error'}, status_code=500)

def rate_limit(request):
    key = request.client.host if request.client else 'unknown'
    now = time.monotonic()
    with attempt_lock:
        bucket = attempts[key]
        while bucket and now - bucket[0] > 60: bucket.popleft()
        if len(bucket) >= 20:
            raise HTTPException(429, 'Too many attempts. Please try again in a minute.', headers={'Retry-After': '60'})
        bucket.append(now)
        if len(attempts) > 10000:
            for address in list(attempts):
                if not attempts[address] or now - attempts[address][-1] > 60: del attempts[address]

def profile(user, db):
    pref = db.get(UserPreference, user.id)
    return {'id': user.id, 'name': user.name, 'email': user.email, 'theme': pref.theme if pref else 'blue',
            'is_admin': db.get(Administrator, user.id) is not None}

@app.get('/api/health')
def health(db: Session = Depends(get_db)):
    return {'status': 'ok', 'applications': db.scalar(select(func.count(Application.id)).where(Application.data['active'].as_boolean() == True))}

@app.get('/api/categories')
def categories(db: Session = Depends(get_db)):
    rows = db.execute(select(Category, func.count(Application.id)).outerjoin(Application,
        (Application.category_id == Category.id) & (Application.data['active'].as_boolean() == True)).group_by(Category.id)).all()
    return [{'id': c.id, 'name': c.name, 'icon': c.icon, 'count': n} for c, n in rows]

@app.get('/api/apps')
@app.get('/api/search')
def apps(q: str = Query('', max_length=200), category: str | None = None,
         difficulty: str | None = None, technology: str | None = None,
         limit: int = Query(24, ge=1, le=1000), offset: int = Query(0, ge=0),
         db: Session = Depends(get_db)):
    statement = select(Application).where(Application.data['active'].as_boolean() == True)
    if q.strip():
        term = '%' + q.strip() + '%'
        statement = statement.where(or_(Application.name.ilike(term), Application.synopsis.ilike(term), cast(Application.data['technologies'], String).ilike(term)))
    if category: statement = statement.join(Category).where(Category.name == category)
    if difficulty: statement = statement.where(Application.difficulty == difficulty)
    if technology: statement = statement.where(cast(Application.data['technologies'], String).ilike('%' + technology + '%'))
    total = db.scalar(select(func.count()).select_from(statement.subquery()))
    records = db.scalars(statement.order_by(Application.id).offset(offset).limit(limit))
    return {'items': [serialize(a) for a in records], 'total': total, 'offset': offset, 'limit': limit}

@app.get('/api/apps/{slug}')
def detail(slug: str, db: Session = Depends(get_db)):
    record = db.scalar(select(Application).where(Application.slug == slug))
    if not record: raise HTTPException(404, 'Application not found')
    return serialize(record, detail=True)

@app.get('/api/catalog-report')
def report():
    return json.loads((ROOT / 'data/catalog/import-report.json').read_text())

@app.post('/api/auth/register', status_code=201)
def register(data: Register, request: Request, response: Response, db: Session = Depends(get_db)):
    rate_limit(request)
    user = User(name=data.name, email=data.email, password_hash=passwords.hash(data.password))
    db.add(user)
    try: db.commit()
    except IntegrityError:
        db.rollback(); raise HTTPException(409, 'An account with this email already exists')
    set_cookie(response, user)
    return profile(user, db)

@app.post('/api/auth/login')
def login(data: Login, request: Request, response: Response, db: Session = Depends(get_db)):
    rate_limit(request)
    user = db.scalar(select(User).where(User.email == data.email))
    valid = passwords.verify(data.password, user.password_hash if user else DUMMY_HASH)
    if not user or not valid: raise HTTPException(401, 'Email or password is incorrect')
    set_cookie(response, user)
    return profile(user, db)

@app.get('/api/auth/me')
def me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return profile(user, db)

@app.post('/api/auth/logout')
def logout(response: Response, user: User = Depends(current_user), db: Session = Depends(get_db)):
    user.token_version += 1
    db.add(user); db.commit()
    response.delete_cookie('atlas_session', path='/', httponly=True, samesite='lax',
                           secure=os.getenv('COOKIE_SECURE', 'false').lower() == 'true')
    return {'ok': True}

@app.get('/api/saved')
def saved(user: User = Depends(current_user), db: Session = Depends(get_db)):
    records = db.scalars(select(Application).join(SavedApp).where(SavedApp.user_id == user.id))
    return [serialize(a) for a in records]

def check_app(db, app_id):
    if not db.get(Application, app_id): raise HTTPException(404, 'Application not found')

@app.post('/api/saved/{app_id}')
def save(app_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    check_app(db, app_id)
    existing = db.scalar(select(SavedApp).where(SavedApp.user_id == user.id, SavedApp.app_id == app_id))
    if not existing:
        db.add(SavedApp(user_id=user.id, app_id=app_id))
        try: db.commit()
        except IntegrityError: db.rollback()
    return {'saved': True}

@app.delete('/api/saved/{app_id}')
def unsave(app_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    record = db.scalar(select(SavedApp).where(SavedApp.user_id == user.id, SavedApp.app_id == app_id))
    if record: db.delete(record); db.commit()
    return {'saved': False}

@app.get('/api/progress')
def progress(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return [{'app_id': p.app_id, 'status': p.status} for p in db.scalars(select(UserProgress).where(UserProgress.user_id == user.id))]

@app.post('/api/progress/{app_id}')
def update_progress(app_id: int, data: Progress, user: User = Depends(current_user), db: Session = Depends(get_db)):
    check_app(db, app_id)
    record = db.scalar(select(UserProgress).where(UserProgress.user_id == user.id, UserProgress.app_id == app_id))
    if not record: record = UserProgress(user_id=user.id, app_id=app_id); db.add(record)
    record.status = data.status
    try: db.commit()
    except IntegrityError:
        db.rollback()
        record = db.scalar(select(UserProgress).where(UserProgress.user_id == user.id, UserProgress.app_id == app_id))
        record.status = data.status; db.commit()
    return {'app_id': app_id, 'status': record.status}

@app.post('/api/preferences')
def preferences(data: Preferences, user: User = Depends(current_user), db: Session = Depends(get_db)):
    pref = db.get(UserPreference, user.id)
    if not pref: pref = UserPreference(user_id=user.id); db.add(pref)
    pref.theme = data.theme
    db.commit()
    return {'theme': pref.theme}

@app.get('/')
@app.get('/explore')
@app.get('/learning-paths')
@app.get('/compare')
@app.get('/saved')
@app.get('/login')
@app.get('/register')
@app.get('/dashboard')
@app.get('/saas-builder')
@app.get('/privacy')
@app.get('/build-plans')
def shell():
    return FileResponse(ROOT / 'frontend/templates/index.html')

@app.get('/apps/{slug}')
def app_shell(slug: str, db: Session = Depends(get_db)):
    if not db.scalar(select(Application.id).where(Application.slug == slug)):
        raise HTTPException(404, 'Application not found')
    return shell()

@app.get('/admin/leads', dependencies=[Depends(require_admin)])
def admin_leads_shell():
    return shell()

@app.get('/build-plans/{plan_id}')
def build_plan_shell(plan_id: int):
    return shell()
