"""No hosted calls: CORS, ingress bounds, limiter wiring and startup validation."""
import asyncio
import importlib.util
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi import HTTPException
from test_safari_drafts import FastAPI, get_db
import test_customer_flows as customer_flows
from customer_security import install_customer_security
from http_config import configure_http
from render_start import validate_settings
from routes.bookings import router
from routes.admin import router as admin_router


async def raw_request(app, *, body=b'', headers=(), method='POST', path='/bookings/', slow=False):
    messages = []
    scope = {'type': 'http', 'asgi': {'version': '3.0'}, 'http_version': '1.1',
             'method': method, 'scheme': 'https', 'path': path, 'raw_path': path.encode(),
             'query_string': b'', 'root_path': '', 'headers': list(headers),
             'server': ('api.example.test', 443), 'client': ('127.0.0.1', 1)}
    delivered = False
    async def receive():
        nonlocal delivered
        if not delivered:
            delivered = True
            return {'type': 'http.request', 'body': body, 'more_body': slow}
        await asyncio.sleep(1)
        return {'type': 'http.disconnect'}
    async def send(message):
        messages.append(message)
    await app(scope, receive, send)
    start = next(message for message in messages if message['type'] == 'http.response.start')
    return start['status'], b''.join(message.get('body', b'') for message in messages), dict(start['headers'])


class HttpReadinessTests(unittest.TestCase):
    def app(self):
        app = FastAPI()
        app.include_router(router)
        app.include_router(admin_router)
        install_customer_security(app)
        def forbidden_db():
            self.fail('Rejected ingress must not open a customer database session')
            yield
        app.dependency_overrides[get_db] = forbidden_db
        return app

    def test_declared_and_actual_body_size_rejected_without_database_access(self):
        for body, headers in ((b'{}', [(b'content-length', b'16385')]),
                              (b'x' * 16385, []),
                              (b'{}', [(b'content-length', b'invalid')])):
            with self.subTest(headers=headers, length=len(body)):
                code, data, response = asyncio.run(raw_request(self.app(), body=body, headers=headers))
                self.assertEqual(code, 413)
                self.assertEqual(response[b'cache-control'], b'no-store')
                self.assertNotIn(b'x' * 100, data)

    def test_body_read_timeout_has_a_controlled_response(self):
        with patch('routes.customer_limits.BODY_TIMEOUT_SECONDS', 0.01):
            code, _, headers = asyncio.run(raw_request(self.app(), body=b'{', slow=True))
        self.assertEqual(code, 408)
        self.assertEqual(headers[b'cache-control'], b'no-store')

    def test_admin_body_is_bounded_before_authentication_and_parsing(self):
        code, _, headers = asyncio.run(raw_request(self.app(), path='/admin/safaris', body=b'x' * 16385))
        self.assertEqual(code, 413)
        self.assertEqual(headers[b'cache-control'], b'no-store')

    def test_enabled_limiter_rejection_is_safe_and_preserves_retry_header(self):
        with patch.dict(os.environ, {'CUSTOMER_RATE_LIMITS_ENABLED': 'true'}), patch(
                'services.payment_security.throttle', side_effect=HTTPException(429, 'private', headers={'Retry-After': '12'})):
            code, data, headers = asyncio.run(raw_request(self.app(), body=b'{}'))
        self.assertEqual(code, 429)
        self.assertEqual(headers[b'retry-after'], b'12')
        self.assertNotIn(b'private', data)

    def test_only_approved_browser_origin_can_preflight_authenticated_requests(self):
        with patch.dict(os.environ, {'CORS_ALLOWED_ORIGINS': 'https://kimsafaris.com', 'ALLOWED_HOSTS': 'api.example.test'}):
            app = self.app()
            configure_http(app)
        base = [(b'host', b'api.example.test'), (b'access-control-request-method', b'PATCH'),
                (b'access-control-request-headers', b'authorization,content-type,idempotency-key')]
        for origin, expected in ((b'https://kimsafaris.com', 200), (b'https://untrusted.test', 400)):
            code, _, headers = asyncio.run(raw_request(app, method='OPTIONS', headers=base + [(b'origin', origin)]))
            self.assertEqual(code, expected)
            if expected == 200:
                self.assertEqual(headers[b'access-control-allow-origin'], origin)
                self.assertNotIn(b'access-control-allow-credentials', headers)
            else:
                self.assertNotIn(b'access-control-allow-origin', headers)

    def test_render_startup_refuses_unsafe_settings_without_revealing_values(self):
        settings = dict(DATABASE_URL='postgresql+psycopg://runtime:secret@db.example.test/app?sslmode=verify-full',
                        SUPABASE_URL='https://auth.example.test', SUPABASE_PUBLISHABLE_KEY='public', ADMIN_USER_IDS='admin',
                        CORS_ALLOWED_ORIGINS='https://kimsafaris.com', ALLOWED_HOSTS='api.example.test',
                        RENDER='true', RENDER_PROXY_MODE='local-edge-headers', CUSTOMER_RATE_LIMITS_ENABLED='true',
                        PAYMENTS_ENABLED='false', PAYMENTS_SANDBOX_AUTHORIZED='false')
        validate_settings(settings)
        for changed in ({'FORWARDED_ALLOW_IPS': '*'}, {'RENDER': 'false'}, {'RENDER_PROXY_MODE': 'other'}, {'CORS_ALLOWED_ORIGINS': '*'},
                        {'PAYMENTS_ENABLED': 'true'}, {'DATABASE_URL': settings['DATABASE_URL'].replace('verify-full', 'require')}):
            with self.subTest(changed=list(changed)):
                with self.assertRaises(ValueError) as error:
                    validate_settings({**settings, **changed})
                self.assertNotIn('secret', str(error.exception))


