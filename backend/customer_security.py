"""Response privacy for customer data and validation failures."""
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


def install_customer_security(app):
    @app.exception_handler(RequestValidationError)
    async def private_validation_error(request, error):
        # Pydantic's default response includes submitted input, including PII.
        return JSONResponse(status_code=422, content={"detail": [
            {"loc": item["loc"], "type": item["type"], "msg": "Check this field."}
            for item in error.errors()
        ]})

    @app.middleware('http')
    async def private_responses(request, call_next):
        response = await call_next(request)
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'no-referrer'
        if request.url.path.split('/')[1] in {'admin', 'bookings', 'vehicle-enquiries', 'payments', 'ready'}:
            response.headers['Cache-Control'] = 'no-store'
        return response
