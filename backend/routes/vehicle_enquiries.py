from datetime import datetime, timezone
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Header, HTTPException, status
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
from services.customer_replay import prior_request, request_digest, save_request
from routes.customer_limits import LimitedCustomerRoute


router = APIRouter(
    route_class=LimitedCustomerRoute,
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

        return value.astimezone(timezone.utc)


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_vehicle_enquiry(
    enquiry: VehicleEnquiryCreate,
    db: Session = Depends(get_db),
    idempotency_key: UUID | None = Header(default=None),
):
    key = str(idempotency_key) if idempotency_key is not None else None
    digest = request_digest(enquiry) if key is not None else None
    previous = prior_request(db, VehicleEnquiry, key, digest)
    if previous is not None:
        return enquiry_confirmation(previous)

    if enquiry.pickup_datetime <= datetime.now(timezone.utc):
        raise HTTPException(status_code=422, detail=[
            {"loc": ["body", "pickup_datetime"], "msg": "Pickup date and time must be in the future"}
        ])

    new_enquiry = VehicleEnquiry(
        **enquiry.model_dump(mode="python"),
        request_key=key,
        request_digest=digest,
        status="pending",
    )
    saved = save_request(db, new_enquiry, "Unable to save your enquiry. Please try again later.")
    return enquiry_confirmation(saved)


def enquiry_confirmation(enquiry):
    return {
        "message": "Enquiry received. Price and availability await confirmation.",
        "enquiry_id": enquiry.id,
        "status": "pending",
    }
