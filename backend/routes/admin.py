from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool, ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from auth import require_admin
from database import get_db
from models.safari import SafariPackage


router = APIRouter(
    prefix="/admin",
    tags=["Administrator"],
)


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
    db: Session = Depends(get_db),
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
    db: Session = Depends(get_db),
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
    db: Session = Depends(get_db),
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
    db: Session = Depends(get_db),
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
    db: Session = Depends(get_db),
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
