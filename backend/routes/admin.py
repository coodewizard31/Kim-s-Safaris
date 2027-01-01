from datetime import timezone
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool, ValidationError
from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from auth import require_admin
from database import get_db
from models.safari import SafariPackage
from models.booking import Booking
from models.vehicle_enquiry import VehicleEnquiry
from models.admin_status_audit import AdminStatusAudit
from routes.customer_limits import LimitedCustomerRoute


router = APIRouter(
    route_class=LimitedCustomerRoute,
    prefix="/admin",
    tags=["Administrator"],
)


def admin_db(db: Session = Depends(get_db)):
    """Translate database read/write failures without exposing database details."""
    try:
        yield db
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(status_code=500, detail="Unable to access administrator records. Please try again.") from None


class PriceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    price: Decimal = Field(
        gt=0,
        max_digits=12,
        decimal_places=2,
    )


class VisibilityUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_published: StrictBool


class DetailsUpdate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    name: str = Field(min_length=2, max_length=200)
    description: str = Field(min_length=10, max_length=1000)

    category: Literal[
        "wildlife_safari",
        "coastal_experience",
    ]

    departure_location: str = Field(min_length=2, max_length=200)
    duration: str = Field(min_length=2, max_length=100)

    pricing_basis: Literal[
        "per_person",
        "per_group",
        "per_person_sharing",
    ]


class DraftCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=2, max_length=200)


def require_publishable(safari):
    try:
        DetailsUpdate.model_validate({
            field: getattr(safari, field)
            for field in DetailsUpdate.model_fields
        })
        PriceUpdate(price=safari.price)
    except ValidationError:
        raise HTTPException(
            status_code=422,
            detail="Complete all experience details and save a positive price before publishing.",
        ) from None


def package_details(safari):
    return {
        "id": safari.id,
        "name": safari.name,
        "description": safari.description,
        "category": safari.category,
        "departure_location": safari.departure_location,
        "duration": safari.duration,
        "pricing_basis": safari.pricing_basis,
        "price": str(safari.price) if safari.price is not None else None,
        "currency": safari.currency,
        "is_published": safari.is_published,
    }


def get_package_or_404(db, safari_id):
    safari = db.get(SafariPackage, safari_id)

    if safari is None:
        raise HTTPException(
            status_code=404,
            detail="Experience not found.",
        )

    return safari


def save_package(db, safari):
    try:
        db.commit()
        db.refresh(safari)
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to save changes. Please try again.",
        ) from None


@router.get("/me")
def get_admin_account(user: dict = Depends(require_admin)):
    return {
        "id": user["id"],
        "email": user.get("email"),
        "role": "admin",
    }


@router.get("/safaris")
def list_admin_safaris(
    user: dict = Depends(require_admin),
    db: Session = Depends(admin_db),
):
    safaris = (
        db.query(SafariPackage)
        .order_by(SafariPackage.id)
        .all()
    )

    return {
        "safaris": [
            package_details(safari)
            for safari in safaris
        ]
    }


@router.post("/safaris", status_code=201)
def create_safari_draft(
    draft: DraftCreate,
    user: dict = Depends(require_admin),
    db: Session = Depends(admin_db),
):
    safari = SafariPackage(name=draft.name, price=None, currency="KES", is_published=False)
    db.add(safari)
    save_package(db, safari)
    return {"message": "Hidden experience draft created.", "safari": package_details(safari)}


@router.patch("/safaris/{safari_id}/details")
def update_safari_details(
    safari_id: int,
    update: DetailsUpdate,
    user: dict = Depends(require_admin),
    db: Session = Depends(admin_db),
):
    safari = get_package_or_404(db, safari_id)

    for field, value in update.model_dump().items():
        setattr(safari, field, value)

    save_package(db, safari)

    return {
        "message": "Experience details updated.",
        "safari": package_details(safari),
    }


@router.patch("/safaris/{safari_id}/price")
def update_safari_price(
    safari_id: int,
    update: PriceUpdate,
    user: dict = Depends(require_admin),
    db: Session = Depends(admin_db),
):
    safari = get_package_or_404(db, safari_id)

    safari.price = update.price
    save_package(db, safari)

    return {
        "message": "Price updated.",
        "safari": package_details(safari),
    }


@router.patch("/safaris/{safari_id}/visibility")
def update_safari_visibility(
    safari_id: int,
    update: VisibilityUpdate,
    user: dict = Depends(require_admin),
    db: Session = Depends(admin_db),
):
    safari = get_package_or_404(db, safari_id)

    if update.is_published:
        require_publishable(safari)

    safari.is_published = update.is_published
    save_package(db, safari)

    return {
        "message": "Visibility updated.",
        "safari": package_details(safari),
    }


class BookingStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["pending", "confirmed", "cancelled"]


class EnquiryStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["pending", "contacted", "confirmed", "completed", "cancelled"]


def utc_datetime(value):
    # PostgreSQL preserves offsets. SQLite test fixtures store UTC without tzinfo.
    return value.replace(tzinfo=timezone.utc) if value and value.tzinfo is None else value


