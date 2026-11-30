from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import get_db
from models.safari import SafariPackage


router = APIRouter(
    prefix="/safaris",
    tags=["Safaris"],
)


@router.get("/")
def get_safaris(db: Session = Depends(get_db)):
    safaris = (
        db.query(SafariPackage)
        .filter(SafariPackage.is_published.is_(True))
        .order_by(SafariPackage.id)
        .all()
    )

    return {
        "safaris": [
            {
                "id": safari.id,
                "name": safari.name,
                "description": safari.description,
                "category": safari.category,
                "departure_location": safari.departure_location,
                "duration": safari.duration,
                "pricing_basis": safari.pricing_basis,
                "price": str(safari.price),
                "currency": safari.currency,
            }
            for safari in safaris
        ]
    }