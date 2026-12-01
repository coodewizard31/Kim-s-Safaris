"""Validate a Render API launch without logging credentials or migrating data."""
import os
from sqlalchemy.engine import make_url


def validate_settings(env):
    required = ('DATABASE_URL', 'SUPABASE_URL', 'SUPABASE_PUBLISHABLE_KEY', 'ADMIN_USER_IDS', 'CORS_ALLOWED_ORIGINS', 'ALLOWED_HOSTS')
    if any(not env.get(key, '').strip() for key in required):
        raise ValueError('Complete the required Render API settings before starting.')
    if env.get('PAYMENTS_ENABLED') != 'false' or env.get('PAYMENTS_SANDBOX_AUTHORIZED') != 'false':
        raise ValueError('Both payment flags must stay false for this release.')
    if env.get('CUSTOMER_RATE_LIMITS_ENABLED') != 'true':
        raise ValueError('Enable durable customer limits after applying migration 005.')
    from http_config import browser_origins
    browser_origins(env['CORS_ALLOWED_ORIGINS'])
    try:
        database = make_url(env['DATABASE_URL'])
        valid = database.drivername.startswith('postgresql') and database.host and database.query.get('sslmode') == 'verify-full'
    except Exception:
        valid = False
    if not valid:
        raise ValueError('Use a PostgreSQL connection with sslmode=verify-full and a trusted root certificate.')
    if env.get('RENDER') != 'true' or env.get('RENDER_PROXY_MODE') != 'local-edge-headers' or env.get('FORWARDED_ALLOW_IPS'):
        raise ValueError('Use the verified Render local edge policy without forwarded IP overrides.')
    if '*' in env['ALLOWED_HOSTS']:
        raise ValueError('Use exact API hostnames in ALLOWED_HOSTS.')


if __name__ == '__main__':
    validate_settings(os.environ)
    import uvicorn
    from main import app
    from render_proxy import RenderProxyHeaders
    uvicorn.run(RenderProxyHeaders(app), host='0.0.0.0', port=int(os.getenv('PORT', '10000')),
                proxy_headers=False,
                access_log=False, timeout_keep_alive=5, limit_concurrency=100)
