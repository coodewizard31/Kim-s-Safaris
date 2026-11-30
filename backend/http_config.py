"""Explicit browser origins for the separate Render frontend and API."""
import os
from urllib.parse import urlsplit
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware


def browser_origins(value):
    origins = [part.strip() for part in value.split(',') if part.strip()]
    for origin in origins:
        parsed = urlsplit(origin)
        if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment or parsed.port:
            raise ValueError('CORS_ALLOWED_ORIGINS must contain exact HTTPS origins without paths or credentials.')
    return origins


def configure_http(app):
    origins = browser_origins(os.getenv('CORS_ALLOWED_ORIGINS', ''))
    if origins:
        app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=False,
                           allow_methods=['GET', 'POST', 'PATCH'],
                           allow_headers=['Authorization', 'Content-Type', 'Idempotency-Key'],
                           expose_headers=['Retry-After'])
    hosts = [part.strip() for part in os.getenv('ALLOWED_HOSTS', '').split(',') if part.strip()]
    if hosts:
        if '*' in hosts or any('/' in host or ':' in host for host in hosts):
            raise ValueError('ALLOWED_HOSTS requires explicit hostnames.')
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts, www_redirect=False)
