"""Fail-closed sandbox policy and durable shared abuse controls."""
import hashlib
import hmac
from fastapi import HTTPException, Request
from services import payment_provider
from fastapi.routing import APIRoute
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import DBAPIError
from sqlalchemy import text
from database import SessionLocal

# Separate transactions persist abuse counters even when checkout rolls back.
# Tests replace this factory with their isolated database sessions.
limiter_session = SessionLocal


def secure_equal(value, expected):
    # Fixed-length byte digests avoid compare_digest's non-ASCII string error.
    return hmac.compare_digest(hashlib.sha256(value.encode('utf-8', errors='surrogatepass')).digest(),
                               hashlib.sha256(expected.encode('utf-8', errors='surrogatepass')).digest())


def guard(request: Request):
    payment_provider.require_config()
    size = request.headers.get('content-length')
    if size is not None and (not size.isascii() or not size.isdecimal() or len(size) > 8 or int(size) > 8192):
        raise HTTPException(413, 'Payment request too large')


def throttle(request, action, limit):
    # Use only the server-observed address. Proxy trust belongs in server config.
    host = request.client.host if request.client else 'unknown'
    key = hashlib.sha256((host + '\0' + action).encode()).hexdigest()
    try:
        with limiter_session() as db, db.begin():
            pg = db.bind.dialect.name == 'postgresql'
            if pg:
                db.execute(text("SET LOCAL lock_timeout = '3s'"))
                db.execute(text("SET LOCAL statement_timeout = '5s'"))
                # Serialize admissions across workers, including capacity checks.
                db.execute(text('SELECT pg_advisory_xact_lock(73407921007)'))
                now = int(db.execute(text("SELECT EXTRACT(EPOCH FROM clock_timestamp())")).scalar_one())
            elif db.bind.dialect.name == 'sqlite':
                # Isolated test fixtures only. The application uses PostgreSQL.
                now = int(db.execute(text("SELECT strftime('%s', 'now')")).scalar_one())
            else:
                raise HTTPException(503, 'Shared payment limits unavailable')
            bucket = now // 60
            # Indexed expiry sweep deletes at most 200 rows per admission.
            db.execute(text("""DELETE FROM payment_rate_limits WHERE key IN
                (SELECT key FROM payment_rate_limits WHERE bucket < :bucket
                 ORDER BY bucket LIMIT 200)"""), {'bucket': bucket})
            existing = db.execute(text('SELECT count FROM payment_rate_limits WHERE key=:key'), {'key': key}).first()
            if not existing:
                size = db.execute(text('SELECT count(*) FROM payment_rate_limits')).scalar_one()
                if size >= 10000:
                    raise HTTPException(503, 'Payment request capacity reached', headers={'Retry-After': '60'})
            count = db.execute(text("""INSERT INTO payment_rate_limits(key, bucket, count)
                VALUES (:key, :bucket, 1) ON CONFLICT(key) DO UPDATE SET
                bucket=excluded.bucket,
                count=CASE WHEN payment_rate_limits.bucket=excluded.bucket
                    THEN CASE WHEN payment_rate_limits.count >= :cap THEN :cap
                              ELSE payment_rate_limits.count+1 END ELSE 1 END
                RETURNING count"""), {'key': key, 'bucket': bucket, 'cap': limit + 1}).scalar_one()
            # Do not raise inside the transaction: rejected admissions also persist.
        if count > limit:
            raise HTTPException(429, 'Too many payment requests', headers={'Retry-After': str(60 - now % 60)})
    except DBAPIError:
        # No worker-local fallback if storage, grants, migration or locks fail.
        raise HTTPException(503, 'Shared payment limits unavailable', headers={'Retry-After': '3'}) from None


class LimitedPaymentRoute(APIRoute):
    def get_route_handler(self):
        original = super().get_route_handler()
        async def limited(request):
            guard(request)
            throttle(request, 'ingress:' + request.url.path, 600 if '/webhook/' in request.url.path else 120)
            # Bound actual bytes, including requests without Content-Length.
            body = bytearray()
            async for chunk in request.stream():
                body.extend(chunk)
                if len(body) > 8192:
                    raise HTTPException(413, 'Payment request too large')
            request._body = bytes(body)
            try:
                return await original(request)
            except DBAPIError as error:
                code = getattr(error.orig, 'sqlstate', None)
                if code in ('55P03', '40P01', '40001'):
                    raise HTTPException(409, 'Payment request is busy. Retry the same attempt.', headers={'Retry-After': '3'}) from None
                raise HTTPException(503, 'Payment storage unavailable. Retry the same attempt.') from None
            except RequestValidationError:
                raise HTTPException(422, 'Invalid payment fields. Check types, lengths and required values.') from None
        return limited
