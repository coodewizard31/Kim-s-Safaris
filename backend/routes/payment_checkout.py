"""Sandbox checkout: server quotes, secret access, independently verified invoices."""
import hashlib
import hmac
import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from decimal import Decimal, InvalidOperation
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session
from sqlalchemy import text
from services.payment_security import guard, secure_equal, throttle, LimitedPaymentRoute
from database import get_db
from models.booking import Booking
from models.safari import SafariPackage
from models.payment import Payment
from models.payment_checkout import PaymentCheckout
from routes.bookings import BookingCreate
from services import payment_provider as provider

router = APIRouter(prefix='/payments', tags=['Sandbox Checkout'], dependencies=[Depends(guard)], route_class=LimitedPaymentRoute)


class CheckoutBooking(BookingCreate):
    safari_package_id: int = Field(gt=0, strict=True)
    customer_name: str = Field(min_length=2, max_length=200)
    phone: str = Field(min_length=7, max_length=30)
    number_of_guests: int = Field(gt=0, le=1000, strict=True)
    model_config = ConfigDict(extra='forbid')


class RecoveryInvoice(BaseModel):
    # Invoice IDs are lookup hints, never proof of ownership or payment.
    invoice_id: str = Field(min_length=1, max_length=255, strict=True)
    model_config = ConfigDict(extra='forbid')


class Webhook(BaseModel):
    topic: str
    challenge: str = Field(max_length=1000)
    invoice_id: str = Field(min_length=1, max_length=255)
    api_ref: str = Field(min_length=1, max_length=100)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def lock_timeout(db):
    if db.bind.dialect.name == 'postgresql':
        db.execute(text("SET LOCAL lock_timeout = '3s'"))


def access(db, token):
    lock_timeout(db)
    if not token or len(token) > 200:
        raise HTTPException(401, 'Booking access token required')
    row = db.query(PaymentCheckout).filter_by(token_hash=digest(token)).with_for_update().first()
    if row is None:
        raise HTTPException(404, 'Checkout not found')
    return row


def summary(db, row):
    payment = db.get(Payment, row.payment_id)
    return {'booking_id': row.booking_id, 'payment_id': payment.id,
            'amount': str(payment.amount), 'currency': payment.currency,
            'status': payment.status, 'booking_status': db.get(Booking, row.booking_id).status,
            'checkout_url': None if row.checkout_url == 'ATTEMPT_STARTED' else row.checkout_url,
            'verified_at': row.verified_at, 'mode': 'sandbox', 'provider': payment.provider,
            'recovery_state': ('invoice_verified_no_url' if row.invoice_id else 'awaiting_invoice')
                if row.checkout_url == 'ATTEMPT_STARTED' else ('checkout_saved' if row.checkout_url else 'not_started')}


