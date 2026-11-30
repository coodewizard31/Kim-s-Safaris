"""Opt-in disposable local PostgreSQL tests. Never uses DATABASE_URL/.env."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
import os
import threading
import time
import unittest
import uuid
from unittest.mock import patch
from sqlalchemy import create_engine, text, event
from sqlalchemy.orm import sessionmaker
from test_safari_drafts import FastAPI, request, get_db
from test_database_authorization import m
from test_payment_checkout import migration, rate_migration
from models.safari import SafariPackage
from models.booking import Booking
from models.payment import Payment
from models.vehicle_enquiry import VehicleEnquiry
from models.admin_status_audit import AdminStatusAudit
from models.payment_checkout import PaymentCheckout
from routes.payment_checkout import router
from services import payment_provider as provider


@unittest.skipUnless(os.getenv('KIMS_LOCAL_PG_URL'), 'Explicit local PostgreSQL URL required')
class PaymentConcurrencyTests(unittest.TestCase):
    def setUp(self):
        self.control = m.local_engine(os.environ['KIMS_LOCAL_PG_URL']).execution_options(isolation_level='AUTOCOMMIT')
        self.dbname = 'kims_paytest_' + uuid.uuid4().hex[:12]
        with self.control.connect() as conn:
            conn.execute(text('CREATE DATABASE ' + m.ident(self.dbname)))
        self.addCleanup(self.cleanup_db)
        suffix = uuid.uuid4().hex[:12]
        self.roles = tuple('kims_pay_' + kind + suffix for kind in ('runtime_', 'anon_', 'user_'))
        with self.control.connect() as conn:
            for role in self.roles:
                conn.execute(text('CREATE ROLE ' + m.ident(role) + ' NOLOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION'))
        self.engine = create_engine(self.control.url.set(database=self.dbname))
        with self.engine.begin() as conn:
            for model in (SafariPackage, Booking, Payment, VehicleEnquiry, AdminStatusAudit):
                model.__table__.create(conn)
            conn.execute(text('REVOKE CREATE ON SCHEMA public FROM PUBLIC'))
            conn.execute(text('GRANT USAGE ON SCHEMA public TO ' + ','.join(map(m.ident, self.roles))))
            # Exercise the actual dependency order: Step 06 already committed,
            # then add checkout and limiter tables for its unprivileged runtime.
            m.upgrade(conn, self.roles[0], self.roles[1:])
            migration.upgrade(conn, self.roles[0])
            rate_migration.upgrade(conn, self.roles[0])
        self.runtime = create_engine(self.control.url.set(database=self.dbname))
        @event.listens_for(self.runtime, 'connect')
        def set_runtime_role(dbapi, record):
            with dbapi.cursor() as cursor:
                cursor.execute('SET ROLE ' + m.ident(self.roles[0]))
            dbapi.commit()
        self.Session = sessionmaker(bind=self.runtime)
        self.app = FastAPI()
        self.app.include_router(router)
        def db():
            with self.Session() as session:
                yield session
        self.app.dependency_overrides[get_db] = db
        env = patch.dict(os.environ, {'PAYMENTS_ENABLED': 'true', 'PAYMENTS_SANDBOX_AUTHORIZED': 'true',
            'PAYMENTS_MODE': 'sandbox', 'INTASEND_PUBLIC_KEY': 'ISPubKey_test_fake',
            'INTASEND_SECRET_KEY': 'ISSecretKey_test_fake', 'INTASEND_WEBHOOK_CHALLENGE': 'x' * 40,
            'PAYMENT_RETURN_URL': 'https://example.invalid/'})
        env.start()
        self.addCleanup(env.stop)
        limiter = patch('services.payment_security.limiter_session', self.Session)
        limiter.start()
        self.addCleanup(limiter.stop)
        with self.Session() as db:
            db.add(SafariPackage(id=1, name='Concurrency fixture', price=100, currency='KES', pricing_basis='per_person', is_published=True))
            db.commit()
        self.payload = dict(customer_name='Test Customer', email='test@example.com', phone='0700000000',
            safari_package_id=1, travel_date='2030-01-01', number_of_guests=2)
        self.key = uuid.uuid4().hex

    def cleanup_db(self):
        for attr in ('runtime', 'engine'):
            if hasattr(self, attr):
                getattr(self, attr).dispose()
        with self.control.connect() as conn:
            conn.execute(text('DROP DATABASE ' + m.ident(self.dbname) + ' WITH (FORCE)'))
            for role in getattr(self, 'roles', ()):
                conn.execute(text('DROP ROLE IF EXISTS ' + m.ident(role)))
        self.control.dispose()

    def call(self, path, payload=None, token=None):
        return asyncio.run(request(self.app, 'POST', '/payments/' + path, payload, token,
                                   {'Idempotency-Key': self.key}))

    def concurrent(self, callback):
        barrier = threading.Barrier(6)
        def run(_):
            barrier.wait(timeout=10)
            return callback()
        with ThreadPoolExecutor(max_workers=6) as pool:
            return list(pool.map(run, range(6)))

    def test_concurrent_booking_and_checkout_single_provider_call(self):
        results = self.concurrent(lambda: self.call('bookings', self.payload))
        self.assertEqual([status for status, _ in results], [201] * 6)
        self.assertTrue(all(body == results[0][1] for _, body in results))
        with self.Session() as db:
            self.assertEqual(db.query(Booking).count(), 1)
            self.assertEqual(db.query(Payment).count(), 1)
            self.assertEqual(db.query(PaymentCheckout).count(), 1)
            db.query(Booking).one().status = 'confirmed'
            db.commit()
        def slow_checkout(*args):
            time.sleep(0.1)
            return 'https://sandbox.intasend.com/checkout/mock/'
        with patch.object(provider, 'checkout', side_effect=slow_checkout) as create:
            attempts = self.concurrent(lambda: self.call('checkout', token=results[0][1]['access_token']))
            self.assertEqual(create.call_count, 1)
            self.assertTrue(all(status in (200, 409) for status, _ in attempts))
            self.assertEqual(self.call('checkout', token=results[0][1]['access_token'])[0], 200)
            self.assertEqual(create.call_count, 1)

    def test_concurrent_conflicting_booking_payload(self):
        self.call('bookings', self.payload)
        results = self.concurrent(lambda: self.call('bookings', {**self.payload, 'number_of_guests': 3}))
        self.assertEqual([status for status, _ in results], [409] * 6)
        with self.Session() as db:
            self.assertEqual(db.query(Booking).count(), 1)

    def test_parallel_rollback_retry_booking(self):
        from sqlalchemy.exc import SQLAlchemyError
        with patch('sqlalchemy.orm.Session.commit', side_effect=SQLAlchemyError):
            self.assertEqual(self.call('bookings', self.payload)[0], 500)
        results = self.concurrent(lambda: self.call('bookings', self.payload))
        self.assertEqual([status for status, _ in results], [201] * 6)
        with self.Session() as db:
            self.assertEqual(db.query(Booking).count(), 1)
            self.assertEqual(db.query(PaymentCheckout).count(), 1)

    def test_provider_success_database_save_failure_does_not_retry(self):
        from sqlalchemy.exc import SQLAlchemyError
        self.token = self.call('bookings', self.payload)[1]['access_token']
        with self.Session() as db:
            db.query(Booking).one().status = 'confirmed'
            db.commit()
        original = self.Session.class_.commit
        commits = []
        def fail_second_commit(db):
            commits.append(True)
            if len(commits) == 2:
                raise SQLAlchemyError('simulated lost URL commit')
            return original(db)
        with patch.object(provider, 'checkout', return_value='https://sandbox.intasend.com/checkout/mock/') as create:
            with patch.object(self.Session.class_, 'commit', fail_second_commit):
                with self.assertRaises(SQLAlchemyError):
                    self.call('checkout', token=self.token)
            results = self.concurrent(lambda: self.call('checkout', token=self.token))
            self.assertEqual([status for status, _ in results], [409] * 6)
            self.assertEqual(create.call_count, 1)
        with self.Session() as db:
            self.assertEqual(db.query(PaymentCheckout).one().checkout_url, 'ATTEMPT_STARTED')

    def test_separate_processes_share_limit(self):
        from concurrent.futures import ProcessPoolExecutor
        import multiprocessing
        url = self.engine.url.render_as_string(hide_password=False)
        with ProcessPoolExecutor(max_workers=3, mp_context=multiprocessing.get_context('spawn')) as pool:
            results = list(pool.map(consume_in_worker, [url] * 3))
        statuses = sum(results, [])
        self.assertEqual(statuses.count(200), 3)
        self.assertEqual(statuses.count(429), 9)

    def test_limiter_cleanup_bounded_capacity_and_expiry(self):
        from services.payment_security import throttle
        from types import SimpleNamespace
        request = SimpleNamespace(client=SimpleNamespace(host='test-cleanup'))
        with self.engine.begin() as conn:
            now = int(conn.execute(text("SELECT EXTRACT(EPOCH FROM clock_timestamp())")).scalar_one()) // 60
            conn.execute(text('INSERT INTO payment_rate_limits(key,bucket,count) VALUES (:key,:bucket,1)'),
                         [{'key': str(i), 'bucket': now - 2} for i in range(450)])
        throttle(request, 'cleanup', 10)
        with self.engine.begin() as conn:
            self.assertEqual(conn.execute(text('SELECT count(*) FROM payment_rate_limits WHERE bucket<:w'), {'w': now}).scalar_one(), 250)
            conn.execute(text('DELETE FROM payment_rate_limits'))
            conn.execute(text('INSERT INTO payment_rate_limits(key,bucket,count) VALUES (:key,:bucket,1)'),
                         [{'key': str(i), 'bucket': now + 1} for i in range(10000)])
        from fastapi import HTTPException
        with self.assertRaises(HTTPException) as error:
            throttle(request, 'new-key', 10)
        self.assertEqual(error.exception.status_code, 503)

    def test_limiter_unprivileged_runtime_and_browser_denial(self):
        from sqlalchemy.exc import DBAPIError
        role = 'kims_limit_' + uuid.uuid4().hex[:12]
        browser = role + '_browser'
        with self.engine.connect() as conn:
            tx = conn.begin()
            conn.execute(text('CREATE ROLE ' + m.ident(role) + ' NOLOGIN NOSUPERUSER NOBYPASSRLS'))
            conn.execute(text('CREATE ROLE ' + m.ident(browser) + ' NOLOGIN NOSUPERUSER NOBYPASSRLS'))
            rate_migration.downgrade(conn)
            rate_migration.upgrade(conn, role)
            conn.execute(text('GRANT USAGE ON SCHEMA public TO ' + m.ident(role) + ',' + m.ident(browser)))
            conn.execute(text('SET LOCAL ROLE ' + m.ident(role)))
            conn.execute(text("INSERT INTO payment_rate_limits VALUES ('runtime', 1, 1)"))
            conn.execute(text("UPDATE payment_rate_limits SET count=2 WHERE key='runtime'"))
            self.assertEqual(conn.execute(text('SELECT count FROM payment_rate_limits')).scalar_one(), 2)
            conn.execute(text('DELETE FROM payment_rate_limits'))
            conn.execute(text('RESET ROLE'))
            conn.execute(text('SET LOCAL ROLE ' + m.ident(browser)))
            with conn.begin_nested() as savepoint:
                with self.assertRaises(DBAPIError):
                    conn.execute(text('SELECT * FROM payment_rate_limits'))
                savepoint.rollback()
            tx.rollback()

    def test_marker_commit_failure_is_safe_to_retry(self):
        from sqlalchemy.exc import SQLAlchemyError
        token = self.call('bookings', self.payload)[1]['access_token']
        with self.Session() as db:
            db.query(Booking).one().status = 'confirmed'
            db.commit()
        with patch.object(provider, 'checkout', return_value='https://sandbox.intasend.com/checkout/mock/') as create:
            with patch.object(self.Session.class_, 'commit', side_effect=SQLAlchemyError('before provider')):
                with self.assertRaises(SQLAlchemyError):
                    self.call('checkout', token=token)
            create.assert_not_called()
            with self.Session() as db:
                self.assertIsNone(db.query(PaymentCheckout).one().checkout_url)
            results = self.concurrent(lambda: self.call('checkout', token=token))
            self.assertTrue(all(code in (200, 409) for code, _ in results))
            self.assertEqual(create.call_count, 1)

    def test_parallel_uncertain_reconciliation_never_creates_checkout(self):
        token = self.call('bookings', self.payload)[1]['access_token']
        with self.Session() as db:
            db.query(Booking).one().status = 'confirmed'
            row = db.query(PaymentCheckout).one()
            row.checkout_url = 'ATTEMPT_STARTED'
            ref = row.reference
            db.commit()
        invoice = dict(invoice_id='recovery-1', api_ref=ref, value='200.00', currency='KES', state='COMPLETE')
        with patch.object(provider, 'checkout') as create, patch.object(provider, 'status', return_value=invoice):
            results = self.concurrent(lambda: self.call('checkout/refresh', {'invoice_id': 'recovery-1'}, token))
            self.assertEqual([code for code, _ in results], [200] * 6)
            self.assertEqual(self.call('checkout', token=token)[1]['status'], 'paid')
            create.assert_not_called()
        with self.Session() as db:
            self.assertEqual(db.query(Payment).count(), 1)
            self.assertEqual(db.query(PaymentCheckout).one().invoice_id, 'recovery-1')

    def test_shared_limiter_lock_timeout_fails_closed_and_recovers(self):
        from fastapi import HTTPException
        from services.payment_security import throttle
        from types import SimpleNamespace
        req = SimpleNamespace(client=SimpleNamespace(host='lock-timeout'))
        with self.engine.connect() as conn:
            tx = conn.begin()
            conn.execute(text('SELECT pg_advisory_xact_lock(73407921007)'))
            with self.assertRaises(HTTPException) as error:
                throttle(req, 'locked', 1)
            self.assertEqual(error.exception.status_code, 503)
            tx.rollback()
        throttle(req, 'locked', 1)
        with self.assertRaises(HTTPException) as error:
            throttle(req, 'locked', 1)
        self.assertEqual(error.exception.status_code, 429)

    def test_migration_roundtrip_empty_tables_preserves_existing_records(self):
        with self.Session() as db:
            booking = Booking(**self.payload, status='pending')
            db.add(booking)
            db.flush()
            db.add(Payment(booking_id=booking.id, provider='intasend_sandbox', payment_method='hosted_checkout',
                           amount=200, currency='KES', status='pending'))
            db.commit()
        with self.engine.begin() as conn:
            rate_migration.downgrade(conn)
            migration.downgrade(conn)
            migration.upgrade(conn, self.roles[0])
            rate_migration.upgrade(conn, self.roles[0])
        result = self.call('bookings', self.payload)
        self.assertEqual(result[0], 201)
        with self.Session() as db:
            self.assertEqual(db.query(Booking).count(), 2)
            self.assertEqual(db.query(Payment).count(), 2)
            self.assertEqual(db.query(PaymentCheckout).count(), 1)

    def test_populated_migration_rollback_refused_preserves_attempts(self):
        token = self.call('bookings', self.payload)[1]['access_token']
        with self.Session() as db:
            db.query(Booking).one().status = 'confirmed'
            db.query(PaymentCheckout).one().checkout_url = 'ATTEMPT_STARTED'
            db.commit()
        with self.engine.begin() as conn:
            with self.assertRaisesRegex(ValueError, 'populated checkout history'):
                migration.downgrade(conn)
        with patch.object(provider, 'checkout') as create:
            self.assertEqual(self.call('checkout', token=token)[0], 409)
            create.assert_not_called()
        with self.Session() as db:
            self.assertEqual(db.query(PaymentCheckout).count(), 1)

    def test_checkout_browser_denied_and_runtime_cannot_erase_history(self):
        from sqlalchemy.exc import DBAPIError
        self.call('bookings', self.payload)
        with self.engine.begin() as conn:
            for role in self.roles[1:]:
                conn.execute(text('SET LOCAL ROLE ' + m.ident(role)))
                for sql in ('SELECT * FROM payment_checkouts', 'DELETE FROM payment_rate_limits',
                            "SELECT nextval('payment_checkouts_id_seq')"):
                    with conn.begin_nested() as savepoint:
                        with self.assertRaises(DBAPIError):
                            conn.execute(text(sql))
                        savepoint.rollback()
                conn.execute(text('RESET ROLE'))
        with self.runtime.begin() as conn:
            for sql in ('DELETE FROM payment_checkouts', 'TRUNCATE payment_checkouts'):
                with conn.begin_nested() as savepoint:
                    with self.assertRaises(DBAPIError):
                        conn.execute(text(sql))
                    savepoint.rollback()

    def test_foreign_keys_and_uniqueness_reject_invalid_checkout_records(self):
        from sqlalchemy.exc import IntegrityError
        self.call('bookings', self.payload)
        with self.engine.begin() as conn:
            for sql in ("UPDATE payment_checkouts SET booking_id=-1",
                        "UPDATE payment_checkouts SET payment_id=-1",
                        "INSERT INTO payment_checkouts(booking_id,payment_id,token_hash,reference) SELECT booking_id,payment_id,'other','other' FROM payment_checkouts"):
                with conn.begin_nested() as savepoint:
                    with self.assertRaises(IntegrityError):
                        conn.execute(text(sql))
                    savepoint.rollback()

    def test_runtime_checkout_and_callback_with_step06_policies(self):
        token = self.call('bookings', self.payload)[1]['access_token']
        with self.Session() as db:
            row = db.query(PaymentCheckout).one()
            ref = row.reference
            db.query(Booking).one().status = 'confirmed'
            db.commit()
        with patch.object(provider, 'checkout', return_value='https://sandbox.intasend.com/checkout/mock/'):
            self.assertEqual(self.call('checkout', token=token)[0], 200)
        event = dict(topic='collection_event', challenge='x' * 40, invoice_id='role-test', api_ref=ref)
        invoice = dict(invoice_id='role-test', api_ref=ref, value='200.00', currency='KES', state='COMPLETE')
        with patch.object(provider, 'status', return_value=invoice):
            self.assertEqual(self.call('webhook/intasend', event)[0], 200)
        with self.Session() as db:
            payment = db.query(Payment).one()
            checkout = db.query(PaymentCheckout).one()
            self.assertEqual(payment.status, 'paid')
            self.assertEqual(payment.booking_id, checkout.booking_id)
            self.assertEqual(payment.id, checkout.payment_id)


def consume_in_worker(url):
    # Fresh interpreter, fresh pool and no shared Python counter state.
    from types import SimpleNamespace
    from fastapi import HTTPException
    from services import payment_security
    engine = create_engine(url)
    payment_security.limiter_session = sessionmaker(bind=engine)
    results = []
    try:
        for _ in range(4):
            try:
                payment_security.throttle(SimpleNamespace(client=SimpleNamespace(host='worker-test')), 'shared', 3)
                results.append(200)
            except HTTPException as error:
                results.append(error.status_code)
    finally:
        engine.dispose()
    return results