def booking_details(booking, safari_name):
    return {
        "id": booking.id,
        "customer_name": booking.customer_name,
        "email": booking.email,
        "phone": booking.phone,
        "safari_package_id": booking.safari_package_id,
        "safari_name": safari_name,
        "travel_date": booking.travel_date,
        "number_of_guests": booking.number_of_guests,
        "status": booking.status,
        "created_at": utc_datetime(booking.created_at),
    }


def enquiry_details(enquiry):
    return {
        field: utc_datetime(getattr(enquiry, field)) if field in ("pickup_datetime", "created_at")
        else getattr(enquiry, field)
        for field in ("id", "vehicle", "pickup_location", "destination", "pickup_datetime",
                      "passengers", "customer_name", "phone", "email", "notes", "status", "created_at")
    }


def booking_rows(db):
    return (db.query(Booking, SafariPackage.name)
            .outerjoin(SafariPackage, Booking.safari_package_id == SafariPackage.id)
            .order_by(Booking.created_at.desc().nullslast(), Booking.id.desc()))


def enquiry_rows(db):
    return db.query(VehicleEnquiry).order_by(VehicleEnquiry.created_at.desc(), VehicleEnquiry.id.desc())


@router.get("/bookings")
def list_admin_bookings(user: dict = Depends(require_admin), db: Session = Depends(admin_db)):
    return {"bookings": [booking_details(booking, name) for booking, name in booking_rows(db).all()]}


@router.get("/vehicle-enquiries")
def list_admin_enquiries(user: dict = Depends(require_admin), db: Session = Depends(admin_db)):
    return {"enquiries": [enquiry_details(enquiry) for enquiry in enquiry_rows(db).all()]}


@router.get("/overview")
def admin_overview(user: dict = Depends(require_admin), db: Session = Depends(admin_db)):
    return {
        "total_bookings": db.query(func.count(Booking.id)).scalar(),
        "pending_bookings": db.query(func.count(Booking.id)).filter(Booking.status == "pending").scalar(),
        "total_enquiries": db.query(func.count(VehicleEnquiry.id)).scalar(),
        "pending_enquiries": db.query(func.count(VehicleEnquiry.id)).filter(VehicleEnquiry.status == "pending").scalar(),
        "recent_bookings": [booking_details(booking, name) for booking, name in booking_rows(db).limit(5).all()],
        "recent_enquiries": [enquiry_details(enquiry) for enquiry in enquiry_rows(db).limit(5).all()],
    }


def record_or_404(db, model, record_id, lock=False):
    query = db.query(model).filter(model.id == record_id)
    record = (query.with_for_update() if lock else query).first()
    if record is None:
        raise HTTPException(status_code=404, detail="Record not found.")
    return record


def change_status(db, model, record_type, record_id, status, user):
    # Row locking serializes concurrent edits and keeps the audit's previous status accurate.
    record = record_or_404(db, model, record_id, lock=True)
    if record.status != status:
        db.add(AdminStatusAudit(record_type=record_type, record_id=record.id,
                                previous_status=record.status, new_status=status,
                                admin_user_id=user["id"]))
        if record.status == 'confirmed' and status != 'confirmed':
            from services.admin_workspace import release_assignments
            release_assignments(db, record_type, record_id, user)
        record.status = status
    db.commit()
    db.refresh(record)
    return record


@router.patch("/bookings/{booking_id}/status")
def update_booking_status(booking_id: int, update: BookingStatusUpdate,
                          user: dict = Depends(require_admin), db: Session = Depends(admin_db)):
    booking = change_status(db, Booking, "booking", booking_id, update.status, user)
    safari = db.get(SafariPackage, booking.safari_package_id)
    return {"message": "Booking status updated.",
            "booking": booking_details(booking, safari.name if safari else None)}


@router.patch("/vehicle-enquiries/{enquiry_id}/status")
def update_enquiry_status(enquiry_id: int, update: EnquiryStatusUpdate,
                          user: dict = Depends(require_admin), db: Session = Depends(admin_db)):
    enquiry = change_status(db, VehicleEnquiry, "vehicle_enquiry", enquiry_id, update.status, user)
    return {"message": "Enquiry status updated.", "enquiry": enquiry_details(enquiry)}


def status_history(db, model, record_type, record_id):
    record_or_404(db, model, record_id)
    rows = (db.query(AdminStatusAudit)
            .filter_by(record_type=record_type, record_id=record_id)
            .order_by(AdminStatusAudit.id.desc()).all())
    return {"history": [{"id": entry.id, "record_type": entry.record_type,
                         "record_id": entry.record_id, "previous_status": entry.previous_status,
                         "new_status": entry.new_status, "admin_user_id": entry.admin_user_id,
                         "created_at": utc_datetime(entry.created_at)} for entry in rows]}


@router.get("/bookings/{booking_id}/history")
def booking_history(booking_id: int, user: dict = Depends(require_admin), db: Session = Depends(admin_db)):
    return status_history(db, Booking, "booking", booking_id)


@router.get("/vehicle-enquiries/{enquiry_id}/history")
def enquiry_history(enquiry_id: int, user: dict = Depends(require_admin), db: Session = Depends(admin_db)):
    return status_history(db, VehicleEnquiry, "vehicle_enquiry", enquiry_id)