@router.post('/bookings', status_code=201)
def book(payload: CheckoutBooking, request: Request, idempotency_key: str = Header(default='', alias='Idempotency-Key'), db: Session = Depends(get_db)):
    throttle(request, 'booking', 10)
    if not 32 <= len(idempotency_key) <= 128 or not all(c.isascii() and (c.isalnum() or c in '-_') for c in idempotency_key):
        raise HTTPException(400, 'Provide a random Idempotency-Key of 32 to 128 ASCII characters')
    reference = 'kims-' + digest(idempotency_key)
    lock_timeout(db)
    if db.bind.dialect.name == 'postgresql':
        db.execute(text('SELECT pg_advisory_xact_lock(:key)'), {'key': int(reference[-15:], 16)})
    token = hmac.new(provider.token_secret().encode(), idempotency_key.encode(), hashlib.sha256).hexdigest()
    existing = db.query(PaymentCheckout).filter_by(reference=reference).first()
    if existing:
        if not secure_equal(existing.token_hash, digest(token)):
            raise HTTPException(409, 'Booking access key has rotated. Contact the team.')
        saved = db.get(Booking, existing.booking_id)
        if any(getattr(saved, key) != value for key, value in payload.model_dump().items()):
            raise HTTPException(409, 'Idempotency-Key already used for another booking')
        return {**summary(db, existing), 'access_token': token}
    safari = db.get(SafariPackage, payload.safari_package_id)
    if not safari or not safari.is_published:
        raise HTTPException(404, 'Experience unavailable')
    if payload.travel_date < datetime.now(ZoneInfo("Africa/Nairobi")).date():
        raise HTTPException(400, 'Travel date cannot be in the past')
    if provider.is_paystack() and safari.currency != 'KES':
        raise HTTPException(409, 'Only KES checkout is configured')
    if safari.price is None or safari.price <= 0 or safari.currency not in ('KES', 'USD', 'EUR', 'GBP'):
        raise HTTPException(409, 'Contact the team for a quotation')
    if safari.pricing_basis not in ('per_person', 'per_person_sharing', 'per_group'):
        raise HTTPException(409, 'Pricing basis needs confirmation')
    amount = safari.price * (1 if safari.pricing_basis == 'per_group' else payload.number_of_guests)
    if amount > Decimal('9999999999.99'):
        raise HTTPException(400, 'Booking total exceeds checkout limit')
    booking = Booking(**payload.model_dump(), status='pending')
    try:
        db.add(booking)
        db.flush()
        payment = Payment(booking_id=booking.id, provider='paystack_test' if provider.is_paystack() else 'intasend_sandbox',
                          payment_method='hosted_checkout', amount=amount,
                          currency=safari.currency, status='pending')
        db.add(payment)
        db.flush()
        row = PaymentCheckout(booking_id=booking.id, payment_id=payment.id,
                              token_hash=digest(token), reference=reference)
        db.add(row)
        db.commit()
        return {**summary(db, row), 'access_token': token}
    except Exception:
        db.rollback()
        raise HTTPException(500, 'Unable to save checkout booking') from None


