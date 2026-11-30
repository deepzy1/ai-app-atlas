"""Fail closed on incomplete production configuration."""
import os
from urllib.parse import urlsplit

PRODUCTION = os.getenv('APP_ENV', 'development') == 'production'
PUBLIC_ORIGIN = os.getenv('PUBLIC_ORIGIN', '').rstrip('/')
ALLOWED_HOSTS = [h.strip() for h in os.getenv('ALLOWED_HOSTS', '').split(',') if h.strip()]

if PRODUCTION:
    origin = urlsplit(PUBLIC_ORIGIN)
    if (origin.scheme != 'https' or not origin.hostname or origin.username or origin.password
            or origin.path or origin.query or origin.fragment):
        raise RuntimeError('Production requires PUBLIC_ORIGIN=https://your-domain')
    if not ALLOWED_HOSTS or any('*' in h for h in ALLOWED_HOSTS) or origin.hostname not in ALLOWED_HOSTS:
        raise RuntimeError('ALLOWED_HOSTS must include the public hostname and exclude wildcards')
    if os.getenv('COOKIE_SECURE', '').lower() != 'true':
        raise RuntimeError('Production requires COOKIE_SECURE=true')
    if len(os.getenv('JWT_SECRET', '')) < 32:
        raise RuntimeError('Production requires an explicit JWT_SECRET of at least 32 characters')
    database = os.getenv('DATABASE_URL', '')
    if not database.startswith('sqlite:////') or ':memory:' in database:
        raise RuntimeError('Production requires an absolute persistent SQLite DATABASE_URL')
