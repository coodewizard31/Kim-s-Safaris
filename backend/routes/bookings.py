from datetime import date, datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from sqlalchemy.orm import Session

from database import get_db
from models.booking import Booking
from models.safari import SafariPackage
from services.customer_replay import prior_request, request_digest, save_request
from routes.customer_limits import LimitedCustomerRoute


router = APIRouter(
    route_class=LimitedCustomerRoute,
    prefix="/bookings",
    tags=["Bookings"],
)


class BookingCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    customer_name: str = Field(min_length=2, max_length=200)
    email: EmailStr = Field(max_length=255)
    phone: str = Field(min_length=7, max_length=30)
    safari_package_id: int = Field(gt=0, strict=True)
    travel_date: date
    number_of_guests: int = Field(gt=0, le=1000, strict=True)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value):
        from routes.customer_validation import validate_phone
        return validate_phone(value)


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_booking(
    booking: BookingCreate,
    db: Session = Depends(get_db),
    idempotency_key: UUID | None = Header(default=None),
):
    key = str(idempotency_key) if idempotency_key is not None else None
    digest = request_digest(booking) if key is not None else None
    previous = prior_request(db, Booking, key, digest)
    if previous is not None:
        safari = db.get(SafariPackage, previous.safari_package_id)
        return booking_confirmation(previous, safari.name)

    safari = db.get(
        SafariPackage,
        booking.safari_package_id,
    )

    if safari is None or not safari.is_published:
        raise HTTPException(
            status_code=404,
            detail="Safari package not found or unavailable",
        )

    if booking.travel_date < datetime.now(ZoneInfo("Africa/Nairobi")).date():
        raise HTTPException(
            status_code=400,
            detail="Travel date cannot be in the past",
        )

    new_booking = Booking(
        request_key=key,
        request_digest=digest,
        customer_name=booking.customer_name,
        email=str(booking.email),
        phone=booking.phone,
        safari_package_id=booking.safari_package_id,
        travel_date=booking.travel_date,
        number_of_guests=booking.number_of_guests,
        status="pending",
    )

    saved = save_request(db, new_booking, "Unable to save booking")
    return booking_confirmation(saved, safari.name)


def booking_confirmation(booking, safari_name):
    return {
        "message": "Booking request received. Kim will confirm availability and payment arrangements.",
        "booking_id": booking.id,
        "customer_name": booking.customer_name,
        "safari_package": safari_name,
        "travel_date": booking.travel_date,
        "number_of_guests": booking.number_of_guests,
        "status": "pending",
    }
