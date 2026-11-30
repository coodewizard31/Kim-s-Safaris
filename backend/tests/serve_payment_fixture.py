"""Loopback-only browser review. Mocked payments/auth, disposable in-memory DB.
Never deploy this fixture. Run: .venv/bin/python tests/serve_payment_fixture.py
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from io import BytesIO
import json
from unittest.mock import patch
from urllib.error import HTTPError
from fastapi import HTTPException, Request
from test_payment_checkout import CheckoutTests
from test_admin_bookings import audit_migration
from models.vehicle_enquiry import VehicleEnquiry
from models.payment_checkout import PaymentCheckout
from routes.admin import router as admin
from routes.payments import router as records
from routes.safaris import router as safaris
from routes.bookings import router as bookings
from routes.vehicle_enquiries import router as enquiries
from services import payment_provider
from pydantic import BaseModel
from typing import Literal
import uvicorn


class Outcome(BaseModel):
    state: Literal['PROCESSING', 'COMPLETE', 'FAILED', 'CANCELED', 'PARTIAL']
    provider: Literal['M-PESA', 'CARD-PAYMENT'] = 'M-PESA'


def main():
    fixture = CheckoutTests()
    fixture.setUp()
    app = fixture.app
    for router in (admin, records, safaris, bookings, enquiries):
        app.include_router(router)
    VehicleEnquiry.__table__.create(fixture.engine)
    with fixture.engine.begin() as conn:
        audit_migration.upgrade(conn)
    states = {}
    def create(payment, booking, reference):
        with fixture.Session() as db:
            row = db.query(PaymentCheckout).filter_by(reference=reference).one()
            states.setdefault('fixture-' + str(row.id), dict(invoice_id='fixture-' + str(row.id),
                api_ref=reference, currency=payment.currency, value=str(payment.amount),
                state='PROCESSING', provider='M-PESA'))
        return 'https://sandbox.intasend.com/checkout/mock-only/'
    def status(invoice_id):
        if invoice_id not in states:
            raise HTTPException(404, 'Unknown fixture invoice')
        return states[invoice_id]
    @app.post('/fixture/payments/{booking_id}/outcome')
    def outcome(booking_id: int, payload: Outcome, request: Request):
        with fixture.Session() as db:
            row = db.query(PaymentCheckout).filter_by(booking_id=booking_id).one()
            invoice_id = 'fixture-' + str(row.id)
            if invoice_id not in states:
                raise HTTPException(409, 'Prepare checkout first')
            states[invoice_id].update(payload.model_dump())
            # Same verification path as the provider callback, including status lookup.
            from routes.payment_checkout import webhook, Webhook
            return webhook(Webhook(topic='collection_event', challenge='x' * 40,
                invoice_id=invoice_id, api_ref=row.reference), request, db)
    def fake_auth(request, **kwargs):
        token = request.get_header('Authorization', '').removeprefix('Bearer ')
        if token not in ('first-admin', 'second-admin', 'outsider'):
            raise HTTPError('https://example.invalid', 401, 'invalid', {}, BytesIO())
        return BytesIO(json.dumps({'id': token}).encode())
    with patch.dict(__import__('os').environ, {'SUPABASE_URL': 'https://example.invalid',
        'SUPABASE_PUBLISHABLE_KEY': 'fixture', 'ADMIN_USER_IDS': 'first-admin,second-admin'}), \
        patch('auth.urlopen', side_effect=fake_auth), \
        patch.object(payment_provider, 'checkout', side_effect=create), \
        patch.object(payment_provider, 'status', side_effect=status):
        try:
            uvicorn.run(app, host='127.0.0.1', port=8013)
        finally:
            fixture.doCleanups()


if __name__ == '__main__':
    main()
