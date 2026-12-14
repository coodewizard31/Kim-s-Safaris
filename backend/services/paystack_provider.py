"""Paystack test-only adapter. No live credential or customer card handling."""
import hashlib
import hmac
import json
import logging
from urllib.error import HTTPError, URLError
import os
import time
from decimal import Decimal
from urllib.parse import quote, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from fastapi import HTTPException


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


urlopen = build_opener(NoRedirect).open


def configured():
    from services.payment_provider import valid_return_url
    return (os.getenv('PAYMENTS_ENABLED') == 'true'
            and os.getenv('PAYMENTS_SANDBOX_AUTHORIZED') == 'true'
            and os.getenv('PAYMENTS_MODE') == 'sandbox'
            and os.getenv('PAYMENTS_ENVIRONMENT') == 'staging'
            and os.getenv('RENDER_SERVICE_ID', 'srv-dc6megu8bjmc738fnfh0') == 'srv-dc6megu8bjmc738fnfh0'
            and os.getenv('PAYSTACK_SECRET_KEY', '').startswith('sk_test_')
            and len(os.getenv('PAYSTACK_ACCESS_SECRET', '')) >= 32
            and (not os.getenv('PAYSTACK_WEBHOOK_SECRET') or os.getenv('PAYSTACK_WEBHOOK_SECRET', '').startswith('whsec_'))
            and valid_return_url(os.getenv('PAYMENT_RETURN_URL', ''))
            and not urlsplit(os.getenv('PAYMENT_RETURN_URL', '')).query)


def call(path, payload=None):
    if not configured():
        raise HTTPException(503, 'Test checkout unavailable')
    req = Request('https://api.paystack.co' + path,
                  data=json.dumps(payload).encode() if payload is not None else None,
                  headers={'Authorization': 'Bearer ' + os.environ['PAYSTACK_SECRET_KEY'],
                           'Content-Type': 'application/json',
                           'Accept': 'application/json',
                           'User-Agent': 'KimsSafaris-Staging/1.0'},
                  method='POST' if payload is not None else 'GET')
    try:
        with urlopen(req, timeout=15) as response:
            result = json.load(response)
        if not isinstance(result, dict) or result.get('status') is not True or not isinstance(result.get('data'), dict):
            raise ValueError('Invalid response')
        return result['data']
    except HTTPError as error:
        raw = error.read(8192).lower()
        markers = {
            'ip-restriction': (b'whitelist', b'ip address'),
            'invalid-key': (b'invalid key', b'invalid api key', b'authorization key'),
            'account-restriction': (b'disabled', b'compliance', b'activate your', b'blocked account'),
            'edge-rejection': (b'cloudflare', b'error code: 1010', b'access denied', b'request blocked', b'forbidden'),
            'missing-reference': (b'transaction reference not found', b'transaction not found'),
        }
        category = next((name for name, terms in markers.items() if any(term in raw for term in terms)), 'unclassified')
        logging.getLogger(__name__).warning('Paystack test request rejected: HTTP %s category=%s', error.code, category)
        raise HTTPException(502, 'Payment provider unavailable. Check the same payment attempt later.') from None
    except URLError:
        logging.getLogger(__name__).warning('Paystack test request failed: transport-or-TLS')
        raise HTTPException(502, 'Payment provider unavailable. Check the same payment attempt later.') from None
    except Exception as error:
        logging.getLogger(__name__).warning('Paystack test request failed: response-validation %s', type(error).__name__)
        raise HTTPException(502, 'Payment provider unavailable. Check the same payment attempt later.') from None


def checkout(payment, booking, reference):
    if payment.currency != 'KES':
        raise HTTPException(409, 'Only KES checkout is configured')
    amount = Decimal(payment.amount) * 100
    if amount != amount.to_integral_value() or amount <= 0:
        raise HTTPException(409, 'Invalid checkout amount')
    result = call('/transaction/initialize', {'amount': int(amount), 'currency': 'KES',
        'email': booking.email, 'reference': reference, 'channels': ['card', 'mobile_money'],
        'callback_url': os.environ['PAYMENT_RETURN_URL']})
    url = result.get('authorization_url')
    try:
        parsed = urlsplit(url) if isinstance(url, str) else None
    except ValueError:
        parsed = None
    if (result.get('reference') != reference or parsed is None or parsed.scheme != 'https'
            or parsed.netloc != 'checkout.paystack.com' or not parsed.path.strip('/')
            or parsed.fragment):
        raise HTTPException(502, 'Invalid payment checkout response')
    return url


def status(reference):
    data = call('/transaction/verify/' + quote(reference, safe=''))
    amount = data.get('amount')
    if (data.get('domain') != 'test' or isinstance(amount, bool) or not isinstance(amount, int)
            or amount <= 0 or not isinstance(data.get('reference'), str)):
        raise HTTPException(502, 'Invalid test payment verification response')
    states = {'success': 'COMPLETE', 'failed': 'FAILED', 'abandoned': 'CANCELED',
              'pending': 'PENDING', 'ongoing': 'PROCESSING', 'processing': 'PROCESSING',
              'queued': 'PENDING'}
    if data.get('status') not in states:
        # Refunds/reversals need a separate ledger workflow, never overwrite paid.
        raise HTTPException(409, 'Payment requires administrator reconciliation')
    return {'invoice_id': data['reference'], 'api_ref': data['reference'],
            'value': str(Decimal(amount) / 100), 'currency': data.get('currency'),
            'state': states[data['status']], 'provider': data.get('channel', 'hosted_checkout')}


def valid_signature(body, signature, legacy_signature):
    signing_secret = os.getenv('PAYSTACK_WEBHOOK_SECRET', '')
    if signing_secret:
        # Configured signing secrets require the current timestamped signature.
        try:
            parts = [p.strip() for p in signature.split(',')]
            if len([p for p in parts if p.startswith('t=')]) != 1 or not signature.isascii():
                return False
            timestamp = next(p.split('=', 1)[1] for p in parts if p.startswith('t='))
            if abs(time.time() - int(timestamp)) > 300:
                return False
            expected = hmac.new(signing_secret.encode(), timestamp.encode() + b'.' + body, hashlib.sha512).hexdigest()
            return any(hmac.compare_digest(expected, p.split('=', 1)[1].split(':', 1)[1])
                       for p in parts if p.startswith('v1=') and ':' in p)
        except (ValueError, StopIteration, TypeError):
            return False
    if not isinstance(legacy_signature, str) or len(legacy_signature) != 128 or not legacy_signature.isascii():
        return False
    expected = hmac.new(os.environ['PAYSTACK_SECRET_KEY'].encode(), body, hashlib.sha512).hexdigest()
    return hmac.compare_digest(expected, legacy_signature)
