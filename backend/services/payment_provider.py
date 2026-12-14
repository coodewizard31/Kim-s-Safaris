"""IntaSend sandbox only. Hosts are fixed, credentials never leave the server."""
import json
import os
from urllib.request import Request, build_opener, HTTPRedirectHandler


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


urlopen = build_opener(NoRedirect).open
from urllib.parse import urlsplit
from fastapi import HTTPException

BASE = 'https://sandbox.intasend.com'


def legacy_configured():
    return (os.getenv('PAYMENTS_ENABLED') == 'true'
            and os.getenv('PAYMENTS_SANDBOX_AUTHORIZED') == 'true'
            and os.getenv('PAYMENTS_MODE') == 'sandbox'
            and os.getenv('INTASEND_PUBLIC_KEY', '').startswith('ISPubKey_test_')
            and os.getenv('INTASEND_SECRET_KEY', '').startswith('ISSecretKey_test_')
            and len(os.getenv('INTASEND_WEBHOOK_CHALLENGE', '')) >= 32
            and valid_return_url(os.getenv('PAYMENT_RETURN_URL', '')))


def valid_return_url(value):
    try:
        parsed = urlsplit(value)
    except ValueError:
        return False
    return parsed.scheme == 'https' and bool(parsed.hostname) and not parsed.username and not parsed.fragment


def require_config():
    if not configured():
        raise HTTPException(503, 'Sandbox checkout is unavailable. Contact the team.')


def call(path, payload):
    require_config()
    request = Request(BASE + path, data=json.dumps(payload).encode(), headers={
        'Content-Type': 'application/json',
        'X-IntaSend-Public-API-Key': os.environ['INTASEND_PUBLIC_KEY'],
        'Authorization': 'Bearer ' + os.environ['INTASEND_SECRET_KEY'],
    }, method='POST')
    try:
        with urlopen(request, timeout=15) as response:
            return json.load(response)
    except Exception:
        # Never expose provider errors, URLs or credentials to customers.
        raise HTTPException(502, 'Provider unavailable. Retry the same checkout later.') from None


def checkout(payment, booking, reference):
    result = call('/api/v1/checkout/', {
        'amount': str(payment.amount), 'currency': payment.currency,
        'email': booking.email, 'first_name': booking.customer_name[:45],
        'phone_number': booking.phone, 'api_ref': reference, 'unique_api_ref': True,
        'redirect_url': os.environ['PAYMENT_RETURN_URL'],
    })
    if not isinstance(result, dict):
        raise HTTPException(502, 'Invalid sandbox checkout response')
    url = result.get('url', '')
    try:
        parsed = urlsplit(url) if isinstance(url, str) else None
    except ValueError:
        parsed = None
    if parsed is None or parsed.scheme != 'https' or parsed.netloc != 'sandbox.intasend.com' or not parsed.path.startswith('/checkout/'):
        raise HTTPException(502, 'Invalid sandbox checkout response')
    return url


def status(invoice_id):
    result = call('/api/v1/payment/status/', {'invoice_id': invoice_id})
    if not isinstance(result, dict) or not isinstance(result.get('invoice'), dict):
        raise HTTPException(502, 'Invalid provider status response')
    return result['invoice']


# Explicit opt-in preserves existing sandbox tests and blocks live credentials.
def is_paystack():
    return os.getenv('PAYMENTS_PROVIDER') == 'paystack'


def configured():
    if os.getenv('PAYMENTS_PROVIDER', 'intasend') not in ('intasend', 'paystack'):
        return False
    if is_paystack():
        from services import paystack_provider
        return paystack_provider.configured()
    return legacy_configured()


def token_secret():
    return os.environ['PAYSTACK_ACCESS_SECRET'] if is_paystack() else os.environ['INTASEND_SECRET_KEY']


legacy_checkout, legacy_status = checkout, status


def checkout(payment, booking, reference):
    if is_paystack():
        from services import paystack_provider
        return paystack_provider.checkout(payment, booking, reference)
    return legacy_checkout(payment, booking, reference)


def status(reference):
    if is_paystack():
        from services import paystack_provider
        return paystack_provider.status(reference)
    return legacy_status(reference)
