from datetime import datetime, timezone
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
)
from sqlalchemy.orm import Session

from database import get_db
from models.vehicle_enquiry import VehicleEnquiry


router = APIRouter(
    prefix="/vehicle-enquiries",
    tags=["Vehicle Enquiries"]
)

KENYA_TIME = ZoneInfo("Africa/Nairobi")


class VehicleEnquiryCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    vehicle: Literal[
        "toyota-aqua",
        "toyota-wish",
        "toyota-noah",
        "bus",
        "help-me-choose",
    ]

    pickup_location: str = Field(min_length=2, max_length=200)
    destination: str = Field(min_length=2, max_length=200)
    pickup_datetime: datetime
    passengers: int = Field(gt=0, le=1000, strict=True)

    customer_name: str = Field(min_length=2, max_length=200)
    phone: str = Field(min_length=7, max_length=30)
    email: EmailStr | None = Field(default=None, max_length=255)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value):
        from routes.customer_validation import validate_phone
        return validate_phone(value)

    @field_validator("email", "notes", mode="before")
    @classmethod
    def empty_to_none(cls, value):
        if isinstance(value, str):
            value = value.strip()
            return value or None
        return value

    @field_validator("pickup_datetime")
    @classmethod
    def validate_pickup_datetime(cls, value):
        if value.tzinfo is None:
            value = value.replace(tzinfo=KENYA_TIME)

        if value <= datetime.now(KENYA_TIME):
            raise ValueError("Pickup date and time must be in the future")

        return value


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_vehicle_enquiry(
    enquiry: VehicleEnquiryCreate,
    db: Session = Depends(get_db),
):
    new_enquiry = VehicleEnquiry(
        **enquiry.model_dump(mode="python", exclude={"pickup_datetime"}),
        pickup_datetime=enquiry.pickup_datetime.astimezone(timezone.utc),
        status="pending",
    )

    db.add(new_enquiry)

    try:
        db.commit()
        db.refresh(new_enquiry)
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to save your enquiry. Please try again later.",
        ) from None

    return {
        "message": "Enquiry received. Price and availability await confirmation.",
        "enquiry_id": new_enquiry.id,
        "status": new_enquiry.status,
    }