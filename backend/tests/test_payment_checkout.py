"""ASGI + isolated SQLite, with no external payment or database calls."""
import asyncio
import importlib.util
from pathlib import Path
import os
import unittest
from unittest.mock import patch
from fastapi import HTTPException
from test_safari_drafts import request, FastAPI, create_engine, sessionmaker, StaticPool, get_db
from models.safari import SafariPackage
from models.booking import Booking
from models.payment import Payment
from models.payment_checkout import PaymentCheckout
from routes.payment_checkout import router
from services import payment_provider as provider

spec = importlib.util.spec_from_file_location('payment_migration', Path(__file__).parents[1] / 'migrations/003_payment_checkouts.py')
migration = importlib.util.module_from_spec(spec)
spec.loader.exec_module(migration)


spec = importlib.util.spec_from_file_location('rate_migration', Path(__file__).parents[1] / 'migrations/005_payment_rate_limits.py')
rate_migration = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rate_migration)


class CheckoutTests(unittest.TestCase):
    def setUp(self):
        self.key = __import__('uuid').uuid4().hex
        self.engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
        for model in (SafariPackage, Booking, Payment):
            model.__table__.create(self.engine)
        with self.engine.begin() as conn:
            migration.upgrade(conn)
            rate_migration.upgrade(conn)
        self.Session = sessionmaker(bind=self.engine)
        limiter = patch('services.payment_security.limiter_session', self.Session)
        limiter.start()
        self.addCleanup(limiter.stop)
        self.app = FastAPI()
        self.app.include_router(router)
        def db():
            with self.Session() as session:
                yield session
        self.app.dependency_overrides[get_db] = db
        env = patch.dict(os.environ, {'PAYMENTS_ENABLED': 'true', 'PAYMENTS_SANDBOX_AUTHORIZED': 'true', 'PAYMENTS_MODE': 'sandbox', 'INTASEND_PUBLIC_KEY': 'ISPubKey_test_fake',
            'INTASEND_SECRET_KEY': 'ISSecretKey_test_fake', 'INTASEND_WEBHOOK_CHALLENGE': 'x' * 40,
            'PAYMENT_RETURN_URL': 'https://example.invalid/'})
        env.start()
        self.addCleanup(env.stop)
        self.addCleanup(self.engine.dispose)
        with self.Session() as db:
            db.add(SafariPackage(id=1, name='Test Safari', price=125.50, currency='KES', pricing_basis='per_person', is_published=True))
            db.commit()
        self.payload = dict(customer_name='Test Customer', email='test@example.com', phone='0700000000',
            safari_package_id=1, travel_date='2030-01-01', number_of_guests=2)

    def call(self, method, path, payload=None, token=None):
        return asyncio.run(request(self.app, method, '/payments/' + path, payload, token, {'Idempotency-Key': self.key}))

    def book(self):
        status, result = self.call('POST', 'bookings', self.payload)
        self.assertEqual(status, 201)
        self.token = result['access_token']
        return result

    def event(self, state='COMPLETE', **changes):
        with self.Session() as db:
            ref = db.query(PaymentCheckout).one().reference
        invoice = dict(invoice_id='inv-1', api_ref=ref, value='251.00', currency='KES', state=state, provider='M-PESA')
        invoice.update(changes)
        event = dict(topic='collection_event', challenge='x' * 40, invoice_id='inv-1', api_ref=ref)
        return event, invoice

    def webhook(self, state='COMPLETE', **changes):
        event, invoice = self.event(state, **changes)
        with patch.object(provider, 'status', return_value=invoice):
            return self.call('POST', 'webhook/intasend', event)

    def test_quote_snapshot_and_secret_access(self):
        self.assertEqual(self.book()['amount'], '251.00')
        self.assertEqual(self.call('GET', 'checkout')[0], 401)
        self.assertEqual(self.call('GET', 'checkout', token='wrong')[0], 404)
        with self.Session() as db:
            self.assertNotEqual(db.query(PaymentCheckout).one().token_hash, self.token)
            db.get(SafariPackage, 1).price = 999
            db.commit()
        self.assertEqual(self.call('GET', 'checkout', token=self.token)[1]['amount'], '251.00')

    def test_client_cannot_set_amount_or_paid(self):
        for extra in ({'amount': 1}, {'status': 'paid'}, {'provider': 'fake'}):
            self.assertEqual(self.call('POST', 'bookings', {**self.payload, **extra})[0], 422)

    def test_group_quote_and_invalid_pricing(self):
        with self.Session() as db:
            db.get(SafariPackage, 1).pricing_basis = 'per_group'
            db.commit()
        self.assertEqual(self.book()['amount'], '125.50')
        for field, value in [('price', None), ('price', -1), ('currency', 'XYZ'), ('pricing_basis', 'unknown')]:
            with self.Session() as db:
                safari = db.get(SafariPackage, 1)
                safari.price, safari.currency, safari.pricing_basis = 100, 'KES', 'per_person'
                setattr(safari, field, value)
                db.commit()
            self.key = __import__('uuid').uuid4().hex
            self.assertEqual(self.call('POST', 'bookings', self.payload)[0], 409)

    def test_hidden_and_past_booking(self):
        self.assertEqual(self.call('POST', 'bookings', {**self.payload, 'travel_date': '2000-01-01'})[0], 400)
        with self.Session() as db:
            db.get(SafariPackage, 1).is_published = False
            db.commit()
        self.assertEqual(self.call('POST', 'bookings', self.payload)[0], 404)

    def test_availability_and_idempotent_success_replay(self):
        self.book()
        with patch.object(provider, 'checkout') as create:
            self.assertEqual(self.call('POST', 'checkout', token=self.token)[0], 409)
            create.assert_not_called()
        with self.Session() as db:
            db.get(Booking, 1).status = 'confirmed'
            db.commit()
        with patch.object(provider, 'checkout', return_value='https://sandbox.intasend.com/checkout/test/') as create:
            self.assertEqual(self.call('POST', 'checkout', token=self.token)[0], 200)
            self.assertEqual(self.call('POST', 'checkout', token=self.token)[0], 200)
            self.assertEqual(create.call_count, 1)
        self.assertEqual(self.call('GET', 'checkout', token=self.token)[1]['status'], 'pending')

    def test_duplicate_complete_and_delayed_callbacks(self):
        self.book()
        for state in ['PROCESSING', 'COMPLETE', 'COMPLETE', 'FAILED', 'PENDING']:
            self.assertEqual(self.webhook(state)[0], 200)
        result = self.call('GET', 'checkout', token=self.token)[1]
        self.assertEqual(result['status'], 'paid')
        self.assertIsNotNone(result['verified_at'])
        with self.Session() as db:
            self.assertEqual(db.get(Booking, 1).status, 'pending')
            self.assertEqual(db.query(Payment).count(), 1)

    def test_card_and_non_success_states(self):
        self.book()
        for state, expected in [('PARTIAL', 'pending'), ('RETRY', 'pending'), ('FAILED', 'failed'), ('CANCELED', 'cancelled'), ('COMPLETE', 'paid')]:
            self.assertEqual(self.webhook(state, provider='CARD-PAYMENT')[0], 200)
            self.assertEqual(self.call('GET', 'checkout', token=self.token)[1]['status'], expected)

    def test_forged_webhook_and_mismatched_provider_status(self):
        self.book()
        event, invoice = self.event()
        with patch.object(provider, 'status') as status:
            self.assertEqual(self.call('POST', 'webhook/intasend', {**event, 'challenge': 'forged'})[0], 403)
            status.assert_not_called()
        for changes in [dict(value='1'), dict(value='NaN'), dict(currency='USD'), dict(api_ref='other'), dict(invoice_id='other'), dict(state='UNKNOWN')]:
            with patch.object(provider, 'status', return_value={**invoice, **changes}):
                self.assertIn(self.call('POST', 'webhook/intasend', event)[0], (409, 502))
        self.assertEqual(self.call('GET', 'checkout', token=self.token)[1]['status'], 'pending')

    def test_provider_failure_and_refresh(self):
        self.book()
        event, invoice = self.event()
        with patch.object(provider, 'status', side_effect=HTTPException(502, 'Unavailable')):
            self.assertEqual(self.call('POST', 'webhook/intasend', event)[0], 502)
        self.assertEqual(self.call('POST', 'checkout/refresh', token=self.token)[1]['status'], 'pending')
        self.webhook('PROCESSING')
        with patch.object(provider, 'status', return_value=invoice) as status:
            self.assertEqual(self.call('POST', 'checkout/refresh', token=self.token)[1]['status'], 'paid')
            status.assert_called_once_with('inv-1')

    def test_missing_config_and_live_credentials_fail_closed(self):
        self.book()
        for override in [{'PAYMENTS_MODE': 'live'}, {'INTASEND_SECRET_KEY': 'ISSecretKey_live_x'}, {'INTASEND_PUBLIC_KEY': ''},
                         {'PAYMENT_RETURN_URL': 'http://localhost/'}, {'INTASEND_WEBHOOK_CHALLENGE': ''}]:
            with patch.dict(os.environ, override), patch.object(provider, 'urlopen') as network:
                self.assertEqual(self.call('POST', 'checkout', token=self.token)[0], 503)
                network.assert_not_called()

    def test_migration_roundtrip_preserves_bookings_and_payments(self):
        self.book()
        with self.engine.begin() as conn:
            with self.assertRaisesRegex(ValueError, 'populated checkout history'):
                migration.downgrade(conn)
        with self.Session() as db:
            self.assertEqual(db.query(Booking).count(), 1)
            self.assertEqual(db.query(Payment).count(), 1)
            self.assertEqual(db.query(PaymentCheckout).count(), 1)
        # An empty schema is reversible without erasing retry protection.
        clean = create_engine('sqlite://')
        self.addCleanup(clean.dispose)
        for model in (SafariPackage, Booking, Payment):
            model.__table__.create(clean)
        with clean.begin() as conn:
            migration.upgrade(conn)
            migration.downgrade(conn)
            migration.upgrade(conn)

    def test_cancelled_and_past_bookings_cannot_start_checkout(self):
        from datetime import date
        self.book()
        for status, travel_date in [('cancelled', date(2030, 1, 1)), ('confirmed', date(2000, 1, 1))]:
            with self.Session() as db:
                booking = db.get(Booking, 1)
                booking.status, booking.travel_date = status, travel_date
                db.commit()
            with patch.object(provider, 'checkout') as create:
                self.assertEqual(self.call('POST', 'checkout', token=self.token)[0], 409)
                create.assert_not_called()

    def test_database_failure_rolls_back_whole_booking(self):
        from sqlalchemy.exc import SQLAlchemyError
        with patch('sqlalchemy.orm.Session.commit', side_effect=SQLAlchemyError):
            self.assertEqual(self.call('POST', 'bookings', self.payload)[0], 500)
        with self.Session() as db:
            self.assertEqual(db.query(Booking).count(), 0)
            self.assertEqual(db.query(Payment).count(), 0)

    def test_adapter_payload_and_checkout_host(self):
        self.book()
        with self.Session() as db:
            p, b = db.query(Payment).one(), db.query(Booking).one()
            with patch.object(provider, 'call', return_value={'url': 'https://sandbox.intasend.com/checkout/test/'}) as call:
                provider.checkout(p, b, 'ref')
                self.assertTrue(call.call_args.args[1]['unique_api_ref'])
                self.assertEqual(call.call_args.args[1]['amount'], '251.00')
            for url in ['https://payment.intasend.com/checkout/live/', 'https://evil.invalid/', 'javascript:alert(1)']:
                with patch.object(provider, 'call', return_value={'url': url}), self.assertRaises(HTTPException):
                    provider.checkout(p, b, 'ref')

    def test_invalid_guest_counts_are_422_without_writes(self):
        for value in (True, False, None, '2', 2.0, 1.5, 0, -1, 1001, [], {}):
            with self.subTest(value=value):
                self.assertEqual(self.call('POST', 'bookings', {**self.payload, 'number_of_guests': value})[0], 422)
        with self.Session() as db:
            self.assertEqual(db.query(Booking).count(), 0)

    def test_unicode_and_malformed_webhook_challenges(self):
        self.book()
        event, _ = self.event()
        for value, expected in [('é' * 40, 403), ('\ud800', 422), ('', 403), (None, 422), (True, 422), ([], 422), ('x' * 1001, 422)]:
            with self.subTest(value=repr(value)), patch.object(provider, 'status') as network:
                self.assertEqual(self.call('POST', 'webhook/intasend', {**event, 'challenge': value})[0], expected)
                network.assert_not_called()

    def test_all_checkout_routes_fail_closed_without_authorization(self):
        self.book()
        for override in ({'PAYMENTS_ENABLED': ''}, {'PAYMENTS_ENABLED': 'TRUE'}, {'PAYMENTS_SANDBOX_AUTHORIZED': ''}, {'PAYMENTS_MODE': 'live'}):
            with patch.dict(os.environ, override), patch.object(provider, 'urlopen') as network:
                for method, path, payload in [('POST', 'bookings', self.payload), ('POST', 'checkout', None), ('POST', 'checkout/refresh', None), ('GET', 'checkout', None), ('POST', 'webhook/intasend', self.event()[0])]:
                    self.assertEqual(self.call(method, path, payload, self.token)[0], 503)
                network.assert_not_called()
        with self.Session() as db:
            self.assertEqual(db.query(Booking).count(), 1)

    def test_booking_replay_conflict_and_key_validation(self):
        first = self.book()
        self.assertEqual(self.call('POST', 'bookings', self.payload)[1], first)
        self.assertEqual(self.call('POST', 'bookings', {**self.payload, 'number_of_guests': 3})[0], 409)
        for key in ('', 'short', 'é' * 32, 'x' * 129, ' ' * 32):
            self.key = key
            self.assertEqual(self.call('POST', 'bookings', self.payload)[0], 400)
        with self.Session() as db:
            self.assertEqual(db.query(Booking).count(), 1)
            self.assertEqual(db.query(Payment).count(), 1)
            self.assertEqual(db.query(PaymentCheckout).count(), 1)

    def test_ambiguous_timeout_never_reissues_checkout(self):
        self.book()
        with self.Session() as db:
            db.get(Booking, 1).status = 'confirmed'
            db.commit()
        with patch.object(provider, 'checkout', side_effect=HTTPException(502, 'Unavailable')) as create:
            self.assertEqual(self.call('POST', 'checkout', token=self.token)[0], 502)
            self.assertEqual(self.call('POST', 'checkout', token=self.token)[0], 409)
            self.assertEqual(create.call_count, 1)
        self.assertIsNone(self.call('GET', 'checkout', token=self.token)[1]['checkout_url'])

    def test_booking_rate_limit_and_webhook_budget_separation(self):
        self.book()
        for _ in range(9):
            self.assertEqual(self.call('POST', 'bookings', self.payload)[0], 201)
        self.assertEqual(self.call('POST', 'bookings', self.payload)[0], 429)
        event, invoice = self.event()
        for _ in range(30):
            self.assertEqual(self.call('POST', 'webhook/intasend', {**event, 'challenge': 'bad'})[0], 403)
        self.assertEqual(self.call('POST', 'webhook/intasend', {**event, 'challenge': 'bad'})[0], 429)
        with patch.object(provider, 'status', return_value=invoice):
            self.assertEqual(self.call('POST', 'webhook/intasend', event)[0], 200)

    def test_body_limit_and_malformed_return_url(self):
        self.assertEqual(self.call('POST', 'bookings', {**self.payload, 'customer_name': 'x' * 9000})[0], 413)
        with patch.dict(os.environ, {'PAYMENT_RETURN_URL': 'https://[broken'}):
            self.assertFalse(provider.configured())
            self.assertEqual(self.call('POST', 'bookings', self.payload)[0], 503)

    def test_secure_comparison_accepts_matching_unicode_and_rejects_forgeries(self):
        from services.payment_security import secure_equal
        self.assertTrue(secure_equal('é' * 40, 'é' * 40))
        self.assertFalse(secure_equal('é' * 40, 'x' * 40))
        self.assertFalse(secure_equal('\ud800', 'x' * 40))

    def test_malformed_signature_headers_do_not_bypass_challenge(self):
        self.book()
        event, _ = self.event()
        for signature in ('é' * 32, 'not-hex', '', 'a' * 4096):
            with patch.object(provider, 'status') as network:
                result = asyncio.run(request(self.app, 'POST', '/payments/webhook/intasend',
                    {**event, 'challenge': 'forged'}, headers={'X-Signature': signature}))
                self.assertEqual(result[0], 403)
                network.assert_not_called()

    def test_limits_expire_and_do_not_trust_forwarded_headers(self):
        for _ in range(10):
            self.assertEqual(self.call('POST', 'bookings', self.payload)[0], 201)
        result = asyncio.run(request(self.app, 'POST', '/payments/bookings', self.payload,
            headers={'Idempotency-Key': self.key, 'X-Forwarded-For': 'different-client'}))
        self.assertEqual(result[0], 429)
        from sqlalchemy import text
        with self.engine.begin() as conn:
            conn.execute(text('UPDATE payment_rate_limits SET bucket=bucket-2'))
        self.assertEqual(self.call('POST', 'bookings', self.payload)[0], 201)

    def test_uncertain_recovery_requires_verified_invoice_and_never_recreates(self):
        self.book()
        with self.Session() as db:
            db.get(Booking, 1).status = 'confirmed'
            db.commit()
        with patch.object(provider, 'checkout', side_effect=HTTPException(502, 'Timeout')) as create:
            self.assertEqual(self.call('POST', 'checkout', token=self.token)[0], 502)
            self.assertEqual(self.call('POST', 'checkout/refresh', token=self.token)[0], 409)
            event, invoice = self.event()
            for state in ('PROCESSING', 'FAILED', 'CANCELED', 'COMPLETE'):
                with patch.object(provider, 'status', return_value={**invoice, 'state': state}):
                    code, body = self.call('POST', 'checkout/refresh', {'invoice_id': event['invoice_id']}, self.token)
                self.assertEqual(code, 200)
                self.assertEqual(body['recovery_state'], 'invoice_verified_no_url')
                self.assertEqual(self.call('POST', 'checkout', token=self.token)[0], 200 if state == 'COMPLETE' else 409)
            self.assertEqual(create.call_count, 1)

    def test_recovery_mismatch_and_unavailable_status_preserve_block(self):
        self.book()
        with self.Session() as db:
            db.get(Booking, 1).status = 'confirmed'
            db.query(PaymentCheckout).one().checkout_url = 'ATTEMPT_STARTED'
            db.commit()
        event, invoice = self.event()
        with patch.object(provider, 'checkout') as create:
            for result in ({**invoice, 'api_ref': 'other-booking'}, {**invoice, 'currency': 'USD'},
                           {**invoice, 'value': '1.00'}, [], None):
                with patch.object(provider, 'status', return_value=result):
                    self.assertIn(self.call('POST', 'checkout/refresh', {'invoice_id': 'inv-1'}, self.token)[0], (409, 502))
            with patch.object(provider, 'status', side_effect=HTTPException(502, 'Unavailable')):
                self.assertEqual(self.call('POST', 'checkout/refresh', {'invoice_id': 'inv-1'}, self.token)[0], 502)
            self.assertEqual(self.call('POST', 'checkout', token=self.token)[0], 409)
            create.assert_not_called()
        with self.Session() as db:
            row = db.query(PaymentCheckout).one()
            self.assertEqual(row.checkout_url, 'ATTEMPT_STARTED')
            self.assertIsNone(row.invoice_id)
            self.assertEqual(db.query(Payment).one().status, 'pending')

    def test_documented_callback_ignores_claimed_paid_and_rechecks_status(self):
        self.book()
        event, invoice = self.event()
        with patch.object(provider, 'status', return_value={**invoice, 'state': 'PENDING'}) as lookup:
            self.assertEqual(self.call('POST', 'webhook/intasend', {**event, 'state': 'COMPLETE', 'value': '0.01'})[0], 200)
            lookup.assert_called_once_with('inv-1')
        self.assertEqual(self.call('GET', 'checkout', token=self.token)[1]['status'], 'pending')

    def test_missing_shared_storage_fails_closed(self):
        from sqlalchemy import text
        with self.engine.begin() as conn:
            conn.execute(text('DROP TABLE payment_rate_limits'))
        with patch.object(provider, 'checkout') as create:
            self.assertEqual(self.call('POST', 'bookings', self.payload)[0], 503)
            create.assert_not_called()

    def test_adapter_rejects_malformed_response_shapes(self):
        self.book()
        with self.Session() as db:
            for result in (None, [], {'url': []}, {'url': 'https://[broken'}):
                with patch.object(provider, 'call', return_value=result), self.assertRaises(HTTPException):
                    provider.checkout(db.query(Payment).one(), db.query(Booking).one(), 'ref')
        for result in (None, [], {}, {'invoice': None}, {'invoice': []}):
            with patch.object(provider, 'call', return_value=result), self.assertRaises(HTTPException):
                provider.status('inv-1')

    def test_strict_package_ids_are_rejected_before_writes(self):
        for value in (True, False, '1', 1.0, 1.5, 0, -1, None, [], {}):
            self.assertEqual(self.call('POST', 'bookings', {**self.payload, 'safari_package_id': value})[0], 422)
        with self.Session() as db:
            self.assertEqual(db.query(Booking).count(), 0)

    def test_real_application_wiring_gates_and_privacy(self):
        import main
        from models.vehicle_enquiry import VehicleEnquiry
        VehicleEnquiry.__table__.create(self.engine)
        previous = dict(main.app.dependency_overrides)
        main.app.dependency_overrides[get_db] = self.app.dependency_overrides[get_db]
        self.addCleanup(lambda: (main.app.dependency_overrides.clear(), main.app.dependency_overrides.update(previous)))
        response_headers = []
        async def capture(scope, receive, send):
            async def tapped(message):
                if message['type'] == 'http.response.start':
                    response_headers.append(dict(message['headers']))
                await send(message)
            await main.app(scope, receive, tapped)
        code, data = asyncio.run(request(capture, 'POST', '/payments/bookings', self.payload,
            headers={'Idempotency-Key': self.key}))
        self.assertEqual(code, 201)
        self.assertIn('access_token', data)
        self.assertEqual(response_headers[-1][b'cache-control'], b'no-store')
        self.assertEqual(response_headers[-1][b'referrer-policy'], b'no-referrer')
        self.assertEqual(asyncio.run(request(capture, 'GET', '/payments/records'))[0], 401)
        with patch.dict(os.environ, {'PAYMENTS_ENABLED': ''}), patch.object(provider, 'urlopen') as external:
            self.assertEqual(asyncio.run(request(capture, 'POST', '/payments/bookings', self.payload))[0], 503)
            self.assertEqual(asyncio.run(request(capture, 'POST', '/bookings/', self.payload))[0], 201)
            enquiry = dict(customer_name='Test Customer', phone='0700000000', vehicle='help-me-choose',
                pickup_location='Nairobi', destination='Naivasha', passengers=4,
                pickup_datetime='2035-01-01T10:00:00+03:00')
            self.assertEqual(asyncio.run(request(capture, 'POST', '/vehicle-enquiries/', enquiry))[0], 201)
            external.assert_not_called()

    def test_booking_dates_use_nairobi_day(self):
        from datetime import datetime
        from zoneinfo import ZoneInfo
        with patch('routes.payment_checkout.datetime') as clock:
            clock.now.return_value = datetime(2030, 1, 2, 0, 30, tzinfo=ZoneInfo('Africa/Nairobi'))
            self.assertEqual(self.call('POST', 'bookings', self.payload)[0], 400)
            self.assertEqual(clock.now.call_args.args[0], ZoneInfo('Africa/Nairobi'))

    def test_local_migration_cli_rejects_host_override(self):
        import subprocess
        import sys
        result = subprocess.run([sys.executable, str(Path(__file__).parents[1] / 'migrations/003_payment_checkouts.py'),
            'up', '--database-url', 'postgresql+psycopg://test@127.0.0.1/test?host=production.invalid'],
            capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 2)
        self.assertIn('Only isolated SQLite or loopback PostgreSQL', result.stderr)


if __name__ == '__main__':
    unittest.main()
