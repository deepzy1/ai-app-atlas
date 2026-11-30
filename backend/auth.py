import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Cookie, Depends, HTTPException, Response
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from .database import ROOT, get_db
from .models import User
from . import settings  # Validate production settings before any secret fallback.

passwords = PasswordHash.recommended()
secret = os.getenv('JWT_SECRET')
if not secret:
    secret_path = ROOT / 'data/.jwt_secret'
    secret_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with secret_path.open('x') as stream:
            stream.write(secrets.token_urlsafe(48))
        secret_path.chmod(0o600)
    except FileExistsError: pass
    secret = secret_path.read_text().strip()
if len(secret) < 32: raise RuntimeError('JWT_SECRET must have at least 32 characters')
DUMMY_HASH = passwords.hash(secrets.token_urlsafe(32))

def set_cookie(response: Response, user: User):
    token = jwt.encode({'sub': str(user.id), 'ver': user.token_version, 'iss': 'ai-app-atlas',
                        'exp': datetime.now(timezone.utc) + timedelta(days=7)}, secret, algorithm='HS256')
    response.set_cookie('atlas_session', token, httponly=True,
                        secure=os.getenv('COOKIE_SECURE', 'false').lower() == 'true',
                        samesite='lax', max_age=604800, path='/')

def current_user(atlas_session: str | None = Cookie(default=None), db: Session = Depends(get_db)):
    try:
        claims = jwt.decode(atlas_session or '', secret, algorithms=['HS256'], issuer='ai-app-atlas',
                            options={'require': ['exp', 'sub', 'ver']})
        user = db.get(User, int(claims['sub']))
        if not user or claims['ver'] != user.token_version: raise ValueError()
        return user
    except (jwt.PyJWTError, ValueError, TypeError):
        raise HTTPException(401, 'Please sign in to use your workspace')
