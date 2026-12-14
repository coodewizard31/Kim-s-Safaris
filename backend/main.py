import os
from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy import text
from database import get_db

from routes.payments import router as payments_router
from routes.payment_checkout import router as checkout_router
from routes.bookings import router as bookings_router
from routes.safaris import router as safaris_router
from routes.vehicle_enquiries import router as vehicle_enquiries_router
from routes.admin import router as admin_router


app = FastAPI(
    title="Kim's Safaris API",
    description="Backend API for safari bookings and payments",
    version="1.0.0"
)


app.include_router(payments_router)
app.include_router(checkout_router)
app.include_router(bookings_router)
app.include_router(safaris_router)
app.include_router(vehicle_enquiries_router)
app.include_router(admin_router)


@app.get("/")
async def home():
    return {
        "message": "Welcome to Kim's Safaris API"
    }


@app.get("/health")
async def health_check():
    return {
        "status": "ok",
        "service": "Kim's Safaris Backend"
    }


@app.get('/ready')
def readiness(db=Depends(get_db)):
    try:
        # Probe schema and runtime read permissions without loading customer rows.
        for table in ('bookings', 'vehicle_enquiries'):
            db.execute(text(f'SELECT request_key, request_digest FROM {table} WHERE false'))
        db.execute(text('SELECT id FROM admin_status_audit WHERE false'))
        if os.getenv('CUSTOMER_RATE_LIMITS_ENABLED') == 'true':
            db.execute(text('SELECT key, bucket, count FROM payment_rate_limits WHERE false'))
    except Exception as error:
        if os.getenv('RENDER_SERVICE_ID') == 'srv-dc6megu8bjmc738fnfh0':
            import logging
            state = getattr(getattr(error, 'orig', None), 'sqlstate', None)
            logging.getLogger(__name__).error('Staging readiness failure: %s SQLSTATE=%s', type(error).__name__, state or 'not-provided')
        db.rollback()
        raise HTTPException(503, 'Service is not ready.', headers={'Cache-Control': 'no-store'}) from None
    return {'status': 'ready'}

from customer_security import install_customer_security
install_customer_security(app)

from http_config import configure_http
configure_http(app)
