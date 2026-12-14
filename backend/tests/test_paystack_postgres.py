"""Paystack concurrency and append-only quote grants on disposable local PostgreSQL."""
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
import test_payment_concurrency as legacy
from auth import require_admin
from models.payment import Payment
from models.payment_checkout import PaymentCheckout
from models.payment_quote import PaymentQuote
from services import payment_provider
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location('quote_migration', Path(__file__).parents[1] / 'migrations/007_payment_quotes.py')
quotes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(quotes)


@unittest.skipUnless(os.getenv('KIMS_LOCAL_PG_URL'), 'Explicit local PostgreSQL URL required')
class PaystackPostgresTests(unittest.TestCase):
    cleanup_db = legacy.PaymentConcurrencyTests.cleanup_db
    call = legacy.PaymentConcurrencyTests.call

    def setUp(self):
        legacy.PaymentConcurrencyTests.setUp(self)
        env = patch.dict(os.environ, {'PAYMENTS_PROVIDER': 'paystack', 'PAYMENTS_ENVIRONMENT': 'staging', 'PAYSTACK_SECRET_KEY': 'sk_test_synthetic',
            'PAYSTACK_ACCESS_SECRET': 'synthetic-access-' * 4, 'PAYSTACK_WEBHOOK_SECRET': ''})
        env.start()
        self.addCleanup(env.stop)
        with self.engine.begin() as conn:
            quotes.upgrade(conn, self.roles[0])

    def test_concurrent_immediate_booking_and_single_checkout(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: self.call('bookings', self.payload), range(2)))
        self.assertEqual([code for code, _ in results], [201, 201])
        self.assertEqual(results[0][1]['access_token'], results[1][1]['access_token'])
        token = results[0][1]['access_token']
        with patch.object(payment_provider, 'checkout', return_value='https://checkout.paystack.com/synthetic') as create:
            self.assertEqual(self.call('checkout', token=token)[0], 200)
            self.assertEqual(self.call('checkout', token=token)[0], 200)
            self.assertEqual(create.call_count, 1)
        with self.Session() as db:
            self.assertEqual(db.query(Payment).count(), 1)

    def test_quote_append_only_and_browser_denial_and_rollback(self):
        self.call('bookings', self.payload)
        with self.Session() as db:
            checkout_id = db.query(PaymentCheckout).one().id
            db.add(PaymentQuote(checkout_id=checkout_id, admin_user_id='synthetic-kim', description='Synthetic agreed itinerary'))
            db.commit()
            self.assertEqual(db.query(PaymentQuote).count(), 1)
        for sql in ('UPDATE payment_quotes SET description=\'changed\'', 'DELETE FROM payment_quotes', 'TRUNCATE payment_quotes'):
            with self.runtime.connect() as conn:
                with self.assertRaises(DBAPIError):
                    conn.execute(text(sql))
                conn.rollback()
        with self.engine.connect() as conn:
            for role in self.roles[1:]:
                for privilege in ('SELECT', 'INSERT', 'UPDATE', 'DELETE', 'TRUNCATE'):
                    self.assertFalse(conn.execute(text("SELECT has_table_privilege(:r,'public.payment_quotes',:p)"), {'r': role, 'p': privilege}).scalar_one())
            with self.assertRaisesRegex(ValueError, 'Preserve populated'):
                quotes.downgrade(conn)
            conn.rollback()
