"""Synthetic isolated tests. No provider credentials or network calls."""
import asyncio
import hashlib
import hmac
import json
import os
import time
import unittest
from unittest.mock import patch
from fastapi import HTTPException
import test_payment_checkout as legacy_tests
from test_safari_drafts import request, require_admin
from models.payment_quote import PaymentQuote
from models.payment import Payment
from models.booking import Booking
from models.safari import SafariPackage
from models.payment_checkout import PaymentCheckout
from services import payment_provider as provider, paystack_provider as paystack


class PaystackTests(unittest.TestCase):
    call, book = legacy_tests.CheckoutTests.call, legacy_tests.CheckoutTests.book

    def setUp(self):
        legacy_tests.CheckoutTests.setUp(self)
        PaymentQuote.__table__.create(self.engine)
        env = patch.dict(os.environ, {'PAYMENTS_PROVIDER': 'paystack', 'PAYMENTS_ENVIRONMENT': 'staging', 'PAYSTACK_SECRET_KEY': 'sk_test_synthetic',
            'PAYSTACK_ACCESS_SECRET': 'synthetic-access-' * 4, 'PAYSTACK_WEBHOOK_SECRET': ''})
        env.start()
        self.addCleanup(env.stop)

    def notify(self, event, signature=None):
        raw = json.dumps(event).encode()
        signature = signature if signature is not None else hmac.new(os.environ['PAYSTACK_SECRET_KEY'].encode(), raw, hashlib.sha512).hexdigest()
        return asyncio.run(request(self.app, 'POST', '/payments/webhook/paystack', event,
                                  headers={'X-Paystack-Signature': signature}))

    def invoice(self, **changes):
        with self.Session() as db:
            ref = db.query(PaymentCheckout).one().reference
        data = dict(domain='test', reference=ref, amount=25100, currency='KES', status='success', channel='mobile_money')
        return {**data, **changes}

    def test_immediate_payment_price_snapshot_and_retry(self):
        self.assertEqual(self.book()['amount'], '251.00')
        with self.Session() as db:
            db.get(SafariPackage, 1).price = 999
            db.commit()
        self.assertEqual(self.book()['amount'], '251.00')
        with patch.object(provider, 'checkout', return_value='https://checkout.paystack.com/test') as checkout:
            self.assertEqual(self.call('POST', 'checkout', token=self.token)[0], 200)
            self.assertEqual(self.call('POST', 'checkout', token=self.token)[0], 200)
            self.assertEqual(checkout.call_count, 1)
        with self.Session() as db:
            self.assertEqual(db.get(Booking, 1).status, 'pending')

    def test_verified_payment_and_duplicate_notifications(self):
        self.book()
        data = self.invoice()
        event = {'event': 'charge.success', 'data': {'reference': data['reference']}}
        with patch.object(paystack, 'call', return_value=data):
            for _ in range(2):
                self.assertEqual(self.notify(event)[0], 200)
        self.assertEqual(self.call('GET', 'checkout', token=self.token)[1]['status'], 'paid')
        with patch.object(paystack, 'call', return_value=self.invoice(status='failed')):
            self.assertEqual(self.call('POST', 'checkout/refresh', token=self.token)[1]['status'], 'paid')
        with self.Session() as db:
            self.assertEqual(db.query(Payment).count(), 1)
            self.assertEqual(db.get(Booking, 1).status, 'pending')

    def test_forged_notification_never_verifies(self):
        self.book()
        with patch.object(paystack, 'call') as network:
            self.assertEqual(self.notify({'event': 'charge.success'}, 'bad')[0], 403)
            network.assert_not_called()

    def test_mismatch_live_and_bad_amounts_never_mark_paid(self):
        self.book()
        for changes in ({'amount': 1}, {'amount': True}, {'amount': '25100'}, {'currency': 'USD'},
                        {'domain': 'live'}, {'reference': 'other'}, {'status': 'reversed'}):
            with patch.object(paystack, 'call', return_value=self.invoice(**changes)):
                self.assertIn(self.call('POST', 'checkout/refresh', token=self.token)[0], (409, 502))
        self.assertEqual(self.call('GET', 'checkout', token=self.token)[1]['status'], 'pending')

    def test_ambiguous_initialize_never_reissues(self):
        self.book()
        with patch.object(provider, 'checkout', side_effect=HTTPException(502, 'Timeout')) as create:
            self.assertEqual(self.call('POST', 'checkout', token=self.token)[0], 502)
            self.assertEqual(self.call('POST', 'checkout', token=self.token)[0], 409)
            self.assertEqual(create.call_count, 1)
        with patch.object(paystack, 'call', return_value=self.invoice()):
            self.assertEqual(self.call('POST', 'checkout/refresh', token=self.token)[1]['status'], 'paid')

    def test_flags_and_live_keys_fail_closed(self):
        for override in ({'PAYMENTS_ENABLED': 'false'}, {'PAYMENTS_SANDBOX_AUTHORIZED': 'false'},
                         {'PAYMENTS_MODE': 'live'}, {'PAYSTACK_SECRET_KEY': 'sk_live_fake'},
                         {'PAYSTACK_ACCESS_SECRET': ''}, {'PAYMENT_RETURN_URL': 'https://[broken'}):
            with patch.dict(os.environ, override), patch.object(paystack, 'urlopen') as network:
                self.assertFalse(provider.configured())
                self.assertEqual(self.call('POST', 'bookings', self.payload)[0], 503)
                network.assert_not_called()

    def test_adapter_minor_units_and_exact_host(self):
        self.book()
        with self.Session() as db:
            payment, booking = db.query(Payment).one(), db.query(Booking).one()
            with patch.object(paystack, 'call', return_value={'reference': 'ref', 'authorization_url': 'https://checkout.paystack.com/test'}) as call:
                self.assertEqual(paystack.checkout(payment, booking, 'ref'), 'https://checkout.paystack.com/test')
                self.assertEqual(call.call_args.args[1]['amount'], 25100)
            for url in ('https://evil.invalid/test', 'https://checkout.paystack.com.evil.invalid/test', 'http://checkout.paystack.com/test'):
                with patch.object(paystack, 'call', return_value={'reference': 'ref', 'authorization_url': url}), self.assertRaises(HTTPException):
                    paystack.checkout(payment, booking, 'ref')

    def test_timestamped_signature_no_legacy_downgrade(self):
        body = b'{"event":"charge.success"}'
        with patch.dict(os.environ, {'PAYSTACK_WEBHOOK_SECRET': 'whsec_synthetic'}):
            stamp = str(int(time.time()))
            sig = hmac.new(b'whsec_synthetic', stamp.encode() + b'.' + body, hashlib.sha512).hexdigest()
            header = f't={stamp}, v1=whk_test:{sig}'
            self.assertTrue(paystack.valid_signature(body, header, ''))
            self.assertFalse(paystack.valid_signature(body + b' ', header, ''))
            self.assertFalse(paystack.valid_signature(body, 't=1,v1=whk_test:' + sig, ''))
            self.assertFalse(paystack.valid_signature(body, header + ',t=' + stamp, ''))
            self.assertFalse(paystack.valid_signature(body, 't=1,v1=whk_test:é', ''))
            self.assertFalse(paystack.valid_signature(body, '', hmac.new(b'sk_test_synthetic', body, hashlib.sha512).hexdigest()))

    def test_quote_auth_snapshot_actor_and_safe_replay(self):
        with self.Session() as db:
            db.add(Booking(**{**self.payload, 'travel_date': __import__('datetime').date(2030, 1, 1)}, status='pending'))
            db.commit()
        payload = {'amount': '7000.00', 'description': 'Agreed synthetic itinerary including transport and entry.'}
        self.assertEqual(self.call('POST', 'quotes/1', payload)[0], 401)
        self.assertEqual(self.call('GET', 'quotes/1')[0], 401)
        self.app.dependency_overrides[require_admin] = lambda: {'id': 'synthetic-kim'}
        status, result = self.call('POST', 'quotes/1', payload)
        self.assertEqual(status, 201)
        self.assertEqual(self.call('GET', 'quotes/1')[1]['quote']['admin_user_id'], 'synthetic-kim')
        self.assertEqual(self.call('POST', 'quotes/1', payload)[1], result)
        self.assertEqual(self.call('POST', 'quotes/1', {**payload, 'amount': '8000'})[0], 409)
        token = result['payment_link'].split('#access=')[1]
        self.assertEqual(self.call('GET', 'quote', token=token)[1]['amount'], '7000.00')
        self.assertEqual(self.call('GET', 'quote', token='wrong')[0], 404)
        with self.Session() as db:
            self.assertEqual(db.query(PaymentQuote).one().admin_user_id, 'synthetic-kim')
            self.assertIsNotNone(db.query(PaymentQuote).one().created_at)
            self.assertEqual(db.query(Payment).count(), 1)


class PaystackApplicationIdentityTests(unittest.TestCase):
    def test_provider_request_identifies_application_without_browser_impersonation(self):
        import io
        captured = []
        def response(req, timeout):
            captured.append(req)
            return io.BytesIO(b'{"status":true,"data":{"reference":"synthetic"}}')
        with patch.object(paystack, 'configured', return_value=True), patch.dict(os.environ, {'PAYSTACK_SECRET_KEY':'sk_test_synthetic'}), patch.object(paystack, 'urlopen', side_effect=response):
            self.assertEqual(paystack.call('/transaction/verify/synthetic'), {'reference':'synthetic'})
        self.assertEqual(captured[0].get_header('User-agent'), 'KimsSafaris-Staging/1.0')
        self.assertEqual(captured[0].get_header('Accept'), 'application/json')
