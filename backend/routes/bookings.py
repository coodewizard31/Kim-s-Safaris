from datetime import date, datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from sqlalchemy.orm import Session

from database import get_db
from models.booking import Booking
from models.safari import SafariPackage


router = APIRouter(
    prefix="/bookings",
    tags=["Bookings"],
)


class BookingCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    customer_name: str = Field(min_length=2, max_length=200)
    email: EmailStr = Field(max_length=255)
    phone: str = Field(min_length=7, max_length=30)
    safari_package_id: int = Field(gt=0)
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
):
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
        customer_name=booking.customer_name,
        email=str(booking.email),
        phone=booking.phone,
        safari_package_id=booking.safari_package_id,
        travel_date=booking.travel_date,
        number_of_guests=booking.number_of_guests,
        status="pending",
    )

    db.add(new_booking)

    try:
        db.commit()
        db.refresh(new_booking)
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to save booking",
        ) from None

    return {
        "message": "Booking request received. Kim will confirm availability and payment arrangements.",
        "booking_id": new_booking.id,
        "customer_name": new_booking.customer_name,
        "safari_package": safari.name,
        "travel_date": new_booking.travel_date,
        "number_of_guests": new_booking.number_of_guests,
        "status": new_booking.status,
    }