@router.post('/checkout')
def initiate(request: Request, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    provider.require_config()
    throttle(request, 'action', 30)
    row = access(db, bearer(authorization))
    payment = db.get(Payment, row.payment_id)
    if provider.is_paystack() != (payment.provider == 'paystack_test'):
        raise HTTPException(409, 'Provider mismatch')
    booking = db.query(Booking).filter_by(id=row.booking_id).with_for_update().one()
    if booking.travel_date < datetime.now(ZoneInfo("Africa/Nairobi")).date():
        raise HTTPException(409, 'Travel date has passed. Contact the team.')
    if booking.status != 'confirmed' and not (provider.is_paystack() and booking.status == 'pending'):
        raise HTTPException(409, 'The team must confirm availability before checkout.')
    if payment.status == 'paid':
        return summary(db, row)
    # Row locking elects one creator. The durable marker survives lock release
    # and prevents duplicate provider attempts after crashes or timeouts.
    if row.checkout_url == 'ATTEMPT_STARTED':
        raise HTTPException(409, 'Checkout attempt needs reconciliation. Contact the team.')
    if not row.checkout_url:
        # Persist before external I/O. Even a crash or ambiguous timeout must not
        # automatically issue another charge-capable provider request.
        row.checkout_url = 'ATTEMPT_STARTED'
        db.commit()
        row.checkout_url = provider.checkout(payment, booking, row.reference)
        db.commit()
    return summary(db, row)


def bearer(value):
    if not value or not value.startswith('Bearer '):
        raise HTTPException(401, 'Booking access token required')
    return value[7:]


@router.get('/checkout')
def read(request: Request, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    throttle(request, 'read', 60)
    return summary(db, access(db, bearer(authorization)))


def reconcile(db, row, invoice_id):
    saved_payment = db.get(Payment, row.payment_id)
    if provider.is_paystack() != (saved_payment.provider == 'paystack_test'):
        raise HTTPException(409, 'Provider mismatch')
    invoice = provider.status(invoice_id)
    if not isinstance(invoice, dict):
        raise HTTPException(502, 'Invalid provider status response')
    payment = db.get(Payment, row.payment_id)
    try:
        matches = (invoice.get('invoice_id') == invoice_id
                   and invoice.get('api_ref') == row.reference
                   and invoice.get('currency') == payment.currency
                   and Decimal(str(invoice.get('value'))) == payment.amount)
    except (InvalidOperation, ValueError, TypeError):
        matches = False
    if not matches or (row.invoice_id and row.invoice_id != invoice_id):
        raise HTTPException(409, 'Provider invoice does not match checkout')
    if invoice.get('state') not in ('PENDING', 'PROCESSING', 'RETRY', 'PARTIAL', 'COMPLETE', 'FAILED', 'CANCELED'):
        raise HTTPException(502, 'Unknown provider status')
    row.invoice_id = invoice_id
    # A verified invoice proves an external attempt exists. Never create another
    # checkout merely because the original URL was lost or never saved.
    if not row.checkout_url:
        row.checkout_url = 'ATTEMPT_STARTED'
    # Paid is absorbing. A delayed callback never reverses a verified payment.
    if payment.status != 'paid':
        payment.status = {'COMPLETE': 'paid', 'FAILED': 'failed', 'CANCELED': 'cancelled'}.get(invoice['state'], 'pending')
        payment.payment_method = str(invoice.get('provider') or 'hosted_checkout')[:50]
        payment.transaction_reference = invoice_id
        row.verified_at = datetime.now(timezone.utc)
    db.commit()
    return summary(db, row)


@router.post('/checkout/refresh')
def refresh(request: Request, payload: RecoveryInvoice | None = None, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    provider.require_config()
    throttle(request, 'action', 30)
    row = access(db, bearer(authorization))
    invoice_id = row.reference if provider.is_paystack() else (payload.invoice_id if payload else row.invoice_id)
    if not invoice_id:
        if row.checkout_url == 'ATTEMPT_STARTED':
            raise HTTPException(409, 'Checkout remains blocked. A provider invoice ID is required for reconciliation.')
        return summary(db, row)
    return reconcile(db, row, invoice_id)


@router.post('/webhook/intasend')
def webhook(event: Webhook, request: Request, db: Session = Depends(get_db)):
    provider.require_config()
    if provider.is_paystack():
        raise HTTPException(404, 'Provider endpoint unavailable')
    # IntaSend's documented shared challenge authenticates delivery. It is not
    # a signed body: ignore claimed payment state and re-fetch the invoice.
    # https://developers.intasend.com/guides/webhooks/
    if not secure_equal(event.challenge, os.environ['INTASEND_WEBHOOK_CHALLENGE']):
        throttle(request, 'invalid-webhook', 30)
        raise HTTPException(403, 'Invalid webhook challenge')
    throttle(request, 'webhook:' + digest(event.api_ref), 120)
    if event.topic != 'collection_event':
        raise HTTPException(400, 'Unsupported webhook topic')
    lock_timeout(db)
    row = db.query(PaymentCheckout).filter_by(reference=event.api_ref).with_for_update().first()
    if not row:
        raise HTTPException(404, 'Unknown payment reference')
    reconcile(db, row, event.invoice_id)
    return {'received': True}


@router.post('/webhook/paystack')
async def paystack_webhook(request: Request, db: Session = Depends(get_db)):
    import json
    from services import paystack_provider
    if not provider.is_paystack():
        raise HTTPException(404, 'Provider endpoint unavailable')
    body = await request.body()
    if not paystack_provider.valid_signature(body, request.headers.get('Paystack-Signature', ''),
                                            request.headers.get('X-Paystack-Signature', '')):
        raise HTTPException(403, 'Invalid payment signature')
    try:
        event = json.loads(body)
        if not isinstance(event, dict):
            raise ValueError()
        if event.get('event') != 'charge.success':
            return {'received': True}
        reference = event['data']['reference']
        if not isinstance(reference, str) or len(reference) > 100:
            raise ValueError()
    except (ValueError, KeyError, TypeError):
        raise HTTPException(400, 'Invalid payment notification') from None
    lock_timeout(db)
    row = db.query(PaymentCheckout).filter_by(reference=reference).with_for_update().first()
    if row is None:
        return {'received': True}
    payment = db.get(Payment, row.payment_id)
    if payment.provider != 'paystack_test':
        raise HTTPException(409, 'Provider mismatch')
    reconcile(db, row, reference)
    return {'received': True}


from auth import require_admin
from models.payment_quote import PaymentQuote


class QuoteApproval(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    description: str = Field(min_length=10, max_length=1000)
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


@router.post('/quotes/{booking_id}', status_code=201)
def approve_quote(booking_id: int, payload: QuoteApproval, request: Request,
                  user: dict = Depends(require_admin), db: Session = Depends(get_db)):
    import secrets
    if not provider.is_paystack():
        raise HTTPException(409, 'Paystack test configuration required')
    throttle(request, 'quote', 20)
    lock_timeout(db)
    booking = db.query(Booking).filter_by(id=booking_id).with_for_update().first()
    if not booking:
        raise HTTPException(404, 'Booking not found')
    if booking.status == 'cancelled' or booking.travel_date < datetime.now(ZoneInfo('Africa/Nairobi')).date():
        raise HTTPException(409, 'Booking unavailable for payment')
    existing = db.query(PaymentCheckout).filter_by(booking_id=booking_id).first()
    if existing:
        prior_quote = db.query(PaymentQuote).filter_by(checkout_id=existing.id).first()
        prior_payment = db.get(Payment, existing.payment_id)
        if not prior_quote or prior_payment.provider != 'paystack_test' or prior_payment.amount != payload.amount or prior_quote.description != payload.description:
            raise HTTPException(409, 'An immutable payment request already exists with different details.')
        token = hmac.new(provider.token_secret().encode(), existing.reference.encode(), hashlib.sha256).hexdigest()
        if digest(token) != existing.token_hash:
            raise HTTPException(409, 'Quote access key has changed. Contact the team.')
        return {**summary(db, existing), 'description': prior_quote.description,
                'payment_link': os.environ['PAYMENT_RETURN_URL'] + '#access=' + token}
    reference = 'kims-quote-' + secrets.token_hex(24)
    token = hmac.new(provider.token_secret().encode(), reference.encode(), hashlib.sha256).hexdigest()
    payment = Payment(booking_id=booking.id, provider='paystack_test', payment_method='hosted_checkout',
                      amount=payload.amount, currency='KES', status='pending')
    db.add(payment)
    db.flush()
    row = PaymentCheckout(booking_id=booking.id, payment_id=payment.id,
                          token_hash=digest(token), reference=reference)
    db.add(row)
    db.flush()
    db.add(PaymentQuote(checkout_id=row.id, admin_user_id=user['id'], description=payload.description))
    db.commit()
    # Fragment keeps the access token out of HTTP requests and access logs.
    base = os.environ['PAYMENT_RETURN_URL'].split('#', 1)[0]
    return {**summary(db, row), 'description': payload.description,
            'payment_link': base + '#access=' + token}


@router.get('/quote')
def read_quote(request: Request, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    throttle(request, 'read', 60)
    row = access(db, bearer(authorization))
    quote = db.query(PaymentQuote).filter_by(checkout_id=row.id).first()
    if quote is None:
        raise HTTPException(404, 'Quote not found')
    return {**summary(db, row), 'description': quote.description}


@router.get('/quotes/{booking_id}')
def quote_history(booking_id: int, user: dict = Depends(require_admin), db: Session = Depends(get_db)):
    quote = (db.query(PaymentQuote).join(PaymentCheckout, PaymentQuote.checkout_id == PaymentCheckout.id)
             .filter(PaymentCheckout.booking_id == booking_id).first())
    if quote is None:
        return {'quote': None}
    row = db.get(PaymentCheckout, quote.checkout_id)
    return {'quote': {**summary(db, row), 'description': quote.description,
                      'admin_user_id': quote.admin_user_id, 'created_at': quote.created_at}}
