"""Bound public form bodies before parsing, with optional durable shared limits."""
import asyncio
import os
from fastapi import HTTPException
from fastapi.routing import APIRoute
from starlette.concurrency import run_in_threadpool
from sqlalchemy.exc import DBAPIError

MAX_BODY_BYTES = 16384
BODY_TIMEOUT_SECONDS = 10


class LimitedCustomerRoute(APIRoute):
    def get_route_handler(self):
        original = super().get_route_handler()

        async def limited(request):
            length = request.headers.get('content-length')
            if length is not None and (not length.isascii() or not length.isdecimal() or len(length) > 8 or int(length) > MAX_BODY_BYTES):
                raise HTTPException(413, 'Request too large. Shorten your journey details.')
            if request.url.path.rstrip('/') in {'/bookings', '/vehicle-enquiries'} and os.getenv('CUSTOMER_RATE_LIMITS_ENABLED') == 'true':
                from services.payment_security import throttle
                try:
                    await run_in_threadpool(throttle, request, 'customer:' + request.url.path.rstrip('/'), 12)
                except HTTPException as error:
                    raise HTTPException(error.status_code,
                        'Too many requests. Wait before retrying the same details.' if error.status_code == 429 else 'Request service temporarily unavailable. Retry the same details.',
                        headers=error.headers) from None
            async def read_body():
                body = bytearray()
                async for chunk in request.stream():
                    if len(body) + len(chunk) > MAX_BODY_BYTES:
                        raise HTTPException(413, 'Request too large. Shorten your journey details.')
                    body.extend(chunk)
                return bytes(body)
            try:
                request._body = await asyncio.wait_for(read_body(), timeout=BODY_TIMEOUT_SECONDS)
            except TimeoutError:
                raise HTTPException(408, 'Request timed out. Review your connection and retry the same details.') from None
            try:
                return await original(request)
            except DBAPIError:
                raise HTTPException(503, 'Request service temporarily unavailable. Retry the same details.') from None
        return limited
