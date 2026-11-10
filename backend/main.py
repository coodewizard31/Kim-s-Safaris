from fastapi import FastAPI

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

from customer_security import install_customer_security
install_customer_security(app)
