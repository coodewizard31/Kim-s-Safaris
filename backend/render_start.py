"""Validate a Render API launch without logging credentials or migrating data."""
import os
from sqlalchemy.engine import make_url


def validate_settings(env):
    required = ('DATABASE_URL', 'SUPABASE_URL', 'SUPABASE_PUBLISHABLE_KEY', 'ADMIN_USER_IDS', 'CORS_ALLOWED_ORIGINS', 'ALLOWED_HOSTS')
    if any(not env.get(key, '').strip() for key in required):
        raise ValueError('Complete the required Render API settings before starting.')
    if env.get('PAYMENTS_ENABLED') != 'false' or env.get('PAYMENTS_SANDBOX_AUTHORIZED') != 'false':
        staging = (env.get('PAYMENTS_ENABLED') == 'true'
                   and env.get('PAYMENTS_SANDBOX_AUTHORIZED') == 'true'
                   and env.get('PAYMENTS_MODE') == 'sandbox'
                   and env.get('PAYMENTS_PROVIDER') == 'paystack'
                   and env.get('PAYMENTS_ENVIRONMENT') == 'staging'
                   and env.get('RENDER_SERVICE_ID') == 'srv-dc6megu8bjmc738fnfh0'
                   and env.get('SUPABASE_URL') == 'https://kxfzxxqpqvcyhtoqfiur.supabase.co'
                   and env.get('PAYSTACK_SECRET_KEY', '').startswith('sk_test_')
                   and len(env.get('PAYSTACK_ACCESS_SECRET', '')) >= 32
                   and env.get('PAYMENT_RETURN_URL') == 'https://kims-safaris-staging-website.onrender.com/payment')
        try:
            parsed = make_url(env['DATABASE_URL'])
            staging = staging and parsed.username == 'kims_runtime.kxfzxxqpqvcyhtoqfiur' and parsed.host == 'aws-0-eu-west-2.pooler.supabase.com'
        except Exception:
            staging = False
        if not staging:
            if env.get('RENDER_SERVICE_ID') == 'srv-dc6megu8bjmc738fnfh0':
                checks = {
                    'staging_project': env.get('SUPABASE_URL') == 'https://kxfzxxqpqvcyhtoqfiur.supabase.co',
                    'test_key_format': env.get('PAYSTACK_SECRET_KEY', '').startswith('sk_test_'),
                    'access_secret_length': len(env.get('PAYSTACK_ACCESS_SECRET', '')) >= 32,
                }
                try:
                    db_url = make_url(env['DATABASE_URL'])
                    checks['runtime_identity'] = db_url.username == 'kims_runtime.kxfzxxqpqvcyhtoqfiur'
                    checks['pooler_host'] = db_url.host == 'aws-0-eu-west-2.pooler.supabase.com'
                except Exception:
                    checks['database_url_format'] = False
                # Fixed labels only. No configuration values or connection errors.
                import logging
                logging.getLogger(__name__).error('Staging payment settings failed checks: %s',
                    ','.join(key for key, passed in checks.items() if not passed) or 'payment_flags_or_return_url')
            raise ValueError('Payments must stay disabled outside the designated Paystack test staging service.')
    if env.get('RENDER_SERVICE_ID') == 'srv-dc6megu8bjmc738fnfh0' and env.get('PAYMENTS_ENABLED') == 'false':
        # Read-only diagnostics while payment activation is disabled.
        checks = {
            'staging_project': env.get('SUPABASE_URL') == 'https://kxfzxxqpqvcyhtoqfiur.supabase.co',
            'test_key_format': env.get('PAYSTACK_SECRET_KEY', '').startswith('sk_test_'),
            'access_secret_length': len(env.get('PAYSTACK_ACCESS_SECRET', '')) >= 32,
        }
        try:
            db_url = make_url(env['DATABASE_URL'])
            checks['runtime_identity'] = db_url.username == 'kims_runtime.kxfzxxqpqvcyhtoqfiur'
            checks['pooler_host'] = db_url.host == 'aws-0-eu-west-2.pooler.supabase.com'
        except Exception:
            checks['database_url_format'] = False
        import logging
        logging.getLogger(__name__).warning('Disabled staging payment prerequisite failures: %s',
            ','.join(key for key, passed in checks.items() if not passed) or 'none')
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
    served = RenderProxyHeaders(app)
    if os.getenv('RENDER_SERVICE_ID') == 'srv-dc6megu8bjmc738fnfh0':
        underlying = served
        async def observed(scope, receive, send):
            async def tapped(message):
                if scope.get('path') == '/ready' and message['type'] == 'http.response.start':
                    import logging
                    logging.getLogger(__name__).warning('Staging health response HTTP %s', message['status'])
                await send(message)
            await underlying(scope, receive, tapped)
        served = observed
    uvicorn.run(served, host='0.0.0.0', port=int(os.getenv('PORT', '10000')),
                proxy_headers=False,
                access_log=False, timeout_keep_alive=5, limit_concurrency=100)
