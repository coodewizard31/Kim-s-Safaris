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
from routes.admin_workspace import router as workspace_router, public_router as workspace_public_router
app.include_router(workspace_router)
app.include_router(workspace_public_router)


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
        from services.admin_workspace import workspace_enabled
        if workspace_enabled():
            for table in ('admin_partners', 'admin_assignments', 'admin_workspace_settings'):
                db.execute(text(f'SELECT id, version FROM {table} WHERE false'))
            db.execute(text('SELECT id FROM admin_workspace_audit WHERE false'))
        if os.getenv('CUSTOMER_RATE_LIMITS_ENABLED') == 'true':
            db.execute(text('SELECT key, bucket, count FROM payment_rate_limits WHERE false'))
    except Exception as error:
        if os.getenv('RENDER_SERVICE_ID') == 'srv-dc6megu8bjmc738fnfh0':
            import logging
            state = getattr(getattr(error, 'orig', None), 'sqlstate', None)
            message = str(getattr(error, 'orig', error)).lower()
            category = 'unclassified-connection-failure'
            for label, markers in (
                ('authentication-rejected', ('password authentication failed', 'wrong password', 'sasl authentication failed', 'scram authentication failed')),
                ('certificate-or-ca-file', ('root certificate file', 'certificate verify failed', 'certificate verification failed', 'does not match host name')),
                ('dns-resolution', ('could not translate host name', 'name or service not known')),
                ('connection-timeout', ('timeout expired', 'connection timeout', 'timed out')),
                ('pooler-tenant-lookup', ('tenant or user not found',)),
                ('pooler-authentication-blocked', ('circuit breaker', 'too many authentication')),
                ('connection-refused', ('connection refused',)),
            ):
                if any(marker in message for marker in markers):
                    category = label
                    break
            logging.getLogger(__name__).error('Staging readiness failure: %s category=%s SQLSTATE=%s', type(error).__name__, category, state or 'not-provided')
        db.rollback()
        raise HTTPException(503, 'Service is not ready.', headers={'Cache-Control': 'no-store'}) from None
    return {'status': 'ready'}

from customer_security import install_customer_security
install_customer_security(app)

from http_config import configure_http
configure_http(app)