class CustomerDurableLimitTests(unittest.TestCase):
    def setUp(self):
        self.fixture = customer_flows.CustomerFlowTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def test_storage_failure_fails_closed_without_saving_a_request(self):
        from models.booking import Booking
        with patch.dict(os.environ, {'CUSTOMER_RATE_LIMITS_ENABLED': 'true'}), patch('services.payment_security.limiter_session', self.fixture.Session):
            code, _ = self.fixture.call('/bookings/', self.fixture.booking)
        self.assertEqual(code, 503)
        with self.fixture.Session() as session:
            self.assertEqual(session.query(Booking).count(), 0)

    def test_shared_limits_count_replays_without_duplicating_customer_rows(self):
        spec = importlib.util.spec_from_file_location('customer_limit_migration', Path(__file__).parents[1] / 'migrations/005_payment_rate_limits.py')
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        with self.fixture.engine.begin() as connection:
            migration.upgrade(connection)
        with patch.dict(os.environ, {'CUSTOMER_RATE_LIMITS_ENABLED': 'true'}), patch('services.payment_security.limiter_session', self.fixture.Session):
            headers = {'Idempotency-Key': str(uuid4())}
            for _ in range(12):
                self.assertEqual(self.fixture.call('/bookings/', self.fixture.booking, headers=headers)[0], 201)
            self.assertEqual(self.fixture.call('/bookings/', self.fixture.booking, headers=headers)[0], 429)

    def test_readiness_detects_missing_schema_without_exposing_database_details(self):
        import main
        from models.admin_status_audit import AdminStatusAudit
        old = dict(main.app.dependency_overrides)
        self.addCleanup(lambda: (main.app.dependency_overrides.clear(), main.app.dependency_overrides.update(old)))
        main.app.dependency_overrides[get_db] = self.fixture.app.dependency_overrides[get_db]
        with patch.dict(os.environ, {'CUSTOMER_RATE_LIMITS_ENABLED': 'false'}):
            code, data, headers = asyncio.run(raw_request(main.app, method='GET', path='/ready'))
            self.assertEqual(code, 503)
            self.assertNotIn(b'admin_status_audit', data)
            self.assertEqual(headers[b'cache-control'], b'no-store')
            AdminStatusAudit.__table__.create(self.fixture.engine)
            code, _, _ = asyncio.run(raw_request(main.app, method='GET', path='/ready'))
            self.assertEqual(code, 200)


class PaystackStartupTests(unittest.TestCase):
    def test_only_designated_staging_can_start_test_checkout(self):
        settings = dict(DATABASE_URL='postgresql+psycopg://kims_runtime.kxfzxxqpqvcyhtoqfiur:synthetic@aws-0-eu-west-2.pooler.supabase.com/postgres?sslmode=verify-full',
            SUPABASE_URL='https://kxfzxxqpqvcyhtoqfiur.supabase.co', SUPABASE_PUBLISHABLE_KEY='public', ADMIN_USER_IDS='synthetic',
            CORS_ALLOWED_ORIGINS='https://kims-safaris-staging-website.onrender.com', ALLOWED_HOSTS='kims-safaris-staging-api.onrender.com',
            RENDER='true', RENDER_PROXY_MODE='local-edge-headers', CUSTOMER_RATE_LIMITS_ENABLED='true',
            PAYMENTS_ENABLED='true', PAYMENTS_SANDBOX_AUTHORIZED='true', PAYMENTS_PROVIDER='paystack', PAYMENTS_MODE='sandbox',
            PAYMENTS_ENVIRONMENT='staging', RENDER_SERVICE_ID='srv-dc6megu8bjmc738fnfh0', PAYSTACK_SECRET_KEY='sk_test_synthetic',
            PAYSTACK_ACCESS_SECRET='synthetic-access-secret-'*3, PAYMENT_RETURN_URL='https://kims-safaris-staging-website.onrender.com/payment')
        validate_settings(settings)
        for change in ({'RENDER_SERVICE_ID':'srv-dcdaj859el5s73e78rgg'}, {'PAYSTACK_SECRET_KEY':'sk_live_synthetic'},
                       {'PAYMENTS_MODE':'live'}, {'PAYSTACK_ACCESS_SECRET':''}, {'SUPABASE_URL':'https://sqjipdmkkeqkglyfopdc.supabase.co'},
                       {'DATABASE_URL':settings['DATABASE_URL'].replace('kxfzxxqpqvcyhtoqfiur','sqjipdmkkeqkglyfopdc')}):
            with self.assertRaises(ValueError): validate_settings({**settings, **change})


class StagingCertificateTests(unittest.TestCase):
    def test_staging_uses_mounted_ca_without_changing_production_options(self):
        from database import connection_options
        self.assertEqual(connection_options({'RENDER_SERVICE_ID':'srv-dc6megu8bjmc738fnfh0'}),
            {'connect_timeout':10,'sslmode':'verify-full','sslrootcert':'/etc/secrets/staging-db-ca.crt'})
        self.assertEqual(connection_options({'RENDER_SERVICE_ID':'srv-dcdaj859el5s73e78rgg'}), {'connect_timeout':10})
        self.assertEqual(connection_options({}), {'connect_timeout':10})
